"""Study progress: time stats, syllabus tracker, revision queue, weak chapters, mock tests."""

import json
import math
import sqlite3
import time
from datetime import date, datetime, timedelta

from newton.ai.prompts import chapter_index, syllabus
from newton.core.registry import ApiError, Module

LADDER = (1, 3, 7, 14, 30, 60)  # days
OUTCOMES = {"wrong": 1.0, "helped": 0.7, "shaky": 0.3, "solid": 0.0}
STATUSES = ("todo", "learning", "done", "revised")
SUBJECTS = ("physics", "chemistry", "mathematics")
WEAK_AFTER, WEAK_SCORE = 3, 0.3

SCHEMA = """
CREATE TABLE study_log (id INTEGER PRIMARY KEY, started_at REAL NOT NULL, minutes REAL NOT NULL,
    subject TEXT NOT NULL DEFAULT '', label TEXT NOT NULL DEFAULT '');
CREATE TABLE study_chapters (chapter TEXT PRIMARY KEY, status TEXT NOT NULL);
CREATE TABLE study_reviews (id INTEGER PRIMARY KEY, chapter TEXT NOT NULL,
    conversation_id INTEGER, label TEXT NOT NULL DEFAULT '', step INTEGER NOT NULL DEFAULT 0,
    due TEXT NOT NULL, gap INTEGER NOT NULL DEFAULT 1, UNIQUE (conversation_id, chapter));
CREATE TABLE study_weak (chapter TEXT PRIMARY KEY, score REAL NOT NULL, attempts INTEGER NOT NULL);
CREATE TABLE study_tests (id INTEGER PRIMARY KEY, day TEXT NOT NULL, name TEXT NOT NULL,
    score REAL NOT NULL, max_score REAL NOT NULL)
"""


def schedule(step, outcome, today, exam_date=None):
    """Return (step, due, gap) on the spacing ladder, capped as the exam approaches."""
    if outcome == "wrong":
        step = 0
    elif outcome == "helped":
        step = max(step - 1, 0)
    elif outcome == "solid":
        step = min(step + 1, len(LADDER) - 1)
    gap = LADDER[step]
    if exam_date and (exam_date - today).days > 0:
        gap = min(gap, max(1, (exam_date - today).days // 5))
    return step, today + timedelta(days=gap), gap


def _number(value, low, high, message):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(message) from None
    if not math.isfinite(number) or not low <= number <= high:
        raise ApiError(message)
    return number


def _day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ApiError("Use a date like 2027-01-31.") from None


class StudyModule(Module):
    id = "study"
    title = "Progress"
    description = "Study time, syllabus, revision queue and mock test scores."
    order = 50
    migrations = (SCHEMA,)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.now = time.time
        ctx.services["weak_chapters"] = self.weak_names
        ctx.events.subscribe(self._on_event)

    def api(self):
        return {name: getattr(self, name) for name in (
            "stats", "log", "logs", "delete_log", "set_goal", "chapters", "set_chapter",
            "queue", "add_review", "review", "delete_review", "weak", "tests", "add_test",
            "delete_test")}

    def today(self):
        return date.fromtimestamp(self.now())

    def _changed(self):
        self.ctx.emit("study.changed", {})

    # -- time ------------------------------------------------------------
    def _sessions(self):
        sql = "SELECT started_at, minutes, subject FROM {}"
        rows = self.db.query(sql.format("study_log"))
        try:  # owned by the focus module, which may be switched off
            rows += self.db.query(sql.format("focus_sessions"))
        except sqlite3.OperationalError:
            pass
        return rows

    def stats(self):
        today = self.today()
        days, subjects = {}, {}
        for row in self._sessions():
            day = date.fromtimestamp(row["started_at"])
            minutes = row["minutes"] or 0
            days[day] = days.get(day, 0) + minutes
            if 0 <= (today - day).days < 30:
                key = row["subject"] if row["subject"] in SUBJECTS else "other"
                subjects[key] = subjects.get(key, 0) + minutes

        def span(length):
            return [{"day": d.isoformat(), "minutes": round(days.get(d, 0))}
                    for d in (today - timedelta(days=n) for n in range(length - 1, -1, -1))]

        month = span(30)
        streak, cursor = 0, today if days.get(today) else today - timedelta(days=1)
        while days.get(cursor, 0) > 0:
            streak, cursor = streak + 1, cursor - timedelta(days=1)
        return {"today": round(days.get(today, 0)),
                "goal": self.ctx.settings.get("study.daily_goal_minutes"),
                "week": month[-7:], "month": month,
                "month_total": sum(d["minutes"] for d in month),
                "subjects": {k: round(v) for k, v in subjects.items()}, "streak": streak}

    def log(self, minutes, subject="", label="", day=None):
        minutes = _number(minutes, 1, 960, "Enter between 1 and 960 minutes.")
        if subject and subject not in SUBJECTS:
            raise ApiError("Unknown subject.")
        stamp = self.now()
        if day and _day(day) != self.today():
            if _day(day) > self.today():
                raise ApiError("That day has not happened yet.")
            stamp = datetime.combine(_day(day), datetime.min.time()).timestamp() + 43200
        row_id = self.db.insert("study_log", {"started_at": stamp, "minutes": minutes,
                                              "subject": subject, "label": str(label)[:200]})
        self._changed()
        return row_id

    def logs(self, limit=10):
        return self.db.query("SELECT * FROM study_log ORDER BY started_at DESC, id DESC LIMIT ?",
                             (int(limit),))

    def delete_log(self, id):
        self.db.delete("study_log", id)
        self._changed()
        return True

    def set_goal(self, minutes):
        minutes = int(_number(minutes, 15, 960, "Set a goal between 15 and 960 minutes."))
        self.ctx.settings.set("study.daily_goal_minutes", minutes)
        self._changed()
        return minutes

    # -- syllabus --------------------------------------------------------
    def chapters(self):
        status = {r["chapter"]: r["status"] for r in self.db.query("SELECT * FROM study_chapters")}
        return [{"id": s["id"], "name": s["name"], "chapters": [
                    {"id": c["id"], "name": c["name"], "status": status.get(c["id"], "todo")}
                    for c in s["chapters"]]}
                for s in syllabus()["subjects"]]

    def set_chapter(self, chapter, status):
        if chapter not in chapter_index() or status not in STATUSES:
            raise ApiError("Unknown chapter or status.")
        self.db.execute("INSERT INTO study_chapters VALUES (?, ?) ON CONFLICT(chapter) "
                        "DO UPDATE SET status = excluded.status", (chapter, status))
        self._changed()
        return True

    # -- revision --------------------------------------------------------
    def _exam(self):
        try:
            return date.fromisoformat(self.ctx.settings.get("student.exam_date") or "")
        except ValueError:
            return None

    def _on_event(self, topic, payload):
        if topic not in ("chat.answered", "chat.feedback"):
            return
        tags = payload.get("tags")
        if isinstance(tags, str):
            tags = json.loads(tags or "null")
        chapter = (tags or {}).get("chapter")
        if chapter not in chapter_index():
            return
        if topic == "chat.answered":
            outcome = "wrong" if tags.get("error") else "helped"
        else:
            outcome = {"got_it": "solid", "confused": "wrong"}.get(payload.get("value"))
            if not outcome:
                return
        conversation = payload.get("conversation_id")
        with self.db.transaction():
            item = self.db.one("SELECT * FROM study_reviews WHERE conversation_id IS ? "
                               "AND chapter = ?", (conversation, chapter))
            if item is None:
                item = {"id": self._new_review(chapter, conversation), "step": 0}
            if topic == "chat.feedback" or outcome == "wrong":
                self._reschedule(item, outcome)
            self._score(chapter, outcome)
        self._changed()

    def _new_review(self, chapter, conversation=None, label=""):
        if conversation is not None and not label:
            try:
                label = self.db.scalar("SELECT title FROM conversations WHERE id = ?",
                                       (conversation,)) or ""
            except sqlite3.OperationalError:
                label = ""
        _, due, gap = schedule(0, "shaky", self.today(), self._exam())
        return self.db.insert("study_reviews", {
            "chapter": chapter, "conversation_id": conversation, "label": label,
            "due": due.isoformat(), "gap": gap})

    def _reschedule(self, item, outcome):
        step, due, gap = schedule(item["step"], outcome, self.today(), self._exam())
        self.db.update("study_reviews", item["id"],
                       {"step": step, "due": due.isoformat(), "gap": gap})

    def _score(self, chapter, outcome):
        x = 0.2 * OUTCOMES[outcome]
        self.db.execute("INSERT INTO study_weak VALUES (?, ?, 1) ON CONFLICT(chapter) DO UPDATE "
                        "SET score = 0.8 * score + ?, attempts = attempts + 1", (chapter, x, x))

    def add_review(self, chapter, label=""):
        if chapter not in chapter_index():
            raise ApiError("Pick a chapter.")
        row_id = self._new_review(chapter, label=str(label).strip()[:200])
        self._changed()
        return row_id

    def queue(self, limit=10):
        today = self.today()
        rows = self.db.query("SELECT * FROM study_reviews WHERE due <= ?", (today.isoformat(),))
        rows.sort(key=lambda r: (-(today - date.fromisoformat(r["due"])).days / r["gap"], r["id"]))
        ordered, last = [], None
        while rows:  # avoid two in a row from one chapter
            at = next((i for i, r in enumerate(rows) if r["chapter"] != last), 0)
            item = rows.pop(at)
            last = item["chapter"]
            ordered.append({**item, **chapter_index().get(last, {"name": last, "subject": ""})})
        return {"due": ordered[: int(limit)], "total": len(ordered)}

    def review(self, id, outcome):
        item = self.db.one("SELECT * FROM study_reviews WHERE id = ?", (id,))
        if not item or outcome not in OUTCOMES:
            raise ApiError("That revision item is no longer available.")
        with self.db.transaction():
            self._reschedule(item, outcome)
            self._score(item["chapter"], outcome)
        self._changed()
        return True

    def delete_review(self, id):
        self.db.delete("study_reviews", id)
        self._changed()
        return True

    def weak(self, limit=6):
        rows = self.db.query("SELECT * FROM study_weak WHERE attempts >= ? AND score >= ? "
                             "ORDER BY score DESC LIMIT ?", (WEAK_AFTER, WEAK_SCORE, int(limit)))
        return [{**r, **chapter_index()[r["chapter"]]} for r in rows if r["chapter"] in chapter_index()]

    def weak_names(self):
        return [r["name"] for r in self.weak()]

    # -- mock tests ------------------------------------------------------
    def tests(self):
        rows = self.db.query("SELECT * FROM study_tests ORDER BY day, id")
        for row in rows:
            row["percent"] = round(100 * row["score"] / row["max_score"], 1)
        trend = None
        if len(rows) > 1:
            before = [r["percent"] for r in rows[-4:-1]]
            trend = round(rows[-1]["percent"] - sum(before) / len(before), 1)
        return {"tests": rows, "trend": trend}

    def add_test(self, name, score, max_score, day=None):
        max_score = _number(max_score, 1, 10000, "Enter the maximum marks.")
        score = _number(score, -max_score, max_score, "Score cannot exceed the maximum marks.")
        name = str(name).strip()[:120]
        if not name:
            raise ApiError("Name the test.")
        row_id = self.db.insert("study_tests", {
            "day": _day(day or self.today().isoformat()).isoformat(), "name": name,
            "score": score, "max_score": max_score})
        self._changed()
        return row_id

    def delete_test(self, id):
        self.db.delete("study_tests", id)
        self._changed()
        return True
