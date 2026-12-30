"""Small SQLite layer: one connection per thread, per-module migrations, safe backups."""

import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$", re.IGNORECASE)


def _ident(name: str) -> str:
    """Table and column names are interpolated into SQL, so they must be plain identifiers."""
    if not _IDENTIFIER.match(name):
        raise ValueError(f"bad SQL identifier: {name!r}")
    return name


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._migration_lock = threading.Lock()
        if not self.path.exists():
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        self.conn().execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " module TEXT NOT NULL, version INTEGER NOT NULL, PRIMARY KEY (module, version))"
        )

    def conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            # isolation_level=None: autocommit, transactions are explicit.
            conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA secure_delete = ON")  # deleted text is overwritten
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            self._local.conn = conn
        return conn

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # -- queries ---------------------------------------------------------
    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        return self.conn().execute(sql, params)

    def query(self, sql: str, params=()) -> list[dict]:
        return [dict(row) for row in self.execute(sql, params).fetchall()]

    def one(self, sql: str, params=()) -> dict | None:
        row = self.execute(sql, params).fetchone()
        return dict(row) if row else None

    def scalar(self, sql: str, params=()):
        row = self.execute(sql, params).fetchone()
        return row[0] if row else None

    def insert(self, table: str, values: dict) -> int:
        cols = ", ".join(_ident(c) for c in values)
        marks = ", ".join("?" for _ in values)
        cur = self.execute(
            f"INSERT INTO {_ident(table)} ({cols}) VALUES ({marks})", list(values.values())
        )
        return cur.lastrowid

    def update(self, table: str, row_id: int, values: dict) -> int:
        if not values:
            return 0
        sets = ", ".join(f"{_ident(c)} = ?" for c in values)
        cur = self.execute(
            f"UPDATE {_ident(table)} SET {sets} WHERE id = ?", [*values.values(), row_id]
        )
        return cur.rowcount

    def delete(self, table: str, row_id: int) -> int:
        return self.execute(f"DELETE FROM {_ident(table)} WHERE id = ?", (row_id,)).rowcount

    @contextmanager
    def transaction(self):
        conn = self.conn()
        if conn.in_transaction:  # nested use joins the outer transaction
            yield conn
            return
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        else:
            conn.execute("COMMIT")

    # -- schema ----------------------------------------------------------
    def migrate(self, module: str, scripts) -> None:
        """Apply the not-yet-applied scripts of one module, each atomically."""
        _ident(module)
        with self._migration_lock:
            done = {
                r["version"]
                for r in self.query(
                    "SELECT version FROM schema_migrations WHERE module = ?", (module,)
                )
            }
            conn = self.conn()
            for version, script in enumerate(scripts, start=1):
                if version in done:
                    continue
                try:
                    conn.executescript(
                        f"BEGIN IMMEDIATE;\n{script};\n"
                        f"INSERT INTO schema_migrations VALUES ('{module}', {version});\nCOMMIT;"
                    )
                except BaseException:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise

    def backup(self, destination: Path | str) -> Path:
        """Consistent copy of the live database using SQLite's online backup API."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        target = sqlite3.connect(destination)
        try:
            self.conn().backup(target)
        finally:
            target.close()
        return destination
