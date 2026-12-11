"""The ``/ca/sync`` family over HTTP: roles, bodies, refusals and a full up/cancel cycle."""

from __future__ import annotations

from support import ServerCase
from test_sync_support import DEVICE_A, TEST_KEY, clean_sync_env, crypto_ready, write

from src.agents import routes, workers
from src.agents.routes import sync as family
from src.agents.store import open_hub
from src.agents.sync import ops, snapshot
from src.agents.sync.drive import FsDrive
from src.agents.sync.key import CloudSyncKey
from src.agents.sync.merge import LIVE_DB_WARNING
from src.agents.sync.types import replica_prefix
from src.server import accounts

ANY_ROWS = {
    ("GET", "/ca/sync/preview"), ("GET", "/ca/sync/status"), ("GET", "/ca/sync/conflicts"),
    ("GET", "/ca/sync/tombstones"), ("GET", "/ca/sync/expired"), ("GET", "/ca/sync/devices"),
    ("GET", "/ca/sync/history"), ("GET", "/ca/sync/diagnostics"), ("GET", "/ca/sync/limits"),
}
OVERSEER_ROWS = {
    ("POST", "/ca/sync/start"), ("POST", "/ca/sync/retry"), ("POST", "/ca/sync/cancel"),
    ("POST", "/ca/sync/conflicts/resolve"), ("POST", "/ca/sync/purge-expired"),
    ("POST", "/ca/sync/devices/register"), ("POST", "/ca/sync/devices/trust"),
    ("POST", "/ca/sync/devices/revoke"),
}


class SyncRouteTableTest(ServerCase):
    def test_rows_and_roles(self) -> None:
        self.assertEqual(len(family.ROUTES), 17)
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))
        self.assertEqual({(r.method, r.path) for r in family.ROUTES if r.role == routes.ANY}, ANY_ROWS)
        self.assertEqual({(r.method, r.path) for r in family.ROUTES if r.role == routes.OVERSEER}, OVERSEER_ROWS)


class SyncRoutesTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        clean_sync_env(self, self.home)
        self.overseer = accounts.bootstrap_overseer("cross")
        self.partner = accounts.save_account("pat", "partner")["token"]
        self.start()

    def as_overseer(self, method: str, path: str, body=None):
        status, _, payload = self.call(method, path, body, token=self.overseer)
        return status, payload

    def test_partner_is_refused_every_overseer_row(self) -> None:
        for method, path in sorted(OVERSEER_ROWS):
            with self.subTest(path=path):
                status, _, body = self.call(method, path, {}, token=self.partner)
                self.assertEqual((status, body), (403, {"error": "overseer role required"}))
        self.assertFalse((self.home / "sync" / "lock").exists())

    def test_partner_reads(self) -> None:
        status, _, plan = self.call("GET", "/ca/sync/preview", token=self.partner)
        self.assertEqual(status, 200)
        self.assertEqual((plan["action"], plan["provider"], plan["account_connected"], plan["lock_held"]),
                         ("preview", "none", False, False))
        for path, want in (("/ca/sync/conflicts", []), ("/ca/sync/tombstones", []), ("/ca/sync/expired", []),
                           ("/ca/sync/history", []), ("/ca/sync/devices", {"schema": 1, "devices": []})):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path, token=self.partner)[2], want)
        limits = self.call("GET", "/ca/sync/limits", token=self.partner)[2]
        self.assertEqual(limits, {"max_objects": 10000, "max_bytes": 536870912, "max_concurrent": 2})
        status = self.call("GET", "/ca/sync/status", token=self.partner)[2]
        self.assertEqual((status["plan"]["action"], status["lock"]), ("status", None))

    def test_refusals_use_rust_messages(self) -> None:
        cases = (
            ("/ca/sync/purge-expired", {"confirm": False}, 400, "purge-expired requires confirm"),
            ("/ca/sync/purge-expired", {}, 400, "confirm must be a boolean"),
            ("/ca/sync/devices/register", {"id": "nope"}, 400, "device id must be a UUID"),
            ("/ca/sync/devices/revoke", {"id": DEVICE_A}, 400, "device is not registered"),
            ("/ca/sync/conflicts/resolve", {"slug": "x", "choice": "mine"}, 400, "unknown conflict choice"),
            ("/ca/sync/conflicts/resolve", {"slug": "x", "choice": "local"}, 400, "conflict not found"),
            ("/ca/sync/conflicts/resolve", {"slug": "..", "choice": "local"}, 400, "invalid conflict slug"),
            ("/ca/sync/start", {"action": " "}, 400, "sync lock action is required"),
            ("/ca/sync/start", {"action": "preview"}, 400, "preview does not take the hub lock"),
            ("/ca/sync/start", {}, 400, "action must be a string"),
        )
        for path, body, code, message in cases:
            with self.subTest(path=path, body=body):
                self.assertEqual(self.as_overseer("POST", path, body), (code, {"error": message}))
        self.assertEqual(self.as_overseer("POST", "/ca/sync/purge-expired", {"confirm": True}),
                         (200, {"purged": []}))

    def test_devices_register_revoke_trust(self) -> None:
        status, entry = self.as_overseer("POST", "/ca/sync/devices/register", {"id": f"  {DEVICE_A} "})
        self.assertEqual((status, entry["id"], entry["status"], entry["revoked_at"]), (200, DEVICE_A, "trusted", None))
        status, entry = self.as_overseer("POST", "/ca/sync/devices/revoke", {"id": DEVICE_A})
        self.assertEqual((status, entry["status"]), (200, "revoked"))
        self.assertIsInstance(entry["revoked_at"], str)
        status, entry = self.as_overseer("POST", "/ca/sync/devices/trust", {"id": DEVICE_A})
        self.assertEqual((status, entry["status"], entry["revoked_at"]), (200, "trusted", None))
        devices = self.call("GET", "/ca/sync/devices", token=self.partner)[2]
        self.assertEqual([row["id"] for row in devices["devices"]], [DEVICE_A])

    def test_start_holds_lock_until_cancel(self) -> None:
        if not crypto_ready():
            self.skipTest("the sync worker needs cryptography (set CA_WORKER_PYTHON)")
        self.addCleanup(workers.stop_all)
        open_hub().close()
        CloudSyncKey.import_bytes(self.home, TEST_KEY)
        write(self.home, "notes/today.txt", b"shared durable note\n")
        status, session = self.as_overseer("POST", "/ca/sync/start", {"action": "up"})
        self.assertEqual(status, 200)
        self.assertEqual(session["plan"]["action"], "up")
        self.assertEqual(session["result"]["uploaded"], 3)  # hub.db, the note, the manifest
        self.assertEqual(session["result"]["warnings"], ["live hub.db was not replaced"])
        lock = self.call("GET", "/ca/sync/status", token=self.partner)[2]["lock"]
        self.assertEqual(lock["action"], "up")
        self.assertEqual(self.as_overseer("POST", "/ca/sync/start", {"action": "down"}),
                         (400, {"error": "hub is locked for cloud sync"}))
        self.assertEqual(self.as_overseer("POST", "/ca/sync/cancel"), (200, None))
        self.assertIsNone(self.call("GET", "/ca/sync/status", token=self.partner)[2]["lock"])
        # Retry with nothing to resume fails before any transfer (no history) and keeps the lock.
        self.assertEqual(self.as_overseer("POST", "/ca/sync/retry"), (400, {"error": "no resume file"}))
        self.assertEqual(self.call("GET", "/ca/sync/status", token=self.partner)[2]["lock"]["action"], "retry")
        self.as_overseer("POST", "/ca/sync/cancel")
        history = self.call("GET", "/ca/sync/history", token=self.partner)[2]
        self.assertEqual([(row["action"], row["ok"]) for row in history], [("up", True)])
        diagnostics = self.call("GET", "/ca/sync/diagnostics", token=self.partner)[2]
        self.assertRegex(diagnostics["last_verified_base"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(len(diagnostics["trust"]), 1)
        text = str(diagnostics)
        for needle in ("cloud-sync.key", "token", "Bearer"):
            self.assertNotIn(needle, text)
        # Nothing ever lands in the uploaded replica that is local-only.
        names = {p.name for p in (self.home / "sync" / "remote" / "replica").iterdir()}
        self.assertTrue(names)
        self.assertTrue(all(len(name.removesuffix(".etag")) == 64 for name in names))

    def test_sync_action_and_retry_after_quota_stop(self) -> None:
        if not crypto_ready():
            self.skipTest("the sync worker needs cryptography (set CA_WORKER_PYTHON)")
        self.addCleanup(workers.stop_all)
        open_hub().close()
        CloudSyncKey.import_bytes(self.home, TEST_KEY)
        write(self.home, "attachments/a.txt", b"first\n")
        write(self.home, "notes/b.txt", b"second\n")
        # Quota stop: one object, resume kept, no manifest.
        ops.write_limits(self.home, {**ops.default_limits(), "max_objects": 1})
        status, session = self.as_overseer("POST", "/ca/sync/start", {"action": "up"})
        self.assertEqual(status, 200)
        self.assertEqual(session["result"]["warnings"], [ops.QUOTA_WARNING, LIVE_DB_WARNING])
        resumed = ops.load_resume(self.home)["done"]
        self.assertEqual([row["relative_path"] for row in resumed], ["attachments/a.txt"])
        self.as_overseer("POST", "/ca/sync/cancel")
        # Owner raises the limit and retries: the done blob is reused, resume.json goes away.
        ops.write_limits(self.home, ops.default_limits())
        status, session = self.as_overseer("POST", "/ca/sync/retry")
        self.assertEqual((status, session["plan"]["action"]), (200, "up"))
        self.assertIsNone(ops.load_resume(self.home))
        key = CloudSyncKey.load(self.home)
        drive = FsDrive.open_local(self.home)
        _, manifest = snapshot.load_manifest(key, drive, drive.list(replica_prefix()))
        by_path = {entry["relative_path"]: entry["blob_id"] for entry in manifest["entries"]}
        self.assertEqual(by_path["attachments/a.txt"], resumed[0]["blob_id"])
        self.assertEqual(sorted(by_path), ["attachments/a.txt", "hub.db", "notes/b.txt"])
        self.as_overseer("POST", "/ca/sync/cancel")
        # "sync" is up then down under one lock, with the route's own hub connection open.
        status, session = self.as_overseer("POST", "/ca/sync/start", {"action": "sync"})
        self.assertEqual((status, session["plan"]["action"]), (200, "sync"))
        self.assertEqual(session["result"]["uploaded"], 4)
        self.assertEqual(session["result"]["conflicts"], 0)
        self.assertEqual(session["result"]["warnings"], [LIVE_DB_WARNING])
        self.assertEqual(self.call("GET", "/ca/sync/status", token=self.partner)[2]["lock"]["action"], "sync")
        self.as_overseer("POST", "/ca/sync/cancel")
        history = self.call("GET", "/ca/sync/history", token=self.partner)[2]
        self.assertEqual([(row["action"], row["ok"]) for row in history], [("up", True), ("up", True), ("sync", True)])
