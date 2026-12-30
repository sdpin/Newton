"""Select a region of the screen with KDE's Spectacle.

Cancelling (Esc) exits 0 and writes no file, so success means "a non-empty file
exists". `-i` keeps an already-running Spectacle from swallowing the request.
"""

import os
import shutil
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from newton import paths


def capture_dir() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and os.path.isdir(runtime):
        return paths.private_dir(Path(runtime) / "newton")  # tmpfs, private, cleared at logout
    return paths.private_dir(paths.cache_dir() / "captures")


def spectacle_args(output: Path, delay_ms: int) -> list:
    return ["-i", "-b", "-n", "-r", "-k", "-d", str(max(0, int(delay_ms))), "-o", str(output)]


class Capturer(QObject):
    """One selection at a time. `done(bytes)` or `done(None)` when cancelled."""

    failed = Signal(str)

    def __init__(self, hide_windows=lambda: None, restore_windows=lambda: None, parent=None,
                 program: str = "spectacle"):
        super().__init__(parent)
        self._hide = hide_windows
        self._restore = restore_windows
        self.program = shutil.which(program) or ""
        self._process = None

    @property
    def busy(self) -> bool:
        return self._process is not None

    def capture(self, done, delay_ms: int = 250) -> bool:
        """Start a selection. Returns False if one is already open or Spectacle is missing."""
        if self.busy:
            return False
        if not self.program:
            self.failed.emit("Spectacle is not installed (sudo pacman -S spectacle).")
            return False
        output = capture_dir() / f"capture-{uuid.uuid4().hex}.png"
        process = QProcess(self)
        self._process = process
        self._hide()

        def finish(data):
            if self._process is not process:
                return
            self._process = None
            output.unlink(missing_ok=True)
            process.deleteLater()
            self._restore()
            done(data)

        def finished(code, status):
            ok = status == QProcess.ExitStatus.NormalExit and code == 0
            data = output.read_bytes() if ok and output.is_file() else b""
            if not ok:
                self.failed.emit("Screen capture failed.")
            finish(data or None)

        def errored(error):
            if error == QProcess.ProcessError.FailedToStart:
                self.failed.emit("Could not start Spectacle.")
                finish(None)

        process.finished.connect(finished)
        process.errorOccurred.connect(errored)
        # Give the compositor a moment to unmap our windows before the screen is grabbed.
        QTimer.singleShot(50, lambda: process.start(self.program, spectacle_args(output, delay_ms)))
        return True
