"""Click through the real interface, headless, against the fake AI provider.

    .venv/bin/python tools/ui_e2e.py [OUTDIR]

Go through first-run setup, connect your own key, ask with a screenshot, save the answer to notes, bookmark
it, add a task and start the focus timer. Throwaway data, in-memory key store.
"""

import base64
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import e2e  # noqa: E402  (sets a throwaway NEWTON_HOME and offscreen Qt)
import fake_ai  # noqa: E402

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from newton import bootstrap, runtime  # noqa: E402
from newton.core.secrets import SecretStore  # noqa: E402

runtime.prepare()

from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from newton.desktop import webview  # noqa: E402
from newton.desktop.app import process_image  # noqa: E402
from newton.desktop.bridge import Bridge  # noqa: E402

HELPERS = """
window.$t = (sel, text) => [...document.querySelectorAll(sel)].find((e) => e.textContent.trim() === text);
window.$set = (el, value) => { el.value = value;
  el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); };
"""


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="newton-ui-"))
    out.mkdir(parents=True, exist_ok=True)
    server = fake_ai.serve(port=0, delay=0.001)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    webview._Page.javaScriptConsoleMessage = (
        lambda self, level, message, line, source: errors.append(f"{source}:{line} {message}")
        if level != self.JavaScriptConsoleMessageLevel.InfoMessageLevel else None)
    webview.register_scheme()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    ctx, registry = bootstrap.build(secrets=SecretStore(tool=None), image_processor=process_image)
    bridge = Bridge(registry, ctx.events)
    host = webview.WebHost(bridge, ctx.services["attachments"])
    window = webview.MainWindow(host, "home", "dark", lambda: None)
    window.resize(1200, 760)
    window.show()
    wait(2500)
    page = window.findChild(webview.QWebEngineView).page()

    def js(code):
        result = []
        page.runJavaScript(code, lambda value: result.append(value))
        end = time.time() + 5
        while not result and time.time() < end:
            wait(20)
        return result[0] if result else None

    def until(condition, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            if js(f"!!({condition})"):
                return
            wait(100)
        raise AssertionError(f"timed out waiting for: {condition}")

    def go(route, ready):
        window.navigate(route)
        until(ready)
        js(HELPERS)
        wait(300)

    failed = 0

    def step(name, action):
        nonlocal failed
        try:
            action()
            print(f"PASS {name}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {name}: {exc}")
        window.grab().save(str(out / (name.split()[0] + ".png")))

    def fill_connect():
        js("$set(document.querySelector('.connect-card select[aria-label=Provider]'), 'custom')")
        js(f"$set(document.querySelector('.connect-card input[placeholder=\"https://example.com/v1\"]'),"
           f" 'http://127.0.0.1:{server.server_port}/v1')")
        js("$set(document.querySelector('.connect-card input[type=password]'), 'my-own-key')")
        js("$t('.connect-card button', 'List models').click()")
        until("document.querySelector('.connect-card select[aria-label=Model] option')")
        js("$t('.connect-card button', 'Save').click()")

    def connect():
        go("settings/providers", "document.querySelector('.connect-card')")
        fill_connect()
        until("document.querySelector('.list li')")

    def first_run():
        until("document.querySelector('.welcome')")
        js(HELPERS)
        js("$t('.welcome button', '18 or older').click()")
        until("document.querySelector('.welcome .mascot-card')")
        js("$t('.welcome .mascot-card span', 'Mochi').closest('button').click()")
        until("document.querySelector('.mascot-card[aria-pressed=true]')?.textContent === 'Mochi'")
        window.grab().save(str(out / "first-run-mascot.png"))
        js("$t('.welcome button', 'Next').click()")
        until("document.querySelector('.welcome .connect-card')")
        window.grab().save(str(out / "first-run-provider.png"))
        fill_connect()
        until("document.querySelector('.shortcut-check')")
        ctx.emit("app.shortcut", {"name": "panel"})
        until("document.querySelector('.shortcut-check.ok')")
        window.grab().save(str(out / "first-run-shortcuts.png"))
        js("$t('.welcome button', 'Look around first').click()")
        until("document.querySelector('.view[data-view=home]')")
        assert ctx.settings.get("onboarding.done") and ctx.settings.get("onboarding.age") == "adult"

    def under_18():
        ctx.settings.set("onboarding.age", "under18")
        go("settings/providers", "document.querySelector('.connect-card select[aria-label=Provider]')")
        offered = js("[...document.querySelector('.connect-card select[aria-label=Provider]').options]"
                     ".map((o) => o.value).join()")
        assert offered == "anthropic,openai,custom,ollama", f"offered: {offered}"
        ctx.settings.set("onboarding.age", "adult")

    def ask():
        go("chat", "document.querySelector('.composer textarea')")
        data = base64.b64encode(e2e.tiny_png(320, 180)).decode()
        js(f"Newton.api('chat.attach', {{data_b64: '{data}', name: 'q.png'}})")
        until("document.querySelector('.composer .tray figure')")
        js("$set(document.querySelector('.composer textarea'), 'Solve this question')")
        js("$t('.composer button', 'Send').click()")
        until("document.querySelector('.turn.assistant .turn-actions')", 20)
        assert js("document.querySelector('.turn.assistant').textContent.includes('1 image')"), "image not sent"
        assert js("!!document.querySelector('.turn.assistant .katex')"), "maths not rendered"
        assert not js("document.querySelector('.turn.assistant').textContent.includes('<!--')"), "tag shown"

    def keep():
        js("document.querySelector('.turn-actions button[title=\"Save to notes\"]').click()")
        js("document.querySelector('.turn-actions button[title=\"Bookmark\"]').click()")
        wait(600)
        assert registry.call("notes.list"), "note not saved"
        assert registry.call("chat.bookmarks"), "bookmark not saved"

    def task():
        go("tasks", "document.querySelector('input[placeholder=\"What needs doing?\"]')")
        js("$set(document.querySelector('input[placeholder=\"What needs doing?\"]'), 'Rotation: 20 problems')")
        js("$t('button', 'Add task').click()")
        until("document.body.textContent.includes('Rotation: 20 problems')")

    def focus():
        go("focus", "$t === undefined ? document.querySelector('#main button') : document.querySelector('#main button')")
        js("$t('#main button', 'Start').click()")
        end = time.time() + 5
        while not registry.call("focus.state")["running"] and time.time() < end:
            wait(100)
        assert registry.call("focus.state")["running"], "timer did not start"
        registry.call("focus.stop")

    def mascot():
        go("settings/mascot", "document.querySelector('.mascot-card')")
        before = js("document.querySelector('.brand img').getAttribute('src')")
        js("$t('.mascot-card', 'Apple').click()")
        until(f"document.querySelector('.brand img').getAttribute('src') !== {before!r}")
        assert ctx.settings.get("mascot.preset") == "apple", "preset not saved"
        wait(400)

    for name, action in (("first-run setup", first_run), ("under-18 is not offered Gemini", under_18),
                         ("mascot preset changes", mascot), ("connect your own key", connect),
                         ("ask with a screenshot", ask), ("keep the answer", keep), ("task added", task),
                         ("focus started", focus)):
        step(name, action)
    for line in errors[:10]:
        print("  JS", line[:200])
    window.close()
    registry.shutdown()
    bridge.close()
    server.shutdown()
    del window, app
    return 1 if failed or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
