"""A running control has every seam wired, or the seam is listed here (lane WIRE-SEAMS).

``seam_audit.audit()`` starts control on 127.0.0.1 port 0 over temp dirs and reads each seam in the
inventory. This test fails for any seam that is still a stub and is not in ``ALLOWED_UNPORTED``,
and for any entry here that is wired (so the list cannot rot). The list is the source of the table
"Seams still unported" in ``docs/planning/dashboard-migration.md``.

The second half calls wired seams through the real wiring, offline: fake CLIs on a temp ``PATH``,
temp ``HOME`` and ``CA_HOME``, nothing on the network.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import seam_audit
from test_llm_support import LlmEnv

from src.agents import lifecycle, seam_wiring
from src.agents.agent import llm_seam, memory_recall
from src.agents.harness import bridges
from src.agents.harness.capture import seams as capture_seams
from src.agents.memory import consolidation
from src.agents.routes import schedule as schedule_routes
from src.agents.store import memories, open_hub, schedule_gate, schedule_tick, tasks_branch
from src.server import accounts
from src.server.serving import serve

SRC = Path(__file__).resolve().parents[1] / "src"
ABOUT = "No Rust original"

# Seams a running control still answers with a stub. name -> (Rust path at fd1d01ee, Rust lines, what needs it).
# Lines are the functions the port would need, with the helpers only they use; tests are not counted.
DELIVER = "POST /ca/harness/inject with a task for a live managed session"
ALLOWED_UNPORTED: dict[str, tuple[str, int, str]] = {
    "bridges.deliver_codex_task": (
        "crates/hub/src/bridge/channels/chat/mod.rs 98-250, turn.rs 1-175, reply.rs 1-63 (app-server JSON-RPC "
        "turn, reply routing)", 385, DELIVER + " (Codex)"),
    "tasks.remote_peer_dispatch": (
        "crates/hub/src/peer.rs and store/tasks/mod.rs 263-318 (TCP delegation, pairing token)", 225,
        "workflow steps with a `peer`: creating and advancing a task refuse them with 501; they change the audit "
        "order the workflow goldens pin"),
    "episodic.seams.consolidate": (
        "none (D8 design phase 4, not a Rust port; owned by the episodic lane)", 0,
        "T1 to T2 consolidation of episodic events"),
}

# Every file under control/src that spells "not ported yet" is a known seam home.
SEAM_HOMES = {
    "agents/agent/commands.py", "agents/agent/llm_seam.py", "agents/agent/memory_recall.py",
    "agents/episodic/seams.py", "agents/harness/bridges.py", "agents/harness/capture/seams.py",
    "agents/llm/llm.py", "agents/mcp_config/seams.py", "agents/routes/run.py", "agents/routes/schedule.py",
    "agents/store/schedule_tick.py",
    "agents/store/tasks.py",
}


def stubs(readings: list[seam_audit.Reading]) -> set[str]:
    return {r.name for r in readings if not r.wired}


def table() -> str:
    """The rows of the doc table, from ALLOWED_UNPORTED."""
    return "\n".join(f"| `{name}` | {rust} | {lines} | {needed} |"
                     for name, (rust, lines, needed) in ALLOWED_UNPORTED.items())


class AuditTest(unittest.TestCase):
    def test_every_seam_of_a_running_control_is_wired_or_allowed(self) -> None:
        readings = seam_audit.audit()
        unwired = stubs(readings)
        self.assertEqual(unwired - set(ALLOWED_UNPORTED), set(), "a seam is still a stub; wire it or list it")
        self.assertEqual(set(ALLOWED_UNPORTED) - unwired, set(), "an allowed seam is wired now; delete its entry")
        self.assertEqual(len({r.name for r in readings}), len(readings), "inventory names are unique")

    def test_every_entry_says_where_the_rust_is_and_what_needs_it(self) -> None:
        for name, (rust, lines, needed) in ALLOWED_UNPORTED.items():
            with self.subTest(name):
                self.assertTrue(rust.strip() and needed.strip())
                self.assertIsInstance(lines, int)
                self.assertGreaterEqual(lines, 0)
                if lines:
                    self.assertTrue(rust.startswith("crates/"), rust)

    def test_the_inventory_names_every_stub_adapter_and_capture_field(self) -> None:
        self.assertEqual(set(seam_audit.BRIDGE_STUBS), set(bridges._STUBS.values()))  # noqa: SLF001
        self.assertEqual(set(seam_audit.BRIDGE_ADAPTERS), {f.__name__ for f in bridges._ADAPTERS})  # noqa: SLF001
        fields = {name for name, value in capture_seams.Seams().__dict__.items()
                  if getattr(value, "not_ported", None) is not None}
        self.assertEqual(set(seam_audit.CAPTURE_FIELDS), fields)

    def test_no_new_seam_home_hides_outside_the_inventory(self) -> None:
        found = set()
        for path in SRC.rglob("*.py"):
            relative = path.relative_to(SRC).as_posix()
            if relative.startswith(("agents/cli/",)):
                continue
            if re.search(r"not ported yet|unported_|_not_ported|NOT_PORTED", path.read_text(encoding="utf-8")):
                found.add(relative)
        extra = found - SEAM_HOMES - {"agents/mcp_config/__init__.py", "agents/store/tasks_branch.py",
                                      "agents/store/schedule_gate.py", "agents/memory/consolidation.py",
                                      "agents/seam_wiring.py"}
        self.assertEqual(extra, set(), "a file names a not-ported seam; add it to seam_audit.INVENTORY and SEAM_HOMES")

    def test_the_stubs_return_when_control_stops(self) -> None:
        with seam_audit.running_control():
            self.assertTrue(all(r.wired for r in seam_audit.read() if r.name not in ALLOWED_UNPORTED))
        after = {r.name: r.wired for r in seam_audit.read()}
        for name in ("memory_recall.RECALL", "schedule_gate.OS_TOOL_SUBMIT", "tasks_branch gate evaluator",
                     "memory.consolidation summarizer", "routes.schedule.QUOTA_PROBE",
                     "bridges.latest_muse_session_id", "capture.Seams.register_harness_session"):
            self.assertFalse(after[name], name)
        self.assertIs(memory_recall.RECALL, memory_recall.unported_recall)
        self.assertEqual(capture_seams.WIRED, {})

    def test_a_fake_installed_before_start_is_kept_and_restored(self) -> None:
        fake = lambda hub, request, metadata: {"status": "ran"}  # noqa: E731
        with mock.patch.object(schedule_gate, "OS_TOOL_SUBMIT", fake), seam_audit.running_control():
            self.assertIs(schedule_gate.OS_TOOL_SUBMIT, fake)
        self.assertIs(schedule_gate.OS_TOOL_SUBMIT, None)

    def test_two_servers_keep_the_seams_until_the_last_one_stops(self) -> None:
        with seam_audit.running_control():
            with seam_audit.running_control():
                self.assertIsNot(memory_recall.RECALL, memory_recall.unported_recall)
            self.assertIsNot(memory_recall.RECALL, memory_recall.unported_recall)  # the first is still up
        self.assertIs(memory_recall.RECALL, memory_recall.unported_recall)

    def test_the_hooks_are_registered_once_the_routes_are_built(self) -> None:
        from src.server import routes

        routes.table()
        self.assertIn(seam_wiring.install, lifecycle._starts)  # noqa: SLF001
        self.assertIn(seam_wiring.uninstall, lifecycle._stops)  # noqa: SLF001

    def test_the_doc_table_matches_the_allowed_list(self) -> None:
        doc = (Path(__file__).resolve().parents[2] / "docs/planning/dashboard-migration.md").read_text(encoding="utf-8")
        for line in table().splitlines():
            self.assertIn(line, doc)


class Serving(LlmEnv):
    """A control over the temp dirs of ``LlmEnv`` (HOME, CA_HOME, XDG_*, a PATH of fake CLIs)."""

    def setUp(self) -> None:
        super().setUp()
        self.token = accounts.bootstrap_overseer("cross")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def fake_cli(self, name: str, script: str) -> Path:
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + script)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def call(self, method: str, path: str, body: object = None) -> tuple[int, object]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            data = None if body is None else json.dumps(body).encode()
            connection.request(method, path, body=data, headers={"Authorization": f"Bearer {self.token}",
                                                                 "Content-Type": "application/json"})
            response = connection.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
        finally:
            connection.close()


class RecallTest(Serving):
    def test_recall_returns_global_and_own_workspace_memories_only(self) -> None:
        # embeddings.rs search_memories_for_workspace_recall; the vector half is out of reach offline
        # (no model in a temp home), so only the text half ranks.
        with open_hub() as hub:
            for scope, workspace, body in (("global", None, "the checkout retry rule applies everywhere"),
                                           ("workspace", "/w/mine", "checkout retry policy of this repo"),
                                           ("workspace", "/w/other", "checkout retry policy of another repo")):
                memories.write_memory(hub, "short_term", scope, "claude", workspace, None, body, [])
        self.assertIsNot(memory_recall.RECALL, memory_recall.unported_recall)
        with open_hub() as hub, mock.patch("sys.stderr"):
            hits = memory_recall.RECALL(hub, "checkout retry", 5, "/w/mine")
        self.assertEqual(sorted(record["workspace_path"] or "" for record, _score in hits), ["", "/w/mine"])
        self.assertTrue(all(isinstance(score, float) and score > 0 for _record, score in hits))

    def test_the_limit_and_the_prompt_block(self) -> None:
        with open_hub() as hub:
            for index in range(4):
                memories.write_memory(hub, "short_term", "global", "claude", None, None, f"shared retry note {index}", [])
        with open_hub() as hub, mock.patch("sys.stderr"):
            self.assertEqual(len(memory_recall.RECALL(hub, "retry note", 2, "/w")), 2)
            self.assertEqual(len(memory_recall.RECALL(hub, "retry note", 0, "/w")), 1)  # at least one, as Rust
        workspace = self.root / "ws"
        workspace.mkdir()
        prompt: list[str] = []
        with mock.patch("sys.stderr"):
            found = memory_recall.append_recalled_memories(prompt, "retry note", str(workspace))
        self.assertIsNotNone(found)
        self.assertIn("Recalled Shared Memory", "".join(prompt))


class GateTest(Serving):
    def setUp(self) -> None:
        super().setUp()
        os.environ["PATH"] = f"{self.bin}{os.pathsep}/usr/bin{os.pathsep}/bin"  # wc; LlmEnv restores PATH
        self.workspace = self.root / "ws"
        self.workspace.mkdir()
        (self.workspace / "a.txt").write_text("one\ntwo\n")

    def test_a_command_criterion_runs_through_os_tool(self) -> None:
        # gate.rs evaluate_one: an allowed program (`wc` under the default strictness) runs and is audited
        subject = {"id": "t1", "workspace": str(self.workspace), "attempt": 1, "stage": 0,
                   "criteria": [{"kind": "command", "program": "wc", "args": ["-l", "a.txt"],
                                 "check": "exit_code_zero"}],
                   "combinator": "all", "token_baseline": {}, "agents": ["claude"],
                   "audit_operation": "task.branch_checked", "audit_key": "task_id"}
        with open_hub() as hub:
            result = tasks_branch._evaluate(hub, subject)  # noqa: SLF001
            operations = [e["operation"] for e in __import__("src.agents.store.audit", fromlist=["x"]).list_audit_events(hub.conn)]
        self.assertEqual((result["passed"], result["pending"]), (True, False), result)
        self.assertIn("os_tool.ran", operations)
        self.assertIn("task.branch_checked", operations)

    def test_a_program_needing_approval_waits_as_a_proposal(self) -> None:
        subject = {"id": "t2", "workspace": str(self.workspace), "attempt": 1, "stage": None,
                   "criteria": [{"kind": "command", "program": "make", "args": ["test"], "check": "exit_code_zero"}],
                   "combinator": "all", "token_baseline": {}, "agents": ["claude"],
                   "audit_operation": "schedule.gate_checked", "audit_key": "schedule_id"}
        with open_hub() as hub:
            result = schedule_gate.evaluate_gate_subject(hub, subject)
        self.assertEqual((result["passed"], result["pending"]), (False, True))
        self.assertIn("auto-allow list", result["outcomes"][0]["detail"])  # os_tool's own reason
        self.assertNotIn("not wired", result["outcomes"][0]["detail"])

    def test_a_hard_denied_program_fails_the_criterion(self) -> None:
        with open_hub() as hub:
            outcome = schedule_gate.os_tool_submit(
                hub, {"program": "sh", "args": ["-c", "true"], "cwd": str(self.workspace),
                      "workspace": str(self.workspace)},
                schedule_gate.proposal_metadata("t3", 0, "command:0", 1, None))
        self.assertEqual(outcome["status"], "denied")

    def test_the_branch_evaluator_routes_a_stage(self) -> None:
        with open_hub() as hub:
            result = tasks_branch._evaluate(hub, {  # noqa: SLF001
                "id": "t4", "workspace": str(self.workspace), "attempt": 1, "stage": 0, "criteria": [],
                "combinator": "all", "token_baseline": {}, "agents": [], "audit_operation": "task.branch_checked",
                "audit_key": "task_id"})
        self.assertEqual(result, {"passed": True, "pending": False, "outcomes": []})

    def test_outside_a_running_control_the_branch_says_where_to_run_it(self) -> None:
        seam_wiring.uninstall()
        self.addCleanup(seam_wiring.install)
        with open_hub() as hub, self.assertRaises(Exception) as caught:
            tasks_branch._evaluate(hub, {})  # noqa: SLF001
        text = str(caught.exception)
        self.assertEqual(caught.exception.status, 501)
        self.assertIn("running control", text)
        self.assertNotIn("Tauri", text)


class LlmTest(Serving):
    def test_the_orchestrator_client_runs_a_provider_cli(self) -> None:
        self.fake_cli("ollama", 'echo "summary of: $2 $3"\n')
        reply = llm_seam.client().chat_completion({"provider": "ollama", "model": "m"}, "hello", None, "Test", None, None)
        self.assertEqual(reply.strip(), "summary of: m hello")
        self.assertTrue(llm_seam.client().is_direct_http_provider("openai", None))

    def test_consolidation_over_http_uses_the_client(self) -> None:
        # routes/memory.py calls consolidate() with no summarizer: it was a 503 until the hook wired one
        self.fake_cli("ollama", 'echo "One durable note about the retry policy"\n')
        with open_hub() as hub:
            for body in ("retry the checkout payment call", "retry the checkout payment twice more"):
                memories.write_memory(hub, "short_term", "global", "claude", None, None, body, [])
        status, report = self.call("POST", "/ca/memory/consolidate", {"model_config": {"provider": "ollama", "model": "m"}})
        self.assertEqual(status, 200, report)
        self.assertEqual((report["clusters"], report["consolidated"], report["skipped"]), (1, 1, 0))
        with open_hub() as hub:
            episodic = memories.list_memories(hub, None, memories.EPISODIC, None, False)
        self.assertEqual([m["body"].strip() for m in episodic], ["One durable note about the retry policy"])

    def test_a_connected_attached_endpoint_is_accepted_and_a_missing_one_is_none(self) -> None:
        from src.agents.llm import llm

        self.assertIsNone(llm._attached_endpoint(None, "connected"))  # noqa: SLF001
        self.assertEqual(llm._attached_endpoint(" http://127.0.0.1:9/v1 ", "connected"), "http://127.0.0.1:9/v1")  # noqa: SLF001
        with self.assertRaises(Exception) as caught:
            llm._attached_endpoint("http://127.0.0.1:9/v1", "disconnected")  # noqa: SLF001
        self.assertEqual(caught.exception.status, 400)


class QuotaTest(Serving):
    def test_the_schedule_poller_probe_reads_a_local_provider_without_the_network(self) -> None:
        probed = schedule_routes.QUOTA_PROBE("ollama")
        self.assertIsNot(schedule_routes.QUOTA_PROBE, schedule_tick.unported_quota_probe)
        self.assertEqual((probed["agent_id"], probed["status"]), ("ollama", "unavailable"))
        self.assertEqual(schedule_tick.classify_quota(probed)["state"], "unavailable")
        unknown = schedule_routes.QUOTA_PROBE("nobody")
        self.assertEqual((unknown["status"], unknown["detail"]), ("unavailable", "Unknown provider agent id"))

    def test_a_probe_that_raises_is_an_unavailable_row(self) -> None:
        with mock.patch("src.agents.providers.quotas.probe_agent_quota", side_effect=OSError("boom")):
            probed = seam_wiring.live_quota_probe("claude")
        self.assertEqual(probed["status"], "unavailable")
        self.assertIn("boom", probed["detail"])


class CaptureTest(Serving):
    def test_a_cursor_poll_registers_its_session_through_the_store(self) -> None:
        # ProductionSeamsTest used to see "not ported yet: register_harness_session" here
        from src.agents.harness.capture import cursor
        from src.agents.harness.capture.context import Capture
        from src.agents.harness.capture.dirnames import cursor_dir_name
        from src.agents.providers.deps import Deps

        cx = Capture(deps=Deps.offline(str(self.user_home)))
        chat = Path(cx.cursor_projects()) / cursor_dir_name("/w") / "agent-transcripts" / "c1" / "c1.jsonl"
        chat.parent.mkdir(parents=True)
        chat.write_text('{"role":"assistant","message":{"content":[{"type":"text","text":"hi"}]}}\n', encoding="utf-8")
        with open_hub() as hub:
            outcome = cursor.capture_cursor_session(hub, cx, "/w", "c1", None)
            sessions = capture_seams.get_harness_session(hub, "cursor", "/w")
        self.assertTrue(outcome["transcript_found"])
        self.assertEqual((sessions["disk_session_id"], sessions["mode"]), ("c1", "observed"))

    def test_the_helpers_are_the_owners(self) -> None:
        seams = capture_seams.Seams()
        self.assertEqual(seams.qwen_disk_session_id("managed-123e4567-e89b-42d3-a456-426614174000"),
                         "123e4567-e89b-42d3-a456-426614174000")
        self.assertEqual(seams.muse_disk_session_id("managed-123e4567-e89b-42d3-a456-426614174000"),
                         "123e4567-e89b-42d3-a456-426614174000")
        self.assertTrue(any(pid == os.getpid() for pid, _line in seams.list_process_lines()))
        with open_hub() as hub:
            managed = seams.register_managed_harness_session(hub, "qwen", "/w", "d", 4242)
        self.assertEqual((managed["mode"], managed["managed_pid"]), ("managed", 4242))

    def test_the_channel_bridges_use_the_same_wiring(self) -> None:
        wired = bridges.channel("audit").capture.seams
        self.assertFalse(wired.register_harness_session.not_ported)
        self.assertFalse(getattr(wired.list_process_lines, "not_ported", False))


class BridgeTest(Serving):
    def test_session_discovery_is_reached_through_the_bridge_names(self) -> None:
        directory = self.user_home / ".cursor/projects/w-proj/agent-transcripts/chat-9"
        directory.mkdir(parents=True)
        (directory / "chat-9.jsonl").write_text("{}\n")
        self.assertEqual(bridges.call("latest_cursor_session_id", "/w/proj"), "chat-9")
        bridges.require("latest_cursor_session_id", "latest_vibe_session_id", "vibe_logs_root",
                        "kill_managed_agy_process")
        self.assertEqual(bridges.fold("latest_cursor_session_id", None, "/w/none"), None)
        self.assertEqual(bridges.call("vibe_logs_root"), str(self.user_home / ".vibe/logs/session"))

    def test_relaunch_discovers_a_session_instead_of_answering_501(self) -> None:
        from src.agents.harness import relaunch

        directory = self.user_home / ".qwen/projects/-w-proj/chats"
        directory.mkdir(parents=True)
        (directory / "11111111-1111-4111-8111-111111111111.jsonl").write_text("{}\n")
        self.assertEqual(relaunch.latest_session_id("qwen", "/w/proj"), "11111111-1111-4111-8111-111111111111")

    def test_the_unported_delivery_is_still_a_501_and_names_the_function(self) -> None:
        with self.assertRaises(bridges.NotPorted) as caught:
            bridges.require("deliver_codex_task")
        self.assertEqual((str(caught.exception), caught.exception.status), ("not ported yet: deliver_codex_task", 501))

    def test_inject_answers_for_every_harness_but_codex_while_control_serves(self) -> None:
        # Rust answered 200 `unavailable` for Claude, and for an unregistered session of every other
        # harness; only Codex is still a 501 here.
        workspace = self.root / "inject-ws"
        workspace.mkdir()
        for harness in ("claude", "grok", "gemini", "cursor", "vibe", "qwen", "muse", "kimi", "hermes"):
            with self.subTest(harness):
                status, body = self.call("POST", "/ca/harness/inject", {
                    "harness": harness, "workspace": str(workspace), "body": "go", "is_task": True, "is_wake": False})
                self.assertEqual((status, body["harness"], body["status"], body["pid"]), (200, harness, "unavailable", None))
        status, body = self.call("POST", "/ca/harness/inject", {
            "harness": "chat", "workspace": str(workspace), "body": "go", "is_task": True, "is_wake": False})
        self.assertEqual((status, body["error"] if isinstance(body, dict) else body), (501, "not ported yet: deliver_codex_task"))

    def test_start_managed_answers_for_cursor_gemini_kimi_and_hermes(self) -> None:
        # no CLI is installed on the temp PATH, so each start refuses with its own spawn error, never a 501
        workspace = self.root / "start-ws"
        workspace.mkdir()
        for harness in ("cursor", "gemini", "kimi", "hermes"):
            with self.subTest(harness):
                status, body = self.call("POST", "/ca/harness/managed/start", {
                    "harness": harness, "workspace": str(workspace), "disk_session_id": "x", "prompt": "hi"})
                self.assertNotEqual(status, 501, body)
                self.assertIn("failed to spawn", str(body))


class McpSeamsTest(Serving):
    def test_the_owners_answer(self) -> None:
        from src.agents.mcp_config import seams

        with open_hub() as hub:
            self.assertTrue(str(seams.servers_dir(hub)).startswith(str(self.home)))
        self.assertTrue(seams.workspace_server_name("/w/proj"))
        self.assertTrue(any(pid == os.getpid() for pid, _line in seams.list_process_lines()))


class RoutesStillAnswer(Serving):
    def test_a_workflow_with_a_branch_advances_over_http(self) -> None:
        workspace = self.root / "ws"
        workspace.mkdir()
        status, _ = self.call("PATCH", "/ca/team", {"id": "claude", "enrolled": True})
        self.assertEqual(status, 200)
        steps = [{"agent": "claude", "instruction": "build",
                  "branch": {"criteria": [{"kind": "command", "program": "true", "args": [], "check": "exit_code_zero"}],
                             "combinator": "all", "on_pass": {"kind": "done"}, "on_fail": {"kind": "fail"}}}]
        status, task = self.call("POST", "/ca/tasks", {"args": {"title": "branchy", "workspace": str(workspace),
                                                                  "require_human_approval": False, "steps": steps}})
        self.assertEqual(status, 200, task)
        self.assertEqual(self.call("GET", f"/ca/tasks/{task['id']}")[0], 200)


if __name__ == "__main__":
    unittest.main()
