"""The only door between the web UI and Python.

JavaScript calls `call(requestId, "module.method", paramsJson)`; the answer comes
back on `reply`. Module events are forwarded on `event`.
"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, Signal, Slot

from newton.ai.base import ProviderError
from newton.core.registry import ApiError

log = logging.getLogger(__name__)


class Bridge(QObject):
    reply = Signal(str, bool, str)
    event = Signal(str, str)

    # Worker threads emit these; queued connections hop to the UI thread.
    _reply_from_worker = Signal(str, bool, str)
    _event_from_worker = Signal(str, str)

    def __init__(self, registry, events, parent=None):
        super().__init__(parent)
        self.registry = registry
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="api")
        self._reply_from_worker.connect(self.reply, Qt.ConnectionType.QueuedConnection)
        self._event_from_worker.connect(self.event, Qt.ConnectionType.QueuedConnection)
        self._unsubscribe = events.subscribe(self._forward)

    def _forward(self, topic, payload):
        self._event_from_worker.emit(topic, json.dumps(payload, default=str))

    @Slot(str, str, str)
    def call(self, request_id, method, params_json):
        if self.registry.is_background(method):
            self._pool.submit(self._run, request_id, method, params_json)
        else:
            self._run(request_id, method, params_json)

    def _run(self, request_id, method, params_json):
        ok = True
        try:
            params = json.loads(params_json or "{}")
            if not isinstance(params, dict):
                raise ApiError("Parameters must be an object.")
            result = self.registry.call(method, params)
            payload = json.dumps(result, default=str)
        except (ApiError, ProviderError) as exc:
            ok, payload = False, json.dumps(str(exc))
        except Exception:
            log.exception("api call %s failed", method)
            ok, payload = False, json.dumps(f"{method} failed. Details are in the log.")
        self._reply_from_worker.emit(request_id, ok, payload)

    def close(self):
        self._unsubscribe()
        self._pool.shutdown(wait=False, cancel_futures=True)
