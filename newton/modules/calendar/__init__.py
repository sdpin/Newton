"""Exam calendar: personal events plus the built-in JEE 2027 dates."""

import datetime as dt
import re

from newton.core.registry import ApiError, Module

KINDS = ("exam", "mock", "revision", "assignment", "personal")

BUILTIN = [
    {"id": f"jee-{day}", "title": title, "kind": "exam", "date": day, "time": "", "builtin": True}
    for title, days in (
        ("JEE Main 2027 Session 1",
         [f"2027-01-{d}" for d in (20, 21, 22, 23, 24, 28)]),
        ("JEE Main 2027 Session 2", [f"2027-04-{d:02d}" for d in range(2, 8)]),
        ("JEE Advanced 2027", ["2027-05-23"]),
    )
    for day in days
]


def _date(value):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
            raise ValueError
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ApiError("Enter a valid date (YYYY-MM-DD).") from None


class Calendar(Module):
    id = "calendar"
    title = "Calendar"
    description = "Exams, mocks, revision and deadlines"
    order = 60
    migrations = (
        """CREATE TABLE calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            kind TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL DEFAULT ''
        )""",
    )

    def api(self):
        return {"list": self.list, "add": self.add, "delete": self.delete,
                "upcoming": self.upcoming}

    def list(self, start="", end=""):
        """Events with start <= date <= end; either bound may be empty."""
        low, high = start or "0000-00-00", end or "9999-99-99"
        rows = self.db.query(
            "SELECT * FROM calendar_events WHERE date BETWEEN ? AND ?", (low, high))
        events = [{**row, "builtin": False} for row in rows]
        events += [dict(e) for e in BUILTIN if low <= e["date"] <= high]
        return sorted(events, key=lambda e: (e["date"], e["time"], e["title"]))

    def add(self, title, date, kind="personal", time=""):
        title = str(title or "").strip()[:200]
        if not title:
            raise ApiError("Give the event a title.")
        if kind not in KINDS:
            raise ApiError("Unknown event type.")
        day = _date(date).isoformat()
        time = time or ""
        if time and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time):
            raise ApiError("Enter the time as HH:MM.")
        values = {"title": title, "kind": kind, "date": day, "time": time}
        event_id = self.db.insert("calendar_events", values)
        self.ctx.emit("calendar.changed", {"id": event_id})
        return {"id": event_id, **values, "builtin": False}

    def delete(self, id):
        if not isinstance(id, int):
            raise ApiError("Built-in exam dates cannot be deleted.")
        self.db.delete("calendar_events", id)
        self.ctx.emit("calendar.changed", {"id": id})
        return True

    def upcoming(self, limit=5, today=""):
        first = _date(today) if today else dt.date.today()
        events = self.list(start=first.isoformat())[:max(0, int(limit))]
        for event in events:
            event["days_left"] = (dt.date.fromisoformat(event["date"]) - first).days
        return events
