"""Lane P7: the task timeline's audit rows (``store/activity/timeline.rs``)."""

from __future__ import annotations

import json

from support import TempHome

from src.agents.store import open_hub, tasks
from src.agents.store.activity import get_task_timeline
from src.agents.store.audit import record_audit_event
from src.agents.store.tasks_steps import parse_step


class TimelineAuditTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        with open_hub() as hub:
            self.task = tasks.create_task(hub, "t", None, [parse_step({"agent": "claude", "instruction": "x"})], 4, True)

    def audit(self, operation: str, path: str, process: dict, status: str = "approved") -> str:
        with open_hub() as hub:
            event = record_audit_event(hub, "/ws", path, operation, json.dumps(process))
            # "denied" is not a status the store writes, but the timeline reads it.
            hub.conn.execute("UPDATE audit_events SET status = ? WHERE id = ?", (status, event["id"]))
        return event["id"]

    def timeline(self) -> dict:
        with open_hub() as hub:
            return get_task_timeline(hub, self.task["id"])

    def test_each_audit_family_maps_to_its_event(self) -> None:
        tid = self.task["id"]
        rows = [
            ("os_tool.ran", "/bin/cargo", {"task_id": tid, "cmdline": ["cargo", 3, "test"], "agent": "gemini"},
             "approved", ("tool", "completed", "Tool execution: cargo test", "gemini")),
            ("os_tool.proposed", "/bin/rm", {"task_id": tid, "attribution": "codex"}, "pending",
             ("tool", "paused", "Tool execution: /bin/rm", "codex")),
            ("os_tool.proposed", "/bin/rm", {"note": f"for {tid}"}, "quarantined",
             ("tool", "failed", "Tool execution: /bin/rm", "system")),
            ("file.write", "src/a.rs", {"task_id": tid}, "approved", ("file", "completed", "File file.write: src/a.rs", "system")),
            ("provider.call", "anthropic", {"task_id": tid}, "approved",
             ("provider_call", "completed", "Model inference: anthropic", "system")),
            ("guardrail.tripped", "/ws", {"subject": {"id": tid}}, "denied", ("gate", "failed", "Gate: guardrail.tripped", "system")),
            ("gate.checked", "/ws", {"task_id": tid}, "pending", ("gate", "completed", "Gate: gate.checked", "system")),
            ("task.paused", "/ws", {"task_id": tid}, "approved", ("transition", "paused", "Transition: task.paused", "system")),
            ("task.failed", "/ws", {"task_id": tid}, "approved", ("transition", "failed", "Transition: task.failed", "system")),
            ("task.branch_routed", "/ws", {"task_id": tid}, "approved",
             ("transition", "completed", "Transition: task.branch_routed", "system")),
        ]
        ids = [self.audit(op, path, process, status) for op, path, process, status, _ in rows]
        self.audit("file.write", "elsewhere", {"task_id": "another-task"})
        timeline = self.timeline()
        found = {e["id"]: e for e in timeline["events"] if e["id"].startswith("evt-audit-")}
        self.assertEqual(len(found), len(rows))
        for audit_id, (op, path, _, status, expected) in zip(ids, rows):
            with self.subTest(operation=op, status=status):
                event = found[f"evt-audit-{audit_id}"]
                self.assertEqual((event["event_type"], event["status"], event["summary"], event["actor"]), expected)
                self.assertEqual(event["detail"], f"Operation: {op} | Path: {path}")
                self.assertEqual((event["metadata"]["operation"], event["metadata"]["status"]), (op, status))
        # The first failed audit row is the failure reason, even while the task is not failed.
        self.assertEqual(timeline["failure_reason"], "Tool execution: /bin/rm")
        self.assertTrue({"gemini", "codex", "system"} <= set(timeline["involved_agents"]))

    def test_failed_task_without_a_failed_row(self) -> None:
        with open_hub() as hub:
            hub.conn.execute("UPDATE tasks SET status = 'failed' WHERE id = ?", (self.task["id"],))
        self.assertEqual(self.timeline()["failure_reason"], "Task terminated in failed status")
