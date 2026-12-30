"""What has to hold before someone else is given the app."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from newton import bootstrap
from newton.ai.base import ProviderError
from newton.core.registry import ApiError
from newton.core.secrets import SecretStore

MARK = "zebrafishquartz"


class Release(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.ctx, self.registry = bootstrap.build(self.home, secrets=SecretStore(tool=None))
        self.addCleanup(self.registry.shutdown)
        self.app = self.registry.modules["app"]
        self.ai = self.ctx.services["ai"]

    def on_disk(self):
        return b"".join(f.read_bytes() for f in self.home.glob("*.sqlite3*"))

    def test_delete_everything_leaves_no_words_behind(self):
        db = self.ctx.db
        db.execute("INSERT INTO conversations (title, created_at, updated_at) VALUES ('t', 0, 0)")
        db.execute("INSERT INTO messages (conversation_id, role, content, created_at) "
                   "VALUES (1, 'user', ?, 0)", (f"please explain {MARK}",))
        self.assertIn(MARK.encode(), self.on_disk())
        self.registry.call("app.wipe", {"confirm": "DELETE"})
        self.assertNotIn(MARK.encode(), self.on_disk())

    def test_delete_everything_clears_keys_without_a_profile(self):
        self.ctx.secrets.set("orphan", "k")
        self.registry.call("app.wipe", {"confirm": "DELETE"})
        self.assertEqual(self.ctx.secrets.get("orphan"), "")

    def test_automatic_backup_once_a_day_and_wiped_with_the_rest(self):
        first = self.app.auto_backup()
        self.assertTrue(first.is_file())
        self.assertIsNone(self.app.auto_backup())
        self.assertIn(str(first), [b["path"] for b in self.registry.call("app.backups")])
        self.registry.call("app.wipe", {"confirm": "DELETE"})
        self.assertFalse(first.exists())

    def test_automatic_backup_can_be_switched_off_and_keeps_seven(self):
        self.registry.call("app.set_setting", {"key": "backup.automatic", "value": False})
        self.assertIsNone(self.app.auto_backup())
        self.registry.call("app.set_setting", {"key": "backup.automatic", "value": True})
        folder = self.app._auto_folder()
        for day in range(1, 10):
            old = folder / f"newton-backup-2020010{day}-000000.zip"
            old.write_bytes(b"old")
            __import__("os").utime(old, (0, 0))
        self.app.auto_backup()
        self.assertEqual(len(list(folder.glob("*.zip"))), 7)

    def test_under_18_cannot_use_adult_only_providers(self):
        self.registry.call("app.set_setting", {"key": "onboarding.age", "value": "under18"})
        for draft in ({"kind": "gemini"}, {"kind": "openrouter"},
                      {"kind": "openai", "base_url": "https://openrouter.ai/api/v1"}):
            with self.assertRaises(ProviderError):
                self.ai.save_profile({**draft, "model": "m", "api_key": "k"})
            with self.assertRaises((ApiError, ProviderError)):
                self.registry.call("providers.list_draft", {**draft, "api_key": "k"})
        with self.assertRaises(ApiError):
            self.registry.call("app.set_setting", {"key": "onboarding.age", "value": "twelve"})

    def test_a_profile_saved_earlier_stops_working_for_under_18(self):
        saved = self.ai.save_profile({"kind": "gemini", "model": "m", "api_key": "k"})
        self.ai.provider(saved)
        self.ctx.settings.set("onboarding.age", "under18")
        with self.assertRaises(ProviderError):
            self.ai.provider(saved)

    def test_environment_key_never_goes_to_a_custom_address(self):
        saved = self.ai.save_profile({"kind": "openai", "model": "m", "base_url": "http://127.0.0.1:1/v1"})
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "from-the-environment"}):
            provider = self.registry.modules["providers"]._draft("openai", "", "http://127.0.0.1:1/v1", saved["id"])
        self.assertEqual(provider.api_key, "")


if __name__ == "__main__":
    unittest.main()
