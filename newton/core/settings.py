"""Key/value preferences stored as JSON in SQLite. Secrets never go here."""

import json

DEFAULTS = {
    "theme": "dark",
    "student.name": "",
    "student.exam": "JEE Main 2027",
    "student.exam_date": "2027-01-20",
    "study.daily_goal_minutes": 240,
    "chat.default_mode": "teacher",
    "chat.effort": "auto",
    "chat.enter_sends": True,
    "mascot.visible": True,
    "mascot.size": 96,
    "mascot.margin_right": 24,
    "mascot.margin_bottom": 24,
    "mascot.style": "default",  # body colour
    "mascot.preset": "classic",
    "mascot.eyes": "auto",
    "mascot.hide_in_fullscreen": True,
    "quick_panel.items": ["capture", "lens", "chat", "timer", "tasks", "dashboard"],
    "capture.delay_ms": 250,
    "startup.autostart": False,
    "startup.open_window": True,
    "focus.work_minutes": 25,
    "focus.short_break_minutes": 5,
    "focus.long_break_minutes": 15,
    "focus.rounds_before_long_break": 4,
    "focus.notifications": True,
    "modules.disabled": [],
    "plugins.enabled": [],
    "dashboard.widgets": [],
    "privacy.confirm_external": False,
    "onboarding.done": False,
    "onboarding.age": "",  # "", "adult" or "under18"
    "backup.automatic": True,
    "ai.monthly_token_limit": 0,  # 0 means no limit
    "weather.city": "",
    "reminders.enabled": True,
}

SCHEMA = "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"


class Settings:
    def __init__(self, db, events=None):
        self.db = db
        self.events = events
        db.migrate("settings", [SCHEMA])

    def get(self, key: str, default=None):
        row = self.db.one("SELECT value FROM settings WHERE key = ?", (key,))
        if row is None:
            fallback = DEFAULTS.get(key, default)
            return list(fallback) if isinstance(fallback, list) else fallback
        return json.loads(row["value"])

    def set(self, key: str, value) -> None:
        self.db.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )
        if self.events:
            self.events.emit("settings.changed", {"key": key, "value": value})

    def all(self) -> dict:
        values = {k: self.get(k) for k in DEFAULTS}
        for row in self.db.query("SELECT key, value FROM settings"):
            values[row["key"]] = json.loads(row["value"])
        return values
