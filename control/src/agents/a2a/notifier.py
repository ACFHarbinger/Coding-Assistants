"""The A2A webhook notifier (``crates/hub/src/a2a/notifier.rs``, issue #364).

It polls the tasks that have a registered webhook and POSTs a status event when a task's
state differs from the config's ``last_notified_state``, so a restart re-baselines instead of
replaying history. Delivery is best effort: 3 attempts (200 ms and 1 s apart), a 5 s timeout,
no redirects (only 2xx counts), the reply body unread. Logs name only ``scheme://authority``,
never the path, the echo token or the credential.
"""

from __future__ import annotations

import http.client
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from src.agents import secret
from src.agents.a2a import a2a_task_state, push, task_result
from src.agents.store import open_hub
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks import get_task

DEFAULT_NOTIFY_POLL = 1.0
DELIVERY_TIMEOUT = 5.0
RETRY_BACKOFFS = (0.2, 1.0)
TERMINAL = ("completed", "canceled", "failed")


def status_event(hub: Hub, task: dict) -> dict:
    """An A2A ``TaskStatusUpdateEvent``; ``status`` is what ``tasks/get`` would return."""
    snapshot = task_result(hub, task, task["id"])
    state = a2a_task_state(task["status"])
    return {"taskId": task["id"], "contextId": snapshot["contextId"], "kind": "status-update",
            "status": snapshot["status"], "final": state in TERMINAL}


def sanitized_target(url: str) -> str:
    """``scheme://authority`` for logs."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return "<unparseable>"
    return f"{parts.scheme or '?'}://{parts.netloc or '?'}"


def deliver(url: str, token: str | None, auth_header: str | None, payload: object,
            timeout: float = DELIVERY_TIMEOUT) -> None:
    """One POST of ``payload``; raises ``RuntimeError`` with a text that never holds the URL."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError
        connection_type = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
        connection = connection_type(parts.hostname, parts.port, timeout=timeout)
    except ValueError:
        raise RuntimeError("webhook POST transport failed") from None
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["X-A2A-Notification-Token"] = token
    if auth_header is not None:
        headers["Authorization"] = auth_header
    target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    try:
        connection.request("POST", target, body=to_compact(payload).encode("utf-8"), headers=headers)
        status = connection.getresponse().status  # the body is never read
    except (OSError, http.client.HTTPException):
        raise RuntimeError("webhook POST transport failed") from None
    finally:
        connection.close()
    if not 200 <= status < 300:
        raise RuntimeError(f"webhook answered HTTP {status}")


def deliver_with_retries(url: str, token: str | None, auth_header: str | None, payload: object,
                         sleep: Callable[[float], object] = time.sleep,
                         backoffs: tuple[float, ...] = RETRY_BACKOFFS) -> None:
    try:
        deliver(url, token, auth_header, payload)
        return
    except RuntimeError as err:
        last = err
    for backoff in backoffs:
        sleep(backoff)
        try:
            deliver(url, token, auth_header, payload)
            return
        except RuntimeError as err:
            last = err
    raise last


def auth_header_for(item: dict) -> str | None:
    """``Bearer <credential>`` straight from the secret store, or None without one. Raises
    ``LookupError`` when the config says it has a credential that the store lacks."""
    if not item["has_credentials"]:
        return None
    value = secret.resolve(push.vault_key_for(item["task_id"], item["config_id"]))
    if value is None:
        raise LookupError("configured webhook credential is unavailable")
    return f"Bearer {value.expose()}"


def tick(hub: Hub, sleep: Callable[[float], object] = time.sleep,
         backoffs: tuple[float, ...] = RETRY_BACKOFFS) -> None:
    """One pass: deliver every state change since ``last_notified_state``."""

    def snapshot(registry: push.PushConfigStore) -> list[tuple[dict, object]]:
        out = []
        for item in registry.configs():
            if not item["enabled"]:
                continue
            try:
                header: object = auth_header_for(item)
            except LookupError as err:
                header = err
            out.append((dict(item), header))
        return out

    try:
        entries = push.read_store(hub.data_dir, snapshot)
    except Exception as err:  # noqa: BLE001 — logged, as Rust
        _log(f"cannot read config registry: {err}")
        return
    for item, header in entries:
        try:
            task = get_task(hub, item["task_id"])
        except Exception:  # noqa: BLE001 — a missing task reports nothing
            task = None
        if task is None:
            continue
        state = a2a_task_state(task["status"])
        if item["last_notified_state"] == state:
            continue
        payload = status_event(hub, task)
        if isinstance(header, LookupError):
            _log(str(header))
            continue
        try:
            deliver_with_retries(item["url"], item["token"], header, payload, sleep, backoffs)  # type: ignore[arg-type]
        except RuntimeError as err:
            _log(f"delivery to {sanitized_target(item['url'])} failed: {err}")

        def record(configs: push.PushConfigStore) -> None:
            stored = configs.find(item["task_id"], item["config_id"])
            # A replacement config keeps its own baseline.
            if stored is not None and stored["created_at"] == item["created_at"]:
                stored["last_notified_state"] = state

        try:
            push.update_store(hub.data_dir, record)
        except Exception:  # noqa: BLE001 — best effort
            pass


def _log(text: str) -> None:
    print(f"a2a push notifier: {text}", file=sys.stderr)


class PushNotifier:
    """The poller thread; it lives as long as the A2A listener."""

    def __init__(self, data_dir: Path | str, poll: float = DEFAULT_NOTIFY_POLL) -> None:
        self.data_dir = Path(data_dir)
        self.poll = poll
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="ca-a2a-notifier", daemon=True)

    @classmethod
    def start(cls, data_dir: Path | str, poll: float = DEFAULT_NOTIFY_POLL) -> PushNotifier:
        notifier = cls(data_dir, poll)
        notifier._thread.start()
        return notifier

    def _run(self) -> None:
        try:
            hub = open_hub(self.data_dir)
        except Exception as err:  # noqa: BLE001
            _log(f"cannot open hub store: {err}")
            return
        try:
            while not self._stop.is_set():
                tick(hub, sleep=self._sleep)
                self._stop.wait(self.poll)
        finally:
            hub.close()

    def _sleep(self, seconds: float) -> None:
        self._stop.wait(seconds)

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(10)
