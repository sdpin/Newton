"""Application settings, module switches, backup and data deletion."""

import logging
import platform
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import newton
from newton import __version__, paths
from newton.core import mascots
from newton.core.registry import ApiError, Module, background
from newton.core.settings import DEFAULTS

log = logging.getLogger(__name__)

WIPE_PHRASE = "DELETE"
ROOT = Path(newton.__file__).resolve().parent.parent
NUMBER_LIMITS = {"ai.monthly_token_limit": 2_000_000_000}  # others stop at 100 000
MAX_RESTORE_BYTES = 4 * 1024 ** 3
AUTO_KEEP = 7
AUTO_AFTER_S = 20 * 3600  # "daily", without drifting later each day
AUTO_FIRST_CHECK_S, AUTO_CHECK_S = 60, 3600
AGES = ("", "adult", "under18")


def backup_folder() -> Path:
    documents = Path.home() / "Documents"
    return documents if documents.is_dir() else Path.home()


class AppModule(Module):
    id = "app"
    title = "Application"
    description = "Settings, backups and privacy."
    optional = False
    order = 0

    def __init__(self, ctx):
        super().__init__(ctx)
        self._data_lock = threading.RLock()  # backups, restore and wipe never overlap
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._auto_backup_loop, name="auto-backup", daemon=True).start()

    def shutdown(self):
        self._stop.set()

    def api(self):
        return {
            "info": self.info,
            "settings": self.ctx.settings.all,
            "set_setting": self.set_setting,
            "modules": self.modules,
            "set_module": self.set_module,
            "capture": self.capture,
            "backup": background(self.backup),
            "backups": self.backups,
            "restore": background(self.restore),
            "about": self.about,
            "mascot": self.mascot,
            "wipe": background(self.wipe),
            "open_data_folder": self.open_data_folder,
            "open_shortcut_settings": self.open_shortcut_settings,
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

    def mascot(self):
        """The presets and the current look, with still pictures for the window."""
        get = self.ctx.settings.get
        current = {"preset": get("mascot.preset"), "color": get("mascot.style"), "eyes": get("mascot.eyes")}
        own = mascots.base_color(current["preset"], "default")
        return {
            "presets": [{"id": key, "name": c.name, "about": c.about, "svg": mascots.svg(key)}
                        for key, c in mascots.PRESETS.items()],
            "colors": [{"id": key, "hex": own if key == "default" else value}
                       for key, value in mascots.COLORS.items()],
            "eyes": [{"id": key, "name": name} for key, name in mascots.EYES.items()],
            "current": {**current, "svg": mascots.svg(current["preset"], current["color"], current["eyes"])},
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
            value = max(0, min(int(value), NUMBER_LIMITS.get(key, 100_000)))
        elif not isinstance(value, type(default)):
            raise ApiError(f"Wrong type for {key}.")
        if key == "onboarding.age" and value not in AGES:
            raise ApiError("Unknown age group.")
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
        return {"path": str(self._write_backup(backup_folder()))}

    def _write_backup(self, folder: Path) -> Path:
        with self._data_lock:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            if (folder / f"newton-backup-{stamp}.zip").exists():
                stamp += f"-{time.time_ns() % 1_000_000:06d}"
            target = folder / f"newton-backup-{stamp}.zip"
            partial = folder / f".{target.name}.part"  # a crash must not leave half a backup
            snapshot = self.ctx.data_dir / f"backup-{stamp}.sqlite3"
            try:
                self.db.backup(snapshot)
                with zipfile.ZipFile(partial, "x", zipfile.ZIP_DEFLATED) as archive:
                    partial.chmod(0o600)
                    archive.write(snapshot, "newton.sqlite3")
                    for file in (self.ctx.data_dir / "attachments").glob("*"):
                        archive.write(file, f"attachments/{file.name}")
                partial.replace(target)
            finally:
                snapshot.unlink(missing_ok=True)
                partial.unlink(missing_ok=True)
            return target

    def _auto_folder(self) -> Path:
        return paths.private_dir(self.ctx.data_dir / "backups-auto")

    def auto_backup(self) -> Path | None:
        """At most one a day, the newest few kept. Does nothing when switched off."""
        with self._data_lock:
            if not self.ctx.settings.get("backup.automatic"):
                return None
            folder = self._auto_folder()
            newest = max((f.stat().st_mtime for f in folder.glob("newton-backup-*.zip")), default=0)
            if time.time() - newest < AUTO_AFTER_S:
                return None
            written = self._write_backup(folder)
            for old in sorted(folder.glob("newton-backup-*.zip"))[:-AUTO_KEEP]:
                old.unlink(missing_ok=True)
            return written

    def _auto_backup_loop(self):
        wait = AUTO_FIRST_CHECK_S
        while not self._stop.wait(wait):
            wait = AUTO_CHECK_S
            try:
                self.auto_backup()
            except Exception:  # a full disk must not stop later attempts
                log.exception("automatic backup failed")

    def backups(self):
        """Manual and automatic backups, newest first."""
        found = [(f, "") for f in backup_folder().glob("newton-backup-*.zip")]
        found += [(f, " (automatic)") for f in self._auto_folder().glob("newton-backup-*.zip")]
        found.sort(key=lambda item: item[0].name, reverse=True)
        return [{"path": str(f), "name": f.name + note} for f, note in found[:20]]

    def restore(self, path: str, confirm: bool = False):
        """Replace all data with a backup's, after backing up what is there now."""
        with self._data_lock:
            return self._restore(path, confirm)

    def _restore(self, path: str, confirm: bool):
        if confirm is not True:
            raise ApiError("Confirm the restore first.")
        source = Path(path.strip()).expanduser()
        if not source.is_file():
            raise ApiError("That backup file does not exist.")
        with tempfile.TemporaryDirectory(dir=self.ctx.data_dir) as staging:
            staging = Path(staging)
            (staging / "attachments").mkdir()
            self._unpack(source, staging)
            self._check_database(staging / "newton.sqlite3")
            safety = self.backup()["path"]
            old = {p["id"]: p for p in self.db.query("SELECT * FROM ai_profiles")}
            plugins = self.ctx.settings.get("plugins.enabled")
            incoming = sqlite3.connect(staging / "newton.sqlite3")
            try:
                incoming.backup(self.db.conn())
            finally:
                incoming.close()
            # A saved key must never follow a backup to a different host.
            for profile in self.db.query("SELECT * FROM ai_profiles"):
                before = old.get(profile["id"])
                if before:
                    moved = any(before[k] != profile[k] for k in ("kind", "base_url"))
                else:
                    moved = bool(profile["base_url"])
                if moved:
                    self.ctx.secrets.delete(profile["id"])
            # Plugins run code: a backup cannot switch them on.
            self.ctx.settings.set("plugins.enabled", plugins)
            attachments = self.ctx.data_dir / "attachments"
            attachments.mkdir(exist_ok=True)
            for file in attachments.glob("*"):
                file.unlink(missing_ok=True)
            for file in (staging / "attachments").iterdir():
                shutil.move(file, attachments / file.name)
        return {"restart_required": True, "previous": safety}

    def _unpack(self, source: Path, staging: Path):
        """Extract only the names backup() writes; nothing can land outside staging."""
        try:
            with zipfile.ZipFile(source) as archive:
                if sum(i.file_size for i in archive.infolist()) > MAX_RESTORE_BYTES:
                    raise ApiError("That backup is too large to restore.")
                if "newton.sqlite3" not in archive.namelist():
                    raise ApiError("That file is not a Newton backup.")
                for info in archive.infolist():
                    folder, _, name = info.filename.rpartition("/")
                    if info.filename == "newton.sqlite3":
                        target = staging / name
                    elif folder == "attachments" and name not in ("", ".", ".."):
                        target = staging / folder / name
                    else:
                        continue
                    with archive.open(info) as reader, open(target, "xb") as writer:
                        target.chmod(0o600)
                        shutil.copyfileobj(reader, writer)
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as exc:
            raise ApiError(f"Could not read that backup: {exc}") from None

    def _check_database(self, path: Path):
        conn = sqlite3.connect(path)
        try:
            healthy = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master")}
            if not healthy or not {"schema_migrations", "settings", "ai_profiles"} <= tables:
                raise ApiError("That backup's database is damaged or not from Newton.")
            known = dict(self.db.execute(
                "SELECT module, MAX(version) FROM schema_migrations GROUP BY module").fetchall())
            for module, version in conn.execute(
                    "SELECT module, MAX(version) FROM schema_migrations GROUP BY module"):
                if module in known and version > known[module]:
                    raise ApiError("That backup was made by a newer Newton. Update first.")
        except sqlite3.DatabaseError:
            raise ApiError("That backup's database is damaged.") from None
        finally:
            conn.close()

    def about(self):
        notices = ROOT / "THIRD_PARTY_NOTICES.md"
        licences = ROOT / "LICENSES"
        return {
            "version": __version__,
            "notices": notices.read_text("utf-8") if notices.is_file() else "",
            "licenses_dir": str(licences) if licences.is_dir() else "",
        }

    def wipe(self, confirm: str):
        """Delete every record, attachment, automatic backup and saved key."""
        if confirm != WIPE_PHRASE:
            raise ApiError(f"Type {WIPE_PHRASE} to confirm.")
        with self._data_lock:
            return self._erase()

    def _erase(self):
        self.ctx.secrets.clear_all()  # including keys a restore left without a profile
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
        for index in self.db.query("SELECT name FROM sqlite_master WHERE sql LIKE 'CREATE VIRTUAL%fts5%'"):
            self.db.execute(f'INSERT INTO "{index["name"]}"("{index["name"]}") VALUES (\'rebuild\')')
        conn.execute("VACUUM")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        for folder in ("attachments", "backups-auto"):
            for file in (self.ctx.data_dir / folder).glob("*"):
                file.unlink(missing_ok=True)
        return {"restart_required": True}

    def open_shortcut_settings(self):
        desktop = self._desktop()
        if not desktop or not desktop.open_shortcut_settings():
            raise ApiError("Open System Settings, then Keyboard, then Shortcuts.")
        return True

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
