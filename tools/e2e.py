"""End to end, bring-your-own-key: every provider kind through the real app core.

    .venv/bin/python tools/e2e.py

Adds a provider with a key, sends a question with a screenshot, waits for the
streamed answer, asks a follow-up and regenerates. Uses the fake provider, a
throwaway data directory and an in-memory key store.
"""

import base64
import os
import struct
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["NEWTON_HOME"] = tempfile.mkdtemp(prefix="newton-e2e-")
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import fake_ai  # noqa: E402
from newton import bootstrap, runtime  # noqa: E402
from newton.core.secrets import SecretStore  # noqa: E402


def tiny_png(width=64, height=64) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + b"\xff\x00\x00" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def wait_for_answer(registry, conversation_id, message_id, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        data = registry.call("chat.get", {"conversation_id": conversation_id})
        for message in data["messages"]:
            if message["id"] == message_id and message["status"] != "streaming":
                return message
        time.sleep(0.05)
    raise TimeoutError("no answer")


def main() -> int:
    runtime.prepare()
    server = fake_ai.serve(port=0, delay=0.001)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{server.server_port}"
    kinds = [
        ("gemini", f"{root}/v1beta", "gemini-helium", "test-key"),
        ("openai", f"{root}/v1", fake_ai.MODEL, "test-key"),
        ("openrouter", f"{root}/v1", fake_ai.MODEL, "test-key"),
        ("anthropic", root, "claude-opus-5-6", "test-key"),
        ("ollama", root, fake_ai.MODEL, ""),
    ]
    _ctx, registry = bootstrap.build(secrets=SecretStore(tool=None))
    failed = 0
    for kind, url, model, key in kinds:
        try:
            profile = registry.call("providers.save", {"profile": {
                "kind": kind, "name": kind, "model": model, "base_url": url,
                "api_key": key, "vision": True}})
            registry.call("providers.set_role", {"role": "default", "profile_id": profile["id"]})
            assert registry.call("providers.models", {"profile_id": profile["id"]}), "no models"
            shot = registry.call("chat.attach", {
                "data_b64": base64.b64encode(tiny_png()).decode(), "name": "question.png"})
            sent = registry.call("chat.send", {"text": "Solve this", "attachment_ids": [shot["id"]]})
            conversation = sent["conversation_id"]
            first = wait_for_answer(registry, conversation, sent["assistant_message"]["id"])
            assert first["status"] == "done", first["error"]
            assert "with 1 image(s)" in first["content"], first["content"][:200]
            assert "<!--" not in first["content"], "tag leaked into the answer"
            more = registry.call("chat.send", {"text": "Why?", "conversation_id": conversation})
            second = wait_for_answer(registry, conversation, more["assistant_message"]["id"])
            assert second["status"] == "done", second["error"]
            again = registry.call("chat.regenerate", {"message_id": second["id"]})
            answer_id = again.get("assistant_message", again)["id"]
            third = wait_for_answer(registry, conversation, answer_id)
            assert third["status"] == "done", third["error"]
            print(f"PASS {kind}: key saved, image sent, answer streamed, follow-up, regenerate")
        except Exception as exc:  # report every provider, not just the first failure
            failed += 1
            print(f"FAIL {kind}: {type(exc).__name__}: {exc}")
    registry.shutdown()
    server.shutdown()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
