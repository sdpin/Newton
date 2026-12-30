"""Tasks: subject, priority, due date and daily/weekly recurrence."""

import time
from datetime import date, timedelta

from newton.ai.prompts import chapter_index, syllabus
from newton.core.registry import ApiError, Module

SUBJECTS = ("", "physics", "chemistry", "mathematics")
RECURRENCE = {"": 0, "daily": 1, "weekly": 7}
ORDER = "ORDER BY due IS NULL, due, priority DESC, id"
TEMPLATES = {
    "chapter": ("Chapter preparation", ("Theory", "NCERT", "Solved examples", "Past papers",
                                        "Formula sheet", "Revision")),
    "mock": ("Mock test day", ("Skim formula sheets", "Sit the mock under exam conditions",
                               "Check answers and note the score", "Analyse every mistake",
                               "Add weak chapters to revision")),
}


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
        """CREATE TABLE task_checklists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            template TEXT NOT NULL,
            title TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT '',
            chapter TEXT NOT NULL DEFAULT '',
            due TEXT,
            created_at REAL NOT NULL
        );
        CREATE TABLE task_checklist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checklist_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )""",
    )

    def api(self):
        return {
            "list": self.list, "today": self.today, "add": self.add, "update": self.update,
            "set_done": self.set_done, "delete": self.delete,
            "templates": self.templates, "checklists": self.checklists,
            "add_checklist": self.add_checklist, "set_item": self.set_item,
            "delete_checklist": self.delete_checklist,
        }

    # -- checklists ----------------------------------------------------------
    def templates(self):
        return {
            "templates": [{"id": k, "name": name, "items": list(items)}
                          for k, (name, items) in TEMPLATES.items()],
            "subjects": [{"id": s["id"], "name": s["name"], "chapters": [
                             {"id": c["id"], "name": c["name"]} for c in s["chapters"]]}
                         for s in syllabus()["subjects"]],
        }

    def checklists(self):
        items = {}
        for row in self.db.query("SELECT * FROM task_checklist_items ORDER BY id"):
            items.setdefault(row["checklist_id"], []).append(
                {"id": row["id"], "title": row["title"], "done": bool(row["done"])})
        out = []
        for row in self.db.query("SELECT * FROM task_checklists ORDER BY due IS NULL, due, id"):
            own = items.get(row["id"], [])
            out.append({**row, "items": own, "total": len(own),
                        "done_count": sum(i["done"] for i in own)})
        return sorted(out, key=lambda c: c["done_count"] == c["total"])  # finished ones last

    def add_checklist(self, template, chapter="", due=None):
        if template not in TEMPLATES:
            raise ApiError("Unknown checklist template.")
        due = self._clean({"due": due})["due"]
        name, steps = TEMPLATES[template]
        subject = ""
        if template == "chapter":
            info = chapter_index().get(chapter)
            if info is None:
                raise ApiError("Pick a chapter.")
            if self.db.one("SELECT id FROM task_checklists WHERE chapter = ?", (chapter,)):
                raise ApiError("That chapter already has a checklist.")
            title, subject = info["name"], info["subject"]
        else:
            chapter, due = "", due or date.today().isoformat()
            title = name
        with self.db.transaction():
            checklist_id = self.db.insert("task_checklists", {
                "template": template, "title": title, "subject": subject,
                "chapter": chapter, "due": due, "created_at": time.time()})
            for step in steps:
                self.db.insert("task_checklist_items",
                               {"checklist_id": checklist_id, "title": step})
        self._changed(None)
        return next(c for c in self.checklists() if c["id"] == checklist_id)

    def set_item(self, item_id, done=True):
        if self.db.one("SELECT id FROM task_checklist_items WHERE id = ?", (item_id,)) is None:
            raise ApiError("That checklist no longer exists.")
        self.db.update("task_checklist_items", item_id, {"done": int(bool(done))})
        self._changed(None)
        return True

    def delete_checklist(self, checklist_id):
        with self.db.transaction():
            self.db.execute("DELETE FROM task_checklist_items WHERE checklist_id = ?", (checklist_id,))
            self.db.delete("task_checklists", checklist_id)
        self._changed(None)
        return True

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
