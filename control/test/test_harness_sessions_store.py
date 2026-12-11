"""Harness session registrations: cases ported from ``crates/hub/src/store/agents/sessions.rs``
(``reconcile_pids_detects_live_and_dead_processes``, ``list_and_get_harness_sessions_surface_...``)
and the register/lease rules of ``store/agents/mod.rs``."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from src.agents.store import StoreError, open_hub
from src.agents.store import harness_sessions as hs
from support import TempHome


def row(harness: str, mode: str, pid: int | None) -> dict:
    return {"harness": harness, "workspace": "/abs/repo", "disk_session_id": "s", "leader_socket": None,
            "registered_at": "now", "mode": mode, "state": "ready", "managed_pid": pid, "writer_owner": None,
            "writer_acquired_at": None, "pid_alive": None}


class ReconcileTest(unittest.TestCase):
    def test_reconcile_pids_detects_live_and_dead_processes(self) -> None:  # reconcile_pids_detects_live_...
        sessions = [row("gemini", "managed", os.getpid()), row("muse", "managed", 9_999_999),
                    row("chat", "observed", None)]
        hs.reconcile_pids(sessions)
        self.assertEqual([s["pid_alive"] for s in sessions], [True, False, None])

    def test_an_unreadable_process_table_gives_unknown_not_dead(self) -> None:
        sessions = [row("gemini", "managed", 5), row("chat", "observed", None)]
        hs.reconcile_pids(sessions, lambda: None)
        self.assertEqual([s["pid_alive"] for s in sessions], [None, None])
        calls = []
        hs.reconcile_pids([row("chat", "observed", None)], lambda: calls.append(1) or set())
        self.assertEqual(calls, [], "no managed pid: the table is not read")


class StoreTest(TempHome):
    def test_list_and_get_surface_reconciled_pid_and_writer_lease(self) -> None:  # list_and_get_harness_...
        ws = "/tmp/ca-reconcile-ws"
        with open_hub() as hub:
            reg = hs.register_managed_harness_session(hub, "cursor", ws, "thread-live", os.getpid())
            self.assertEqual((reg["pid_alive"], reg["mode"], reg["state"]), (True, "managed", "ready"))
            hs.acquire_harness_writer(hub, "cursor", ws, "worker-1")
            fetched = hs.get_harness_session(hub, "cursor", ws)
            self.assertEqual((fetched["pid_alive"], fetched["writer_owner"], fetched["state"]),
                             (True, "worker-1", "busy"))
            self.assertIsNotNone(fetched["writer_acquired_at"])
            hs.register_managed_harness_session(hub, "muse", "/tmp/ca-dead-ws", "thread-dead", 9_999_999)
            listed = {s["harness"]: s for s in hs.list_harness_sessions(hub)}
        self.assertEqual((listed["cursor"]["pid_alive"], listed["cursor"]["writer_owner"]), (True, "worker-1"))
        self.assertEqual((listed["muse"]["pid_alive"], listed["muse"]["managed_pid"], listed["muse"]["writer_owner"]),
                         (False, 9_999_999, None))
        self.assertEqual(list(listed["muse"]), list(hs._FIELDS) + ["pid_alive"])

    def test_register_trims_checks_and_resets_a_pair_to_observed(self) -> None:
        with open_hub() as hub:
            with self.assertRaises(StoreError) as caught:
                hs.register_harness_session(hub, "chat", "relative/repo", "t", None)
            self.assertEqual(str(caught.exception), "invalid argument: harness session workspace must be an absolute path")
            with self.assertRaises(StoreError) as caught:
                hs.register_harness_session(hub, " ", "/abs", "t", None)
            self.assertIn("requires harness, absolute workspace, and disk session id", str(caught.exception))
            hs.register_managed_harness_session(hub, "chat", "/abs/repo", "t1", 42)
            hs.acquire_harness_writer(hub, "chat", "/abs/repo", "w")
            again = hs.register_harness_session(hub, " chat ", " /abs/repo ", " t2 ", "/sock")
            self.assertEqual((again["harness"], again["workspace"], again["disk_session_id"]), ("chat", "/abs/repo", "t2"))
            stored = hs.get_harness_session(hub, "chat", "/abs/repo")
        self.assertEqual((stored["mode"], stored["state"], stored["managed_pid"], stored["writer_owner"],
                          stored["leader_socket"]), ("observed", "ready", None, None, "/sock"))
        self.assertRegex(stored["registered_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?\+00:00$")

    def test_with_state_stop_finish_and_disk_id_updates(self) -> None:
        with open_hub() as hub:
            reg = hs.register_managed_harness_session_with_state(hub, "claude", "/abs/repo", "channel:1", None, "queued")
            self.assertEqual((reg["state"], reg["managed_pid"], reg["pid_alive"]), ("queued", None, None))
            hs.register_managed_harness_session(hub, "chat", "/abs/repo", "t", 77)
            self.assertFalse(hs.finish_managed_harness_process(hub, "chat", "/abs/repo", 78, True))
            self.assertTrue(hs.finish_managed_harness_process(hub, "chat", "/abs/repo", 77, False))
            self.assertEqual(hs.get_harness_session(hub, "chat", "/abs/repo")["state"], "unavailable")
            hs.register_managed_harness_session(hub, "chat", "/abs/repo", "t", 77)
            self.assertTrue(hs.finish_managed_harness_process(hub, "chat", "/abs/repo", 77, True))
            self.assertEqual(hs.get_harness_session(hub, "chat", "/abs/repo")["state"], "queued")
            stopped = hs.mark_harness_session_stopped(hub, "chat", "/abs/repo")
            self.assertEqual((stopped["state"], stopped["managed_pid"], stopped["mode"]), ("stopped", None, "managed"))
            self.assertIsNone(hs.mark_harness_session_stopped(hub, "grok", "/abs/repo"))
            hs.update_managed_harness_disk_session_id(hub, "chat", "/abs/repo", " thread-9 ")
            self.assertEqual(hs.get_harness_session(hub, "chat", "/abs/repo")["disk_session_id"], "thread-9")
            with self.assertRaises(StoreError) as caught:
                hs.update_managed_harness_disk_session_id(hub, "grok", "/abs/repo", "x")
            self.assertEqual(str(caught.exception), "not found: managed grok harness session at /abs/repo")
            with self.assertRaises(StoreError):
                hs.update_managed_harness_disk_session_id(hub, "chat", "/abs/repo", "  ")

    def test_the_writer_lease_is_never_stolen(self) -> None:
        with open_hub() as hub:
            hs.register_harness_session(hub, "chat", "/abs/obs", "t", None)
            hs.register_managed_harness_session(hub, "chat", "/abs/repo", "t", 1)
            with self.assertRaisesRegex(StoreError, "harness writer owner must not be empty"):
                hs.acquire_harness_writer(hub, "chat", "/abs/repo", " ")
            hs.acquire_harness_writer(hub, "chat", "/abs/repo", "w1")
            with self.assertRaisesRegex(StoreError, r"already has an active writer \(w1\)"):
                hs.acquire_harness_writer(hub, "chat", "/abs/repo", "w2")
            with self.assertRaisesRegex(StoreError, "observed harness session"):
                hs.acquire_harness_writer(hub, "chat", "/abs/obs", "w")
            with self.assertRaisesRegex(StoreError, "not found: grok harness session at /abs/repo"):
                hs.acquire_harness_writer(hub, "grok", "/abs/repo", "w")
            with self.assertRaisesRegex(StoreError, "not held by this owner"):
                hs.release_harness_writer(hub, "chat", "/abs/repo", "w2", "ready")
            hs.release_harness_writer(hub, "chat", "/abs/repo", " w1 ", "queued")
            self.assertEqual(hs.get_harness_session(hub, "chat", "/abs/repo")["state"], "queued")

    def test_a_row_rust_cannot_read_fails_the_whole_list(self) -> None:
        with open_hub() as hub:
            hs.register_harness_session(hub, "chat", "/abs/repo", "t", None)
            for sql, text in (
                ("UPDATE harness_session_registrations SET mode = 'owned'",
                 "sqlite: invalid argument: unknown harness session mode: owned"),
                ("UPDATE harness_session_registrations SET mode = 'observed', state = 'odd'",
                 "sqlite: invalid argument: unknown harness session state: odd"),
                ("UPDATE harness_session_registrations SET state = 'ready', managed_pid = -1",
                 "sqlite: Integer -1 out of range at index 7"),
                ("UPDATE harness_session_registrations SET managed_pid = 'x'",
                 "sqlite: Invalid column type Text at index: 7, name: managed_pid"),
            ):
                hub.conn.execute(sql)
                with self.assertRaises(StoreError) as caught:
                    hs.list_harness_sessions(hub)
                self.assertEqual(str(caught.exception), text)

    def test_pid_alive_reads_the_injectable_process_table(self) -> None:
        with open_hub() as hub, mock.patch.object(hs, "process_ids", lambda: {7}):
            hs.register_managed_harness_session(hub, "chat", "/abs/a", "t", 7)
            hs.register_managed_harness_session(hub, "grok", "/abs/b", "t", 8)
            self.assertEqual({s["harness"]: s["pid_alive"] for s in hs.list_harness_sessions(hub)},
                             {"chat": True, "grok": False})


if __name__ == "__main__":
    unittest.main()
