import tempfile
import unittest
from unittest import mock

from newton import bootstrap
from newton.ai.base import Delta, Done, ModelInfo, ProviderError
from newton.core.registry import ApiError
from newton.modules.providers import ProvidersModule, preselect


class FakeSecrets:
    def __init__(self):
        self.keys = {}

    def set(self, profile_id, value):
        self.keys[profile_id] = value
        return "keyring"

    def get(self, profile_id, kind=""):
        return self.keys.get(profile_id, "")

    def delete(self, profile_id):
        self.keys.pop(profile_id, None)


def infos(*ids):
    return [ModelInfo(i) for i in ids]


class PreselectTest(unittest.TestCase):
    def test_choices_come_from_the_list(self):
        cases = {
            "gemini": (infos("gemini-9-flash-image", "gemini-3.8-flash"), "gemini-3.8-flash"),
            "anthropic": (infos("claude-haiku-5", "claude-sonnet-5-6"), "claude-sonnet-5-6"),
            "openai": (infos("text-embedding-3", "gpt-4o", "gpt-6", "gpt-6-mini", "whisper-1"), "gpt-6"),
            "openrouter": (infos("meta/llama", "google/gemini-3.8-flash"), "google/gemini-3.8-flash"),
            "ollama": ([ModelInfo("text"), ModelInfo("eyes", vision=True)], "eyes"),
        }
        for kind, (models, expected) in cases.items():
            self.assertEqual(preselect(kind, models), expected, kind)
        self.assertEqual(preselect("openai", infos("qwen-local")), "qwen-local")
        self.assertEqual(preselect("openai", []), "")


class ProvidersApiTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.secrets = FakeSecrets()
        self.ctx, self.registry = bootstrap.build(folder.name, secrets=self.secrets,
                                                  modules=[ProvidersModule])
        self.call = self.registry.call

    def test_list_needs_a_key_then_preselects(self):
        with self.assertRaises(ApiError):
            self.call("providers.list_draft", {"kind": "openai"})
        reply = {"data": [{"id": "gpt-6"}, {"id": "dall-e-3"}]}
        with mock.patch("newton.ai.http.get_json", return_value=reply) as get:
            found = self.call("providers.list_draft", {"kind": "openai", "api_key": "sk-test"})
        self.assertEqual(found["selected"], "gpt-6")
        self.assertEqual(get.call_args.args[1], {"Authorization": "Bearer sk-test"})
        self.assertEqual(self.ctx.services["ai"].profiles(), [])
        self.assertEqual(self.secrets.keys, {})

    def test_saved_key_never_goes_to_another_host(self):
        saved = self.call("providers.save", {"profile": {
            "kind": "openai", "model": "gpt-6", "api_key": "sk-test"}})
        with mock.patch("newton.ai.http.get_json", return_value={"data": [{"id": "gpt-6"}]}) as get:
            self.call("providers.list_draft", {"kind": "openai", "profile_id": saved["id"]})
            self.assertIn("Authorization", get.call_args.args[1])
        with self.assertRaises(ApiError):
            self.call("providers.list_draft", {
                "kind": "openai", "profile_id": saved["id"], "base_url": "https://evil.example/v1"})
        with self.assertRaises(ProviderError):
            self.call("providers.list_draft", {
                "kind": "openai", "api_key": "k", "base_url": "http://evil.example/v1"})

    def test_draft_test_falls_back_to_text_only(self):
        answers = [ProviderError("no images"), ['data: {"choices":[{"delta":{"content":"OK"}}]}']]
        with mock.patch("newton.ai.http.post_lines", side_effect=answers):
            result = self.call("providers.test_draft", {
                "kind": "openai", "model": "m", "base_url": "http://localhost:1234/v1"})
        self.assertFalse(result["vision"])
        self.assertEqual(result["reply"], "OK")

    def test_roles(self):
        first = self.call("providers.save", {"profile": {"kind": "gemini", "model": "a", "api_key": "k"}})
        other = self.call("providers.save", {"profile": {"kind": "ollama", "model": "b"}})
        self.call("providers.set_role", {"role": "research", "profile_id": other["id"]})
        ai = self.ctx.services["ai"]
        self.assertEqual(ai.resolve("research")["id"], other["id"])
        self.assertEqual(ai.resolve("study")["id"], first["id"])
        self.call("providers.set_role", {"role": "research", "profile_id": ""})
        self.assertEqual(ai.resolve("research")["id"], first["id"])


if __name__ == "__main__":
    unittest.main()
