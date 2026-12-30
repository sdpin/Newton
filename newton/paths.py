"""Where Newton keeps things. NEWTON_HOME redirects everything (tests, portable use)."""

import os
from pathlib import Path


def _base(env: str, default: str, leaf: str) -> Path:
    root = os.environ.get("NEWTON_HOME")
    if root:
        return Path(root) / leaf
    value = os.environ.get(env, "")
    base = Path(value) if os.path.isabs(value) else Path.home() / default
    return base / "newton"


def data_dir() -> Path:
    return private_dir(_base("XDG_DATA_HOME", ".local/share", "data"))


def cache_dir() -> Path:
    return private_dir(_base("XDG_CACHE_HOME", ".cache", "cache"))


def state_dir() -> Path:
    return private_dir(_base("XDG_STATE_HOME", ".local/state", "state"))


def private_dir(path: Path) -> Path:
    """Create a directory only the owner can read: it holds study history and screenshots."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path
