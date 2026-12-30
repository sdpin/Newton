"""Settings screen for AI providers: profiles, keys, roles, connection tests, usage."""

import struct
import time
import zlib

from newton.ai.base import Cancel, Image, ProviderError, Turn
from newton.ai.gemini import FALLBACKS, GeminiProvider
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

    def test(self, profile_id: str):
        """A real round trip with a red square, so "vision works" means it was seen."""
        from newton.ai.base import ChatRequest, Delta

        profile = self._profile(profile_id)
        request = ChatRequest(
            profile["model"], "Answer with one word.",
            [Turn("user", "What colour is this square?", [Image("image/png", solid_png())])],
            effort="low", max_tokens=2000, tools=False,
        )
        started, parts = time.monotonic(), []
        for event in self.ai.provider(profile).stream(request, Cancel()):
            if isinstance(event, Delta):
                parts.append(event.text)
        reply = "".join(parts).strip()
        sees = "red" in reply.lower()
        self.db.execute("UPDATE ai_profiles SET vision=? WHERE id=?", (int(sees), profile_id))
        return {"ok": True, "vision": sees, "reply": reply[:200],
                "seconds": round(time.monotonic() - started, 1)}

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
