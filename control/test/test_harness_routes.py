"""Lane P8 harness routes over HTTP: roles, argument checks, the sandbox gate and status codes.
Cases ported from ``src-tauri/src/harness/commands/mod.rs`` (the sandbox and managed-registration
tests)."""

from __future__ import annotations

import importlib.util
import json
import os
import unittest
import urllib.parse
from unittest import mock

from src.agents.harness import bridges
from src.agents.routes import ANY, OVERSEER, all_routes
from src.agents.routes import harness as harness_routes
from src.agents.settings.store import SettingsStore
from src.server import accounts
from support import ServerCase
from test_harness_processes import HarnessHome

ANY_ROWS = {("GET", "/ca/harness/sessions"), ("GET", "/ca/harness/presence"),
            ("POST", "/ca/harness/sessions/embedded"), ("DELETE", "/ca/harness/sessions/embedded"),
            ("GET", "/ca/harness/web/status")}
HEAD = "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
STRICT = HEAD + """[orchestration]
sandbox_strictness = "strict"

[[workspace]]
path = "/abs/relaxed"
orchestration = { sandbox_strictness = "permissive" }
"""
PERMISSIVE = HEAD + '[orchestration]\nsandbox_strictness = "permissive"\n'


class HarnessServer(HarnessHome, ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start()
        self.overseer = accounts.bootstrap_overseer("cross")

    def post(self, path: str, body: dict, token: str | None = None):
        return self.call("POST", path, body, token=token or self.overseer)

    def settings(self, text: str) -> None:
        (self.home / "settings.toml").write_text(text)
        self.assertEqual(SettingsStore.open().load.status, "loaded", SettingsStore.open().load)


class RoleTest(HarnessServer):
    def test_roles_follow_the_plan(self) -> None:
        rows = harness_routes.ROUTES  # this lane's family only; P8 part 2 adds more /ca/harness/ rows
        self.assertEqual(len(rows), 15)  # one row per Tauri command of the lane, plus embedded and web-app rows
        served = {(r.method, r.path) for r in all_routes()}
        for row in rows:
            self.assertIn((row.method, row.path), served)
            self.assertEqual(row.role, ANY if (row.method, row.path) in ANY_ROWS else OVERSEER, row.path)

    def test_partner_gets_403_on_overseer_rows(self) -> None:
        partner = accounts.save_account("pat", "partner")["token"]
        for row in harness_routes.ROUTES:
            if row.role == OVERSEER:
                with self.subTest(path=row.path):
                    self.assertEqual(self.call(row.method, row.path, {}, token=partner)[0], 403)
        status, _, out = self.call("GET", "/ca/harness/sessions", token=partner)
        self.assertEqual((status, out), (200, []))
        with mock.patch.object(bridges, "is_channel_session_live", lambda ws: False), \
                mock.patch.object(bridges, "grok_leader_status", lambda ws: {"leader_live": False}):
            status, _, out = self.call("GET", "/ca/harness/presence?workspace=%2Fabs%2Frepo", token=partner)
        self.assertEqual(status, 200)
        self.assertEqual(out, dict.fromkeys(("claude", "chat", "gemini", "grok", "opencode", "deepseek", "vibe",
                                             "muse", "cursor", "qwen", "kimi"), False))


class SandboxTest(HarnessServer):
    def test_strict_sandbox_policy_blocks_approval_bypass_harnesses(self) -> None:  # commands/mod.rs
        self.settings(STRICT)
        for harness in ("vibe", "qwen", "hermes"):
            self.assertTrue(harness_routes.sandbox_strictness_blocks(harness, "/abs/repo"))
        for harness in ("claude", "grok", "mistral"):
            self.assertFalse(harness_routes.sandbox_strictness_blocks(harness, "/abs/repo"))

    def test_standard_and_permissive_sandbox_policy_never_block(self) -> None:  # commands/mod.rs
        self.assertFalse(harness_routes.sandbox_strictness_blocks("vibe", "/abs/repo"))
        self.settings(PERMISSIVE)
        self.assertFalse(harness_routes.sandbox_strictness_blocks("vibe", "/abs/repo"))

    def test_workspace_override_can_relax_strict_global_policy_for_vibe(self) -> None:  # commands/mod.rs
        self.settings(STRICT)
        self.assertTrue(harness_routes.sandbox_strictness_blocks("vibe", "/abs/other-repo"))
        self.assertFalse(harness_routes.sandbox_strictness_blocks("vibe", "/abs/relaxed"))

    def test_start_inject_and_managed_start_refuse_before_spawning(self) -> None:  # commands/mod.rs
        self.settings(STRICT)
        self.fake("vibe")
        bodies = {"/ca/harness/start": {"prompt": "x"},
                  "/ca/harness/inject": {"body": "x", "is_task": False, "is_wake": True},
                  "/ca/harness/managed/start": {"disk_session_id": "", "prompt": "x"}}
        for path, extra in bodies.items():
            with self.subTest(path=path):
                status, _, out = self.post(path, {"harness": "vibe", "workspace": str(self.ws), **extra})
                self.assertEqual(status, 400)
                self.assertEqual(out["error"], "vibe requires bypassing approval and is blocked by this workspace's "
                                 "strict sandbox policy")
        self.assertEqual(self.calls(), [])


class CommandTest(HarnessServer):
    def test_start_uses_the_workspace_model_and_effort(self) -> None:
        self.fake("claude")
        ws = str(self.ws)
        self.settings(HEAD + f'[[workspace]]\npath = "{ws}"\ndefault_models = {{ claude = "opus" }}\n'
                      'default_efforts = { claude = "high" }\n')
        status, _, out = self.post("/ca/harness/start", {"harness": "claude", "workspace": ws, "prompt": "hi"})
        self.assertEqual((status, out["status"], out["harness"]), (200, "started", "claude"))
        self.assertEqual(self.wait_calls(1)[0]["argv"][1:], ["--model", "opus", "--effort", "high", "-p", "hi"])

    def test_inject_a_wake_and_an_unported_task_bridge(self) -> None:
        self.fake("grok")
        ws = str(self.ws)
        status, _, out = self.post("/ca/harness/inject", {"harness": "grok", "workspace": ws, "body": "ping",
                                                          "is_task": False, "is_wake": True})
        self.assertEqual((status, out["status"]), (200, "spawned"))
        # Codex is the one task bridge still unported (Grok's is wired by seam_wiring while control serves)
        status, _, out = self.post("/ca/harness/inject", {"harness": "chat", "workspace": ws, "body": "ping",
                                                          "is_task": True, "is_wake": False})
        self.assertEqual((status, out["error"]), (501, "not ported yet: deliver_codex_task"))
        status, _, out = self.post("/ca/harness/inject", {"harness": "grok", "workspace": ws, "body": "ping"})
        self.assertEqual((status, out["error"]), (400, "is_task must be a boolean"))

    def test_hub_register_managed_session_is_distinct_from_observed(self) -> None:  # commands/mod.rs
        # Rust registers with leader_socket None and expects success; nothing is mocked here.
        status, _, observed = self.post("/ca/harness/sessions", {"harness": "chat", "workspace": "/abs/repo",
                                                                  "disk_session_id": "thread-observed"})
        self.assertEqual(status, 200, observed)
        self.assertEqual((observed["mode"], observed["managed_pid"], observed["leader_socket"]),
                         ("observed", None, None))
        status, _, owned = self.post("/ca/harness/sessions/managed", {"harness": "gemini", "workspace": "/abs/repo",
                                                                       "disk_session_id": "conv-owned",
                                                                       "managed_pid": 4242})
        self.assertEqual((status, owned["mode"], owned["managed_pid"], owned["state"]), (200, "managed", 4242, "ready"))
        status, _, rows = self.call("GET", "/ca/harness/sessions", token=self.overseer)
        self.assertTrue(any(r["harness"] == "chat" and r["mode"] == "observed" for r in rows))
        self.assertTrue(any(r["harness"] == "gemini" and r["mode"] == "managed" and r["managed_pid"] == 4242
                            for r in rows))

    def test_register_without_a_socket_stores_the_default_one_only_when_it_exists(self) -> None:
        # commands/mod.rs: default_leader_socket(), kept only if the path exists. Not mocked.
        body = {"harness": "chat", "workspace": "/abs/repo", "disk_session_id": "t-1"}
        default = self.user_home / ".grok" / "leader.sock"
        self.assertEqual(self.post("/ca/harness/sessions", body)[2]["leader_socket"], None)
        default.parent.mkdir()
        default.write_text("")
        self.assertEqual(self.post("/ca/harness/sessions", body)[2]["leader_socket"], str(default))
        grok_home = self.tmp / "grok-home"
        grok_home.mkdir()
        (grok_home / "leader.sock").write_text("")
        with mock.patch.dict(os.environ, {"GROK_HOME": str(grok_home)}):
            self.assertEqual(self.post("/ca/harness/sessions", body)[2]["leader_socket"],
                             str(grok_home / "leader.sock"))
        explicit = self.tmp / "explicit.sock"
        with mock.patch.dict(os.environ, {"GROK_LEADER_SOCKET": str(explicit)}):
            self.assertEqual(self.post("/ca/harness/sessions", body)[2]["leader_socket"], None)
            explicit.write_text("")
            self.assertEqual(self.post("/ca/harness/sessions", body)[2]["leader_socket"], str(explicit))
        status, _, out = self.post("/ca/harness/sessions", {**body, "leader_socket": "/run/given.sock"})
        self.assertEqual((status, out["leader_socket"]), (200, "/run/given.sock"))

    def test_hub_register_managed_session_rejects_relative_workspace(self) -> None:  # commands/mod.rs
        status, _, out = self.post("/ca/harness/sessions/managed", {"harness": "chat", "workspace": "relative/repo",
                                                                     "disk_session_id": "t", "managed_pid": 1})
        self.assertEqual(status, 400)
        self.assertIn("absolute", out["error"])
        status, _, out = self.post("/ca/harness/sessions/managed", {"harness": "chat", "workspace": "/abs",
                                                                     "disk_session_id": "t", "managed_pid": -1})
        self.assertEqual((status, out["error"]), (400, "managed_pid must be an integer from 0 to 4294967295"))

    def test_gemini_general_id_is_inferred(self) -> None:
        with mock.patch.object(bridges, "latest_gemini_session_id", lambda ws: "conv-9"):
            _, _, owned = self.post("/ca/harness/sessions/managed", {"harness": "agy", "workspace": "/abs/repo",
                                                                      "disk_session_id": "general", "managed_pid": 7})
        self.assertEqual(owned["disk_session_id"], "conv-9")

    def test_gemini_blank_or_general_id_without_a_conversation_is_kept(self) -> None:
        # commands/mod.rs: `if let Some(inferred) = latest_gemini_session_id(..)`; None keeps the id.
        status, _, owned = self.post("/ca/harness/sessions/managed", {"harness": "agy", "workspace": "/abs/repo",
                                                                       "disk_session_id": "general", "managed_pid": 7})
        self.assertEqual((status, owned["disk_session_id"]), (200, "general"))
        for given in (" ", ""):  # a blank id is then refused by the store, as in Rust (not a 501)
            with self.subTest(given=given):
                status, _, out = self.post("/ca/harness/sessions/managed", {
                    "harness": "gemini", "workspace": "/abs/repo", "disk_session_id": given, "managed_pid": 7})
                self.assertEqual((status, out["error"]), (400, "invalid argument: harness session registration "
                                                               "requires harness, absolute workspace, and disk "
                                                               "session id"))
        conversation = self.user_home / ".gemini" / "antigravity-cli" / "brain" / "conv-tui-1" / "conversation"
        conversation.mkdir(parents=True)
        status, _, owned = self.post("/ca/harness/sessions/managed", {"harness": "agy", "workspace": "/abs/repo",
                                                                       "disk_session_id": "general", "managed_pid": 7})
        self.assertEqual((status, owned["disk_session_id"]), (200, "conv-tui-1"))

    def test_register_needs_a_disk_id_unless_grok_infers_one(self) -> None:
        status, _, out = self.post("/ca/harness/sessions", {"harness": "chat", "workspace": "/abs/repo",
                                                            "disk_session_id": "  "})
        self.assertEqual((status, out["error"]), (400, "diskSessionId is required unless Grok can infer the latest "
                                                       "session"))
        socket = self.tmp / "leader.sock"
        socket.write_text("")
        with mock.patch.object(bridges, "latest_grok_session_id", lambda ws: None):
            status, _, out = self.post("/ca/harness/sessions", {"harness": "grok", "workspace": "/abs/repo"})
        self.assertEqual(out["error"], "no on-disk Grok session for this workspace; pass diskSessionId")
        with mock.patch.object(bridges, "latest_grok_session_id", lambda ws: "g-1"), \
                mock.patch.object(bridges, "default_leader_socket", lambda: socket):
            status, _, out = self.post("/ca/harness/sessions", {"harness": "grok", "workspace": "/abs/repo"})
        self.assertEqual((status, out["disk_session_id"], out["leader_socket"]), (200, "g-1", str(socket)))

    def test_stop_and_managed_start_over_http(self) -> None:
        self.fake("grok")
        ws = str(self.ws)
        with mock.patch.dict(os.environ, {"FAKE_SLEEP": "30"}):
            status, _, out = self.post("/ca/harness/managed/start", {"harness": "grok", "workspace": ws,
                                                                     "disk_session_id": "x", "prompt": "hi"})
        self.assertEqual((status, list(out)), (200, ["start", "registration"]))
        pid = out["start"]["pid"]
        with mock.patch.object(bridges, "active_grok_session_for", lambda ws: None):
            status, _, stopped = self.post("/ca/harness/managed/stop", {"harness": "grok", "workspace": ws})
            self.assertEqual(status, 200, stopped)
            self.assertEqual((status, stopped["killed_pids"]), (200, [pid]))
            status, _, out = self.post("/ca/harness/managed/stop", {"harness": "grok", "workspace": ws})
        self.assertEqual((status, out["error"]), (400, "nothing honestly live to kill for grok in this workspace"))

    def test_relaunch_routes(self) -> None:
        status, _, out = self.post("/ca/harness/relaunch/embedded", {"harness": "qwen", "workspace": "/abs/repo",
                                                                     "instance_key": "k1"})
        self.assertEqual((status, out["sessionId"], out["args"]), (200, "harness-terminal:qwen:/abs/repo:k1",
                                                                  ["--chat-recording"]))
        status, _, out = self.post("/ca/harness/relaunch/terminal", {"harness": "opencode", "workspace": "/abs/repo"})
        self.assertEqual(status, 400)
        self.assertTrue(out["error"].startswith("could not find a terminal emulator"))
        status, _, out = self.post("/ca/harness/relaunch/embedded", {"harness": "nope", "workspace": "/abs/repo",
                                                                     "instance_key": "k1"})
        self.assertEqual((status, out["error"]), (400, "invalid argument: unknown harness: nope (expected grok, chat, "
                                                       "claude, gemini, opencode, deepseek, vibe, muse, cursor, qwen, "
                                                       "kimi, or hermes)"))

    def test_presence_needs_a_workspace(self) -> None:
        status, _, out = self.call("GET", "/ca/harness/presence", token=self.overseer)
        self.assertEqual((status, out["error"]), (400, "workspace is required"))
        query = urllib.parse.urlencode({"workspace": "/abs/repo"})
        status, _, out = self.call("GET", f"/ca/harness/presence?{query}", token=self.overseer)
        self.assertEqual(status, 501)

    def test_web_routes_refuse_a_pty_harness_and_a_relative_workspace(self) -> None:
        status, _, out = self.post("/ca/harness/web/start", {"harness": "claude", "workspace": "/abs/repo"})
        self.assertEqual(status, 400)
        self.assertIn("not a web app", out["error"])
        status, _, out = self.post("/ca/harness/web/start", {"harness": "deepseek", "workspace": "relative"})
        self.assertEqual((status, out["error"]), (400, "workspace must be an absolute path"))
        query = urllib.parse.urlencode({"harness": "deepseek", "workspace": "/abs/repo"})
        status, _, out = self.call("GET", f"/ca/harness/web/status?{query}", token=self.overseer)
        self.assertEqual((status, out), (200, None))
        partner = accounts.save_account("pat2", "partner")["token"]
        status, _, _ = self.call("POST", "/ca/harness/web/start",
                                 {"harness": "deepseek", "workspace": "/abs/repo"}, token=partner)
        self.assertEqual(status, 403)



def _present(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


@unittest.skipUnless(_present("src.agents.claude_channel") and _present("src.agents.workspace.processes"),
                     "P8 part 2 and P16 are not merged into this tree")
class RealOwnerRouteTest(HarnessServer):
    """The two routes the dashboard polls and posts without ids, unmocked, once the owners merge."""

    def test_presence_and_grok_registration_answer_200(self) -> None:
        self.use_real_owners()
        grok_home = self.tmp / "grok"
        sessions = grok_home / "sessions"
        sessions.mkdir(parents=True)
        ws = str(self.ws)
        (grok_home / "active_sessions.json").write_text(json.dumps([{"session_id": "g-7", "pid": 1, "cwd": ws}]))
        with mock.patch.dict(os.environ, {"GROK_HOME": str(grok_home)}):
            query = urllib.parse.urlencode({"workspace": ws})
            status, _, out = self.call("GET", f"/ca/harness/presence?{query}", token=self.overseer)
            self.assertEqual((status, out["grok"]), (200, False))  # no leader socket
            status, _, out = self.post("/ca/harness/sessions", {"harness": "grok", "workspace": ws})
        self.assertEqual((status, out["disk_session_id"], out["leader_socket"]), (200, "g-7", None))


if __name__ == "__main__":
    import unittest

    unittest.main()
