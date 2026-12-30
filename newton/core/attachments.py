"""Image and PDF files attached to chat messages.

Files are stored under data/attachments with random names. The image processor is
injected: the desktop app installs one that downscales with Qt, tests use the
header-sniffing default.
"""

import shutil
import struct
import subprocess
import uuid
from pathlib import Path

from .registry import ApiError

MAX_INPUT_BYTES = 25 * 1024 * 1024
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif",
              "application/pdf": "pdf"}
MAX_PDF_BYTES = 12 * 1024 * 1024  # Gemini's inline limit is 20 MB after base64
MAX_PDF_PAGES = 200


def is_pdf(data: bytes) -> bool:
    return data[:5] == b"%PDF-"


def _qt_pages(path: Path) -> list:
    try:
        from PySide6.QtPdf import QPdfDocument
    except ImportError:
        raise ApiError("PDF support (QtPdf) is not installed.") from None
    doc = QPdfDocument(None)
    try:
        if doc.load(str(path)) != QPdfDocument.Error.None_:
            raise ApiError("This PDF is damaged or password protected.")
        return [doc.getAllText(i).text() for i in range(min(doc.pageCount(), MAX_PDF_PAGES + 1))]
    finally:
        doc.close()


def pdf_pages(path: Path) -> list:
    """The selectable text of each page (empty strings for scanned pages)."""
    tool = shutil.which("pdftotext")
    if not tool:
        return _qt_pages(path)
    try:
        run = subprocess.run(
            [tool, "-l", str(MAX_PDF_PAGES + 1), "-enc", "UTF-8", str(path), "-"],
            capture_output=True, timeout=30, check=False,
        )
    except subprocess.TimeoutExpired:
        raise ApiError("That PDF took too long to read.") from None
    if run.returncode != 0:
        raise ApiError("This PDF is damaged or password protected.")
    # pdftotext ends every page with a form feed.
    return run.stdout.decode("utf-8", "replace").split("\f")[:-1]


def sniff(data: bytes):
    """Return (mime, width, height) from the file header, or raise ApiError."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return ("image/png", *struct.unpack(">II", data[16:24]))
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return ("image/gif", *struct.unpack("<HH", data[6:10]))
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ("image/webp", 0, 0)
        if data[:2] == b"\xff\xd8":
            offset = 2
            while offset + 9 < len(data):
                marker = data[offset + 1]
                length = struct.unpack(">H", data[offset + 2 : offset + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    height, width = struct.unpack(">HH", data[offset + 5 : offset + 9])
                    return ("image/jpeg", width, height)
                offset += 2 + length
            return ("image/jpeg", 0, 0)
    except struct.error:
        pass
    raise ApiError("Only PDF files and PNG, JPEG, WebP and GIF images can be attached.")


def passthrough(data: bytes):
    mime, width, height = sniff(data)
    if len(data) > 5 * 1024 * 1024:
        raise ApiError("That image is larger than 5 MB.")
    return data, mime, width, height


class AttachmentStore:
    def __init__(self, directory: Path, processor=passthrough):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.processor = processor

    def save(self, data: bytes) -> dict:
        if not data:
            raise ApiError("That file is empty.")
        if is_pdf(data):
            return self._save_pdf(data)
        if len(data) > MAX_INPUT_BYTES:
            raise ApiError("That image is too large.")
        sniff(data)  # reject non-images before handing bytes to a decoder
        data, mime, width, height = self.processor(data)
        name = self._write(data, mime)
        return {"file": name, "mime": mime, "width": width, "height": height, "bytes": len(data)}

    def _write(self, data: bytes, mime: str) -> str:
        name = f"{uuid.uuid4().hex}.{EXTENSIONS[mime]}"
        path = self.directory / name
        path.touch(mode=0o600)
        path.write_bytes(data)
        return name

    def _save_pdf(self, data: bytes) -> dict:
        if len(data) > MAX_PDF_BYTES:
            raise ApiError(f"That PDF is larger than {MAX_PDF_BYTES // (1024 * 1024)} MB.")
        name = self._write(data, "application/pdf")
        try:
            pages = len(pdf_pages(self.path(name)))
            if not pages:
                raise ApiError("This file could not be read as a PDF.")
            if pages > MAX_PDF_PAGES:
                raise ApiError(f"That PDF has more than {MAX_PDF_PAGES} pages. Split it first.")
        except BaseException:
            self.remove(name)
            raise
        return {"file": name, "mime": "application/pdf", "width": 0, "height": 0,
                "bytes": len(data), "pages": pages}

    def pdf_text(self, name: str) -> str:
        pages = pdf_pages(self.path(name))
        return "\n\n".join(
            f"[page {number}]\n{text.strip()}"
            for number, text in enumerate(pages, start=1) if text.strip()
        )

    def path(self, name: str) -> Path:
        # Names come from our database, but never let one climb out of the directory.
        return self.directory / Path(name).name

    def read(self, name: str) -> bytes:
        return self.path(name).read_bytes()

    def remove(self, name: str) -> None:
        self.path(name).unlink(missing_ok=True)
