"""The settings setters and ``save``: the write half of ``SettingsStore``.

Ported from ``crates/hub/src/settings/store/{general,workspace,persistence}.rs``. As in
Rust, each setter checks, changes the model and at once writes the changed part into the
layout document (that order decides where a new table lands); nothing reaches the disk
until ``save``. Values are kept as given wherever Rust keeps them (a profile or harness
record is validated, not trimmed).

``SettingsStore`` (``store.py``) mixes this in; it supplies ``path``, ``load``,
``snapshot``, ``workspaces``, ``profiles``, ``harnesses``, ``layout`` and the ``check_*``
refusals.
"""

from __future__ import annotations

import dataclasses
import os
from datetime import datetime, timezone
from pathlib import Path

from src.agents.settings import harness_ids, persist
from src.agents.settings.model import (
    HarnessSettings,
    OrchestrationOverride,
    ProviderProfile,
    SettingsError,
    WorkspaceOverride,
)
from src.agents.settings.text import trim
from src.agents.settings.validation import (
    normalize_workspace,
    validate_harness,
    validate_profile,
    validate_provider,
)

# SettingsField (model.rs), snake_case as serde reads it, to what a workspace reset clears.
SETTINGS_FIELDS = (
    "backup_retention",
    "default_workspace",
    "default_session",
    "confirm_new_enrollment",
    "confirm_broadcast",
    "auto_enrollment_allowed",
    "sandbox_strictness",
    "retention_days",
    "export_enabled",
    "link_suggestion_mode",
    "memory_recall_enabled",
    "memory_recall_limit",
    "scorecard_visibility",
)
# The Tauri audit name of each field (``settings_field_name`` in commands/settings.rs).
SETTINGS_FIELD_NAMES = {
    "backup_retention": "storage.backup_retention",
    "default_workspace": "general.default_workspace",
    "default_session": "general.default_session",
    **{
        name: f"orchestration.{name}"
        for name in SETTINGS_FIELDS
        if name not in ("backup_retention", "default_workspace", "default_session")
    },
}
_OVERRIDE_FIELDS = {f.name for f in dataclasses.fields(OrchestrationOverride)}


class BackupNotFound(SettingsError):
    """The named backup is not a readable file in ``settings-backups/``."""


def _sorted(mapping: dict) -> dict:
    return dict(sorted(mapping.items()))


class SettingsWrites:
    # -- global ------------------------------------------------------------------------

    def _layout(self):
        if self.layout is None:  # type: ignore[attr-defined]
            raise SettingsError(
                f"cannot keep the layout of settings.toml: {self.layout_error}",  # type: ignore[attr-defined]
                SettingsError.CONFLICT,
            )
        return self.layout  # type: ignore[attr-defined]

    def _write_snapshot(self) -> None:
        if self.layout is not None:  # type: ignore[attr-defined]
            persist.write_snapshot_fields(self.layout, self.snapshot)  # type: ignore[attr-defined]

    def _write_workspaces(self) -> None:
        if self.layout is not None:  # type: ignore[attr-defined]
            persist.write_workspace_fields(self.layout, self.workspaces)  # type: ignore[attr-defined]

    def _write_profiles(self) -> None:
        if self.layout is not None:  # type: ignore[attr-defined]
            persist.write_profile_fields(self.layout, self.profiles)  # type: ignore[attr-defined]

    def _write_harnesses(self) -> None:
        if self.layout is not None:  # type: ignore[attr-defined]
            persist.write_harness_fields(self.layout, self.harnesses)  # type: ignore[attr-defined]

    def _set_snapshot(self, validate: bool, **changes: object) -> None:
        nxt = dataclasses.replace(self.snapshot, **changes)  # type: ignore[attr-defined]
        if validate:
            nxt.validate()
        self.snapshot = nxt
        self._write_snapshot()

    def _set_policy(self, validate: bool, **changes: object) -> None:
        policy = dataclasses.replace(self.snapshot.orchestration, **changes)  # type: ignore[attr-defined]
        if validate:
            policy.validate()
        self.snapshot = dataclasses.replace(self.snapshot, orchestration=policy)  # type: ignore[attr-defined]
        self._write_snapshot()

    def set_backup_retention(self, retention: int) -> None:
        self._set_snapshot(True, backup_retention=retention)

    def set_default_workspace(self, workspace: str | None) -> None:
        self._set_snapshot(True, default_workspace=workspace)

    def set_default_session(self, session: str | None) -> None:
        self._set_snapshot(True, default_session=session)

    def set_network_host(self, key: str, host: str) -> None:
        """``network.control_host`` / ``network.a2a_host`` (CA control's own keys)."""
        from src.agents.settings.model import NETWORK_HOST_KEYS
        from src.agents.settings.validation import validate_host

        if key not in NETWORK_HOST_KEYS:
            raise SettingsError(f"unknown network key {key}")
        self._set_snapshot(False, **{key: validate_host(host, key)})

    def set_embedding_provider(self, provider: str) -> None:
        self._set_snapshot(False, embedding_provider=provider)

    def set_confirm_new_enrollment(self, on: bool) -> None:
        self._set_policy(False, confirm_new_enrollment=on)

    def set_confirm_broadcast(self, on: bool) -> None:
        self._set_policy(False, confirm_broadcast=on)

    def set_auto_enrollment_allowed(self, on: bool) -> None:
        self._set_policy(False, auto_enrollment_allowed=on)

    def set_sandbox_strictness(self, strictness: str) -> None:
        self._set_policy(False, sandbox_strictness=strictness)

    def set_retention_days(self, days: int | None) -> None:
        self._set_policy(True, retention_days=days)

    def set_export_enabled(self, on: bool) -> None:
        self._set_policy(False, export_enabled=on)

    def set_memory_recall_enabled(self, on: bool) -> None:
        self._set_policy(False, memory_recall_enabled=on)

    def set_allow_metered_quota_probes(self, on: bool) -> None:
        self._set_policy(False, allow_metered_quota_probes=on)

    def set_a2a_enabled(self, on: bool) -> None:
        self._set_policy(False, a2a_enabled=on)

    def set_quota_auto_refresh_enabled(self, on: bool) -> None:
        self._set_policy(False, quota_auto_refresh_enabled=on)

    def set_quota_auto_refresh_interval_secs(self, secs: int) -> None:
        self._set_policy(True, quota_auto_refresh_interval_secs=secs)

    def set_scorecard_visibility(self, visibility: str) -> None:
        self._set_policy(False, scorecard_visibility=visibility)

    def set_memory_recall_limit(self, limit: int) -> None:
        self._set_policy(True, memory_recall_limit=limit)

    def _set_tui(self, **changes: object) -> None:
        tui = dataclasses.replace(self.snapshot.tui, **changes)  # type: ignore[attr-defined]
        self.snapshot = dataclasses.replace(self.snapshot, tui=tui)  # type: ignore[attr-defined]
        self._write_snapshot()

    def set_tui_prefix_chord(self, chord: str) -> None:
        trimmed = trim(chord).lower()
        if not trimmed:
            raise SettingsError("prefix_chord must not be empty")
        self._set_tui(prefix_chord=trimmed)

    def set_tui_unicode_fallback(self, on: bool) -> None:
        self._set_tui(unicode_fallback=on)

    def set_tui_bell_notification(self, on: bool) -> None:
        self._set_tui(bell_notification=on)

    def set_tui_high_contrast(self, on: bool) -> None:
        self._set_tui(high_contrast=on)

    # -- workspace overrides -------------------------------------------------------------

    def _override(self, workspace: str) -> WorkspaceOverride:
        """``self.workspaces.get(&workspace).cloned().unwrap_or_default()``."""
        over = self.workspaces.get(workspace)  # type: ignore[attr-defined]
        if over is None:
            return WorkspaceOverride()
        return dataclasses.replace(
            over,
            default_profiles=dict(over.default_profiles),
            default_models=dict(over.default_models),
            default_efforts=dict(over.default_efforts),
        )

    def _put_override(self, workspace: str, over: WorkspaceOverride) -> None:
        self.workspaces[workspace] = over  # type: ignore[attr-defined]
        self.workspaces = _sorted(self.workspaces)  # type: ignore[attr-defined]
        self._write_workspaces()

    def _set_workspace(self, workspace: str, validate: bool, **changes: object) -> None:
        workspace = normalize_workspace(workspace)
        over = self._override(workspace)
        policy = {k: v for k, v in changes.items() if k in _OVERRIDE_FIELDS}
        plain = {k: v for k, v in changes.items() if k not in _OVERRIDE_FIELDS}
        if policy:
            plain["orchestration"] = dataclasses.replace(over.orchestration, **policy)
        over = dataclasses.replace(over, **plain)
        if validate:
            over.validate()
        self._put_override(workspace, over)

    def set_workspace_backup_retention(self, workspace: str, retention: int) -> None:
        self._set_workspace(workspace, True, backup_retention=retention)

    def set_workspace_default_session(self, workspace: str, session: str | None) -> None:
        self._set_workspace(workspace, True, default_session=session)

    def set_workspace_confirm_new_enrollment(self, workspace: str, on: bool) -> None:
        self._set_workspace(workspace, False, confirm_new_enrollment=on)

    def set_workspace_confirm_broadcast(self, workspace: str, on: bool) -> None:
        self._set_workspace(workspace, False, confirm_broadcast=on)

    def set_workspace_auto_enrollment_allowed(self, workspace: str, on: bool) -> None:
        self._set_workspace(workspace, False, auto_enrollment_allowed=on)

    def set_workspace_sandbox_strictness(self, workspace: str, strictness: str) -> None:
        self._set_workspace(workspace, False, sandbox_strictness=strictness)

    def set_workspace_retention_days(self, workspace: str, days: int) -> None:
        self._set_workspace(workspace, True, retention_days=days)

    def set_workspace_export_enabled(self, workspace: str, on: bool) -> None:
        self._set_workspace(workspace, False, export_enabled=on)

    def set_workspace_memory_recall_enabled(self, workspace: str, on: bool) -> None:
        self._set_workspace(workspace, False, memory_recall_enabled=on)

    def set_workspace_memory_recall_limit(self, workspace: str, limit: int) -> None:
        self._set_workspace(workspace, True, memory_recall_limit=limit)

    def set_workspace_kimi_mode(self, workspace: str, mode: str | None) -> None:
        workspace = normalize_workspace(workspace)
        if mode is not None:
            try:
                mode = harness_ids.parse_kimi_mode(mode)
            except ValueError as err:
                raise SettingsError(str(err)) from None
        over = dataclasses.replace(self._override(workspace), kimi_mode=mode)
        over.validate()
        if over.is_empty():
            self.workspaces.pop(workspace, None)  # type: ignore[attr-defined]
            self._write_workspaces()
        else:
            self._put_override(workspace, over)

    def reset_workspace_field(self, workspace: str, name: str) -> None:
        """Clear one override field; drop the entry once nothing is overridden."""
        workspace = normalize_workspace(workspace)
        if workspace not in self.workspaces:  # type: ignore[attr-defined]
            return
        over = self._override(workspace)
        if name in ("backup_retention", "default_session"):
            over = dataclasses.replace(over, **{name: None})
        elif name in _OVERRIDE_FIELDS:
            over = dataclasses.replace(
                over, orchestration=dataclasses.replace(over.orchestration, **{name: None})
            )
        elif name not in SETTINGS_FIELDS:
            raise ValueError(f"unknown settings field {name}")
        self._finish_reset(workspace, over)

    def _finish_reset(self, workspace: str, over: WorkspaceOverride) -> None:
        if over.is_empty():
            self.workspaces.pop(workspace, None)  # type: ignore[attr-defined]
        else:
            self.workspaces[workspace] = over  # type: ignore[attr-defined]
        self._write_workspaces()

    def reset_workspace_overrides(self, workspace: str) -> None:
        """Clear every override of ``workspace`` in one change: each policy field, the backup
        retention, the default session and the per-harness profile, model and effort maps.

        This is the TUI's old "reset workspace overrides" (11 ``reset_workspace_field`` calls
        and the three per-harness resets). It keeps ``kimi_mode``, which that reset never
        touched, and for a workspace with no override does nothing.
        """
        workspace = normalize_workspace(workspace)
        over = self.workspaces.get(workspace)  # type: ignore[attr-defined]
        if over is not None:
            self._finish_reset(workspace, WorkspaceOverride(kimi_mode=over.kimi_mode))

    # -- profiles ------------------------------------------------------------------------

    def upsert_profile(self, profile: ProviderProfile) -> None:
        validate_profile(profile)
        self.profiles[profile.name] = profile  # type: ignore[attr-defined]
        self.profiles = _sorted(self.profiles)  # type: ignore[attr-defined]
        self._write_profiles()

    def rename_profile(self, old: str, new: str) -> None:
        new = self.check_rename_profile(old, new)  # type: ignore[attr-defined]
        if old == new:
            return
        profile = self.profiles.pop(old)  # type: ignore[attr-defined]
        self.profiles[new] = dataclasses.replace(profile, name=new)  # type: ignore[attr-defined]
        self.profiles = _sorted(self.profiles)  # type: ignore[attr-defined]
        for path, over in list(self.workspaces.items()):  # type: ignore[attr-defined]
            if old in over.default_profiles.values():
                chosen = {h: (new if p == old else p) for h, p in over.default_profiles.items()}
                self.workspaces[path] = dataclasses.replace(over, default_profiles=chosen)  # type: ignore[attr-defined]
        self._write_profiles()
        self._write_workspaces()

    def remove_profile(self, name: str) -> ProviderProfile:
        """Remove the profile record only; a keychain secret is never deleted here."""
        profile = self.check_remove_profile(name)  # type: ignore[attr-defined]
        del self.profiles[name]  # type: ignore[attr-defined]
        for path, over in list(self.workspaces.items()):  # type: ignore[attr-defined]
            kept = {h: p for h, p in over.default_profiles.items() if p != name}
            if kept != over.default_profiles:
                self.workspaces[path] = dataclasses.replace(over, default_profiles=kept)  # type: ignore[attr-defined]
        self._write_profiles()
        self._write_workspaces()
        return profile

    def set_workspace_default_profile(self, workspace: str, harness: str, profile: str) -> None:
        workspace, harness, profile = self.check_workspace_default_profile(  # type: ignore[attr-defined]
            workspace, harness, profile
        )
        over = self._override(workspace)
        over.default_profiles[harness] = profile
        over = dataclasses.replace(over, default_profiles=_sorted(over.default_profiles))
        self._put_override(workspace, over)

    def _reset_map(self, workspace: str, harness: str, attr: str) -> None:
        workspace = normalize_workspace(workspace)
        harness = validate_provider(harness)
        if workspace not in self.workspaces:  # type: ignore[attr-defined]
            return
        over = self._override(workspace)
        getattr(over, attr).pop(harness, None)
        self._finish_reset(workspace, over)

    def reset_workspace_default_profile(self, workspace: str, harness: str) -> None:
        self._reset_map(workspace, harness, "default_profiles")

    # -- harnesses -----------------------------------------------------------------------

    def set_harness_settings(self, settings: HarnessSettings) -> None:
        validate_harness(settings)
        self.harnesses[settings.harness] = settings  # type: ignore[attr-defined]
        self.harnesses = _sorted(self.harnesses)  # type: ignore[attr-defined]
        self._write_harnesses()

    def _set_harness_default(self, harness: str, chosen: str | None, attr: str) -> None:
        settings = self.harness_settings(validate_provider(harness))  # type: ignore[attr-defined]
        if chosen is not None:
            chosen = trim(chosen) or None
        self.set_harness_settings(dataclasses.replace(settings, **{attr: chosen}))

    def set_harness_default_model(self, harness: str, model: str | None) -> None:
        self._set_harness_default(harness, model, "default_model")

    def set_harness_default_effort(self, harness: str, effort: str | None) -> None:
        self._set_harness_default(harness, effort, "default_effort")

    def _set_workspace_map(self, workspace: str, harness: str, chosen: str, attr: str, what: str) -> None:
        workspace, harness, chosen = self.check_workspace_default_value(  # type: ignore[attr-defined]
            workspace, harness, chosen, what
        )
        over = self._override(workspace)
        getattr(over, attr)[harness] = chosen
        over = dataclasses.replace(over, **{attr: _sorted(getattr(over, attr))})
        self._put_override(workspace, over)

    def set_workspace_default_model(self, workspace: str, harness: str, model: str) -> None:
        self._set_workspace_map(workspace, harness, model, "default_models", "model")

    def reset_workspace_default_model(self, workspace: str, harness: str) -> None:
        self._reset_map(workspace, harness, "default_models")

    def set_workspace_default_effort(self, workspace: str, harness: str, effort: str) -> None:
        self._set_workspace_map(workspace, harness, effort, "default_efforts", "effort")

    def reset_workspace_default_effort(self, workspace: str, harness: str) -> None:
        self._reset_map(workspace, harness, "default_efforts")

    # -- saving --------------------------------------------------------------------------

    @property
    def home(self) -> Path:
        return self.path.parent  # type: ignore[attr-defined]

    def save(self) -> None:
        """Atomic save. Refuses to overwrite a file that did not load, so it can be inspected."""
        load = self.load  # type: ignore[attr-defined]
        if load.status in ("invalid", "unreadable"):
            raise SettingsError(
                f"refusing to overwrite unusable settings at {self.path}: {load.reason}",  # type: ignore[attr-defined]
                SettingsError.CONFLICT,
            )
        with persist.SAVE_LOCK:
            self._write_atomically(backup=True)

    def backup_file(self, name: str) -> Path:
        """The backup called ``name`` in ``settings-backups/``: a plain file name that
        ``list_backups`` would list, not a link that leaves the folder."""
        plain = (
            isinstance(name, str)
            and name.startswith("settings-")
            and name.endswith(".toml")
            and not any(ch in name for ch in "/\\\0")
        )
        if not plain:
            raise SettingsError("backup name must be a plain settings-*.toml file name")
        folder = os.path.realpath(self.home / persist.BACKUP_DIR)
        found = os.path.realpath(Path(folder) / name)
        if os.path.dirname(found) != folder:
            raise SettingsError("backup path must be inside the settings-backups directory")
        if not os.path.isfile(found):
            raise BackupNotFound(f"cannot read backup {name}: no such file")
        return Path(found)

    def restore_backup(self, name: str) -> None:
        """Replace ``settings.toml`` with the backup ``name`` (``restore_backup``, store/persistence.rs).

        Unlike Rust, which wrote the file without a backup, a file that loaded is copied to
        ``settings-backups/`` first, so a restore can be undone. A file that did not load is
        replaced as Rust did.
        """
        from src.agents.settings.store import INVALID, LOADED, SettingsStore

        source = self.backup_file(name)
        backup = SettingsStore.open(source)
        if backup.load.status != LOADED:
            reason = backup.load.reason or backup.load.status
            if backup.load.status == INVALID:
                raise SettingsError(reason.removeprefix("invalid settings: "))
            raise SettingsError(f"cannot read backup {name}: {reason}")
        backup.snapshot.validate()
        if backup.layout is None:
            raise SettingsError(
                f"cannot keep the layout of the backup: {backup.layout_error}", SettingsError.CONFLICT
            )
        self.snapshot = backup.snapshot  # type: ignore[attr-defined]
        self.workspaces = backup.workspaces  # type: ignore[attr-defined]
        self.profiles = backup.profiles  # type: ignore[attr-defined]
        self.harnesses = backup.harnesses  # type: ignore[attr-defined]
        self.document = backup.document  # type: ignore[attr-defined]
        self.layout = backup.layout  # type: ignore[attr-defined]
        self.layout_error = None  # type: ignore[attr-defined]
        with persist.SAVE_LOCK:
            self._write_atomically(backup=True)

    def quarantine_invalid_and_save(self) -> Path:
        """Move a file that did not load aside and write the defaults
        (``quarantine_invalid_and_save``, store/persistence.rs).

        The file becomes ``settings.toml.invalid.<YYYYMMDDTHHMMSSZ>`` beside it; a store whose
        file loaded refuses with a conflict. Answers the path of the moved file.
        """
        from src.agents.settings.store import INVALID, MISSING, UNREADABLE, LoadStatus

        if self.load.status not in (INVALID, UNREADABLE):  # type: ignore[attr-defined]
            raise SettingsError("quarantine is only for unusable settings files", SettingsError.CONFLICT)
        with persist.SAVE_LOCK:
            path: Path = self.path  # type: ignore[attr-defined]
            if path.exists():
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                moved = self.home / f"settings.toml.invalid.{stamp}"
                try:
                    os.rename(path, moved)
                except OSError as err:
                    raise persist.io_error(err) from None
            else:
                moved = path
            self.load = LoadStatus(MISSING)  # type: ignore[attr-defined]
            self._write_atomically(backup=False)
            return moved

    def list_backups(self) -> list[Path]:
        try:
            return persist.list_backups(self.home)
        except OSError as err:
            raise persist.io_error(err) from None

    def _write_atomically(self, backup: bool) -> None:
        from src.agents.settings.store import LOADED, LoadStatus

        self.snapshot.validate()  # type: ignore[attr-defined]
        for path, over in sorted(self.workspaces.items()):  # type: ignore[attr-defined]
            try:
                over.validate()
            except SettingsError as err:
                raise SettingsError(f"workspace {path}: {err}") from None
        for name in sorted(self.profiles):  # type: ignore[attr-defined]
            validate_profile(self.profiles[name])  # type: ignore[attr-defined]
        for harness in sorted(self.harnesses):  # type: ignore[attr-defined]
            validate_harness(self.harnesses[harness])  # type: ignore[attr-defined]
        layout = self._layout()
        persist.write_snapshot_fields(layout, self.snapshot)  # type: ignore[attr-defined]
        persist.write_workspace_fields(layout, self.workspaces)  # type: ignore[attr-defined]
        persist.write_profile_fields(layout, self.profiles)  # type: ignore[attr-defined]
        persist.write_harness_fields(layout, self.harnesses)  # type: ignore[attr-defined]
        text = layout.to_string()
        path: Path = self.path  # type: ignore[attr-defined]
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            if backup and path.exists() and self.load.status == LOADED:  # type: ignore[attr-defined]
                persist.backup_current(self.home, path)
            persist.write_file(self.home, path, text)
        except OSError as err:
            raise persist.io_error(err) from None
        self.load = LoadStatus(LOADED)
        try:
            persist.prune_backups(self.home, self.snapshot.backup_retention)  # type: ignore[attr-defined]
        except OSError as err:
            raise persist.io_error(err) from None
