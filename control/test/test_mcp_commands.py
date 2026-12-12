"""The creative-tool and external-MCP Settings commands through the mcp family's rows.

Ported from ``src-tauri/src/commands/settings/creative_tools.rs`` and ``external_mcp.rs``
``tests``. Seams come from ``test_mcp_support.McpEnv``; ``PATH`` is a temp dir.
"""

from __future__ import annotations

import json
import os
import sys
import types
from urllib.parse import quote
from unittest import mock

from src.agents import routes
from src.agents.mcp_config import creative, external, registry, seams
from src.agents.routes import mcp as family
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase
from test_mcp_support import McpEnv
from test_secret_support import SecretEnv


def _get(path: str, **query: str) -> object:
    row = next(r for r in family.ROUTES if (r.method, r.path) == ("GET", path))
    result = row.call(Request(args=(), query={k: [v] for k, v in query.items()}))
    json.dumps(result)
    return result


def _post(path: str, body: dict) -> object:
    row = next(r for r in family.ROUTES if (r.method, r.path) == ("POST", path))
    result = row.call(Request(args=(), query={}, json=body))
    json.dumps(result)
    return result


class SeamDefaultTest(SecretEnv):
    """Without the Channel registry's functions every row is a 501, after the cheap checks."""

    def test_rows_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path) for r in family.ROUTES], [
            ("GET", "/ca/mcp/creative"), ("POST", "/ca/mcp/creative/set-enabled"),
            ("POST", "/ca/mcp/creative/reapply"), ("GET", "/ca/mcp/creative/codex-snippet"),
            ("GET", "/ca/mcp/external"), ("POST", "/ca/mcp/external/set-enabled"),
            ("POST", "/ca/mcp/external/reapply"), ("GET", "/ca/mcp/client/servers"),
            ("GET", "/ca/mcp/client/tools"), ("POST", "/ca/mcp/client/call"),
        ])
        self.assertTrue(all(r.role == routes.OVERSEER for r in family.ROUTES))
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))

    def setUp(self) -> None:
        super().setUp()
        # The owners' modules are absent here whether or not their lanes are merged.
        patcher = mock.patch.dict(sys.modules, {seams.CHANNEL_WORKSPACES: None, seams.PROCESSES: None})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_unported_seams_answer_501(self) -> None:
        ws = str(self.root)
        for call in (lambda: _get("/ca/mcp/creative", workspace=ws),
                     lambda: _post("/ca/mcp/external/set-enabled", {"workspace": ws, "key": "perplexity",
                                                                    "enabled": True}),
                     lambda: _get("/ca/mcp/client/servers", workspace=ws)):
            with self.assertRaises(JobError) as ctx:
                call()
            self.assertEqual((ctx.exception.status, str(ctx.exception)), (501, "not ported yet: servers_dir"))
        self.assertEqual(list(self.root.glob("**/.mcp.json")), [])

    def test_a_failing_process_listing_means_nothing_running(self) -> None:
        self.assertEqual(creative.running_app_basenames(), set())


class SeamOwnerTest(SecretEnv):
    """The seams find the owners' functions by import, so merging those lanes wires the routes
    (contract review, fix round 1: nothing else installs them)."""

    def test_the_owner_modules_are_used_once_present(self) -> None:
        channel = types.ModuleType(seams.CHANNEL_WORKSPACES)
        channel.servers_dir = lambda hub: str(hub.data_dir / "servers")  # p8 returns a str
        channel.workspace_server_name = lambda workspace: "ws-0badf00d"
        processes = types.ModuleType(seams.PROCESSES)
        processes.proc_process_lines = lambda: [(42, "/opt/blender/blender --background")]
        with mock.patch.dict(sys.modules, {seams.CHANNEL_WORKSPACES: channel, seams.PROCESSES: processes}):
            self.assertEqual(seams.workspace_server_name("/w"), "ws-0badf00d")
            self.assertEqual(seams.list_process_lines(), [(42, "/opt/blender/blender --background")])
            self.assertEqual(creative.running_app_basenames(), {"blender"})
            status = _get("/ca/mcp/creative", workspace=str(self.root))
        self.assertEqual(status["workspace"], str(self.root))
        self.assertTrue(any(t["key"] == "coding-assistants-mcp-blender" and t["appRunning"] for t in status["tools"]))

    def test_a_missing_function_or_a_failing_listing(self) -> None:
        processes = types.ModuleType(seams.PROCESSES)

        def broken() -> list:
            raise JobError("failed to inspect local processes: Permission denied (os error 13)", 500)

        processes.proc_process_lines = broken
        with mock.patch.dict(sys.modules, {seams.CHANNEL_WORKSPACES: types.ModuleType("empty"),
                                           seams.PROCESSES: processes}):
            with self.assertRaises(JobError) as ctx:
                seams.workspace_server_name("/w")
            self.assertEqual((ctx.exception.status, str(ctx.exception)), (501, "not ported yet: workspace_server_name"))
            self.assertEqual(creative.running_app_basenames(), set())

    def test_a_missing_owner_package_is_501(self) -> None:
        err = ModuleNotFoundError("No module named 'src.agents.claude_channel'", name="src.agents.claude_channel")
        with mock.patch.object(seams.importlib, "import_module", side_effect=err):
            with self.assertRaises(JobError) as ctx:
                seams.servers_dir(None)
        self.assertEqual((ctx.exception.status, str(ctx.exception)), (501, "not ported yet: servers_dir"))

    def test_an_owner_with_a_broken_import_is_not_hidden_as_501(self) -> None:
        err = ModuleNotFoundError("No module named 'src.agents.harness.capture'", name="src.agents.harness.capture")
        with mock.patch.object(seams.importlib, "import_module", side_effect=err):
            with self.assertRaises(ModuleNotFoundError):
                seams.workspace_server_name("/w")


class CreativeCommandTest(McpEnv):
    def test_require_absolute_rejects_relative(self) -> None:
        # creative_tools.rs require_absolute_rejects_relative; external_mcp.rs the same
        for path in ("/ca/mcp/creative", "/ca/mcp/external", "/ca/mcp/creative/codex-snippet",
                     "/ca/mcp/client/servers"):
            with self.assertRaises(JobError) as ctx:
                _get(path, workspace="rel/x")
            self.assertEqual((str(ctx.exception), ctx.exception.status), ("workspace must be an absolute path", 400))

    def test_resolve_binary_searches_path_only(self) -> None:
        # creative_tools.rs resolve_binary_finds_something_on_path (with a temp PATH)
        found = self.placeholder("ps")
        self.assertEqual(registry.resolve_binary("ps"), found)
        self.assertIsNone(registry.resolve_binary("definitely-not-a-real-binary-xyz"))

    def test_status_reports_all_catalog_tools_with_enabled_flags(self) -> None:
        # creative_tools.rs status_reports_all_catalog_tools_with_enabled_flags
        status = creative.build_status(self.ws, ["coding-assistants-mcp-blender"], [])
        self.assertEqual(len(status["tools"]), len(creative.CATALOG))
        self.assertEqual(len(status["tools"]), 13)  # nine editor bridges, then inkscape, media, colab, comfyui
        rows = {t["key"]: t for t in status["tools"]}
        self.assertEqual((rows["coding-assistants-mcp-blender"]["enabled"],
                          rows["coding-assistants-mcp-blender"]["port"]), (True, 9765))
        self.assertEqual((rows["coding-assistants-mcp-ableton"]["enabled"],
                          rows["coding-assistants-mcp-ableton"]["port"]), (False, 9770))
        self.assertEqual(sum(not t["enabled"] for t in status["tools"]), 12)
        self.assertEqual((rows["coding-assistants-mcp-clipstudio"]["transport"],
                          rows["coding-assistants-mcp-clipstudio"]["port"]), ("stdio-host", None))
        self.assertEqual(list(rows["coding-assistants-mcp-blender"]),
                         ["key", "displayName", "transport", "port", "gatedFlag", "binaryFound", "binaryPath",
                          "appRunning", "enabled"])

    def test_set_enabled_writes_only_found_binaries_and_reapply_catches_up(self) -> None:
        with mock.patch.object(creative, "LAUNCHER", self.root / "gone" / "coding-assistants-mcp"):
            on = _post("/ca/mcp/creative/set-enabled",
                       {"workspace": self.ws, "key": "coding-assistants-mcp-blender", "enabled": True})
            blender = next(t for t in on["tools"] if t["key"] == "coding-assistants-mcp-blender")
            self.assertEqual((blender["enabled"], blender["binaryFound"], on["writtenConfigs"]), (True, False, []))
            self.assertFalse((self.workspace / ".mcp.json").exists())
            self.assertEqual(_get("/ca/mcp/creative/codex-snippet", workspace=self.ws), "")
        binary = self.placeholder("coding-assistants-mcp")
        again = _post("/ca/mcp/creative/reapply", {"workspace": self.ws})
        self.assertEqual(len(again["writtenConfigs"]), 3)
        blender = next(t for t in again["tools"] if t["key"] == "coding-assistants-mcp-blender")
        self.assertEqual((blender["binaryFound"], blender["binaryPath"]), (True, str(binary)))
        written = json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(written["mcpServers"]["coding-assistants-mcp-blender"],
                         {"command": str(binary), "args": ["blender", "--port", "9765", "--workspace", self.ws]})
        self.assertEqual(_get("/ca/mcp/creative/codex-snippet", workspace=self.ws),
                         f'[mcp_servers.coding-assistants-mcp-blender]\ncommand = "{binary}"\n'
                         'args = ["blender", "--port", "9765"]\n')
        self.assertEqual(_get("/ca/mcp/creative", workspace=self.ws)["writtenConfigs"], [])
        off = _post("/ca/mcp/creative/set-enabled",
                    {"workspace": self.ws, "key": "coding-assistants-mcp-blender", "enabled": False})
        self.assertEqual(len(off["writtenConfigs"]), 3)
        self.assertEqual(json.loads((self.workspace / ".mcp.json").read_text())["mcpServers"], {})

    def test_unknown_key_and_body_checks(self) -> None:
        with self.assertRaises(JobError) as ctx:
            _post("/ca/mcp/creative/set-enabled", {"workspace": "rel", "key": "nope", "enabled": True})
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("unknown creative tool: nope", 404))
        with self.assertRaises(JobError) as ctx:
            _post("/ca/mcp/creative/set-enabled",
                  {"workspace": self.ws, "key": "coding-assistants-mcp-blender", "enabled": "yes"})
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("enabled must be a boolean", 400))

    def test_app_running_uses_one_process_sweep(self) -> None:
        seams.set_list_process_lines(lambda: [(1, "/usr/bin/blender --background"), (2, "  "),
                                              (3, "C:/x/UnrealEditor.exe -game"), (4, "/opt/Live")])
        rows = {t["key"]: t["appRunning"] for t in _get("/ca/mcp/creative", workspace=self.ws)["tools"]}
        self.assertEqual({k for k, v in rows.items() if v},
                         {"coding-assistants-mcp-blender", "coding-assistants-mcp-unreal",
                          "coding-assistants-mcp-ableton"})


class ExternalCommandTest(McpEnv):
    def test_status_reports_every_catalog_server_with_auth_and_enabled_flags(self) -> None:
        # external_mcp.rs status_reports_every_catalog_server_with_auth_and_enabled_flags
        status = external.build_status(self.ws, ["perplexity"], [])
        self.assertEqual(len(status["servers"]), len(external.CATALOG))
        rows = {s["key"]: s for s in status["servers"]}
        self.assertEqual((rows["perplexity"]["enabled"], rows["perplexity"]["auth"]["kind"]), (True, "api_key"))
        web = rows["perplexity-web"]
        self.assertEqual((web["enabled"], web["auth"]["kind"], web["authConfigured"]), (False, "session_login", False))
        self.assertIn("Quota-limited", web["notes"])
        self.assertIn("PERPLEXITY_API_KEY", rows["perplexity"]["notes"])
        self.assertEqual(list(web), ["key", "displayName", "docsUrl", "auth", "authConfigured", "notes",
                                     "launcherFound", "launcherPath", "enabled"])

    def test_enabling_writes_bare_command_even_when_this_process_path_hides_it(self) -> None:
        # external_mcp.rs enabling_writes_bare_command_even_when_this_process_path_hides_it,
        # set_enabled_adds_then_removes_each_key_and_spares_hand_added
        mcp = self.workspace / ".mcp.json"
        mcp.write_text(json.dumps({"mcpServers": {"user-fs": {"command": "echo", "args": ["ok"]}}}, indent=2))
        for key, command in (("perplexity", "npx"), ("perplexity-web", "pwm-mcp"), ("steam", "docker")):
            on = _post("/ca/mcp/external/set-enabled", {"workspace": self.ws, "key": key, "enabled": True})
            row = next(s for s in on["servers"] if s["key"] == key)
            self.assertEqual((row["enabled"], row["launcherFound"]), (True, False))
            value = json.loads(mcp.read_text(encoding="utf-8"))
            self.assertEqual(value["mcpServers"][key]["command"], command)
            self.assertNotIn("env", value["mcpServers"][key])
            self.assertEqual(value["mcpServers"]["user-fs"]["command"], "echo")
            _post("/ca/mcp/external/set-enabled", {"workspace": self.ws, "key": key, "enabled": False})
            value = json.loads(mcp.read_text(encoding="utf-8"))
            self.assertNotIn(key, value["mcpServers"])
            self.assertEqual(value["mcpServers"]["user-fs"]["command"], "echo")

    def test_uvx_alone_does_not_count_as_subscription_launcher(self) -> None:
        # external_mcp.rs uvx_alone_does_not_count_as_subscription_launcher
        self.placeholder("uvx")
        self.assertIsNotNone(registry.resolve_binary("uvx"))
        row = next(s for s in external.build_status(self.ws, [], [])["servers"] if s["key"] == "perplexity-web")
        self.assertFalse(row["launcherFound"])
        pwm = self.placeholder("pwm")
        row = next(s for s in external.build_status(self.ws, [], [])["servers"] if s["key"] == "perplexity-web")
        self.assertEqual((row["launcherFound"], row["launcherPath"]), (True, str(pwm)))

    def test_enabled_entries_are_not_gated_on_this_process_path(self) -> None:
        # external_mcp.rs enabled_entries_are_not_gated_on_this_process_path,
        # subscription_launcher_probe_is_package_scripts_only
        entries = external.enabled_entries([s.key for s in external.CATALOG])
        self.assertEqual(len(entries), len(external.CATALOG))
        self.assertTrue(all("/" not in e.command and "\\" not in e.command for e in entries))

    def test_set_enabled_rejects_an_unknown_key(self) -> None:
        # external_mcp.rs set_enabled_rejects_an_unknown_key
        with self.assertRaises(JobError) as ctx:
            _post("/ca/mcp/external/set-enabled", {"workspace": "/tmp/ws", "key": "nope", "enabled": True})
        self.assertIn("unknown external MCP server", str(ctx.exception))

    def test_reapply_and_status(self) -> None:
        _post("/ca/mcp/external/set-enabled", {"workspace": self.ws, "key": "steam", "enabled": True})
        (self.workspace / ".mcp.json").unlink()
        again = _post("/ca/mcp/external/reapply", {"workspace": self.ws})
        self.assertIn(os.path.join(self.ws, ".mcp.json"), again["writtenConfigs"])
        os.environ["STEAM_API_KEY"] = "synthetic-steam"
        status = _get("/ca/mcp/external", workspace=self.ws)
        steam = next(s for s in status["servers"] if s["key"] == "steam")
        self.assertEqual((steam["enabled"], steam["authConfigured"]), (True, True))
        self.assertNotIn("synthetic-steam", json.dumps(status))
        self.assertNotIn("synthetic-steam", (self.workspace / ".mcp.json").read_text(encoding="utf-8"))


class McpHttpTest(McpEnv, ServerCase):
    def test_empty_answers_survive_the_server(self) -> None:
        self.start(rows=family.ROUTES)
        status, _, payload = self.call("GET", f"/ca/mcp/creative/codex-snippet?workspace={self.ws}")
        self.assertEqual((status, payload), (200, ""))
        status, _, payload = self.call("GET", f"/ca/mcp/client/servers?workspace={self.ws}")
        self.assertEqual((status, payload), (200, []))
        status, _, payload = self.call("GET", f"/ca/mcp/client/tools?workspace={quote(self.ws)}&key=steam")
        self.assertEqual(status, 404)
        status, _, payload = self.call("GET", "/ca/mcp/external?workspace=rel")
        self.assertEqual((status, payload), (400, {"error": "workspace must be an absolute path"}))

    def test_tools_list_is_a_get_with_query_fields(self) -> None:
        # Plan section 5: reads use GET. The body form of the Tauri command is gone.
        self.start(rows=family.ROUTES)
        status, _, payload = self.call("POST", "/ca/mcp/client/tools", {"workspace": self.ws, "key": "steam"})
        self.assertEqual(status, 405)
        status, _, payload = self.call("GET", f"/ca/mcp/client/tools?workspace={quote(self.ws)}")
        self.assertEqual((status, payload), (400, {"error": "key must be a string"}))
        status, _, payload = self.call("GET", "/ca/mcp/client/tools?key=steam")
        self.assertEqual((status, payload), (400, {"error": "workspace must be a string"}))
        status, _, payload = self.call("GET", "/ca/mcp/client/tools?workspace=rel&key=steam")
        self.assertEqual((status, payload), (400, {"error": "workspace must be an absolute path"}))
        status, _, payload = self.call("GET", f"/ca/mcp/client/tools?workspace={quote(self.ws)}&key=steam")
        self.assertEqual(status, 404)
        self.assertIn("is not enabled for this workspace", payload["error"])
