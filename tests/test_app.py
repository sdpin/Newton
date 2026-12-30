import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from newton import bootstrap
from newton.core.registry import ApiError
from newton.modules.app import AppModule
from tests.test_providers import FakeSecrets


class AppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "Documents").mkdir()
        home = mock.patch.object(Path, "home", return_value=self.root)
        home.start()
        self.addCleanup(home.stop)
        self.secrets = FakeSecrets()
        self.ctx, self.registry = bootstrap.build(self.root / "data", secrets=self.secrets,
                                                  modules=[AppModule])
        self.call = self.registry.call
        self.ai = self.ctx.services["ai"]

    def test_backup_then_restore(self):
        saved = self.ai.save_profile({"kind": "openai", "model": "m", "api_key": "sk",
                                      "base_url": "https://one.example/v1"})
        picture = self.ctx.data_dir / "attachments" / "a.png"
        picture.write_bytes(b"old")
        self.ctx.settings.set("theme", "light")
        backup = self.call("app.backup")["path"]
        self.assertEqual(self.call("app.backups")[0]["path"], backup)
        picture.unlink()
        (self.ctx.data_dir / "attachments" / "b.png").write_bytes(b"new")
        self.ctx.settings.set("theme", "dark")
        self.ai.save_profile({**saved, "base_url": "https://two.example/v1", "api_key": "sk2"})

        result = self.call("app.restore", {"path": backup, "confirm": True})

        self.assertEqual(self.ctx.settings.get("theme"), "light")
        self.assertEqual(picture.read_bytes(), b"old")
        self.assertFalse((self.ctx.data_dir / "attachments" / "b.png").exists())
        self.assertNotIn(saved["id"], self.secrets.keys)  # the host differs from the current one
        with zipfile.ZipFile(result["previous"]) as archive:
            self.assertIn("attachments/b.png", archive.namelist())

    def test_bad_files_change_nothing(self):
        self.ctx.settings.set("theme", "light")
        bad = self.root / "bad.zip"
        for content in (b"not a zip", None):
            if content:
                bad.write_bytes(content)
            else:
                with zipfile.ZipFile(bad, "w") as archive:
                    archive.writestr("newton.sqlite3", "not a database")
                    archive.writestr("../escape", "x")
            with self.assertRaises(ApiError):
                self.call("app.restore", {"path": str(bad), "confirm": True})
        with self.assertRaises(ApiError):
            self.call("app.restore", {"path": str(bad)})
        self.assertEqual(self.ctx.settings.get("theme"), "light")
        self.assertEqual(self.call("app.backups"), [])
        self.assertFalse((self.root / "escape").exists())

    def test_settings_limits_and_about(self):
        self.call("app.set_setting", {"key": "ai.monthly_token_limit", "value": 5_000_000})
        self.assertEqual(self.ctx.settings.get("ai.monthly_token_limit"), 5_000_000)
        about = self.call("app.about")
        self.assertIn("KaTeX", about["notices"])
        self.assertTrue(about["licenses_dir"].endswith("LICENSES"))


if __name__ == "__main__":
    unittest.main()
