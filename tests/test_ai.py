import inspect
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from newton.ai.anthropic_provider import AnthropicProvider
from newton.ai.base import (
    Cancel, ChatRequest, Delta, Done, Document, Image, ProviderError, State, Turn, Usage,
)
from newton.ai.compatible import OllamaProvider, OpenAIProvider
from newton.ai.gemini import GeminiProvider
from newton.ai.manager import AiManager
from newton.ai.prompts import split_tags
from newton.core.db import Database
from newton.core.settings import Settings

LINES = "newton.ai.http.post_lines"


def sse(*events):
    return [f"data: {json.dumps(e)}" for e in events]


ANSWER = sse(
    {"event_type": "step.start", "index": 0, "step": {"type": "thought"}},
    {"event_type": "step.delta", "index": 0, "delta": {"type": "thought_signature", "signature": "SIG"}},
    {"event_type": "step.start", "index": 1, "step": {"type": "model_output"}},
    {"event_type": "step.delta", "index": 1, "delta": {"type": "text", "text": "Hi"}},
    {"event_type": "interaction.completed", "interaction": {"status": "completed", "usage": {
        "total_input_tokens": 3, "total_output_tokens": 4, "total_thought_tokens": 5}}},
)


def run(provider, model="gemini-helium", turns=None):
    return list(provider.stream(ChatRequest(model, "sys", turns or [Turn("user", "q")]), Cancel()))


class GeminiTest(unittest.TestCase):
    def test_parse_and_replay(self):
        with mock.patch(LINES, return_value=ANSWER):
            events = run(GeminiProvider("k"))
        state = next(e for e in events if isinstance(e, State)).data
        self.assertEqual(state[0]["signature"], "SIG")
        self.assertIn(Delta("Hi"), events)
        self.assertIn(Usage(3, 9), events)
        body = GeminiProvider("k").body(ChatRequest("gemini-helium", "sys", [
            Turn("user", "q", [Image("image/png", b"x")]), Turn("assistant", "Hi", state=state),
            Turn("user", "more")]))
        self.assertEqual(body["input"][1:3], state)
        self.assertEqual(body["input"][0]["content"][0]["type"], "image")
        self.assertFalse(body["store"])

    def test_quota_falls_back(self):
        replies = [ProviderError("Rate limit or quota reached."), ANSWER]
        with mock.patch(LINES, side_effect=replies) as post:
            done = run(GeminiProvider("k"))[-1]
        self.assertNotEqual(done.model, "gemini-helium")
        self.assertEqual(post.call_count, 2)

    def test_truncated_stream_is_an_error(self):
        with mock.patch(LINES, return_value=ANSWER[:-1]), self.assertRaises(ProviderError):
            run(GeminiProvider("k"))


class OtherProvidersTest(unittest.TestCase):
    def test_openai_and_ollama(self):
        chunk = {"choices": [{"delta": {"content": "a"}, "finish_reason": "length"}]}
        with mock.patch(LINES, return_value=sse(chunk) + ["data: [DONE]"]):
            events = run(OpenAIProvider("k"), "m")
        self.assertEqual(events, [Delta("a"), Done("length", "m")])
        line = json.dumps({"message": {"content": "a"}})
        with mock.patch(LINES, return_value=[line, json.dumps({"done": True})]):
            self.assertEqual(run(OllamaProvider(), "m")[-1], Done("end", "m"))
        with mock.patch(LINES, return_value=[line]), self.assertRaises(ProviderError):
            run(OllamaProvider(), "m")

    def test_anthropic_kwargs_match_sdk(self):
        import anthropic

        provider = AnthropicProvider("k")
        kwargs = provider.request_kwargs(ChatRequest("claude-opus-5-6", "s", [Turn("user", "q")]))
        self.assertEqual(kwargs["output_config"], {"effort": "medium"})
        client = anthropic.Anthropic(api_key="k")
        inspect.signature(client.beta.messages.stream).bind(**kwargs)

    def test_custom_endpoint_never_gets_ambient_credentials(self):
        ambient = {"ANTHROPIC_API_KEY": "secret", "ANTHROPIC_AUTH_TOKEN": "secret"}
        with mock.patch.dict(os.environ, ambient):
            for url in ("https://proxy.example", "http://proxy.example"):
                with self.assertRaises(ProviderError):
                    AnthropicProvider("", url)._client()
            with self.assertRaises(ProviderError):
                AnthropicProvider("k", "http://proxy.example")._client()
            headers = AnthropicProvider("", "http://127.0.0.1:1")._client().auth_headers
            self.assertNotIn("secret", str(headers))

    def test_native_pdf_blocks(self):
        turn = Turn("user", "q", documents=[Document("application/pdf", b"%PDF", "a.pdf")])
        request = ChatRequest("claude-opus-5-6", "", [turn])
        block = AnthropicProvider("k").request_kwargs(request)["messages"][0]["content"][0]
        self.assertEqual((block["type"], block["source"]["media_type"]), ("document", "application/pdf"))
        block = GeminiProvider("k").body(request)["input"][0]["content"][0]
        self.assertEqual((block["type"], block["mime_type"]), ("document", "application/pdf"))


class BudgetTest(unittest.TestCase):
    def test_monthly_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "db.sqlite3")
            settings = Settings(db)
            secrets = mock.Mock(get=mock.Mock(return_value=""))
            manager = AiManager(db, settings, secrets)
            profile = {"id": "p", "kind": "ollama", "base_url": "", "name": "o"}
            lines = [json.dumps({"message": {"content": "a"}}),
                     json.dumps({"done": True, "prompt_eval_count": 60, "eval_count": 40})]
            settings.set("ai.monthly_token_limit", 100)
            with mock.patch(LINES, return_value=lines):
                run(manager.provider(profile), "m")
                self.assertEqual(manager.tokens_this_month(), 100)
                with self.assertRaisesRegex(ProviderError, "Monthly token limit"):
                    run(manager.provider(profile), "m")
                settings.set("ai.monthly_token_limit", 0)
                run(manager.provider(profile), "m")
            db.close()


class TagTest(unittest.TestCase):
    def test_any_tag_comment_is_stripped(self):
        good = "<!--jee subject=physics chapter=unknown difficulty=2-->"
        for raw in (f"A\n{good}", f"A\n{good}\nB", f"A {good}"):
            text, tags = split_tags(raw)
            self.assertNotIn("<!--", text)
            self.assertEqual(tags["difficulty"], 2)
        for raw in ("A\n<!--jee subject=physics difficulty=2-->", "A\n<!--jee subject=phy"):
            self.assertEqual(split_tags(raw), ("A", None))
        self.assertEqual(split_tags("x <!-- note -->"), ("x <!-- note -->", None))


if __name__ == "__main__":
    unittest.main()
