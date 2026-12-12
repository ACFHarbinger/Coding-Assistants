"""Lane P6 routes over HTTP: roles, body limits, argument checks and status codes."""

from __future__ import annotations

import base64
import json

from src.agents.routes import ANY, OVERSEER, all_body_limits, all_routes
from src.agents.routes import attachments as attachment_routes
from src.server import accounts, routes

from support import ServerCase

LANE_FAMILIES = ("wakes", "journal", "audit", "export", "attachments", "danger")
OVERSEER_ROWS = {
    ("POST", "/ca/wakes/{id}/resolve"), ("PUT", "/ca/wakes/policy"),
    ("GET", "/ca/audit"), ("POST", "/ca/audit/{id}/approve"), ("POST", "/ca/audit/{id}/quarantine"),
    ("GET", "/ca/settings/audit-events"),
    ("POST", "/ca/export/markdown"), ("POST", "/ca/export/markdown-git"),
    ("POST", "/ca/attachments/{id}/save-to-path"),
    ("POST", "/ca/settings/danger/purge-transcript"), ("POST", "/ca/settings/danger/purge-memories"),
    ("POST", "/ca/settings/danger/purge-workspace"), ("POST", "/ca/settings/danger/reset-workspace"),
    ("POST", "/ca/memory/purge-stale"), ("POST", "/ca/memory/age-out"),
}


def _lane_rows():
    return [r for r in all_routes() if r.call is not None and getattr(r.call, "__module__", "").rsplit(".", 1)[-1]
            in LANE_FAMILIES]


class RoleTest(ServerCase):
    def test_roles_follow_the_plan(self) -> None:
        rows = _lane_rows()
        self.assertEqual(len(rows), 23)  # one row per Tauri command of the lane, and the TUI's workspace reset
        for row in rows:
            expected = OVERSEER if (row.method, row.path) in OVERSEER_ROWS else ANY
            self.assertEqual(row.role, expected, (row.method, row.path))

    def test_partner_gets_403_on_overseer_rows_and_200_on_any(self) -> None:
        self.start()
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        for method, path in sorted(OVERSEER_ROWS):
            concrete = path.replace("{id}", "x")
            with self.subTest(path=path):
                status, _, _ = self.call(method, concrete, {} if method != "GET" else None, token=partner)
                self.assertEqual(status, 403)
        self.assertEqual(self.call("GET", "/ca/wakes", token=partner)[0], 200)
        self.assertEqual(self.call("GET", "/ca/export/data-dir", token=partner)[0], 200)
        # Every ANY row lets a partner through the role gate (argument errors are fine).
        any_rows = [(r.method, r.path) for r in _lane_rows() if r.role == ANY]
        self.assertEqual(len(any_rows), 23 - len(OVERSEER_ROWS))
        for method, path in any_rows:
            concrete = path.replace("{id}", "x")
            with self.subTest(path=path):
                status, _, out = self.call(method, concrete, {} if method != "GET" else None, token=partner)
                self.assertNotIn(status, (401, 403), out)


class BodyLimitTest(ServerCase):
    def test_only_the_save_row_is_raised(self) -> None:
        table = routes.table()
        limits = all_body_limits()
        self.assertEqual(limits[("POST", "/ca/attachments")], attachment_routes.SAVE_BODY_LIMIT)
        self.assertGreaterEqual(attachment_routes.SAVE_BODY_LIMIT,
                                len(base64.b64encode(b"\0" * (20 * 1024 * 1024))) + 1024)
        for row in _lane_rows():
            expected = attachment_routes.SAVE_BODY_LIMIT if (row.method, row.path) == ("POST", "/ca/attachments") \
                else 65_536
            self.assertEqual(table.body_limit(row), expected, row.path)

    def test_large_upload_round_trip(self) -> None:
        self.start()
        payload = bytes(range(256)) * 1024  # 256 KiB, past the default 64 KiB cap
        body = {"filename": "blob.bin", "mime": "", "data_base64": base64.b64encode(payload).decode()}
        status, _, record = self.call("POST", "/ca/attachments", body)
        self.assertEqual(status, 200, record)
        self.assertEqual((record["byte_size"], record["mime"]), (len(payload), "application/octet-stream"))
        status, _, got = self.call("GET", f"/ca/attachments/{record['id']}")
        self.assertEqual((status, base64.b64decode(got["data_base64"])), (200, payload))
        self.assertEqual(self.call("GET", "/ca/attachments/unknown-id")[2], None)
        # The same size on an ordinary row is too large.
        self.assertEqual(self.call("POST", "/ca/journal", {"agent": "a", "entry": "x" * 70_000})[0], 413)

    def test_upload_at_the_20_mib_cap(self) -> None:
        self.start()
        cap = 20 * 1024 * 1024
        for size, status, expected in ((cap, 200, None),
                                       (cap + 1, 400, "attachment exceeds the 20 MiB limit")):
            encoded = base64.b64encode(b"\x5a" * size).decode()
            body = {"filename": "big.bin", "mime": "", "data_base64": encoded}
            with self.subTest(size=size):
                got_status, _, out = self.call("POST", "/ca/attachments", body, timeout=60.0)
                self.assertEqual(got_status, status, out)
                if expected is None:
                    self.assertEqual(out["byte_size"], size)
                else:
                    self.assertTrue(out["error"].endswith(expected), out)

    def test_save_to_path(self) -> None:
        self.start()
        body = {"filename": "n.txt", "mime": "text/plain", "data_base64": base64.b64encode(b"hello").decode()}
        record = self.call("POST", "/ca/attachments", body)[2]
        target = self.home / "copy.txt"
        status, _, out = self.call("POST", f"/ca/attachments/{record['id']}/save-to-path",
                                   {"target_path": str(target)})
        self.assertEqual((status, out, target.read_bytes()), (200, None, b"hello"))
        status, _, out = self.call("POST", "/ca/attachments/nope/save-to-path", {"target_path": str(target)})
        self.assertEqual((status, out), (404, {"error": "Attachment not found: nope"}))
        status, _, out = self.call("POST", f"/ca/attachments/{record['id']}/save-to-path",
                                   {"target_path": str(self.home / "no" / "dir" / "x")})
        self.assertEqual(status, 400)
        self.assertRegex(out["error"], r"^Failed to write attachment to .*: No such file or directory \(os error 2\)$")
        status, _, out = self.call("POST", f"/ca/attachments/{record['id']}/save-to-path",
                                   {"target_path": "/tmp/a\u0000b"})
        self.assertEqual((status, out["error"]), (400, "Failed to write attachment to /tmp/a\0b: "
                                                       "file name contained an unexpected NUL byte"))


class ArgumentTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start()

    def test_bad_arguments_are_400(self) -> None:
        cases = [
            ("POST", "/ca/wakes", {"target": 5}, "target must be a string"),
            ("POST", "/ca/wakes", {"target": "a", "human_gate": "yes"}, "human_gate must be a boolean or null"),
            ("POST", "/ca/wakes/team", {}, "from must be a string"),
            ("PUT", "/ca/wakes/policy", {"policy": {"allow_auto_wake": True}},
             "policy.default_requires_human_gate must be a boolean"),
            ("POST", "/ca/memory/age-out", {"hours": 1.5}, "hours must be a 64-bit integer or null"),
            ("POST", "/ca/memory/age-out", {"hours": -1}, "invalid argument: max_age_hours must be >= 0"),
            ("POST", "/ca/settings/danger/purge-workspace", {"workspace": "  "}, "workspace must not be empty"),
            ("POST", "/ca/attachments", {"filename": "a", "mime": "", "data_base64": "@@"},
             "invalid base64 attachment data: Invalid symbol 64, offset 0."),
            ("POST", "/ca/journal", {"agent": "../x", "entry": "e"},
             "invalid argument: journal agent id is not a plain relative name: ../x"),
        ]
        for method, path, body, message in cases:
            with self.subTest(path=path, body=body):
                self.assertEqual(self.call(method, path, body)[2], {"error": message})
                self.assertEqual(self.call(method, path, body)[0], 400)
        self.assertEqual(self.call("GET", "/ca/wakes?pending_only=maybe")[0], 400)
        raw = b'{"target": "a\\ud800"}'
        # The server refuses a lone surrogate before the route runs, as serde_json does.
        self.assertEqual(self.call("POST", "/ca/wakes", raw)[2],
                         {"error": "request body is not valid JSON: lone surrogate in a string"})

    def test_not_found_and_unknown_status(self) -> None:
        self.assertEqual(self.call("POST", "/ca/audit/nope/approve")[:3:2],
                         (404, {"error": "not found: audit event nope"}))
        self.assertEqual(self.call("POST", "/ca/wakes/nope/resolve", {"status": "done"})[:3:2],
                         (400, {"error": "unknown wake status: done"}))
        self.assertEqual(self.call("POST", "/ca/wakes/nope/resolve", {"status": "delivered"})[:3:2],
                         (404, {"error": "not found: nope"}))

    def test_wake_flow_over_http(self) -> None:
        status, _, wake = self.call("POST", "/ca/wakes", {"target": "cross/claude", "reason": "review"})
        self.assertEqual((status, wake["target_agent"], wake["requires_human_gate"]), (200, "cross/claude", True))
        listed = self.call("GET", "/ca/wakes?target=cross%2Fclaude&pending_only=true")[2]
        self.assertEqual([w["id"] for w in listed], [wake["id"]])
        self.assertEqual(self.call("POST", f"/ca/wakes/{wake['id']}/resolve", {"status": "delivered"})[2], None)
        events = self.call("GET", "/ca/audit?pending_only=true")[2]
        self.assertEqual([e["operation"] for e in events], ["wake.resolved"])
        self.assertEqual(self.call("POST", f"/ca/audit/{events[0]['id']}/quarantine")[0], 200)
        self.assertEqual(self.call("GET", "/ca/audit?pending_only=true")[2], [])
        self.assertEqual(self.call("GET", "/ca/settings/audit-events")[2], [])
        self.assertEqual(self.call("POST", "/ca/settings/danger/purge-memories", {"workspace": "/w\u0000s"})[:3:2],
                         (200, 0))
        status, _, out = self.call("POST", "/ca/settings/danger/purge-workspace", {"workspace": " /ws "})
        self.assertEqual((status, out), (200, {"messages": 0, "memories": 0}))
        settings_rows = self.call("GET", "/ca/settings/audit-events")[2]
        processes = [json.loads(row["process_json"]) for row in settings_rows]
        self.assertIn({"field": "workspace-data", "scope": "/ws"}, processes)
        self.assertIn({"field": "memory", "scope": "/w\u0000s"}, processes)

    def test_export_refused_when_disabled(self) -> None:
        (self.home / "settings.toml").write_text(
            "schema_version = 1\n\n[storage]\nbackup_retention = 5\n\n[orchestration]\nexport_enabled = false\n",
            encoding="utf-8")
        for path in ("/ca/export/markdown", "/ca/export/markdown-git"):
            self.assertEqual(self.call("POST", path, {})[:3:2],
                             (400, {"error": "export is disabled by orchestration policy"}))
