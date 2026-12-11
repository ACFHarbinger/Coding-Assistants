"""Lane P7: a gated task leaves its waiting state when a handoff's wake resolves."""

from __future__ import annotations

from support import TempHome

from src.agents.store import open_hub, tasks
from src.agents.store.tasks_steps import parse_step


def step(agent: str, **extra) -> dict:
    return parse_step({"agent": agent, "instruction": "do it", **extra})


class WakeResolutionTest(TempHome):
    """The default wake policy gates every wake, so a dispatched task waits on approval."""

    def start(self, steps: list[dict], approval: bool = True) -> dict:
        with open_hub() as hub:
            task = tasks.create_task(hub, "gated", None, steps, 4, approval)
            return tasks.advance_task(hub, task["id"], None, None)

    def resolve(self, message_id: str, status: str) -> dict:
        with open_hub() as hub:
            hub.conn.execute("UPDATE wake_requests SET status = ? WHERE message_id = ?", (status, message_id))
            row = hub.conn.execute("SELECT task_id FROM messages WHERE id = ?", (message_id,)).fetchone()
            tasks.apply_wake_resolution_to_task(hub, message_id, status)
            return tasks.get_task(hub, row[0])

    def handoffs(self, task_id: str) -> list[str]:
        with open_hub() as hub:
            rows = hub.conn.execute(
                "SELECT id FROM messages WHERE task_id = ? AND kind = 'handoff' ORDER BY created_at", (task_id,)
            ).fetchall()
        return [r[0] for r in rows]

    def test_delivered_wake_moves_the_task_to_running(self) -> None:
        waiting = self.start([step("claude"), step("gemini")])
        self.assertEqual(waiting["status"], "input_required")
        self.assertEqual(self.resolve(waiting["last_message_id"], "delivered")["status"], "running")

    def test_without_task_approval_the_wait_is_auth_required(self) -> None:
        waiting = self.start([step("claude")], approval=False)
        self.assertEqual(waiting["status"], "auth_required")
        self.assertEqual(self.resolve(waiting["last_message_id"], "delivered")["status"], "running")

    def test_cancelled_wake_fails_the_task_and_clears_the_window(self) -> None:
        waiting = self.start([step("claude", parallel_group="g"), step("gemini", parallel_group="g")])
        self.assertEqual((waiting["status"], waiting["open_agents"]), ("input_required", ["claude", "gemini"]))
        first, second = self.handoffs(waiting["id"])
        # A pending gate keeps the task waiting; once every gate resolved, the cancel fails it.
        self.assertEqual(self.resolve(first, "cancelled")["status"], "input_required")
        failed = self.resolve(second, "delivered")
        self.assertEqual((failed["status"], failed["open_agents"], failed["pending_agents"]), ("failed", [], []))

    def test_one_of_two_gates_resolving_keeps_the_task_waiting(self) -> None:
        waiting = self.start([step("claude", parallel_group="g"), step("gemini", parallel_group="g")])
        first, _ = self.handoffs(waiting["id"])
        self.assertEqual(self.resolve(first, "delivered")["status"], "input_required")

    def test_unrelated_and_pending_resolutions_change_nothing(self) -> None:
        waiting = self.start([step("claude")])
        with open_hub() as hub:
            for message_id, status in ((None, "delivered"), ("  ", "delivered"), ("nope", "delivered"),
                                       (waiting["last_message_id"], "pending")):
                tasks.apply_wake_resolution_to_task(hub, message_id, status)
            self.assertEqual(tasks.get_task(hub, waiting["id"])["status"], "input_required")
