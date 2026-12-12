"""The A2A push-config verbs (``crates/hub/src/a2a/rpc.rs``, issue #364).

Canonical names are the v0.3 ``tasks/pushNotificationConfig/{set,get,list,delete}``; the v1.0
``CreateTaskPushNotificationConfig`` family are aliases. Params are read from either shape:
``{taskId, pushNotificationConfig}`` / ``{id, pushNotificationConfigId}`` or
``{parent: "tasks/<id>", config}`` / ``{name: "tasks/<t>/pushNotificationConfigs/<c>"}``.
"""

from __future__ import annotations

import uuid

from src.agents import secret
from src.agents.a2a import a2a_task_state, get, get_str, push, rpc_error, rpc_ok
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.tasks import get_task
from src.agents.store.text import trim

METHOD_SET = "tasks/pushNotificationConfig/set"
METHOD_GET = "tasks/pushNotificationConfig/get"
METHOD_LIST = "tasks/pushNotificationConfig/list"
METHOD_DELETE = "tasks/pushNotificationConfig/delete"

_CANONICAL = {
    METHOD_SET: METHOD_SET, "CreateTaskPushNotificationConfig": METHOD_SET,
    METHOD_GET: METHOD_GET, "GetTaskPushNotificationConfig": METHOD_GET,
    METHOD_LIST: METHOD_LIST, "ListTaskPushNotificationConfigs": METHOD_LIST,
    METHOD_DELETE: METHOD_DELETE, "DeleteTaskPushNotificationConfig": METHOD_DELETE,
}


def is_push_method(method: str) -> bool:
    return method in _CANONICAL


def handle_push_rpc(hub: Hub, method: str, params: object, id_: object) -> dict | None:
    """One push-config call; None when ``method`` is not one of the four verbs."""
    verb = _CANONICAL.get(method)
    if verb is None:
        return None
    if verb == METHOD_SET:
        return set_config(hub, params, id_)
    if verb == METHOD_LIST:
        return list_configs(hub, params, id_)
    return get_config(hub, params, id_, delete=verb == METHOD_DELETE)


def param_task_id(params: object) -> str | None:
    for key in ("taskId", "id"):
        value = get_str(params, key)
        if value is not None and trim(value):
            return trim(value)
    for key in ("parent", "name"):
        value = get_str(params, key)
        if value is not None:
            segments = value.split("/")
            if segments[0] == "tasks" and len(segments) > 1 and trim(segments[1]):
                return trim(segments[1])
    return None


def param_config_id(params: object, config: object) -> str | None:
    for key in ("pushNotificationConfigId", "configId"):
        value = get_str(params, key)
        if value is not None and trim(value):
            return trim(value)
    value = get_str(config, "id") if config is not None else None
    if value is not None and trim(value):
        return trim(value)
    name = get_str(params, "name")
    if name is not None:
        parts = name.split("/pushNotificationConfigs/")
        if len(parts) > 1:
            tail = trim(parts[1])
            if tail and push.is_valid_id(tail):
                return tail
    return None


def config_json(item: dict) -> dict:
    """The wire view: the echo ``token`` round-trips, a credential never does."""
    config: dict = {"id": item["config_id"], "url": item["url"]}
    if item["token"] is not None:
        config["token"] = item["token"]
    if item["auth_schemes"] or item["has_credentials"]:
        config["authentication"] = {"schemes": list(item["auth_schemes"])}
    return {"taskId": item["task_id"], "pushNotificationConfig": config}


def _task_or_error(hub: Hub, task_id: str, id_: object) -> tuple[dict | None, dict | None]:
    try:
        task = get_task(hub, task_id)
    except StoreError as err:
        return None, rpc_error(id_, -32000, str(err))
    if task is None:
        return None, rpc_error(id_, -32001, "task not found")
    return task, None


def set_config(hub: Hub, params: object, id_: object) -> dict:
    task_id = param_task_id(params)
    if task_id is None:
        return rpc_error(id_, -32602, "pushNotificationConfig/set needs a task id")
    if not push.is_valid_id(task_id):
        return rpc_error(id_, -32602, "invalid task id")
    task, failed = _task_or_error(hub, task_id, id_)
    if failed is not None:
        return failed
    # ``params.get(a).or_else(|| params.get(b))``: a present JSON null is Some(Null) and wins.
    if isinstance(params, dict) and "pushNotificationConfig" in params:
        config = params["pushNotificationConfig"]
    else:
        config = get(params, "config")
    url = get_str(config, "url") or ""
    try:
        push.validate_callback_url(url)
    except ValueError as err:
        return rpc_error(id_, -32602, str(err))
    config_id = param_config_id(params, config)
    if config_id is None:
        config_id = uuid.uuid4().hex
    elif not push.is_valid_id(config_id):
        return rpc_error(id_, -32602, "invalid config id")
    token = get_str(config, "token")
    if token is not None and not trim(token):
        token = None
    auth = get(config, "authentication")
    schemes_value = get(auth, "schemes")
    schemes = [s for s in schemes_value if isinstance(s, str)] if isinstance(schemes_value, list) else []
    credentials = get_str(auth, "credentials")
    if credentials is not None and not trim(credentials):
        credentials = None
    enabled = get(config, "enabled")
    vault_key = push.vault_key_for(task_id, config_id)
    item = push.entry(task_id, config_id, trim(url), now_rfc3339(), token=token, auth_schemes=schemes,
                      has_credentials=credentials is not None,
                      enabled=enabled if isinstance(enabled, bool) else True,
                      # Baseline: transitions before registration are not notifications.
                      last_notified_state=a2a_task_state(task["status"]))
    result = config_json(item)

    def write(configs: push.PushConfigStore) -> None:
        if configs.find(task_id, config_id) is None:
            if configs.count_for_task(task_id) >= push.MAX_CONFIGS_PER_TASK:
                raise invalid(f"per-task push config limit ({push.MAX_CONFIGS_PER_TASK}) reached")
            if len(configs.configs()) >= push.MAX_CONFIGS_TOTAL:
                raise invalid(f"global push config limit ({push.MAX_CONFIGS_TOTAL}) reached")
        # Capacity first, then the credential, all under the registry lock.
        if credentials is not None:
            try:
                secret.set_secret(vault_key, credentials)
            except secret.SecretError as err:
                raise invalid(f"vault store failed: {err}") from None
        else:
            old = configs.find(task_id, config_id)
            if old is not None and old["has_credentials"]:
                try:
                    secret.clear_secret(vault_key)
                except secret.SecretError as err:
                    raise invalid(f"vault clear failed: {err}") from None
        configs.upsert(item)

    try:
        push.update_store(hub.data_dir, write)
    except (StoreError, OSError) as err:
        return rpc_error(id_, -32000, str(err))
    return rpc_ok(id_, result)


def get_config(hub: Hub, params: object, id_: object, delete: bool) -> dict:
    """``get``, and ``delete`` (a ``get`` plus removal; deleting a missing config succeeds)."""
    task_id = param_task_id(params)
    if task_id is None:
        return rpc_error(id_, -32602, "pushNotificationConfig get/delete needs a task id")
    try:
        registry = push.PushConfigStore.open(hub.data_dir)
    except StoreError as err:
        return rpc_error(id_, -32000, str(err))
    candidates = registry.list_for_task(task_id)
    if not candidates:
        return rpc_ok(id_, None) if delete else rpc_error(id_, -32001, "push notification config not found")
    config_id = param_config_id(params, None)
    if config_id is not None:
        matches = [c for c in candidates if c["config_id"] == config_id]
        if not matches:
            return rpc_ok(id_, None) if delete else rpc_error(id_, -32001, "push notification config not found")
        item = matches[0]
    elif len(candidates) == 1:
        item = candidates[0]
    else:
        return rpc_error(id_, -32602, "multiple configs registered; pushNotificationConfigId required")
    if not delete:
        return rpc_ok(id_, config_json(item))

    def remove(configs: push.PushConfigStore) -> None:
        current = configs.find(task_id, item["config_id"])
        if current is not None and current["has_credentials"]:
            try:
                secret.clear_secret(push.vault_key_for(task_id, item["config_id"]))
            except secret.SecretError as err:
                raise invalid(f"vault clear failed: {err}") from None
        configs.remove(task_id, item["config_id"])

    try:
        push.update_store(hub.data_dir, remove)
    except (StoreError, OSError) as err:
        return rpc_error(id_, -32000, str(err))
    return rpc_ok(id_, None)


def list_configs(hub: Hub, params: object, id_: object) -> dict:
    task_id = param_task_id(params)
    if task_id is None:
        return rpc_error(id_, -32602, "pushNotificationConfig/list needs a task id")
    _task, failed = _task_or_error(hub, task_id, id_)
    if failed is not None:
        return failed
    try:
        registry = push.PushConfigStore.open(hub.data_dir)
    except StoreError as err:
        return rpc_error(id_, -32000, str(err))
    return rpc_ok(id_, [config_json(item) for item in registry.list_for_task(task_id)])
