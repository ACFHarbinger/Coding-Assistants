"""Read ``settings.toml``: load status, the effective model, profiles and harnesses.

Ported from the read side of ``crates/hub/src/settings/store`` (``SettingsStore::open``,
``effective``, ``list_profiles``, ``harness_settings``, ``effective_harness``) and
``profiles.rs`` (``effective_harnesses``). Loading never writes. The setters and ``save``
are in ``writes.py`` (``SettingsWrites``).

The ``check_*`` methods are the refusals of Rust's setters without the mutation; the
setters call them first, so the errors are Rust's.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from src.agents import paths
from src.agents.settings import toml_layout, toml_read
from src.agents.settings.document import (
    ParsedSettings,
    default_harness_settings,
    parse_document,
)
from src.agents.settings.model import (
    INHERITED,
    OVERRIDE,
    EffectiveHarnessSettings,
    EffectiveOrchestrationPolicy,
    EffectiveSettings,
    HarnessSettings,
    OrchestrationOverride,
    OrchestrationPolicy,
    ProfileSnapshot,
    ProviderProfile,
    SettingsError,
    SettingsSnapshot,
    WorkspaceOverride,
)
from src.agents.settings.persist import default_document, io_reason
from src.agents.settings.text import trim
from src.agents.settings.toml_edit import DocumentMut
from src.agents.settings.validation import (
    normalize_workspace,
    validate_profile_name,
    validate_provider,
)
from src.agents.settings.writes import SettingsWrites

MISSING = "missing"
LOADED = "loaded"
INVALID = "invalid"
UNREADABLE = "unreadable"


@dataclass(frozen=True)
class LoadStatus:
    """How the file was read. ``to_json`` is the Tauri ``SettingsLoadStatusDto`` (no path)."""

    status: str
    reason: str | None = None

    def to_json(self) -> dict:
        if self.reason is None:
            return {"status": self.status}
        return {"status": self.status, "reason": self.reason}


_io_reason = io_reason  # Rust's ``io::Error`` text, e.g. ``Is a directory (os error 21)``


@dataclass
class SettingsStore(SettingsWrites):
    path: Path
    load: LoadStatus
    snapshot: SettingsSnapshot = field(default_factory=SettingsSnapshot)
    workspaces: dict[str, WorkspaceOverride] = field(default_factory=dict)
    profiles: dict[str, ProviderProfile] = field(default_factory=dict)
    harnesses: dict[str, HarnessSettings] = field(default_factory=dict)
    # The whole parsed file, unknown keys included, for the write lane. Empty unless loaded.
    # Inline values are toml_read.InlineTable / InlineArray, so a writer can keep their shape.
    document: dict = field(default_factory=dict)
    # The same file as toml_edit holds it (comments, spacing, order), which the setters
    # edit and ``save`` prints. ``default_document()`` unless loaded. ``None`` only if the
    # layout parser could not follow a file toml_read accepted (``layout_error`` says why);
    # then ``save`` refuses rather than lose what it could not read.
    layout: DocumentMut | None = field(default_factory=default_document)
    layout_error: str | None = None

    @classmethod
    def open(cls, path: Path | str | None = None) -> SettingsStore:
        """Read ``path`` (default ``paths.settings_toml()``). Never raises for a bad file:
        a missing, unreadable or invalid file gives the defaults and says why in ``load``."""
        path = Path(path) if path is not None else paths.settings_toml()
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return cls(path, LoadStatus(MISSING))
        except OSError as err:
            return cls(path, LoadStatus(UNREADABLE, _io_reason(err)))
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return cls(path, LoadStatus(UNREADABLE, "stream did not contain valid UTF-8"))
        try:
            document = toml_read.loads(text)
        except toml_read.TomlSyntaxError as err:
            return cls(path, LoadStatus(INVALID, str(SettingsError(str(err)))))
        try:
            parsed: ParsedSettings = parse_document(document)
        except SettingsError as err:
            return cls(path, LoadStatus(INVALID, str(err)))
        try:
            layout, layout_error = toml_layout.parse(text), None
        except toml_layout.LayoutError as err:
            layout, layout_error = None, str(err)
        return cls(
            path,
            LoadStatus(LOADED),
            parsed.snapshot,
            parsed.workspaces,
            parsed.profiles,
            parsed.harnesses,
            document,
            layout,
            layout_error,
        )

    # -- reads -------------------------------------------------------------------------

    def workspace_override(self, workspace: str) -> WorkspaceOverride | None:
        return self.workspaces.get(workspace)

    def effective(self, workspace: str | None = None) -> EffectiveSettings:
        """Global settings merged with ``workspace``'s override, if it has one.

        The workspace is matched exactly as given (no trimming, no symlink resolution).
        """
        over = self.workspaces.get(workspace) if workspace is not None else None
        snap = self.snapshot
        if over is not None and over.backup_retention is not None:
            backup_retention, backup_status = over.backup_retention, OVERRIDE
        else:
            backup_retention, backup_status = snap.backup_retention, INHERITED
        if over is not None and over.default_session is not None:
            default_session, session_status = over.default_session, OVERRIDE
        else:
            default_session, session_status = snap.default_session, INHERITED
        return EffectiveSettings(
            schema_version=snap.schema_version,
            workspace=workspace,
            backup_retention=backup_retention,
            backup_retention_status=backup_status,
            default_workspace=snap.default_workspace,
            default_workspace_status=INHERITED,
            default_session=default_session,
            default_session_status=session_status,
            profiles=self.list_profiles(),
            harnesses=effective_harnesses(self.harnesses, self.profiles, over),
            orchestration=effective_orchestration(
                snap.orchestration, over.orchestration if over is not None else None
            ),
            tui=snap.tui,
        )

    def list_profiles(self) -> list[ProfileSnapshot]:
        return [profile.snapshot() for profile in self.profiles.values()]

    def profile(self, name: str) -> ProviderProfile | None:
        return self.profiles.get(name)

    def harness_settings(self, harness: str) -> HarnessSettings:
        """Stored settings for ``harness`` (any alias), else its defaults."""
        harness = validate_provider(harness)
        stored = self.harnesses.get(harness)
        return stored if stored is not None else default_harness_settings(harness)

    def effective_harness(self, workspace: str | None, harness: str) -> EffectiveHarnessSettings:
        harness = validate_provider(harness)
        over = self.workspaces.get(workspace) if workspace is not None else None
        for entry in effective_harnesses(self.harnesses, self.profiles, over):
            if entry.harness == harness:
                return entry
        return _effective_row(default_harness_settings(harness))

    # -- setter refusals, without the mutation -------------------------------------------

    def check_workspace_default_profile(
        self, workspace: str, harness: str, profile: str
    ) -> tuple[str, str, str]:
        """``set_workspace_default_profile``'s checks; returns (workspace, harness, profile)."""
        workspace = normalize_workspace(workspace)
        harness = validate_provider(harness)
        profile = validate_profile_name(profile)
        stored = self.profiles.get(profile)
        if stored is None:
            raise SettingsError(f"unknown profile {profile}")
        if stored.provider != harness:
            raise SettingsError(
                f"profile {profile} is for provider {stored.provider}, not {harness}"
            )
        return workspace, harness, profile

    def check_rename_profile(self, old: str, new: str) -> str:
        """``rename_profile``'s checks; returns the new name. Same name is not an error."""
        new = validate_profile_name(new)
        if old == new:
            return new
        if new in self.profiles:
            raise SettingsError(f"profile {new} already exists", SettingsError.CONFLICT)
        if old not in self.profiles:
            raise SettingsError(f"unknown profile {old}")
        return new

    def check_remove_profile(self, name: str) -> ProviderProfile:
        profile = self.profiles.get(name)
        if profile is None:
            raise SettingsError(f"unknown profile {name}")
        return profile

    def check_workspace_default_value(
        self, workspace: str, harness: str, value: str, what: str
    ) -> tuple[str, str, str]:
        """``set_workspace_default_model`` / ``_effort`` (``what`` is ``model`` or ``effort``)."""
        workspace = normalize_workspace(workspace)
        harness = validate_provider(harness)
        value = trim(value)
        if not value:
            raise SettingsError(f"{what} must not be empty")
        return workspace, harness, value


def _status(value: object) -> str:
    return INHERITED if value is None else OVERRIDE


def _effective_row(
    settings: HarnessSettings,
    profile: str | None = None,
    badge: str | None = None,
    model: str | None = None,
    effort: str | None = None,
    kimi_mode: str | None = None,
) -> EffectiveHarnessSettings:
    """One harness row; ``profile``, ``model``, ``effort`` and ``kimi_mode`` are the
    workspace's overrides (``None`` = inherited)."""
    return EffectiveHarnessSettings(
        harness=settings.harness,
        executable=settings.executable,
        workdir=settings.workdir,
        capture_polling=settings.capture_polling,
        inject_permission=settings.inject_permission,
        default_profile=profile,
        default_profile_status=_status(profile),
        default_profile_badge=badge,
        selected_model=settings.default_model if model is None else model,
        selected_model_status=_status(model),
        selected_effort=settings.default_effort if effort is None else effort,
        selected_effort_status=_status(effort),
        selected_kimi_mode=kimi_mode,
        selected_kimi_mode_status=_status(kimi_mode),
    )


def effective_harnesses(
    harnesses: dict[str, HarnessSettings],
    profiles: dict[str, ProviderProfile],
    over: WorkspaceOverride | None,
) -> list[EffectiveHarnessSettings]:
    """One row per stored harness and per harness the workspace selects, sorted by id."""
    ids = set(harnesses)
    if over is not None:
        ids.update(over.default_profiles, over.default_models, over.default_efforts)
        if over.kimi_mode is not None:
            ids.add("kimi")  # a kimi_mode override alone still shows the kimi row
    rows = []
    for harness in sorted(ids):
        settings = harnesses.get(harness) or default_harness_settings(harness)
        profile = over.default_profiles.get(harness) if over is not None else None
        stored = profiles.get(profile) if profile is not None else None
        rows.append(
            _effective_row(
                settings,
                profile,
                stored.secret.badge() if stored is not None else None,
                over.default_models.get(harness) if over is not None else None,
                over.default_efforts.get(harness) if over is not None else None,
                over.kimi_mode if over is not None and harness == "kimi" else None,
            )
        )
    return rows


def effective_orchestration(
    policy: OrchestrationPolicy, over: OrchestrationOverride | None
) -> EffectiveOrchestrationPolicy:
    merged: dict[str, object] = {}
    for name in (
        "confirm_new_enrollment",
        "confirm_broadcast",
        "auto_enrollment_allowed",
        "sandbox_strictness",
        "retention_days",
        "export_enabled",
        "link_suggestion_mode",
        "memory_recall_enabled",
        "memory_recall_limit",
    ):
        value = getattr(over, name) if over is not None else None
        merged[name] = getattr(policy, name) if value is None else value
        merged[f"{name}_status"] = _status(value)
    return EffectiveOrchestrationPolicy(
        **merged,
        allow_metered_quota_probes=policy.allow_metered_quota_probes,
        a2a_enabled=policy.a2a_enabled,
        quota_auto_refresh_enabled=policy.quota_auto_refresh_enabled,
        quota_auto_refresh_interval_secs=policy.quota_auto_refresh_interval_secs,
        scorecard_visibility=policy.scorecard_visibility,
    )
