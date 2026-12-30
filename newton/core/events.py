"""In-process publish/subscribe. Publishing is safe from worker threads."""

import logging
import threading

log = logging.getLogger(__name__)


class EventBus:
    def __init__(self):
        self._subscribers = []
        self._lock = threading.Lock()

    def subscribe(self, callback):
        """callback(topic: str, payload: dict). Returns an unsubscribe function."""
        with self._lock:
            self._subscribers.append(callback)

        def unsubscribe():
            with self._lock:
                if callback in self._subscribers:
                    self._subscribers.remove(callback)

        return unsubscribe

    def emit(self, topic: str, payload: dict | None = None) -> None:
        with self._lock:
            subscribers = list(self._subscribers)
        for callback in subscribers:
            try:
                callback(topic, payload or {})
            except Exception:
                log.exception("event subscriber failed for %s", topic)
