"""Managed Hermes and Kimi delivery and start, and the Claude delivery (``bridge/{hermes,kimi,claude}.rs``).

Each test names the Rust test or function it ports (read at ``fd1d01ee``). The CLIs are fake
executables on a temp ``PATH`` or under a temp ``KIMI_CODE_HOME``; nothing real is started and no
``claude`` is run (the live-session lookup is patched).
"""

from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import seam_wiring
from src.agents.harness import bridges, deliver_managed, hermes_spawn, inject, presence, start_managed
from src.agents.harness import session_discovery as sd
from src.agents.store import harness_sessions as hs
from src.agents.store import messages, open_hub
from src.agents.store.errors import StoreError
from src.shared.errors import JobError
from support import TempHome

UUID = "123e4567-e89b-42d3-a456-426614174000"
MANAGED = f"managed-{UUID}"
LABEL = {"hermes": "Hermes", "kimi": "Kimi"}
DELIVER = {"hermes": deliver_managed.deliver_hermes_task, "kimi": deliver_managed.deliver_kimi_task}


def no_spawn(*_args: object) -> int | None:
    raise AssertionError("deliver must not spawn without an armed managed session")


class Tmp(TempHome):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-deliver-more-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = str(self.root / "ws")
        os.makedirs(self.ws)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "args.log"
        self.kimi_home = self.root / "kimi-home"
        (self.kimi_home / "bin").mkdir(parents=True)
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin), "FAKE_LOG": str(self.log),
                                               "KIMI_CODE_HOME": str(self.kimi_home), "HOME": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def request(self, harness: str, **more: object) -> dict:
        return {"harness": harness, "workspace": self.ws, "session_id": "hub-session-1", "message_id": None,
                "body": "do the thing", "is_task": True, "is_wake": False, "model": None, "effort": None, **more}

    def fake(self, path: Path, tail: str = "") -> None:
        path.write_text(f'#!/bin/sh\n[ "$1" = "--version" ] && exit 0\nfor a in "$@"; do echo "$a"; done >> "$FAKE_LOG"\n'
                        f'{tail}exit "${{FAKE_EXIT:-0}}"\n')
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def argv(self) -> list[str]:
        return self.log.read_text().split("\n")[:-1]


class DeliverTest(Tmp):
    def register(self, hub, harness: str, disk_id: str = MANAGED) -> None:
        hs.register_managed_harness_session_with_state(hub, harness, self.ws, disk_id, None, "queued")

    def each(self):
        for harness, deliver in DELIVER.items():
            with self.subTest(harness):
                yield harness, deliver

    def test_requires_a_managed_registration(self) -> None:
        # the first branch of deliver_{hermes,kimi}_task_with
        with open_hub() as hub:
            for harness, deliver in self.each():
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual((outcome["harness"], outcome["status"], outcome["pid"]), (harness, "unavailable", None))
                self.assertEqual(outcome["detail"], f"{LABEL[harness]} active-session delivery requires an app-owned "
                                 "managed session. Register one with hub_register_managed_harness_session. "
                                 "Task stays queued.")
                hs.register_harness_session(hub, harness, self.ws, UUID, None)  # observed is not managed
                self.assertEqual(deliver(hub, self.request(harness), no_spawn)["status"], "unavailable")

    def test_an_invalid_registered_id_cannot_be_resumed(self) -> None:
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness, "pending")
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual(outcome["detail"], f'registered {LABEL[harness]} session id "pending" is invalid and '
                                 "cannot be resumed. Task stays queued.")

    def test_runs_the_worker_acks_the_message_and_arms_capture(self) -> None:
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                sent = messages.send_message(hub, "sender", harness, "message", "Do the thing", "task", self.ws)
                seen: list[tuple] = []

                def runner(*args, seen=seen):
                    seen.append(args)
                    return 4321

                outcome = deliver(hub, self.request(harness, message_id=sent["id"], model="m", effort="high"), runner)
                self.assertEqual((outcome["status"], outcome["pid"]), ("delivered", 4321))
                self.assertEqual(outcome["detail"], f"forwarded to managed {LABEL[harness]} session {UUID}; "
                                 "the run's transcript is captured on the next poll")
                self.assertEqual(seen, [(self.ws, "do the thing", UUID, "m", "high")])
                self.assertEqual(messages.get_message(hub, sent["id"])["status"], "acked")
                self.assertEqual(hs.get_harness_session(hub, harness, self.ws)["state"], "ready")

    def test_a_failure_returns_the_session_to_queued_and_a_held_lease_queues(self) -> None:
        def runner(*_args):
            raise deliver_managed.WorkerError("hermes task worker exited with status exit status: 1")

        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                outcome = deliver(hub, self.request(harness), runner)
                self.assertEqual((outcome["status"], outcome["pid"]), ("errored", None))
                self.assertEqual(outcome["detail"], f"{LABEL[harness]} worker failed: hermes task worker exited "
                                 "with status exit status: 1")
                self.assertEqual(hs.get_harness_session(hub, harness, self.ws)["state"], "queued")
                hs.acquire_harness_writer(hub, harness, self.ws, "other-worker")
                busy = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual(busy["status"], "queued")
                self.assertIn(f"{LABEL[harness]} managed worker in workspace {self.ws} is busy; task stays queued "
                              "for retry", busy["detail"])

    def test_empty_body_and_relative_workspace_are_invalid(self) -> None:
        with open_hub() as hub:
            for harness, deliver in self.each():
                for bad in ({"body": "  "}, {"workspace": "relative/ws"}):
                    with self.subTest(str(bad)), self.assertRaises(StoreError):
                        deliver(hub, self.request(harness, **bad), no_spawn)

    def test_kimi_prefixes_the_body_only_when_a_mode_is_set(self) -> None:
        # kimi_mode.rs delivery_prefixes_body_only_when_mode_is_set
        seen: list[str] = []

        def runner(_ws, prompt, *_rest):
            seen.append(prompt)
            return 7

        with open_hub() as hub:
            self.register(hub, "kimi", "session_363")
            details = []
            for mode, body in ((None, "map the repo"), ("swarm", "map the repo"), ("goal", "keep CI green"),
                               ("swarm", "/goal status")):
                result = deliver_managed.deliver_kimi_task(hub, self.request("kimi", body=body, kimi_mode=mode), runner)
                self.assertEqual(result["status"], "delivered")
                details.append(result["detail"])
        self.assertEqual(seen, ["map the repo", "/swarm map the repo", "/goal keep CI green", "/goal status"])
        self.assertNotIn("prefix applied", details[0])
        self.assertIn("session_363 (/swarm prefix applied); the run's", details[1])
        self.assertIn("(/goal prefix applied)", details[2])
        self.assertNotIn("prefix applied", details[3])

    def test_apply_kimi_task_mode(self) -> None:
        # kimi_mode.rs off_by_default..., modes_prefix_plain_bodies, explicit_slash_commands_pass_through
        apply = deliver_managed.apply_kimi_task_mode
        self.assertEqual(apply(None, "refactor the parser"), "refactor the parser")
        self.assertEqual(apply("swarm", "map the repo"), "/swarm map the repo")
        self.assertEqual(apply("goal", "  keep CI green  "), "/goal keep CI green")
        self.assertEqual(apply("swarm", "/goal status"), "/goal status")
        self.assertEqual(apply("goal", "/goal pause"), "/goal pause")
        self.assertEqual(apply("swarm", "  /compact"), "  /compact")


class WorkerTest(Tmp):
    """The real ``run_worker`` of Hermes and Kimi against a fake CLI."""

    def test_hermes_resumes_the_session_with_a_usage_file(self) -> None:
        # run_hermes_managed_task: `hermes --resume <id> -m <model> --in <ws> --usage-file <path> -z <task>`
        self.fake(self.bin / "hermes")
        pid = deliver_managed.run_worker(deliver_managed.SPECS["hermes"], self.ws, "do it", UUID, "m1", None)
        self.assertIsInstance(pid, int)
        argv = self.argv()
        self.assertEqual(argv[:6], ["--resume", UUID, "-m", "m1", "--in", self.ws])
        self.assertEqual((argv[6], argv[8:]), ("--usage-file", ["-z", "do it"]))
        self.assertEqual(argv[7], str(hermes_spawn.hermes_usage_file(UUID)))

    def test_kimi_resumes_the_session_and_never_auto_approves(self) -> None:
        # run_kimi_managed_task: `kimi --session <id> -p <task> --output-format stream-json`
        self.fake(self.kimi_home / "bin" / "kimi")
        deliver_managed.run_worker(deliver_managed.SPECS["kimi"], self.ws, "/swarm go", UUID, None, None)
        self.assertEqual(self.argv(), ["--session", UUID, "-p", "/swarm go", "--output-format", "stream-json"])

    def test_a_failing_cli_reports_the_exit_status_in_rusts_words(self) -> None:
        self.fake(self.bin / "hermes")
        self.fake(self.kimi_home / "bin" / "kimi")
        with mock.patch.dict(os.environ, {"FAKE_EXIT": "3"}):
            for harness in ("hermes", "kimi"):
                with self.subTest(harness), self.assertRaises(deliver_managed.WorkerError) as caught:
                    deliver_managed.run_worker(deliver_managed.SPECS[harness], self.ws, "p", UUID, None, None)
                self.assertEqual(str(caught.exception), f"{harness} task worker exited with status exit status: 3")

    def test_a_signal_is_worded_like_exit_status_display(self) -> None:
        self.fake(self.bin / "hermes", "kill -9 $$\n")
        with self.assertRaises(deliver_managed.WorkerError) as caught:
            deliver_managed.run_worker(deliver_managed.SPECS["hermes"], self.ws, "p", UUID, None, None)
        self.assertEqual(str(caught.exception), "hermes task worker exited with status signal: 9 (SIGKILL)")

    def test_a_missing_cli_and_refused_args(self) -> None:
        (self.kimi_home / "bin").rmdir()
        for harness in ("hermes", "kimi"):
            with self.subTest(harness), self.assertRaises(deliver_managed.WorkerError) as caught:
                deliver_managed.run_worker(deliver_managed.SPECS[harness], self.ws, "p", UUID, None, None)
            self.assertTrue(str(caught.exception).startswith(f"failed to spawn {harness} worker: "), str(caught.exception))
        with self.assertRaises(deliver_managed.WorkerError) as refused:
            deliver_managed.run_worker(deliver_managed.SPECS["hermes"], "relative", "p", UUID, None, None)
        self.assertTrue(str(refused.exception).startswith("invalid argument: "), str(refused.exception))

    def test_a_swarm_and_goal_delivery_through_a_fake_kimi(self) -> None:
        # kimi_swarm_mock_tests.rs mock_kimi_swarm_and_goal_end_to_end (the delivered bodies and details)
        self.fake(self.kimi_home / "bin" / "kimi")
        with open_hub() as hub:
            hs.register_managed_harness_session_with_state(hub, "kimi", self.ws, "session_mock-1", None, "ready")
            details = []
            for mode, body in (("swarm", "map the repo and summarize"), ("goal", "keep the build green"),
                               ("swarm", "/goal status")):
                result = deliver_managed.deliver_kimi_task(hub, {
                    "harness": "kimi", "workspace": self.ws, "body": body, "message_id": None, "is_task": True,
                    "is_wake": False, "kimi_mode": mode})
                self.assertEqual(result["status"], "delivered", result["detail"])
                details.append(result["detail"])
        self.assertIn("/swarm prefix applied", details[0])
        bodies = [line for prev, line in zip(self.argv(), self.argv()[1:]) if prev == "-p"]
        self.assertEqual(bodies, ["/swarm map the repo and summarize", "/goal keep the build green", "/goal status"])

    def test_the_whole_hermes_delivery_through_a_fake_cli(self) -> None:
        self.fake(self.bin / "hermes")
        with open_hub() as hub:
            hs.register_managed_harness_session_with_state(hub, "hermes", self.ws, MANAGED, None, "queued")
            request = self.request("hermes", body="go")
            self.assertEqual(deliver_managed.deliver_hermes_task(hub, request)["status"], "delivered")
            with mock.patch.dict(os.environ, {"FAKE_EXIT": "1"}):
                failed = deliver_managed.deliver_hermes_task(hub, request)
            self.assertEqual((failed["status"], failed["detail"]),
                             ("errored", "Hermes worker failed: hermes task worker exited with status exit status: 1"))


class StartTest(Tmp):
    def test_kimi_start_registers_ready_without_a_dead_pid(self) -> None:
        # kimi.rs start_registers_ready_without_a_dead_pid
        session_id = "session_live-309-presence"
        session = self.kimi_home / "sessions" / "wd_live" / session_id
        session.mkdir(parents=True)
        (session / "state.json").write_text(json.dumps({"id": session_id, "cwd": self.ws, "updatedAt": 1,
                                                       "archived": False}))
        self.fake(self.kimi_home / "bin" / "kimi", 'echo "[]"\n')  # `kimi session list --json` answers nothing
        with open_hub() as hub:
            started, registration = start_managed.start_kimi_managed_harness(hub, self.ws, "pong",
                                                                             lambda _ws, _prompt: 4294967295)
            self.assertEqual((started["status"], started["pid"], started["harness"]), ("started", 4294967295, "kimi"))
            self.assertEqual(started["detail"], f"Kimi managed session started (session {session_id})")
            self.assertEqual((registration["disk_session_id"], registration["managed_pid"], registration["state"]),
                             (session_id, None, "ready"))
            self.assertTrue(presence.workspace_agent_presence(hub, self.ws)["kimi"])

    def test_kimi_start_without_a_session_is_not_registered(self) -> None:
        self.fake(self.kimi_home / "bin" / "kimi", 'echo "[]"\n')
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            start_managed.start_kimi_managed_harness(hub, self.ws, "pong", lambda *_a: 1)
        self.assertEqual(str(caught.exception), "kimi started but no matching session was found; managed session "
                         "not registered")
        with open_hub() as hub:
            self.assertIsNone(hs.get_harness_session(hub, "kimi", self.ws))

    def test_hermes_start_reads_the_usage_report_back(self) -> None:
        # hermes.rs start_hermes_managed_harness_with + usage_reports_resolve_newest_session_after_a_mark
        usage = hermes_spawn.hermes_usage_dir()
        usage.mkdir(parents=True)

        def runner(_ws: str, _prompt: str) -> int | None:
            (usage / "fresh.json").write_text('{"session_id":"20260912_232548_916eae"}')
            return 4242

        with open_hub() as hub:
            started, registration = start_managed.start_hermes_managed_harness(hub, self.ws, "pong", runner)
        self.assertEqual(started, {"harness": "hermes", "pid": None, "status": "started",
                                   "detail": "managed Hermes session 20260912_232548_916eae ready"})
        self.assertEqual((registration["disk_session_id"], registration["managed_pid"], registration["state"],
                          registration["mode"]), ("20260912_232548_916eae", None, "ready", "managed"))

    def test_hermes_start_without_a_report_is_not_registered(self) -> None:
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            start_managed.start_hermes_managed_harness(hub, self.ws, "pong", lambda *_a: 1)
        self.assertEqual(str(caught.exception), "hermes started but no usage report was found; managed session "
                         "not registered")

    def test_a_failed_worker_and_a_relative_workspace_refuse(self) -> None:
        def failing(*_a):
            raise deliver_managed.WorkerError("hermes task worker exited with status exit status: 1")

        with open_hub() as hub:
            with self.assertRaises(JobError) as caught:
                start_managed.start_hermes_managed_harness(hub, self.ws, "p", failing)
            self.assertEqual(str(caught.exception), "hermes task worker exited with status exit status: 1")
            with self.assertRaises(JobError) as relative:
                start_managed.start_kimi_managed_harness(hub, "relative", "p", failing)
            self.assertEqual(str(relative.exception), "workspace must be an absolute path")

    def test_the_usage_lookup_ignores_old_reports_and_non_json_files(self) -> None:
        usage = hermes_spawn.hermes_usage_dir()
        usage.mkdir(parents=True)
        old = usage / "old.json"
        old.write_text('{"session_id":"20260911_000000_aaaaaa"}')
        os.utime(old, (1000, 1000))
        (usage / "note.txt").write_text('{"session_id":"x"}')
        import time

        self.assertIsNone(start_managed.latest_usage_session_id(time.time_ns()))
        self.assertEqual(start_managed.latest_usage_session_id(0), "20260911_000000_aaaaaa")
        (usage / "bad.json").write_text("{")
        self.assertIsNone(start_managed.latest_usage_session_id(2000 * 10**9))

    def test_a_real_start_through_a_fake_hermes_cli(self) -> None:
        # the default runner: one fresh turn, then the report the CLI wrote
        usage = hermes_spawn.hermes_usage_dir()
        self.fake(self.bin / "hermes", '/bin/sleep 0.05\necho \'{"session_id":"s-from-cli"}\' > "$4"\n')
        # argv of a fresh run: --in <ws> --usage-file <path> -z <prompt>; the file is arg 4
        with open_hub() as hub:
            started, registration = start_managed.start_hermes_managed_harness(hub, self.ws, "hello")
        self.assertTrue(usage.is_dir())
        self.assertEqual((started["status"], registration["disk_session_id"]), ("started", "s-from-cli"))


class ClaudeDeliverTest(Tmp):
    def deliver(self, hub, live, **more):
        with mock.patch.object(bridges, "active_claude_session", return_value=live):
            return deliver_managed.deliver_claude_task(hub, self.request("claude", **more))

    def test_no_live_session_is_unavailable_and_never_spawns_a_replacement(self) -> None:
        # claude.rs no_live_session_is_unavailable_and_never_spawns_a_replacement
        with open_hub() as hub:
            result = self.deliver(hub, None, message_id="msg-claude-1", body="review the hub")
        self.assertEqual((result["harness"], result["status"], result["pid"]), ("claude", "unavailable", None))
        self.assertEqual(result["detail"], f"no active Claude Code session found for {self.ws} via `claude agents "
                         "--json`. Task stays queued.")

    def test_a_prior_registration_is_surfaced(self) -> None:
        # claude.rs a_prior_registration_is_surfaced_when_no_live_session_matches
        with open_hub() as hub:
            hs.register_harness_session(hub, "claude", self.ws, "old-disk-session", None)
            result = self.deliver(hub, None, body="hello")
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("(a prior registration exists but no live session currently matches it)", result["detail"])

    def test_a_live_session_without_a_socket_is_unavailable(self) -> None:
        # claude.rs live_session_with_no_reachable_socket_is_unavailable
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(self.root / "run")}), open_hub() as hub:
            result = self.deliver(hub, {"session_id": "s", "pid": 999999})
        self.assertEqual((result["status"], result["pid"]), ("unavailable", None))
        self.assertEqual(result["detail"], "registered Claude Code session (pid 999999) has no reachable control "
                         "socket. Task stays queued.")

    def test_a_live_socket_is_named_but_never_written_to(self) -> None:
        socks = self.root / "run" / "cc-socks"
        socks.mkdir(parents=True)
        (socks / "4242.sock").write_text("")
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(self.root / "run")}), open_hub() as hub:
            result = self.deliver(hub, {"session_id": "s", "pid": 4242})
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["detail"], f"registered Claude Code session (pid 4242) has a live control socket at "
                         f"{socks / '4242.sock'} — its wire protocol is undocumented Claude Code internals, so "
                         "automated delivery is not attempted. Task stays queued; deliver it in that session manually.")

    def test_without_a_runtime_dir_there_is_no_socket(self) -> None:
        env = {k: v for k, v in os.environ.items() if k != "XDG_RUNTIME_DIR"}
        with mock.patch.dict(os.environ, env, clear=True), open_hub() as hub:
            result = self.deliver(hub, {"session_id": "s", "pid": 4242})
        self.assertIn("has no reachable control socket", result["detail"])

    def test_empty_body_and_relative_workspace_are_rejected(self) -> None:
        # claude.rs empty_body_and_relative_workspace_are_rejected
        with open_hub() as hub:
            for bad in ({"body": "   "}, {"workspace": "relative/workspace"}):
                with self.subTest(str(bad)), self.assertRaises(StoreError):
                    self.deliver(hub, None, **bad)

    def test_a_failing_session_list_is_no_live_session(self) -> None:
        # `list_sessions().ok()`: the real adapter with no `claude` on PATH answers like no session
        with open_hub() as hub:
            result = deliver_managed.deliver_claude_task(hub, self.request("claude"))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("no active Claude Code session found", result["detail"])


class RoutingTest(Tmp):
    def test_inject_routes_every_task_to_the_wired_delivery_while_control_serves(self) -> None:
        seam_wiring.install()
        self.addCleanup(seam_wiring.uninstall)
        with mock.patch.object(bridges, "active_claude_session", return_value=None):
            for harness in ("hermes", "kimi", "claude"):
                with self.subTest(harness):
                    self.assertTrue(getattr(bridges, f"deliver_{harness}_task").__module__.endswith("deliver_managed"))
                    with open_hub() as hub:
                        result = inject.inject_harness_with_store(hub, self.request(harness))
                    self.assertEqual((result["harness"], result["status"], result["pid"]), (harness, "unavailable", None))

    def test_start_managed_routes_to_the_wired_start(self) -> None:
        seam_wiring.install()
        self.addCleanup(seam_wiring.uninstall)
        self.assertIs(bridges.start_kimi_managed_harness, start_managed.start_kimi_managed_harness)
        self.assertIs(bridges.start_hermes_managed_harness, start_managed.start_hermes_managed_harness)
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            bridges.call("start_hermes_managed_harness", hub, "relative", "p")
        self.assertEqual(caught.exception.status, 400)  # a refusal, not the 501 stub

    def test_a_pid_beyond_u32_is_not_a_process(self) -> None:
        # `kill -0` of a number no pid can be: false, not an OverflowError
        for pid in (2**31, 2**32, 2**64):
            self.assertFalse(sd.is_pid_running(pid))
            self.assertFalse(sd.kill_managed_agy_process(pid))


if __name__ == "__main__":
    unittest.main()
