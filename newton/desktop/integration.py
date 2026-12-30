"""Files that make KDE treat Newton as a real application.

The desktop entry gives it an identity for portals and notifications and registers
global shortcuts; the autostart entry is written only when the user asks for it.
"""

import os
import shutil
import subprocess
from pathlib import Path

from newton.runtime import ROOT

APP_ID = "io.github.newton.Companion"
SHORTCUTS = {"capture": "Meta+Alt+G", "lens": "Meta+Alt+F", "panel": "Meta+Alt+A"}
LABELS = {
    "capture": "Ask Newton about a screen region",
    "lens": "Search a screen region with Google Lens",
    "panel": "Open the Newton quick panel",
}


def _home(env: str, default: str) -> Path:
    value = os.environ.get(env, "")
    return Path(value) if os.path.isabs(value) else Path.home() / default


def desktop_file() -> Path:
    return _home("XDG_DATA_HOME", ".local/share") / "applications" / f"{APP_ID}.desktop"


def autostart_file() -> Path:
    return _home("XDG_CONFIG_HOME", ".config") / "autostart" / f"{APP_ID}.desktop"


def _quote(path: Path) -> str:
    """Quote a path for an Exec= line (Desktop Entry Specification)."""
    escaped = str(path).replace("\\", "\\\\\\\\")
    for char in ('"', "`", "$"):
        escaped = escaped.replace(char, "\\\\" + char)
    return f'"{escaped.replace("%", "%%")}"'


def icon_path(root: Path = ROOT) -> Path:
    return root / "newton" / "ui" / "mascot" / "idle.svg"


def desktop_entry(root: Path = ROOT) -> str:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Name=Newton",
        "GenericName=Study Companion",
        "Comment=Study companion for JEE preparation",
        f"Exec={_quote(root / 'bin' / 'newton')}",
        f"Icon={icon_path(root)}",
        "Terminal=false",
        "Categories=Education;",
        f"StartupWMClass={APP_ID}",
        f"Actions={';'.join(SHORTCUTS)};",
    ]
    for action, shortcut in SHORTCUTS.items():
        lines += [
            "",
            f"[Desktop Action {action}]",
            f"Name={LABELS[action]}",
            f"Exec={_quote(root / 'bin' / 'newton-ctl')} {action}",
            f"X-KDE-Shortcuts={shortcut}",
        ]
    return "\n".join(lines) + "\n"


def install_desktop_entry() -> Path:
    path = desktop_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(desktop_entry(), encoding="utf-8")
    if tool := shutil.which("kbuildsycoca6"):
        subprocess.run([tool], capture_output=True, timeout=60, check=False)
    return path


def set_autostart(enabled: bool) -> None:
    path = autostart_file()
    if not enabled:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\nType=Application\nName=Newton\n"
        f"Exec={_quote(ROOT / 'bin' / 'newton')} --hidden\n"
        f"Icon={icon_path()}\nTerminal=false\nX-KDE-autostart-phase=2\n",
        encoding="utf-8",
    )


def remove_all() -> None:
    autostart_file().unlink(missing_ok=True)
    desktop_file().unlink(missing_ok=True)
    if tool := shutil.which("kbuildsycoca6"):
        subprocess.run([tool], capture_output=True, timeout=60, check=False)
