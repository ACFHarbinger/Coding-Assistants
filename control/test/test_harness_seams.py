"""How the harness core treats its provider bridges (``agents.harness.bridges``): an unported bridge
answers 501 before anything is killed, and a wired bridge's error is folded wherever Rust folds it
(``unwrap_or(false)``, ``.ok()?``, ``if let Ok``)."""

from __future__ import annotations

import os
import signal
from unittest import mock

from src.agents.harness import bridges, inject, managed, presence, relaunch, stop
from src.agents.store import open_hub
from src.agents.store import harness_sessions as hs
from src.shared.errors import JobError
from test_harness_processes import HarnessHome


def _raise(error: Exception):
    def failing(*args: object) -> object:
        raise error

    return failing


class HelperTest(HarnessHome):
    def test_require_names_the_unported_function_and_passes_a_wired_one(self) -> None:
        with self.assertRaises(bridges.NotPorted) as caught:
            bridges.require("active_claude_session", "channel_bridge_pids")
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("not ported yet: list_active_claude_sessions", 501))
        with mock.patch.object(bridges, "active_claude_session", lambda ws: None), \
                mock.patch.object(bridges, "channel_bridge_pids", lambda ws: []):
            bridges.require("active_claude_session", "channel_bridge_pids")

    def test_require_passes_a_wired_function_whatever_is_created_after_it(self) -> None:
        # Holds no reference to the stubs, so each one is freed when replaced and its memory can
        # go to the next new function (an id-keyed registry then mistook a port for a stub).
        names = [n for n in vars(bridges) if n.startswith(("latest_", "deliver_")) and callable(getattr(bridges, n))]
        saved = {n: getattr(bridges, n) for n in names}
        self.addCleanup(lambda: [setattr(bridges, n, f) for n, f in saved.items()])
        for name in names:
            setattr(bridges, name, lambda *a: None)  # wired by assignment, as a lane does
        bridges.require(*names)

    def test_fold_keeps_not_ported_and_folds_every_other_error(self) -> None:
        with self.assertRaises(bridges.NotPorted):
            bridges.fold("is_channel_session_live", False, "/abs/repo")
        for error in (RuntimeError("boom"), JobError("claude agents failed", 400), OSError(2, "gone")):
            with self.subTest(error=error), mock.patch.object(bridges, "is_channel_session_live", _raise(error)):
                self.assertFalse(bridges.fold("is_channel_session_live", False, "/abs/repo"))


class NoKillBefore501Test(HarnessHome):
    """An unported bridge must refuse before a kill, not after it."""

    def test_vibe_managed_start_leaves_the_running_worker_alone(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "vibe", "/abs/repo", "old", sleeper.pid)
            with self.assertRaises(JobError) as caught:
                managed.start_managed_harness(hub, "vibe", "/abs/repo", "", "hi")
            self.assertEqual(caught.exception.status, 501)
            self.assertEqual(hs.get_harness_session(hub, "vibe", "/abs/repo")["managed_pid"], sleeper.pid)
        self.assertIsNone(sleeper.poll(), "the managed Vibe worker must still run")

    def test_vibe_logs_root_is_resolved_before_the_kill(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "latest_vibe_session_id_from", lambda r, w, n: None):
            hs.register_managed_harness_session(hub, "vibe", "/abs/repo", "old", sleeper.pid)
            with self.assertRaises(JobError) as caught:
                managed.start_managed_harness(hub, "vibe", "/abs/repo", "", "hi")
            self.assertEqual(str(caught.exception), "not ported yet: vibe_logs_root")
        self.assertIsNone(sleeper.poll())

    def test_grok_stop_leaves_the_row_and_its_process_alone(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "grok", "/abs/repo", "g", sleeper.pid)
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "grok", "/abs/repo")
            self.assertEqual(str(caught.exception), "not ported yet: active_grok_session_for")
            row = hs.get_harness_session(hub, "grok", "/abs/repo")
            self.assertEqual((row["state"], row["managed_pid"]), ("ready", sleeper.pid))
        self.assertIsNone(sleeper.poll())

    def test_claude_stop_with_one_bridge_unported_kills_nothing(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "active_claude_session",
                                                  lambda ws: {"session_id": "c", "pid": sleeper.pid}):
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "claude", "/abs/repo")
            self.assertEqual(caught.exception.status, 501)
        self.assertIsNone(sleeper.poll())

    def test_claude_channel_start_kills_no_prior_session_when_launch_is_unported(self) -> None:
        prior, live = self.sleeper(), self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: False), \
                mock.patch.object(bridges, "active_claude_session", lambda ws: {"session_id": "c", "pid": live.pid}):
            hs.register_managed_harness_session(hub, "claude", "/abs/repo", "c", prior.pid)
            with self.assertRaises(JobError) as caught:
                managed.start_managed_claude_channel(hub, "/abs/repo")
            self.assertEqual(str(caught.exception), "not ported yet: launch_claude_channel_session")
        self.assertIsNone(prior.poll())
        self.assertIsNone(live.poll())

    def test_relaunch_keeps_the_existing_pid_when_discovery_is_unported(self) -> None:
        for harness in ("chat", "claude", "kimi"):
            sleeper = self.sleeper()
            with self.subTest(harness=harness), self.assertRaises(JobError) as caught:
                relaunch.resolve_interactive_relaunch(harness, "/abs/repo", sleeper.pid)
            self.assertEqual(caught.exception.status, 501)
            self.assertIsNone(sleeper.poll())

    def test_relaunch_without_discovery_still_kills(self) -> None:
        sleeper = self.sleeper()
        resolved = relaunch.resolve_interactive_relaunch("opencode", "/abs/repo", sleeper.pid)
        self.assertEqual(resolved["killed_pid"], sleeper.pid)
        self.assertEqual(sleeper.wait(5), -signal.SIGTERM)


class FoldTest(HarnessHome):
    """A wired bridge that fails is folded where Rust folds it."""

    def test_claude_task_inject_delivers_when_the_channel_check_fails(self) -> None:  # inject.rs unwrap_or(false)
        delivered = []
        for error in (RuntimeError("socket gone"), JobError("claude agents failed", 400)):
            with self.subTest(error=error), open_hub() as hub, \
                    mock.patch.object(bridges, "is_channel_session_live", _raise(error)), \
                    mock.patch.object(bridges, "deliver_claude_task",
                                      lambda h, r: delivered.append(r) or {"harness": "claude", "pid": None,
                                                                           "status": "delivered", "detail": "ok"}):
                req = {"harness": "claude", "workspace": "/abs/repo", "session_id": None, "message_id": None,
                       "body": "do it", "is_task": True, "is_wake": False, "model": None, "effort": None,
                       "kimi_mode": None}
                self.assertEqual(inject.inject_harness_with_store(hub, req)["status"], "delivered")
        self.assertEqual(len(delivered), 2)

    def test_claude_stop_skips_a_failed_bridge_lookup(self) -> None:  # stop.rs: if let Ok(...)
        session = self.sleeper()
        with open_hub() as hub, \
                mock.patch.object(bridges, "active_claude_session", lambda ws: {"session_id": "c", "pid": session.pid}), \
                mock.patch.object(bridges, "channel_bridge_pids", _raise(RuntimeError("ps failed"))):
            hs.register_managed_harness_session(hub, "claude", "/abs/repo", "c", 5)
            outcome = stop.stop_managed_harness(hub, "claude", "/abs/repo")
            self.assertEqual(outcome["killed_pids"], [session.pid])
            self.assertEqual(hs.get_harness_session(hub, "claude", "/abs/repo")["state"], "stopped")
        with open_hub() as hub, \
                mock.patch.object(bridges, "active_claude_session", _raise(RuntimeError("claude agents failed"))), \
                mock.patch.object(bridges, "channel_bridge_pids", lambda ws: []), \
                self.assertRaises(JobError) as caught:
            stop.stop_managed_harness(hub, "claude", "/abs/repo")
        self.assertEqual(caught.exception.status, 400)
        self.assertIn("nothing honestly live", str(caught.exception))

    def test_presence_reports_claude_false_when_the_channel_check_fails(self) -> None:  # presence.rs
        with open_hub() as hub, \
                mock.patch.object(bridges, "is_channel_session_live", _raise(JobError("claude agents failed", 400))), \
                mock.patch.object(bridges, "grok_leader_status", lambda ws: {"leader_live": False}):
            out = presence.workspace_agent_presence(hub, "/abs/repo")
        self.assertFalse(out["claude"])

    def test_claude_relaunch_starts_fresh_when_the_session_list_fails(self) -> None:  # mod.rs: .ok()?
        with mock.patch.object(bridges, "active_claude_session", _raise(RuntimeError("claude agents failed"))):
            resolved = relaunch.resolve_interactive_relaunch("claude", "/abs/repo", None)
        self.assertEqual((resolved["resumed_session_id"], resolved["args"]), (None, []))

    def test_claude_channel_registration_folds_a_failed_session_list(self) -> None:  # relaunch_claude.rs
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: True), \
                mock.patch.object(bridges, "active_claude_session", _raise(RuntimeError("claude agents failed"))):
            started, registration = managed.start_managed_claude_channel(hub, "/abs/repo")
        self.assertEqual(started["status"], "started")
        self.assertTrue(registration["disk_session_id"].startswith("channel:"))
        self.assertIsNone(registration["managed_pid"])

    def test_launch_errors_are_the_answer(self) -> None:  # relaunch_claude.rs: launch_claude_channel_session(ws)?
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: False), \
                mock.patch.object(bridges, "active_claude_session", lambda ws: None), \
                mock.patch.object(bridges, "launch_claude_channel_session", _raise(JobError("no terminal", 400))), \
                self.assertRaises(JobError) as caught:
            managed.start_managed_claude_channel(hub, "/abs/repo")
        self.assertEqual(str(caught.exception), "no terminal")


class WorkspaceMatchTest(HarnessHome):
    def test_a_missing_path_matches_by_components(self) -> None:  # Rust PathBuf equality
        self.assertTrue(stop.same_workspace("/abs/repo/", "/abs/repo"))
        self.assertTrue(stop.same_workspace("/abs/./repo", "/abs/repo"))
        self.assertTrue(stop.same_workspace("/abs//repo", "/abs/repo"))
        self.assertTrue(stop.same_workspace("//abs/repo", "/abs/repo"))  # Rust: one RootDir component
        self.assertFalse(stop.same_workspace("/abs/../repo", "/abs/repo"))
        self.assertFalse(stop.same_workspace("/abs/repo2", "/abs/repo"))

    def test_presence_and_stop_use_the_component_match(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: False), \
                mock.patch.object(bridges, "grok_leader_status", lambda ws: {"leader_live": False}):
            hs.register_managed_harness_session(hub, "muse", "/abs/./repo/", "m", sleeper.pid)
            self.assertTrue(presence.workspace_agent_presence(hub, "/abs/repo")["muse"])
            self.assertEqual(stop.stop_managed_harness(hub, "muse", "/abs/repo")["killed_pids"], [sleeper.pid])


if __name__ == "__main__":
    import unittest

    unittest.main()
