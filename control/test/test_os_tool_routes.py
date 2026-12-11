"""OS tool submit and approval (``os_tool/__init__.py``, ``routes/os_tool.py``). Ported from the
tests in ``src-tauri/src/commands/os_tool.rs``, named per test, plus the approval flow end to
end over HTTP: pending, approve, run. Every program run here is harmless (``echo``, ``touch``,
``pwd``) and runs inside a temp dir.
"""

from __future__ import annotations

import json
import unittest

from golden_support import TempCaHome
from src.agents import os_tool, routes
from src.agents.routes import os_tool as os_tool_routes
from src.agents.store import audit, open_hub, slice_stamp
from src.server import accounts
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase


class WorkspaceCase(TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ws = self.tmp / "ws"
        self.ws.mkdir()

    def req(self, program: str, args: list[str]) -> dict:
        return {"program": program, "args": args, "cwd": str(self.ws), "workspace": str(self.ws)}

    def events(self) -> list[dict]:
        with open_hub() as hub:
            return audit.list_audit_events(hub.conn)


class SubmitTest(WorkspaceCase):
    def test_echo_is_audited_under_standard_sandbox(self) -> None:
        # commands/os_tool.rs: echo_is_audited_under_standard_sandbox
        stamp = slice_stamp.registered("task-p5", None, "cursor")
        with open_hub() as hub:
            result = os_tool.submit(hub, self.req("echo", ["p5-ok"]), "standard", 5.0, stamp)
        self.assertEqual((result["status"], result["decision"], result["exit_code"]), ("ran", "allow", 0))
        self.assertIn("p5-ok", result["stdout"])
        self.assertNotIn("reason", result)
        events = self.events()
        self.assertEqual(len(events), 1)
        self.assertEqual((events[0]["operation"], events[0]["status"]), ("os_tool.ran", "approved"))
        for text in ("p5-ok", "task-p5", "registered"):
            self.assertIn(text, events[0]["process_json"])
        process = json.loads(events[0]["process_json"])
        self.assertEqual(sorted(process), sorted([
            "kind", "cmdline", "exe", "cwd", "decision", "exit_code", "timed_out", "duration_ms",
            "stdout_preview", "stderr_preview", "proposed_id", "task_id", "agent", "attribution"]))
        self.assertEqual((process["cmdline"], process["exe"], process["proposed_id"]), (["echo", "p5-ok"], "echo", None))
        self.assertEqual(events[0]["process_json"], json.dumps(process, sort_keys=True, separators=(",", ":"),
                                                               ensure_ascii=False))

    def test_bash_is_denied_and_quarantined(self) -> None:
        # commands/os_tool.rs: bash_is_denied_and_quarantined
        with open_hub() as hub:
            result = os_tool.submit(hub, self.req("bash", ["-c", "echo pwned"]), "permissive")
        self.assertEqual(result["status"], "denied")
        events = self.events()
        self.assertEqual((events[0]["operation"], events[0]["status"]), ("os_tool.denied", "quarantined"))
        self.assertIn('"attribution":"unknown"', events[0]["process_json"])

    def test_mutating_tool_proposes_then_approve_runs(self) -> None:
        # commands/os_tool.rs: mutating_git_proposes_then_approve_runs, with `touch` in place of
        # `git commit --help` so the approved run is a harmless write inside the temp dir.
        stamp = slice_stamp.registered("task-git", "sess-git", None)
        with open_hub() as hub:
            proposed = os_tool.submit(hub, self.req("touch", ["made.txt"]), "standard", 5.0, stamp,
                                      {"schedule_gate": {"task_id": "t1"}, "kind": "not-overwritten"})
        self.assertEqual(proposed["status"], "needs_approval")
        self.assertFalse((self.ws / "made.txt").exists())
        with open_hub() as hub:
            ran = os_tool.approve(hub, proposed["audit_id"], 5.0)
        self.assertEqual((ran["status"], ran["decision"], ran["exit_code"]), ("ran", "approved", 0))
        self.assertTrue((self.ws / "made.txt").exists())
        proposal_row, ran_row = self.events()
        self.assertEqual((proposal_row["status"], ran_row["status"]), ("approved", "approved"))
        process = json.loads(ran_row["process_json"])
        self.assertEqual(process["proposed_id"], proposed["audit_id"])
        self.assertEqual((process["kind"], process["schedule_gate"], process["task_id"], process["session_id"],
                          process["attribution"]), ("os_tool", {"task_id": "t1"}, "task-git", "sess-git", "registered"))
        self.assertEqual(ran_row["root_path"], str(self.ws))
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            os_tool.approve(hub, proposed["audit_id"], 5.0)
        self.assertEqual((str(caught.exception), caught.exception.status), ("os_tool proposal is already approved", 409))

    def test_hard_denied_proposal_is_quarantined_not_run(self) -> None:
        process = {"kind": "os_tool", "cmdline": ["bash", "-c", "touch x"], "cwd": str(self.ws)}
        with open_hub() as hub:
            event = audit.record_audit_event(hub, str(self.ws), str(self.ws), "os_tool.proposed", json.dumps(process))
            with self.assertRaises(JobError) as caught:
                os_tool.approve(hub, event["id"], 5.0)
        self.assertEqual(str(caught.exception), "os_tool proposal is hard-denied and cannot be approved")
        self.assertEqual(self.events()[0]["status"], "quarantined")
        self.assertFalse((self.ws / "x").exists())

    def test_malformed_proposals(self) -> None:
        cases = [({"kind": "other"}, "audit event is not an os_tool proposal"),
                 ({"kind": "os_tool"}, "os_tool proposal missing cmdline"),
                 ({"kind": "os_tool", "cmdline": [1, None]}, "os_tool proposal has an empty cmdline")]
        for process, error in cases:
            with self.subTest(error=error), open_hub() as hub:
                event = audit.record_audit_event(hub, "", str(self.ws), "os_tool.proposed", json.dumps(process))
                with self.assertRaises(JobError) as caught:
                    os_tool.approve(hub, event["id"], 5.0)
                self.assertEqual(str(caught.exception), error)

    def test_strictness_comes_from_settings(self) -> None:
        self.ca_home.mkdir(parents=True, exist_ok=True)
        (self.ca_home / "settings.toml").write_text(
            'schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n[orchestration]\nsandbox_strictness = "strict"\n\n'
            f'[[workspace]]\npath = "{self.ws}"\norchestration = {{ sandbox_strictness = "permissive" }}\n')
        self.assertEqual(os_tool.effective_strictness(None), "strict")
        self.assertEqual(os_tool.effective_strictness(str(self.ws)), "permissive")
        body = {"program": "echo", "args": ["x"], "cwd": str(self.ws), "workspace": None}
        result = os_tool_routes.hub_run_os_tool(Request(args=(), query={}, json=body))
        self.assertEqual((result["status"], result["reason"]), ("denied", "sandbox requires an absolute workspace"))
        result = os_tool_routes.hub_run_os_tool(Request(args=(), query={}, json={**body, "workspace": str(self.ws)}))
        self.assertEqual(result["status"], "ran")


class OsToolOverHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.ws = self.home / "ws"
        self.ws.mkdir()

    def test_both_routes_need_the_overseer(self) -> None:
        self.assertEqual({r.role for r in os_tool_routes.ROUTES}, {routes.OVERSEER})
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        body = {"program": "touch", "args": ["x"], "cwd": str(self.ws), "workspace": str(self.ws)}
        for path, sent in (("/ca/os-tool/run", body), ("/ca/os-tool/approve", {"audit_id": "x"})):
            with self.subTest(path=path):
                self.assertEqual(self.call("POST", path, sent, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))
        self.assertFalse((self.ws / "x").exists())

    def test_pending_approve_run_end_to_end(self) -> None:
        self.start()
        body = {"program": "touch", "args": ["approved.txt"], "cwd": str(self.ws), "workspace": str(self.ws),
                "stamp": {"task_id": "task-1", "agent": "codex", "attribution": "registered"}}
        status, _, proposed = self.call("POST", "/ca/os-tool/run", body)
        self.assertEqual((status, proposed["status"], proposed["reason"]),
                         (200, "needs_approval", "`touch` is not on the standard auto-allow list"))
        self.assertFalse((self.ws / "approved.txt").exists())
        status, _, pending = self.call("GET", "/ca/audit?pending_only=true")
        self.assertEqual((status, [e["id"] for e in pending]), (200, [proposed["audit_id"]]))
        status, _, ran = self.call("POST", "/ca/os-tool/approve", {"audit_id": proposed["audit_id"]})
        self.assertEqual((status, ran["status"], ran["decision"], ran["exit_code"], ran["stdout"], ran["timed_out"]),
                         (200, "ran", "approved", 0, "", False))
        self.assertTrue((self.ws / "approved.txt").is_file())
        status, _, again = self.call("POST", "/ca/os-tool/approve", {"audit_id": proposed["audit_id"]})
        self.assertEqual((status, again), (409, {"error": "os_tool proposal is already approved"}))
        status, _, missing = self.call("POST", "/ca/os-tool/approve", {"audit_id": "nope"})
        self.assertEqual((status, missing), (404, {"error": "not found: audit event nope"}))
        status, _, echoed = self.call("POST", "/ca/os-tool/run", {**body, "program": "pwd", "args": [], "stamp": None})
        self.assertEqual((status, echoed["status"], echoed["stdout"].strip()), (200, "ran", str(self.ws)))

    def test_refusals(self) -> None:
        self.start()
        base = {"program": "echo", "args": [], "cwd": str(self.ws), "workspace": str(self.ws)}
        cases = [
            ({**base, "args": "x"}, "args must be a list of strings"),
            ({**base, "cwd": " /x"}, "cwd must be an absolute path"),
            ({**base, "workspace": "rel"}, "workspace must be an absolute path"),
            ({**base, "stamp": {"attribution": "guessed"}},
             "stamp.attribution must be one of registered, observed, external, inferred, unknown"),
            ({**base, "stamp": {"task_id": 3}}, "stamp.task_id must be a string or null"),
            ({k: v for k, v in base.items() if k != "program"}, "program must be a string"),
        ]
        for body, error in cases:
            with self.subTest(error=error):
                self.assertEqual(self.call("POST", "/ca/os-tool/run", body)[::2], (400, {"error": error}))
        self.assertEqual(self.call("GET", "/ca/audit")[2], [])


if __name__ == "__main__":
    unittest.main()
