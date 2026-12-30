"""Hardened stdlib HTTP for the non-SDK providers."""

import http.client
import json
import socket
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .base import ProviderError

LOOPBACK = {"localhost", "127.0.0.1", "::1"}
TIMEOUT = 300  # seconds of silence; reasoning models can think for a while


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would replay the Authorization header to wherever we were redirected."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def is_local(url: str) -> bool:
    return (urlsplit(url).hostname or "") in LOOPBACK


def check_url(url: str, has_key: bool) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ProviderError("The endpoint must be a full http(s) URL.")
    if parts.scheme == "http" and has_key and not is_local(url):
        raise ProviderError("Refusing to send an API key over plain HTTP. Use https://.")


def _open(url: str, headers: dict, body: dict | None, timeout: float):
    has_key = any(h.lower() in ("authorization", "x-goog-api-key") for h in headers)
    check_url(url, has_key)
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "newton", **headers},
        method="GET" if body is None else "POST",
    )
    try:
        return _opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise ProviderError(_describe(exc)) from None
    except urllib.error.URLError as exc:
        host = urlsplit(url).hostname
        raise ProviderError(f"Could not reach {host}: {exc.reason}") from None
    except (TimeoutError, OSError) as exc:
        raise ProviderError(f"Network error: {exc}") from None


def _describe(exc: urllib.error.HTTPError) -> str:
    detail = ""
    try:
        payload = json.loads(exc.read(20000))
        if isinstance(payload, list) and payload:
            payload = payload[0]
        error = payload.get("error", payload)
        detail = error.get("message", "") if isinstance(error, dict) else str(error)
    except (ValueError, OSError, AttributeError):
        pass
    hint = {
        401: "The API key was rejected.",
        403: "The API key is not allowed to do this.",
        404: "Model or endpoint not found.",
        413: "The request is too large. Try a smaller screenshot.",
        429: "Rate limit or quota reached. Wait a moment and retry.",
    }.get(exc.code, f"The provider returned HTTP {exc.code}.")
    return f"{hint} {detail[:500]}".strip()


def get_json(url: str, headers: dict, timeout: float = 30) -> dict:
    with _open(url, headers, None, timeout) as response:
        try:
            return json.load(response)
        except ValueError:
            raise ProviderError("The endpoint did not return JSON.") from None


def post_json(url: str, headers: dict, body: dict, timeout: float = 60) -> dict:
    with _open(url, headers, body, timeout) as response:
        try:
            return json.load(response)
        except ValueError:
            raise ProviderError("The endpoint did not return JSON.") from None


def post_lines(url: str, headers: dict, body: dict, cancel, timeout: float = TIMEOUT):
    """POST and yield decoded response lines as they arrive."""
    response = _open(url, headers, body, timeout)

    def abort():
        try:
            response.fp.raw._sock.shutdown(socket.SHUT_RDWR)
        except (AttributeError, OSError):
            pass

    cancel.on_cancel(abort)
    try:
        with response:
            for raw in response:
                if cancel.is_set():
                    return
                yield raw.decode("utf-8", "replace").rstrip("\r\n")
    except (TimeoutError, OSError, ValueError, http.client.HTTPException) as exc:
        if not cancel.is_set():
            raise ProviderError(f"The connection dropped: {exc}") from None


def sse_data(lines):
    """Yield the parsed JSON payload of each server-sent `data:` line."""
    for line in lines:
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            return
        try:
            yield json.loads(payload)
        except ValueError:
            continue
