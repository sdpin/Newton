"""Non-Claude providers: OpenAI-compatible endpoints, OpenRouter, Ollama."""

import base64
from . import http
from .base import Delta, Done, ModelInfo, Provider, ProviderError, Usage


def _b64(data: bytes) -> str:
    return base64.standard_b64encode(data).decode("ascii")


class OpenAIProvider(Provider):
    """Chat Completions. Also covers LM Studio, llama.cpp, vLLM, Groq and friends."""

    kind = "openai"
    label = "OpenAI-compatible"
    default_base_url = "https://api.openai.com/v1"

    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def body(self, request):
        messages = [{"role": "system", "content": request.system}] if request.system else []
        for turn in request.turns:
            if turn.images:
                content = [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{i.mime};base64,{_b64(i.data)}"},
                    }
                    for i in turn.images
                ]
                content.append({"type": "text", "text": turn.text})
            else:
                content = turn.text
            messages.append({"role": turn.role, "content": content})
        # No token-limit field: its name differs between servers and the default is fine.
        return {"model": request.model, "messages": messages, "stream": True}

    def stream(self, request, cancel):
        url = f"{self.base_url}/chat/completions"
        body = {**self.body(request), "stream_options": {"include_usage": True}}
        try:
            lines = http.post_lines(url, self._headers(), body, cancel)
            yield from self._events(lines, request, cancel)
        except ProviderError as exc:
            if "stream_options" not in str(exc):
                raise
            lines = http.post_lines(url, self._headers(), self.body(request), cancel)
            yield from self._events(lines, request, cancel)

    def _events(self, lines, request, cancel):
        reason, model, got_any = "end", request.model, False
        for chunk in http.sse_data(lines):
            if chunk.get("error"):
                error = chunk["error"]
                message = error.get("message") if isinstance(error, dict) else error
                raise ProviderError(str(message))
            got_any = True
            model = chunk.get("model") or model
            for choice in chunk.get("choices") or []:
                text = (choice.get("delta") or {}).get("content")
                if text:
                    yield Delta(text)
                finish = choice.get("finish_reason")
                if finish == "length":
                    reason = "length"
                elif finish == "content_filter":
                    reason = "refusal"
            usage = chunk.get("usage")
            if usage:
                yield Usage(usage.get("prompt_tokens"), usage.get("completion_tokens"))
        if not cancel.is_set():
            if not got_any:
                raise ProviderError("The endpoint returned no stream. Is it OpenAI-compatible?")
            yield Done(reason, model)

    def list_models(self):
        data = http.get_json(f"{self.base_url}/models", self._headers())
        return [ModelInfo(m["id"], m.get("name", "")) for m in data.get("data", [])]


class OpenRouterProvider(OpenAIProvider):
    kind = "openrouter"
    label = "OpenRouter"
    default_base_url = "https://openrouter.ai/api/v1"

    def list_models(self):
        data = http.get_json(f"{self.base_url}/models", self._headers())
        models = []
        for m in data.get("data", []):
            inputs = (m.get("architecture") or {}).get("input_modalities")
            models.append(
                ModelInfo(m["id"], m.get("name", ""), "image" in inputs if inputs else None)
            )
        return models


class OllamaProvider(Provider):
    kind = "ollama"
    label = "Ollama (local)"
    default_base_url = "http://localhost:11434"
    needs_key = False

    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def body(self, request):
        messages = [{"role": "system", "content": request.system}] if request.system else []
        for turn in request.turns:
            message = {"role": turn.role, "content": turn.text}
            if turn.images:
                message["images"] = [_b64(i.data) for i in turn.images]
            messages.append(message)
        return {"model": request.model, "messages": messages, "stream": True}

    def stream(self, request, cancel):
        import json

        lines = http.post_lines(
            f"{self.base_url}/api/chat", self._headers(), self.body(request), cancel
        )
        for line in lines:
            if not line.strip():
                continue
            try:
                chunk = json.loads(line)
            except ValueError:
                raise ProviderError("Ollama sent a malformed response.") from None
            if chunk.get("error"):
                raise ProviderError(str(chunk["error"]))
            text = (chunk.get("message") or {}).get("content")
            if text:
                yield Delta(text)
            if chunk.get("done"):
                yield Usage(chunk.get("prompt_eval_count"), chunk.get("eval_count"))
                reason = "length" if chunk.get("done_reason") == "length" else "end"
                yield Done(reason, request.model)
                return
        if not cancel.is_set():
            raise ProviderError("Ollama's answer ended early. Try again.")

    def list_models(self):
        data = http.get_json(f"{self.base_url}/api/tags", self._headers())
        models = []
        for m in data.get("models", []):
            vision = None
            try:
                info = http.post_json(
                    f"{self.base_url}/api/show", self._headers(), {"model": m["name"]}, 15
                )
                if "capabilities" in info:
                    vision = "vision" in info["capabilities"]
            except ProviderError:
                pass
            models.append(ModelInfo(m["name"], m["name"], vision))
        return models
