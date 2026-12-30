"""The main window: a locked-down QtWebEngine view of the local UI.

Model output is rendered as HTML, so the page is treated as hostile: everything is
served from our own `newton://` scheme, other requests are blocked, the CSP forbids
remote content, and links open in the user's browser instead of inside the app.
"""

import logging
import mimetypes
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QFile, QIODevice, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEnginePage, QWebEngineProfile, QWebEngineSettings, QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow

log = logging.getLogger(__name__)

SCHEME = b"newton"
WEB_ROOT = Path(__file__).resolve().parent.parent / "ui" / "web"
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
MIME = {".js": "text/javascript", ".css": "text/css", ".html": "text/html",
        ".svg": "image/svg+xml", ".woff2": "font/woff2", ".json": "application/json"}


def register_scheme() -> None:
    """Must run before the QApplication is created."""
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(
        QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.CorsEnabled
    )
    QWebEngineUrlScheme.registerScheme(scheme)


def resolve(path: str, attachments) -> Path | None:
    """Map a URL path to a file, refusing anything outside the allowed folders."""
    parts = [p for p in path.split("/") if p]
    if not parts:
        parts = ["index.html"]
    if any(p in (".", "..") or "\\" in p or "\0" in p for p in parts):
        return None
    if parts[0] == "attachment":
        return attachments.path(parts[1]) if len(parts) == 2 else None
    if parts[0] == "mascot":
        root = WEB_ROOT.parent / "mascot"
        parts = parts[1:]
    else:
        root = WEB_ROOT
    target = root.joinpath(*parts).resolve()
    return target if target.is_relative_to(root.resolve()) else None


class _SchemeHandler(QWebEngineUrlSchemeHandler):
    def __init__(self, attachments, parent=None):
        super().__init__(parent)
        self.attachments = attachments

    def requestStarted(self, job: QWebEngineUrlRequestJob):
        url = job.requestUrl()
        data, mime = None, "application/octet-stream"
        if url.host() == "app" and bytes(job.requestMethod()) == b"GET":
            path = url.path()
            if path == "/qwebchannel.js":
                resource = QFile(":/qtwebchannel/qwebchannel.js")
                if resource.open(QIODevice.OpenModeFlag.ReadOnly):
                    data, mime = bytes(resource.readAll()), "text/javascript"
            else:
                target = resolve(path, self.attachments)
                if target and target.is_file():
                    data = target.read_bytes()
                    mime = (MIME.get(target.suffix)
                            or mimetypes.guess_type(target.name)[0] or mime)
        if data is None:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        buffer = QBuffer(job)
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        # The header map is a multimap: each value must be a list, or PySide
        # splits a bare byte string into one header per character.
        job.setAdditionalResponseHeaders({
            QByteArray(b"Content-Security-Policy"): [QByteArray(CSP.encode())],
            QByteArray(b"X-Content-Type-Options"): [QByteArray(b"nosniff")],
        })
        job.reply(QByteArray(mime.encode()), buffer)


class _Interceptor(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        if info.requestUrl().scheme() not in ("newton", "data", "blob"):
            info.block(True)


class _Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, is_main_frame):
        if url.scheme() == "newton":
            return True
        clicked = kind == QWebEnginePage.NavigationType.NavigationTypeLinkClicked
        if clicked and url.scheme() in ("https", "http"):
            QDesktopServices.openUrl(url)
        return False

    def createWindow(self, _kind):
        # target=_blank: route through a throwaway page that only opens the browser.
        page = _Page(self.profile(), self)
        page.urlChanged.connect(lambda url: (QDesktopServices.openUrl(url)
                                             if url.scheme() in ("https", "http") else None,
                                             page.deleteLater()))
        return page

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            log.error("ui: %s (%s:%s)", message, source, line)
        else:
            log.debug("ui: %s (%s:%s)", message, source, line)


class WebHost:
    """Owns the profile (shared by every window) and builds main windows."""

    def __init__(self, bridge, attachments, parent=None):
        self.bridge = bridge
        self.profile = QWebEngineProfile(parent)  # no name: off the record, nothing cached
        self.handler = _SchemeHandler(attachments, self.profile)
        self.interceptor = _Interceptor(self.profile)
        self.profile.installUrlSchemeHandler(SCHEME, self.handler)
        self.profile.setUrlRequestInterceptor(self.interceptor)

    def create_view(self, parent=None, route: str = "home", theme: str = "dark"):
        view = QWebEngineView(parent)
        page = _Page(self.profile, view)
        channel = QWebChannel(page)
        channel.registerObject("bridge", self.bridge)
        page.setWebChannel(channel)
        page.setBackgroundColor(QColor("#181816" if theme != "light" else "#f8f7f3"))
        settings = page.settings()
        attr = QWebEngineSettings.WebAttribute
        for name, value in (
            (attr.LocalContentCanAccessRemoteUrls, False),
            (attr.LocalContentCanAccessFileUrls, False),
            (attr.PluginsEnabled, False),
            (attr.PdfViewerEnabled, False),
            (attr.JavascriptCanOpenWindows, False),
            (attr.FocusOnNavigationEnabled, True),
        ):
            settings.setAttribute(name, value)
        view.setPage(page)
        view.load(QUrl(f"newton://app/index.html#{route}"))
        return view


class MainWindow(QMainWindow):
    def __init__(self, host: WebHost, route: str, theme: str, on_close):
        super().__init__()
        self.setWindowTitle("Newton")
        self.resize(1200, 760)
        self.setMinimumSize(880, 560)
        self._on_close = on_close
        self.view = host.create_view(self, route, theme)
        self.setCentralWidget(self.view)

    def navigate(self, route: str):
        import json

        self.view.page().runJavaScript(f"window.Newton && Newton.go({json.dumps(route)})")

    def closeEvent(self, event):
        self._on_close()
        super().closeEvent(event)
