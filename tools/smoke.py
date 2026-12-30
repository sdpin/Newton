"""Headless UI check: render each page with the real bridge, report JS errors, save PNGs.

    python tools/smoke.py OUTDIR [route ...]
Uses a throwaway data directory and never touches the screen, keyring or network.
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["NEWTON_HOME"] = tempfile.mkdtemp(prefix="newton-smoke-")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from newton import runtime  # noqa: E402

runtime.prepare()

from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from newton import bootstrap  # noqa: E402
from newton.core.secrets import SecretStore  # noqa: E402
from newton.desktop import webview  # noqa: E402
from newton.desktop.app import process_image  # noqa: E402
from newton.desktop.bridge import Bridge  # noqa: E402


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    webview._Page.javaScriptConsoleMessage = (
        lambda self, level, message, line, source: errors.append(f"{source}:{line} {message}")
        if level != self.JavaScriptConsoleMessageLevel.InfoMessageLevel else None)
    webview.register_scheme()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    ctx, registry = bootstrap.build(secrets=SecretStore(tool=None), image_processor=process_image)
    bridge = Bridge(registry, ctx.events)
    ctx.settings.set("onboarding.done", not any(r.startswith("welcome") for r in sys.argv[2:]))
    host = webview.WebHost(bridge, ctx.services["attachments"])
    routes = sys.argv[2:] or ["home", "chat", "tasks", "focus", "study", "calendar", "notes",
                              "pdf", "research", "settings"]
    window = webview.MainWindow(host, "home", "dark", lambda: None)
    window.resize(1200, 760)
    window.show()
    wait(2500)
    print("modules:", ", ".join(registry.modules))
    for route in routes:
        before = len(errors)
        window.navigate(route)
        wait(900)
        window.grab().save(str(out / f"{route.replace('/', '-')}.png"))
        print(f"{route}: {len(errors) - before} new errors")
    for line in errors[:25]:
        print("  ERR", line[:300])
    window.close()
    registry.shutdown()
    bridge.close()
    del window, app


if __name__ == "__main__":
    main()
