"""Command line entry point: `newton [command]`."""

import argparse
import importlib.util
import shutil
import sys
import time

from newton import __version__, runtime


def check() -> int:
    """Report what this machine has. Exit status 1 if something required is missing."""
    runtime.prepare()
    missing = 0

    def report(label, ok, hint="", required=True):
        nonlocal missing
        missing += required and not ok
        mark = "ok     " if ok else ("MISSING" if required else "absent ")
        print(f"  {mark} {label}" + ("" if ok else f"  -> {hint}"))

    print(f"Newton {__version__}, Python {sys.version.split()[0]}")
    for module in ("PySide6.QtWidgets", "PySide6.QtWebEngineWidgets", "PySide6.QtQml"):
        try:
            importlib.import_module(module)
            report(module, True)
        except ImportError as exc:
            report(module, False, f"sudo pacman -S pyside6 qt6-webengine ({exc})")
    report("anthropic SDK (Claude provider)", bool(importlib.util.find_spec("anthropic")),
           "pip install -r requirements.txt", required=False)
    report("spectacle", bool(shutil.which("spectacle")), "sudo pacman -S spectacle")
    report("layer-shell-qt (mascot)",
           any(__import__("pathlib").Path(p).is_dir()
               for p in ("/usr/lib/qt6/qml/org/kde/layershell",)),
           "sudo pacman -S layer-shell-qt", required=False)
    report("secret-tool (API key storage)", bool(shutil.which("secret-tool")),
           "sudo pacman -S libsecret", required=False)
    return 1 if missing else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="newton", description="Newton study companion")
    parser.add_argument("command", nargs="?", default="show",
                        choices=["show", "capture", "lens", "panel", "toggle-mascot", "quit",
                                 "check", "install-desktop", "uninstall-desktop"])
    parser.add_argument("--hidden", action="store_true", help="start without opening the window")
    parser.add_argument("--verbose", "-v", action="store_true", help="log to the terminal")
    parser.add_argument("--wait", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    if args.command == "check":
        return check()
    runtime.prepare()
    if args.command in ("install-desktop", "uninstall-desktop"):
        from newton.desktop import integration

        if args.command == "install-desktop":
            print(f"Installed {integration.install_desktop_entry()}")
        else:
            integration.remove_all()
            print("Removed the desktop and autostart entries.")
        return 0
    if args.wait:
        time.sleep(1.5)  # restart: let the previous instance release its lock
    if args.command == "quit":
        from newton.desktop import ipc

        ipc.send("quit")
        return 0

    from newton.desktop.app import run

    return run(args.command, hidden=args.hidden, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
