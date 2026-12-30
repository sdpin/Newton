"""One running Newton per user. A second launch just sends it a command.

That is also how global shortcuts work: KDE runs `newton --capture`.
"""

import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

COMMANDS = {"show", "capture", "lens", "panel", "quit", "toggle-mascot"}
MAX_BYTES = 256


def socket_name() -> str:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    suffix = os.environ.get("NEWTON_INSTANCE", "newton")
    if runtime and os.path.isdir(runtime):
        return os.path.join(runtime, f"{suffix}.sock")
    return f"{suffix}-{os.getuid()}"


def send(command: str, timeout_ms: int = 1500) -> bool:
    """Deliver a command to a running instance. False if none is running."""
    socket = QLocalSocket()
    socket.connectToServer(socket_name())
    if not socket.waitForConnected(timeout_ms):
        return False
    socket.write(command.encode() + b"\n")
    socket.waitForBytesWritten(timeout_ms)
    socket.disconnectFromServer()
    return True


class Server(QObject):
    received = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._accept)

    def listen(self) -> bool:
        name = socket_name()
        if self._server.listen(name):
            return True
        QLocalServer.removeServer(name)  # stale socket left by a crash
        return self._server.listen(name)

    def _accept(self):
        while socket := self._server.nextPendingConnection():
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket):
        if not socket.canReadLine():
            if socket.bytesAvailable() > MAX_BYTES:
                socket.abort()
            return
        command = bytes(socket.readLine(MAX_BYTES)).decode("ascii", "ignore").strip()
        if command in COMMANDS:
            self.received.emit(command)

    def close(self):
        self._server.close()
