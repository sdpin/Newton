"""API keys live in the desktop keyring (KWallet via the Secret Service), never in files.

If no keyring is reachable a key is held in memory for this session only; we do not
silently fall back to writing it to disk.
"""

import os
import shutil
import subprocess

ENV_FALLBACK = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class SecretStore:
    def __init__(self, tool: str | None = "secret-tool", timeout: float = 60):
        self.tool = shutil.which(tool) if tool else None
        self.timeout = timeout  # long: KWallet may be showing an unlock prompt
        self._session: dict[str, str] = {}
        self._cache: dict[str, str] = {}

    def _run(self, *args: str, stdin: str | None = None):
        if not self.tool:
            return None
        try:
            return subprocess.run(
                [self.tool, *args],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

    def set(self, profile_id: str, value: str) -> str:
        """Store a key. Returns "keyring" or "session" so the UI can tell the truth."""
        value = value.strip()
        result = self._run(
            "store", "--label", f"Newton API key ({profile_id})",
            "application", "newton", "profile", profile_id,
            stdin=value,
        )
        if result is not None and result.returncode == 0:
            self._cache[profile_id] = value
            self._session.pop(profile_id, None)
            return "keyring"
        self._session[profile_id] = value
        return "session"

    def get(self, profile_id: str, kind: str = "") -> str:
        if profile_id in self._session:
            return self._session[profile_id]
        if profile_id in self._cache:
            return self._cache[profile_id]
        result = self._run("lookup", "application", "newton", "profile", profile_id)
        if result is not None and result.returncode == 0 and result.stdout.strip():
            self._cache[profile_id] = result.stdout.strip()
            return self._cache[profile_id]
        return os.environ.get(ENV_FALLBACK.get(kind, ""), "")

    def clear_all(self) -> None:
        self._session.clear()
        self._cache.clear()
        self._run("clear", "application", "newton")

    def delete(self, profile_id: str) -> None:
        self._session.pop(profile_id, None)
        self._cache.pop(profile_id, None)
        self._run("clear", "application", "newton", "profile", profile_id)
