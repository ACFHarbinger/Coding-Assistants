"""The public A2A wire (``crates/hub/src/a2a`` and ``src-tauri/src/server/a2a.rs``, P11b / #335).

A small HTTP/1.1 listener speaking the A2A JSON-RPC envelope: the public agent card at
``/.well-known/agent-card.json``, and ``message/send``, ``tasks/get``, ``tasks/cancel`` and the
four ``tasks/pushNotificationConfig/*`` verbs (v1.0 PascalCase names are aliases) at ``POST /``.
Every JSON-RPC call needs the port 5555 pairing token as ``Authorization: Bearer``. It is off
until ``orchestration.a2a_enabled`` is set and someone starts it, and binds loopback unless told
otherwise (plan D5).

| Module | Rust |
| --- | --- |
| this file | ``a2a/mod.rs``: ``a2a_task_state``, ``task_result`` |
| ``push`` | ``a2a/push.rs``: webhook configs in ``<data root>/a2a_push_configs.json`` |
| ``rpc`` | ``a2a/rpc.rs``: the push-config verbs |
| ``notifier`` | ``a2a/notifier.rs``: the webhook poller |
| ``server`` | ``src-tauri/src/server/a2a.rs``: card, bearer check, ``handle_rpc``, HTTP, ``A2aServer`` |

Replies are ``serde_json::Value``s, so their keys are sorted (``to_compact``).
"""

from __future__ import annotations

from src.agents.store.hub import Hub
from src.agents.store.messages import get_message

_STATES = {
    "pending": "submitted",
    "running": "working",
    "done": "completed",
    "cancelled": "canceled",
    "failed": "failed",
    "input_required": "input-required",
    "input-required": "input-required",
    "auth_required": "auth-required",
    "auth-required": "auth-required",
}


def a2a_task_state(status: str) -> str:
    """A hub task status as an A2A task state; anything unknown is ``failed``."""
    return _STATES.get(status, "failed")


def task_result(hub: Hub, task: dict, context_id: str) -> dict:
    """The A2A ``Task`` for one hub task: what ``tasks/get`` returns."""
    status: dict = {"state": a2a_task_state(task["status"])}
    message_id = task.get("last_message_id")
    message = get_message(hub, message_id) if message_id else None
    if message is not None:
        status["message"] = {
            "role": "agent",
            "messageId": message["id"],
            "parts": [{"type": "text", "text": message["body"]}],
        }
    return {"id": task["id"], "contextId": context_id, "status": status, "artifacts": []}


def rpc_error(id_: object, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def rpc_ok(id_: object, result: object) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def get(value: object, key: str) -> object:
    """``serde_json::Value::get`` with a string key: None unless ``value`` is an object."""
    return value.get(key) if isinstance(value, dict) else None


def get_str(value: object, key: str) -> str | None:
    """``value.get(key).and_then(Value::as_str)``."""
    item = get(value, key)
    return item if isinstance(item, str) else None
