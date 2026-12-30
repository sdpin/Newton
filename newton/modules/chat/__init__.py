"""Conversations with the tutor: attachments, streaming, history and search."""

import base64
import binascii
import builtins
import json
import logging
import re
import threading
import time

from newton.ai import prompts
from newton.ai.base import (
    Cancel, ChatRequest, Delta, Done, Document, Image, ProviderError, State, Turn, Usage,
)
from newton.ai.manager import PROVIDERS
from newton.core.registry import ApiError, Module

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT '',
    provider TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'done',
    error TEXT NOT NULL DEFAULT '',
    input_tokens INTEGER,
    output_tokens INTEGER,
    tags TEXT NOT NULL DEFAULT '',
    bookmarked INTEGER NOT NULL DEFAULT 0,
    feedback TEXT NOT NULL DEFAULT '',
    provider_state TEXT NOT NULL DEFAULT '',
    checked INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE INDEX messages_by_conversation ON messages(conversation_id, id);
CREATE TABLE attachments (
    id INTEGER PRIMARY KEY,
    message_id INTEGER REFERENCES messages(id) ON DELETE CASCADE,
    file TEXT NOT NULL,
    mime TEXT NOT NULL,
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    bytes INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);
CREATE INDEX attachments_by_message ON attachments(message_id);
CREATE VIRTUAL TABLE messages_fts USING fts5(content, content='messages', content_rowid='id');
CREATE TRIGGER messages_ai AFTER INSERT ON messages BEGIN
    INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER messages_ad AFTER DELETE ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, content) VALUES ('delete', old.id, old.content);
END;
CREATE TRIGGER messages_au AFTER UPDATE OF content ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, content) VALUES ('delete', old.id, old.content);
    INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END
"""
ADD_PAGES = "ALTER TABLE attachments ADD COLUMN pages INTEGER NOT NULL DEFAULT 0"
PDF = "application/pdf"
SUBJECTS = ("", "physics", "chemistry", "mathematics")
MAX_PDF_CHARS = 120_000  # extracted text per document, roughly 30k tokens

MAX_ATTACHMENTS = 6
MAX_HISTORY_IMAGES = 12  # older screenshots are dropped from requests to bound cost
MAX_HISTORY_BYTES = 12 * 1024 * 1024  # Gemini's inline limit is 20 MB after base64
FLUSH_SECONDS = 0.05


def fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 prefix query (no operator injection)."""
    words = re.findall(r"\w+", text, re.UNICODE)[:12]
    return " ".join(f'"{w}"*' for w in words)


def bound_images(turns: list) -> list:
    """Keep the newest images and PDFs within budget; say so where older ones were cut."""
    count, size, full = MAX_HISTORY_IMAGES, MAX_HISTORY_BYTES, False
    for position, turn in enumerate(reversed(turns)):
        omitted = []
        for attr, label in (("documents", "PDF(s)"), ("images", "image(s)")):
            items, kept = getattr(turn, attr), []
            for item in reversed(items):
                over = len(item.data) > size or (attr == "images" and count < 1)
                # The newest question always keeps its attachments.
                full = full or (position > 0 and over)
                if not full:
                    kept.insert(0, item)
                    count -= attr == "images"
                    size -= len(item.data)
            if len(kept) < len(items):
                setattr(turn, attr, kept)
                omitted.append(f"[{len(items) - len(kept)} earlier {label} omitted]")
        if omitted:
            turn.text = "\n".join([*omitted, turn.text])
    return turns


# Without this the search index keeps the words of deleted messages.
SECURE_SEARCH = "INSERT INTO messages_fts(messages_fts, rank) VALUES ('secure-delete', 1)"

class ChatModule(Module):
    id = "chat"
    title = "AI Workspace"
    description = "Ask doubts with screenshots and keep every explanation."
    optional = False
    order = 10
    migrations = (SCHEMA, ADD_PAGES, SECURE_SEARCH)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._active: dict[int, tuple] = {}  # conversation_id -> (thread, cancel)
        self._lock = threading.Lock()
        self.store = ctx.services["attachments"]
        ctx.db.execute(
            "UPDATE messages SET status='error', error='Interrupted before it finished.' "
            "WHERE status='streaming'"
        )

    @property
    def ai(self):
        return self.ctx.services["ai"]

    def api(self):
        return {
            "list": self.list,
            "get": self.get,
            "send": self.send,
            "stop": self.stop,
            "regenerate": self.regenerate,
            "rename": self.rename,
            "delete": self.delete,
            "pin": self.pin,
            "set_subject": self.set_subject,
            "attach": self.attach,
            "discard_attachment": self.discard_attachment,
            "pending_attachments": self.pending_attachments,
            "bookmark": self.bookmark,
            "bookmarks": self.bookmarks,
            "feedback": self.feedback,
            "search": self.search,
            "destination": self.destination,
            "outgoing": self.outgoing,
            "modes": prompts.modes,
        }

    def shutdown(self):
        for _thread, cancel in list(self._active.values()):
            cancel.cancel()
        for thread, _cancel in list(self._active.values()):
            thread.join(timeout=2)

    # -- attachments -----------------------------------------------------------
    def add_attachment(self, data: bytes, name: str = "screenshot.png") -> dict:
        """Store an image that will go out with the next message."""
        pending = self.db.scalar("SELECT COUNT(*) FROM attachments WHERE message_id IS NULL")
        if pending >= MAX_ATTACHMENTS:
            raise ApiError(f"You can attach at most {MAX_ATTACHMENTS} files to one message.")
        info = self.store.save(data)
        row_id = self.db.insert(
            "attachments", {**info, "name": name[:120], "created_at": time.time()}
        )
        attachment = self._attachment(self.db.one("SELECT * FROM attachments WHERE id=?", (row_id,)))
        self.ctx.emit("chat.attachment_added", attachment)
        return attachment

    def attach(self, data_b64: str, name: str = "image.png"):
        try:
            data = base64.b64decode(data_b64, validate=True)
        except (binascii.Error, ValueError):
            raise ApiError("That file could not be decoded.") from None
        return self.add_attachment(data, name)

    def pending_attachments(self):
        rows = self.db.query("SELECT * FROM attachments WHERE message_id IS NULL ORDER BY id")
        return [self._attachment(r) for r in rows]

    def discard_attachment(self, attachment_id: int):
        row = self.db.one(
            "SELECT * FROM attachments WHERE id=? AND message_id IS NULL", (attachment_id,)
        )
        if row:
            self.db.delete("attachments", attachment_id)
            self.store.remove(row["file"])
        return True

    @staticmethod
    def _attachment(row: dict) -> dict:
        return {
            "id": row["id"],
            "name": row["name"],
            "mime": row["mime"],
            "bytes": row["bytes"],
            "pages": row["pages"],
            "width": row["width"],
            "height": row["height"],
            "url": f"newton://app/attachment/{row['file']}",
        }

    # -- reading ----------------------------------------------------------------
    def list(self, query: str = "", subject: str = "", limit: int = 100):
        where, params = [], []
        if subject:
            where.append("c.subject = ?")
            params.append(subject)
        match = fts_query(query)
        if query.strip():
            clauses = ["c.title LIKE ? ESCAPE '\\'"]
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            params.append(f"%{escaped}%")
            if match:
                clauses.append(
                    "c.id IN (SELECT m.conversation_id FROM messages_fts f "
                    "JOIN messages m ON m.id = f.rowid WHERE messages_fts MATCH ?)"
                )
                params.append(match)
            where.append("(" + " OR ".join(clauses) + ")")
        sql = (
            "SELECT c.*, (SELECT COUNT(*) FROM messages WHERE conversation_id=c.id) AS count "
            "FROM conversations c "
            + ("WHERE " + " AND ".join(where) if where else "")
            + " ORDER BY c.pinned DESC, c.updated_at DESC LIMIT ?"
        )
        return self.db.query(sql, [*params, int(limit)])

    def search(self, query: str, limit: int = 30):
        match = fts_query(query)
        if not match:
            return []
        return self.db.query(
            "SELECT m.id AS message_id, m.conversation_id, c.title, m.role, m.created_at, "
            "snippet(messages_fts, 0, '[', ']', ' … ', 12) AS snippet "
            "FROM messages_fts JOIN messages m ON m.id = messages_fts.rowid "
            "JOIN conversations c ON c.id = m.conversation_id "
            "WHERE messages_fts MATCH ? ORDER BY rank LIMIT ?",
            (match, int(limit)),
        )

    def get(self, conversation_id: int):
        conversation = self.db.one("SELECT * FROM conversations WHERE id=?", (conversation_id,))
        if not conversation:
            raise ApiError("That conversation no longer exists.")
        messages = self.db.query(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (conversation_id,)
        )
        return {
            "conversation": conversation,
            "messages": [self._message(m) for m in messages],
            "busy": conversation_id in self._active,
        }

    def _message(self, row: dict) -> dict:
        attachments = self.db.query(
            "SELECT * FROM attachments WHERE message_id=? ORDER BY id", (row["id"],)
        )
        row.pop("provider_state", None)  # large and only meaningful to the provider
        return {
            **row,
            "checked": bool(row["checked"]),
            "tags": json.loads(row["tags"]) if row["tags"] else None,
            "bookmarked": bool(row["bookmarked"]),
            "attachments": [self._attachment(a) for a in attachments],
        }

    def message(self, message_id: int) -> dict:
        row = self.db.one("SELECT * FROM messages WHERE id=?", (message_id,))
        if not row:
            raise ApiError("That message no longer exists.")
        return self._message(row)

    def bookmarks(self, subject: str = ""):
        rows = self.db.query(
            "SELECT m.*, c.title AS conversation_title, c.subject, "
            "(SELECT q.content FROM messages q WHERE q.conversation_id=m.conversation_id "
            " AND q.role='user' AND q.id<m.id ORDER BY q.id DESC LIMIT 1) AS question "
            "FROM messages m JOIN conversations c ON c.id=m.conversation_id "
            "WHERE m.bookmarked=1 AND (?='' OR c.subject=?) ORDER BY m.created_at DESC",
            (subject, subject),
        )
        return [self._message(r) for r in rows]

    def destination(self, mode: str = ""):
        try:
            return self.ai.destination("study")
        except ProviderError as exc:
            return {"error": str(exc)}

    def outgoing(self, conversation_id: int | None = None,
                 attachment_ids: builtins.list | None = None, message_id: int | None = None):
        """What a send (or answering `message_id` again) would upload, and to where.

        `confirm` is set when the user asked to approve files leaving this computer.
        """
        ids = [int(i) for i in attachment_ids or []]
        before = None
        if message_id is not None:
            message = self.message(message_id)
            conversation_id, before = message["conversation_id"], message_id
        rows = self.db.query(
            "SELECT a.* FROM attachments a JOIN messages m ON m.id=a.message_id "
            "WHERE m.conversation_id=? AND (? IS NULL OR m.id<=?) ORDER BY a.id",
            (conversation_id, before, before),
        )
        if ids:
            marks = ",".join("?" * len(ids))
            rows += self.db.query(
                f"SELECT * FROM attachments WHERE message_id IS NULL AND id IN ({marks})", ids)
        result = {"confirm": False, "attachments": [self._attachment(r) for r in rows]}
        if rows and self.ctx.settings.get("privacy.confirm_external"):
            try:
                where = self.ai.destination("study")
            except ProviderError as exc:
                raise ApiError(str(exc)) from None
            result.update(host=where["host"], model=where["model"], confirm=not where["local"])
        return result

    def _require_consent(self, confirmed: bool, **what):
        if not confirmed and self.outgoing(**what)["confirm"]:
            raise ApiError("Confirm sending your files to the AI provider first.")

    def _check_limit(self):
        check = getattr(self.ai, "check_limit", None)
        if check:
            try:
                check()
            except ProviderError as exc:
                raise ApiError(str(exc)) from None

    # -- editing -------------------------------------------------------------
    def rename(self, conversation_id: int, title: str):
        title = title.strip()[:200]
        if not title:
            raise ApiError("A title cannot be empty.")
        self.db.update("conversations", conversation_id, {"title": title})
        return True

    def pin(self, conversation_id: int, pinned: bool):
        self.db.update("conversations", conversation_id, {"pinned": int(bool(pinned))})
        return True

    def set_subject(self, conversation_id: int, subject: str):
        if subject not in SUBJECTS:
            raise ApiError("Unknown subject.")
        self.db.update("conversations", conversation_id, {"subject": subject})
        return True

    def delete(self, conversation_id: int):
        with self._lock:
            self.stop(conversation_id)
            # SQLite reuses row ids, so the cancelled worker must lose ownership now.
            self._active.pop(conversation_id, None)
            files = self.db.query(
                "SELECT a.file FROM attachments a JOIN messages m ON m.id=a.message_id "
                "WHERE m.conversation_id=?",
                (conversation_id,),
            )
            self.db.delete("conversations", conversation_id)
        for row in files:
            self.store.remove(row["file"])
        return True

    def bookmark(self, message_id: int, on: bool = True):
        self.db.update("messages", message_id, {"bookmarked": int(bool(on))})
        return True

    def feedback(self, message_id: int, value: str):
        """'got_it' or 'confused'. Drives the revision queue."""
        if value not in ("got_it", "confused", ""):
            raise ApiError("Unknown feedback.")
        message = self.message(message_id)
        self.db.update("messages", message_id, {"feedback": value})
        self.ctx.emit(
            "chat.feedback",
            {"message_id": message_id, "value": value, "tags": message["tags"],
             "conversation_id": message["conversation_id"]},
        )
        return True

    # -- sending -----------------------------------------------------------------
    def send(self, text: str = "", conversation_id: int | None = None,
             attachment_ids: builtins.list | None = None, mode: str = "teacher",
             confirmed: bool = False):
        text = text.strip()
        attachment_ids = [int(i) for i in attachment_ids or []]
        if not text and not attachment_ids:
            raise ApiError("Type a question or attach a file first.")
        mode = prompts.normalise_mode(mode)
        profile = self._profile()
        self._check_new_attachments(attachment_ids, profile)
        self._check_limit()
        self._require_consent(confirmed, conversation_id=conversation_id,
                              attachment_ids=attachment_ids)
        with self._lock:
            if conversation_id is not None and conversation_id in self._active:
                raise ApiError("Wait for the current answer to finish, or stop it.")
            now = time.time()
            with self.db.transaction():
                if conversation_id is None:
                    conversation_id = self.db.insert(
                        "conversations",
                        {"title": self._title(text or self._first_name(attachment_ids)),
                         "created_at": now, "updated_at": now},
                    )
                elif not self.db.one("SELECT 1 FROM conversations WHERE id=?", (conversation_id,)):
                    raise ApiError("That conversation no longer exists.")
                user_id = self.db.insert(
                    "messages",
                    {"conversation_id": conversation_id, "role": "user", "content": text,
                     "mode": mode, "created_at": now},
                )
                linked = 0
                for attachment_id in attachment_ids:
                    linked += self.db.execute(
                        "UPDATE attachments SET message_id=? WHERE id=? AND message_id IS NULL",
                        (user_id, attachment_id),
                    ).rowcount
                if not text and not linked:
                    raise ApiError("That attachment is no longer available. Attach it again.")
            return self._start(conversation_id, user_id, mode, profile)

    def _check_new_attachments(self, ids: builtins.list, profile: dict):
        rows = [r for r in (self.db.one("SELECT * FROM attachments WHERE id=?", (i,))
                            for i in ids) if r]
        if any(r["mime"] != PDF for r in rows) and profile["vision"] is False:
            raise ApiError(
                f"'{profile['model']}' cannot read images. Pick a vision model in Settings."
            )
        if sum(r["bytes"] for r in rows) > MAX_HISTORY_BYTES:
            raise ApiError("These files are too large to send together. Send fewer at once.")
        provider = PROVIDERS.get(profile["kind"])
        if provider and not provider.native_pdf:
            for row in rows:
                if row["mime"] == PDF and not self.store.pdf_text(row["file"]):
                    raise ApiError(
                        f"'{row['name']}' has no selectable text (scanned pages). "
                        "Use Gemini or Claude, or attach screenshots of the pages."
                    )

    def _first_name(self, ids: builtins.list) -> str:
        row = self.db.one("SELECT name, mime FROM attachments WHERE id=?", (ids[0],)) if ids else None
        return row["name"] if row and row["mime"] == PDF else ""

    def regenerate(self, message_id: int, mode: str | None = None, confirmed: bool = False):
        """Answer the question behind `message_id` again, optionally in another mode."""
        message = self.message(message_id)
        conversation_id = message["conversation_id"]
        profile = self._profile()
        self._check_limit()  # before anything is deleted
        self._require_consent(confirmed, message_id=message_id)
        with self._lock:
            if conversation_id in self._active:
                raise ApiError("Wait for the current answer to finish, or stop it.")
            question = self.db.one(
                "SELECT * FROM messages WHERE conversation_id=? AND role='user' AND id<=? "
                "ORDER BY id DESC LIMIT 1",
                (conversation_id, message_id),
            )
            if not question:
                raise ApiError("There is no question to answer again.")
            mode = prompts.normalise_mode(mode or question["mode"])
            self.db.update("messages", question["id"], {"mode": mode})
            orphans = self.db.query(
                "SELECT a.file FROM attachments a JOIN messages m ON m.id=a.message_id "
                "WHERE m.conversation_id=? AND m.id>?",
                (conversation_id, question["id"]),
            )
            self.db.execute(
                "DELETE FROM messages WHERE conversation_id=? AND id>?",
                (conversation_id, question["id"]),
            )
            for row in orphans:
                self.store.remove(row["file"])
            return self._start(conversation_id, question["id"], mode, profile)

    def stop(self, conversation_id: int):
        entry = self._active.get(conversation_id)
        if entry:
            entry[1].cancel()
        return bool(entry)

    def _profile(self):
        try:
            return self.ai.resolve("study")
        except ProviderError as exc:
            raise ApiError(str(exc)) from None

    @staticmethod
    def _title(text: str) -> str:
        line = " ".join(text.split())
        if not line:
            return "Screenshot doubt"
        return line if len(line) <= 60 else line[:57].rstrip() + "…"

    def _start(self, conversation_id, user_id, mode, profile):
        now = time.time()
        assistant_id = self.db.insert(
            "messages",
            {"conversation_id": conversation_id, "role": "assistant", "mode": mode,
             "provider": profile["kind"], "model": profile["model"], "status": "streaming",
             "created_at": now},
        )
        self.db.update("conversations", conversation_id, {"updated_at": now})
        cancel = Cancel()
        thread = threading.Thread(
            target=self._generate,
            args=(conversation_id, assistant_id, mode, profile, cancel),
            name=f"chat-{conversation_id}",
            daemon=True,
        )
        self._active[conversation_id] = (thread, cancel)
        result = {
            "conversation_id": conversation_id,
            "user_message": self.message(user_id),
            "assistant_message": self.message(assistant_id),
        }
        self.ctx.emit("chat.started", result)
        thread.start()
        return result

    def build_turns(self, conversation_id: int, before_id: int, kind: str = "") -> builtins.list:
        """History for the request: finished messages only, roles merged, images bounded."""
        rows = self.db.query(
            "SELECT * FROM messages WHERE conversation_id=? AND id<? ORDER BY id",
            (conversation_id, before_id),
        )
        turns = []
        for row in rows:
            state = None
            if row["role"] == "assistant":
                if row["status"] not in ("done", "cancelled") or not row["content"]:
                    continue
                text, images, documents = row["content"], [], []
                if row["provider"] == kind and row["provider_state"]:
                    state = json.loads(row["provider_state"])
            else:
                attachments = self.db.query(
                    "SELECT * FROM attachments WHERE message_id=? ORDER BY id", (row["id"],)
                )
                images, documents, extracted = [], [], []
                provider = PROVIDERS.get(kind)
                native = bool(provider and provider.native_pdf)
                for a in attachments:
                    try:
                        if a["mime"] != PDF:
                            images.append(Image(a["mime"], self.store.read(a["file"])))
                        elif native:
                            documents.append(Document(PDF, self.store.read(a["file"]), a["name"]))
                        else:
                            extracted.append(self._pdf_material(a))
                    except (OSError, ApiError):
                        log.warning("attachment file unreadable: %s", a["file"])
                text = prompts.user_turn(row["content"], bool(images))
                if not text and (documents or extracted):
                    text = "Help me with the questions in this PDF."
                text = "\n\n".join([*extracted, text])
            if turns and turns[-1].role == row["role"]:
                turns[-1].text += "\n\n" + text
                turns[-1].images += images
                turns[-1].documents += documents
            else:
                turns.append(Turn(row["role"], text, images, state, documents))
        return bound_images(turns)

    def _pdf_material(self, attachment: dict) -> str:
        text = self.store.pdf_text(attachment["file"])
        if not text:
            text = "(This PDF has no selectable text; its pages could not be read.)"
        elif len(text) > MAX_PDF_CHARS:
            text = text[:MAX_PDF_CHARS] + "\n[rest of the PDF cut off: too long]"
        return prompts.material(f"PDF file: {attachment['name']}\n\n{text}")

    def _weak_chapters(self) -> str:
        """Filled in by the study module when it is enabled."""
        provider = self.ctx.services.get("weak_chapters")
        names = provider() if provider else []
        return f"weak chapters: {', '.join(names[:5])}" if names else ""

    def _effort(self, mode: str) -> str:
        chosen = self.ctx.settings.get("chat.effort")
        return prompts.effort_for(mode) if chosen == "auto" else chosen

    def _generate(self, conversation_id, message_id, mode, profile, cancel):
        parts, pending, usage, done, state = [], [], Usage(), Done(), None
        status, error, last_flush = "done", "", time.monotonic()

        def flush():
            nonlocal pending, last_flush
            if pending:
                chunk = "".join(pending)
                pending = []
                self.ctx.emit(
                    "chat.delta",
                    {"conversation_id": conversation_id, "message_id": message_id, "text": chunk},
                )
            last_flush = time.monotonic()

        try:
            request = ChatRequest(
                model=profile["model"],
                system=prompts.system_prompt(self.ctx.settings, mode, self._weak_chapters()),
                turns=self.build_turns(conversation_id, message_id, profile["kind"]),
                effort=self._effort(mode),
            )
            for event in self.ai.provider(profile).stream(request, cancel):
                if isinstance(event, Delta):
                    parts.append(event.text)
                    pending.append(event.text)
                    if time.monotonic() - last_flush >= FLUSH_SECONDS:
                        flush()
                elif isinstance(event, Usage):
                    usage = event
                elif isinstance(event, Done):
                    done = event
                elif isinstance(event, State):
                    state = event.data
        except ProviderError as exc:
            status, error = "error", str(exc)
        except Exception:
            log.exception("generation failed")
            status, error = "error", "Something went wrong while generating the answer."
        finally:
            if cancel.is_set():
                status, error = "cancelled", ""
            elif status == "done" and done.stop_reason == "refusal":
                status, error = "error", "The model declined to answer this request."
            elif status == "done" and not parts:
                status, error = "error", "The model returned an empty answer."
            elif status == "done" and done.stop_reason == "length":
                error = "The answer hit the length limit. Ask it to continue."
            try:
                self._finish(conversation_id, message_id, "".join(parts), status, error,
                             usage, done, state, cancel, flush)
            finally:
                self._release(conversation_id, cancel)
                self.ctx.db.close()

    def _release(self, conversation_id, cancel):
        entry = self._active.get(conversation_id)
        if entry and entry[1] is cancel:
            self._active.pop(conversation_id, None)

    def _finish(self, conversation_id, message_id, raw, status, error, usage, done, state,
                cancel, flush):
        entry = self._active.get(conversation_id)
        if entry and entry[1] is cancel:
            flush()
        content, tags = prompts.split_tags(raw)
        values = {
            "content": content,
            "status": status,
            "error": error,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "tags": json.dumps(tags) if tags else "",
        }
        if done.model:
            values["model"] = done.model
        values["checked"] = int(done.checked)
        if state and status == "done":
            values["provider_state"] = json.dumps(state)
        with self._lock:
            entry = self._active.get(conversation_id)
            if not entry or entry[1] is not cancel:
                return  # conversation was deleted while we were generating
            if not self.db.update("messages", message_id, values):
                return
            if tags and tags.get("subject"):
                self.db.execute(
                    "UPDATE conversations SET subject=? WHERE id=? AND subject=''",
                    (tags["subject"], conversation_id),
                )
            self.db.update("conversations", conversation_id, {"updated_at": time.time()})
            self._release(conversation_id, cancel)
        message = self.message(message_id)
        self.ctx.emit("chat.done", {"conversation_id": conversation_id, "message": message})
        if status == "done":
            self.ctx.emit(
                "chat.answered",
                {"conversation_id": conversation_id, "message_id": message_id, "tags": tags},
            )
