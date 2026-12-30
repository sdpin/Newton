import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from newton.bootstrap import build
from newton.core.attachments import AttachmentStore, sniff
from newton.core.db import Database
from newton.core.registry import ApiError
from newton.modules.app import AppModule
from newton.modules.providers import ProvidersModule, solid_png


class FakeSecrets:
    def __init__(self):
        self.keys = {}

    def set(self, pid, value):
        self.keys[pid] = value
        return "session"

    def get(self, pid, kind=""):
        return self.keys.get(pid, "")

    def delete(self, pid):
        self.keys.pop(pid, None)

    def clear_all(self):
        self.keys.clear()


class CoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def app(self):
        return build(self.dir / "data", secrets=FakeSecrets(), modules=[AppModule, ProvidersModule])

    def test_migrate_is_atomic_and_backup(self):
        db = Database(self.dir / "a.db")
        db.migrate("m", ["CREATE TABLE t (x)"])
        db.migrate("m", ["CREATE TABLE t (x)"])
        with self.assertRaises(Exception):
            db.migrate("n", ["CREATE TABLE u (x); nonsense"])
        self.assertIsNone(db.one("SELECT 1 FROM sqlite_master WHERE name='u'"))
        db.insert("t", {"x": 1})
        copy = Database(db.backup(self.dir / "b.db"))
        self.assertEqual(copy.scalar("SELECT x FROM t"), 1)

    def test_settings_and_registry_errors(self):
        ctx, reg = self.app()
        reg.call("app.set_setting", {"key": "mascot.size", "value": 50})
        self.assertEqual(ctx.settings.get("mascot.size"), 50)
        for method, params in (("nope", {}), ("app.wipe", {}), ("app.wipe", {"confirm": "no"}),
                               ("app.set_setting", {"key": "mascot.visible", "value": 1})):
            with self.assertRaises(ApiError):
                reg.call(method, params)

    def test_sniffing(self):
        self.assertEqual(sniff(solid_png(size=8)), ("image/png", 8, 8))
        for bad in (b"hello", b"\x89PNG\r\n\x1a\n"):
            with self.assertRaises(ApiError):
                sniff(bad)
        store = AttachmentStore(self.dir / "att")
        self.assertEqual(store.path("../../etc/passwd").parent, self.dir / "att")

    def test_backup_twice_and_wipe(self):
        ctx, reg = self.app()
        saved = reg.call("providers.save", {"profile": {"kind": "gemini", "api_key": "k"}})
        ctx.services["attachments"].save(solid_png())
        with mock.patch.object(Path, "home", return_value=self.dir):
            first, second = reg.call("app.backup")["path"], reg.call("app.backup")["path"]
        self.assertNotEqual(first, second)
        self.assertIn("newton.sqlite3", zipfile.ZipFile(first).namelist())
        reg.call("app.wipe", {"confirm": "DELETE"})
        self.assertNotIn(saved["id"], ctx.secrets.keys)
        self.assertEqual(ctx.db.scalar("SELECT COUNT(*) FROM ai_profiles"), 0)
        self.assertEqual(list((ctx.data_dir / "attachments").glob("*")), [])


if __name__ == "__main__":
    unittest.main()
