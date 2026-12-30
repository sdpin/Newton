"""Assemble the application core. No Qt here, so tests can use it directly."""

from pathlib import Path

from newton import paths
from newton.ai.manager import AiManager
from newton.core.attachments import AttachmentStore, passthrough
from newton.core.db import Database
from newton.core.events import EventBus
from newton.core.registry import Context, Registry, discover_builtin, discover_plugins
from newton.core.secrets import SecretStore
from newton.core.settings import Settings


def build(data_dir: Path | None = None, *, secrets=None, image_processor=passthrough,
          desktop=None, ai=None, modules=None):
    """Return (context, registry)."""
    data_dir = Path(data_dir) if data_dir else paths.data_dir()
    db = Database(data_dir / "newton.sqlite3")
    events = EventBus()
    settings = Settings(db, events)
    ctx = Context(db=db, events=events, settings=settings,
                  secrets=secrets or SecretStore(), data_dir=data_dir)
    ctx.services["attachments"] = AttachmentStore(data_dir / "attachments", image_processor)
    ctx.services["ai"] = ai or AiManager(db, settings, ctx.secrets)
    if desktop is not None:
        ctx.services["desktop"] = desktop
    if modules is None:
        modules = discover_builtin() + discover_plugins(
            data_dir / "plugins", settings.get("plugins.enabled"))
    registry = Registry(ctx, modules)
    ctx.services["registry"] = registry
    return ctx, registry
