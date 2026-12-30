"""Make PySide6 importable whether it is installed system-wide or unpacked in .vendor/.

The vendored copy needs its two helper libraries loaded first. Doing it here with
ctypes keeps LD_LIBRARY_PATH out of the environment that child processes inherit.
"""

import ctypes
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / ".vendor" / "usr"


def prepare() -> None:
    lib = VENDOR / "lib"
    site = lib / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    if not site.is_dir():
        return  # system PySide6 is used
    for pattern in ("libshiboken6.abi3.so.*", "libpyside6.abi3.so.*", "libpyside6qml.abi3.so.*"):
        matches = sorted(lib.glob(pattern), key=lambda p: len(p.name))
        if matches:
            ctypes.CDLL(str(matches[0]), mode=ctypes.RTLD_GLOBAL)
    if str(site) not in sys.path:
        sys.path.insert(0, str(site))
