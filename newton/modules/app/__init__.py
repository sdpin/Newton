"""Application settings, module switches, backup and data deletion."""

import platform
import time
import zipfile
from pathlib import Path

from newton import __version__
from newton.core.registry import ApiError, Module, background
from newton.core.settings import DEFAULTS

WIPE_PHRASE = "DELETE"


class AppModule(Module):
    id = "app"
    title = "Application"
    description = "Settings, backups and privacy."
    optional = False
    order = 0

    def api(self):
        return {
            "info": self.info,
            "settings": self.ctx.settings.all,
            "set_setting": self.set_setting,
            "modules": self.modules,
            "set_module": self.set_module,
            "capture": self.capture,
            "backup": background(self.backup),
            "wipe": background(self.wipe),
            "open_data_folder": self.open_data_folder,
            "restart": self.restart,
        }

    def _desktop(self):
        return self.ctx.services.get("desktop")

    def info(self):
        desktop = self._desktop()
        return {
            "version": __version__,
            "python": platform.python_version(),
            "data_dir": str(self.ctx.data_dir),
            **(desktop.appearance() if desktop else {"system_theme": "dark", "reduced_motion": False}),
        }

    def set_setting(self, key: str, value):
        if key not in DEFAULTS or key in ("modules.disabled",):
            raise ApiError(f"Unknown setting: {key}")
        default = DEFAULTS[key]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ApiError(f"{key} must be on or off.")
        elif isinstance(default, int):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ApiError(f"{key} must be a number.")
            value = max(0, min(int(value), 100_000))
        elif not isinstance(value, type(default)):
            raise ApiError(f"Wrong type for {key}.")
        self.ctx.settings.set(key, value)
        desktop = self._desktop()
        if desktop:
            desktop.setting_changed(key, value)
        return True

    def modules(self):
        return self.ctx.services["registry"].describe()

    def set_module(self, module_id: str, enabled: bool):
        known = {m["id"]: m for m in self.modules()}
        if module_id not in known or not known[module_id]["optional"]:
            raise ApiError("That feature cannot be switched off.")
        disabled = set(self.ctx.settings.get("modules.disabled"))
        disabled.discard(module_id) if enabled else disabled.add(module_id)
        self.ctx.settings.set("modules.disabled", sorted(disabled))
        return {"restart_required": True}

    def capture(self):
        desktop = self._desktop()
        if not desktop:
            raise ApiError("Screen capture is only available in the desktop app.")
        desktop.capture()
        return True

    def backup(self):
        """One zip with a consistent database copy and every attachment. No API keys."""
        documents = Path.home() / "Documents"
        folder = documents if documents.is_dir() else Path.home()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        if (folder / f"newton-backup-{stamp}.zip").exists():
            stamp += f"-{time.time_ns() % 1_000_000:06d}"
        target = folder / f"newton-backup-{stamp}.zip"
        snapshot = self.ctx.data_dir / f"backup-{stamp}.sqlite3"
        try:
            self.db.backup(snapshot)
            with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
                target.chmod(0o600)
                archive.write(snapshot, "newton.sqlite3")
                for file in (self.ctx.data_dir / "attachments").glob("*"):
                    archive.write(file, f"attachments/{file.name}")
        finally:
            snapshot.unlink(missing_ok=True)
        return {"path": str(target)}

    def wipe(self, confirm: str):
        """Delete every record, attachment and saved key. Settings return to defaults."""
        if confirm != WIPE_PHRASE:
            raise ApiError(f"Type {WIPE_PHRASE} to confirm.")
        for profile in self.db.query("SELECT id FROM ai_profiles"):
            self.ctx.secrets.delete(profile["id"])
        tables = [
            r["name"] for r in self.db.query(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "AND name != 'schema_migrations' AND sql NOT LIKE 'CREATE VIRTUAL%' "
                "AND name NOT LIKE '%\\_fts\\_%' ESCAPE '\\'"
            )
        ]
        conn = self.db.conn()
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            with self.db.transaction():
                for table in tables:
                    self.db.execute(f'DELETE FROM "{table}"')
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("VACUUM")
        for file in (self.ctx.data_dir / "attachments").glob("*"):
            file.unlink(missing_ok=True)
        return {"restart_required": True}

    def open_data_folder(self):
        desktop = self._desktop()
        if desktop:
            desktop.open_path(str(self.ctx.data_dir))
        return True

    def restart(self):
        desktop = self._desktop()
        if desktop:
            desktop.restart()
        return True
