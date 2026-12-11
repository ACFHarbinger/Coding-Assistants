"""Embedded presence (not in Rust; B2-FIX-CONTROL 5): the dashboard registers the harness CLIs it
runs in its own PTY panes, and ``/ca/harness/presence`` counts each while its pid lives.

The registry is checked against a real short-lived child, against a fake ``/proc`` tree
(``processes.PROC_ROOT``) and an injected reader, against managed start and stop, and over HTTP."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from unittest import mock

from src.agents.harness import bridges, managed, presence, processes, stop
from src.agents.store import open_hub
from src.server import accounts
from src.shared.errors import JobError
from test_harness_processes import HarnessHome
from test_harness_routes import HarnessServer

NOT_LIVE_ELSEWHERE = {"is_channel_session_live": lambda ws: False,
                      "grok_leader_status": lambda ws: {"leader_live": False}}


class EmbeddedHome(HarnessHome):
    def setUp(self) -> None:
        super().setUp()
        presence.EMBEDDED.clear()
        self.addCleanup(presence.EMBEDDED.clear)
        patcher = mock.patch.multiple(bridges, **NOT_LIVE_ELSEWHERE)
        patcher.start()
        self.addCleanup(patcher.stop)

    def child(self) -> subprocess.Popen:
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(lambda: (proc.kill(), proc.wait()))
        return proc

    def present(self, workspace: str) -> dict:
        with open_hub() as hub:
            return presence.workspace_agent_presence(hub, workspace)

    def register(self, pid: int, harness: str = "opencode", workspace: str = "/abs/repo",
                 pane_id: str = "pane-1", registry: presence.EmbeddedRegistry | None = None) -> str:
        return (registry or presence.EMBEDDED).register(pane_id, pid, harness, workspace, None)["id"]


class LiveChildTest(EmbeddedHome):
    def test_a_live_pane_counts_until_its_pid_dies(self) -> None:
        proc = self.child()
        registration = self.register(proc.pid)
        self.assertTrue(registration.startswith("embedded-"))
        self.assertTrue(self.present("/abs/repo")["opencode"])
        self.assertTrue(self.present("/abs/repo/")["opencode"])  # same workspace by components
        self.assertFalse(self.present("/abs/other")["opencode"])
        proc.kill()
        proc.wait()
        self.assertFalse(self.present("/abs/repo")["opencode"])
        self.assertEqual(presence.EMBEDDED.live(), [])  # expired, not just ignored

    def test_an_unreaped_zombie_does_not_count(self) -> None:
        proc = self.child()
        self.register(proc.pid)
        proc.kill()
        deadline = time.monotonic() + 5
        while Path(f"/proc/{proc.pid}/status").read_text().find("State:\tZ") < 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(self.present("/abs/repo")["opencode"])

    def test_each_harness_lights_its_own_field(self) -> None:
        proc = self.child()
        for pane, harness in enumerate(("claude", "codex", "agy", "kimi", "hermes")):
            self.register(proc.pid, harness, pane_id=f"p{pane}")
        out = self.present("/abs/repo")
        self.assertEqual([field for field, live in out.items() if live], ["claude", "chat", "gemini", "kimi"])
        self.assertEqual(list(out), list(presence.FIELDS))

    def test_a_pane_registered_again_replaces_itself_and_delete_is_idempotent(self) -> None:
        proc = self.child()
        first = self.register(proc.pid, "grok")
        second = self.register(proc.pid, "vibe")
        self.assertNotEqual(first, second)
        self.assertEqual([(r.id, r.harness) for r in presence.EMBEDDED.live()], [(second, "vibe")])
        self.assertEqual(presence.EMBEDDED.unregister(first), {})
        self.assertTrue(self.present("/abs/repo")["vibe"])
        self.assertEqual(presence.EMBEDDED.unregister(second), {})
        self.assertEqual(presence.EMBEDDED.unregister(second), {})
        self.assertFalse(self.present("/abs/repo")["vibe"])

    def test_refusals(self) -> None:
        proc = self.child()
        cases = (
            (("", proc.pid, "grok", "/abs"), "pane_id must not be empty"),
            (("p", proc.pid, "nope", "/abs"), "invalid argument: unknown harness: nope (expected grok, chat, claude, "
                                              "gemini, opencode, deepseek, vibe, muse, cursor, qwen, kimi, or hermes)"),
            (("p", proc.pid, "grok", "rel/ws"), "workspace must be an absolute path"),
            (("p", 0, "grok", "/abs"), f"pid must be an integer from 1 to {presence.PID_MAX}"),
            (("x" * 1025, proc.pid, "grok", "/abs"), "pane_id must not exceed 1024 bytes"),
        )
        for args, message in cases:
            with self.subTest(message=message), self.assertRaises(JobError) as caught:
                presence.EMBEDDED.register(*args, None)
            self.assertEqual((str(caught.exception), caught.exception.status), (message, 400))
        self.assertEqual(presence.EMBEDDED.live(), [])

    def test_the_live_count_is_bounded(self) -> None:
        proc = self.child()
        with mock.patch.object(presence, "EMBEDDED_LIMIT", 2):
            self.register(proc.pid, pane_id="a")
            self.register(proc.pid, pane_id="b")
            self.register(proc.pid, pane_id="b")  # a replacement is not a new one
            with self.assertRaises(JobError) as caught:
                self.register(proc.pid, pane_id="c")
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("too many embedded sessions (at most 2)", 409))


class FakeReaderTest(EmbeddedHome):
    def setUp(self) -> None:
        super().setUp()
        self.proc_root = self.tmp / "proc"
        patcher = mock.patch.object(processes, "PROC_ROOT", self.proc_root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake_pid(self, pid: int, state: str = "S (sleeping)", started: str = "4400") -> None:
        folder = self.proc_root / str(pid)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "status").write_text(f"Name:\tgrok\nState:\t{state}\n")
        rest = " ".join(["S", *map(str, range(4, 22)), started, "0"])
        (folder / "stat").write_text(f"{pid} (grok ) (x) {rest}\n")

    def test_start_ticks_reader(self) -> None:
        self.fake_pid(4242, started="98765")
        self.assertEqual(processes.process_start_ticks(4242), "98765")
        self.assertIsNone(processes.process_start_ticks(4243))
        self.assertIsNone(processes.process_start_ticks(0))

    def test_liveness_comes_from_the_proc_tree(self) -> None:
        self.fake_pid(4242)
        self.register(4242, "grok")
        self.assertTrue(self.present("/abs/repo")["grok"])
        self.fake_pid(4242, state="Z (zombie)")
        self.assertFalse(self.present("/abs/repo")["grok"])
        self.assertEqual(presence.EMBEDDED.live(), [])

    def test_a_reused_pid_does_not_count(self) -> None:
        self.fake_pid(4242, started="100")
        self.register(4242, "grok")
        self.fake_pid(4242, started="200")  # the pane died and another process got its pid
        self.assertFalse(self.present("/abs/repo")["grok"])

    def test_a_vanished_pid_expires(self) -> None:
        self.fake_pid(4242)
        self.register(4242, "grok")
        (self.proc_root / "4242" / "status").unlink()
        self.assertFalse(self.present("/abs/repo")["grok"])

    def test_a_pid_not_running_at_registration_is_not_taken_by_a_later_process(self) -> None:
        registration = self.register(4242, "grok")  # nothing at /proc/4242 yet
        self.assertTrue(registration.startswith("embedded-"))
        self.fake_pid(4242, started="300")  # a later process gets the pid before the next read
        self.assertFalse(self.present("/abs/repo")["grok"])
        self.assertEqual(presence.EMBEDDED.live(), [])

    def test_an_unreadable_start_time_of_a_live_pid_is_still_kept(self) -> None:
        live = {7: False, 8: True}
        registry = presence.EmbeddedRegistry(alive=lambda pid, started: live.get(pid, False),
                                             start_of=lambda pid: None)
        self.register(7, "qwen", registry=registry, pane_id="dead")
        self.register(8, "kimi", registry=registry, pane_id="hidden")  # e.g. /proc mounted hidepid
        live[7] = True  # pid 7 reused after a registration that found it not running
        self.assertEqual([(r.pid, r.harness) for r in registry.live()], [(8, "kimi")])

    def test_an_injected_reader(self) -> None:
        live = {7: True}
        registry = presence.EmbeddedRegistry(alive=lambda pid, started: live.get(pid, False),
                                             start_of=lambda pid: "s")
        self.register(7, "qwen", registry=registry)
        self.assertEqual([(r.pid, r.harness, r.started) for r in registry.live()], [(7, "qwen", "s")])
        self.assertEqual(registry.live_harnesses("/abs/repo"), {"qwen"})
        live[7] = False
        self.assertEqual(registry.live_harnesses("/abs/repo"), set())


class ManagedLeavesEmbeddedAloneTest(EmbeddedHome):
    """Managed start/stop and ``kill_prior_managed_pid`` read only the hub's rows."""

    def test_stop_managed_neither_kills_nor_forgets_an_embedded_pane(self) -> None:
        proc = self.child()
        workspace = str(self.ws)
        self.register(proc.pid, "opencode", workspace)
        with open_hub() as hub:
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "opencode", workspace)
            self.assertEqual(str(caught.exception), "nothing honestly live to kill for opencode in this workspace")
            managed.kill_prior_managed_pid(hub, "opencode", workspace)
        self.assertIsNone(proc.poll())
        self.assertTrue(self.present(workspace)["opencode"])

    def test_managed_start_kills_only_its_own_prior_pid(self) -> None:
        self.fake("opencode")
        pane = self.child()
        workspace = str(self.ws)
        self.register(pane.pid, "opencode", workspace)
        with mock.patch.dict("os.environ", {"FAKE_SLEEP": "30"}), open_hub() as hub:
            first, _ = managed.start_managed_harness(hub, "opencode", workspace, "x", "hi")
            second, _ = managed.start_managed_harness(hub, "opencode", workspace, "x", "hi")
            self.assertFalse(processes.is_pid_running(first["pid"]))  # the prior managed pid
            stop.stop_managed_harness(hub, "opencode", workspace)
            self.assertFalse(processes.is_pid_running(second["pid"]))
        self.assertIsNone(pane.poll())
        self.assertEqual([r.pid for r in presence.EMBEDDED.live()], [pane.pid])


class EmbeddedRouteTest(HarnessServer):
    def setUp(self) -> None:
        super().setUp()
        presence.EMBEDDED.clear()
        self.addCleanup(presence.EMBEDDED.clear)
        patcher = mock.patch.multiple(bridges, **NOT_LIVE_ELSEWHERE)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.partner = accounts.save_account("pat", "partner")["token"]
        self.proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(lambda: (self.proc.kill(), self.proc.wait()))

    def present(self) -> dict:
        query = urllib.parse.urlencode({"workspace": "/abs/repo"})
        status, _, out = self.call("GET", f"/ca/harness/presence?{query}", token=self.partner)
        self.assertEqual(status, 200)
        return out

    def test_register_and_delete_over_http_as_any_account(self) -> None:
        body = {"pane_id": "pane-7", "pid": self.proc.pid, "harness": "codex", "workspace": "/abs/repo",
                "agent_id": "cross/codex"}
        status, _, out = self.call("POST", "/ca/harness/sessions/embedded", body, token=self.partner)
        self.assertEqual((status, list(out)), (200, ["id"]))
        self.assertTrue(self.present()["chat"])
        self.assertEqual(presence.EMBEDDED.live()[0].agent_id, "cross/codex")
        path = "/ca/harness/sessions/embedded?" + urllib.parse.urlencode({"id": out["id"]})
        self.assertEqual(self.call("DELETE", path, token=self.partner)[::2], (200, {}))
        self.assertFalse(self.present()["chat"])
        self.assertEqual(self.call("DELETE", path, token=self.partner)[::2], (200, {}))  # already gone

    def test_delete_with_the_id_in_the_body_as_the_brief_says(self) -> None:
        body = {"pane_id": "pane-8", "pid": self.proc.pid, "harness": "codex", "workspace": "/abs/repo"}
        registered = self.call("POST", "/ca/harness/sessions/embedded", body, token=self.partner)[2]["id"]
        self.assertTrue(self.present()["chat"])
        path = "/ca/harness/sessions/embedded"
        self.assertEqual(self.call("DELETE", path, {"id": registered}, token=self.partner)[::2], (200, {}))
        self.assertFalse(self.present()["chat"])
        self.assertEqual(self.call("DELETE", path, {"id": registered}, token=self.partner)[::2], (200, {}))

    def test_a_query_id_wins_over_a_body_id(self) -> None:
        body = {"pane_id": "pane-9", "pid": self.proc.pid, "harness": "codex", "workspace": "/abs/repo"}
        registered = self.call("POST", "/ca/harness/sessions/embedded", body, token=self.partner)[2]["id"]
        path = "/ca/harness/sessions/embedded?" + urllib.parse.urlencode({"id": registered})
        self.assertEqual(self.call("DELETE", path, {"id": "embedded-other"}, token=self.partner)[::2], (200, {}))
        self.assertFalse(self.present()["chat"])

    def test_bad_bodies(self) -> None:
        good = {"pane_id": "p", "pid": self.proc.pid, "harness": "grok", "workspace": "/abs/repo"}
        cases = (
            ({**good, "pid": "12"}, "pid must be an integer from 1 to 2147483647"),
            ({**good, "pid": True}, "pid must be an integer from 1 to 2147483647"),
            ({**good, "pid": 2**31}, "pid must be an integer from 1 to 2147483647"),
            ({k: v for k, v in good.items() if k != "pane_id"}, "pane_id must be a string"),
            ({**good, "agent_id": 3}, "agent_id must be a string or null"),
            ({**good, "workspace": "rel"}, "workspace must be an absolute path"),
        )
        for body, message in cases:
            with self.subTest(message=message):
                status, _, out = self.call("POST", "/ca/harness/sessions/embedded", body, token=self.partner)
                self.assertEqual((status, out), (400, {"error": message}))
        status, _, out = self.call("DELETE", "/ca/harness/sessions/embedded", token=self.partner)
        self.assertEqual((status, out), (400, {"error": "id is required"}))
        status, _, out = self.call("DELETE", "/ca/harness/sessions/embedded", {"id": 3}, token=self.partner)
        self.assertEqual((status, out), (400, {"error": "id must be a string or null"}))
        self.assertEqual(self.call("POST", "/ca/harness/sessions/embedded", good)[0], 401)  # still needs an account
