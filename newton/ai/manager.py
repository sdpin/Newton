"""Provider profiles (stored in SQLite) and their keys (stored in the keyring)."""

import dataclasses
import time
import uuid
from urllib.parse import urlsplit

from . import http
from .anthropic_provider import AnthropicProvider
from .base import Done, ProviderError, Usage
from .compatible import OllamaProvider, OpenAIProvider, OpenRouterProvider
from .gemini import GeminiProvider

PROVIDERS = {  # Gemini first: it is the primary provider for this product
    cls.kind: cls
    for cls in (
        GeminiProvider, AnthropicProvider, OpenAIProvider, OpenRouterProvider, OllamaProvider,
    )
}

ROLES = ("default", "study", "research")
# Providers whose terms require users to be 18 or older: docs/research/age-terms.md.
ADULT_ONLY = {
    "gemini": "Google does not allow anyone under 18 to use Gemini. Choose another provider.",
    "openrouter": "OpenRouter requires users to be 18 or older. Choose another provider.",
}
ADULT_ONLY_HOSTS = {"generativelanguage.googleapis.com": "gemini", "openrouter.ai": "openrouter"}
UNDER_18_NOTE = (
    "The student is under 18. Keep everything age-appropriate. If they mention being in danger "
    "or wanting to harm themselves, respond with care and urge them to tell a trusted adult now; "
    "in India, Tele-MANAS (14416) is free and open all hours.\n\n"
)

SCHEMA = """
CREATE TABLE ai_profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    base_url TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL,
    vision INTEGER,
    created_at REAL NOT NULL
)
"""


USAGE_SCHEMA = """
CREATE TABLE ai_usage (
    id INTEGER PRIMARY KEY,
    created_at REAL NOT NULL,
    model TEXT NOT NULL,
    tokens INTEGER NOT NULL
)
"""


class AiManager:
    def __init__(self, db, settings, secrets):
        self.db = db
        self.settings = settings
        self.secrets = secrets
        db.migrate("ai", [SCHEMA, USAGE_SCHEMA])

    def under_18(self) -> bool:
        return self.settings.get("onboarding.age") == "under18"

    def check_allowed(self, kind: str, base_url: str = "") -> None:
        kind = ADULT_ONLY_HOSTS.get(urlsplit(base_url).hostname, kind)  # a custom endpoint too
        if kind in ADULT_ONLY and self.under_18():
            raise ProviderError(ADULT_ONLY[kind])

    # -- profiles -----------------------------------------------------------
    def kinds(self) -> list[dict]:
        return [
            {
                "kind": c.kind,
                "label": c.label,
                "default_base_url": c.default_base_url,
                "default_model": c.default_model,
                "needs_key": c.needs_key,
            }
            for c in PROVIDERS.values()
        ]

    def profiles(self) -> list[dict]:
        rows = self.db.query("SELECT * FROM ai_profiles ORDER BY created_at")
        for row in rows:
            row["vision"] = None if row["vision"] is None else bool(row["vision"])
        return rows

    def profile(self, profile_id: str) -> dict | None:
        return next((p for p in self.profiles() if p["id"] == profile_id), None)

    def save_profile(self, data: dict) -> dict:
        kind = data.get("kind", "")
        cls = PROVIDERS.get(kind)
        if cls is None:
            raise ProviderError("Unknown provider type.")
        self.check_allowed(kind, data.get("base_url") or "")
        model = (data.get("model") or cls.default_model).strip()
        if not model:
            raise ProviderError("Choose a model first.")
        base_url = (data.get("base_url") or "").strip().rstrip("/")
        if base_url == cls.default_base_url:
            base_url = ""
        if base_url:
            http.check_url(base_url, bool(data.get("api_key")))
        profile_id = data.get("id") or uuid.uuid4().hex[:12]
        existing = self.profile(profile_id)
        # A stored key belongs to one host. Changing the host must not carry it over.
        if existing and (existing["base_url"] != base_url or existing["kind"] != kind):
            self.secrets.delete(profile_id)
        vision = data.get("vision")
        self.db.execute(
            "INSERT INTO ai_profiles (id, name, kind, base_url, model, vision, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name, kind=excluded.kind, base_url=excluded.base_url, "
            "model=excluded.model, vision=excluded.vision",
            (
                profile_id,
                (data.get("name") or cls.label).strip()[:80],
                kind,
                base_url,
                model,
                None if vision is None else int(bool(vision)),
                time.time(),
            ),
        )
        stored = None
        if data.get("api_key"):
            stored = self.secrets.set(profile_id, data["api_key"])
        if not self.settings.get("ai.role.default"):
            self.settings.set("ai.role.default", profile_id)
        return {**self.profile(profile_id), "key_storage": stored}

    def delete_profile(self, profile_id: str) -> None:
        self.secrets.delete(profile_id)
        self.db.execute("DELETE FROM ai_profiles WHERE id = ?", (profile_id,))
        remaining = self.profiles()
        for role in ROLES:
            if self.settings.get(f"ai.role.{role}") == profile_id:
                fallback = remaining[0]["id"] if role == "default" and remaining else ""
                self.settings.set(f"ai.role.{role}", fallback)

    def roles(self) -> dict:
        return {role: self.settings.get(f"ai.role.{role}", "") for role in ROLES}

    def set_role(self, role: str, profile_id: str) -> None:
        if role not in ROLES:
            raise ProviderError("Unknown role.")
        if profile_id and not self.profile(profile_id):
            raise ProviderError("That provider no longer exists.")
        self.settings.set(f"ai.role.{role}", profile_id)

    # -- use ------------------------------------------------------------------
    def resolve(self, role: str = "default") -> dict:
        profile_id = self.settings.get(f"ai.role.{role}", "") or self.settings.get(
            "ai.role.default", ""
        )
        profile = self.profile(profile_id) if profile_id else None
        if profile is None:
            raise ProviderError("No AI provider is set up yet. Open Settings and add one.")
        return profile

    def provider(self, profile: dict):
        self.check_allowed(profile["kind"], profile["base_url"])
        cls = PROVIDERS[profile["kind"]]
        key = self.secrets.get(profile["id"], profile["kind"])
        # Environment keys are only for the official host, never a custom endpoint.
        if profile["base_url"] and not self.secrets.get(profile["id"], ""):
            key = ""
        if cls.needs_key and not key and (profile["kind"] != "anthropic" or profile["base_url"]):
            if not (profile["base_url"] and http.is_local(profile["base_url"])):
                raise ProviderError(f"No API key saved for '{profile['name']}'.")
        return self._metered(cls(key, profile["base_url"]))

    # -- monthly budget -------------------------------------------------------
    def tokens_this_month(self) -> int:
        start = time.mktime(time.localtime()[:2] + (1, 0, 0, 0, 0, 0, -1))
        return self.db.scalar(
            "SELECT COALESCE(SUM(tokens), 0) FROM ai_usage WHERE created_at >= ?", (start,))

    def check_limit(self) -> None:
        """Raise when the user's monthly budget (input + output tokens) is used up."""
        limit = int(self.settings.get("ai.monthly_token_limit") or 0)
        if limit <= 0:
            return
        used = self.tokens_this_month()
        if used >= limit:
            raise ProviderError(
                f"Monthly token limit reached ({used:,} of {limit:,} used). "
                "Raise or remove ai.monthly_token_limit, or wait until next month."
            )

    def _metered(self, provider):
        """Every stream from this manager is checked against the budget and recorded."""
        stream = provider.stream

        def metered(request, cancel):
            self.check_limit()
            if self.under_18():
                request = dataclasses.replace(request, system=UNDER_18_NOTE + request.system)
            usage, model = None, request.model
            try:
                for event in stream(request, cancel):
                    if isinstance(event, Usage):
                        usage = event
                    elif isinstance(event, Done) and event.model:
                        model = event.model
                    yield event
            finally:
                if usage:
                    tokens = (usage.input_tokens or 0) + (usage.output_tokens or 0)
                    self.db.execute(
                        "INSERT INTO ai_usage (created_at, model, tokens) VALUES (?, ?, ?)",
                        (time.time(), model, tokens))

        provider.stream = metered
        return provider

    def destination(self, role: str = "default") -> dict:
        """Where a message sent now would go. Shown to the user before they send."""
        profile = self.resolve(role)
        url = profile["base_url"] or PROVIDERS[profile["kind"]].default_base_url
        return {
            "profile": profile["name"],
            "model": profile["model"],
            "host": urlsplit(url).hostname or url,
            "local": http.is_local(url),
            "vision": profile["vision"],
        }

    def complete(self, role: str, system: str, turns: list, cancel, effort: str = "medium"):
        """Run one request to the end. Returns (text, usage). Used by non-chat features."""
        from .base import ChatRequest, Delta

        profile = self.resolve(role)
        request = ChatRequest(profile["model"], system, turns, effort)
        parts, usage, reason = [], Usage(), "end"
        for event in self.provider(profile).stream(request, cancel):
            if isinstance(event, Delta):
                parts.append(event.text)
            elif isinstance(event, Usage):
                usage = event
            elif isinstance(event, Done):
                reason = event.stop_reason
        if reason == "refusal":
            raise ProviderError("The model declined to answer this request.")
        return "".join(parts), usage
