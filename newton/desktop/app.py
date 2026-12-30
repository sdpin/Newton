"""The running application: tray, mascot, main window, capture and IPC."""

import logging
import logging.handlers
import shutil
import signal
import sys

from PySide6.QtCore import (
    QBuffer,
    QByteArray,
    QIODevice,
    QLockFile,
    QObject,
    QProcess,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QImage, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from newton import bootstrap, paths
from newton.core.attachments import sniff
from newton.core.registry import ApiError
from newton.desktop import integration, ipc, webview
from newton.desktop.bridge import Bridge
from newton.desktop.capture import Capturer
from newton.desktop.companion import Companion

log = logging.getLogger(__name__)

MAX_EDGE = 2560
MAX_PNG_BYTES = 4 * 1024 * 1024
RELEASE_WINDOW_AFTER_MS = 5 * 60 * 1000


def process_image(data: bytes):
    """Decode, bound the size and re-encode. Returns (bytes, mime, width, height)."""
    sniff(data)
    image = QImage.fromData(data)
    if image.isNull():
        raise ApiError("That image could not be decoded.")
    if max(image.width(), image.height()) > MAX_EDGE:
        image = image.scaled(MAX_EDGE, MAX_EDGE, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)

    def encode(img, fmt, quality=-1):
        raw = QByteArray()
        buffer = QBuffer(raw)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buffer, fmt, quality)
        return bytes(raw)

    png = encode(image, "PNG")
    if len(png) <= MAX_PNG_BYTES:
        return png, "image/png", image.width(), image.height()
    flat = QImage(image.size(), QImage.Format.Format_RGB32)
    flat.fill(QColor("white"))  # JPEG has no alpha
    painter = QPainter(flat)
    painter.drawImage(0, 0, image)
    painter.end()
    return encode(flat, "JPG", 90), "image/jpeg", flat.width(), flat.height()


def setup_logging(verbose: bool):
    handler = logging.handlers.RotatingFileHandler(
        paths.state_dir() / "newton.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handlers = [handler] + ([logging.StreamHandler()] if verbose else [])
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO, handlers=handlers,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # HTTP client libraries can log request details at debug level.
    for noisy in ("httpx", "httpx2", "httpcore", "httpcore2", "anthropic"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class DesktopApp(QObject):
    """Also the "desktop" service that modules call into."""

    # Modules notify from worker threads; the tray may only be touched on the UI thread.
    _notification = Signal(str, str)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self._notification.connect(self._show_notification, Qt.ConnectionType.QueuedConnection)
        self.window = None
        self.companion = None
        self.ctx, self.registry = bootstrap.build(image_processor=process_image, desktop=self)
        self.bridge = Bridge(self.registry, self.ctx.events, self)
        self.web = webview.WebHost(self.bridge, self.ctx.services["attachments"], self)
        self.capturer = Capturer(self._hide_for_capture, self._restore_after_capture, self)
        self.capturer.failed.connect(lambda message: self.notify("Screen capture", message))
        self._window_was_visible = False
        self._release = QTimer(self, interval=RELEASE_WINDOW_AFTER_MS, singleShot=True,
                               timeout=self._release_window)
        self.server = ipc.Server(self)
        self.server.received.connect(self.remote_command)
        self.tray = None

    def start(self):
        if not self.server.listen():
            log.warning("IPC socket unavailable; shortcuts will not reach this instance")
        self._make_tray()
        self.companion = Companion(self.ctx, self.registry, self, self)
        if self.app.platformName().startswith("wayland"):
            if not self.companion.load():
                log.warning("mascot unavailable (is layer-shell-qt installed?)")
        else:
            log.warning("mascot needs a Wayland session; use the tray icon")

    def _make_tray(self):
        self.tray = QSystemTrayIcon(QIcon(str(integration.icon_path())), self)
        menu = QMenu()
        for label, slot in (
            ("Ask about screen", self.capture),
            ("Search selection on Google Lens", self.lens_search),
            ("Quick panel", lambda: self.command("panel")),
            ("Open Newton", lambda: self.open_route("home")),
            ("Show or hide mascot", lambda: self.command("toggle-mascot")),
            (None, None),
            ("Quit", self.quit),
        ):
            if label is None:
                menu.addSeparator()
                continue
            action = QAction(label, menu)
            action.triggered.connect(lambda _=False, run=slot: run())
            menu.addAction(action)
        self.tray.setContextMenu(menu)
        self._menu = menu
        self.tray.setToolTip("Newton")
        self.tray.activated.connect(
            lambda reason: self.open_route("home")
            if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

    # -- commands (IPC, tray, mascot) ---------------------------------------
    def remote_command(self, name: str):
        """A command from outside: a global shortcut or newton-ctl."""
        if name in integration.SHORTCUTS:
            self.ctx.emit("app.shortcut", {"name": name})
        self.command(name)

    def command(self, name: str):
        if name == "show":
            self.open_route(None)
        elif name == "capture":
            self.capture()
        elif name == "lens":
            self.lens_search()
        elif name == "panel" and self.companion:
            self.companion.togglePanel()
        elif name == "toggle-mascot" and self.companion:
            self.companion.toggleMascot()
        elif name == "quit":
            self.quit()

    # -- window ---------------------------------------------------------------
    def open_route(self, route: str | None):
        self._release.stop()
        if self.window is None:
            self.window = webview.MainWindow(
                self.web, route or "home", self.appearance_theme(), self._release.start)
        elif route:
            self.window.navigate(route)
        self.window.show()
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.window.raise_()
        self.window.activateWindow()

    def _release_window(self):
        """A closed window's renderer is freed after a while; this laptop has no swap."""
        if self.window is not None and not self.window.isVisible():
            self.window.deleteLater()
            self.window = None

    # -- capture ----------------------------------------------------------------
    def _hide_for_capture(self):
        self._window_was_visible = bool(self.window and self.window.isVisible())
        if self.window:
            self.window.hide()
        if self.companion:
            self.companion.set_panel(False)
            self.companion.set_capturing(True)

    def _restore_after_capture(self):
        if self._window_was_visible and self.window:
            self.window.show()
        if self.companion:
            self.companion.set_capturing(False)

    def _capture_delay(self):
        configured = int(self.ctx.settings.get("capture.delay_ms"))
        # A closing normal window animates for longer than our layer surfaces.
        return max(configured, 500) if self.window and self.window.isVisible() else configured

    def capture(self):
        def done(data):
            if not data:
                return
            chat = self.registry.modules.get("chat")
            if chat is None:
                self.notify("Newton", "Turn the Chat feature on to ask about your screen.")
                return
            try:
                chat.add_attachment(data)
            except ApiError as exc:
                self.notify("Newton", str(exc))
                return
            existing = self.window is not None
            self.open_route(None if existing else "chat")
            if existing:
                self.ctx.emit("app.capture_ready")

        self.capturer.capture(done, self._capture_delay())

    def lens_search(self):
        if "lens" not in self.registry.modules:
            self.notify("Google Lens", "Google Lens is switched off in Settings > Features.")
            return
        try:
            from newton.desktop import lens
        except ImportError:
            self.notify("Newton", "Google Lens search is not available in this build.")
            return

        def done(data):
            if not data:
                return
            try:
                result = lens.search(data, lambda url: QDesktopServices.openUrl(QUrl(url)))
                if result == lens.PASTE_NEEDED:
                    self.notify("Google Lens", result)
            except ApiError as exc:
                self.notify("Google Lens", str(exc))
            except Exception:
                log.exception("lens search failed")
                self.notify("Google Lens", "The search could not be started.")

        self.capturer.capture(done, self._capture_delay())

    # -- services used by modules ------------------------------------------------
    def appearance_theme(self) -> str:
        theme = self.ctx.settings.get("theme")
        return self.appearance()["system_theme"] if theme == "system" else theme

    def appearance(self) -> dict:
        scheme = self.app.styleHints().colorScheme()
        return {
            "system_theme": "light" if scheme == Qt.ColorScheme.Light else "dark",
            "reduced_motion": not self.app.isEffectEnabled(Qt.UIEffect.UI_General),
        }

    def setting_changed(self, key, value):
        if key == "startup.autostart":
            integration.set_autostart(value)

    def notify(self, title: str, body: str):
        """Safe to call from any thread."""
        self._notification.emit(title, body)

    @Slot(str, str)
    def _show_notification(self, title: str, body: str):
        if self.tray:
            self.tray.showMessage(title, body, QIcon(str(integration.icon_path())), 6000)

    def open_shortcut_settings(self) -> bool:
        for program in ("systemsettings", "kcmshell6"):
            if shutil.which(program):
                return QProcess.startDetached(program, ["kcm_keys"])[0]
        return False

    def open_path(self, path: str):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def restart(self):
        from newton.runtime import ROOT

        self.server.close()
        QProcess.startDetached(str(ROOT / "bin" / "newton"), ["show", "--wait"])
        self.quit()

    def quit(self):
        QTimer.singleShot(0, self.app.quit)

    def shutdown(self):
        self.server.close()
        if self.companion:
            self.companion.close()
        if self.window:
            self.window.close()
            self.window = None
        self.registry.shutdown()
        self.bridge.close()


def run(command: str = "show", hidden: bool = False, verbose: bool = False) -> int:
    """Start the primary instance (or hand `command` to the one already running)."""
    setup_logging(verbose)
    lock = QLockFile(str(paths.cache_dir() / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        if ipc.send(command):
            return 0
        print("Newton is running but not responding.", file=sys.stderr)
        return 1

    webview.register_scheme()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Newton")
    app.setDesktopFileName(integration.APP_ID)
    app.setWindowIcon(QIcon(str(integration.icon_path())))
    app.setQuitOnLastWindowClosed(False)

    desktop = DesktopApp(app)
    desktop.start()

    # Let Ctrl+C and SIGTERM stop the event loop cleanly.
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: app.quit())
    heartbeat = QTimer(interval=250, timeout=lambda: None)  # lets Python see signals
    heartbeat.start()

    if command != "show":
        QTimer.singleShot(400, lambda: desktop.command(command))
    elif not hidden and (desktop.ctx.settings.get("startup.open_window")
                         or not desktop.ctx.settings.get("onboarding.done")):
        desktop.open_route("home")

    code = app.exec()
    desktop.shutdown()
    lock.unlock()
    return code
