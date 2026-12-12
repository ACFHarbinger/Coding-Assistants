"""MCP config rendering and the two registries, ported from ``crates/hub/src/mcp/mod.rs``
``tests``, ``creative.rs`` ``tests`` and ``external_tests.rs``."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from src.agents import mcp_config
from src.agents.mcp_config import CLAUDE, CODEX, GEMINI, OPENCODE, McpServerEntry, codex_toml, creative, external
from src.agents.store import StoreError, open_hub
from src.shared.errors import JobError
from test_mcp_support import McpEnv


def sample() -> list[McpServerEntry]:
    return [McpServerEntry("coding-assistants-mcp-blender", "/opt/ca/bin/coding-assistants-mcp-blender",
                           ("--port", "9765")),
            McpServerEntry("coding-assistants-channel", "/opt/ca/bin/x")]


class RenderTest(unittest.TestCase):
    def test_claude_and_gemini_use_the_mcp_servers_shape(self) -> None:
        # mod.rs claude_and_gemini_use_the_mcp_servers_shape
        for client in (CLAUDE, GEMINI):
            value = json.loads(mcp_config.render_merged(client, sample(), ""))
            blender = value["mcpServers"]["coding-assistants-mcp-blender"]
            self.assertEqual(blender, {"command": "/opt/ca/bin/coding-assistants-mcp-blender",
                                       "args": ["--port", "9765"]})

    def test_output_is_serde_pretty_with_sorted_keys(self) -> None:
        out = mcp_config.render_merged(CLAUDE, sample()[1:], '{"z":1,"a":[]}')
        self.assertEqual(out, '{\n  "a": [],\n  "mcpServers": {\n    "coding-assistants-channel": {\n'
                              '      "args": [],\n      "command": "/opt/ca/bin/x"\n    }\n  },\n  "z": 1\n}\n')

    def test_claude_merge_preserves_a_hand_added_server_and_overwrites_only_our_keys(self) -> None:
        # mod.rs claude_merge_preserves_a_hand_added_server_and_overwrites_only_our_keys
        existing = json.dumps({"mcpServers": {"user-filesystem": {"command": "npx", "args": ["-y", "@mcp/fs"]},
                                              "coding-assistants-channel": {"command": "STALE"}}})
        value = json.loads(mcp_config.render_merged(CLAUDE, sample(), existing))
        self.assertEqual(value["mcpServers"]["user-filesystem"]["command"], "npx")
        self.assertEqual(value["mcpServers"]["coding-assistants-channel"]["command"], "/opt/ca/bin/x")

    def test_claude_merge_is_idempotent(self) -> None:
        # mod.rs claude_merge_is_idempotent
        once = mcp_config.render_merged(CLAUDE, sample(), "")
        self.assertEqual(mcp_config.render_merged(CLAUDE, sample(), once), once)

    def test_opencode_uses_command_array_and_local_type(self) -> None:
        # mod.rs opencode_uses_command_array_and_local_type
        value = json.loads(mcp_config.render_merged(OPENCODE, sample(), ""))
        self.assertEqual(value["mcp"]["coding-assistants-mcp-blender"],
                         {"type": "local", "enabled": True,
                          "command": ["/opt/ca/bin/coding-assistants-mcp-blender", "--port", "9765"]})

    def test_opencode_merge_keeps_unrelated_top_level_keys(self) -> None:
        # mod.rs opencode_merge_keeps_unrelated_top_level_keys
        existing = json.dumps({"theme": "opencode", "mcp": {"other": {"type": "local"}}})
        value = json.loads(mcp_config.render_merged(OPENCODE, sample(), existing))
        self.assertEqual(value["theme"], "opencode")
        self.assertIsInstance(value["mcp"]["other"], dict)
        self.assertIsInstance(value["mcp"]["coding-assistants-channel"], dict)

    def test_render_replacing_removes_a_disabled_owned_key_but_keeps_hand_added_servers(self) -> None:
        # mod.rs render_replacing_removes_a_disabled_owned_key_but_keeps_hand_added_servers
        owned = ["coding-assistants-mcp-blender", "coding-assistants-mcp-krita"]
        both = [McpServerEntry("coding-assistants-mcp-blender", "/b", ("--port", "9765")),
                McpServerEntry("coding-assistants-mcp-krita", "/k", ("--port", "9766"))]
        start = json.loads(mcp_config.render_replacing(CLAUDE, owned, both, ""))
        start["mcpServers"]["user-fs"] = {"command": "npx", "args": ["-y", "@mcp/fs"]}
        value = json.loads(mcp_config.render_replacing(CLAUDE, owned, both[:1], json.dumps(start)))
        self.assertIn("coding-assistants-mcp-blender", value["mcpServers"])
        self.assertNotIn("coding-assistants-mcp-krita", value["mcpServers"])
        self.assertEqual(value["mcpServers"]["user-fs"]["command"], "npx")

    def test_render_replacing_with_no_owned_keys_matches_render_merged(self) -> None:
        # mod.rs render_replacing_with_no_owned_keys_matches_render_merged
        existing = json.dumps({"mcpServers": {"x": {"command": "y"}}})
        self.assertEqual(mcp_config.render_replacing(CLAUDE, [], sample(), existing),
                         mcp_config.render_merged(CLAUDE, sample(), existing))

    def test_unparseable_or_odd_existing_configs_are_replaced_leniently(self) -> None:
        for existing in ("", "not json", "[1, 2]", '{"mcpServers": 5}', '{"a": NaN}'):
            value = json.loads(mcp_config.render_merged(CLAUDE, sample()[1:], existing))
            self.assertEqual(list(value["mcpServers"]), ["coding-assistants-channel"], existing)
        kept = json.loads(mcp_config.render_merged(CLAUDE, sample()[1:], '{"mcpServers": 5, "keep": true}'))
        self.assertTrue(kept["keep"])

    def test_config_paths_are_what_each_client_reads(self) -> None:
        # mod.rs config_paths_are_what_each_client_reads
        self.assertEqual(mcp_config.workspace_relative_config_path(CLAUDE), ".mcp.json")
        self.assertEqual(mcp_config.workspace_relative_config_path(GEMINI), ".gemini/settings.json")
        self.assertEqual(mcp_config.workspace_relative_config_path(OPENCODE), "opencode.json")
        self.assertIsNone(mcp_config.workspace_relative_config_path(CODEX))
        self.assertEqual(mcp_config.home_relative_config_path(CODEX), ".codex/config.toml")


class CodexTomlTest(unittest.TestCase):
    def test_codex_toml_from_empty_writes_a_table_per_server(self) -> None:
        # mod.rs codex_toml_from_empty_is_valid_and_reparses (exact toml_edit bytes)
        self.assertEqual(mcp_config.render_merged(CODEX, sample(), ""),
                         '[mcp_servers.coding-assistants-channel]\ncommand = "/opt/ca/bin/x"\nargs = []\n\n'
                         '[mcp_servers.coding-assistants-mcp-blender]\n'
                         'command = "/opt/ca/bin/coding-assistants-mcp-blender"\nargs = ["--port", "9765"]\n')
        self.assertEqual(mcp_config.render_merged(CODEX, [], ""), "")

    def test_merging_into_an_existing_config_is_not_ported(self) -> None:
        # Kept under its first name: it pinned the 501 that lane WIRE-SEAMS removed, and now pins the
        # merge (mod.rs codex_toml_writes_a_table_per_server_and_keeps_user_config).
        existing = 'model = "o3"\n\n[mcp_servers.user-thing]\ncommand = "foo"\n'
        out = mcp_config.render_merged(CODEX, sample(), existing)
        self.assertIn('model = "o3"', out)
        self.assertIn("[mcp_servers.user-thing]", out)
        self.assertIn("[mcp_servers.coding-assistants-mcp-blender]", out)
        self.assertIn('command = "/opt/ca/bin/coding-assistants-mcp-blender"', out)
        self.assertIn('args = ["--port", "9765"]', out)
        self.assertEqual(mcp_config.render_merged(CODEX, sample(), out), out)  # idempotent

    def test_string_and_key_styles_follow_toml_write(self) -> None:
        cases = {
            "plain": '"plain"',
            "C:\\tools\\mcp.exe": "'C:\\tools\\mcp.exe'",
            'say "hi"': "'say \"hi\"'",
            "tab\there": '"tab\\there"',
            "line\nbreak": '"""\nline\nbreak"""',
            "it's \\ here": "'''it's \\ here'''",
            "it's \\ ''' \"": '"it\'s \\\\ \'\'\' \\""',
            "bell\x07": '"bell\\u0007"',
            "caf\u00e9": '"caf\u00e9"',
        }
        for raw, want in cases.items():
            self.assertEqual(codex_toml.string_repr(raw), want, raw)
        self.assertEqual(codex_toml.key_repr("coding-assistants-mcp-blender"), "coding-assistants-mcp-blender")
        self.assertEqual(codex_toml.key_repr("my key"), '"my key"')
        self.assertEqual(codex_toml.key_repr('a"b'), "'a\"b'")
        self.assertEqual(codex_toml.key_repr(""), '""')
        out = mcp_config.render_merged(CODEX, [McpServerEntry("a.b", "C:\\x", ("'q'",))], "")
        self.assertEqual(out, "[mcp_servers.\"a.b\"]\ncommand = 'C:\\x'\nargs = [\"'q'\"]\n")


class CatalogTest(unittest.TestCase):
    def test_catalog_keys_are_unique_and_match_binary_basenames(self) -> None:
        # creative.rs catalog_keys_are_unique_and_match_binary_basenames
        keys = [t.key for t in creative.CATALOG]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(keys), 13)  # nine editor bridges, then the four headless Rogue Play servers
        self.assertEqual(keys[9:], [f"coding-assistants-mcp-{n}" for n in ("inkscape", "media", "colab", "comfyui")])
        for tool in creative.CATALOG:
            self.assertEqual(tool.binary, "coding-assistants-mcp")
            self.assertEqual(tool.default_args[0], tool.key.removeprefix("coding-assistants-mcp-"))
        clip = creative.tool("coding-assistants-mcp-clipstudio")
        self.assertEqual((clip.transport, clip.default_args, clip.port, clip.gated_flag),
                         ("stdio-host", ("clipstudio",), None, None))
        for name in ("inkscape", "media", "colab", "comfyui"):
            art = creative.tool(f"coding-assistants-mcp-{name}")
            self.assertEqual((art.transport, art.default_args, art.port, art.gated_flag, art.app_process_names),
                             ("subprocess", (name,), None, None, ()))

    def test_ableton_catalog_entry_uses_port_9770_and_lom_gate(self) -> None:
        # creative.rs ableton_catalog_entry_uses_port_9770_and_lom_gate
        ableton = creative.tool("coding-assistants-mcp-ableton")
        self.assertEqual((ableton.port, ableton.gated_flag, ableton.transport, ableton.default_args),
                         (9770, "--allow-run-lom", "socket", ("ableton", "--port", "9770")))
        self.assertIn("Live", ableton.app_process_names)

    def test_external_keys_are_unique_and_disjoint_from_creative(self) -> None:
        # external_tests.rs catalog_keys_are_unique_and_disjoint_from_creative
        keys = [s.key for s in external.CATALOG]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertFalse(set(keys) & {t.key for t in creative.CATALOG})

    def test_catalog_launchers_match_the_spiked_packages(self) -> None:
        # external_tests.rs catalog_launchers_match_the_spiked_packages
        api, web = external.server("perplexity"), external.server("perplexity-web")
        self.assertEqual((api.command, api.default_args, api.auth),
                         ("npx", ("-y", "@perplexity-ai/mcp-server"), external.AuthKind("api_key", "PERPLEXITY_API_KEY")))
        self.assertIn("PERPLEXITY_API_KEY", api.notes)
        self.assertIsNone(api.auth_token_relpath)
        self.assertEqual((web.command, web.default_args, web.auth.setup_cmd), ("pwm-mcp", (), "pwm login"))
        self.assertIn("Quota-limited", web.notes)
        self.assertIn("30", web.notes)
        self.assertEqual(web.auth_token_relpath, ".config/perplexity-web-mcp/token")
        self.assertEqual(web.launcher_probe_names(), ("pwm-mcp", "pwm"))
        self.assertEqual(api.launcher_aliases, ())

    def test_catalog_steam_launches_the_docker_image_with_passthrough_env(self) -> None:
        # external_tests.rs catalog_steam_launches_the_docker_image_with_passthrough_env,
        # steam_entry_never_writes_the_api_key_value_into_args
        steam = external.server("steam")
        args = ("run", "--rm", "-i", "-e", "STEAM_API_KEY", "-e", "STEAM_ID", "ghcr.io/dsp/mcp-server-steam:latest")
        self.assertEqual((steam.command, steam.default_args, steam.auth.env_var), ("docker", args, "STEAM_API_KEY"))
        self.assertEqual(external.entry_for(steam).args, args)
        self.assertIn("STEAM_ID", steam.notes)
        self.assertEqual(steam.docs_url, "https://github.com/dsp/mcp-server-steam")

    def test_web_entry_is_bare_pwm_mcp_with_no_args(self) -> None:
        # external_tests.rs web_entry_is_bare_pwm_mcp_with_no_args
        self.assertEqual(external.entry_for(external.server("perplexity-web")), McpServerEntry("perplexity-web", "pwm-mcp"))

    def test_auth_json(self) -> None:
        self.assertEqual([s.auth.to_json() for s in external.CATALOG],
                         [{"kind": "api_key", "env_var": "PERPLEXITY_API_KEY"},
                          {"kind": "session_login", "setup_cmd": "pwm login"},
                          {"kind": "api_key", "env_var": "STEAM_API_KEY"},
                          {"kind": "oauth", "setup_cmd": "claude mcp login tripo"}])


class AuthPresenceTest(McpEnv):
    def test_auth_configured_reports_presence_and_unknown(self) -> None:
        # external_tests.rs auth_configured_reports_presence_and_unknown
        self.assertIs(external.AuthKind("none").configured(), True)
        self.assertIsNone(external.AuthKind("session_login", setup_cmd="x").configured())
        self.assertIs(external.AuthKind("api_key", "CA_EXTERNAL_MCP_DEFINITELY_UNSET").configured(), False)
        self.assertIs(external.AuthKind("api_key", "PATH").configured(), True)
        os.environ["PERPLEXITY_API_KEY"] = "   "
        self.assertIs(external.server("perplexity").auth_configured(), False)

    def test_session_token_probe_is_existence_only(self) -> None:
        # external_tests.rs session_token_probe_is_existence_only
        rel = ".config/perplexity-web-mcp/token"
        web = external.server("perplexity-web")
        self.assertFalse(external.token_file_exists_in(str(self.user_home), rel))
        self.assertIs(web.auth_configured(), False)
        token = self.user_home / rel
        token.parent.mkdir(parents=True)
        token.write_bytes(b"not-a-real-token\n")
        self.assertTrue(external.token_file_exists_in(str(self.user_home), rel))
        self.assertIs(web.auth_configured(), True)
        del os.environ["HOME"]
        self.assertIs(web.auth_configured(), False)


class RegistryTest(McpEnv):
    def read_mcp(self) -> dict:
        return json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))

    def blender(self, path: str = "/opt/b") -> McpServerEntry:
        return creative.entry_for(creative.tool("coding-assistants-mcp-blender"), path)

    def krita(self) -> McpServerEntry:
        return creative.entry_for(creative.tool("coding-assistants-mcp-krita"), "/opt/k")

    def test_enabled_set_round_trips_through_the_registry_file(self) -> None:
        # creative.rs enabled_set_round_trips_through_the_registry_file,
        # unknown_keys_in_the_state_file_are_ignored; external_tests.rs
        # enabled_set_round_trips_and_drops_unknown_keys, external_state_file_uses_its_own_suffix
        from src.agents.mcp_config import registry
        ws = str(self.root / "proj")
        with open_hub() as hub:
            self.assertEqual(creative.enabled_keys(hub, ws), [])
            registry.set_enabled_keys(hub, ws, "creative", {"coding-assistants-mcp-blender",
                                                            "coding-assistants-mcp-obsolete"})
            self.assertEqual(creative.enabled_keys(hub, ws), ["coding-assistants-mcp-blender"])
            registry.set_enabled_keys(hub, ws, "external", {"perplexity", "not-a-real-server"})
            self.assertEqual(external.enabled_keys(hub, ws), ["perplexity"])
            path = registry.state_path(hub, ws, "external")
            self.assertTrue(path.name.endswith(".external.json"))
            self.assertEqual(path.parent, hub.data_dir / "servers")
            self.assertEqual(path.read_text(encoding="utf-8"),
                             '{\n  "enabled": [\n    "not-a-real-server",\n    "perplexity"\n  ],\n'
                             f'  "workspace": "{ws}"\n}}\n')
            for bad in ("not json", '{"enabled": [1]}', '{"enabled": "x"}', '{"enabled": [], "enabled": []}',
                        '{"workspace": 5}'):
                path.write_text(bad, encoding="utf-8")
                self.assertEqual(external.enabled_keys(hub, ws), [], bad)
            path.write_text('{"enabled": ["steam", "perplexity", "steam"], "extra": 1}', encoding="utf-8")
            self.assertEqual(external.enabled_keys(hub, ws), ["perplexity", "steam"])

    def test_apply_adds_then_removes_the_entry_and_spares_hand_added_servers(self) -> None:
        # creative.rs apply_adds_then_removes_the_entry_and_spares_hand_added_servers
        creative.apply_to_workspace(self.ws, [self.blender(), self.krita()])
        value = self.read_mcp()
        self.assertIn("coding-assistants-mcp-blender", value["mcpServers"])
        self.assertIn("coding-assistants-mcp-krita", value["mcpServers"])
        value["mcpServers"]["user-fs"] = {"command": "npx", "args": ["-y", "@mcp/fs"]}
        (self.workspace / ".mcp.json").write_text(json.dumps(value, indent=2), encoding="utf-8")
        creative.apply_to_workspace(self.ws, [self.blender()])
        value = self.read_mcp()
        self.assertIn("coding-assistants-mcp-blender", value["mcpServers"])
        self.assertNotIn("coding-assistants-mcp-krita", value["mcpServers"])
        self.assertEqual(value["mcpServers"]["user-fs"]["command"], "npx")
        creative.apply_to_workspace(self.ws, [])
        value = self.read_mcp()
        self.assertNotIn("coding-assistants-mcp-blender", value["mcpServers"])
        self.assertEqual(value["mcpServers"]["user-fs"]["command"], "npx")

    def test_apply_does_not_create_empty_config_files(self) -> None:
        # creative.rs apply_does_not_create_empty_config_files
        self.assertEqual(creative.apply_to_workspace(self.ws, []), [])
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_apply_writes_every_workspace_client(self) -> None:
        # creative.rs apply_writes_every_workspace_client
        written = creative.apply_to_workspace(self.ws, [self.blender()])
        self.assertEqual(written, [os.path.join(self.ws, ".mcp.json"), os.path.join(self.ws, ".gemini/settings.json"),
                                   os.path.join(self.ws, "opencode.json")])

    def test_apply_rejects_a_relative_workspace(self) -> None:
        # creative.rs and external_tests.rs apply_rejects_a_relative_workspace
        for module, word in ((creative, "creative-tool"), (external, "external MCP")):
            with self.assertRaises(StoreError) as ctx:
                module.apply_to_workspace("rel/path", [])
            self.assertEqual(str(ctx.exception),
                             f"invalid argument: {word} registration requires an absolute workspace path")

    def test_apply_appends_workspace_flag_to_each_rendered_entry(self) -> None:
        # creative.rs apply_appends_workspace_flag_to_each_rendered_entry
        creative.apply_to_workspace(self.ws, [self.blender()])
        self.assertEqual(self.read_mcp()["mcpServers"]["coding-assistants-mcp-blender"]["args"],
                         ["blender", "--port", "9765", "--workspace", self.ws])
        opencode = json.loads((self.workspace / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(opencode["mcp"]["coding-assistants-mcp-blender"]["command"][-2:], ["--workspace", self.ws])

    def test_apply_does_not_duplicate_an_existing_workspace_flag(self) -> None:
        # creative.rs apply_does_not_duplicate_an_existing_workspace_flag
        entry = self.blender()._replace(args=(*self.blender().args, "--workspace", self.ws))
        creative.apply_to_workspace(self.ws, [entry])
        self.assertEqual(self.read_mcp()["mcpServers"]["coding-assistants-mcp-blender"]["args"].count("--workspace"), 1)

    def test_apply_is_idempotent(self) -> None:
        # creative.rs apply_is_idempotent; external_tests.rs apply_is_idempotent
        creative.apply_to_workspace(self.ws, [self.blender()])
        first = (self.workspace / ".mcp.json").read_text(encoding="utf-8")
        self.assertEqual(creative.apply_to_workspace(self.ws, [self.blender()]), [])
        self.assertEqual((self.workspace / ".mcp.json").read_text(encoding="utf-8"), first)
        external.apply_to_workspace(self.ws, [external.entry_for(external.server("perplexity"))])
        self.assertEqual(external.apply_to_workspace(self.ws, [external.entry_for(external.server("perplexity"))]), [])

    def test_external_apply_adds_then_removes_only_its_own_keys(self) -> None:
        # external_tests.rs apply_adds_then_removes_only_its_own_keys
        external.apply_to_workspace(self.ws, [external.entry_for(external.server("perplexity"))])
        server = self.read_mcp()["mcpServers"]["perplexity"]
        self.assertEqual(server, {"command": "npx", "args": ["-y", "@perplexity-ai/mcp-server"]})
        external.apply_to_workspace(self.ws, [])
        self.assertNotIn("perplexity", self.read_mcp()["mcpServers"])

    def test_apply_enables_then_disables_each_server_and_spares_hand_added(self) -> None:
        # external_tests.rs apply_enables_then_disables_each_perplexity_server_and_spares_hand_added
        for key in ("perplexity", "perplexity-web", "steam"):
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                entry = external.entry_for(external.server(key))
                external.apply_to_workspace(tmp, [entry])
                mcp = Path(tmp) / ".mcp.json"
                value = json.loads(mcp.read_text(encoding="utf-8"))
                value["mcpServers"]["user-fs"] = {"command": "npx", "args": ["-y", "@mcp/fs"]}
                mcp.write_text(json.dumps(value, indent=2), encoding="utf-8")
                self.assertEqual(json.loads(mcp.read_text())["mcpServers"][key]["command"], entry.command)
                external.apply_to_workspace(tmp, [])
                value = json.loads(mcp.read_text(encoding="utf-8"))
                self.assertNotIn(key, value["mcpServers"])
                self.assertEqual(value["mcpServers"]["user-fs"]["command"], "npx")

    def test_external_and_creative_registries_compose_without_clobbering(self) -> None:
        # external_tests.rs external_and_creative_registries_compose_without_clobbering
        perplexity = external.entry_for(external.server("perplexity"))
        creative.apply_to_workspace(self.ws, [self.blender("/opt/blender-bridge")])
        external.apply_to_workspace(self.ws, [perplexity])
        servers = self.read_mcp()["mcpServers"]
        self.assertIn("coding-assistants-mcp-blender", servers)
        self.assertIn("perplexity", servers)
        external.apply_to_workspace(self.ws, [])
        servers = self.read_mcp()["mcpServers"]
        self.assertIn("coding-assistants-mcp-blender", servers)
        self.assertNotIn("perplexity", servers)
        external.apply_to_workspace(self.ws, [perplexity])
        creative.apply_to_workspace(self.ws, [])
        servers = self.read_mcp()["mcpServers"]
        self.assertIn("perplexity", servers)
        self.assertNotIn("coding-assistants-mcp-blender", servers)

    def test_unreadable_config_reads_as_empty_and_a_trailing_slash_is_kept(self) -> None:
        (self.workspace / ".mcp.json").write_bytes(b"\xff\xfe not utf-8")
        ws = self.ws + "/"
        written = creative.apply_to_workspace(ws, [self.blender()])
        self.assertEqual(written[0], ws + ".mcp.json")
        self.assertEqual(self.read_mcp()["mcpServers"]["coding-assistants-mcp-blender"]["args"][-1], ws)


class RemoteEntryTest(McpEnv):
    """Tripo Studio: a remote (streamable HTTP, OAuth) server written into each client's own remote form."""

    URL = "https://msapi.tripo3d.ai/mcp"

    def entry(self) -> McpServerEntry:
        return external.entry_for(external.server("tripo"))

    def test_the_catalog_row_is_remote_oauth_and_off_by_default(self) -> None:
        tripo = external.server("tripo")
        self.assertEqual((tripo.url, tripo.command, tripo.default_args), (self.URL, "", ()))
        self.assertEqual(tripo.auth, external.AuthKind("oauth", setup_cmd="claude mcp login tripo"))
        self.assertIsNone(tripo.auth_configured())  # the client's own store holds the token; never looked for
        self.assertIn("credits", tripo.notes)
        ws = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(ws, ignore_errors=True))
        row = next(r for r in external.status(ws)["servers"] if r["key"] == "tripo")
        self.assertFalse(row["enabled"])

    def test_each_client_gets_its_own_remote_form(self) -> None:
        entry = self.entry()
        claude = json.loads(mcp_config.render_merged(CLAUDE, [entry], ""))
        gemini = json.loads(mcp_config.render_merged(GEMINI, [entry], ""))
        opencode = json.loads(mcp_config.render_merged(OPENCODE, [entry], ""))
        self.assertEqual(claude, {"mcpServers": {"tripo": {"type": "http", "url": self.URL}}})
        self.assertEqual(gemini, {"mcpServers": {"tripo": {"httpUrl": self.URL}}})
        self.assertEqual(opencode, {"mcp": {"tripo": {"type": "remote", "url": self.URL, "enabled": True}}})
        codex = mcp_config.render_merged(CODEX, [entry], "")
        self.assertEqual(codex, f'[mcp_servers.tripo]\nurl = "{self.URL}"\n')
        merged = mcp_config.render_merged(CODEX, [entry], '[mcp_servers.other]\ncommand = "x"\nargs = []\n')
        self.assertIn(f'url = "{self.URL}"', merged)
        self.assertIn('command = "x"', merged)
        self.assertNotIn("command", merged.split("[mcp_servers.tripo]")[1])

    def test_no_client_config_carries_a_token_or_a_command(self) -> None:
        for client in (CLAUDE, GEMINI, OPENCODE, CODEX):
            text = mcp_config.render_merged(client, [self.entry()], "")
            self.assertNotIn("Authorization", text)
            self.assertNotIn("Bearer", text)
            self.assertNotIn('"command"', text)

    def test_a_local_entry_is_unchanged_and_json_adds_url_only_when_remote(self) -> None:
        local = McpServerEntry("a", "cmd", ("x",))
        self.assertEqual(local.to_json(), {"key": "a", "command": "cmd", "args": ["x"]})
        self.assertEqual(self.entry().to_json()["url"], self.URL)
        self.assertEqual(json.loads(mcp_config.render_merged(CLAUDE, [local], "")),
                         {"mcpServers": {"a": {"command": "cmd", "args": ["x"]}}})

    def test_enabling_writes_the_remote_form_and_disabling_removes_it(self) -> None:
        ws = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(ws, ignore_errors=True))
        external.set_enabled(str(ws), "tripo", True)
        written = json.loads((ws / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(written["mcpServers"]["tripo"], {"type": "http", "url": self.URL})
        row = next(s for s in external.status(str(ws))["servers"] if s["key"] == "tripo")
        self.assertEqual((row["enabled"], row["url"], row["launcherFound"], row["launcherPath"], row["authConfigured"]),
                         (True, self.URL, True, None, None))
        external.set_enabled(str(ws), "tripo", False)
        self.assertNotIn("tripo", json.loads((ws / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"])

