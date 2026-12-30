"""Settings screen for AI providers: profiles, keys, roles, connection tests, usage."""

import re
import struct
import time
import zlib

from newton.ai import http
from newton.ai.base import Cancel, ChatRequest, Delta, Done, Image, ProviderError, Turn
from newton.ai.gemini import FALLBACKS, GeminiProvider
from newton.ai.manager import PROVIDERS
from newton.core.registry import ApiError, Module, background

# Preference order for one-step Gemini setup, matched against what the key can see.
GEMINI_PREFERRED = FALLBACKS


def solid_png(rgb=(220, 30, 30), size=32) -> bytes:
    """A tiny single-colour PNG, used to check that a model really reads images."""

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    rows = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def pick_model(available: list, preferred: tuple) -> str:
    """First preference that matches, avoiding preview, lite, image and audio variants."""
    avoid = ("image", "tts", "audio", "live", "embed", "lite", "robotics", "computer")
    usable = [m for m in available if not any(word in m for word in avoid)]
    for wanted in preferred:
        if wanted in usable:
            return wanted
        matches = sorted(m for m in usable if m.startswith(wanted))
        if matches:
            return matches[0]
    flash = sorted((m for m in usable if "flash" in m), reverse=True)
    return (flash or sorted(usable, reverse=True) or [""])[0]


# Names that are not chat models, on any of the services.
NOT_CHAT = ("embed", "tts", "whisper", "dall-e", "moderation", "realtime", "audio", "image",
            "transcribe", "search", "instruct", "babbage", "davinci", "rerank", "sora", "guard")


def _newest(names: list) -> str:
    """Highest version number wins; the shorter (undated) name breaks a tie."""
    def rank(name):
        # Eight-digit date stamps are not versions.
        numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", name) if len(n) < 6]
        return (numbers, -len(name))
    return max(names, key=rank, default="")


def preselect(kind: str, models: list) -> str:
    """A sensible starting choice, always one of the listed models (or "" if none)."""
    ids = [m.id for m in models]
    if not ids:
        return ""
    chat = [i for i in ids if not any(word in i.lower() for word in NOT_CHAT)] or ids
    if kind == "gemini":
        return pick_model(ids, GEMINI_PREFERRED) or chat[0]
    if kind == "anthropic":
        default = PROVIDERS[kind].default_model
        if default in ids:
            return default
        for family in ("claude-opus", "claude-sonnet"):
            found = _newest([i for i in chat if i.startswith(family)])
            if found:
                return found
    elif kind == "openai":
        plain = [i for i in chat if re.fullmatch(r"gpt-\d+(\.\d+)?o?", i)]
        return _newest(plain) or _newest([i for i in chat if i.startswith("gpt-")]) or chat[0]
    elif kind == "openrouter":
        for pattern in (r"google/gemini-[\d.]+-flash", r"anthropic/claude-sonnet-[\d.\-]+",
                        r"openai/gpt-[\d.]+"):
            found = _newest([i for i in chat if re.fullmatch(pattern, i)])
            if found:
                return found
    elif kind == "ollama":
        return next((m.id for m in models if m.vision), chat[0])
    return chat[0]


class ProvidersModule(Module):
    id = "providers"
    title = "AI providers"
    description = "Which model answers, and where your data goes."
    optional = False
    order = 5

    @property
    def ai(self):
        return self.ctx.services["ai"]

    def api(self):
        return {
            "state": background(self.state),
            "save": background(self.save),
            "delete": background(self.delete),
            "set_role": self.set_role,
            "models": background(self.models),
            "test": background(self.test),
            "quick_gemini": background(self.quick_gemini),
            "list_draft": background(self.list_draft),
            "test_draft": background(self.test_draft),
            "usage": self.usage,
        }

    def state(self):
        profiles = self.ai.profiles()
        for profile in profiles:
            profile["has_key"] = bool(self.ctx.secrets.get(profile["id"], profile["kind"]))
        return {"kinds": self.ai.kinds(), "profiles": profiles, "roles": self.ai.roles()}

    def save(self, profile: dict):
        saved = self.ai.save_profile(profile)
        self.ctx.emit("providers.changed", {})
        return saved

    def delete(self, profile_id: str):
        self.ai.delete_profile(profile_id)
        self.ctx.emit("providers.changed", {})
        return True

    def set_role(self, role: str, profile_id: str):
        self.ai.set_role(role, profile_id)
        self.ctx.emit("providers.changed", {})
        return True

    def _profile(self, profile_id):
        profile = self.ai.profile(profile_id)
        if not profile:
            raise ApiError("That provider no longer exists.")
        return profile

    def models(self, profile_id: str):
        provider = self.ai.provider(self._profile(profile_id))
        return [vars(m) for m in provider.list_models()]

    def _draft(self, kind: str, api_key: str, base_url: str, profile_id: str):
        """A provider built from what is typed in the form, before anything is saved."""
        cls = PROVIDERS.get(kind)
        if cls is None:
            raise ApiError("Unknown provider type.")
        self.ai.check_allowed(kind, base_url.strip())
        base_url = base_url.strip().rstrip("/")
        if base_url == cls.default_base_url:
            base_url = ""
        api_key = api_key.strip()
        profile = self.ai.profile(profile_id) if profile_id else None
        # A saved key is only reused for the same service at the same address.
        if not api_key and profile and (profile["kind"], profile["base_url"]) == (kind, base_url):
            api_key = self.ctx.secrets.get(profile_id, "" if base_url else kind)
        if base_url:
            http.check_url(base_url, bool(api_key))
        if cls.needs_key and not api_key and not (base_url and http.is_local(base_url)):
            raise ApiError("Paste your API key first.")
        return cls(api_key, base_url)

    def list_draft(self, kind: str, api_key: str = "", base_url: str = "", profile_id: str = ""):
        models = self._draft(kind, api_key, base_url, profile_id).list_models()
        if not models:
            raise ApiError("No models are available to this account.")
        return {"models": [vars(m) for m in models], "selected": preselect(kind, models)}

    def test_draft(self, kind: str, model: str, api_key: str = "", base_url: str = "",
                   profile_id: str = ""):
        if not model.strip():
            raise ApiError("Choose a model first.")
        return self._probe(self._draft(kind, api_key, base_url, profile_id), model.strip())

    def _probe(self, provider, model: str):
        """A real round trip with a red square, so "vision works" means it was seen."""
        def ask(text, images):
            request = ChatRequest(model, "Answer with one word.", [Turn("user", text, images)],
                                  effort="low", max_tokens=2000, tools=False)
            parts, used = [], model
            for event in provider.stream(request, Cancel()):
                if isinstance(event, Delta):
                    parts.append(event.text)
                elif isinstance(event, Done):
                    used = event.model or used
            return "".join(parts).strip(), used

        started = time.monotonic()
        try:
            reply, used = ask("What colour is this square?", [Image("image/png", solid_png())])
            sees = "red" in reply.lower()
        except ProviderError as error:
            # Text-only models reject the image outright; see whether text works.
            try:
                reply, used = ask("Say OK.", [])
            except ProviderError:
                raise error from None
            sees = False
        return {"ok": True, "vision": sees, "reply": reply[:200], "model": used,
                "seconds": round(time.monotonic() - started, 1)}

    def test(self, profile_id: str):
        profile = self._profile(profile_id)
        result = self._probe(self.ai.provider(profile), profile["model"])
        self.db.execute("UPDATE ai_profiles SET vision=? WHERE id=?",
                        (int(result["vision"]), profile_id))
        return result

    def quick_gemini(self, api_key: str):
        """One field to get started: verify the key, pick a model, save."""
        api_key = api_key.strip()
        if not api_key:
            raise ApiError("Paste your Gemini API key.")
        available = [m.id for m in GeminiProvider(api_key).list_models()]
        model = pick_model(available, GEMINI_PREFERRED)
        if not model:
            raise ProviderError("That key cannot see any Gemini text model.")
        saved = self.save({"kind": "gemini", "name": "Gemini", "model": model,
                           "api_key": api_key, "vision": True})
        self.set_role("default", saved["id"])
        return saved

    def usage(self):
        start = time.mktime(time.localtime()[:2] + (1, 0, 0, 0, 0, 0, -1))
        return self.db.query(
            "SELECT model, COUNT(*) AS answers, COALESCE(SUM(input_tokens),0) AS input_tokens, "
            "COALESCE(SUM(output_tokens),0) AS output_tokens FROM messages "
            "WHERE role='assistant' AND created_at >= ? AND model != '' GROUP BY model "
            "ORDER BY answers DESC", (start,)
        )
