"""The provider interface every AI backend implements."""

import threading
from dataclasses import dataclass, field


@dataclass
class Image:
    mime: str
    data: bytes


@dataclass
class Document:
    """A whole file (PDF) for providers that read documents natively."""

    mime: str
    data: bytes
    name: str = ""


@dataclass
class Turn:
    role: str  # "user" or "assistant"
    text: str
    images: list = field(default_factory=list)
    state: list | None = None  # provider-specific data to replay (assistant turns)
    documents: list = field(default_factory=list)


@dataclass
class ChatRequest:
    model: str
    system: str
    turns: list
    effort: str = "medium"
    max_tokens: int = 64000
    tools: bool = True  # allow built-in tools such as code execution


# -- stream events ----------------------------------------------------------
@dataclass
class Delta:
    text: str


@dataclass
class Usage:
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class Done:
    stop_reason: str = "end"  # "end", "length", "refusal"
    model: str = ""
    checked: bool = False  # the model ran code to verify its working


@dataclass
class State:
    """Opaque data this provider needs back on the next turn."""

    data: list


@dataclass
class ModelInfo:
    id: str
    name: str = ""
    vision: bool | None = None  # None means the provider does not say


class ProviderError(Exception):
    """Carries a message that is safe to show to the user (never contains keys)."""


class Cancel:
    """Cooperative cancellation that can also break a blocked network read."""

    def __init__(self):
        self._event = threading.Event()
        self._closers = []
        self._lock = threading.Lock()

    def is_set(self) -> bool:
        return self._event.is_set()

    def on_cancel(self, closer) -> None:
        with self._lock:
            if not self._event.is_set():
                self._closers.append(closer)
                return
        closer()

    def cancel(self) -> None:
        with self._lock:
            if self._event.is_set():
                return
            self._event.set()
            closers, self._closers = self._closers, []
        for closer in closers:
            try:
                closer()
            except Exception:
                pass


class Provider:
    kind = ""
    label = ""
    default_base_url = ""
    default_model = ""
    needs_key = True
    native_pdf = False  # otherwise PDFs are sent as extracted text

    def __init__(self, api_key: str = "", base_url: str = ""):
        self.api_key = api_key
        self.base_url = (base_url or self.default_base_url).rstrip("/")

    def stream(self, request: ChatRequest, cancel: Cancel):
        """Yield Delta, Usage and Done events. Raise ProviderError on failure."""
        raise NotImplementedError

    def list_models(self) -> list:
        raise NotImplementedError
