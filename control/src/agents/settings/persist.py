"""Write the settings model into the layout document, and save it atomically.

Ported from ``crates/hub/src/settings/store/{document,persistence,orchestration}.rs`` and the
writers in ``settings/profiles.rs``. Each ``write_*`` does what Rust's does to the
``toml_edit`` document, step for step, because the order of those steps decides where a new
table lands and which comments survive:

- ``[storage]``, ``[memory]``, ``[general]``, ``[orchestration]`` and ``[tui]`` keep their
  place, comments and unknown keys; each value Rust sets is replaced (losing its trailing
  comment), and missing keys are added at the end of their table.
- ``[[workspace]]`` and ``[[profile]]`` are rebuilt from the model, and every
  ``[harness.<id>]`` is replaced, so comments and unknown keys inside them are dropped.

Saving writes a temp file beside the file, syncs it, renames it over the file and syncs the
directory, after copying the last good file to ``settings-backups/``.

Two differences from Rust, both because the control server runs requests on threads where
Tauri ran these sync commands one at a time: every open, change and save runs under
``SAVE_LOCK``, and each save writes its own temp file (``settings.toml.<pid>.<n>.tmp``, not
the shared ``settings.toml.tmp``), so two saves never write into one file. On POSIX a failed
rename leaves ``settings.toml`` alone; Rust's remove-then-rename fallback runs on Windows only.
"""

from __future__ import annotations

import itertools
import os
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

from src.agents.settings.model import (
    CURRENT_SETTINGS_SCHEMA,
    DEFAULT_BACKUP_RETENTION,
    NETWORK_HOST_KEYS,
    HarnessSettings,
    OrchestrationOverride,
    ProviderProfile,
    SettingsError,
    SettingsSnapshot,
    WorkspaceOverride,
)
from src.agents.settings.toml_edit import (
    ArrayOfTables,
    DocumentMut,
    InlineTable,
    Table,
    contains_key,
    entry,
    get,
    index_mut,
    iter_items,
    remove,
    set_item,
    value,
)

# Rust's shared temp name. This port never writes it; a leftover one is ignored on load.
TMP_FILE = "settings.toml.tmp"
BACKUP_DIR = "settings-backups"

# Held by every settings write (open, change, save, audit). Re-entrant, so ``save`` can take it
# again inside a command that already holds it. Other writers of settings.toml take it too.
SAVE_LOCK = threading.RLock()
_TMP_SERIAL = itertools.count()

_ORCHESTRATION_FIELDS = (
    "confirm_new_enrollment",
    "confirm_broadcast",
    "auto_enrollment_allowed",
    "sandbox_strictness",
    "export_enabled",
    "link_suggestion_mode",
    "memory_recall_enabled",
    "memory_recall_limit",
    "allow_metered_quota_probes",
    "a2a_enabled",
    "quota_auto_refresh_enabled",
    "quota_auto_refresh_interval_secs",
    "scorecard_visibility",
)
_OVERRIDE_FIELDS = (
    "confirm_new_enrollment",
    "confirm_broadcast",
    "auto_enrollment_allowed",
    "sandbox_strictness",
    "retention_days",
    "export_enabled",
    "link_suggestion_mode",
    "memory_recall_enabled",
    "memory_recall_limit",
)
_TUI_FIELDS = ("prefix_chord", "unicode_fallback", "bell_notification", "high_contrast")


def io_reason(err: OSError) -> str:
    """Rust's ``io::Error`` text, e.g. ``Permission denied (os error 13)``."""
    if err.errno is not None and err.strerror:
        return f"{err.strerror} (os error {err.errno})"
    return str(err)


def io_error(err: OSError) -> SettingsError:
    return SettingsError(io_reason(err), SettingsError.IO)


def assign(doc: DocumentMut, path: tuple[str, ...], item: object) -> None:
    """``document[path[0]][path[1]]... = item``."""
    slot = entry(doc.root, path[0])
    for name in path[1:]:
        slot = index_mut(slot, name)
    slot[1] = item


def default_document() -> DocumentMut:
    doc = DocumentMut()
    set_item(doc.root, "schema_version", value(CURRENT_SETTINGS_SCHEMA))
    storage = Table()
    set_item(storage, "backup_retention", value(DEFAULT_BACKUP_RETENTION))
    set_item(doc.root, "storage", storage)
    return doc


def _has_key(doc: DocumentMut, table: str, key: str) -> bool:
    """``document.get(table).and_then(Item::as_table).is_some_and(|t| t.contains_key(key))``."""
    found = get(doc.root, table)
    return isinstance(found, Table) and contains_key(found, key)


def _ensure_table(doc: DocumentMut, name: str) -> None:
    if not contains_key(doc.root, name):
        set_item(doc.root, name, Table())


def write_snapshot_fields(doc: DocumentMut, snapshot: SettingsSnapshot) -> None:
    set_item(doc.root, "schema_version", value(snapshot.schema_version))
    _ensure_table(doc, "storage")
    assign(doc, ("storage", "backup_retention"), value(snapshot.backup_retention))

    _ensure_table(doc, "memory")
    assign(doc, ("memory", "embedding_provider"), value(snapshot.embedding_provider))

    for key in ("default_workspace", "default_session"):
        chosen = getattr(snapshot, key)
        if chosen is not None:
            _ensure_table(doc, "general")
            assign(doc, ("general", key), value(chosen))
        elif _has_key(doc, "general", key):
            assign(doc, ("general", key), None)

    _ensure_table(doc, "orchestration")
    policy = snapshot.orchestration
    for key in _ORCHESTRATION_FIELDS:
        assign(doc, ("orchestration", key), value(getattr(policy, key)))
    if policy.retention_days is not None:
        assign(doc, ("orchestration", "retention_days"), value(policy.retention_days))
    elif _has_key(doc, "orchestration", "retention_days"):
        assign(doc, ("orchestration", "retention_days"), None)

    _ensure_table(doc, "tui")
    for key in _TUI_FIELDS:
        assign(doc, ("tui", key), value(getattr(snapshot.tui, key)))

    # CA control's own [network] keys: written only once set, never removed, so a file that
    # never set them saves exactly as Rust saves it.
    for key in NETWORK_HOST_KEYS:
        chosen = getattr(snapshot, key)
        if chosen is not None:
            _ensure_table(doc, "network")
            assign(doc, ("network", key), value(chosen))


def _inline_map(mapping: dict[str, object]) -> InlineTable:
    inline = InlineTable()
    for key in sorted(mapping):
        set_item(inline, key, value(mapping[key]))
    return inline


def _write_map(table: Table, key: str, mapping: dict[str, str]) -> None:
    """``write_default_profiles`` / ``_models`` / ``_efforts``."""
    if not mapping:
        remove(table, key)
        return
    set_item(table, key, _inline_map(mapping))


def write_orchestration_override(table: Table, over: OrchestrationOverride) -> None:
    if over.is_empty():
        remove(table, "orchestration")
        return
    inline = InlineTable()
    for key in _OVERRIDE_FIELDS:
        chosen = getattr(over, key)
        if chosen is not None:
            set_item(inline, key, value(chosen))
    set_item(table, "orchestration", inline)


def write_workspace_fields(doc: DocumentMut, workspaces: dict[str, WorkspaceOverride]) -> None:
    if not workspaces:
        remove(doc.root, "workspace")
        return
    array = ArrayOfTables()
    for path in sorted(workspaces):
        over = workspaces[path]
        table = Table()
        set_item(table, "path", value(path))
        if over.backup_retention is not None:
            set_item(table, "backup_retention", value(over.backup_retention))
        if over.default_session is not None:
            set_item(table, "default_session", value(over.default_session))
        _write_map(table, "default_profiles", over.default_profiles)
        _write_map(table, "default_models", over.default_models)
        _write_map(table, "default_efforts", over.default_efforts)
        write_orchestration_override(table, over.orchestration)
        if over.kimi_mode is not None:
            set_item(table, "kimi_mode", value(over.kimi_mode))
        array.tables.append(table)
    set_item(doc.root, "workspace", array)


def write_profile_fields(doc: DocumentMut, profiles: dict[str, ProviderProfile]) -> None:
    if not profiles:
        remove(doc.root, "profile")
        return
    array = ArrayOfTables()
    for name in sorted(profiles):
        profile = profiles[name]
        table = Table()
        set_item(table, "name", value(profile.name))
        set_item(table, "provider", value(profile.provider))
        if profile.model is not None:
            set_item(table, "model", value(profile.model))
        if profile.base_url is not None:
            set_item(table, "base_url", value(profile.base_url))
        set_item(table, "secret_source", value(profile.secret.kind))
        if profile.secret.kind in ("keychain", "env_var"):
            set_item(table, "secret_ref", value(profile.secret.ref))
        array.tables.append(table)
    set_item(doc.root, "profile", array)


def write_harness_fields(doc: DocumentMut, harnesses: dict[str, HarnessSettings]) -> None:
    if not harnesses:
        remove(doc.root, "harness")
        return
    _ensure_table(doc, "harness")
    existing = get(doc.root, "harness")
    if isinstance(existing, Table):
        for name, _ in iter_items(existing):
            remove(existing, name)
    for harness in sorted(harnesses):
        settings = harnesses[harness]
        table = Table()
        set_item(table, "executable", value(settings.executable))
        if settings.workdir is not None:
            set_item(table, "workdir", value(settings.workdir))
        set_item(table, "capture_polling", value(settings.capture_polling))
        set_item(table, "inject_permission", value(settings.inject_permission))
        if settings.default_model is not None:
            set_item(table, "default_model", value(settings.default_model))
        if settings.default_effort is not None:
            set_item(table, "default_effort", value(settings.default_effort))
        assign(doc, ("harness", settings.harness), table)


# -- files -----------------------------------------------------------------------------------


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def temp_path(home: Path) -> Path:
    """A temp name no other save (thread, process or the Rust app) is writing."""
    return home / f"settings.toml.{os.getpid()}.{next(_TMP_SERIAL)}.tmp"


def open_temp(home: Path) -> tuple[Path, int]:
    """Create a new temp file in ``home``; a stale one left by a reused pid is skipped."""
    while True:
        tmp = temp_path(home)
        try:
            return tmp, os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        except FileExistsError:
            continue


def write_file(home: Path, dest: Path, text: str) -> None:
    """Write ``text`` to a fresh temp file in ``home``, sync, then rename it over ``dest``."""
    tmp, fd = open_temp(home)
    try:
        try:
            data = text.encode("utf-8")
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)
        fsync_dir(home)
        replace_file(tmp, dest)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    fsync_dir(home)


def replace_file(tmp: Path, dest: Path) -> None:
    try:
        os.rename(tmp, dest)
    except OSError:
        if os.name != "nt":
            raise
        try:
            os.remove(dest)
        except OSError:
            pass
        os.rename(tmp, dest)


def backup_current(home: Path, current: Path) -> Path:
    """Copy ``current`` to ``settings-backups/settings-<YYYYMMDDTHHMMSS><mmm>Z.toml``."""
    folder = home / BACKUP_DIR
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    dest = folder / f"settings-{now:%Y%m%dT%H%M%S}{now.microsecond // 1000:03d}Z.toml"
    shutil.copy(current, dest)
    try:
        fd = os.open(dest, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass
    fsync_dir(folder)
    return dest


def list_backups(home: Path) -> list[Path]:
    """Backups, newest first (by name, as Rust sorts the paths)."""
    folder = home / BACKUP_DIR
    if not folder.exists():
        return []
    found = [
        path
        for path in folder.iterdir()
        if path.name.startswith("settings-") and path.name.endswith(".toml")
    ]
    found.sort(key=lambda path: os.fsencode(path))
    found.reverse()
    return found


def prune_backups(home: Path, keep: int) -> None:
    for stale in list_backups(home)[keep:]:
        try:
            os.remove(stale)
        except OSError:
            pass
