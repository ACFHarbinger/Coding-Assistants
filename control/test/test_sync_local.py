"""Ports of the Rust unit tests in ``crates/hub/src/sync`` (lock, key, crypto, drives, policy,
snapshot, review, rebase, ops, trust, history, plan), plus a two-home run with an audit rebase."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from test_sync_support import SyncCase, sha256_hex, write

from src.agents.store import audit, open_hub, sync_lock
from src.agents.store.hub import hub_schema_version
from src.agents.sync import history, ops, plan, rebase, review, snapshot, trust
from src.agents.sync.crypto import decrypt_object, encrypt_object
from src.agents.sync.drive import FakeDrive, FsDrive, ReplicaAdvance, ReplicaPut
from src.agents.sync.errors import SyncError, invalid, io_text, precondition
from src.agents.sync.key import CloudSyncKey, key_path
from src.agents.sync.merge import LIVE_DB_WARNING
from src.agents.sync.types import (
    SyncConfig, SyncResult, blob_id_of, classify, default_policy, device_prefix, generate_device_id,
    may_upload, parse_blob_id, parse_device_id, remote_folder_name, replica_prefix,
)

PEER = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


class LockTest(SyncCase):
    needs_worker = False

    def test_second_acquire_fails_while_pid_is_live(self) -> None:
        first = sync_lock.acquire_persisted(self.root, "up")
        self.assertEqual(first["action"], "up")
        self.assertTrue(sync_lock.is_held(self.root))
        with self.assertRaises(SyncError) as caught:
            sync_lock.acquire_persisted(self.root, "down")
        self.assertEqual(caught.exception, invalid(sync_lock.LOCKED_MESSAGE))
        sync_lock.release(self.root)
        self.assertFalse(sync_lock.is_held(self.root))

    def test_dead_pid_is_stale_and_cancel_always_clears(self) -> None:
        write(self.root, "sync/lock", b'{"pid":4294967295,"started_at":"t","action":"up"}')
        self.assertFalse(sync_lock.is_held(self.root))
        sync_lock.acquire_persisted(self.root, "sync")
        sync_lock.release(self.root)
        sync_lock.acquire_persisted(self.root, "up")
        sync_lock.release(self.root)
        self.assertFalse(sync_lock.is_held(self.root))

    def test_lock_json_is_compact_in_field_order_and_has_no_secrets(self) -> None:
        sync_lock.acquire_persisted(self.root, " preview-not-used ")
        raw = sync_lock.lock_path(self.root).read_text()
        self.assertEqual(list(json.loads(raw)), ["pid", "started_at", "action"])
        self.assertNotIn("\n", raw)
        for needle in ("token", "key", "refresh"):
            self.assertNotIn(needle, raw)
        self.assertEqual(sync_lock.read(self.root)["action"], "preview-not-used")
        sync_lock.release(self.root)
        self.assertIsNone(sync_lock.read(self.root))

    def test_read_refusals(self) -> None:
        write(self.root, "sync/lock", b"{nope")
        with self.assertRaisesRegex(SyncError, "^sync lock is not json$"):
            sync_lock.read(self.root)
        write(self.root, "sync/lock", b'{"pid":1,"started_at":"t","action":"  "}')
        with self.assertRaisesRegex(SyncError, "^sync lock is missing action$"):
            sync_lock.read(self.root)
        with self.assertRaisesRegex(SyncError, "^sync lock action is required$"):
            sync_lock.acquire_persisted(self.root, "\t")

    def test_guard_releases_on_error_and_store_writes_refuse_while_held(self) -> None:
        with open_hub(self.root) as hub:
            with self.assertRaises(RuntimeError):
                with sync_lock.SyncLockGuard(self.root, "resolve"):
                    with self.assertRaisesRegex(Exception, "hub is locked for cloud sync"):
                        audit.record_audit_event(hub, "/r", "a", "modified", '{"pid":1}')
                    raise RuntimeError("boom")
            self.assertFalse(sync_lock.is_held(self.root))


class KeyCryptoTest(SyncCase):
    def test_key_repr_is_redacted(self) -> None:
        key = CloudSyncKey.create(self.root)
        self.assertEqual(repr(key), "CloudSyncKey(***)")
        self.assertNotIn(key.expose().hex()[:2], repr(key))

    def test_create_load_roundtrip_refuses_second_create_and_is_0600(self) -> None:
        created = CloudSyncKey.create(self.root)
        self.assertEqual(CloudSyncKey.load(self.root).expose(), created.expose())
        with self.assertRaisesRegex(SyncError, "already exists"):
            CloudSyncKey.create(self.root)
        self.assertEqual(stat.S_IMODE(os.stat(key_path(self.root)).st_mode), 0o600)

    def test_import_rejects_wrong_length_and_replaces(self) -> None:
        with self.assertRaisesRegex(SyncError, "^cloud-sync.key must be 32 bytes$"):
            CloudSyncKey.import_bytes(self.root, b"\x01\x02\x03")
        CloudSyncKey.import_bytes(self.root, bytes([7]) * 32)
        CloudSyncKey.import_bytes(self.root, bytes([9]) * 32)
        self.assertEqual(CloudSyncKey.load(self.root).expose(), bytes([9]) * 32)

    def test_load_missing_key_uses_rust_io_text(self) -> None:
        with self.assertRaises(SyncError) as caught:
            CloudSyncKey.load(self.root)
        self.assertEqual(str(caught.exception),
                         "failed to read cloud-sync.key: No such file or directory (os error 2)")
        self.assertEqual(io_text(FileNotFoundError(2, "x", "/secret/path")), "No such file or directory (os error 2)")

    def test_roundtrip_and_fresh_nonce(self) -> None:
        key = CloudSyncKey(bytes([0x11]) * 32)
        a, b = encrypt_object(key, "blob", b"hello"), encrypt_object(key, "blob", b"hello")
        self.assertNotEqual(a, b)
        self.assertTrue(a.startswith(b"CAS1"))
        self.assertEqual(len(a), len(b"hello") + 34)
        self.assertEqual(decrypt_object(key, a), ("blob", b"hello"))

    def test_journal_fernet_blocks_are_opaque_bytes(self) -> None:
        key = CloudSyncKey(bytes([0x11]) * 32)
        journal = b"# claude\n<!--ENC-->gAAAAABjournalfernet\nmore\n"
        sealed = encrypt_object(key, "blob", journal)
        self.assertEqual(decrypt_object(key, sealed), ("blob", journal))
        self.assertNotIn(b"<!--ENC-->", sealed)

    def test_wrong_key_tamper_and_header_errors_fail_closed(self) -> None:
        key, other = CloudSyncKey(bytes([0x11]) * 32), CloudSyncKey(bytes([0x22]) * 32)
        sealed = bytearray(encrypt_object(key, "manifest", b"{}"))
        with self.assertRaisesRegex(SyncError, "^sync object decryption failed$"):
            decrypt_object(other, bytes(sealed))
        sealed[-1] ^= 0xFF
        with self.assertRaisesRegex(SyncError, "^sync object decryption failed$"):
            decrypt_object(key, bytes(sealed))
        good = encrypt_object(key, "snapshot", b"x")
        for data, message in ((good[:33], "sync object is truncated"),
                              (b"CAS2" + good[4:], "sync object magic mismatch"),
                              (good[:4] + b"\x02" + good[5:], "unsupported sync object version"),
                              (good[:5] + b"\x07" + good[6:], "unknown object kind"),
                              (good[:5] + b"\x00" + good[6:], "sync object decryption failed")):
            with self.subTest(message=message), self.assertRaises(SyncError) as caught:
                decrypt_object(key, data)
            self.assertEqual(str(caught.exception), message)


class DriveTest(SyncCase):
    needs_worker = False

    def test_fake_list_names_are_hashed_blob_ids(self) -> None:
        drive = FakeDrive()
        blob_id = blob_id_of(b"enc-bytes")
        drive.put_if_unmodified(replica_prefix(), blob_id, b"enc-bytes", None)
        listed = drive.list(replica_prefix())
        self.assertEqual([item.blob_id for item in listed], [blob_id])
        self.assertEqual(len(blob_id), 64)

    def test_stale_etag_is_rejected(self) -> None:
        for drive in (FakeDrive(), FsDrive(self.root / "fs")):
            with self.subTest(drive=type(drive).__name__):
                blob_id = blob_id_of(b"a")
                etag = drive.put_if_unmodified(replica_prefix(), blob_id, b"a", None)
                with self.assertRaises(SyncError) as caught:
                    drive.put_if_unmodified(replica_prefix(), blob_id, b"b", "nope")
                self.assertEqual(caught.exception, precondition())
                with self.assertRaises(SyncError):
                    drive.put_if_unmodified(replica_prefix(), blob_id, b"b", None)
                drive.put_if_unmodified(replica_prefix(), blob_id, b"b", etag)
                self.assertEqual(drive.get(blob_id), b"b")

    def test_replica_advance_prunes_device_prefix_atomically(self) -> None:
        drive = FakeDrive()
        prefix = device_prefix(generate_device_id())
        device_blob, replica_blob = blob_id_of(b"device-upload"), blob_id_of(b"replica-object")
        drive.put_if_unmodified(prefix, device_blob, b"device-upload", None)
        drive.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), replica_blob, b"replica-object")], prefix))
        self.assertEqual(drive.list(prefix), [])
        self.assertEqual(drive.get(replica_blob), b"replica-object")
        with self.assertRaisesRegex(SyncError, "^not found$"):
            drive.get(device_blob)

    def test_failed_replica_put_leaves_device_folder(self) -> None:
        drive = FakeDrive()
        prefix = device_prefix(generate_device_id())
        device_blob, existing = blob_id_of(b"keep-me"), blob_id_of(b"already")
        drive.put_if_unmodified(prefix, device_blob, b"keep-me", None)
        drive.put_if_unmodified(replica_prefix(), existing, b"already", None)
        with self.assertRaises(SyncError) as caught:
            drive.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), existing, b"conflict")], prefix))
        self.assertEqual(caught.exception, precondition())
        self.assertEqual(drive.get(device_blob), b"keep-me")
        self.assertEqual(len(drive.list(prefix)), 1)

    def test_fs_drive_names_and_open_local(self) -> None:
        drive = FsDrive(self.root / "fs")
        blob_id = blob_id_of(b"enc")
        drive.put_if_unmodified(replica_prefix(), blob_id, b"enc", None)
        self.assertEqual([item.blob_id for item in drive.list(replica_prefix())], [blob_id])
        self.assertEqual((self.root / "fs/replica" / f"{blob_id}.etag").read_text(), sha256_hex(b"enc"))
        self.assertEqual(drive.get(blob_id), b"enc")
        drive.delete_if_match(blob_id, sha256_hex(b"enc"))
        self.assertEqual(drive.list(replica_prefix()), [])
        self.assertEqual(FsDrive.open_local(self.root).root, self.root / "sync" / "remote")
        os.environ["CA_SYNC_FAKE_ROOT"] = str(self.root / "shared")
        self.assertEqual(FsDrive.open_local(self.root).root, self.root / "shared")


class TypesPolicyTest(SyncCase):
    needs_worker = False

    def test_ids(self) -> None:
        blob_id = blob_id_of(b"enc")
        self.assertEqual(parse_blob_id(blob_id.upper()), blob_id)
        with self.assertRaisesRegex(SyncError, "^blob id must be 64 hex chars$"):
            parse_blob_id("not-hex")
        folder = remote_folder_name(PEER)
        self.assertRegex(folder, r"\A[0-9a-f]{32}\Z")
        self.assertNotIn("aaaa", folder)
        for good in (PEER, PEER.replace("-", ""), "{" + PEER + "}", "urn:uuid:" + PEER, f" {PEER}\n"):
            self.assertEqual(parse_device_id(good), good.strip())
        for bad in ("", "nope", PEER + "0", "{" + PEER, PEER.replace("-", "_")):
            with self.subTest(bad=bad), self.assertRaisesRegex(SyncError, "^device id must be a UUID$"):
                parse_device_id(bad)

    def test_mandatory_excludes_are_local_only(self) -> None:
        for path, category in (("keys/cloud-sync.key", "cloud_sync_key"), ("keys/journals/claude.key", "journal_key"),
                               ("sync/lock", "sync_local"), ("sync/staging/part", "sync_local"),
                               ("secrets.vault", "secret_config"), ("control/accounts.json", "secret_config")):
            self.assertEqual(classify(path), category, path)
            self.assertEqual(default_policy(category), "local_only")
        self.assertFalse(may_upload("local_only"))
        self.assertEqual(classify("journals/claude.md"), "private_journal")
        for path in ("hub.db", "hub.db-wal", "hub.db-shm"):
            self.assertEqual(classify(path), "hub_database")
        self.assertEqual(SyncConfig.v1_defaults().policy_for("hub_database"), "snapshot")

    def test_sync_result_has_no_secret_fields(self) -> None:
        text = json.dumps(SyncResult().to_json())
        for needle in ("token", "key", "refresh"):
            self.assertNotIn(needle, text)


def trust_peer(src: Path, dest: Path) -> None:
    trust.register(dest, trust.ensure_local_device(src)["id"])


class SnapshotTest(SyncCase):
    def pair(self, tag: str = "") -> tuple[Path, Path, CloudSyncKey, FakeDrive]:
        a, b = self.root / tag / "a", self.root / tag / "b"
        key = CloudSyncKey.create(a)
        CloudSyncKey.import_bytes(b, key.expose())
        return a, b, key, FakeDrive()

    def test_two_devices_restore_without_replacing_live_hub_db(self) -> None:
        a, b, key, drive = self.pair()
        journal = b"# claude\nsecret-journal-body\n"
        write(a, "journals/claude.md", journal)
        write(a, "markdown/export.md", b"notes")
        write(a, "hub.db", b"device-a-db")
        write(a, "hub.db-wal", b"wal-must-stay-local")
        write(b, "hub.db", b"device-b-live-db")
        write(a, "keys/journals/claude.key", b"fernet-key")
        config = SyncConfig.v1_defaults()
        snapshot.upload_home(a, key, drive, config, 3)
        trust_peer(a, b)
        drive.put_if_unmodified(replica_prefix(), blob_id_of(b"not-cas1"), b"not-cas1", None)
        snapshot.download_home(b, key, drive, config)
        self.assertEqual((b / "journals/claude.md").read_bytes(), journal)
        self.assertEqual((b / "markdown/export.md").read_bytes(), b"notes")
        self.assertEqual((b / "hub.db").read_bytes(), b"device-b-live-db")
        self.assertEqual((b / "sync/staging/restore/hub.db").read_bytes(), b"device-a-db")
        self.assertFalse((b / "keys/journals/claude.key").exists())
        self.assertFalse((b / "hub.db-wal").exists())
        self.assertFalse((b / "sync/staging/restore/hub.db-wal").exists())
        for blob in drive.ciphertext_blobs():
            for needle in (key.expose(), journal, b"secret-journal-body", b"cloud-sync.key"):
                self.assertNotIn(needle, blob)

    def test_tamper_and_missing_entry_fail_closed(self) -> None:
        for damage in ("tamper", "delete"):
            with self.subTest(damage=damage):
                a, b, key, drive = self.pair(damage)
                write(a, "journals/claude.md", b"keep-me")
                write(b, "journals/claude.md", b"device-b")
                config = SyncConfig.v1_defaults()
                snapshot.upload_home(a, key, drive, config, 3)
                trust_peer(a, b)
                objects = drive.list(replica_prefix())
                if damage == "tamper":
                    victim = objects[-1]
                    data = bytearray(drive.get(victim.blob_id))
                    data[-1] ^= 0xFF
                    drive.put_if_unmodified(replica_prefix(), victim.blob_id, bytes(data), victim.etag)
                else:
                    victim = next(o for o in objects if decrypt_object(key, drive.get(o.blob_id))[0] != "manifest")
                    drive.delete_if_match(victim.blob_id, victim.etag)
                with self.assertRaises(SyncError):
                    snapshot.download_home(b, key, drive, config)
                self.assertEqual((b / "journals/claude.md").read_bytes(), b"device-b")

    def test_manifest_with_unsafe_path_or_id_is_refused(self) -> None:
        a, _, key, _ = self.pair()
        device = trust.ensure_local_device(a)["id"]
        blob = encrypt_object(key, "blob", b"x")
        entry = {"blob_id": blob_id_of(blob), "relative_path": "../escape.md", "category": "markdown_export",
                 "content_hash": sha256_hex(b"x"), "size": 1, "kind": "blob"}
        for bad, message in ((entry, "manifest path is not relative"),
                             ({**entry, "blob_id": "../x", "relative_path": "m.md"}, "replica manifest is not json")):
            with self.subTest(message=message):
                drive = FakeDrive()
                drive.put_if_unmodified(replica_prefix(), blob_id_of(blob), blob, None)
                manifest = encrypt_object(key, "manifest", snapshot.manifest_bytes(device, 3, [bad]))
                drive.put_if_unmodified(replica_prefix(), blob_id_of(manifest), manifest, None)
                with self.assertRaises(SyncError) as caught:
                    snapshot.download_home(a, key, drive, SyncConfig.v1_defaults())
                self.assertEqual(str(caught.exception), message)
        self.assertFalse((self.root / "escape.md").exists())
        self.assertFalse((a / "sync/staging/escape.md").exists())


class ReviewTest(SyncCase):
    needs_worker = False

    def stage(self, slug: str, path: str | None, local: bytes, remote: bytes) -> None:
        directory = self.root / "sync/conflicts" / slug
        write(directory, "reason.txt", b"same-path-edit")
        if path is not None:
            write(directory, "path.txt", path.encode())
        write(directory, "local", local)
        write(directory, "remote", remote)

    def test_no_file_missing_or_empty_conflicts_dir(self) -> None:
        self.assertEqual(review.list_conflicts(self.root), [])
        (self.root / "sync/conflicts").mkdir(parents=True)
        self.assertEqual(review.list_conflicts(self.root), [])

    def test_legacy_dir_lists_and_applies_without_path_or_decision(self) -> None:
        with open_hub(self.root) as hub:
            self.stage("markdown__note.md", None, b"L", b"R")
            write(self.root, "markdown/note.md", b"L")
            listed = review.list_conflicts(self.root)
            self.assertEqual([(i["path"], i["decision"]) for i in listed], [("markdown/note.md", None)])
            decision = review.apply_choice(hub, "markdown__note.md", "remote")
            self.assertEqual(list(decision), ["choice", "decided_at", "local_hash", "remote_hash", "base_hash"])
            self.assertEqual(decision["choice"], "remote")
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"R")
            self.assertEqual((self.root / "sync/conflicts/markdown__note.md/local").read_bytes(), b"L")
            row = next(e for e in audit.list_audit_events(hub.conn) if e["operation"] == "sync-conflict-decision")
            self.assertIn('"choice":"remote"', row["process_json"])
            for needle in ("token", "cloud-sync.key", '"L"'):
                self.assertNotIn(needle, row["process_json"])
            self.assertEqual((row["root_path"], row["path"]), ("sync", "markdown/note.md"))
            self.assertEqual(review.list_conflicts(self.root)[0]["decision"]["choice"], "remote")
            self.assertFalse(sync_lock.is_held(self.root))

    def test_malformed_slug_and_choice_fail_closed(self) -> None:
        with open_hub(self.root) as hub:
            self.stage("markdown__note.md", "markdown/note.md", b"L", b"R")
            write(self.root, "markdown/note.md", b"L")
            with self.assertRaisesRegex(SyncError, "invalid conflict slug"):
                review.apply_choice(hub, "..", "local")
            with self.assertRaisesRegex(SyncError, "^unknown conflict choice$"):
                review.parse_choice("overwrite")
            self.assertEqual(review.parse_choice(" keep-both "), "keep-both")
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"L")

    def test_interrupted_write_leaves_live_and_conflict_copies(self) -> None:
        if os.geteuid() == 0:
            self.skipTest("root ignores directory permissions")
        with open_hub(self.root) as hub:
            self.stage("markdown__note.md", "markdown/note.md", b"L", b"R")
            write(self.root, "markdown/note.md", b"L")
            parent = self.root / "markdown"
            mode = parent.stat().st_mode
            parent.chmod(0o555)
            try:
                with self.assertRaises(SyncError) as caught:
                    review.apply_choice(hub, "markdown__note.md", "remote")
            finally:
                parent.chmod(mode)
            self.assertIn("os error", str(caught.exception))
            self.assertNotIn(str(self.root), str(caught.exception))
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"L")
            directory = self.root / "sync/conflicts/markdown__note.md"
            self.assertEqual((directory / "remote").read_bytes(), b"R")
            self.assertFalse((directory / "decision.json").exists())
            self.assertFalse(sync_lock.is_held(self.root))

    def test_remote_hub_db_fails_closed_keep_both_and_local_leave_live(self) -> None:
        with open_hub(self.root) as hub:
            live = (self.root / "hub.db").read_bytes()
            self.stage("hub.db", "hub.db", b"local-snap", b"remote-snap")
            with self.assertRaisesRegex(SyncError, "hub.db"):
                review.apply_choice(hub, "hub.db", "remote")
            review.apply_choice(hub, "hub.db", "keep-both")
            self.assertFalse((self.root / "hub.remote.db").exists())
            review.apply_choice(hub, "hub.db", "local")
            self.assertEqual((self.root / "hub.db").read_bytes(), live)
            self.assertEqual((self.root / "sync/conflicts/hub.db/remote").read_bytes(), b"remote-snap")

    def test_keep_both_writes_sibling_and_local_restores_missing(self) -> None:
        with open_hub(self.root) as hub:
            self.stage("markdown__note.md", "markdown/note.md", b"L", b"R")
            write(self.root, "markdown/note.md", b"L")
            review.apply_choice(hub, "markdown__note.md", "keep-both")
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"L")
            self.assertEqual((self.root / "markdown/note.remote.md").read_bytes(), b"R")
            (self.root / "markdown/note.md").unlink()
            review.apply_choice(hub, "markdown__note.md", "local")
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"L")
            review.apply_choice(hub, "markdown__note.md", "manual")
            self.assertEqual((self.root / "markdown/note.md").read_bytes(), b"L")
            self.assertEqual(audit.verify_audit_chain(hub.conn), 3)

    def test_remote_sibling_names(self) -> None:
        for name, want in (("note.md", "note.remote.md"), ("README", "README.remote"), (".env", ".env.remote"),
                           ("a.tar.gz", "a.tar.remote.gz"), ("foo.", "foo.remote.")):
            self.assertEqual(review.remote_sibling(Path("d") / name), Path("d") / want)


class RebaseTest(SyncCase):
    needs_worker = False

    @staticmethod
    def obs(event_hash: str, path: str, content_hash: str) -> rebase.AuditObservation:
        return rebase.AuditObservation(event_hash, "base", path, content_hash, "modified")

    def test_disjoint_paths_rebase_and_same_path_is_review(self) -> None:
        local = [self.obs("a1", "markdown/a.md", "ha")]
        self.assertEqual(rebase.decide_fork(local, [self.obs("b1", "markdown/b.md", "hb")]), ("rebase", "a1", "b1"))
        self.assertEqual(rebase.decide_fork(local, [self.obs("b2", "markdown/a.md", "other")]),
                         ("review", "same-path-fork"))
        self.assertEqual(rebase.decide_fork([], local), ("fast-forward",))

    def test_rebase_writes_resolution_with_both_heads_and_verifies(self) -> None:
        with open_hub(self.root) as hub:
            root = str(self.root)
            shared = audit.record_audit_event(hub, root, "markdown/base.md", "modified", '{"pid":1}', "base-hash")
            local = audit.record_audit_event(hub, root, "markdown/a.md", "modified", '{"pid":2}', "hash-a")
            remote = [rebase.AuditObservation("remote-head", shared["event_hash"], "markdown/b.md", "hash-b", "modified")]
            with self.assertRaisesRegex(SyncError, "^sync lock is required for rebase$"):
                rebase.rebase_onto_local(hub, remote, local["event_hash"], "remote-head")
            with sync_lock.SyncLockGuard(self.root, "sync"):
                resolution = rebase.rebase_onto_local(hub, remote, local["event_hash"], "remote-head")
            self.assertEqual(resolution["operation"], "sync-resolution")
            self.assertEqual(resolution["process_json"],
                             f'{{"kind":"sync-resolution","local_head":"{local["event_hash"]}","remote_head":"remote-head"}}')
            self.assertEqual(audit.verify_audit_chain(hub.conn), 4)
            replay = audit.list_audit_events(hub.conn)[2]
            self.assertEqual((replay["root_path"], replay["path"], replay["process_json"], replay["content_hash"]),
                             ("sync", "markdown/b.md", '{"kind":"sync-rebase-replay"}', "hash-b"))

    def test_audit_for_sync_requires_the_lock(self) -> None:
        from src.agents.sync.audit import _borrowed_record_audit_for_sync
        with open_hub(self.root) as hub:
            with self.assertRaises(SyncError) as caught:
                _borrowed_record_audit_for_sync(hub, "p", "op", "{}")
            self.assertEqual(str(caught.exception), "invalid argument: sync lock is required to record sync audit")


class TwoHomeRunTest(SyncCase):
    """Two hubs share one fake remote; B's download rebases A's audit rows onto its own."""

    def home(self, name: str, key: bytes | None = None) -> Path:
        home = self.root / name
        if key is None:
            CloudSyncKey.create(home)
        else:
            CloudSyncKey.import_bytes(home, key)
        return home

    def run_action(self, home: Path, action: str) -> dict:
        with open_hub(home) as hub:
            schema = hub_schema_version(hub.conn)
        try:
            return plan.start_persisted(home, schema, action)
        finally:
            sync_lock.release(home)

    def test_up_then_down_merges_files_and_rebases_disjoint_audit_forks(self) -> None:
        os.environ["CA_SYNC_FAKE_ROOT"] = str(self.root / "shared-remote")
        a = self.home("a")
        b = self.home("b", CloudSyncKey.load(a).expose())
        with open_hub(a) as hub:
            audit.record_audit_event(hub, str(a), "markdown/from-a.md", "modified", '{"pid":1}', "hash-a")
        with open_hub(b) as hub:
            audit.record_audit_event(hub, str(b), "markdown/from-b.md", "modified", '{"pid":2}', "hash-b")
        write(a, "markdown/from-a.md", b"written on a\n")
        write(a, "journals/claude.md", b"# claude\nA\n")
        write(b, "notes/b.txt", b"only on b\n")
        up = self.run_action(a, "up")
        self.assertEqual(up["result"]["warnings"], [LIVE_DB_WARNING])
        trust_peer(a, b)
        down = self.run_action(b, "down")
        self.assertEqual(down["result"]["warnings"], [LIVE_DB_WARNING, "audit fork rebased"])
        self.assertEqual((b / "markdown/from-a.md").read_bytes(), b"written on a\n")
        self.assertEqual((b / "journals/claude.md").read_bytes(), b"# claude\nA\n")
        self.assertEqual((b / "notes/b.txt").read_bytes(), b"only on b\n")
        self.assertEqual([c["reason"] for c in review.list_conflicts(b)], ["hub-db-divergence"])
        with open_hub(b) as hub:
            rows = audit.list_audit_events(hub.conn)
            self.assertEqual(audit.verify_audit_chain(hub.conn), 3)
        self.assertEqual([r["operation"] for r in rows], ["modified", "modified", "sync-resolution"])
        self.assertEqual(rows[1]["path"], "markdown/from-a.md")
        resolution = json.loads(rows[2]["process_json"])
        self.assertEqual(resolution["local_head"], rows[0]["event_hash"])
        self.assertRegex(resolution["remote_head"], r"\A[0-9a-f]{64}\Z")
        self.assertNotEqual(resolution["remote_head"], resolution["local_head"])
        self.assertEqual([(h["action"], h["ok"]) for h in history.list_history(b)], [("down", True)])
        self.assertFalse(sync_lock.is_held(b))

    def test_untrusted_download_does_not_apply(self) -> None:
        os.environ["CA_SYNC_FAKE_ROOT"] = str(self.root / "shared-remote")
        a = self.home("a")
        b = self.home("b", CloudSyncKey.load(a).expose())
        write(a, "journals/claude.md", b"from-src")
        write(b, "journals/claude.md", b"keep-dest")
        self.run_action(a, "up")
        with self.assertRaisesRegex(SyncError, "^device is not trusted$"):
            self.run_action(b, "down")
        self.assertEqual((b / "journals/claude.md").read_bytes(), b"keep-dest")
        self.assertEqual([(h["action"], h["ok"]) for h in history.list_history(b)], [("down", False)])


class OpsTrustHistoryPlanTest(SyncCase):
    def seed_two_files(self) -> CloudSyncKey:
        key = CloudSyncKey.create(self.root)
        write(self.root, "journals/claude.md", b"journal-one")
        write(self.root, "markdown/export.md", b"notes-two")
        return key

    def manifests(self, key: CloudSyncKey, drive: FakeDrive) -> list[dict]:
        found = []
        for item in drive.list(replica_prefix()):
            kind, plain = decrypt_object(key, drive.get(item.blob_id))
            if kind == "manifest":
                found.append(json.loads(plain))
        return found

    def test_resume_skips_re_put_of_done_content_hash(self) -> None:
        key = self.seed_two_files()
        content_hash = sha256_hex(b"journal-one")
        reused = "ab" * 32
        ops.save_resume(self.root, {"action": "up", "done": [{
            "content_hash": content_hash, "blob_id": reused, "relative_path": "journals/claude.md",
            "size": 11, "kind": "blob"}]})
        drive = FakeDrive()
        snapshot.upload_home(self.root, key, drive, SyncConfig.v1_defaults(), 3)
        [manifest] = self.manifests(key, drive)
        entry = next(e for e in manifest["entries"] if e["relative_path"] == "journals/claude.md")
        self.assertEqual((entry["blob_id"], entry["content_hash"]), (reused, content_hash))
        self.assertIsNone(ops.load_resume(self.root))

    def test_quota_max_objects_one_keeps_resume_and_skips_manifest(self) -> None:
        key = self.seed_two_files()
        ops.write_limits(self.root, {"max_objects": 1, "max_bytes": ops.DEFAULT_MAX_BYTES,
                                     "max_concurrent": ops.DEFAULT_MAX_CONCURRENT})
        drive = FakeDrive()
        result = snapshot.upload_home(self.root, key, drive, SyncConfig.v1_defaults(), 3)
        self.assertIn(ops.QUOTA_WARNING, result.warnings)
        self.assertEqual(self.manifests(key, drive), [])
        self.assertFalse((self.root / "sync/last-verified.json").exists())
        self.assertEqual(len(ops.load_resume(self.root)["done"]), 1)
        self.assertEqual(ops.pending_retry(self.root), "up")

    def test_retry_without_resume_is_invalid(self) -> None:
        CloudSyncKey.create(self.root)
        with self.assertRaisesRegex(SyncError, "^no resume file$"):
            plan.run_locked(self.root, 3, "retry")
        self.assertFalse(sync_lock.is_held(self.root))

    def test_limits_json_is_pretty_and_has_no_secrets(self) -> None:
        self.assertEqual(ops.ensure_limits(self.root), ops.default_limits())
        raw = (self.root / "sync/limits.json").read_text()
        self.assertEqual(raw, '{\n  "max_objects": 10000,\n  "max_bytes": 536870912,\n  "max_concurrent": 2\n}')
        for needle in ("token", "key", "ya29", "Bearer"):
            self.assertNotIn(needle, raw)

    def test_trust_revoke_retrust_and_key_untouched(self) -> None:
        key = CloudSyncKey.create(self.root)
        self.assertFalse(trust.may_accept(self.root, generate_device_id()))
        device = generate_device_id()
        trust.register(self.root, device)
        self.assertTrue(trust.may_accept(self.root, device))
        trust.revoke(self.root, device)
        self.assertFalse(trust.may_accept(self.root, device))
        trust.retrust(self.root, device)
        self.assertTrue(trust.may_accept(self.root, device))
        self.assertEqual(key_path(self.root).read_bytes(), key.expose())

    def test_trust_json_uses_folder_hashes(self) -> None:
        trust.register(self.root, PEER)
        listed = trust.list_trust(self.root)
        self.assertEqual(listed["devices"][0]["folder"], remote_folder_name(PEER))
        raw = (self.root / "sync/trust.json").read_text()
        self.assertEqual(list(json.loads(raw)["devices"][0]),
                         ["id", "folder", "status", "registered_at", "revoked_at"])
        self.assertNotIn("cloud-sync.key", raw)

    def test_ensure_local_device_persists_and_auto_trusts_self(self) -> None:
        first, second = trust.ensure_local_device(self.root), trust.ensure_local_device(self.root)
        self.assertEqual(first["id"], second["id"])
        self.assertTrue(trust.may_accept(self.root, first["id"]))

    def test_history_strips_leaky_warnings(self) -> None:
        result = SyncResult(uploaded=1, warnings=[LIVE_DB_WARNING, "refresh token ya29.leak", "cloud-sync.key mentioned"])
        history.append_history(self.root, "up", result, True)
        rows = history.list_history(self.root)
        self.assertEqual([row["warnings"] for row in rows], [[LIVE_DB_WARNING]])
        raw = (self.root / "sync/history.jsonl").read_text()
        self.assertEqual(list(json.loads(raw)), ["at", "action", "uploaded", "downloaded", "conflicts",
                                                 "pruned", "warnings", "ok"])
        for needle in ("ya29", "cloud-sync.key", "token"):
            self.assertNotIn(needle, raw)

    def test_diagnostics_export_has_no_secrets(self) -> None:
        key = CloudSyncKey.create(self.root)
        trust.register(self.root, generate_device_id())
        ops.begin_resume(self.root, "up")
        write(self.root, "sync/last-verified.json", b'{"schema_version":"3","base":"' + b"a" * 64 + b'"}')
        history.append_history(self.root, "up", SyncResult(warnings=["Bearer ya29.should-not-appear"]), True)
        diagnostics = history.export_diagnostics(self.root)
        self.assertEqual((diagnostics["last_verified_base"], diagnostics["schema"], diagnostics["resume_action"]),
                         ("a" * 64, 1, "up"))
        text = json.dumps(diagnostics)
        for needle in ("cloud-sync.key", "ya29", "Bearer"):
            self.assertNotIn(needle, text)
        self.assertNotIn(key.expose().hex(), text)
        self.assertTrue(all(len(row["folder"]) == 32 for row in diagnostics["trust"]))

    def test_plan_omits_secret_names_and_warns_on_schema_mismatch(self) -> None:
        write(self.root, "keys/cloud-sync.key", bytes([7]) * 32)
        write(self.root, "keys/journals/claude.key", b"fernet")
        write(self.root, "journals/claude.md", b"secret-journal")
        write(self.root, "sync/last-verified.json", b'{"schema_version":"2","base":"' + b"a" * 64 + b'"}')
        built = plan.build_plan(self.root, 3, "preview")
        text = json.dumps(built)
        self.assertEqual(built["schema_warning"], "hub schema mismatch: local 3, replica 2")
        for needle in ("cloud-sync.key", "claude.key", "claude.md", "fernet", "token", "refresh"):
            self.assertNotIn(needle, text)
        self.assertEqual(built["last_verified_base"], "a" * 64)
        self.assertFalse(built["lock_held"])
        self.assertEqual(built["category_counts"],
                         {"cloud_sync_key": 1, "journal_key": 1, "private_journal": 1, "sync_local": 1})

    def test_preview_does_not_lock_and_run_releases(self) -> None:
        CloudSyncKey.create(self.root)
        write(self.root, "hub.db", b"sqlite")
        write(self.root, "journals/claude.md", b"secret-journal")
        self.assertFalse(plan.build_plan(self.root, 3, "preview")["lock_held"])
        session = plan.run_locked(self.root, 3, "up")
        self.assertFalse(sync_lock.is_held(self.root))
        self.assertGreaterEqual(session["result"]["uploaded"], 1)
        self.assertIn(LIVE_DB_WARNING, session["result"]["warnings"])
        self.assertEqual((self.root / "hub.db").read_bytes(), b"sqlite")
        self.assertNotIn("secret-journal", json.dumps(session))
        for item in (self.root / "sync/remote/replica").iterdir():
            self.assertEqual(len(item.name.removesuffix(".etag")), 64)
        with self.assertRaisesRegex(SyncError, "^unknown sync action: sideways$"):
            plan.run_locked(self.root, 3, "sideways")

    def test_provider_order(self) -> None:
        rows = ((True, True, True, True, True, "google-drive"), (False, True, True, True, True, "firebase"),
                (False, False, True, True, True, "supabase"), (False, False, False, True, True, "onedrive"),
                (False, False, False, False, True, "dropbox"))
        for *flags, name in rows:
            self.assertEqual(plan.select_provider(*flags), (True, name))
        self.assertEqual(plan.select_provider(False, False, False, False, False), (False, "none"))
        os.environ["SUPABASE_ACCESS_TOKEN"] = "sb-secret"
        built = plan.build_plan(self.root, 3, "preview")
        self.assertEqual((built["account_connected"], built["provider"]), (True, "supabase"))
        self.assertNotIn("sb-secret", json.dumps(built))
