"""Exam calendar: personal events plus the built-in JEE 2027 dates."""

import datetime as dt
import logging
import re
import sqlite3
import sys
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

from newton.ai.prompts import chapter_index

from newton.core.registry import ApiError, Module

log = logging.getLogger(__name__)
MAX_ICS = 1_000_000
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
        "CREATE TABLE calendar_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    )
    _timer = None

    def api(self):
        return {"list": self.list, "add": self.add, "delete": self.delete,
                "upcoming": self.upcoming, "agenda": self.agenda,
                "import_ics": self.import_ics, "export_ics": self.export_ics,
                "save_ics": self.save_ics}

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

    # -- agenda: events plus what other modules have due ----------------------
    def _rows(self, module, sql, params):
        """Read-only look at another module's tables; empty if it is off or absent."""
        registry = self.ctx.services.get("registry")
        if registry is not None and module not in registry.modules:
            return []
        try:
            return self.db.query(sql, params)
        except sqlite3.OperationalError:
            return []

    def agenda(self, start="", end=""):
        span = (start or "0000-00-00", end or "9999-99-99")
        items = self.list(start, end)

        def add(source, row_id, title, kind, day):
            items.append({"id": f"{source}-{row_id}", "title": title, "kind": kind, "date": day,
                          "time": "", "builtin": True, "source": source})

        for row in self._rows("tasks", "SELECT id, title, due FROM tasks "
                              "WHERE done = 0 AND due BETWEEN ? AND ?", span):
            add("tasks", row["id"], row["title"], "task", row["due"])
        for row in self._rows("tasks", "SELECT c.id, c.title, c.due FROM task_checklists c "
                              "WHERE c.due BETWEEN ? AND ? AND EXISTS (SELECT 1 FROM task_checklist_items i "
                              "WHERE i.checklist_id = c.id AND i.done = 0)", span):
            add("checklist", row["id"], row["title"] + " checklist", "task", row["due"])
        for row in self._rows("study", "SELECT id, chapter, label, due FROM study_reviews "
                              "WHERE due BETWEEN ? AND ?", span):
            name = chapter_index().get(row["chapter"], {}).get("name", row["chapter"])
            add("study", row["id"], f"Revise {name}", "revision", row["due"])
        return sorted(items, key=lambda e: (e["date"], e["time"], e["title"]))

    # -- iCalendar ---------------------------------------------------------
    def import_ics(self, text):
        if not isinstance(text, str) or len(text) > MAX_ICS:
            raise ApiError("Choose an .ics file smaller than 1 MB.")
        if "BEGIN:VCALENDAR" not in text:
            raise ApiError("That is not an iCalendar (.ics) file.")
        found = parse_ics(text)
        seen = {(e["title"], e["date"], e["time"]) for e in self.list()}
        added = 0
        with self.db.transaction():
            for event in found[:2000]:
                key = (event["title"], event["date"], event["time"])
                if key in seen:
                    continue
                seen.add(key)
                self.db.insert("calendar_events", event)
                added += 1
        if added:
            self.ctx.emit("calendar.changed", {})
        return {"added": added, "skipped": len(found) - added}

    def export_ics(self):
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Newton//Calendar//EN"]
        for e in self.list():
            day = e["date"].replace("-", "")
            uid = uuid.uuid5(uuid.NAMESPACE_URL, f"newton:{e['id']}:{e['date']}")
            lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}"]
            if e["time"]:
                lines.append(f"DTSTART:{day}T{e['time'].replace(':', '')}00")
            else:
                after = dt.date.fromisoformat(e["date"]) + dt.timedelta(days=1)
                lines += [f"DTSTART;VALUE=DATE:{day}", f"DTEND;VALUE=DATE:{after:%Y%m%d}"]
            title = (e["title"].replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
                     .replace("\r", "").replace("\n", "\\n"))
            lines += [f"SUMMARY:{title}", f"CATEGORIES:{e['kind'].upper()}", "END:VEVENT"]
        lines.append("END:VCALENDAR")
        return "".join(_fold(line) + "\r\n" for line in lines)

    def save_ics(self):
        """Ask where to save, then write the export. Returns the path, or "" if cancelled."""
        from newton import runtime

        runtime.prepare()
        try:
            from PySide6.QtWidgets import QApplication, QFileDialog
        except ImportError:
            raise ApiError("Saving files needs the desktop app.") from None
        if not isinstance(QApplication.instance(), QApplication):
            raise ApiError("Saving files needs the desktop app.")
        path, _ = QFileDialog.getSaveFileName(
            QApplication.activeWindow(), "Export calendar",
            str(Path.home() / "newton-calendar.ics"), "iCalendar (*.ics)")
        if path:
            try:
                Path(path).write_text(self.export_ics(), encoding="utf-8", newline="")
            except OSError as exc:
                raise ApiError(f"Could not save the file: {exc.strerror}") from None
        return path

    # -- reminders -----------------------------------------------------------
    def remind(self, today=""):
        """Send at most one reminder notification a day. Returns True if one was sent."""
        desktop = self.ctx.services.get("desktop")
        if not desktop or not self.ctx.settings.get("reminders.enabled"):
            return False
        day = _date(today) if today else dt.date.today()
        if self.db.scalar("SELECT value FROM calendar_meta WHERE key = 'reminded'") == day.isoformat():
            return False
        lines = []
        for event in self.list(day.isoformat(), (day + dt.timedelta(days=7)).isoformat()):
            if event["kind"] == "exam":
                left = (dt.date.fromisoformat(event["date"]) - day).days
                when = {0: "today", 1: "tomorrow"}.get(left, f"in {left} days")
                lines.append(f"{event['title']} {when}")
                break  # the nearest exam is enough
        due = self._rows("tasks", "SELECT title FROM tasks WHERE done = 0 AND due = ? "
                         "ORDER BY priority DESC, id", (day.isoformat(),))
        if due:
            names = ", ".join(r["title"] for r in due[:3])
            lines.append(f"{len(due)} task{'s' if len(due) > 1 else ''} due today: {names}")
        if not lines:
            return False
        desktop.notify("Newton reminder", "\n".join(lines))
        self.db.execute("INSERT INTO calendar_meta VALUES ('reminded', ?) ON CONFLICT(key) "
                        "DO UPDATE SET value = excluded.value", (day.isoformat(),))
        return True

    def start(self):
        # A Qt timer, so that notify() runs on the UI thread. Without a Qt app
        # (tests) nothing is scheduled.
        qt = sys.modules.get("PySide6.QtCore")  # loaded already if there is an app
        if qt is None or qt.QCoreApplication.instance() is None:
            return
        if not self.ctx.services.get("desktop"):
            return
        QTimer = qt.QTimer

        def check():
            try:
                self.remind()
            except Exception:
                log.exception("reminder check failed")

        self._timer = QTimer()
        self._timer.timeout.connect(check)
        self._timer.start(30 * 60 * 1000)  # also catches the date changing
        QTimer.singleShot(15_000, self._timer, check)

    def shutdown(self):
        if self._timer is not None:
            self._timer.stop()
            self._timer = None


def _fold(line):
    """Lines are limited to 75 octets; continuation lines start with a space."""
    parts, current = [], ""
    for char in line:
        if len((current + char).encode()) > 74:
            parts.append(current)
            current = ""
        current += char
    return "\r\n ".join(parts + [current])


def parse_ics(text):
    """VEVENTs as calendar rows. Recurrence rules are ignored (first date only)."""
    events, props, depth = [], None, 0
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        head, _, value = line.partition(":")
        name, *params = head.split(";")
        name = name.upper()
        if name == "BEGIN":
            if value.upper() == "VEVENT":
                props, depth = {}, 0
            elif props is not None:
                depth += 1  # an alarm: its SUMMARY is not the event's
        elif name == "END":
            if value.upper() == "VEVENT" and props is not None:
                event = _event(props)
                if event:
                    events.append(event)
                props = None
            elif props is not None:
                depth -= 1
        elif props is not None and depth == 0:
            props[name] = (value, dict(p.split("=", 1) for p in params if "=" in p))
    return events


def _event(props):
    value, params = props.get("DTSTART", ("", {}))
    match = re.fullmatch(r"(\d{8})(?:T(\d{4})\d{2}(Z?))?", value.strip())
    if not match:
        return None
    day, clock, utc = match.groups()
    try:
        when = dt.datetime.strptime(day + (clock or "0000"), "%Y%m%d%H%M")
        zone = dt.timezone.utc if utc else None
        if clock and not zone and params.get("TZID"):
            try:
                zone = ZoneInfo(params["TZID"].strip('"'))
            except Exception:  # unknown zone name: treat as local time
                zone = None
        if zone:
            when = when.replace(tzinfo=zone).astimezone()
    except (ValueError, OverflowError):
        return None
    title = re.sub(r"\\(.)", lambda m: " " if m[1] in "nN" else m[1],
                   props.get("SUMMARY", ("", {}))[0]).strip()[:200]
    kind = props.get("CATEGORIES", ("", {}))[0].split(",")[0].strip().lower()
    return {"title": title or "Untitled event", "kind": kind if kind in KINDS else "personal",
            "date": when.date().isoformat(), "time": when.strftime("%H:%M") if clock else ""}
