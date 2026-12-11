"""The settings write, standing-policy and harness-model commands, as route calls.

Ported from ``src-tauri/src/commands/settings/{settings,standing_policy,harness_models}.rs``;
``routes/settings.py`` lists the rows (its docstring has the table). Each call follows its
command: open the store, change it, save, audit, answer. Arguments keep Rust's names in
snake_case and are passed on as given (the store trims what Rust trims); the audit field
and scope use the raw arguments, as the commands did. A store refusal is the store's text:
400 for ``invalid settings: ...``, 409 for a conflict, 500 for a file error.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.settings import harness_models, persist, standing
from src.agents.settings.model import (
    NETWORK_HOST_KEYS,
    SANDBOX_STRICTNESS,
    SCORECARD_VISIBILITY,
    HarnessSettings,
    ProviderProfile,
    SecretReference,
    SettingsError,
)
from src.agents.settings.store import SettingsStore
from src.agents.settings.toml_edit import TomlEditPanic
from src.agents.settings.validation import validate_host
from src.agents.settings.writes import SETTINGS_FIELD_NAMES, SETTINGS_FIELDS, BackupNotFound
from src.agents.store import audit, budgets, wakes
from src.shared.errors import JobError
from src.shared.request import Request

T = TypeVar("T")
U32_MAX = 2**32 - 1
U8_MAX = 2**8 - 1
_STATUS = {SettingsError.INVALID: 400, SettingsError.CONFLICT: 409, SettingsError.IO: 500}

# -- arguments --------------------------------------------------------------------------


# ``_body`` has text, object and number checks with a ``where`` prefix but no such bool check;
# these two give ``patch.<key>`` / ``settings.<key>`` refusals in the same wording.
def _bool(data: dict, key: str, where: str = "") -> bool:
    found = data.get(key)
    if not isinstance(found, bool):
        raise JobError(f"{where}{key} must be a boolean")
    return found


def _opt_bool(data: dict, key: str, where: str = "") -> bool | None:
    found = data.get(key)
    if found is not None and not isinstance(found, bool):
        raise JobError(f"{where}{key} must be a boolean or null")
    return found


def _opt_uint(data: dict, key: str, high: int, where: str = "") -> int | None:
    """``Option<u32>`` / ``Option<u8>``: null, or a whole number in 0..=high."""
    return b.int_arg(data, key, 0, high, where, optional=True)


def _opt_choice(data: dict, key: str, choices: tuple[str, ...], where: str = "") -> str | None:
    found = b.opt_text_arg(data, key, where)
    if found is not None and found not in choices:
        raise JobError(f"{where}{key} must be one of {', '.join(choices)}")
    return found


def _store(work: Callable[[SettingsStore], T]) -> T:
    """Open ``settings.toml``, run ``work``; a store refusal becomes the request's error.

    The whole open, change, save and audit runs under ``persist.SAVE_LOCK``: the server runs
    requests on threads, and Tauri ran these sync commands one at a time.
    """
    try:
        with persist.SAVE_LOCK:
            return work(SettingsStore.open())
    except SettingsError as err:
        raise JobError(str(err), _STATUS[err.kind]) from None
    except TomlEditPanic as err:
        raise JobError(f"settings.toml has a shape the writer cannot edit: {err}", 500) from None


def _audit(field: str, scope: str, action: str) -> None:
    """``record_settings_audit``: one approved row on the shared audit chain."""
    b.with_hub(lambda hub: audit.record_settings_audit_event(hub, field, scope, action))


# -- settings.rs ------------------------------------------------------------------------


def _host_patch(patch: dict) -> list[tuple[str, str]]:
    """``patch.control_host`` / ``patch.a2a_host`` (CA control's own keys, plan D5): null or
    absent leaves the saved value; otherwise a plain IP address."""
    changes = []
    for key in NETWORK_HOST_KEYS:
        found = b.opt_text_arg(patch, key, "patch.")
        if found is not None:
            try:
                changes.append((key, validate_host(found, key)))
            except SettingsError:
                raise JobError(f"patch.{key} must be an IP address") from None
    return changes


def settings_update(request: Request) -> dict:
    data = b.body(request)
    workspace = b.opt_text_arg(data, "workspace")
    patch = b.object_arg(data, "patch")
    retention = _opt_uint(patch, "backup_retention", U32_MAX, "patch.")
    hosts = _host_patch(patch)

    def work(store: SettingsStore) -> dict:
        if retention is not None:
            if workspace is None:
                store.set_backup_retention(retention)
            else:
                store.set_workspace_backup_retention(workspace, retention)
        for key, host in hosts:  # global only, like orchestration.a2a_enabled
            store.set_network_host(key, host)
        if retention is not None or hosts:
            store.save()
        if retention is not None:
            _audit("storage.backup_retention", workspace or "global", "update")
        for key, _host in hosts:
            _audit(f"network.{key}", "global", "update")
        return store.effective(workspace).to_json()

    return _store(work)


def settings_get_network(request: Request) -> dict:
    """``{control_host, a2a_host}``: the effective addresses (loopback unless set)."""
    del request
    snapshot = SettingsStore.open().snapshot
    return {key: snapshot.host(key) for key in NETWORK_HOST_KEYS}


def settings_reset_field(request: Request) -> dict:
    data = b.body(request)
    workspace = b.text_arg(data, "workspace")
    field = b.text_arg(data, "field")
    if field not in SETTINGS_FIELDS:
        raise JobError(f"field must be one of {', '.join(SETTINGS_FIELDS)}")

    def work(store: SettingsStore) -> dict:
        store.reset_workspace_field(workspace, field)
        store.save()
        _audit(SETTINGS_FIELD_NAMES[field], workspace, "reset")
        return store.effective(workspace).to_json()

    return _store(work)


def settings_set_default_workspace(request: Request) -> dict:
    workspace = b.opt_text_arg(b.body(request), "workspace")

    def work(store: SettingsStore) -> dict:
        store.set_default_workspace(workspace)
        store.save()
        _audit("general.default_workspace", "global", "update")
        return store.effective(None).to_json()

    return _store(work)


def settings_set_default_session(request: Request) -> dict:
    data = b.body(request)
    workspace = b.opt_text_arg(data, "workspace")
    session = b.opt_text_arg(data, "session")

    def work(store: SettingsStore) -> dict:
        if workspace is None:
            store.set_default_session(session)
        else:
            store.set_workspace_default_session(workspace, session)
        store.save()
        _audit("general.default_session", workspace or "global", "update")
        return store.effective(workspace).to_json()

    return _store(work)


def _secret(data: dict) -> SecretReference:
    """serde's internally tagged ``SecretReference``: ``{kind, id}``, ``{kind, name}``, ``{kind}``."""
    where = "profile.secret."
    kind = b.text_arg(data, "kind", where)
    if kind == "keychain":
        return SecretReference("keychain", b.text_arg(data, "id", where))
    if kind == "env_var":
        return SecretReference("env_var", b.text_arg(data, "name", where))
    if kind == "provider_login":
        return SecretReference("provider_login")
    raise JobError(f"{where}kind must be one of keychain, env_var, provider_login")


def _profile(data: dict) -> ProviderProfile:
    where = "profile."
    return ProviderProfile(
        name=b.text_arg(data, "name", where),
        provider=b.text_arg(data, "provider", where),
        model=b.opt_text_arg(data, "model", where),
        base_url=b.opt_text_arg(data, "base_url", where),
        secret=_secret(b.object_arg(data, "secret")),
    )


def settings_upsert_profile(request: Request) -> list[dict]:
    profile = _profile(b.object_arg(b.body(request), "profile"))

    def work(store: SettingsStore) -> list[dict]:
        store.upsert_profile(profile)
        store.save()
        _audit("profile", "global", f"upsert:{profile.name}")
        return [row.to_json() for row in store.list_profiles()]

    return _store(work)


def settings_rename_profile(request: Request) -> list[dict]:
    data = b.body(request)
    old, new = b.text_arg(data, "from"), b.text_arg(data, "to")

    def work(store: SettingsStore) -> list[dict]:
        store.rename_profile(old, new)
        store.save()
        _audit("profile", "global", f"rename:{old}->{new}")
        return [row.to_json() for row in store.list_profiles()]

    return _store(work)


def _query(request: Request, key: str) -> str:
    found = b.query_text(request, key)
    if found is None:
        raise JobError(f"{key} is required")
    return found


def settings_remove_profile(request: Request) -> list[dict]:
    name = _query(request, "name")

    def work(store: SettingsStore) -> list[dict]:
        store.remove_profile(name)
        store.save()
        _audit("profile", "global", f"remove:{name}")
        return [row.to_json() for row in store.list_profiles()]

    return _store(work)


def settings_set_workspace_default_profile(request: Request) -> dict:
    data = b.body(request)
    workspace, harness, profile = b.text_arg(data, "workspace"), b.text_arg(data, "harness"), b.text_arg(data, "profile")

    def work(store: SettingsStore) -> dict:
        store.set_workspace_default_profile(workspace, harness, profile)
        store.save()
        _audit(f"workspace.default_profile.{harness}", workspace, "update")
        return store.effective(workspace).to_json()

    return _store(work)


def settings_reset_workspace_default_profile(request: Request) -> dict:
    workspace, harness = _query(request, "workspace"), _query(request, "harness")

    def work(store: SettingsStore) -> dict:
        store.reset_workspace_default_profile(workspace, harness)
        store.save()
        _audit(f"workspace.default_profile.{harness}", workspace, "reset")
        return store.effective(workspace).to_json()

    return _store(work)


def _harness_settings(data: dict) -> HarnessSettings:
    where = "settings."
    return HarnessSettings(
        harness=b.text_arg(data, "harness", where),
        executable=b.text_arg(data, "executable", where),
        workdir=b.opt_text_arg(data, "workdir", where),
        capture_polling=_bool(data, "capture_polling", where),
        inject_permission=_bool(data, "inject_permission", where),
        default_model=b.opt_text_arg(data, "default_model", where),
        default_effort=b.opt_text_arg(data, "default_effort", where),
    )


def settings_update_harness(request: Request) -> dict:
    given = _harness_settings(b.object_arg(b.body(request), "settings"))

    def work(store: SettingsStore) -> dict:
        # The full-record endpoint keeps model and effort when the caller leaves them out.
        current = store.harness_settings(given.harness)
        settings = HarnessSettings(
            harness=given.harness,
            executable=given.executable,
            workdir=given.workdir,
            capture_polling=given.capture_polling,
            inject_permission=given.inject_permission,
            default_model=given.default_model if given.default_model is not None else current.default_model,
            default_effort=given.default_effort if given.default_effort is not None else current.default_effort,
        )
        store.set_harness_settings(settings)
        store.save()
        _audit(f"harness.{settings.harness}", "global", "update")
        return store.harness_settings(settings.harness).to_json()

    return _store(work)


# OrchestrationPatch fields in struct order: (name, how to read it, has a workspace setter).
# The global-only fields write the global value even when a workspace is given, as in Rust.
# ``link_suggestion_mode`` and ``retention_days`` are not in the patch.
_PATCH = (
    ("confirm_new_enrollment", "bool", True),
    ("confirm_broadcast", "bool", True),
    ("auto_enrollment_allowed", "bool", True),
    ("sandbox_strictness", SANDBOX_STRICTNESS, True),
    ("export_enabled", "bool", True),
    ("memory_recall_enabled", "bool", True),
    ("memory_recall_limit", "u8", True),
    ("allow_metered_quota_probes", "bool", False),
    ("quota_auto_refresh_enabled", "bool", False),
    ("a2a_enabled", "bool", False),
    ("quota_auto_refresh_interval_secs", "u32", False),
    ("scorecard_visibility", SCORECARD_VISIBILITY, False),
)


def _orchestration_patch(data: dict) -> list[tuple[str, object, bool]]:
    changes = []
    for name, kind, scoped in _PATCH:
        if kind == "bool":
            found = _opt_bool(data, name, "patch.")
        elif kind == "u8":
            found = _opt_uint(data, name, U8_MAX, "patch.")
        elif kind == "u32":
            found = _opt_uint(data, name, U32_MAX, "patch.")
        else:
            found = _opt_choice(data, name, kind, "patch.")
        if found is not None:
            changes.append((name, found, scoped))
    return changes


def settings_update_orchestration(request: Request) -> dict:
    data = b.body(request)
    workspace = b.opt_text_arg(data, "workspace")
    changes = _orchestration_patch(b.object_arg(data, "patch"))

    def work(store: SettingsStore) -> dict:
        for name, found, scoped in changes:
            if scoped and workspace is not None:
                getattr(store, f"set_workspace_{name}")(workspace, found)
            else:
                getattr(store, f"set_{name}")(found)
        if changes:
            store.save()
            for name, _, _ in changes:
                _audit(f"orchestration.{name}", workspace or "global", "update")
        return store.effective(workspace).to_json()

    return _store(work)


def settings_set_retention_days(request: Request) -> dict:
    data = b.body(request)
    workspace = b.opt_text_arg(data, "workspace")
    days = _opt_uint(data, "days", U32_MAX)
    if workspace is not None and days is None:
        raise JobError(
            "a workspace override needs a concrete retention day count; "
            "use settings_reset_field to clear it"
        )

    def work(store: SettingsStore) -> dict:
        if workspace is None:
            store.set_retention_days(days)
        else:
            store.set_workspace_retention_days(workspace, days)  # type: ignore[arg-type]
        store.save()
        _audit("orchestration.retention_days", workspace or "global", "update")
        return store.effective(workspace).to_json()

    return _store(work)


# -- standing_policy.rs -----------------------------------------------------------------


def settings_get_standing_policy(request: Request) -> dict:
    workspace = b.query_text(request, "workspace")
    orchestration = SettingsStore.open().effective(workspace).orchestration
    policy = b.with_hub(wakes.get_wake_policy)
    return standing.snapshot(
        policy["default_requires_human_gate"], policy["allow_auto_wake"], orchestration
    )


def _set_wake_flag(request: Request, field: str, audit_field: str) -> dict:
    on = _bool(b.body(request), "value")

    def change(hub) -> dict:
        policy = wakes.get_wake_policy(hub)
        policy[field] = on
        wakes.set_wake_policy(hub, policy)
        return policy

    # Read, change and write back the whole policy under the settings lock, so the two flag
    # routes never undo each other (Tauri ran these sync commands one at a time).
    with persist.SAVE_LOCK:
        policy = b.with_hub(change)
        _audit(audit_field, "global", "update")
    orchestration = SettingsStore.open().effective(None).orchestration
    return standing.snapshot(
        policy["default_requires_human_gate"], policy["allow_auto_wake"], orchestration
    )


def settings_set_confirm_wakes(request: Request) -> dict:
    return _set_wake_flag(request, "default_requires_human_gate", "orchestration.confirm_wakes")


def settings_set_allow_auto_wake(request: Request) -> dict:
    return _set_wake_flag(request, "allow_auto_wake", "orchestration.allow_auto_wake")


def settings_list_agent_budgets(_request: Request) -> list[dict]:
    return b.with_hub(standing.list_agent_budgets)


def settings_set_agent_budget(request: Request) -> dict:
    data = b.body(request)
    agent_id = b.text_arg(data, "agent_id")
    limit = b.number_arg(data, "limit_units")
    status = b.with_hub(lambda hub: budgets.set_agent_budget(hub, agent_id, limit))
    _audit("orchestration.agent_budget", agent_id, "update")
    return status


# -- harness_models.rs ------------------------------------------------------------------


def settings_get_harness_model_options(request: Request) -> dict:
    harness = _query(request, "harness")
    return harness_models.catalog(harness, bool(b.query_bool(request, "refresh")))


def settings_get_all_harness_options(request: Request) -> dict:
    return harness_models.all_catalogs(bool(b.query_bool(request, "refresh")))


def _set_global_harness(request: Request, key: str) -> dict:
    data = b.body(request)
    harness = b.text_arg(data, "harness")
    chosen = b.opt_text_arg(data, key)

    def work(store: SettingsStore) -> dict:
        getattr(store, f"set_harness_default_{key}")(harness, chosen)
        store.save()
        _audit(f"harness.{harness}.{key}", "global", "update")
        return store.effective_harness(None, harness).to_json()

    return _store(work)


def settings_set_harness_model(request: Request) -> dict:
    return _set_global_harness(request, "model")


def settings_set_harness_effort(request: Request) -> dict:
    return _set_global_harness(request, "effort")


def _set_workspace_harness(request: Request, key: str) -> dict:
    data = b.body(request)
    workspace, harness, chosen = b.text_arg(data, "workspace"), b.text_arg(data, "harness"), b.text_arg(data, key)

    def work(store: SettingsStore) -> dict:
        getattr(store, f"set_workspace_default_{key}")(workspace, harness, chosen)
        store.save()
        _audit(f"harness.{harness}.{key}", workspace, "override")
        return store.effective_harness(workspace, harness).to_json()

    return _store(work)


def _reset_workspace_harness(request: Request, key: str) -> dict:
    workspace, harness = _query(request, "workspace"), _query(request, "harness")

    def work(store: SettingsStore) -> dict:
        getattr(store, f"reset_workspace_default_{key}")(workspace, harness)
        store.save()
        _audit(f"harness.{harness}.{key}", workspace, "reset")
        return store.effective_harness(workspace, harness).to_json()

    return _store(work)


def settings_set_workspace_harness_model(request: Request) -> dict:
    return _set_workspace_harness(request, "model")


def settings_reset_workspace_harness_model(request: Request) -> dict:
    return _reset_workspace_harness(request, "model")


def settings_set_workspace_harness_effort(request: Request) -> dict:
    return _set_workspace_harness(request, "effort")


def settings_reset_workspace_harness_effort(request: Request) -> dict:
    return _reset_workspace_harness(request, "effort")


# -- the TUI's settings screens (crates/tui, formerly its direct SettingsStore calls) ----------

# The [tui] table's keys in struct order, each with its setter.
_TUI_PATCH = (
    ("prefix_chord", "set_tui_prefix_chord"),
    ("unicode_fallback", "set_tui_unicode_fallback"),
    ("bell_notification", "set_tui_bell_notification"),
    ("high_contrast", "set_tui_high_contrast"),
)


def settings_update_tui(request: Request) -> dict:
    """``PATCH /ca/settings/tui``: change the keys given, null or absent leaves one as it is.

    A key outside the four, or of the wrong type, is a 400 and nothing is saved. One audit row
    per changed key, ``tui.<key>``, with the new value as the action (as the TUI wrote them).
    """
    data = b.body(request)
    for key in data:
        if key not in dict(_TUI_PATCH):
            expected = ", ".join(f"`{name}`" for name, _ in _TUI_PATCH)
            raise JobError(f"unknown field `{key}`, expected one of {expected}")
    chord = b.opt_text(data, "prefix_chord")
    flags = {name: _opt_bool(data, name) for name, _ in _TUI_PATCH[1:]}

    def work(store: SettingsStore) -> dict:
        changed = []
        if chord is not None:
            store.set_tui_prefix_chord(chord)
            changed.append(("prefix_chord", store.snapshot.tui.prefix_chord))
        for name, setter in _TUI_PATCH[1:]:
            if flags[name] is not None:
                getattr(store, setter)(flags[name])
                changed.append((name, "true" if flags[name] else "false"))
        if changed:
            store.save()
            for name, action in changed:
                _audit(f"tui.{name}", "global", action)
        return store.effective(None).to_json()

    return _store(work)


def settings_list_backups(request: Request) -> list[str]:
    """``GET /ca/settings/backups``: the backup file names, newest first."""
    del request
    try:
        return [path.name for path in SettingsStore.open().list_backups()]
    except SettingsError as err:
        raise JobError(str(err), _STATUS[err.kind]) from None


def settings_restore_backup(request: Request) -> str:
    """``POST /ca/settings/backups/restore`` ``{name}``: put a backup in place of ``settings.toml``.

    ``name`` is a file name from the list, never a path. The current file is backed up first
    (when it loaded) and one audit row is added. Answers the name.
    """
    name = b.text(b.body(request), "name")

    def work(store: SettingsStore) -> str:
        try:
            store.backup_file(name)
        except BackupNotFound:
            raise JobError(f"not found: backup {name}", 404) from None
        store.restore_backup(name)
        _audit("settings.file", "global", f"restore:{name}")
        return name

    return _store(work)


def settings_quarantine(request: Request) -> str:
    """``POST /ca/settings/quarantine``: move a ``settings.toml`` that did not load aside and
    write the defaults. Answers the new file name (never the folder); a file that loaded is a 409."""
    del request

    def work(store: SettingsStore) -> str:
        moved = store.quarantine_invalid_and_save()
        _audit("settings.file", "global", f"quarantine:{moved.name}")
        return moved.name

    return _store(work)


# For route families outside this module (``routes/danger.py``).
run_on_store = _store
audit_setting = _audit


ROUTES: tuple[Route, ...] = (
    Route("PATCH", "/ca/settings", OVERSEER, settings_update),
    Route("POST", "/ca/settings/reset-field", OVERSEER, settings_reset_field),
    Route("PUT", "/ca/settings/default-workspace", OVERSEER, settings_set_default_workspace),
    Route("PUT", "/ca/settings/default-session", OVERSEER, settings_set_default_session),
    Route("POST", "/ca/settings/profiles", OVERSEER, settings_upsert_profile),
    Route("POST", "/ca/settings/profiles/rename", OVERSEER, settings_rename_profile),
    Route("DELETE", "/ca/settings/profiles", OVERSEER, settings_remove_profile),
    Route("PUT", "/ca/settings/workspace-default-profile", OVERSEER, settings_set_workspace_default_profile),
    Route("DELETE", "/ca/settings/workspace-default-profile", OVERSEER, settings_reset_workspace_default_profile),
    Route("PUT", "/ca/settings/harnesses", OVERSEER, settings_update_harness),
    Route("PATCH", "/ca/settings/orchestration", OVERSEER, settings_update_orchestration),
    Route("PUT", "/ca/settings/retention-days", OVERSEER, settings_set_retention_days),
    Route("GET", "/ca/settings/standing-policy", OVERSEER, settings_get_standing_policy),
    Route("PUT", "/ca/settings/standing-policy/confirm-wakes", OVERSEER, settings_set_confirm_wakes),
    Route("PUT", "/ca/settings/standing-policy/allow-auto-wake", OVERSEER, settings_set_allow_auto_wake),
    Route("GET", "/ca/settings/agent-budgets", OVERSEER, settings_list_agent_budgets),
    Route("PUT", "/ca/settings/agent-budgets", OVERSEER, settings_set_agent_budget),
    Route("GET", "/ca/settings/harness-models/options", OVERSEER, settings_get_harness_model_options),
    Route("GET", "/ca/settings/harness-models", OVERSEER, settings_get_all_harness_options),
    Route("PUT", "/ca/settings/harness-models/model", OVERSEER, settings_set_harness_model),
    Route("PUT", "/ca/settings/harness-models/effort", OVERSEER, settings_set_harness_effort),
    Route("PUT", "/ca/settings/harness-models/workspace-model", OVERSEER, settings_set_workspace_harness_model),
    Route("DELETE", "/ca/settings/harness-models/workspace-model", OVERSEER, settings_reset_workspace_harness_model),
    Route("PUT", "/ca/settings/harness-models/workspace-effort", OVERSEER, settings_set_workspace_harness_effort),
    Route("DELETE", "/ca/settings/harness-models/workspace-effort", OVERSEER, settings_reset_workspace_harness_effort),
    Route("GET", "/ca/settings/network", OVERSEER, settings_get_network),
    Route("PATCH", "/ca/settings/tui", OVERSEER, settings_update_tui),
    Route("GET", "/ca/settings/backups", OVERSEER, settings_list_backups),
    Route("POST", "/ca/settings/backups/restore", OVERSEER, settings_restore_backup),
    Route("POST", "/ca/settings/quarantine", OVERSEER, settings_quarantine),
)
