"""Read a local PDF, then crop part of a page and ask the tutor about it.

JavaScript only ever names files by database id. Paths enter the database solely
through the native file dialog.
"""

import base64
import logging
import time
from pathlib import Path

from newton.core.registry import ApiError, Module

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE pdf_files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    pages INTEGER NOT NULL DEFAULT 0,
    page INTEGER NOT NULL DEFAULT 0,
    opened_at REAL NOT NULL
);
"""

MAX_RECENT = 20
MIN_ZOOM, MAX_ZOOM = 0.5, 3.0
CSS_PER_POINT = 96 / 72
SHARPNESS = 1.5       # render above CSS size so crops stay legible
MAX_SIDE = 4000       # pixels


class PdfModule(Module):
    id = "pdf"
    title = "PDF"
    description = "Open a PDF and ask about any part of a page."
    order = 45
    migrations = (SCHEMA,)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._doc = None
        self._doc_path = None

    def api(self):
        # None of these is background: Qt widgets and the document live on the UI thread.
        return {
            "recent": self.recent,
            "open": self.open,
            "show": self.show,
            "render": self.render,
            "forget": self.forget,
        }

    def shutdown(self):
        self._close()

    # -- files ------------------------------------------------------------------
    def recent(self):
        rows = self.db.query(
            "SELECT * FROM pdf_files ORDER BY opened_at DESC, id DESC LIMIT ?", (MAX_RECENT,)
        )
        return [self._info(r) for r in rows]

    def open(self):
        """Ask the user for a file. Returns None if they cancel."""
        path = self._choose()
        return self.add_path(path) if path else None

    def show(self, file_id: int):
        row = self._row(file_id)
        self._load(row["path"])
        self.db.update("pdf_files", row["id"], {"opened_at": time.time()})
        return self._info(row)

    def forget(self, file_id: int):
        row = self._row(file_id)
        if row["path"] == self._doc_path:
            self._close()
        self.db.delete("pdf_files", row["id"])
        return True

    def add_path(self, path: str) -> dict:
        """Remember a file the user picked. Deliberately not part of the API."""
        path = str(Path(path).resolve())
        pages = self._load(path).pageCount()
        values = {"name": Path(path).name, "pages": pages, "opened_at": time.time()}
        row = self.db.one("SELECT id FROM pdf_files WHERE path=?", (path,))
        if row:
            self.db.update("pdf_files", row["id"], values)
            file_id = row["id"]
        else:
            file_id = self.db.insert("pdf_files", {"path": path, **values})
        return self._info(self._row(file_id))

    # -- pages ------------------------------------------------------------------
    def render(self, file_id: int, page: int = 0, zoom: float = 1.0):
        """One page as a PNG data: URL, with its on-screen size in CSS pixels."""
        row = self._row(file_id)
        doc = self._load(row["path"])
        try:
            page, zoom = int(page), float(zoom)
        except (TypeError, ValueError):
            raise ApiError("That page or zoom level is not valid.") from None
        pages = doc.pageCount()
        page = max(0, min(page, pages - 1))
        zoom = max(MIN_ZOOM, min(zoom, MAX_ZOOM)) if zoom == zoom else 1.0

        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
        from PySide6.QtGui import QImage, QPainter

        points = doc.pagePointSize(page)
        width = points.width() * CSS_PER_POINT * zoom
        height = points.height() * CSS_PER_POINT * zoom
        scale = min(SHARPNESS, MAX_SIDE / max(width, height, 1))
        size = QSize(max(1, round(width * scale)), max(1, round(height * scale)))
        rendered = doc.render(page, size)
        if rendered.isNull():
            raise ApiError("This page could not be drawn.")
        # Pages have a transparent background: put paper behind them.
        image = QImage(rendered.size(), QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        painter.drawImage(0, 0, rendered)
        painter.end()
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        buffer.close()

        self.db.update("pdf_files", row["id"], {"page": page, "pages": pages})
        return {
            "url": "data:image/png;base64," + base64.b64encode(data.data()).decode("ascii"),
            "width": round(width),
            "height": round(height),
            "page": page,
            "pages": pages,
            "zoom": zoom,
        }

    # -- internals --------------------------------------------------------------
    def _choose(self) -> str:
        from newton import runtime

        runtime.prepare()
        from PySide6.QtWidgets import QApplication, QFileDialog

        if not isinstance(QApplication.instance(), QApplication):
            raise ApiError("Opening files needs the desktop app.")
        row = self.db.one("SELECT path FROM pdf_files ORDER BY opened_at DESC LIMIT 1")
        start = str(Path(row["path"]).parent) if row else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            QApplication.activeWindow(), "Open a PDF", start, "PDF documents (*.pdf *.PDF)"
        )
        return path

    def _load(self, path: str):
        if self._doc is not None and self._doc_path == path:
            return self._doc
        if not Path(path).is_file():
            raise ApiError("That file has been moved or deleted.")
        from newton import runtime

        runtime.prepare()
        try:
            from PySide6.QtPdf import QPdfDocument
        except ImportError:
            log.exception("QtPdf is not available")
            raise ApiError("PDF support (QtPdf) is not installed.") from None

        doc = QPdfDocument(None)
        error = doc.load(path)
        if error == QPdfDocument.Error.IncorrectPassword:
            raise ApiError("This PDF is password protected.")
        if error != QPdfDocument.Error.None_ or doc.pageCount() < 1:
            raise ApiError("This file could not be read as a PDF.")
        self._close()
        self._doc, self._doc_path = doc, path
        return doc

    def _close(self):
        if self._doc is not None:
            self._doc.close()
        self._doc = self._doc_path = None

    def _row(self, file_id: int) -> dict:
        row = self.db.one("SELECT * FROM pdf_files WHERE id=?", (file_id,))
        if not row:
            raise ApiError("That PDF is no longer in your recent files.")
        return row

    @staticmethod
    def _info(row: dict) -> dict:
        return {k: row[k] for k in ("id", "name", "pages", "page")}
