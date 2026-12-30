"""Focus: a pomodoro timer based on an end timestamp, with a session log."""

import threading
import time
from datetime import datetime

from newton.core.registry import ApiError, Module

PHASES = {"work": "focus.work_minutes", "short": "focus.short_break_minutes",
          "long": "focus.long_break_minutes"}
SUBJECTS = ("", "physics", "chemistry", "mathematics")


class FocusModule(Module):
    id = "focus"
    title = "Focus"
    description = "Pomodoro timer and study session log."
    order = 40
    migrations = (
        """CREATE TABLE focus_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at REAL NOT NULL,
            minutes REAL NOT NULL,
            subject TEXT NOT NULL DEFAULT '',
            label TEXT NOT NULL DEFAULT ''
        )""",
    )

    def __init__(self, ctx):
        super().__init__(ctx)
        self._lock = threading.RLock()
        self._timer = None
        self._rounds = 0
        self._subject = ""
        self._label = ""
        self._reset("work")

    def api(self):
        return {
            "state": self.state, "start": self.start_timer, "pause": self.pause,
            "resume": self.resume, "stop": self.stop, "skip": self.skip,
            "sessions": self.sessions, "summary": self.summary,
        }

    # -- internals (call with the lock held) ------------------------------
    def _minutes(self, phase):
        return max(1.0, float(self.ctx.settings.get(PHASES[phase])))

    def _reset(self, phase):
        self._cancel()
        self._phase = phase
        self._running = self._paused = False
        self._total = self._left = None  # None: follow the settings while idle
        self._end = self._started = 0.0

    def _cancel(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def _arm(self, seconds):
        self._cancel()
        self._end = time.time() + seconds
        self._timer = threading.Timer(seconds, self._tick)
        self._timer.daemon = True
        self._timer.start()

    def _snapshot(self):
        if self._total is None:
            total = left = self._minutes(self._phase) * 60
        else:
            total = self._total
            left = self._left if self._paused else max(0.0, self._end - time.time())
        return {"running": self._running, "paused": self._paused, "phase": self._phase,
                "remaining_seconds": int(left + 0.999), "total_seconds": int(total),
                "label": self._label, "subject": self._subject, "round": self._rounds}

    # -- finishing ---------------------------------------------------------
    def _tick(self):
        with self._lock:
            if self._running and not self._paused:
                left = self._end - time.time()
                if left > 0.5:  # clock moved: keep waiting for the end timestamp
                    self._arm(left)
                    return
        self._finish_if_due(slack=0.5)

    def _finish_if_due(self, slack=0.0):
        with self._lock:
            if not self._running or self._paused or self._end - time.time() > slack:
                return
            phase, minutes = self._phase, self._total / 60
            label, subject = self._label, self._subject
            if phase == "work":
                self.db.insert("focus_sessions", {
                    "started_at": self._started, "minutes": minutes,
                    "subject": subject, "label": label})
                self._rounds += 1
                every = max(1, int(self.ctx.settings.get("focus.rounds_before_long_break")))
                self._reset("long" if self._rounds % every == 0 else "short")
            else:
                self._reset("work")
            state = self._snapshot()
        self.ctx.emit("focus.finished", {"phase": phase, "minutes": minutes,
                                         "label": label, "subject": subject})
        self.ctx.emit("focus.changed", state)
        desktop = self.ctx.services.get("desktop")
        if desktop and self.ctx.settings.get("focus.notifications"):
            if phase == "work":
                desktop.notify("Focus session complete", f"{minutes:g} minutes logged. Take a break.")
            else:
                desktop.notify("Break over", "Ready for the next round?")

    def _changed(self):
        state = self.state()
        self.ctx.emit("focus.changed", state)
        return state

    # -- API -----------------------------------------------------------------
    def state(self):
        self._finish_if_due()  # covers suspend, where thread timers stall
        with self._lock:
            return self._snapshot()

    def start_timer(self, minutes=None, phase=None, subject=None, label=None):
        with self._lock:
            phase = phase or self._phase
            if phase not in PHASES:
                raise ApiError("Unknown timer phase.")
            if subject is not None and subject not in SUBJECTS:
                raise ApiError("Unknown subject.")
            try:
                minutes = self._minutes(phase) if minutes in (None, "") else float(minutes)
            except (TypeError, ValueError):
                raise ApiError("Minutes must be a number.") from None
            if not 0 < minutes <= 600:
                raise ApiError("Choose between 1 and 600 minutes.")
            self._reset(phase)
            if subject is not None:
                self._subject = subject
            if label is not None:
                self._label = str(label).strip()[:120]
            self._running = True
            self._total = minutes * 60
            self._started = time.time()
            self._arm(self._total)
        return self._changed()

    def pause(self):
        with self._lock:
            if self._running and not self._paused:
                self._left = max(0.0, self._end - time.time())
                self._paused = True
                self._cancel()
        return self._changed()

    def resume(self):
        with self._lock:
            if self._running and self._paused:
                self._paused = False
                self._arm(self._left)
        return self._changed()

    def stop(self):
        with self._lock:
            self._reset("work")
        return self._changed()

    def skip(self):
        """Move to the next phase without logging anything."""
        with self._lock:
            self._reset("short" if self._phase == "work" else "work")
        return self._changed()

    def sessions(self, limit=20):
        return self.db.query("SELECT * FROM focus_sessions ORDER BY started_at DESC LIMIT ?",
                             (max(1, min(int(limit), 500)),))

    def summary(self):
        midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        row = self.db.one("SELECT COUNT(*) AS sessions, COALESCE(SUM(minutes), 0) AS minutes "
                          "FROM focus_sessions WHERE started_at >= ?", (midnight,))
        return {**row, "goal_minutes": self.ctx.settings.get("study.daily_goal_minutes")}

    def shutdown(self):
        with self._lock:
            self._cancel()
