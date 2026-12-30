"""Subject-wise revision notes (markdown + LaTeX)."""

import time

from newton.core.registry import ApiError, Module

SUBJECTS = ("", "physics", "chemistry", "mathematics")


class Notes(Module):
    id = "notes"
    title = "Notes"
    description = "Subject-wise notes and formula sheets"
    order = 70
    migrations = (
        """CREATE TABLE notes_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            subject TEXT NOT NULL DEFAULT '',
            pinned INTEGER NOT NULL DEFAULT 0,
            formula INTEGER NOT NULL DEFAULT 0,
            created REAL NOT NULL,
            updated REAL NOT NULL
        )""",
    )

    def api(self):
        return {"list": self.list, "get": self.get, "create": self.create,
                "update": self.update, "delete": self.delete}

    def list(self, query="", subject="", formula=False):
        where, args = [], []
        for word in str(query or "").split():
            like = "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where.append("(title LIKE ? ESCAPE '\\' OR body LIKE ? ESCAPE '\\')")
            args += [like, like]
        if subject:
            where.append("subject = ?")
            args.append(subject)
        if formula:
            where.append("formula = 1")
        clause = "WHERE " + " AND ".join(where) if where else ""
        return self.db.query(
            "SELECT id, title, subject, pinned, formula, updated, substr(body, 1, 120) AS snippet "
            f"FROM notes_notes {clause} ORDER BY pinned DESC, updated DESC, id DESC", args)

    def get(self, id):
        note = self.db.one("SELECT * FROM notes_notes WHERE id = ?", (id,))
        if not note:
            raise ApiError("That note no longer exists.")
        return note

    def create(self, title="", body="", subject="", pinned=False, formula=False):
        now = time.time()
        note_id = self.db.insert("notes_notes", {
            "title": self._title(title), "body": str(body or ""),
            "subject": subject if subject in SUBJECTS else "",
            "pinned": int(bool(pinned)), "formula": int(bool(formula)),
            "created": now, "updated": now,
        })
        self.ctx.emit("notes.changed", {"id": note_id})
        return self.get(note_id)

    def update(self, id, title=None, body=None, subject=None, pinned=None, formula=None):
        self.get(id)
        values = {"updated": time.time()}
        if title is not None:
            values["title"] = self._title(title)
        if body is not None:
            values["body"] = str(body)
        if subject is not None:
            values["subject"] = subject if subject in SUBJECTS else ""
        if pinned is not None:
            values["pinned"] = int(bool(pinned))
        if formula is not None:
            values["formula"] = int(bool(formula))
        self.db.update("notes_notes", id, values)
        self.ctx.emit("notes.changed", {"id": id})
        return self.get(id)

    def delete(self, id):
        self.db.delete("notes_notes", id)
        self.ctx.emit("notes.changed", {"id": id})
        return True

    @staticmethod
    def _title(title):
        return str(title or "").strip()[:200] or "Untitled note"
