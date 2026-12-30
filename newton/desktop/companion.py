"""State behind the mascot and quick panel.

Reads the other modules through the registry, so it keeps working when a feature
is switched off.
"""

import base64
import datetime
import logging

from PySide6.QtCore import Property, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtQml import QQmlApplicationEngine
from shiboken6 import delete

from newton.core import mascots
from newton.core.registry import ApiError
from newton.runtime import ROOT

log = logging.getLogger(__name__)

QML = ROOT / "newton" / "ui" / "qml"
SLEEP_AFTER_MS = 5 * 60 * 1000


class Companion(QObject):
    changed = Signal()
    lookChanged = Signal()  # separate, so a ticking timer does not redraw the mascot
    _incoming = Signal(str, object)

    def __init__(self, ctx, registry, desktop, parent=None):
        super().__init__(parent)
        self.ctx, self.registry, self.desktop = ctx, registry, desktop
        self.engine = None
        self._generating = set()
        self._responding = set()
        self._panel_open = False
        self._capturing = False
        self._celebrating = False
        self._asleep = False
        self._timer_state = {}
        self._tasks = []

        self._incoming.connect(self._on_event, Qt.ConnectionType.QueuedConnection)
        self._unsubscribe = ctx.events.subscribe(self._incoming.emit)
        self._tick = QTimer(self, interval=1000, timeout=self._refresh_timer)
        self._sleepy = QTimer(self, interval=SLEEP_AFTER_MS, singleShot=True, timeout=self._sleep)
        self._cheer = QTimer(self, interval=2200, singleShot=True, timeout=self._calm)
        self._sleepy.start()

    # -- QML loading ------------------------------------------------------------
    def load(self) -> bool:
        """False if the layer-shell module is unavailable (e.g. an X11 session)."""
        self.engine = QQmlApplicationEngine(self)
        self.engine.warnings.connect(
            lambda warnings: [log.warning("qml: %s", w.toString()) for w in warnings])
        self.engine.rootContext().setContextProperty("companion", self)
        for name in ("Mascot.qml", "QuickPanel.qml"):
            self.engine.load(QUrl.fromLocalFile(str(QML / name)))
        self.refresh()
        return len(self.engine.rootObjects()) == 2

    def close(self):
        self._unsubscribe()
        for timer in (self._tick, self._sleepy, self._cheer):
            timer.stop()
        if self.engine:
            # Destroy the QML while this context object still exists.
            delete(self.engine)
            self.engine = None

    # -- data ---------------------------------------------------------------------
    def _call(self, method, **params):
        if method not in self.registry.methods:
            return None
        try:
            return self.registry.call(method, params)
        except ApiError as exc:
            self.desktop.notify("Newton", str(exc))
        except Exception:
            log.exception("quick panel call %s failed", method)
        return None

    def refresh(self):
        self._tasks = (self._call("tasks.today") or [])[:4]
        self._refresh_timer()

    def _refresh_timer(self):
        state = self._call("focus.state") or {}
        self._timer_state = state
        if state.get("running") and not state.get("paused"):
            if not self._tick.isActive():
                self._tick.start()
        else:
            self._tick.stop()
        self.changed.emit()

    @Slot(str, object)
    def _on_event(self, topic, payload):
        if topic == "chat.started":
            self._generating.add(payload["conversation_id"])
            self._wake()
        elif topic == "chat.delta":
            self._responding.add(payload["conversation_id"])
        elif topic == "chat.done":
            self._generating.discard(payload["conversation_id"])
            self._responding.discard(payload["conversation_id"])
            self._wake()
        elif topic in ("focus.finished", "tasks.completed"):
            self._celebrating = True
            self._cheer.start()
            self.refresh()
        elif topic.startswith(("tasks.", "focus.", "study.")):
            self.refresh()
            return
        elif topic != "settings.changed":
            return
        elif str(payload.get("key", "")) in ("mascot.preset", "mascot.style", "mascot.eyes"):
            self.lookChanged.emit()
            return
        elif str(payload.get("key", "")).startswith("focus."):
            self._refresh_timer()
            return
        self.changed.emit()

    def _sleep(self):
        self._asleep = True
        self.changed.emit()

    def _wake(self):
        self._asleep = False
        self._sleepy.start()

    def _calm(self):
        self._celebrating = False
        self.changed.emit()

    def set_capturing(self, value: bool):
        self._capturing = value
        self.changed.emit()

    def set_panel(self, value: bool):
        self._panel_open = value
        if value:
            self._wake()
            self.refresh()
        self.changed.emit()

    # -- properties read by QML ---------------------------------------------------
    def _mood(self):
        if self._capturing:
            return "listening"
        if self._responding:
            return "responding"
        if self._generating:
            return "thinking"
        if self._celebrating:
            return "celebrating"
        focusing = self._timer_state.get("running") and self._timer_state.get("phase") == "work"
        if (focusing or self._asleep) and not self._panel_open:
            return "sleeping"
        return "idle"

    def _status(self):
        texts = {"thinking": "Thinking…", "responding": "Answering…", "sleeping": "Focus time",
                 "celebrating": "Nice work.", "listening": "Select a region…"}
        text = texts.get(self._mood(), "")
        exam = self.ctx.settings.get("student.exam_date")
        if not text and exam:
            try:
                days = (datetime.date.fromisoformat(exam) - datetime.date.today()).days
            except ValueError:
                return ""
            if days >= 0:
                return f"{days} days to {self.ctx.settings.get('student.exam')}"
        return text

    def _setting(self, key):
        return self.ctx.settings.get(key)

    mood = Property(str, _mood, notify=changed)
    statusText = Property(str, _status, notify=changed)
    theme = Property(str, lambda self: self.desktop.appearance_theme(), notify=changed)
    size = Property(int, lambda self: max(56, min(int(self._setting("mascot.size")), 180)), notify=changed)
    def _choice(self):
        return (self._setting("mascot.preset"), self._setting("mascot.style"),
                self._setting("mascot.eyes"))

    def _frames(self):
        return {name: "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
                for name, svg in mascots.frames(*self._choice()).items()}

    frames = Property("QVariantMap", _frames, notify=lookChanged)
    bodyColor = Property(str, lambda self: mascots.base_color(*self._choice()[:2]), notify=lookChanged)
    marginRight = Property(int, lambda self: int(self._setting("mascot.margin_right")), notify=changed)
    marginBottom = Property(int, lambda self: int(self._setting("mascot.margin_bottom")), notify=changed)
    mascotVisible = Property(bool, lambda self: bool(self._setting("mascot.visible")), notify=changed)
    hideInFullscreen = Property(
        bool, lambda self: bool(self._setting("mascot.hide_in_fullscreen")), notify=changed)
    reducedMotion = Property(bool, lambda self: self.desktop.appearance()["reduced_motion"], notify=changed)
    panelOpen = Property(bool, lambda self: self._panel_open, notify=changed)
    capturing = Property(bool, lambda self: self._capturing, notify=changed)
    items = Property("QStringList", lambda self: list(self._setting("quick_panel.items")), notify=changed)
    tasks = Property("QVariantList", lambda self: self._tasks, notify=changed)
    timerAvailable = Property(bool, lambda self: "focus.state" in self.registry.methods, notify=changed)
    timerActive = Property(bool, lambda self: bool(self._timer_state.get("running")), notify=changed)
    timerRunning = Property(
        bool, lambda self: bool(self._timer_state.get("running") and not self._timer_state.get("paused")),
        notify=changed)
    def _timer_label(self):
        state = self._timer_state
        phase = {"short": "Short break", "long": "Long break"}.get(state.get("phase"))
        if phase:
            return phase
        return str(state.get("label") or "") if state.get("running") else ""

    timerLabel = Property(str, _timer_label, notify=changed)

    def _timer_text(self):
        state = self._timer_state
        seconds = state.get("remaining_seconds")
        if seconds is None:  # idle state already carries the next phase's length
            seconds = int(self._setting("focus.work_minutes")) * 60
        return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"

    timerText = Property(str, _timer_text, notify=changed)

    # -- actions from QML -----------------------------------------------------------
    @Slot()
    def togglePanel(self):
        self.set_panel(not self._panel_open)

    @Slot()
    def closePanel(self):
        self.set_panel(False)

    @Slot()
    def capture(self):
        self.set_panel(False)
        self.desktop.capture()

    @Slot()
    def lensSearch(self):
        self.set_panel(False)
        self.desktop.lens_search()

    @Slot(str)
    def ask(self, text):
        self.set_panel(False)
        sent = self._call("chat.send", text=text)
        if sent:
            self.desktop.open_route(f"chat/{sent['conversation_id']}")
        else:
            self.desktop.open_route("settings/providers")

    @Slot(str)
    def openApp(self, route):
        self.set_panel(False)
        self.desktop.open_route(route)

    @Slot(int, int)
    def saveMargins(self, right, bottom):
        self.ctx.settings.set("mascot.margin_right", max(0, right))
        self.ctx.settings.set("mascot.margin_bottom", max(0, bottom))

    @Slot()
    def toggleMascot(self):
        self.ctx.settings.set("mascot.visible", not self._setting("mascot.visible"))

    @Slot()
    def timerToggle(self):
        state = self._timer_state
        if not state.get("running"):
            self._call("focus.start")
        elif state.get("paused"):
            self._call("focus.resume")
        else:
            self._call("focus.pause")
        self._refresh_timer()

    @Slot()
    def timerStop(self):
        self._call("focus.stop")
        self._refresh_timer()

    @Slot(int)
    def completeTask(self, task_id):
        self._call("tasks.set_done", task_id=task_id, done=True)
        self.refresh()

    @Slot()
    def quit(self):
        self.desktop.quit()
