"""The settings model: constants, the error, and the shapes Rust serialises.

Ported from ``crates/hub/src/settings/{model,model_harness,orchestration,tui}.rs``.
Field names and order match the serde structs, so ``to_json()`` gives the JSON the
Tauri commands returned. Rust enums are kept as their snake_case strings.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

CURRENT_SETTINGS_SCHEMA = 1
DEFAULT_BACKUP_RETENTION = 3
MIN_BACKUP_RETENTION = 1
MAX_BACKUP_RETENTION = 20
DEFAULT_MEMORY_RECALL_LIMIT = 5
MAX_MEMORY_RECALL_LIMIT = 20
DEFAULT_QUOTA_AUTO_REFRESH_SECS = 300
MIN_QUOTA_AUTO_REFRESH_SECS = 30
MAX_QUOTA_AUTO_REFRESH_SECS = 3600

EMBEDDING_PROVIDERS = ("local", "openai")
SANDBOX_STRICTNESS = ("strict", "standard", "permissive")
LINK_SUGGESTION_MODES = ("off", "suggest", "auto")
SCORECARD_VISIBILITY = ("owner_only", "agents_own_card", "all_agents")
SECRET_SOURCES = ("keychain", "env_var", "provider_login")

# ``[network]`` in settings.toml: the hosts control and the A2A listener bind (plan D5). These
# keys are CA control's own (Rust neither reads nor writes them), so they stay out of the Tauri
# shapes; ``GET /ca/settings/network`` answers them. Unset means loopback.
DEFAULT_HOST = "127.0.0.1"
NETWORK_HOST_KEYS = ("control_host", "a2a_host")

# FieldStatus
INHERITED = "inherited"
OVERRIDE = "override"


class SettingsError(Exception):
    """``SettingsError``: ``str()`` gives Rust's ``Display`` text."""

    INVALID = "invalid"
    CONFLICT = "conflict"
    IO = "io"

    def __init__(self, message: str, kind: str = INVALID) -> None:
        super().__init__(message)
        self.message = message
        self.kind = kind

    def __str__(self) -> str:
        if self.kind == self.INVALID:
            return f"invalid settings: {self.message}"
        if self.kind == self.IO:
            return f"io: {self.message}"
        return self.message


def _json(obj: object) -> dict:
    return dataclasses.asdict(obj)  # type: ignore[arg-type]


@dataclass(frozen=True)
class TuiSettings:
    prefix_chord: str = "ctrl+b"
    unicode_fallback: bool = False
    bell_notification: bool = True
    high_contrast: bool = True


@dataclass(frozen=True)
class OrchestrationPolicy:
    confirm_new_enrollment: bool = True
    confirm_broadcast: bool = True
    auto_enrollment_allowed: bool = True
    sandbox_strictness: str = "standard"
    retention_days: int | None = None
    export_enabled: bool = True
    link_suggestion_mode: str = "off"
    memory_recall_enabled: bool = True
    memory_recall_limit: int = DEFAULT_MEMORY_RECALL_LIMIT
    allow_metered_quota_probes: bool = True
    a2a_enabled: bool = False
    quota_auto_refresh_enabled: bool = False
    quota_auto_refresh_interval_secs: int = DEFAULT_QUOTA_AUTO_REFRESH_SECS
    scorecard_visibility: str = "owner_only"

    def validate(self) -> None:
        if self.retention_days == 0:
            raise SettingsError("orchestration.retention_days must be greater than 0 when set")
        if not 1 <= self.memory_recall_limit <= MAX_MEMORY_RECALL_LIMIT:
            raise SettingsError(
                f"orchestration.memory_recall_limit must be within 1..={MAX_MEMORY_RECALL_LIMIT}"
            )
        if (
            not MIN_QUOTA_AUTO_REFRESH_SECS
            <= self.quota_auto_refresh_interval_secs
            <= MAX_QUOTA_AUTO_REFRESH_SECS
        ):
            raise SettingsError(
                "orchestration.quota_auto_refresh_interval_secs must be within "
                f"{MIN_QUOTA_AUTO_REFRESH_SECS}..={MAX_QUOTA_AUTO_REFRESH_SECS}"
            )


@dataclass(frozen=True)
class OrchestrationOverride:
    confirm_new_enrollment: bool | None = None
    confirm_broadcast: bool | None = None
    auto_enrollment_allowed: bool | None = None
    sandbox_strictness: str | None = None
    retention_days: int | None = None
    export_enabled: bool | None = None
    link_suggestion_mode: str | None = None
    memory_recall_enabled: bool | None = None
    memory_recall_limit: int | None = None

    def is_empty(self) -> bool:
        return all(getattr(self, f.name) is None for f in dataclasses.fields(self))

    def validate(self) -> None:
        if self.retention_days == 0:
            raise SettingsError("orchestration.retention_days must be greater than 0 when set")
        limit = self.memory_recall_limit
        if limit is not None and not 1 <= limit <= MAX_MEMORY_RECALL_LIMIT:
            raise SettingsError(
                f"orchestration.memory_recall_limit must be within 1..={MAX_MEMORY_RECALL_LIMIT}"
            )


@dataclass(frozen=True)
class SettingsSnapshot:
    """The validated global fields (``SettingsSnapshot``)."""

    schema_version: int = CURRENT_SETTINGS_SCHEMA
    backup_retention: int = DEFAULT_BACKUP_RETENTION
    default_workspace: str | None = None
    default_session: str | None = None
    embedding_provider: str = "local"
    orchestration: OrchestrationPolicy = field(default_factory=OrchestrationPolicy)
    tui: TuiSettings = field(default_factory=TuiSettings)
    # ``network.control_host`` / ``network.a2a_host``: an IP address, or None for the default.
    control_host: str | None = None
    a2a_host: str | None = None

    def host(self, key: str) -> str:
        """The effective ``network.<key>``: the saved address, else ``DEFAULT_HOST``."""
        found = getattr(self, key)
        return DEFAULT_HOST if found is None else found

    def validate(self) -> None:
        if self.schema_version != CURRENT_SETTINGS_SCHEMA:
            raise SettingsError(
                f"unsupported schema_version {self.schema_version} "
                f"(expected {CURRENT_SETTINGS_SCHEMA})"
            )
        _check_backup_retention(self.backup_retention)
        self.orchestration.validate()


def _check_backup_retention(retention: int) -> None:
    if not MIN_BACKUP_RETENTION <= retention <= MAX_BACKUP_RETENTION:
        raise SettingsError(
            f"storage.backup_retention {retention} is outside "
            f"{MIN_BACKUP_RETENTION}..={MAX_BACKUP_RETENTION}"
        )


@dataclass(frozen=True)
class WorkspaceOverride:
    """Per-workspace overrides; ``None`` or an empty map means inherited."""

    backup_retention: int | None = None
    default_session: str | None = None
    default_profiles: dict[str, str] = field(default_factory=dict)  # harness id -> profile
    default_models: dict[str, str] = field(default_factory=dict)
    default_efforts: dict[str, str] = field(default_factory=dict)
    orchestration: OrchestrationOverride = field(default_factory=OrchestrationOverride)
    kimi_mode: str | None = None

    def is_empty(self) -> bool:
        return (
            self.backup_retention is None
            and self.default_session is None
            and not self.default_profiles
            and not self.default_models
            and not self.default_efforts
            and self.orchestration.is_empty()
            and self.kimi_mode is None
        )

    def validate(self) -> None:
        if self.backup_retention is not None:
            _check_backup_retention(self.backup_retention)
        self.orchestration.validate()

    def to_json(self) -> dict:
        return _json(self)


@dataclass(frozen=True)
class SecretReference:
    """Where a profile's credential lives. ``ref`` is the keychain id or env-var name."""

    kind: str  # one of SECRET_SOURCES
    ref: str | None = None

    def badge(self) -> str:
        if self.kind == "keychain":
            return "Stored in System Keychain"
        if self.kind == "env_var":
            return f"Env Var ${self.ref}"
        return "Existing provider login"

    def to_json(self) -> dict:
        """Serde's internally tagged shape: ``{"kind": "keychain", "id": ...}``."""
        if self.kind == "keychain":
            return {"kind": "keychain", "id": self.ref}
        if self.kind == "env_var":
            return {"kind": "env_var", "name": self.ref}
        return {"kind": "provider_login"}


@dataclass(frozen=True)
class ProfileSnapshot:
    """A profile as clients see it: never a secret value."""

    name: str
    provider: str
    model: str | None
    base_url: str | None
    secret_source: str
    secret_badge: str

    def to_json(self) -> dict:
        return _json(self)


@dataclass(frozen=True)
class ProviderProfile:
    name: str
    provider: str
    model: str | None
    base_url: str | None
    secret: SecretReference

    def snapshot(self) -> ProfileSnapshot:
        return ProfileSnapshot(
            name=self.name,
            provider=self.provider,
            model=self.model,
            base_url=self.base_url,
            secret_source=self.secret.kind,
            secret_badge=self.secret.badge(),
        )

    def to_json(self) -> dict:
        return {
            "name": self.name,
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "secret": self.secret.to_json(),
        }


@dataclass(frozen=True)
class HarnessSettings:
    """Global per-harness process settings (``[harness.<id>]``)."""

    harness: str
    executable: str
    workdir: str | None = None
    capture_polling: bool = True
    inject_permission: bool = True
    default_model: str | None = None
    default_effort: str | None = None

    def to_json(self) -> dict:
        return _json(self)


@dataclass(frozen=True)
class EffectiveHarnessSettings:
    harness: str
    executable: str
    workdir: str | None
    capture_polling: bool
    inject_permission: bool
    default_profile: str | None
    default_profile_status: str
    default_profile_badge: str | None
    selected_model: str | None
    selected_model_status: str
    selected_effort: str | None
    selected_effort_status: str
    selected_kimi_mode: str | None
    selected_kimi_mode_status: str

    def to_json(self) -> dict:
        return _json(self)


@dataclass(frozen=True)
class EffectiveOrchestrationPolicy:
    confirm_new_enrollment: bool
    confirm_new_enrollment_status: str
    confirm_broadcast: bool
    confirm_broadcast_status: str
    auto_enrollment_allowed: bool
    auto_enrollment_allowed_status: str
    sandbox_strictness: str
    sandbox_strictness_status: str
    retention_days: int | None
    retention_days_status: str
    export_enabled: bool
    export_enabled_status: str
    link_suggestion_mode: str
    link_suggestion_mode_status: str
    memory_recall_enabled: bool
    memory_recall_enabled_status: str
    memory_recall_limit: int
    memory_recall_limit_status: str
    # Global-only: no workspace override, so no status.
    allow_metered_quota_probes: bool
    a2a_enabled: bool
    quota_auto_refresh_enabled: bool
    quota_auto_refresh_interval_secs: int
    scorecard_visibility: str

    def to_json(self) -> dict:
        return _json(self)


@dataclass(frozen=True)
class EffectiveSettings:
    """Global defaults merged with one workspace's override (``EffectiveSettings``)."""

    schema_version: int
    workspace: str | None
    backup_retention: int
    backup_retention_status: str
    default_workspace: str | None
    default_workspace_status: str
    default_session: str | None
    default_session_status: str
    profiles: list[ProfileSnapshot]
    harnesses: list[EffectiveHarnessSettings]
    orchestration: EffectiveOrchestrationPolicy
    tui: TuiSettings

    def to_json(self) -> dict:
        return _json(self)
