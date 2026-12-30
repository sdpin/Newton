"""Companion, mascot QML, capture and IPC, all offscreen and in a temporary home."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
_SANDBOX = tempfile.TemporaryDirectory(prefix="newton-desktop-")
_ENV = {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
        "NEWTON_HOME": _SANDBOX.name, "XDG_RUNTIME_DIR": _SANDBOX.name}


def _child_env():
    env = {**os.environ, **_ENV, "PYTHONPATH": str(ROOT)}
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        env.pop(name, None)
    return env


class DesktopTest(unittest.TestCase):
    def test_in_an_isolated_process(self):
        # Qt reads its platform once per process, so the real checks run in a child.
        result = subprocess.run([sys.executable, __file__], env=_child_env(),
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def _child():
    from newton import runtime

    runtime.prepare()
    import threading

    from PySide6.QtCore import QCoreApplication, QEventLoop, QObject, QPoint, Qt, QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuick import QQuickWindow  # noqa: F401  (types the QML roots)
    from PySide6.QtTest import QTest

    from newton import bootstrap
    from newton.core.secrets import SecretStore
    from newton.desktop import app as desktop_app
    from newton.desktop import ipc
    from newton.desktop.capture import Capturer
    from newton.desktop.companion import Companion

    # Required before the application exists once QtWebEngine has been imported.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QGuiApplication(sys.argv[:1])
    owner = QObject()  # keeps test objects alive until Qt has finished with them

    def wait(until=lambda: False, ms=3000):
        for _ in range(ms // 20):
            if until():
                return True
            loop = QEventLoop()
            QTimer.singleShot(20, loop.quit)
            loop.exec()
        return until()

    class CompanionTest(unittest.TestCase):
        def setUp(self):
            home = tempfile.TemporaryDirectory()
            self.addCleanup(home.cleanup)
            self.desktop = mock.Mock()
            self.desktop.appearance_theme.return_value = "dark"
            self.desktop.appearance.return_value = {"system_theme": "dark", "reduced_motion": False}
            self.ctx, self.registry = bootstrap.build(
                Path(home.name), secrets=SecretStore(tool=None), desktop=self.desktop)
            self.addCleanup(self.registry.shutdown)
            self.c = Companion(self.ctx, self.registry, self.desktop)
            self.addCleanup(self.c.close)

        def load(self):
            self.assertTrue(self.c.load())
            self.warnings = []
            self.c.engine.warnings.connect(self.warnings.extend)
            return self.c.engine.rootObjects()

        def test_moods(self):
            chat = {"conversation_id": 1}
            self.assertEqual(self.c.mood, "idle")
            self.c._on_event("chat.started", chat)
            self.assertEqual(self.c.mood, "thinking")
            self.c._on_event("chat.delta", chat)
            self.assertEqual(self.c.mood, "responding")
            self.c.set_capturing(True)
            self.assertEqual(self.c.mood, "listening")
            self.c.set_capturing(False)
            self.c._on_event("chat.done", chat)
            self.c._sleep()
            self.assertEqual(self.c.mood, "sleeping")
            self.c.togglePanel()
            self.assertEqual(self.c.mood, "idle")
            self.c.closePanel()
            self.c._on_event("tasks.completed", {})
            self.assertEqual(self.c.mood, "celebrating")
            self.c._calm()
            self.assertEqual(self.c.mood, "idle")

        def test_timer_and_tasks(self):
            self.c.timerToggle()
            self.assertTrue(self.c.timerRunning)
            self.assertEqual(self.c.mood, "sleeping")
            self.c.timerToggle()
            self.assertTrue(self.c.timerActive)
            self.assertFalse(self.c.timerRunning)
            self.c.timerToggle()
            self.assertTrue(self.c.timerRunning)
            self.c.timerStop()
            self.assertFalse(self.c.timerActive)
            self.registry.call("focus.skip", {})
            self.c.refresh()
            self.assertEqual((self.c.timerText, self.c.timerLabel), ("05:00", "Short break"))
            task = self.registry.call("tasks.add", {"title": "Optics"})
            self.c.refresh()
            self.c.completeTask(task["id"])
            self.assertEqual(self.c.tasks, [])
            self.assertTrue(wait(lambda: self.c.mood == "celebrating"))

        def test_actions(self):
            for action, called in ((self.c.capture, self.desktop.capture),
                                   (self.c.lensSearch, self.desktop.lens_search),
                                   (self.c.quit, self.desktop.quit)):
                action()
                called.assert_called_once_with()
            self.c.openApp("home")
            self.desktop.open_route.assert_called_with("home")
            self.c.ask("why is the sky blue")  # no provider configured
            self.desktop.open_route.assert_called_with("settings/providers")
            self.c.toggleMascot()
            self.assertFalse(self.c.mascotVisible)
            self.c.toggleMascot()
            self.assertTrue(self.c.mascotVisible)

        def test_qml_fullscreen_layer_and_drag(self):
            mascot, panel = self.load()
            self.c.togglePanel()
            self.assertTrue(wait(panel.isVisible))

            def layer():
                from PySide6.QtQml import QQmlExpression, qmlContext
                expression = QQmlExpression(
                    qmlContext(mascot), mascot, "LayerShell.Window.layer === LayerShell.Window.LayerTop")
                return expression.evaluate()[0]

            self.assertTrue(layer())
            self.ctx.settings.set("mascot.hide_in_fullscreen", False)
            self.assertTrue(wait(lambda: not layer()))
            self.c.closePanel()

            side = mascot.width()
            left = Qt.MouseButton.LeftButton
            none = Qt.KeyboardModifier.NoModifier
            QTest.mousePress(mascot, left, none, QPoint(20, 20))
            QTest.mouseMove(mascot, QPoint(60, 60))
            self.assertTrue(mascot.property("dragging"))
            mascot.resize(1000, 700)  # what the compositor does once all edges are anchored
            wait(ms=60)
            QTest.mouseMove(mascot, QPoint(520, 420))
            QTest.mouseRelease(mascot, left, none, QPoint(520, 420))
            self.assertEqual((mascot.width(), mascot.property("dragging")), (side, False))
            self.assertEqual(self.ctx.settings.get("mascot.margin_right"), 1000 - 500 - side)
            self.assertEqual(self.ctx.settings.get("mascot.margin_bottom"), 700 - 400 - side)
            self.assertEqual([w.toString() for w in self.warnings], [])

    class CaptureTest(unittest.TestCase):
        def run_fake(self, body):
            folder = tempfile.TemporaryDirectory()
            self.addCleanup(folder.cleanup)
            program = Path(folder.name) / "spectacle"
            program.write_text('#!/bin/sh\nfor last; do :; done\n' + body + "\n")
            program.chmod(0o700)
            events, failures, results = [], [], []
            capturer = Capturer(lambda: events.append("hide"), lambda: events.append("restore"),
                                owner, program=str(program))
            capturer.failed.connect(failures.append)
            self.assertTrue(capturer.capture(results.append, 0))
            self.assertFalse(capturer.capture(results.append, 0))  # one at a time
            self.assertTrue(wait(lambda: results))
            self.assertEqual(events, ["hide", "restore"])
            self.assertFalse(capturer.busy)
            self.assertEqual(list(Path(_SANDBOX_DIR, "newton").glob("capture-*")), [])
            return results, failures

        def test_success_cancel_and_failure(self):
            self.assertEqual(self.run_fake('printf PNG > "$last"'), ([b"PNG"], []))
            self.assertEqual(self.run_fake("exit 0"), ([None], []))
            results, failures = self.run_fake('printf x > "$last"; exit 1')
            self.assertEqual((results, len(failures)), ([None], 1))

        def test_missing_program(self):
            capturer, failures = Capturer(program="no-such-spectacle"), []
            capturer.failed.connect(failures.append)
            self.assertFalse(capturer.capture(lambda data: None))
            self.assertEqual(len(failures), 1)

    class NotifyTest(unittest.TestCase):
        def test_tray_is_only_touched_on_the_ui_thread(self):
            home = tempfile.TemporaryDirectory()
            self.addCleanup(home.cleanup)
            built = bootstrap.build(Path(home.name), secrets=SecretStore(tool=None))
            self.addCleanup(built[1].shutdown)
            with mock.patch.object(desktop_app.bootstrap, "build", return_value=built), \
                    mock.patch.object(desktop_app.webview, "WebHost"):
                desktop = desktop_app.DesktopApp(app)
            self.addCleanup(desktop.bridge.close)
            threads = []
            desktop.tray = mock.Mock()
            desktop.tray.showMessage.side_effect = lambda *_: threads.append(threading.current_thread())
            worker = threading.Thread(target=desktop.notify, args=("Focus", "Done"))
            worker.start()
            worker.join()
            self.assertEqual(threads, [])  # queued, not run on the worker
            self.assertTrue(wait(lambda: threads))
            self.assertEqual(threads, [threading.main_thread()])
            self.assertEqual(desktop.tray.showMessage.call_args.args[:2], ("Focus", "Done"))

    class IpcTest(unittest.TestCase):
        def test_commands(self):
            server, received = ipc.Server(), []
            server.received.connect(received.append)
            self.assertTrue(server.listen())
            self.addCleanup(server.close)
            for command in sorted(ipc.COMMANDS):
                self.assertTrue(ipc.send(command))
                self.assertTrue(wait(lambda: received and received[-1] == command), command)
            count = len(received)
            ipc.send("rm -rf")
            wait(ms=200)
            self.assertEqual(len(received), count)
            for command in ("panel", "toggle-mascot"):
                subprocess.run([sys.executable, str(ROOT / "bin" / "newton-ctl"), command],
                               check=True, timeout=10)
                self.assertTrue(wait(lambda: received[-1] == command))

    _SANDBOX_DIR = os.environ["XDG_RUNTIME_DIR"]
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(case)
                               for case in (CompanionTest, CaptureTest, NotifyTest, IpcTest))
    ok = unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()
    del app
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(_child())
