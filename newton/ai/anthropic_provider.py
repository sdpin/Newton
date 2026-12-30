"""Claude through the official Anthropic SDK."""

import base64

from . import http
from .base import Delta, Done, ModelInfo, Provider, ProviderError, Usage

# Models that accept output_config.effort.
EFFORT_PREFIXES = (
    "claude-opus-5", "claude-opus-4-5", "claude-opus-4-6", "claude-opus-4-7",
    "claude-opus-4-8", "claude-sonnet-5", "claude-sonnet-4-6", "claude-haiku-5",
    "claude-fable-", "claude-mythos-",
)
# Models for which the API can re-run a declined request on another model.
FALLBACK_MODELS = {
    "claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-6", "claude-opus-5-5",
    "claude-opus-5", "claude-sonnet-5-6", "claude-sonnet-5-5",
}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
STOP_REASONS = {"max_tokens": "length", "refusal": "refusal"}


def _sdk():
    try:
        import anthropic
    except ImportError:
        raise ProviderError(
            "The 'anthropic' package is not installed. Run ./install.sh again."
        ) from None
    return anthropic


class AnthropicProvider(Provider):
    kind = "anthropic"
    label = "Anthropic (Claude)"
    default_base_url = "https://api.anthropic.com"
    default_model = "claude-opus-5-6"
    needs_key = True
    native_pdf = True

    def _client(self):
        # With no key the SDK resolves ANTHROPIC_API_KEY or an `ant auth login` profile.
        key = self.api_key or None
        if self.base_url != self.default_base_url:
            # With api_key=None the SDK would send ambient credentials to this host.
            http.check_url(self.base_url, bool(key))
            if not key:
                if not http.is_local(self.base_url):
                    raise ProviderError("No API key is saved for this custom endpoint.")
                key = "no-key"
        return _sdk().Anthropic(api_key=key, base_url=self.base_url)

    def _messages(self, turns):
        messages = []
        for turn in turns:
            content = [
                {
                    "type": "document",
                    "title": doc.name or "attachment.pdf",
                    "source": {
                        "type": "base64",
                        "media_type": doc.mime,
                        "data": base64.standard_b64encode(doc.data).decode("ascii"),
                    },
                }
                for doc in turn.documents
            ]
            content += [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": image.mime,
                        "data": base64.standard_b64encode(image.data).decode("ascii"),
                    },
                }
                for image in turn.images
            ]
            if turn.text:
                content.append({"type": "text", "text": turn.text})
            messages.append({"role": turn.role, "content": content})
        return messages

    def request_kwargs(self, request):
        """The call arguments. Separate from stream() so it can be tested."""
        kwargs = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "messages": self._messages(request.turns),
            "cache_control": {"type": "ephemeral"},  # follow-ups re-send the screenshot
        }
        if request.system:
            kwargs["system"] = request.system
        if request.model.startswith(EFFORT_PREFIXES):
            kwargs["output_config"] = {"effort": request.effort}
        first_party = self.base_url == self.default_base_url
        if first_party and request.model in FALLBACK_MODELS:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return kwargs

    def stream(self, request, cancel):
        anthropic = _sdk()
        client = self._client()
        kwargs = self.request_kwargs(request)
        api = client.beta.messages if "betas" in kwargs else client.messages
        try:
            with api.stream(**kwargs) as stream:
                cancel.on_cancel(stream.close)
                for text in stream.text_stream:
                    if cancel.is_set():
                        return
                    yield Delta(text)
                if cancel.is_set():
                    return
                final = stream.get_final_message()
            usage = final.usage
            yield Usage(
                usage.input_tokens
                + (usage.cache_read_input_tokens or 0)
                + (usage.cache_creation_input_tokens or 0),
                usage.output_tokens,
            )
            yield Done(STOP_REASONS.get(final.stop_reason, "end"), final.model)
        except anthropic.AuthenticationError:
            raise ProviderError("Anthropic rejected the API key.") from None
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError(f"Not allowed: {exc.message}") from None
        except anthropic.NotFoundError:
            raise ProviderError(f"Model '{request.model}' was not found.") from None
        except anthropic.RateLimitError:
            raise ProviderError("Rate limit reached. Wait a moment and retry.") from None
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Anthropic error {exc.status_code}: {exc.message}") from None
        except anthropic.APIConnectionError:
            if not cancel.is_set():
                raise ProviderError("Could not reach Anthropic. Check your connection.") from None
        except anthropic.AnthropicError as exc:  # e.g. no credentials at all
            raise ProviderError(str(exc)) from None
        except TypeError as exc:
            if "authentication" in str(exc).lower():
                raise ProviderError("No Anthropic API key is configured.") from None
            raise

    def list_models(self):
        anthropic = _sdk()
        try:
            models = []
            for model in self._client().models.list():
                caps = model.capabilities
                vision = caps.image_input.supported if caps else None
                models.append(ModelInfo(model.id, model.display_name, vision))
            return models
        except anthropic.APIConnectionError:
            raise ProviderError("Could not reach Anthropic.") from None
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Anthropic error {exc.status_code}: {exc.message}") from None
        except (anthropic.AnthropicError, TypeError) as exc:
            raise ProviderError(str(exc)) from None
