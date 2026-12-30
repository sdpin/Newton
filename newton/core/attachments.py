"""Image files attached to chat messages.

Files are stored under data/attachments with random names. The image processor is
injected: the desktop app installs one that downscales with Qt, tests use the
header-sniffing default.
"""

import struct
import uuid
from pathlib import Path

from .registry import ApiError

MAX_INPUT_BYTES = 25 * 1024 * 1024
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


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
    raise ApiError("Only PNG, JPEG, WebP and GIF images can be attached.")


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
            raise ApiError("The image is empty.")
        if len(data) > MAX_INPUT_BYTES:
            raise ApiError("That image is too large.")
        sniff(data)  # reject non-images before handing bytes to a decoder
        data, mime, width, height = self.processor(data)
        name = f"{uuid.uuid4().hex}.{EXTENSIONS[mime]}"
        path = self.directory / name
        path.touch(mode=0o600)
        path.write_bytes(data)
        return {"file": name, "mime": mime, "width": width, "height": height, "bytes": len(data)}

    def path(self, name: str) -> Path:
        # Names come from our database, but never let one climb out of the directory.
        return self.directory / Path(name).name

    def read(self, name: str) -> bytes:
        return self.path(name).read_bytes()

    def remove(self, name: str) -> None:
        self.path(name).unlink(missing_ok=True)
