"""``deliver_managed``: the managed Vibe, Qwen and Muse delivery and its writer-lease state machine,
ported from ``crates/hub/src/bridge/vibe_tests.rs`` and the same-shaped tests of ``qwen`` and ``muse``
(read at ``fd1d01ee``). Each test names its Rust source. The worker tests run a fake CLI on a temp
``PATH``; nothing real is started."""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import seam_wiring
from src.agents.harness import bridges, deliver_managed, inject
from src.agents.store import harness_sessions as hs
from src.agents.store import messages, open_hub
from src.agents.store.errors import StoreError
from support import TempHome

UUID = "123e4567-e89b-42d3-a456-426614174000"
MANAGED = f"managed-{UUID}"
DELIVER = {"vibe": deliver_managed.deliver_vibe_task, "qwen": deliver_managed.deliver_qwen_task,
           "muse": deliver_managed.deliver_muse_task}
LABEL = {"vibe": "Vibe", "qwen": "Qwen", "muse": "Muse"}


def no_spawn(*_args: object) -> int | None:
    raise AssertionError("deliver must not spawn without an armed managed session")


class DeliverTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-deliver-")
        self.addCleanup(tmp.cleanup)
        self.ws = str(Path(tmp.name).resolve())

    def request(self, harness: str, **more: object) -> dict:
        return {"harness": harness, "workspace": self.ws, "session_id": "hub-session-1", "message_id": None,
                "body": "do the thing", "is_task": True, "is_wake": False, "model": None, "effort": None, **more}

    def register(self, hub, harness: str, disk_id: str = MANAGED) -> None:
        hs.register_managed_harness_session_with_state(hub, harness, self.ws, disk_id, None, "queued")

    def each(self):
        for harness, deliver in DELIVER.items():
            with self.subTest(harness):
                yield harness, deliver

    def test_requires_a_managed_registration(self) -> None:
        # deliver_requires_a_managed_registration
        with open_hub() as hub:
            for harness, deliver in self.each():
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual((outcome["harness"], outcome["status"], outcome["pid"]), (harness, "unavailable", None))
                self.assertIn(f"{LABEL[harness]} active-session delivery requires an app-owned managed session",
                              outcome["detail"])

    def test_refuses_an_observed_session_without_spawning(self) -> None:
        # deliver_refuses_observed_sessions_without_spawning
        with open_hub() as hub:
            for harness, deliver in self.each():
                hs.register_harness_session(hub, harness, self.ws, UUID, None)
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual((outcome["status"], outcome["pid"]), ("unavailable", None))

    def test_runs_the_worker_and_arms_capture(self) -> None:
        # deliver_runs_the_worker_and_arms_capture
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                seen: list[tuple] = []

                def runner(workspace, body, uuid, model, effort, seen=seen):
                    seen.append((workspace, body, uuid, model, effort))
                    return 4321

                outcome = deliver(hub, self.request(harness, model="m", effort="high"), runner)
                row = hs.get_harness_session(hub, harness, self.ws)
                hs.acquire_harness_writer(hub, harness, self.ws, "next")  # the lease was released
                self.assertEqual((outcome["status"], outcome["pid"]), ("delivered", 4321))
                self.assertEqual(outcome["detail"], f"forwarded to managed {LABEL[harness]} session {UUID}; "
                                                    "the run's transcript is captured on the next poll")
                self.assertEqual(seen, [(self.ws, "do the thing", UUID, "m", "high")])
                self.assertEqual((row["state"], row["disk_session_id"]), ("ready", MANAGED))

    def test_a_failure_returns_the_session_to_queued(self) -> None:
        # deliver_failure_returns_the_session_to_queued
        def runner(*_args):
            raise deliver_managed.WorkerError("exited with code Some(1)")

        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                outcome = deliver(hub, self.request(harness), runner)
                self.assertEqual((outcome["status"], outcome["pid"]), ("errored", None))
                self.assertEqual(outcome["detail"], f"{LABEL[harness]} worker failed: exited with code Some(1)")
                self.assertEqual(hs.get_harness_session(hub, harness, self.ws)["state"], "queued")

    def test_acks_the_message_on_success(self) -> None:
        # deliver_acks_the_message_on_success
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                sent = messages.send_message(hub, "sender", harness, "message", "Do the thing", "task", self.ws)
                deliver(hub, self.request(harness, message_id=sent["id"]), lambda *_a: 9101)
                self.assertEqual(messages.get_message(hub, sent["id"])["status"], "acked")

    def test_a_held_lease_leaves_the_task_queued(self) -> None:
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness)
                hs.acquire_harness_writer(hub, harness, self.ws, "other-worker")
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual(outcome["status"], "queued")
                self.assertIn(f"{LABEL[harness]} managed worker in workspace {self.ws} is busy; "
                              "task stays queued for retry", outcome["detail"])

    def test_an_id_that_is_not_a_uuid_cannot_be_used(self) -> None:
        wording = {"vibe": "resumed with `vibe --resume`", "qwen": "passed to `qwen --session-id`",
                   "muse": "resumed with `muse exec --session-id`"}
        with open_hub() as hub:
            for harness, deliver in self.each():
                self.register(hub, harness, "managed-not-a-uuid")
                outcome = deliver(hub, self.request(harness), no_spawn)
                self.assertEqual(outcome["status"], "unavailable")
                self.assertEqual(outcome["detail"], f'registered {LABEL[harness]} session id "managed-not-a-uuid" '
                                                    f"is not a UUID and cannot be {wording[harness]}. Task stays queued.")

    def test_empty_body_and_relative_workspace_are_invalid(self) -> None:
        with open_hub() as hub:
            for harness, deliver in self.each():
                for bad in ({"body": "  "}, {"workspace": "relative/ws"}):
                    with self.subTest(str(bad)), self.assertRaises(StoreError):
                        deliver(hub, self.request(harness, **bad), no_spawn)


class WorkerTest(TempHome):
    """The real ``run_worker`` against a fake CLI that logs its argv and exits with ``$FAKE_EXIT``."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-deliver-worker-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = str(self.root / "ws")
        os.makedirs(self.ws)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "args.log"
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin), "FAKE_LOG": str(self.log)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake(self, name: str, tail: str = "") -> None:
        script = self.bin / name
        script.write_text(f'#!/bin/sh\nfor a in "$@"; do echo "$a"; done > "$FAKE_LOG"\n{tail}exit "${{FAKE_EXIT:-0}}"\n')
        script.chmod(script.stat().st_mode | stat.S_IXUSR)

    def argv(self) -> list[str]:
        return self.log.read_text().split("\n")[:-1]

    def test_vibe_resumes_the_session(self) -> None:
        # run_vibe_worker: `vibe --resume <uuid> -p <task> --workdir <ws> --trust --output streaming --auto-approve`
        self.fake("vibe")
        pid = deliver_managed.run_worker(deliver_managed.SPECS["vibe"], self.ws, "do it", UUID, None, None)
        self.assertIsInstance(pid, int)
        self.assertEqual(self.argv(), ["--resume", UUID, "-p", "do it", "--workdir", self.ws, "--trust", "--output",
                                       "streaming", "--auto-approve"])

    def test_muse_execs_with_the_session_id_and_no_approval_bypass(self) -> None:
        self.fake("muse")
        deliver_managed.run_worker(deliver_managed.SPECS["muse"], self.ws, "do it", UUID, "m1", None)
        self.assertEqual(self.argv(), ["exec", "--model", "m1", "--session-id", UUID, "--workspace", self.ws, "do it"])

    def test_qwen_resumes_after_dash_y(self) -> None:
        self.fake("qwen")
        deliver_managed.run_worker(deliver_managed.SPECS["qwen"], self.ws, "do it", UUID, None, None)
        argv = self.argv()
        self.assertEqual(argv[argv.index("--resume") - 1:argv.index("--resume") + 2], ["-y", "--resume", UUID])

    def test_a_failing_cli_reports_its_exit_code_and_qwen_its_last_stderr_line(self) -> None:
        self.fake("vibe")
        self.fake("qwen", 'echo "first" >&2\necho "quota exceeded" >&2\necho >&2\n')
        with mock.patch.dict(os.environ, {"FAKE_EXIT": "3"}):
            with self.assertRaises(deliver_managed.WorkerError) as vibe:
                deliver_managed.run_worker(deliver_managed.SPECS["vibe"], self.ws, "p", UUID, None, None)
            self.assertEqual(str(vibe.exception), "vibe exited with code Some(3)")
            with self.assertRaises(deliver_managed.WorkerError) as qwen:
                deliver_managed.run_worker(deliver_managed.SPECS["qwen"], self.ws, "p", UUID, None, None)
            self.assertEqual(str(qwen.exception), "qwen exited with code Some(3) (quota exceeded)")

    def test_a_missing_cli_is_a_spawn_failure(self) -> None:
        with self.assertRaises(deliver_managed.WorkerError) as caught:
            deliver_managed.run_worker(deliver_managed.SPECS["muse"], self.ws, "p", UUID, None, None)
        self.assertTrue(str(caught.exception).startswith("failed to spawn muse: "), str(caught.exception))

    def test_a_prompt_the_spawn_args_refuse_is_invalid_spawn_args(self) -> None:
        with self.assertRaises(deliver_managed.WorkerError) as caught:
            deliver_managed.run_worker(deliver_managed.SPECS["vibe"], "relative", "p", UUID, None, None)
        self.assertTrue(str(caught.exception).startswith("invalid Vibe spawn args: "), str(caught.exception))

    def test_the_whole_delivery_through_a_fake_cli(self) -> None:
        self.fake("vibe")
        with open_hub() as hub:
            hs.register_managed_harness_session_with_state(hub, "vibe", self.ws, MANAGED, None, "queued")
            request = {"harness": "vibe", "workspace": self.ws, "body": "go", "message_id": None, "is_task": True,
                       "is_wake": False}
            self.assertEqual(deliver_managed.deliver_vibe_task(hub, request)["status"], "delivered")
            with mock.patch.dict(os.environ, {"FAKE_EXIT": "1"}):
                failed = deliver_managed.deliver_vibe_task(hub, request)
            self.assertEqual((failed["status"], failed["detail"]), ("errored", "Vibe worker failed: vibe exited with code Some(1)"))
            self.assertEqual(hs.get_harness_session(hub, "vibe", self.ws)["state"], "queued")


class RoutingTest(TempHome):
    def test_inject_routes_a_task_to_the_wired_delivery_while_control_serves(self) -> None:
        # inject_harness_with_store_vibe_unmanaged_returns_unavailable, through the real wiring
        tmp = tempfile.TemporaryDirectory(prefix="ca-deliver-route-")
        self.addCleanup(tmp.cleanup)
        ws = str(Path(tmp.name).resolve())
        seam_wiring.install()
        self.addCleanup(seam_wiring.uninstall)
        for harness, deliver in DELIVER.items():
            with self.subTest(harness):
                self.assertIs(getattr(bridges, f"deliver_{harness}_task"), deliver)
                with open_hub() as hub:
                    result = inject.inject_harness_with_store(hub, {
                        "harness": harness, "workspace": ws, "body": "go", "is_task": True, "is_wake": False,
                        "session_id": None, "message_id": None, "model": None, "effort": None})
                self.assertEqual((result["harness"], result["status"], result["pid"]), (harness, "unavailable", None))


if __name__ == "__main__":
    unittest.main()
