import base64
import os
import re
import stat
import struct
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import urlsplit
from urllib.request import url2pathname

from newton.core.registry import ApiError
from newton.desktop import lens
from newton.modules.lens import LensModule


def png(width=3, height=2) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    return (lens.PNG_MAGIC + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class Opener:
    """Stands in for the browser: records URLs and reads the page while it exists."""

    def __init__(self, *results):
        self.results = list(results)
        self.urls, self.pages = [], []

    def __call__(self, url):
        self.urls.append(url)
        if url.startswith("file:"):
            path = Path(url2pathname(urlsplit(url).path))
            self.pages.append((path, stat.S_IMODE(path.stat().st_mode), path.read_text("utf-8")))
        return self.results.pop(0) if self.results else True


class LensTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.runtime = Path(temp.name)
        env = mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": temp.name,
                                           "NEWTON_HOME": str(self.runtime / "home")})
        env.start()
        self.addCleanup(env.stop)
        # Never look at, or launch, the real default browser from a test.
        command = mock.patch.object(lens, "_browser_command", return_value=None)
        self.command = command.start()
        self.addCleanup(command.stop)
        self.copied = []

    def pages(self):
        return list((self.runtime / "newton").glob("lens-*.html"))

    def test_page_is_private_and_carries_the_picture(self):
        data, opener = png(), Opener()
        self.assertEqual(lens.search(data, opener, self.copied.append), lens.OPENED)
        path, mode, page = opener.pages[0]
        self.assertEqual(mode, 0o600)
        self.assertEqual(path.parent, self.runtime / "newton")
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        self.assertIn(base64.b64encode(data).decode(), page)
        self.assertIn('name="encoded_image"', page)
        self.assertIn('name="processed_image_dimensions" value="3,2"', page)
        self.assertIn('enctype="multipart/form-data"', page)
        self.assertIn(lens.UPLOAD_URL, page)
        self.assertNotRegex(page, r"__[A-Z]+__")
        self.assertEqual(self.copied, [])

    def test_picture_can_only_go_to_google(self):
        hosts = {urlsplit(u).hostname for u in re.findall(r"https?://[^\s\"'<>]+", lens.build_page(png()))}
        self.assertEqual(hosts, {"lens.google.com", "www.google.com"})

    def test_page_is_deleted_after_the_delay(self):
        with mock.patch.object(lens, "LIFETIME", 0.05):
            lens.search(png(), Opener(), self.copied.append)
            deadline = time.time() + 5
            while self.pages() and time.time() < deadline:
                time.sleep(0.02)
        self.assertEqual(self.pages(), [])

    def test_opener_without_a_return_value_counts_as_success(self):
        self.assertEqual(lens.search(png(), lambda url: None, self.copied.append), lens.OPENED)
        self.assertEqual(self.copied, [])
        lens.cleanup()

    def test_falls_back_to_paste_when_the_page_will_not_open(self):
        data, opener = png(), Opener(False, True)
        self.assertEqual(lens.search(data, opener, self.copied.append), lens.PASTE_NEEDED)
        self.assertEqual(opener.urls[1], lens.PASTE_URL)
        self.assertEqual(self.copied, [data])
        self.assertEqual(self.pages(), [])

    def test_falls_back_to_paste_when_the_page_cannot_be_written(self):
        opener = Opener()
        with mock.patch.object(lens.tempfile, "mkstemp", side_effect=OSError("disk full")), \
                self.assertLogs(lens.log, "ERROR"):
            self.assertEqual(lens.search(png(), opener, self.copied.append), lens.PASTE_NEEDED)
        self.assertEqual(opener.urls, [lens.PASTE_URL])

    def test_reports_when_no_browser_opens(self):
        with self.assertRaisesRegex(ApiError, "Ctrl\\+V"):
            lens.search(png(), Opener(False, False), self.copied.append)
        self.assertEqual(self.pages(), [])

    def test_reports_when_the_clipboard_fails_too(self):
        def broken(data):
            raise RuntimeError("no clipboard")

        opener = Opener(False)
        with self.assertRaises(ApiError), self.assertLogs(lens.log, "ERROR"):
            lens.search(png(), opener, broken)
        self.assertEqual(len(opener.urls), 1)  # Google is not opened with nothing to paste

    def test_rejects_anything_but_a_reasonable_png(self):
        opener = Opener()
        for bad in (None, b"", b"GIF89a" + b"0" * 40, lens.PNG_MAGIC):
            with self.assertRaises(ApiError):
                lens.search(bad, opener, self.copied.append)
        with mock.patch.object(lens, "MAX_BYTES", 10), self.assertRaisesRegex(ApiError, "too large"):
            lens.search(png(), opener, self.copied.append)
        self.assertEqual((opener.urls, self.copied, self.pages()), ([], [], []))

    def test_cleanup_respects_age(self):
        folder = lens.handoff_dir()
        old, new, other = folder / "lens-old.html", folder / "lens-new.html", folder / "capture.png"
        for file in (old, new, other):
            file.write_text("x")
        os.utime(old, (time.time() - 3600,) * 2)
        lens.cleanup(older_than=60)
        self.assertEqual((old.exists(), new.exists(), other.exists()), (False, True, True))
        lens.cleanup()
        self.assertEqual((new.exists(), other.exists()), (False, True))

    def test_browser_command_is_used_when_it_succeeds(self):
        self.command.return_value = ["gio", "launch", "browser.desktop", "url"]
        opener = Opener()
        with mock.patch.object(lens.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(lens.search(png(), opener, self.copied.append), lens.OPENED)
        self.assertEqual(run.call_args.args[0], self.command.return_value)
        self.assertEqual(opener.urls, [])
        lens.cleanup()


class BrowserCommandTest(unittest.TestCase):
    def command(self, handlers):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "applications").mkdir()
            (Path(temp) / "applications" / "web.desktop").write_text("[Desktop Entry]\n")
            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": temp}), \
                    mock.patch.object(lens.shutil, "which", return_value="/usr/bin/x"), \
                    mock.patch.object(lens, "_default_app", side_effect=handlers.get):
                return lens._browser_command("file:///page.html")

    def test_only_overrides_when_html_is_not_handled_by_the_browser(self):
        same = {"x-scheme-handler/https": "web.desktop", "text/html": "web.desktop"}
        self.assertIsNone(self.command(same))
        different = {"x-scheme-handler/https": "web.desktop", "text/html": "editor.desktop"}
        command = self.command(different)
        self.assertEqual(command[:2], ["gio", "launch"])
        self.assertTrue(command[2].endswith("/applications/web.desktop"))
        self.assertEqual(command[3], "file:///page.html")


class ModuleTest(unittest.TestCase):
    def test_search_uses_the_desktop_hook(self):
        desktop = mock.Mock()
        module = LensModule(SimpleNamespace(services={"desktop": desktop}))
        self.assertEqual((module.id, module.title), ("lens", "Google Lens search"))
        self.assertIs(module.api()["search"](), True)
        desktop.lens_search.assert_called_once_with()

    def test_without_a_desktop(self):
        with self.assertRaises(ApiError):
            LensModule(SimpleNamespace(services={})).search()


if __name__ == "__main__":
    unittest.main()
