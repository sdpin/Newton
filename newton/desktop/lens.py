"""Search a screen region with Google Lens: no AI provider, API key or image host.

The picture goes into a small private web page under $XDG_RUNTIME_DIR. Opened in the
default browser, that page attaches it to a form and posts it straight to Google.

The browser has to do the upload itself: Google ties the results to the client that
sent the picture, so a results URL obtained from Python shows no picture elsewhere.

If the page cannot be opened, the picture is copied to the clipboard and Google's
upload box is opened instead, where one Ctrl+V searches it. See docs/lens.md.
"""

import base64
import logging
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from newton import paths
from newton.core.registry import ApiError

log = logging.getLogger(__name__)

# Not a documented API: it is the form Google's own "search by image" posts to.
UPLOAD_URL = "https://lens.google.com/v3/upload"
PASTE_URL = "https://www.google.com/?olud"  # google.com with the image upload box open
LIFETIME = 60.0  # seconds the page stays on disk; a cold browser start fits easily
MAX_BYTES = 20 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PREFIX, SUFFIX = "lens-", ".html"

OPENED = "Opening Google Lens in your browser."
PASTE_NEEDED = "Your selection is copied. Press Ctrl+V on the Google page to search it."

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Opening Google Lens</title>
<style>
body { font: 16px/1.5 system-ui, sans-serif; max-width: 40rem; margin: 3rem auto; padding: 0 1rem }
img { max-width: 100%; max-height: 50vh; border: 1px solid #888 }
</style>
<p>Sending your selection to Google Lens&hellip;</p>
<div id="help" hidden>
<p>Still on this page? A slow connection can take a while. If nothing happens, press
<b>Try again</b>. Or right-click the picture, choose <b>Copy image</b>, open
<a href="__PASTE__">Google image search</a> and press <b>Ctrl+V</b>.</p>
<p><button type="button" id="again">Try again</button></p>
</div>
<noscript><p>Scripts are blocked. Right-click the picture, choose <b>Copy image</b>, open
<a href="__PASTE__">Google image search</a> and press <b>Ctrl+V</b>.</p></noscript>
<p><img id="shot" alt="Your selection" src="data:image/png;base64,__DATA__"></p>
<form id="lens" method="post" enctype="multipart/form-data">
<input type="file" name="encoded_image" hidden>
<input type="hidden" name="processed_image_dimensions" value="__SIZE__">
</form>
<script>
"use strict";
const form = document.getElementById("lens");
const help = document.getElementById("help");
function send() {
  try {
    const text = atob(document.getElementById("shot").src.split(",")[1]);
    const bytes = Uint8Array.from(text, c => c.charCodeAt(0));
    const files = new DataTransfer();
    files.items.add(new File([bytes], "image.png", {type: "image/png"}));
    form.elements.encoded_image.files = files.files;
    form.action = "__UPLOAD__?ep=ccm&s=&st=" + Date.now();
    form.submit();
  } catch (error) {
    help.hidden = false;
  }
}
document.getElementById("again").addEventListener("click", send);
setTimeout(() => { help.hidden = false; }, 8000);
send();
</script>
</html>
"""


def handoff_dir() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and os.path.isdir(runtime):
        return paths.private_dir(Path(runtime) / "newton")  # tmpfs, cleared at logout
    return paths.private_dir(paths.cache_dir() / "lens")


def build_page(png_bytes: bytes) -> str:
    """The self-submitting page for one picture."""
    width, height = _png_size(png_bytes)
    return (PAGE.replace("__PASTE__", PASTE_URL)
            .replace("__UPLOAD__", UPLOAD_URL)
            .replace("__SIZE__", f"{width},{height}")
            .replace("__DATA__", base64.b64encode(png_bytes).decode("ascii")))


def search(png_bytes: bytes, open_url, copy_image=None) -> str:
    """Send a PNG to Google Lens in the default browser.

    `open_url(url)` opens a URL and may return False to report failure.
    `copy_image(png_bytes)` is only used by the fallback; by default the Qt clipboard.
    Returns OPENED, or PASTE_NEEDED when the user has to press Ctrl+V (tell them).
    Raises ApiError when neither way works.
    """
    page = build_page(png_bytes)  # rejects unusable input before anything happens
    path = None
    try:
        cleanup(older_than=LIFETIME)
        path = _write_private(page)
        if _open_page(path.as_uri(), open_url):
            _delete_later(path)
            return OPENED
        log.warning("the browser did not accept the Google Lens page")
    except Exception:
        log.exception("could not open the Google Lens page")
    if path:
        path.unlink(missing_ok=True)
    return _paste_fallback(png_bytes, open_url, copy_image or _copy_to_clipboard)


def cleanup(older_than: float = 0.0) -> None:
    """Delete handoff pages, including any left behind by an earlier run."""
    try:
        for file in handoff_dir().glob(f"{PREFIX}*{SUFFIX}"):
            if time.time() - file.stat().st_mtime >= older_than:
                file.unlink(missing_ok=True)
    except OSError:
        log.warning("could not clean up old Google Lens pages", exc_info=True)


def _png_size(data: bytes) -> tuple[int, int]:
    if not data or len(data) < 24 or not data.startswith(PNG_MAGIC):
        raise ApiError("There is no picture to search.")
    if len(data) > MAX_BYTES:
        raise ApiError("That selection is too large for Google Lens. Select a smaller area.")
    return struct.unpack(">II", data[16:24])


def _write_private(page: str) -> Path:
    handle, name = tempfile.mkstemp(prefix=PREFIX, suffix=SUFFIX, dir=handoff_dir())  # mode 0600
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(page)
    except OSError:
        Path(name).unlink(missing_ok=True)
        raise
    return Path(name)


def _delete_later(path: Path) -> None:
    timer = threading.Timer(LIFETIME, path.unlink, kwargs={"missing_ok": True})
    timer.daemon = True
    timer.start()


def _open_page(url: str, open_url) -> bool:
    command = _browser_command(url)
    if command:
        done = subprocess.run(command, check=False, timeout=10,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if done.returncode == 0:
            return True
    return open_url(url) is not False


def _browser_command(url: str) -> list[str] | None:
    """A local .html file opens in the text/html app, which need not be the web browser.

    Only when the two differ, return a command that starts the browser itself.
    """
    if not (shutil.which("xdg-mime") and shutil.which("gio")):
        return None
    browser = _default_app("x-scheme-handler/https")
    if not browser or browser == _default_app("text/html"):
        return None
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    for root in [home, *system.split(":")]:
        entry = Path(root) / "applications" / browser
        if root and entry.is_file():
            return ["gio", "launch", str(entry), url]
    return None


def _default_app(mime: str) -> str:
    try:
        result = subprocess.run(["xdg-mime", "query", "default", mime], check=False,
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()


def _paste_fallback(png_bytes: bytes, open_url, copy_image) -> str:
    try:
        copy_image(png_bytes)
    except Exception:
        log.exception("could not copy the selection")
        raise ApiError("Google Lens could not be opened.") from None
    try:
        if open_url(PASTE_URL) is not False:
            return PASTE_NEEDED
    except Exception:
        log.exception("could not open Google")
    raise ApiError("Your browser could not be opened. The selection is copied: "
                   "open google.com, click the camera icon and press Ctrl+V.")


def _copy_to_clipboard(png_bytes: bytes) -> None:
    from PySide6.QtGui import QGuiApplication, QImage

    image = QImage.fromData(png_bytes, "PNG")
    if QGuiApplication.instance() is None or image.isNull():
        raise RuntimeError("no clipboard available")
    QGuiApplication.clipboard().setImage(image)
