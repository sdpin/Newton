"""Tasks: subject, priority, due date and daily/weekly recurrence."""

import time
from datetime import date, timedelta

from newton.core.registry import ApiError, Module

SUBJECTS = ("", "physics", "chemistry", "mathematics")
RECURRENCE = {"": 0, "daily": 1, "weekly": 7}
ORDER = "ORDER BY due IS NULL, due, priority DESC, id"


class TasksModule(Module):
    id = "tasks"
    title = "Tasks"
    description = "To-dos with due dates, priorities and repeats."
    order = 30
    migrations = (
        """CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT '',
            priority INTEGER NOT NULL DEFAULT 1,
            due TEXT,
            recurrence TEXT NOT NULL DEFAULT '',
            done INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL,
            completed_at REAL,
            next_id INTEGER
        )""",
    )

    def api(self):
        return {
            "list": self.list, "today": self.today, "add": self.add, "update": self.update,
            "set_done": self.set_done, "delete": self.delete,
        }

    def _clean(self, values):
        if "title" in values:
            values["title"] = str(values["title"] or "").strip()[:200]
            if not values["title"]:
                raise ApiError("A task needs a title.")
        if "subject" in values:
            values["subject"] = values["subject"] or ""
            if values["subject"] not in SUBJECTS:
                raise ApiError("Unknown subject.")
        if "priority" in values:
            try:
                values["priority"] = min(2, max(0, int(values["priority"])))
            except (TypeError, ValueError):
                raise ApiError("Priority must be 0, 1 or 2.") from None
        if "due" in values:
            try:
                due = values["due"]
                values["due"] = date.fromisoformat(due).isoformat() if due else None
            except (TypeError, ValueError):
                raise ApiError("Use a date like 2027-01-31.") from None
        if "recurrence" in values:
            values["recurrence"] = values["recurrence"] or ""
            if values["recurrence"] not in RECURRENCE:
                raise ApiError("Repeat must be daily or weekly.")
        return values

    def _get(self, task_id):
        row = self.db.one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        if row is None:
            raise ApiError("That task no longer exists.")
        return row

    @staticmethod
    def _public(row):
        row = dict(row)
        row["done"] = bool(row["done"])
        row.pop("next_id", None)
        return row

    def _changed(self, task_id):
        self.ctx.emit("tasks.changed", {"id": task_id})

    def list(self, filter="today"):
        today = date.today().isoformat()
        if filter == "today":
            sql, params = f"WHERE done = 0 AND (due IS NULL OR due <= ?) {ORDER}", (today,)
        elif filter == "upcoming":
            sql, params = f"WHERE done = 0 AND due > ? {ORDER}", (today,)
        elif filter == "done":
            sql, params = "WHERE done = 1 ORDER BY completed_at DESC LIMIT 200", ()
        else:
            raise ApiError("Unknown filter.")
        return [self._public(r) for r in self.db.query(f"SELECT * FROM tasks {sql}", params)]

    def today(self):
        return self.list("today")

    def add(self, title, subject="", priority=1, due=None, recurrence=""):
        values = self._clean(dict(title=title, subject=subject, priority=priority,
                                  due=due, recurrence=recurrence))
        if values["recurrence"] and not values["due"]:
            values["due"] = date.today().isoformat()
        values["created_at"] = time.time()
        task_id = self.db.insert("tasks", values)
        self._changed(task_id)
        return self._public(self._get(task_id))

    def update(self, task_id, title=None, subject=None, priority=None, due=None, recurrence=None):
        """Fields left as None are unchanged; due="" clears the date."""
        old = self._get(task_id)
        given = dict(title=title, subject=subject, priority=priority, due=due, recurrence=recurrence)
        values = self._clean({k: v for k, v in given.items() if v is not None})
        merged = {**old, **values}
        if merged["recurrence"] and not merged["due"]:
            values["due"] = date.today().isoformat()
        self.db.update("tasks", task_id, values)
        self._changed(task_id)
        return self._public(self._get(task_id))

    def set_done(self, task_id, done=True):
        done = bool(done)
        with self.db.transaction():
            task = self._get(task_id)
            if bool(task["done"]) == done:
                return self._public(task)
            values = {"done": int(done), "completed_at": time.time() if done else None}
            if done and task["recurrence"]:
                values["next_id"] = self._spawn(task)
            elif not done and task["next_id"]:
                # Undo also removes the untouched follow-up it created.
                self.db.execute("DELETE FROM tasks WHERE id = ? AND done = 0", (task["next_id"],))
                values["next_id"] = None
            self.db.update("tasks", task_id, values)
        self._changed(task_id)
        if done:
            self.ctx.emit("tasks.completed", {"id": task_id, "title": task["title"],
                                              "subject": task["subject"]})
        return self._public(self._get(task_id))

    def _spawn(self, task):
        step = timedelta(days=RECURRENCE[task["recurrence"]])
        today = date.today()
        due = date.fromisoformat(task["due"]) if task["due"] else today
        due += step
        while due <= today:  # skip missed repeats instead of piling them up
            due += step
        keep = {k: task[k] for k in ("title", "subject", "priority", "recurrence")}
        return self.db.insert("tasks", {**keep, "due": due.isoformat(), "created_at": time.time()})

    def delete(self, task_id):
        self._get(task_id)
        self.db.delete("tasks", task_id)
        self._changed(task_id)
        return True
