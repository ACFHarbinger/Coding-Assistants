"""Merging MCP servers into an existing Codex ``config.toml`` (``mcp_config/codex_merge.py``).

Ported from the Rust tests of ``crates/hub/src/mcp/mod.rs`` (read at ``fd1d01ee``); each test names
its source.
"""

from __future__ import annotations

import tomllib
import unittest
from unittest import mock

from src.agents import mcp_config
from src.agents.mcp_config import CODEX, McpServerEntry, codex_merge, codex_toml
from src.shared.errors import JobError

BLENDER = "coding-assistants-mcp-blender"


def sample() -> list[McpServerEntry]:
    return [McpServerEntry(BLENDER, "/opt/ca/bin/coding-assistants-mcp-blender", ("--port", "9765")),
            McpServerEntry("coding-assistants-channel", "/opt/ca/bin/x")]


class MergeTest(unittest.TestCase):
    def test_a_table_per_server_and_the_user_config_stays(self) -> None:
        # codex_toml_writes_a_table_per_server_and_keeps_user_config
        existing = 'model = "o3"\n\n[mcp_servers.user-thing]\ncommand = "foo"\n'
        out = mcp_config.render_merged(CODEX, sample(), existing)
        self.assertEqual(
            out,
            'model = "o3"\n\n[mcp_servers.user-thing]\ncommand = "foo"\n\n'
            '[mcp_servers.coding-assistants-channel]\ncommand = "/opt/ca/bin/x"\nargs = []\n\n'
            f'[mcp_servers.{BLENDER}]\ncommand = "/opt/ca/bin/coding-assistants-mcp-blender"\n'
            'args = ["--port", "9765"]\n')
        self.assertEqual(mcp_config.render_merged(CODEX, sample(), out), out)  # idempotent

    def test_the_output_reparses_as_toml(self) -> None:
        # codex_toml_from_empty_is_valid_and_reparses, and the same through an existing file
        for existing in ("", 'model = "o3"\n', "# only a comment\n", "[tui]\nnotifications = true\n"):
            parsed = tomllib.loads(mcp_config.render_merged(CODEX, sample(), existing))
            self.assertEqual(parsed["mcp_servers"]["coding-assistants-channel"], {"command": "/opt/ca/bin/x", "args": []})
            self.assertEqual(parsed["mcp_servers"][BLENDER]["args"], ["--port", "9765"])

    def test_comments_and_spacing_of_what_it_does_not_touch_survive(self) -> None:
        existing = '# my codex\nmodel  =  "o3"   # pinned\n\n[tui]\n# keep\nnotifications = true\n'
        out = mcp_config.render_merged(CODEX, sample()[1:], existing)
        self.assertTrue(out.startswith(existing), out)

    def test_an_existing_server_of_ours_is_replaced_in_place(self) -> None:
        first = mcp_config.render_merged(CODEX, sample(), 'model = "o3"\n')
        moved = [McpServerEntry(BLENDER, "/new/path", ("--port", "1"))]
        out = mcp_config.render_merged(CODEX, moved, first)
        parsed = tomllib.loads(out)
        self.assertEqual(parsed["mcp_servers"][BLENDER], {"command": "/new/path", "args": ["--port", "1"]})
        self.assertIn("coding-assistants-channel", parsed["mcp_servers"])  # not owned here: kept
        self.assertEqual(out.count(f"[mcp_servers.{BLENDER}]"), 1)

    def test_a_disabled_owned_table_is_removed(self) -> None:
        # render_replacing_removes_a_disabled_codex_table
        owned = [BLENDER]
        start = mcp_config.render_replacing(CODEX, owned, [McpServerEntry(BLENDER, "/b")], 'model = "o3"\n')
        self.assertIn(f"[mcp_servers.{BLENDER}]", start)
        out = mcp_config.render_replacing(CODEX, owned, [], start)
        self.assertNotIn(BLENDER, out)
        self.assertIn('model = "o3"', out)

    def test_a_hand_added_server_survives_the_removal(self) -> None:
        existing = '[mcp_servers.mine]\ncommand = "x"\n\n' + f'[mcp_servers.{BLENDER}]\ncommand = "/b"\nargs = []\n'
        out = mcp_config.render_replacing(CODEX, [BLENDER], [], existing)
        self.assertEqual(out, '[mcp_servers.mine]\ncommand = "x"\n')

    def test_with_no_owned_keys_replacing_matches_merged(self) -> None:
        # render_replacing_with_no_owned_keys_matches_render_merged
        existing = 'model = "o3"\n'
        self.assertEqual(mcp_config.render_replacing(CODEX, [], sample(), existing),
                         mcp_config.render_merged(CODEX, sample(), existing))

    def test_text_that_is_not_toml_starts_a_new_document(self) -> None:
        # render_codex_toml: `parse().unwrap_or_else(|_| DocumentMut::new())`; prune leaves it alone
        self.assertEqual(mcp_config.render_merged(CODEX, sample(), "this is [not toml"),
                         codex_toml.render_fresh(sample()))
        self.assertEqual(codex_merge.prune("this is [not toml", [BLENDER]), "this is [not toml")

    def test_an_empty_config_is_the_fresh_document(self) -> None:
        self.assertEqual(codex_merge.render(sample(), ""), codex_toml.render_fresh(sample()))
        self.assertEqual(codex_merge.render([], ""), "")

    def test_keys_are_written_in_byte_order_and_the_last_duplicate_wins(self) -> None:
        entries = [McpServerEntry("b", "/1"), McpServerEntry("a", "/2"), McpServerEntry("b", "/3")]
        out = mcp_config.render_merged(CODEX, entries, "x = 1\n")
        self.assertEqual(out, 'x = 1\n\n[mcp_servers.a]\ncommand = "/2"\nargs = []\n\n[mcp_servers.b]\ncommand = "/3"\nargs = []\n')

    def test_an_mcp_servers_that_is_not_a_table_is_a_400(self) -> None:
        with self.assertRaises(JobError) as caught:
            mcp_config.render_merged(CODEX, sample(), "mcp_servers = 5\n")
        self.assertEqual(caught.exception.status, 400)

    def test_valid_toml_the_layout_cannot_hold_is_refused_not_replaced(self) -> None:
        from src.agents.settings import toml_layout

        existing = 'model = "o3"\n'
        with mock.patch.object(toml_layout, "parse", side_effect=toml_layout.LayoutError("boom")):
            with self.assertRaises(JobError) as caught:
                mcp_config.render_merged(CODEX, sample(), existing)
            self.assertEqual(caught.exception.status, 400)
            with self.assertRaises(JobError):
                codex_merge.prune(existing, [BLENDER])

    def test_quoting_follows_toml_write(self) -> None:
        entries = [McpServerEntry("odd key", "C:\\tools\\mcp.exe", ('say "hi"',))]
        out = mcp_config.render_merged(CODEX, entries, "x = 1\n")
        parsed = tomllib.loads(out)
        self.assertEqual(parsed["mcp_servers"]["odd key"], {"command": "C:\\tools\\mcp.exe", "args": ['say "hi"']})
        self.assertIn('[mcp_servers."odd key"]', out)

    def test_a_crlf_file_keeps_its_content_and_loses_the_line_ending_after_a_key_line(self) -> None:
        # toml_edit 0.22.27 `line_trailing` (parser/trivia.rs) does not keep the newline that ends a
        # key/value or header line and its printer writes "\n", so Rust turns CRLF into LF there too;
        # a comment or blank line keeps its own bytes.
        existing = 'model = "o3"\r\n# note\r\n\r\n[mcp_servers.u]\r\ncommand = "f"\r\n'
        out = mcp_config.render_merged(CODEX, sample(), existing)
        self.assertEqual(tomllib.loads(out)["model"], "o3")
        self.assertEqual(tomllib.loads(out)["mcp_servers"]["u"], {"command": "f"})
        self.assertIn("# note", out)
        self.assertNotIn('model = "o3"\r', out)
        self.assertEqual(mcp_config.render_merged(CODEX, sample(), out), out)


if __name__ == "__main__":
    unittest.main()
