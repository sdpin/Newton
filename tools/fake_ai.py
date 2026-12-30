"""A pretend AI provider on this computer, for testing Newton without an API key.

    python tools/fake_ai.py            # listens on http://127.0.0.1:8765

Then in Newton: Settings > AI provider > add an "OpenAI-compatible" provider with
endpoint http://127.0.0.1:8765/v1 and any text as the key. It also speaks the
Gemini (/v1beta), Anthropic and Ollama protocols. Nothing leaves the machine and
the answers are canned.
"""

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "fake-model"


def answer_for(body: dict) -> str:
    """Say what arrived, so a tester can see the question and image got through."""
    raw = json.dumps(body)
    images = sum(raw.count(marker) for marker in
                 ('"type": "image"', '"type": "image_url"', '"images": ['))
    documents = raw.count('"type": "document"')
    return (
        "**Test answer from the fake provider.**\n\n"
        f"I received your question with {images} image(s) and {documents} document(s).\n\n"
        "Maths renders like this: $v^2 = u^2 + 2as$ and\n\n"
        "$$\\int_0^1 x^2\\,dx = \\frac{1}{3}$$\n\n"
        "Chemistry: $\\ce{2H2 + O2 -> 2H2O}$\n\n"
        "1. This list checks formatting.\n2. So does this line.\n\n"
        "<!--jee subject=physics difficulty=2-->"
    )


def pieces(text: str, size: int = 12):
    return [text[i:i + size] for i in range(0, len(text), size)]


class Handler(BaseHTTPRequestHandler):
    delay = 0.02

    def log_message(self, *args):
        pass

    def _json(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _stream(self, lines, content_type="text/event-stream"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Connection", "close")
        self.end_headers()
        for line in lines:
            self.wfile.write(line.encode())
            self.wfile.flush()
            time.sleep(self.delay)
        self.close_connection = True

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/v1beta/models":
            self._json({"models": [{"name": "models/gemini-helium", "displayName": "Fake Gemini"}]})
        elif path == "/v1/models":
            self._json({"data": [{"id": MODEL, "type": "model", "display_name": "Fake model",
                                  "created_at": "2026-01-01T00:00:00Z"}], "has_more": False,
                        "first_id": MODEL, "last_id": MODEL})
        elif path == "/api/tags":
            self._json({"models": [{"name": MODEL}]})
        else:
            self.send_error(404)

    def do_POST(self):
        path = self.path.split("?")[0]
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if path == "/api/show":
            return self._json({"capabilities": ["completion", "vision"]})
        text = answer_for(body)
        if path == "/v1beta/interactions":
            return self._stream(self._gemini(text))
        if path == "/v1/chat/completions":
            return self._stream(self._openai(text))
        if path == "/v1/messages":
            return self._stream(self._anthropic(text))
        if path == "/api/chat":
            return self._stream(self._ollama(text), "application/x-ndjson")
        self.send_error(404)

    @staticmethod
    def _data(payload, event=None):
        head = f"event: {event}\n" if event else ""
        return f"{head}data: {json.dumps(payload)}\n\n"

    def _gemini(self, text):
        yield self._data({"event_type": "step.start", "index": 0, "step": {"type": "model_output"}})
        for part in pieces(text):
            yield self._data({"event_type": "step.delta", "index": 0,
                              "delta": {"type": "text", "text": part}})
        yield self._data({"event_type": "interaction.completed", "interaction": {
            "status": "completed", "usage": {"total_input_tokens": 100, "total_output_tokens": 50}}})
        yield "data: [DONE]\n\n"

    def _openai(self, text):
        for part in pieces(text):
            yield self._data({"model": MODEL, "choices": [{"index": 0, "delta": {"content": part}}]})
        yield self._data({"model": MODEL, "choices": [{"index": 0, "delta": {},
                                                       "finish_reason": "stop"}]})
        yield self._data({"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 50}})
        yield "data: [DONE]\n\n"

    def _anthropic(self, text):
        def event(kind, **fields):
            return self._data({"type": kind, **fields}, kind)

        yield event("message_start", message={
            "id": "msg_fake", "type": "message", "role": "assistant", "content": [],
            "model": MODEL, "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 1}})
        yield event("content_block_start", index=0, content_block={"type": "text", "text": ""})
        for part in pieces(text):
            yield event("content_block_delta", index=0, delta={"type": "text_delta", "text": part})
        yield event("content_block_stop", index=0)
        yield event("message_delta", delta={"stop_reason": "end_turn", "stop_sequence": None},
                    usage={"output_tokens": 50})
        yield event("message_stop")

    def _ollama(self, text):
        for part in pieces(text):
            yield json.dumps({"message": {"content": part}, "done": False}) + "\n"
        yield json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop",
                          "prompt_eval_count": 100, "eval_count": 50}) + "\n"


def serve(port: int = 8765, delay: float = 0.02) -> ThreadingHTTPServer:
    handler = type("Handler", (Handler,), {"delay": delay})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8765)
    server = serve(parser.parse_args().port)
    print(f"Fake AI on http://127.0.0.1:{server.server_port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
