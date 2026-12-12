"""Sync against ``fixtures/golden/sync/`` (recorder: ``crates/hub/src/golden_rec/sync.rs``).

The stored bundle is decrypted (Rust ciphertext, Python worker); fresh uploads are compared by
structure, never by ciphertext bytes, because every object has a fresh nonce.
"""

from __future__ import annotations

import json
from pathlib import Path

from golden_support import Normalizer, fixture_path, fixture_text, load_fixture, to_fixture_text
from test_sync_support import (
    DEVICE_A, DEVICE_CREATED, LEFT_OUT, TEST_KEY, UPLOADED, SyncCase, content, field_order,
    home_files, layout_of, relabel, relabel_value, sha256_hex, tree, write,
)

from src.agents.store import audit, open_hub
from src.agents.store.clock import parse_rfc3339, rfc3339
from src.agents.sync import ops, snapshot, tombstone, trust
from src.agents.sync.crypto import decrypt_object
from src.agents.sync.drive import FsDrive
from src.agents.sync.errors import SyncError
from src.agents.sync.key import CloudSyncKey
from src.agents.sync.merge import reconcile
from src.agents.sync.types import (
    SyncConfig, device_prefix, manifests_prefix, remote_folder_name, replica_prefix, struct_bytes,
)

AREA = "sync"
DAY_NS = 86_400 * 1_000_000_000


def snapshot_file_name(relative: str) -> str:
    return f"snapshot_obj_{relative.replace('/', '__')}.cas1"


def seed_device(home: Path) -> None:
    write(home, "sync/device.json", struct_bytes({"id": DEVICE_A, "created_at": DEVICE_CREATED}))


def seed_hub(home: Path) -> CloudSyncKey:
    key = CloudSyncKey.import_bytes(home, TEST_KEY)
    seed_device(home)
    open_hub(home).close()
    for relative, data in UPLOADED + LEFT_OUT:
        write(home, relative, data)
    return key


def read_replica(drive: FsDrive, key: CloudSyncKey) -> dict:
    """``{manifest_id, manifest_cipher, manifest_plain, manifest, objects: {path: (id, sealed, plain)}}``."""
    found = None
    for item in drive.list(replica_prefix()):
        sealed = drive.get(item.blob_id)
        try:
            kind, plain = decrypt_object(key, sealed)
        except SyncError:
            continue
        if kind == "manifest":
            assert found is None, "one manifest per replica"
            found = (item.blob_id, sealed, plain)
    assert found is not None, "replica manifest"
    manifest = json.loads(found[2])
    objects = {}
    for entry in manifest["entries"]:
        sealed = drive.get(entry["blob_id"])
        objects[entry["relative_path"]] = (entry["blob_id"], sealed, decrypt_object(key, sealed)[1])
    return {"manifest_id": found[0], "manifest_cipher": found[1], "manifest_plain": found[2],
            "manifest": manifest, "objects": dict(sorted(objects.items()))}


def blob_labels(replica: dict) -> dict[str, str]:
    labels = {replica["manifest_id"]: "<blob:manifest>"}
    for relative, (blob_id, _, _) in replica["objects"].items():
        labels[blob_id] = f"<blob:{relative}>"
    return labels


def header_json(sealed: bytes, plain: bytes) -> dict:
    return {"magic": sealed[:4].decode("utf-8", errors="replace"), "version": sealed[4],
            "kind_byte": sealed[5], "nonce_len": 12, "header_len": 18,
            "aad_hex_is_first_6_bytes": sealed[:6].hex(), "ciphertext_len": len(sealed),
            "plaintext_len": len(plain), "overhead": len(sealed) - len(plain)}


class BundleTest(SyncCase):
    """The stored Rust replica decrypts in Python, and its index rebuilds byte for byte."""

    def test_rust_bundle_decrypts_and_index_rebuilds(self) -> None:
        key_bytes = fixture_path(AREA, "snapshot_key.bin").read_bytes()
        self.assertEqual(key_bytes, TEST_KEY)
        key = CloudSyncKey(key_bytes)
        manifest_cipher = fixture_path(AREA, "snapshot_obj_manifest.cas1").read_bytes()
        kind, manifest_plain = decrypt_object(key, manifest_cipher)
        self.assertEqual(kind, "manifest")
        self.assertEqual(manifest_plain, fixture_path(AREA, "snapshot_manifest_plain.json").read_bytes())
        manifest = snapshot.parse_manifest(manifest_plain)
        self.assertEqual((manifest["device_id"], manifest["format_version"]), (DEVICE_A, 1))
        # The manifest plaintext is exactly what Python would write for it.
        self.assertEqual(snapshot.manifest_bytes(manifest["device_id"], 3, manifest["entries"]), manifest_plain)

        index = {sha256_hex(manifest_cipher): {"file": "snapshot_obj_manifest.cas1", "kind": "manifest"}}
        expected = dict(UPLOADED)
        for entry in manifest["entries"]:
            name = snapshot_file_name(entry["relative_path"])
            sealed = fixture_path(AREA, name).read_bytes()
            self.assertEqual(sha256_hex(sealed), entry["blob_id"])
            kind, plain = decrypt_object(key, sealed)
            self.assertEqual((kind, sha256_hex(plain), len(plain)),
                             (entry["kind"], entry["content_hash"], entry["size"]))
            if entry["relative_path"] == "hub.db":
                self.assertTrue(plain.startswith(b"SQLite format 3\x00"))
            else:
                self.assertEqual(plain, expected[entry["relative_path"]])
            index[entry["blob_id"]] = {"file": name, "relative_path": entry["relative_path"]}
        self.assertEqual({e["relative_path"] for e in manifest["entries"]}, {*expected, "hub.db"})
        self.assertEqual(to_fixture_text(index), fixture_text(AREA, "snapshot_index.json"))

    def test_tampered_rust_object_fails_closed(self) -> None:
        key = CloudSyncKey(TEST_KEY)
        sealed = bytearray(fixture_path(AREA, "snapshot_obj_notes__today.txt.cas1").read_bytes())
        sealed[-1] ^= 1
        with self.assertRaises(SyncError) as caught:
            decrypt_object(key, bytes(sealed))
        self.assertEqual(str(caught.exception), "sync object decryption failed")
        with self.assertRaises(SyncError) as caught:
            decrypt_object(CloudSyncKey(bytes(32)), fixture_path(AREA, "snapshot_obj_manifest.cas1").read_bytes())
        self.assertEqual(str(caught.exception), "sync object decryption failed")


class SnapshotImportTest(SyncCase):
    """``snapshot_import.json``: a second device restores the stored Rust replica."""

    def test_download_of_stored_bundle(self) -> None:
        home = self.root / "b"
        key = CloudSyncKey.import_bytes(home, TEST_KEY)
        trust.register(home, DEVICE_A)
        drive = FsDrive(self.root / "remote")
        index = load_fixture(AREA, "snapshot_index.json")
        for blob_id, row in index.items():
            drive.put_if_unmodified(replica_prefix(), blob_id, fixture_path(AREA, row["file"]).read_bytes(), None)
        result = snapshot.download_home(home, key, drive, SyncConfig.v1_defaults())
        labels = {blob_id: f"<blob:{row.get('relative_path', 'manifest')}>" for blob_id, row in index.items()}
        for relative, want in UPLOADED:
            self.assertEqual((home / "sync/staging/restore" / relative).read_bytes(), want)
        n = Normalizer.new()
        n.add_path(str(self.root), "<tmp>")
        value = relabel_value({"download_result": result.to_json(), "home_after": home_files(home, labels)}, labels)
        self.assertEqual(to_fixture_text(n.normalize(value)), fixture_text(AREA, "snapshot_import.json"))


class SnapshotStructureTest(SyncCase):
    """``snapshot_structure.json`` and ``drive_layout.json`` from fresh Python uploads."""

    def test_snapshot_structure(self) -> None:
        home = self.root / "home"
        key = seed_hub(home)
        drive = FsDrive(self.root / "remote")
        result = snapshot.upload_home(home, key, drive, SyncConfig.v1_defaults(), 3)
        replica = read_replica(drive, key)
        labels = blob_labels(replica)
        objects = {"<blob:manifest>": header_json(replica["manifest_cipher"], replica["manifest_plain"])}
        for relative, (blob_id, sealed, plain) in replica["objects"].items():
            header = header_json(sealed, plain)
            header["blob_id_is_sha256_of_ciphertext"] = sha256_hex(sealed) == blob_id
            if relative == "hub.db":
                header["ciphertext_len"] = "<volatile>"
                header["plaintext_len"] = "<volatile>"
                header["plaintext_prefix"] = plain[:16].decode("utf-8", errors="replace")
            objects[f"<blob:{relative}>"] = header
        manifest = relabel_value(replica["manifest"], labels)
        for entry in manifest["entries"]:
            if entry["relative_path"] == "hub.db":
                entry["content_hash"] = "<volatile>"
                entry["size"] = "<volatile>"
        text = replica["manifest_plain"].decode()
        value = {
            "seed": {
                "uploaded": {rel: content(data) for rel, data in UPLOADED},
                "left_out": {rel: content(data) for rel, data in LEFT_OUT},
                "hub_db": "real empty HubStore::open database (volatile bytes)",
                "key": "keys/cloud-sync.key = bytes 0x00..0x1f (synthetic)",
                "device_id": DEVICE_A,
                "schema": 3,
            },
            "upload_result": result.to_json(),
            "objects": objects,
            "manifest": manifest,
            "manifest_json_field_order": field_order(text, replica["manifest"]),
            "manifest_json_is_compact": b"\n" not in replica["manifest_plain"],
            "left_out": [rel for rel, _ in LEFT_OUT if rel not in replica["objects"]],
            "object_kind_bytes": {"blob": 0, "manifest": 1, "snapshot": 2},
        }
        self.assertEqual(to_fixture_text(value), fixture_text(AREA, "snapshot_structure.json"))

    def test_drive_layout(self) -> None:
        home, remote = self.root / "home", self.root / "remote"
        key = seed_hub(home)
        config = SyncConfig.v1_defaults()
        drive = FsDrive(remote)
        snapshot.upload_home(home, key, drive, config, 3)
        labels = blob_labels(read_replica(drive, key))
        remote_after_upload = layout_of(remote, labels)
        home_after_upload = home_files(home, labels)

        write(home, "journals/claude.md", b"# claude\nedited\n")
        snapshot.upload_home(home, key, drive, config, 3)
        for blob_id, label in blob_labels(read_replica(drive, key)).items():
            labels.setdefault(blob_id, label.replace("<blob:", "<blob:v2:"))
        remote_after_second = layout_of(remote, labels)

        quota_home, quota_remote = self.root / "quota", self.root / "quota-remote"
        qkey = CloudSyncKey.import_bytes(quota_home, TEST_KEY)
        seed_device(quota_home)
        for relative, data in UPLOADED:
            write(quota_home, relative, data)
        ops.write_limits(quota_home, {"max_objects": 1, "max_bytes": ops.DEFAULT_MAX_BYTES,
                                      "max_concurrent": ops.DEFAULT_MAX_CONCURRENT})
        qdrive = FsDrive(quota_remote)
        quota_result = snapshot.upload_home(quota_home, qkey, qdrive, config, 3)
        qlabels = {}
        for item in qdrive.list(replica_prefix()):
            plain = decrypt_object(qkey, qdrive.get(item.blob_id))[1]
            relative = next(rel for rel, data in UPLOADED if data == plain)
            qlabels[item.blob_id] = f"<blob:{relative}>"

        prefixes = {device: {"remote_folder_name": remote_folder_name(device), "device_prefix": device_prefix(device)}
                    for device in (DEVICE_A, "00000000-0000-4000-8000-000000000000")}
        n = Normalizer.new()
        n.add_path(str(self.root), "<tmp>")
        # Normalised in the recorder's source order: the <ts:N> numbering depends on it.
        value = {"prefixes": {"replica": replica_prefix(), "manifests": manifests_prefix(), "devices": prefixes}}
        value["remote_after_upload"] = n.normalize(remote_after_upload)
        value["home_after_upload"] = n.normalize(home_after_upload)
        value["remote_after_edit_and_second_upload"] = n.normalize(remote_after_second)
        value["quota_stop"] = n.normalize({"result": quota_result.to_json(),
                                           "remote": layout_of(quota_remote, qlabels),
                                           "home": home_files(quota_home, qlabels)})
        self.assertEqual(to_fixture_text(value), fixture_text(AREA, "drive_layout.json"))


def local_after(local: Path, test: SyncCase) -> tuple[dict, dict]:
    live: dict = {}
    conflicts: dict = {}
    for relative, data in tree(local).items():
        if relative.startswith("sync/conflicts/"):
            slug, name = relative[len("sync/conflicts/"):].split("/", 1)
            if name == "created_at.txt":
                parse_rfc3339(data.decode().strip())
                value = "<rfc3339 now>"
            else:
                value = content(data)
            conflicts.setdefault(slug, {})[name] = value
        else:
            live[relative] = content(data)
    return live, conflicts


class MergeCasesTest(SyncCase):
    """``merge_cases.json``: every three-way rule. No encryption, so no worker."""

    needs_worker = False

    def test_every_case(self) -> None:
        recorded = load_fixture(AREA, "merge_cases.json")
        cases = []
        for case in recorded["cases"]:
            with self.subTest(case=case["name"]):
                root = self.root / case["name"]
                sides = {}
                for side in ("base", "local", "remote"):
                    sides[side] = root / side
                    sides[side].mkdir(parents=True)
                    for relative, text in case[side].items():
                        write(sides[side], relative, text.encode("utf-8"))
                result = reconcile(sides["local"], sides["base"], sides["remote"])
                live, conflicts = local_after(sides["local"], self)
                cases.append({**{k: case[k] for k in ("name", "note", "base", "local", "remote")},
                              "result": result.to_json(), "local_after": live, "conflicts": conflicts})
        value = {"call": recorded["call"], "conflict_reasons": recorded["conflict_reasons"], "cases": cases}
        self.assertEqual(to_fixture_text(value), fixture_text(AREA, "merge_cases.json"))


def stone_json(slug: str, created: str) -> bytes:
    """The recorder's tombstone, ``expires_at`` in the creation offset (chrono ``to_rfc3339``)."""
    expires = parse_rfc3339(created) + 30 * DAY_NS
    offset = created[19:] if created[19:] not in ("Z", "z") else "+00:00"
    sign = 1 if offset[0] == "+" else -1
    shift = sign * (int(offset[1:3]) * 3600 + int(offset[4:6]) * 60) * 1_000_000_000
    expires_text = rfc3339(expires + shift).removesuffix("+00:00") + offset
    return struct_bytes({"slug": slug, "path": slug.replace("__", "/"), "created_at": created,
                         "expires_at": expires_text, "content_hash": "aa", "policy": "confirm-only"})


def audit_rows(hub) -> list[dict]:
    return [{"root_path": row["root_path"], "path": row["path"], "operation": row["operation"],
             "process_json": json.loads(row["process_json"]), "content_hash": row["content_hash"],
             "status": row["status"]} for row in audit.list_audit_events(hub.conn)]


def err_text(call) -> str:
    try:
        call()
    except SyncError as error:
        return str(error)
    raise AssertionError("expected a SyncError")


def stage(home: Path, slug: str, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        write(home, f"sync/conflicts/{slug}/{name}", data)


class TombstoneRulesTest(SyncCase):
    """``tombstone_rules.json``: confirm-only delete, expiry and purge."""

    needs_worker = False

    def setUp(self) -> None:
        super().setUp()
        self.recorded = load_fixture(AREA, "tombstone_rules.json")

    def test_confirm_delete(self) -> None:
        out = {}
        home = self.root / "home"
        with open_hub(home) as hub:
            write(home, "markdown/gone.md", b"G")
            base, remote = self.root / "base", self.root / "remote"
            write(base, "markdown/gone.md", b"G")
            remote.mkdir()
            first = reconcile(home, base, remote)
            stone = tombstone.confirm_delete(hub, "markdown__gone.md")
            raw = (home / "sync/tombstones/markdown__gone.md.json").read_text()
            created, expires = parse_rfc3339(stone["created_at"]), parse_rfc3339(stone["expires_at"])
            second = reconcile(home, base, remote)
            stone_value = {**stone, "created_at": "<rfc3339 now>", "expires_at": "<created_at + 30 days>"}
            out["reconcile_then_confirm"] = {
                "first_reconcile": first.to_json(),
                "tombstone": stone_value,
                "content_hash_is_sha256_of_live": stone["content_hash"] == sha256_hex(b"G"),
                "expires_minus_created_seconds": (expires - created) // 1_000_000_000,
                "created_at_offset_is_utc_plus_00_00": stone["created_at"].endswith("+00:00"),
                "tombstone_file": "sync/tombstones/markdown__gone.md.json",
                "tombstone_json_field_order": field_order(raw, json.loads(raw)),
                "tombstone_json_is_compact": "\n" not in raw,
                "live_exists_after": (home / "markdown/gone.md").exists(),
                "conflict_dir_kept": (home / "sync/conflicts/markdown__gone.md/local").is_file(),
                "lock_released": not (home / "sync/lock").exists(),
                "second_reconcile_after_confirm": second.to_json(),
                "list_tombstones_slugs": [row["slug"] for row in tombstone.list_tombstones(home)],
                "audit": audit_rows(hub),
            }

            write(remote, "markdown/gone.md", b"G2")
            readd_with_base = reconcile(home, base, remote)
            live_with_base, conflicts_with_base = local_after(home, self)
            empty_base = self.root / "empty-base"
            empty_base.mkdir()
            readd_without_base = reconcile(home, empty_base, remote)
            live_without_base, _ = local_after(home, self)
            out["remote_readd_after_tombstone"] = {
                "with_base": {"result": readd_with_base.to_json(),
                              "live_gone_md": live_with_base.get("markdown/gone.md"),
                              "conflict": conflicts_with_base.get("markdown__gone.md")},
                "without_base": {"result": readd_without_base.to_json(),
                                 "live_gone_md": live_without_base.get("markdown/gone.md")},
                "tombstone_still_listed": any(row["slug"] == "markdown__gone.md"
                                              for row in tombstone.list_tombstones(home)),
            }

            stage(home, "notes__f.txt", {"reason.txt": b"same-path-edit", "local": b"F"})
            fallback = tombstone.confirm_delete(hub, "notes__f.txt")
            out["fallback_remote_missing_local_present"] = {
                "path": fallback["path"],
                "content_hash_is_sha256_of_conflict_local": fallback["content_hash"] == sha256_hex(b"F"),
                "note": "no path.txt: path is slug with __ -> /",
            }
            stage(home, "notes__empty.txt", {"reason.txt": b"delete-confirm\n", "path.txt": b"notes/empty.txt"})
            empty = tombstone.confirm_delete(hub, "notes__empty.txt")
            out["no_local_no_live"] = {"content_hash": empty["content_hash"], "reason_is_trimmed": True}

            stage(home, "notes__both.txt", {"reason.txt": b"same-path-edit", "local": b"L", "remote": b"R"})
            stage(home, "hub.db", {"reason.txt": b"delete-confirm", "path.txt": b"hub.db", "local": b"snap"})
            out["refusals"] = {
                name: err_text(lambda slug=slug: tombstone.confirm_delete(hub, slug))
                for name, slug in (("not_delete_confirm", "notes__both.txt"), ("hub_db", "hub.db"),
                                   ("missing_conflict", "notes__nope.txt"), ("slug_dotdot", ".."),
                                   ("slug_with_slash", "a/b"), ("slug_empty", ""))
            }
            out["audit_after_all"] = audit_rows(hub)
            self.assertEqual(audit.verify_audit_chain(hub.conn), len(out["audit_after_all"]))
        self.assertEqual(to_fixture_text(out), to_fixture_text(self.recorded["confirm_delete"]))

    def test_stone_json_matches_recorded_files(self) -> None:
        files = self.recorded["expiry"]["tombstone_files"]
        for name, created in (("t__exact", "2026-01-01T00:00:00+00:00"), ("t__plus1s", "2026-01-01T00:00:01+00:00"),
                              ("t__minus1s", "2025-12-31T23:59:59+00:00"), ("t__offset", "2026-01-01T02:00:00+02:00")):
            self.assertEqual(stone_json(name, created).decode(), files[f"{name}.json"])

    def test_expiry(self) -> None:
        recorded = self.recorded["expiry"]
        home = self.root / "home"
        stones = home / "sync/tombstones"
        for name, text in recorded["tombstone_files"].items():
            write(stones, name, text.encode("utf-8"))
        conflicts = home / "sync/conflicts"
        for name, text in recorded["conflict_files"].items():
            write(conflicts, name, text.encode("utf-8"))
        now = parse_rfc3339(recorded["now"])
        second = 1_000_000_000
        value = {
            "retention_days": tombstone.DEFAULT_RETENTION_DAYS,
            "rule": recorded["rule"],
            "now": recorded["now"],
            "tombstone_files": {k: content(v) for k, v in tree(stones).items()},
            "conflict_files": {k: content(v) for k, v in tree(conflicts).items()},
            "list_tombstones": tombstone.list_tombstones(home),
            "candidates_at_now": tombstone.expired_cleanup_candidates(home, now),
            "candidates_at_now_minus_1s": tombstone.expired_cleanup_candidates(home, now - second),
            "candidates_at_now_plus_1s": tombstone.expired_cleanup_candidates(home, now + second),
            "listing_deletes_nothing": (stones / "t__exact.json").is_file(),
        }
        self.assertEqual(to_fixture_text(value), to_fixture_text(recorded))

    def test_purge(self) -> None:
        home = self.root / "home"
        old, fresh = "2020-01-01T00:00:00+00:00", "2200-01-01T00:00:00+00:00"
        with open_hub(home) as hub:
            for slug, created in (("markdown__old.md", old), ("markdown__old2.md", old),
                                  ("markdown__old3.md", old), ("markdown__fresh.md", fresh)):
                write(home / "sync/tombstones", f"{slug}.json", stone_json(slug, created))
            stage(home, "markdown__old.md", {"created_at.txt": old.encode()})
            stage(home, "notes__oldc.txt", {"created_at.txt": old.encode()})
            stage(home, "notes__freshc.txt", {"created_at.txt": fresh.encode()})

            def state() -> dict:
                files = [k for k in tree(home / "sync") if k.startswith(("tombstones/", "conflicts/"))]
                return {"files": files, "audit": audit_rows(hub)}

            def report(slugs: list[str], confirm_all: bool) -> dict:
                try:
                    return {"ok": tombstone.purge_expired(hub, slugs, confirm_all)["purged"]}
                except SyncError as error:
                    return {"err": str(error)}

            steps = [{"call": "initial", "state": state()}]
            for call, slugs, confirm_all in (
                ("no slugs, confirm_all=false", [], False),
                ("non-expired slug", ["markdown__fresh.md"], False),
                ("unknown slug", ["markdown__nope.md"], False),
                ("invalid slug", [".."], False),
                ("expired slug with tombstone and conflict", ["markdown__old.md"], False),
                ("explicit slug plus confirm_all=true purges only the slug", ["markdown__old2.md"], True),
                ("confirm_all=true, no slugs", [], True),
                ("confirm_all=true again: nothing expired", [], True),
            ):
                result = report(slugs, confirm_all)
                steps.append({"call": call, "slugs": slugs, "confirm_all_expired": confirm_all,
                              "result": result, "state": state()})
            self.assertFalse((home / "sync/lock").exists())
        value = {"note": self.recorded["purge"]["note"], "steps": steps}
        self.assertEqual(to_fixture_text(value), to_fixture_text(self.recorded["purge"]))
