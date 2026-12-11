"""Encrypted snapshot upload and download (``snapshot.rs``, ``pack.rs``).

Works over any ``DriveClient``. ``upload_home`` seals every uploadable file (``PathBuf`` order),
then a manifest, all under ``replica/``, then prunes every other object there. ``download_home``
finds the one manifest, checks the device is trusted, verifies and stages every entry under
``sync/staging/restore``, and runs the three-way merge. Live ``hub.db`` is never replaced.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from src.agents.store.text import parse_i64
from src.agents.sync import merge, ops, rebase, trust
from src.agents.sync.crypto import decrypt_object, encrypt_object
from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import NOT_FOUND, SyncError, invalid, io_error
from src.agents.sync.key import CloudSyncKey
from src.agents.sync.merge import LIVE_DB_WARNING
from src.agents.sync.types import (
    CATEGORIES, OBJECT_KINDS, SyncConfig, SyncResult, blob_id_of, classify, is_u32, is_u64,
    is_unsafe_relative, may_upload, parse_blob_id, path_sort_key, replica_prefix, sha256_hex,
    struct_bytes, walk_files, write_file,
)

FORMAT_VERSION = 1
MANIFEST_POLICY_PATH = "markdown/export.md"  # the path seal_and_put checks the manifest against


def seal_and_put(drive: DriveClient, prefix: str, key: CloudSyncKey, config: SyncConfig,
                 relative: str, kind: str, plaintext: bytes) -> str:
    """Seal and put. Local-only categories are refused before anything is encrypted."""
    if not may_upload(config.policy_for(classify(relative))):
        raise invalid("category is not uploadable")
    sealed = encrypt_object(key, kind, plaintext)
    blob_id = blob_id_of(sealed)
    drive.put_if_unmodified(prefix, blob_id, sealed, None)
    return blob_id


def _skip_upload(relative: str, config: SyncConfig) -> bool:
    if not may_upload(config.policy_for(classify(relative))):
        return True
    return relative in ("hub.db-wal", "hub.db-shm")


def collect_uploadable(home: Path, config: SyncConfig) -> list[str]:
    return sorted((rel for rel in walk_files(Path(home)) if not _skip_upload(rel, config)), key=path_sort_key)


def object_kind(relative: str) -> str:
    return "snapshot" if classify(relative) == "hub_database" else "blob"


def snapshot_bytes(home: Path, relative: str) -> bytes:
    """A file's bytes; ``hub.db`` is copied to ``sync/staging/source`` first and read from there."""
    try:
        if relative == "hub.db":
            staging = home / "sync" / "staging" / "source"
            staging.mkdir(parents=True, exist_ok=True)
            copy = staging / "hub.db"
            shutil.copyfile(home / "hub.db", copy)
            return copy.read_bytes()
        return (home / relative).read_bytes()
    except OSError as error:
        raise io_error(error) from error


def write_last_verified(home: Path, schema: int, base: str) -> None:
    try:
        (home / "sync").mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise io_error(error) from error
    write_file(home / "sync" / "last-verified.json",
               struct_bytes({"schema_version": str(schema), "base": base}))


def manifest_bytes(device_id: str, schema: int, entries: list[dict]) -> bytes:
    return struct_bytes({"format_version": FORMAT_VERSION, "device_id": device_id,
                         "schema_version": str(schema), "entries": entries})


def _entry(blob_id: str, relative: str, content_hash: str, size: int, kind: str) -> dict:
    return {"blob_id": blob_id, "relative_path": relative, "category": classify(relative),
            "content_hash": content_hash, "size": size, "kind": kind}


def upload_home(home: Path, key: CloudSyncKey, drive: DriveClient, config: SyncConfig, schema: int) -> SyncResult:
    home = Path(home)
    device = trust.ensure_local_device(home)
    limits = ops.ensure_limits(home)
    resume = ops.begin_resume(home, "up")
    prefix = replica_prefix()
    entries: list[dict] = []
    keep: set[str] = set()
    put_count = 0
    for relative in collect_uploadable(home, config):
        data = snapshot_bytes(home, relative)
        kind = object_kind(relative)
        content_hash = sha256_hex(data)
        done = ops.find_done(resume, content_hash, kind)
        if done is not None:
            keep.add(done["blob_id"])
            entries.append(_entry(done["blob_id"], relative, content_hash, done["size"], done["kind"]))
            continue
        if ops.would_exceed(limits, resume, len(data)):
            ops.save_resume(home, resume)
            return SyncResult(uploaded=put_count, warnings=[ops.QUOTA_WARNING, LIVE_DB_WARNING])
        blob_id = seal_and_put(drive, prefix, key, config, relative, kind, data)
        keep.add(blob_id)
        ops.record_done(home, resume, {"content_hash": content_hash, "blob_id": blob_id,
                                       "relative_path": relative, "size": len(data), "kind": kind})
        put_count += 1
        entries.append(_entry(blob_id, relative, content_hash, len(data), kind))
    uploaded = len(entries)
    base = seal_and_put(drive, prefix, key, config, MANIFEST_POLICY_PATH, "manifest",
                        manifest_bytes(device["id"], schema, entries))
    keep.add(base)
    prune_stale(drive, keep)
    write_last_verified(home, schema, base)
    merge.remember_base(home)
    ops.clear_resume(home)
    return SyncResult(uploaded=uploaded + 1, warnings=[LIVE_DB_WARNING])


def prune_stale(drive: DriveClient, keep: set[str]) -> None:
    for item in drive.list(replica_prefix()):
        if item.blob_id in keep:
            continue
        try:
            drive.delete_if_match(item.blob_id, item.etag)
        except SyncError as error:
            if error.kind != NOT_FOUND:
                raise


def parse_manifest(plain: bytes) -> dict:
    """``Manifest`` from the decrypted JSON; anything malformed is "replica manifest is not json".

    Stricter than serde in one way: every ``blob_id`` must be 64 hex characters, because it
    becomes a file name on the drive.
    """
    def bad() -> SyncError:
        return invalid("replica manifest is not json")

    try:
        value = json.loads(plain)
    except (ValueError, RecursionError) as error:
        raise bad() from error
    if not isinstance(value, dict) or not is_u32(value.get("format_version")) \
            or not isinstance(value.get("device_id"), str) or not isinstance(value.get("entries"), list):
        raise bad()
    schema = value.get("schema_version")
    if schema is not None and not isinstance(schema, str):
        raise bad()
    entries = []
    for row in value["entries"]:
        if not isinstance(row, dict) or not isinstance(row.get("relative_path"), str) \
                or not isinstance(row.get("content_hash"), str) or not is_u64(row.get("size")) \
                or row.get("category") not in CATEGORIES or row.get("kind") not in OBJECT_KINDS \
                or not isinstance(row.get("blob_id"), str):
            raise bad()
        try:
            blob_id = parse_blob_id(row["blob_id"])
        except SyncError as error:
            raise bad() from error
        entries.append({"blob_id": blob_id, "relative_path": row["relative_path"],
                        "category": row["category"], "content_hash": row["content_hash"],
                        "size": row["size"], "kind": row["kind"]})
    return {"format_version": value["format_version"], "device_id": value["device_id"],
            "schema_version": schema, "entries": entries}


def load_manifest(key: CloudSyncKey, drive: DriveClient, listed: list[RemoteObject]) -> tuple[str, dict]:
    """The one object that decrypts as a manifest. Objects that do not decrypt are skipped."""
    found: tuple[str, dict] | None = None
    for item in listed:
        sealed = drive.get(item.blob_id)
        try:
            kind, plain = decrypt_object(key, sealed)
        except SyncError:
            continue
        if kind != "manifest":
            continue
        if found is not None:
            raise invalid("replica has multiple manifests")
        found = (item.blob_id, parse_manifest(plain))
    if found is None:
        raise invalid("replica manifest is missing")
    return found


def _staging_join(staging: Path, relative: str) -> Path:
    if is_unsafe_relative(relative):
        raise invalid("manifest path is not relative")
    return staging / relative


def _dedup(warnings: list[str]) -> list[str]:
    """``Vec::dedup``: drop consecutive repeats only."""
    out: list[str] = []
    for warning in warnings:
        if not out or out[-1] != warning:
            out.append(warning)
    return out


def download_home(home: Path, key: CloudSyncKey, drive: DriveClient, config: SyncConfig) -> SyncResult:
    home = Path(home)
    listed = drive.list(replica_prefix())
    base, manifest = load_manifest(key, drive, listed)
    if not trust.may_accept(home, manifest["device_id"]):
        raise invalid("device is not trusted")
    staging = home / "sync" / "staging" / "restore"
    try:
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise io_error(error) from error
    for entry in manifest["entries"]:
        if not may_upload(config.policy_for(entry["category"])):
            continue
        sealed = drive.get(entry["blob_id"])
        kind, plain = decrypt_object(key, sealed)
        if kind != entry["kind"] or sha256_hex(plain) != entry["content_hash"]:
            raise invalid("snapshot entry failed verification")
        dest = _staging_join(staging, entry["relative_path"])
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise io_error(error) from error
        write_file(dest, plain)
    base_dir = home / "sync" / "staging" / "base"
    result = merge.reconcile(home, base_dir, staging)
    if rebase.try_rebase_homes(home, staging) is not None:
        result.warnings.append("audit fork rebased")
    schema = parse_i64(manifest["schema_version"] if manifest["schema_version"] is not None else "0")
    if schema is None:
        raise invalid("replica schema is not an integer")
    write_last_verified(home, schema, base)
    merge.remember_base(home)
    result.warnings.append(LIVE_DB_WARNING)
    result.warnings = _dedup(result.warnings)
    return result
