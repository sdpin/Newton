"""Google Gemini through the Interactions API (stateless: store=false).

Stateless mode requires resending every model step, thought signatures included,
so the steps are returned as provider state and replayed on follow-ups. See
docs/research/ai-providers.md.
"""

import base64
import json
import time
from urllib.parse import quote

from . import http
from .base import Delta, Done, ModelInfo, Provider, ProviderError, State, Usage

# Free-tier capable models, best first. Used when one is out of quota or retired.
FALLBACKS = (
    "gemini-helium", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash",
    "gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite",
)
LEVELS = ("minimal", "low", "medium", "high", "xhigh")
SUPPORTED = {
    "gemini-helium": LEVELS,
    "gemini-4-neon": LEVELS[1:],
    "gemini-4-carbon": LEVELS[1:4],
    "gemini-4-hydrogen": LEVELS[1:],
    "gemini-3.8-flash": LEVELS[1:4],
    "gemini-3.6-flash": LEVELS[:4],
    "gemini-3.5-flash-lite": LEVELS[:4],
    "gemini-3.1-flash-lite": LEVELS[:4],
    "gemini-3.1-pro-preview": LEVELS[1:4],
    "gemini-3-flash-preview": LEVELS[:4],
}


def thinking_level(model: str, effort: str) -> str | None:
    """The closest level the model accepts; None for models we do not know."""
    levels = SUPPORTED.get(model)
    if not levels:
        return None
    wanted = LEVELS.index("xhigh" if effort in ("xhigh", "max") else effort
                          if effort in LEVELS else "medium")
    return min(levels, key=lambda level: abs(LEVELS.index(level) - wanted))


def _classify(message: str) -> str:
    text = message.lower()
    if "quota" in text:
        return "quota"
    if "rate limit" in text or "too many" in text:
        return "rate"
    if "not found" in text or "not_found" in text:
        return "missing"
    if "code_execution" in text or "tool" in text:
        return "tool"
    if "signature" in text or "thought" in text:
        return "state"
    return ""


class GeminiProvider(Provider):
    kind = "gemini"
    label = "Google Gemini"
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"
    default_model = "gemini-helium"
    native_pdf = True
    retry_delay = 4.0

    def _headers(self):
        return {"x-goog-api-key": self.api_key}

    def body(self, request, model=None, *, tools=True, replay=True):
        model = model or request.model
        steps = []
        for turn in request.turns:
            if turn.role == "assistant":
                if replay and turn.state:
                    steps.extend(turn.state)
                else:
                    steps.append({"type": "model_output",
                                  "content": [{"type": "text", "text": turn.text}]})
                continue
            content = [
                {"type": "document", "mime_type": doc.mime,
                 "data": base64.standard_b64encode(doc.data).decode("ascii")}
                for doc in turn.documents
            ]
            content += [
                {"type": "image", "mime_type": image.mime, "resolution": "high",
                 "data": base64.standard_b64encode(image.data).decode("ascii")}
                for image in turn.images
            ]
            if turn.text:
                content.append({"type": "text", "text": turn.text})
            steps.append({"type": "user_input", "content": content})
        body = {"model": model, "store": False, "stream": True, "input": steps}
        if request.system:
            body["system_instruction"] = request.system
        level = thinking_level(model, request.effort)
        if level:
            body["generation_config"] = {"thinking_level": level}
        # Lets the model check its arithmetic by running it.
        if tools and request.tools:
            body["tools"] = [{"type": "code_execution"}]
        return body

    def stream(self, request, cancel):
        official = self.base_url == self.default_base_url
        chain = [request.model]
        if official:
            chain += [m for m in FALLBACKS if m != request.model]
        tools, replay, retried = True, True, False
        position = 0
        while position < len(chain):
            model = chain[position]
            started = False
            try:
                for event in self._once(self.body(request, model, tools=tools, replay=replay),
                                        model, cancel):
                    started = started or isinstance(event, Delta)
                    yield event
                return
            except ProviderError as exc:
                reason = _classify(str(exc))
                if started or cancel.is_set():
                    raise  # never stitch two answers together
                if reason == "rate" and not retried:
                    retried = True
                    time.sleep(self.retry_delay)
                elif reason == "tool" and tools:
                    tools = False
                elif reason == "state" and replay:
                    replay = False
                elif reason in ("quota", "missing", "rate") and position + 1 < len(chain):
                    position += 1
                    retried = False
                else:
                    raise

    def _once(self, body, model, cancel):
        lines = http.post_lines(f"{self.base_url}/interactions", self._headers(), body, cancel)
        steps, usage, status, checked, got_any = {}, {}, "completed", False, False
        finished = False
        for event in http.sse_data(lines):
            kind = event.get("event_type", "")
            error = event.get("error")
            if error:
                code = error.get("code", "") if isinstance(error, dict) else ""
                message = error.get("message", "") if isinstance(error, dict) else str(error)
                raise ProviderError(f"Gemini: {code} {message}".strip())
            got_any = True
            if kind == "step.start":
                step = dict(event.get("step") or {})
                steps[event.get("index", len(steps))] = step
                checked = checked or str(step.get("type", "")).startswith("code_execution")
            elif kind == "step.delta":
                step = steps.setdefault(event.get("index", 0), {"type": "model_output"})
                delta = event.get("delta") or {}
                what = delta.get("type")
                if what == "text":
                    parts = step.setdefault("content", [])
                    if not parts or parts[-1].get("type") != "text":
                        parts.append({"type": "text", "text": ""})
                    parts[-1]["text"] += delta.get("text", "")
                    if step.get("type") == "model_output":
                        yield Delta(delta.get("text", ""))
                elif what == "thought_signature":
                    step["signature"] = delta.get("signature", "")
                elif what == "thought_summary":
                    step.setdefault("summary", []).append(delta.get("content"))
                elif what == "arguments_delta":
                    step["_arguments"] = step.get("_arguments", "") + str(delta.get("arguments", ""))
                else:
                    step.update({k: v for k, v in delta.items() if k != "type"})
            elif kind == "interaction.completed":
                finished = True
                done = event.get("interaction") or {}
                usage = done.get("usage") or {}
                status = done.get("status", status)
        if cancel.is_set():
            return
        if not got_any:
            raise ProviderError("Gemini returned an empty response.")
        if not finished:
            raise ProviderError("The connection ended before Gemini finished the answer.")
        if status == "failed":
            raise ProviderError("Gemini could not finish this answer.")
        ordered = [steps[i] for i in sorted(steps)]
        for step in ordered:
            raw = step.pop("_arguments", "")
            if raw:
                try:
                    step["arguments"] = json.loads(raw)
                except ValueError:
                    step["arguments"] = raw
        yield State(ordered)
        if usage:
            output = (usage.get("total_output_tokens") or 0) + (usage.get("total_thought_tokens") or 0)
            yield Usage(usage.get("total_input_tokens"), output or None)
        yield Done("length" if status == "incomplete" else "end", model, checked)

    def list_models(self):
        data = http.get_json(f"{self.base_url}/models?pageSize=1000", self._headers())
        return [
            ModelInfo(quote(m["name"].removeprefix("models/"), safe="-._"),
                      m.get("displayName", ""), True)
            for m in data.get("models", [])
            if m.get("name", "").removeprefix("models/").startswith("gemini-")
        ]
