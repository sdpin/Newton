"""Module system. Every feature is a Module with its own tables and API methods.

See docs/MODULES.md for the contract.
"""

import functools
import importlib
import importlib.util
import annotationlib
import inspect
import logging
import pkgutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)


class ApiError(Exception):
    """An error whose message is safe and useful to show to the user."""


def background(func):
    """Mark an API method as slow: the bridge runs it off the UI thread."""

    @functools.wraps(func)  # bound methods reject attributes, so wrap
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)

    wrapper._background = True
    return wrapper


class Module:
    id = ""
    title = ""
    description = ""
    optional = True  # whether the user may switch it off
    order = 100      # load order; lower first
    migrations: tuple = ()

    def __init__(self, ctx: "Context"):
        self.ctx = ctx

    @property
    def db(self):
        return self.ctx.db

    def api(self) -> dict:
        """Method name -> callable taking keyword arguments, returning JSON-able data."""
        return {}

    def start(self) -> None:
        """Called once after every module has been created."""

    def shutdown(self) -> None:
        pass


@dataclass
class Context:
    db: object
    events: object
    settings: object
    secrets: object
    data_dir: Path
    services: dict = field(default_factory=dict)

    def emit(self, topic: str, payload: dict | None = None) -> None:
        self.events.emit(topic, payload)


def discover_builtin() -> list[type[Module]]:
    import newton.modules as package

    found = []
    for info in pkgutil.iter_modules(package.__path__):
        try:
            mod = importlib.import_module(f"newton.modules.{info.name}")
        except Exception:
            log.exception("could not import built-in module %s", info.name)
            continue
        found.extend(_module_classes(mod))
    return found


def discover_plugins(directory: Path, enabled: list[str]) -> list[type[Module]]:
    """User plugins run arbitrary Python, so only the explicitly enabled ones load."""
    found = []
    for name in enabled:
        if not name.isidentifier():
            continue
        entry = directory / name / "__init__.py"
        if not entry.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location(
                f"newton_plugin_{name}", entry, submodule_search_locations=[str(entry.parent)]
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        except Exception:
            log.exception("plugin %s failed to load", name)
            continue
        found.extend(_module_classes(mod))
    return found


def _module_classes(mod) -> list[type[Module]]:
    return [
        obj
        for _, obj in inspect.getmembers(mod, inspect.isclass)
        if issubclass(obj, Module) and obj is not Module and obj.id
        and obj.__module__.startswith(mod.__name__)
    ]


class Registry:
    def __init__(self, ctx: Context, classes: list[type[Module]]):
        self.ctx = ctx
        self.available = sorted(classes, key=lambda c: (c.order, c.id))
        self.modules: dict[str, Module] = {}
        self.methods: dict = {}
        disabled = set(ctx.settings.get("modules.disabled"))
        for cls in self.available:
            if cls.optional and cls.id in disabled:
                continue
            try:
                ctx.db.migrate(cls.id, cls.migrations)
                module = cls(ctx)
                for name, func in module.api().items():
                    self.methods[f"{cls.id}.{name}"] = func
                self.modules[cls.id] = module
            except Exception:
                log.exception("module %s failed to start", cls.id)
        for module in list(self.modules.values()):
            try:
                module.start()
            except Exception:
                log.exception("module %s failed in start()", module.id)

    def describe(self) -> list[dict]:
        return [
            {
                "id": c.id,
                "title": c.title,
                "description": c.description,
                "optional": c.optional,
                "enabled": c.id in self.modules,
            }
            for c in self.available
        ]

    def is_background(self, method: str) -> bool:
        return getattr(self.methods.get(method), "_background", False)

    def call(self, method: str, params: dict | None = None):
        func = self.methods.get(method)
        if func is None:
            raise ApiError(f"Unknown or disabled feature: {method}")
        params = params or {}
        try:
            # STRING: never evaluate annotations. A module with a method called
            # "list" would otherwise turn `list | None` into an error on every call.
            inspect.signature(func, annotation_format=annotationlib.Format.STRING).bind(**params)
        except TypeError as exc:
            raise ApiError(f"Bad parameters for {method}: {exc}") from None
        return func(**params)

    def shutdown(self) -> None:
        for module in self.modules.values():
            try:
                module.shutdown()
            except Exception:
                log.exception("module %s failed to shut down", module.id)
