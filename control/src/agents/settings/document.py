"""Turn a parsed ``settings.toml`` into the validated model, as ``parse_document`` does.

Ported from ``crates/hub/src/settings/store/{document,orchestration}.rs`` and
``settings/profiles.rs``. The checks run in Rust's order, so the first error reported
is the one Rust reports. Each field keeps Rust's leniency: some wrong types are an
error, others fall back to the default.

The document must come from ``toml_read.loads``, which marks values written inline.
Like toml_edit's accessors, ``_table`` takes only a header, dotted or implicit table,
``_inline_table`` only ``{ ... }`` and ``_tables`` only ``[[...]]`` tables. So Rust's
answers hold for hand-written shapes too: ``storage = { ... }`` is "missing [storage]
table", ``profile = [{ ... }]`` and ``tui = { ... }`` are ignored, an inline
``[harness]`` entry "must be a table", and ``[workspace.orchestration]`` or a dotted
``orchestration.x`` in a workspace "must be an inline table".
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.settings import harness_ids
from src.agents.settings.model import (
    EMBEDDING_PROVIDERS,
    LINK_SUGGESTION_MODES,
    NETWORK_HOST_KEYS,
    SANDBOX_STRICTNESS,
    SCORECARD_VISIBILITY,
    HarnessSettings,
    OrchestrationOverride,
    OrchestrationPolicy,
    ProviderProfile,
    SecretReference,
    SettingsError,
    SettingsSnapshot,
    TuiSettings,
    WorkspaceOverride,
)
from src.agents.settings.text import rust_debug, trim
from src.agents.settings.toml_read import InlineArray, InlineTable
from src.agents.settings.validation import (
    validate_executable,
    validate_harness,
    validate_host,
    validate_profile,
    validate_profile_name,
    validate_provider,
    validate_workdir,
)

U32_MAX = 2**32 - 1
U8_MAX = 2**8 - 1


@dataclass(frozen=True)
class ParsedSettings:
    snapshot: SettingsSnapshot
    workspaces: dict[str, WorkspaceOverride]
    profiles: dict[str, ProviderProfile]
    harnesses: dict[str, HarnessSettings]


# toml_edit accessors: a value of the wrong type reads as absent.


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _int(value: object) -> int | None:
    return value if type(value) is int else None  # a TOML bool is not an integer


def _bool(value: object) -> bool | None:
    return value if type(value) is bool else None


def _table(value: object) -> dict | None:
    """``Item::as_table``: a header, dotted or implicit table, not ``{ ... }``."""
    return value if isinstance(value, dict) and not isinstance(value, InlineTable) else None


def _inline_table(value: object) -> dict | None:
    """``Item::as_inline_table``: only ``{ ... }``."""
    return value if isinstance(value, InlineTable) else None


def _tables(value: object) -> list[dict] | None:
    """``Item::as_array_of_tables``: ``[[...]]`` tables, not ``[{ ... }]``."""
    if isinstance(value, list) and not isinstance(value, InlineArray):
        return value
    return None


def _u32(value: int, key: str) -> int:
    if not 0 <= value <= U32_MAX:
        raise SettingsError(f"{key} {value} is out of range")
    return value


def _sorted(mapping: dict) -> dict:
    return dict(sorted(mapping.items()))


def parse_document(document: dict) -> ParsedSettings:
    snapshot = snapshot_from_document(document)
    snapshot.validate()
    workspaces = workspaces_from_document(document)
    for path, over in workspaces.items():
        try:
            over.validate()
        except SettingsError as err:
            raise SettingsError(f"workspace {path}: {err}") from None
    profiles = profiles_from_document(document)
    harnesses = harnesses_from_document(document)
    return ParsedSettings(snapshot, workspaces, profiles, harnesses)


def _integer_key(table: dict, key: str) -> int:
    value = _int(table.get(key))
    if value is None:
        raise SettingsError(f"missing or non-integer {key}")
    return value


def _parse_choice(raw: str | None, choices: tuple[str, ...], label: str) -> str | None:
    if raw is None:
        return None
    if raw not in choices:
        raise SettingsError(f"{label} {rust_debug(raw)} is unknown")
    return raw


def snapshot_from_document(document: dict) -> SettingsSnapshot:
    schema_version = _integer_key(document, "schema_version")
    storage = _table(document.get("storage"))
    if storage is None:
        raise SettingsError("missing [storage] table")
    backup_retention = _integer_key(storage, "backup_retention")

    general = _table(document.get("general")) or {}
    default_workspace = _str(general.get("default_workspace"))
    memory = _table(document.get("memory")) or {}
    embedding_provider = (
        _parse_choice(
            _str(memory.get("embedding_provider")), EMBEDDING_PROVIDERS, "memory.embedding_provider"
        )
        or "local"
    )
    default_session = _str(general.get("default_session"))

    orchestration_table = _table(document.get("orchestration"))
    orchestration = (
        orchestration_policy_from_table(orchestration_table)
        if orchestration_table is not None
        else OrchestrationPolicy()
    )
    tui_table = _table(document.get("tui"))
    tui = tui_settings_from_table(tui_table) if tui_table is not None else TuiSettings()
    hosts = network_hosts_from_document(document)

    return SettingsSnapshot(
        schema_version=_u32(schema_version, "schema_version"),
        backup_retention=_u32(backup_retention, "storage.backup_retention"),
        default_workspace=default_workspace,
        default_session=default_session,
        embedding_provider=embedding_provider,
        orchestration=orchestration,
        tui=tui,
        **hosts,
    )


def network_hosts_from_document(document: dict) -> dict[str, str | None]:
    """``[network]`` (CA control's own table). Read leniently: a missing, mistyped or invalid
    value reads as unset, so a file Rust loads never fails to load here because of it."""
    table = _table(document.get("network")) or {}
    out: dict[str, str | None] = {}
    for key in NETWORK_HOST_KEYS:
        try:
            out[key] = validate_host(table[key], key) if key in table else None
        except SettingsError:
            out[key] = None
    return out


def _bool_key_or(table: dict, key: str, fallback: bool) -> bool:
    if key not in table:
        return fallback
    value = _bool(table[key])
    if value is None:
        # Rust says "orchestration." for the [tui] keys too.
        raise SettingsError(f"orchestration.{key} must be a boolean")
    return value


def tui_settings_from_table(table: dict) -> TuiSettings:
    defaults = TuiSettings()
    prefix_chord = _str(table.get("prefix_chord"))
    return TuiSettings(
        prefix_chord=defaults.prefix_chord if prefix_chord is None else prefix_chord,
        unicode_fallback=_bool_key_or(table, "unicode_fallback", defaults.unicode_fallback),
        bell_notification=_bool_key_or(table, "bell_notification", defaults.bell_notification),
        high_contrast=_bool_key_or(table, "high_contrast", defaults.high_contrast),
    )


def _recall_limit(value: object) -> int:
    limit = _int(value)
    if limit is None:
        raise SettingsError("orchestration.memory_recall_limit must be an integer")
    if not 0 <= limit <= U8_MAX:
        raise SettingsError("orchestration.memory_recall_limit is out of range")
    return limit


def _retention_days(value: object) -> int:
    days = _int(value)
    if days is None:
        raise SettingsError("orchestration.retention_days must be an integer")
    return _u32(days, "orchestration.retention_days")


def orchestration_policy_from_table(table: dict) -> OrchestrationPolicy:
    d = OrchestrationPolicy()
    confirm_new_enrollment = _bool_key_or(table, "confirm_new_enrollment", d.confirm_new_enrollment)
    confirm_broadcast = _bool_key_or(table, "confirm_broadcast", d.confirm_broadcast)
    auto_enrollment_allowed = _bool_key_or(
        table, "auto_enrollment_allowed", d.auto_enrollment_allowed
    )
    export_enabled = _bool_key_or(table, "export_enabled", d.export_enabled)
    memory_recall_enabled = _bool_key_or(table, "memory_recall_enabled", d.memory_recall_enabled)
    allow_metered = _bool_key_or(table, "allow_metered_quota_probes", d.allow_metered_quota_probes)
    a2a_enabled = _bool_key_or(table, "a2a_enabled", d.a2a_enabled)
    refresh_enabled = _bool_key_or(
        table, "quota_auto_refresh_enabled", d.quota_auto_refresh_enabled
    )
    interval = d.quota_auto_refresh_interval_secs
    if "quota_auto_refresh_interval_secs" in table:
        raw = _int(table["quota_auto_refresh_interval_secs"])
        if raw is None:
            raise SettingsError("orchestration.quota_auto_refresh_interval_secs must be an integer")
        interval = _u32(raw, "orchestration.quota_auto_refresh_interval_secs")
    recall_limit = d.memory_recall_limit
    if "memory_recall_limit" in table:
        recall_limit = _recall_limit(table["memory_recall_limit"])
    sandbox = _parse_choice(
        _str(table.get("sandbox_strictness")),
        SANDBOX_STRICTNESS,
        "orchestration.sandbox_strictness",
    )
    retention_days = _retention_days(table["retention_days"]) if "retention_days" in table else None
    link_mode = _parse_choice(
        _str(table.get("link_suggestion_mode")),
        LINK_SUGGESTION_MODES,
        "orchestration.link_suggestion_mode",
    )
    scorecard = _parse_choice(
        _str(table.get("scorecard_visibility")),
        SCORECARD_VISIBILITY,
        "orchestration.scorecard_visibility",
    )
    return OrchestrationPolicy(
        confirm_new_enrollment=confirm_new_enrollment,
        confirm_broadcast=confirm_broadcast,
        auto_enrollment_allowed=auto_enrollment_allowed,
        sandbox_strictness=sandbox or d.sandbox_strictness,
        retention_days=retention_days,
        export_enabled=export_enabled,
        link_suggestion_mode=link_mode or d.link_suggestion_mode,
        memory_recall_enabled=memory_recall_enabled,
        memory_recall_limit=recall_limit,
        allow_metered_quota_probes=allow_metered,
        a2a_enabled=a2a_enabled,
        quota_auto_refresh_enabled=refresh_enabled,
        quota_auto_refresh_interval_secs=interval,
        scorecard_visibility=scorecard or d.scorecard_visibility,
    )


def orchestration_override_from_table(table: dict) -> OrchestrationOverride:
    """A workspace's ``orchestration = { ... }``. Wrong-typed booleans read as absent."""
    if "orchestration" not in table:
        return OrchestrationOverride()
    inner = _inline_table(table["orchestration"])
    if inner is None:
        raise SettingsError("orchestration override must be an inline table")
    return OrchestrationOverride(
        confirm_new_enrollment=_bool(inner.get("confirm_new_enrollment")),
        confirm_broadcast=_bool(inner.get("confirm_broadcast")),
        auto_enrollment_allowed=_bool(inner.get("auto_enrollment_allowed")),
        sandbox_strictness=_parse_choice(
            _str(inner.get("sandbox_strictness")),
            SANDBOX_STRICTNESS,
            "orchestration.sandbox_strictness",
        ),
        retention_days=_retention_days(inner["retention_days"])
        if "retention_days" in inner
        else None,
        export_enabled=_bool(inner.get("export_enabled")),
        link_suggestion_mode=_parse_choice(
            _str(inner.get("link_suggestion_mode")),
            LINK_SUGGESTION_MODES,
            "orchestration.link_suggestion_mode",
        ),
        memory_recall_enabled=_bool(inner.get("memory_recall_enabled")),
        memory_recall_limit=_recall_limit(inner["memory_recall_limit"])
        if "memory_recall_limit" in inner
        else None,
    )


def _harness_map(table: dict, key: str, what: str, check_value) -> dict[str, str]:
    """``default_profiles`` / ``default_models`` / ``default_efforts`` of one workspace."""
    if key not in table:
        return {}
    inner = _inline_table(table[key])
    if inner is None:
        raise SettingsError(f"workspace {key} must be an inline table")
    out: dict[str, str] = {}
    for harness, item in inner.items():
        value = _str(item)
        if value is None:
            raise SettingsError(f"default {what} for {harness} must be a string")
        harness_id = validate_provider(harness)  # before the value check, as in Rust
        out[harness_id] = check_value(value)
    return _sorted(out)


def workspaces_from_document(document: dict) -> dict[str, WorkspaceOverride]:
    out: dict[str, WorkspaceOverride] = {}
    for table in _tables(document.get("workspace")) or []:
        path = _str(table.get("path"))
        if path is None:
            raise SettingsError("workspace entry missing path")
        if not trim(path):
            raise SettingsError("workspace path must not be empty")
        backup_retention = None
        if "backup_retention" in table:
            raw = _int(table["backup_retention"])
            if raw is None:
                raise SettingsError(f"workspace {path} backup_retention must be an integer")
            backup_retention = _u32(raw, "workspace.backup_retention")
        default_session = _str(table.get("default_session"))
        default_profiles = _harness_map(table, "default_profiles", "profile", validate_profile_name)
        default_models = _harness_map(table, "default_models", "model", lambda v: v)
        default_efforts = _harness_map(table, "default_efforts", "effort", lambda v: v)
        try:
            orchestration = orchestration_override_from_table(table)
        except SettingsError as err:
            raise SettingsError(f"workspace {path}: {err}") from None
        kimi_mode = None
        if "kimi_mode" in table:
            raw_mode = _str(table["kimi_mode"])
            if raw_mode is None:
                raise SettingsError(f"workspace {path} kimi_mode must be a string")
            try:
                kimi_mode = harness_ids.parse_kimi_mode(raw_mode)
            except ValueError as err:
                raise SettingsError(f"workspace {path}: {err}") from None
        if path in out:
            raise SettingsError(f"duplicate workspace override for {path}")
        out[path] = WorkspaceOverride(
            backup_retention=backup_retention,
            default_session=default_session,
            default_profiles=default_profiles,
            default_models=default_models,
            default_efforts=default_efforts,
            orchestration=orchestration,
            kimi_mode=kimi_mode,
        )
    return _sorted(out)


def _secret(table: dict, name: str) -> SecretReference:
    source = _str(table.get("secret_source"))
    source = "" if source is None else source
    if source in ("keychain", "env_var"):
        ref = _str(table.get("secret_ref"))
        if ref is None:
            raise SettingsError(f"profile {name} missing secret_ref")
        return SecretReference(source, ref)
    if source == "provider_login":
        return SecretReference("provider_login")
    raise SettingsError(f"profile {name} has unknown secret_source {source}")


def profiles_from_document(document: dict) -> dict[str, ProviderProfile]:
    out: dict[str, ProviderProfile] = {}
    for table in _tables(document.get("profile")) or []:
        name = _str(table.get("name"))
        if name is None:
            raise SettingsError("profile entry missing name")
        provider = _str(table.get("provider"))
        if provider is None:
            raise SettingsError(f"profile {name} missing provider")
        secret = _secret(table, name)
        profile = ProviderProfile(
            name=validate_profile_name(name),
            provider=validate_provider(provider),
            model=_str(table.get("model")),
            base_url=_str(table.get("base_url")),
            secret=secret,
        )
        validate_profile(profile)
        if profile.name in out:
            raise SettingsError(f"duplicate profile name {name}")
        out[profile.name] = profile
    return _sorted(out)


def harnesses_from_document(document: dict) -> dict[str, HarnessSettings]:
    out: dict[str, HarnessSettings] = {}
    table = _table(document.get("harness"))
    for harness, item in (table or {}).items():
        inner = _table(item)
        if inner is None:
            raise SettingsError(f"harness.{harness} must be a table")
        executable = _str(inner.get("executable"))
        if executable is None:
            raise SettingsError(f"harness.{harness} missing executable")
        harness_id = validate_provider(harness)
        executable = validate_executable(executable)
        workdir = _str(inner.get("workdir"))
        capture_polling = _bool(inner.get("capture_polling"))
        inject_permission = _bool(inner.get("inject_permission"))
        settings = HarnessSettings(
            harness=harness_id,
            executable=executable,
            workdir=None if workdir is None else validate_workdir(workdir),
            capture_polling=True if capture_polling is None else capture_polling,
            inject_permission=True if inject_permission is None else inject_permission,
            default_model=_str(inner.get("default_model")),
            default_effort=_str(inner.get("default_effort")),
        )
        validate_harness(settings)
        out[settings.harness] = settings
    return _sorted(out)


def default_harness_settings(harness: str) -> HarnessSettings:
    """``HarnessSettings::default_for``; ``harness`` must already be a canonical id."""
    return HarnessSettings(
        harness=harness,
        executable=harness_ids.default_executable(harness),
        default_model=harness_ids.DEFAULT_MODELS.get(harness),
        default_effort=harness_ids.DEFAULT_EFFORTS.get(harness),
    )
