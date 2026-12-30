import base64
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from newton import runtime  # noqa: E402

runtime.prepare()

from PySide6.QtGui import QImage, QPainter, QPdfWriter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from newton.core.db import Database  # noqa: E402
from newton.core.registry import ApiError, Context  # noqa: E402
from newton.modules.pdf import PdfModule  # noqa: E402


class PdfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = Database(self.dir / "t.db")
        self.db.migrate("pdf", PdfModule.migrations)
        self.module = PdfModule(Context(self.db, None, None, None, self.dir))
        self.path = self.dir / "paper.pdf"
        writer = QPdfWriter(str(self.path))
        painter = QPainter(writer)
        painter.drawText(200, 200, "Question 1")
        writer.newPage()
        painter.drawText(200, 200, "Question 2")
        painter.end()
        del writer

    def tearDown(self):
        self.module.shutdown()
        self.db.close()
        self.tmp.cleanup()

    def test_open_remember_and_render(self):
        info = self.module.add_path(str(self.path))
        self.assertEqual((info["name"], info["pages"], info["page"]), ("paper.pdf", 2, 0))
        self.assertNotIn("path", info)
        self.assertEqual(self.module.add_path(str(self.path))["id"], info["id"])
        self.assertEqual(len(self.module.recent()), 1)

        out = self.module.render(info["id"], page=99, zoom=99)
        self.assertEqual((out["page"], out["zoom"]), (1, 3.0))
        png = base64.b64decode(out["url"].split(",", 1)[1])
        image = QImage.fromData(png)
        self.assertGreaterEqual(image.width(), out["width"] - 1)
        self.assertEqual(image.pixelColor(1, 1).name(), "#ffffff")
        self.assertEqual(self.module.show(info["id"])["page"], 1)

        self.module.forget(info["id"])
        self.assertEqual(self.module.recent(), [])

    def test_errors(self):
        with self.assertRaises(ApiError):
            self.module.render(12345)
        bad = self.dir / "bad.pdf"
        bad.write_text("not a pdf")
        with self.assertRaises(ApiError):
            self.module.add_path(str(bad))
        info = self.module.add_path(str(self.path))
        self.module.shutdown()
        self.path.unlink()
        with self.assertRaises(ApiError):
            self.module.show(info["id"])

    def test_api_takes_no_paths(self):
        import inspect

        for name, func in self.module.api().items():
            self.assertNotIn("path", inspect.signature(func).parameters, name)


if __name__ == "__main__":
    unittest.main()
