"""Unit tests of the Python ``ca`` (lane P13), ported from the Rust CLI's own tests.

Each test names its Rust source. Every run uses a temp ``CA_HOME`` and ``HOME``; nothing here
starts a real agent CLI, bot or network call (``echo``, ``seq`` and a fake script on a temp PATH
are the only programs spawned).
"""

from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import workers

from src.agents.cli import clap, spec
from src.agents.cli.agent import guess_image_mime, namespaced_id
from src.agents.cli.command import harness, schedule as schedule_cmd, tui_command
from src.agents.cli.errors import CliError
from src.agents.cli.helpers import tagged_dispatch_workspace
from src.agents.cli.main import main
from src.agents.cli import preflight
from src.agents.store import open_hub
from src.agents.store.team import set_team_member


class CliSandbox(unittest.TestCase):
    """A temp ``CA_HOME`` and ``HOME``; ``self.ca(...)`` runs ``ca`` in-process."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-cli-test-")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(workers.stop_all)
        self.root = Path(tmp.name)
        self.hub_home = self.root / "hub"
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home),
                    "CA_HOME": str(self.hub_home), "CA_SECRET_BACKEND": "file"}
        patcher = mock.patch.dict(os.environ, self.env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ca(self, *argv: str, stdin: str = "", env: dict | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), stdin=io.StringIO(stdin), stdout=out, stderr=err,
                    env=self.env if env is None else env, cwd=self.home)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *argv: str) -> str:
        code, out, err = self.ca(*argv)
        self.assertEqual(code, 0, err)
        return out


def parse(*argv: str) -> clap.Matches:
    return clap.parse(spec.build(), list(argv), env={})


def leaf(matches: clap.Matches) -> tuple[str, clap.Matches]:
    path = []
    while matches.subcommand is not None:
        name, matches = matches.subcommand
        path.append(name)
    return " ".join(path), matches


class ParserTests(unittest.TestCase):
    def test_enable_accepts_on_false(self) -> None:
        """command/guardrail.rs ``enable_accepts_on_false``."""
        name, m = leaf(parse("guardrail", "enable", "rule-1", "--on", "false"))
        self.assertEqual((name, m.get("id"), m.get("on")), ("guardrail enable", "rule-1", False))

    def test_enable_defaults_to_true(self) -> None:
        """command/guardrail.rs ``enable_defaults_to_true``."""
        self.assertIs(leaf(parse("guardrail", "enable", "rule-1"))[1].get("on"), True)

    def test_clap_keeps_hyphen_args_as_data(self) -> None:
        """command/tool.rs ``clap_keeps_hyphen_args_as_data``."""
        name, m = leaf(parse("tool", "run", "echo", "-n", "p5-ok"))
        self.assertEqual((m.get("program"), m.get("args")), ("echo", ["-n", "p5-ok"]))

    def test_clap_wires_create_and_tick(self) -> None:
        """command/schedule_tests.rs ``clap_wires_create_and_tick``."""
        _, m = leaf(parse("schedule", "create", "--name", "nightly", "--instruction", "sweep", "--target", "team",
                          "--workspace", "/tmp", "--fire-at", "2026-01-01T00:00:00Z", "--max-attempts", "5"))
        self.assertEqual((m.get("name"), m.get("max_attempts")), ("nightly", 5))
        _, m = leaf(parse("schedule", "tick", "--now", "2026-01-01T00:00:00Z"))
        self.assertEqual(m.get("now"), "2026-01-01T00:00:00Z")

    def test_home_comes_from_the_ca_home_env(self) -> None:
        """app/mod.rs: ``--home`` reads ``CA_HOME`` when the flag is absent; the flag wins."""
        tree = spec.build()
        self.assertEqual(clap.parse(tree, ["init"], env={"CA_HOME": "/env/home"}).get("home"), "/env/home")
        self.assertEqual(clap.parse(tree, ["--home", "/flag", "init"], env={"CA_HOME": "/env"}).get("home"), "/flag")
        self.assertIsNone(clap.parse(tree, ["init"], env={}).get("home"))

    def test_memory_tags_split_on_commas(self) -> None:
        """app/commands.rs: ``--tags`` is ``value_delimiter = ','`` (RP agents rely on it)."""
        _, m = leaf(parse("memory", "write", "--tags", "a,b", "--tags", "c", "body"))
        self.assertEqual(m.get("tags"), ["a", "b", "c"])


class BareParentTests(unittest.TestCase):
    """clap derive: a required subcommand sets ``arg_required_else_help``. Checked against the Rust ``ca``
    (clap 4.6.6) by hand; no golden fixture records these."""

    def run_ca(self, *argv: str, env: dict) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), stdout=out, stderr=err, env=env)
        return code, out.getvalue(), err.getvalue()

    def test_every_parent_without_a_subcommand_prints_its_help_to_stderr(self) -> None:
        env = {"CA_HOME": "/nonexistent-ca-home"}
        parents = [c.name for c in spec.build().subcommands if c.subcommands]
        self.assertEqual(len(parents), 17)
        for name in parents:
            with self.subTest(parent=name):
                code, out, err = self.run_ca(name, env=env)
                help_code, help_out, _ = self.run_ca(name, "-h", env=env)
                self.assertEqual((code, out), (2, ""))
                self.assertEqual(help_code, 0)
                self.assertEqual(err, help_out)
                self.assertIn(f"Usage: ca {name} <COMMAND>", err)

    def test_bare_ca_prints_help_unless_ca_home_gives_it_an_argument(self) -> None:
        code, out, err = self.run_ca(env={})
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, self.run_ca("-h", env={})[1])
        # An env value counts as given (ValueSource::EnvVariable), so clap reports the missing subcommand.
        code, out, err = self.run_ca(env={"CA_HOME": "/x"})
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("error: 'ca' requires a subcommand but one was not provided\n"), err)

    def test_subcommand_name_after_double_dash(self) -> None:
        """``Error::unnecessary_double_dash``; other words after ``--`` keep their usual errors."""
        env = {"CA_HOME": "/x"}
        self.assertEqual(self.run_ca("memory", "--", "write", "x", env=env), (2, "", (
            "error: unexpected argument 'write' found\n\n"
            "  tip: subcommand 'write' exists; to use it, remove the '--' before it\n\n"
            "Usage: ca memory <COMMAND>\n\nFor more information, try '--help'.\n")))
        self.assertEqual(self.run_ca("memory", "--", "help", env=env)[2].splitlines()[2],
                         "  tip: subcommand 'help' exists; to use it, remove the '--' before it")
        self.assertEqual(self.run_ca("memory", "--", "writ", env=env), (2, "", (
            "error: unrecognized subcommand 'writ'\n\n  tip: a similar subcommand exists: 'write'\n\n"
            "Usage: ca memory <COMMAND>\n\nFor more information, try '--help'.\n")))
        self.assertEqual(self.run_ca("memory", "--", "nosuch", env=env)[2],
                         "error: unrecognized subcommand 'nosuch'\n\nUsage: ca memory <COMMAND>\n\n"
                         "For more information, try '--help'.\n")


class HelperTests(unittest.TestCase):
    def test_team_prefixes_bare_ids_only(self) -> None:
        """agent/mod.rs ``team_prefixes_bare_ids_only``."""
        self.assertEqual(namespaced_id("claude", None), "claude")
        self.assertEqual(namespaced_id("claude", "cross"), "cross/claude")
        self.assertEqual(namespaced_id("cross/claude", "cross"), "cross/claude")
        with self.assertRaises(CliError):
            namespaced_id("ggwall/claude", "cross")
        with self.assertRaises(CliError):
            namespaced_id("claude", "a/b")

    def test_tagged_dispatch_is_opt_in_and_requires_an_absolute_workspace(self) -> None:
        """harness/mod.rs ``tagged_dispatch_is_opt_in_and_requires_an_absolute_workspace``."""
        self.assertIsNone(tagged_dispatch_workspace(False, None))
        with self.assertRaises(CliError):
            tagged_dispatch_workspace(True, None)
        with self.assertRaises(CliError):
            tagged_dispatch_workspace(True, "relative/workspace")
        self.assertEqual(tagged_dispatch_workspace(True, "/tmp/c12-cli-dispatch"), "/tmp/c12-cli-dispatch")

    def test_guess_image_mime(self) -> None:
        """agent/mod.rs ``guess_image_mime``: by extension, case folded."""
        self.assertEqual(guess_image_mime("/a/b.PNG"), "image/png")
        self.assertEqual(guess_image_mime("x.jpeg"), "image/jpeg")
        self.assertEqual(guess_image_mime("x.bin"), "application/octet-stream")
        self.assertEqual(guess_image_mime(".png"), "application/octet-stream")


class HarnessCaptureTests(CliSandbox):
    def test_unknown_harness_id_is_rejected(self) -> None:
        """harness/mod.rs ``unknown_harness_id_is_rejected``."""
        with open_hub(self.hub_home) as hub, self.assertRaises(CliError):
            harness.capture_harness_session(hub, "not-a-harness", Path("/tmp/x"), None, None, self.env)

    def test_grok_capture_extracts_assistant_text_and_dedups(self) -> None:
        """harness/mod.rs ``grok_capture_extracts_assistant_text_and_dedups``."""
        sessions_root = self.root / "grok"
        workspace = Path("/tmp/cli-c12-grok")
        directory = sessions_root / harness.grok_encode_workspace(workspace) / "sess-1"
        directory.mkdir(parents=True)
        (directory / "chat_history.jsonl").write_text(
            '{"type":"reasoning","content":"thinking"}\n{"type":"assistant","content":"cli capture works"}\n')
        path = harness.grok_transcript_path(sessions_root, workspace, None)
        texts = harness.grok_assistant_texts(path)
        self.assertEqual(texts, ["cli capture works"])
        from src.agents.harness.capture.record import record_harness_capture
        with open_hub(self.hub_home) as hub:
            self.assertIsNotNone(record_harness_capture(hub, "grok", "grok", "hub-1", texts[0], None))
            self.assertIsNone(record_harness_capture(hub, "grok", "grok", "hub-1", texts[0], None))

    def test_claude_capture_skips_thinking_and_tool_use_blocks(self) -> None:
        """harness/mod.rs ``claude_capture_skips_thinking_and_tool_use_blocks``."""
        workspace = Path("/fake/workspace")
        directory = self.root / harness.claude_encode_workspace(workspace)
        directory.mkdir(parents=True)
        (directory / "s1.jsonl").write_text(
            '{"type":"assistant","message":{"role":"assistant","content":[{"type":"thinking","thinking":"x"}]}}\n'
            '{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"cli claude capture"}]}}\n')
        path = harness.claude_transcript_path(self.root, workspace, None)
        self.assertEqual(harness.claude_assistant_texts(path), ["cli claude capture"])

    def test_codex_capture_matches_by_workspace_and_disk_session(self) -> None:
        """harness/mod.rs ``codex_capture_matches_by_workspace_and_disk_session``."""
        day = self.root / "codex" / "2026" / "08" / "13"
        day.mkdir(parents=True)
        workspace = Path("/tmp/cli-c12-codex")
        (day / "rollout.jsonl").write_text(
            json.dumps({"type": "session_meta", "payload": {"cwd": str(workspace), "session_id": "disk-a"}}) + "\n"
            + json.dumps({"type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [
                {"type": "output_text", "text": "cli codex capture"}]}}) + "\n")
        path = harness.codex_transcript_path(self.root / "codex", workspace, "disk-a")
        self.assertEqual(harness.codex_assistant_texts(path), ["cli codex capture"])
        self.assertIsNone(harness.codex_transcript_path(self.root / "codex", workspace, "disk-b"))

    def test_gemini_capture_extracts_model_responses_only(self) -> None:
        """harness/mod.rs ``gemini_capture_extracts_model_responses_only``."""
        logs = self.root / "brain" / "conv-1" / ".system_generated" / "logs"
        logs.mkdir(parents=True)
        (logs / "transcript.jsonl").write_text(
            '{"source":"USER_EXPLICIT","content":"hi"}\n'
            '{"source":"MODEL","type":"PLANNER_RESPONSE","content":"cli gemini capture"}\n')
        path = harness.gemini_transcript_path(self.root / "brain", None)
        self.assertEqual(harness.gemini_assistant_texts(path), ["cli gemini capture"])


class PreflightTests(CliSandbox):
    def test_missing_hub_does_not_create_files(self) -> None:
        """preflight.rs ``missing_hub_does_not_create_files``."""
        home = self.root / "hub-home"
        report = preflight.inspect(home, None, None, self.home)
        self.assertFalse(report["hub_present"])
        self.assertFalse(home.exists())

    def test_relative_workspace_is_rejected(self) -> None:
        """preflight.rs ``relative_workspace_is_rejected``."""
        with self.assertRaisesRegex(CliError, "absolute"):
            preflight.inspect(self.root, "relative", None, self.home)

    def test_existing_hub_is_read_without_new_sidecars(self) -> None:
        """preflight.rs ``existing_hub_is_read_without_new_sidecars``."""
        with open_hub(self.hub_home) as hub:
            set_team_member(hub, "grok", True)
            hub.conn.commit()
        from src.agents.cli.helpers import audit_file_hash
        db = self.hub_home / "hub.db"
        before = audit_file_hash(db)
        report = preflight.inspect(self.hub_home, str(self.hub_home), None, self.home)
        self.assertTrue(report["hub_present"])
        self.assertTrue(any(t in ("grok", "human") for t in report["team"]))
        self.assertEqual(audit_file_hash(db), before)

    def test_unknown_session_is_an_error(self) -> None:
        """preflight.rs ``unknown_session_is_an_error``."""
        open_hub(self.hub_home).close()
        with self.assertRaisesRegex(CliError, "no-such-session"):
            preflight.inspect(self.hub_home, None, "no-such-session", self.home)

    def test_hashes_agent_fallback_files_when_present(self) -> None:
        """preflight.rs ``hashes_agent_fallback_files_when_present``."""
        bus = self.root / ".agent" / "cache" / "AGENT_BUS.md"
        bus.parent.mkdir(parents=True)
        bus.write_text("coordination snapshot\n")
        report = preflight.inspect(self.root, str(self.root), None, self.home)
        self.assertTrue(any(r["path"].endswith("AGENT_BUS.md") and r["sha256"] for r in report["fallback_hashes"]))
        self.assertEqual(bus.read_text(), "coordination snapshot\n")

    def test_render_markdown_surfaces_harness_pid_alive_and_writer_lease(self) -> None:
        """preflight.rs ``render_markdown_surfaces_harness_pid_alive_and_writer_lease``."""
        report = {
            "generated_at": "2026-09-08T00:00:00Z", "hub_home": "/tmp/hub", "hub_present": True,
            "workspace": "/tmp/ws", "session": None, "team": ["gemini"],
            "harness_sessions": [{
                "harness": "cursor", "workspace": "/tmp/ws", "disk_session_id": "thread-1", "mode": "managed",
                "state": "busy", "leader_socket": None, "socket_present": None, "managed_pid": 4242,
                "pid_alive": True, "writer_owner": "agent-1", "writer_acquired_at": "2026-09-08T12:00:00Z"}],
            "fallback_hashes": [], "notes": [],
        }
        md = preflight.render_markdown(report)
        self.assertIn("pid=4242 alive=true", md)
        self.assertIn("writer=`agent-1` acquired=`2026-09-08T12:00:00Z`", md)


class ToolTests(CliSandbox):
    def test_run_echo_is_audited(self) -> None:
        """command/tool.rs ``run_echo_is_audited`` (through ``ca tool run``)."""
        code, out, err = self.ca("tool", "run", "--cwd", str(self.root), "echo", "cli-p5")
        self.assertEqual(code, 0, err)
        result = json.loads(out)
        self.assertEqual(result["status"], "ran")
        self.assertIn("cli-p5", result["stdout"])

    def test_missing_cwd_names_the_cause(self) -> None:
        """command/tool.rs ``abs_dir``: the io error is the anyhow cause."""
        code, _, err = self.ca("tool", "run", "--cwd", str(self.root / "nope"), "echo", "x")
        self.assertEqual(code, 1)
        self.assertEqual(err, f"Error: directory not found: {self.root / 'nope'}\n\n"
                              "Caused by:\n    No such file or directory (os error 2)\n")


WS = "/tmp/ca-p13-schedule-ws"


class ScheduleTests(CliSandbox):
    """command/schedule_tests.rs, through the command's own functions and ``ca schedule``."""

    def create_args(self, **over: str) -> list[str]:
        args = {"--name": "n", "--instruction": "do the thing", "--target": "cursor", "--workspace": WS,
                "--fire-at": "2099-01-01T00:00:00Z", "--max-attempts": "3"}
        args.update(over)
        return ["schedule", "create", *[x for kv in args.items() for x in kv if x is not None]]

    def test_parse_target_accepts_team_case_insensitive_and_agent_ids(self) -> None:
        self.assertEqual(schedule_cmd.parse_target("team"), {"kind": "team"})
        self.assertEqual(schedule_cmd.parse_target("TEAM"), {"kind": "team"})
        self.assertEqual(schedule_cmd.parse_target("cursor"), {"kind": "agent", "agent_id": "cursor"})
        with self.assertRaises(CliError):
            schedule_cmd.parse_target("   ")

    def test_parse_combinator_rejects_unknown_values(self) -> None:
        self.assertEqual(schedule_cmd.parse_combinator("all"), "all")
        self.assertEqual(schedule_cmd.parse_combinator("any"), "any")
        with self.assertRaises(CliError):
            schedule_cmd.parse_combinator("xor")

    def test_parse_gate_criteria_accepts_hub_shape_and_rejects_junk(self) -> None:
        from src.agents.cli.serde_errors import SerdeError, check_gate_criteria
        self.assertEqual(len(check_gate_criteria(
            '[{"kind":"max_lines_per_file","max_lines":100,"globs":["**/*.rs"]}]')), 1)
        for junk in ("not json", '[{"kind":"nope"}]', '{"kind":"command"}'):
            with self.assertRaises(SerdeError):
                check_gate_criteria(junk)

    def test_create_validates_inputs_before_touching_the_store(self) -> None:
        bad = [{"--name": ""}, {"--instruction": ""}, {"--target": ""}, {"--workspace": "relative/path"},
               {"--fire-at": "tomorrow"}, {"--deadline": "not-a-time"}, {"--repeat-interval-secs": "0"},
               {"--response-timeout-secs": "0"}, {"--credit-allowance=-1": None}, {"--credit-allowance": "NaN"},
               {"--max-attempts": "0"}, {"--created-by": ""}, {"--gate-combinator": "xor"}]
        for over in bad:
            code, _, err = self.ca(*self.create_args(**over))
            self.assertEqual(code, 1, (over, err))
        self.assertEqual(json.loads(self.ok("schedule", "list")), [])

    def test_create_get_list_cancel_round_trip(self) -> None:
        created = json.loads(self.ok(*self.create_args()))
        self.assertEqual((created["status"], created["created_by"]), ("scheduled", "human"))
        self.assertEqual(json.loads(self.ok("schedule", "get", created["id"]))["id"], created["id"])
        self.assertEqual(self.ca("schedule", "get", "missing")[0], 1)
        self.assertEqual(len(json.loads(self.ok("schedule", "list"))), 1)
        self.assertEqual(len(json.loads(self.ok("schedule", "list", "--status", "scheduled"))), 1)
        self.assertEqual(self.ca("schedule", "list", "--status", "bogus")[0], 1)
        self.assertEqual(json.loads(self.ok("schedule", "cancel", created["id"]))["status"], "cancelled")
        self.assertEqual(len(json.loads(self.ok("schedule", "list", "--status", "cancelled"))), 1)
        self.assertEqual(json.loads(self.ok("schedule", "list", "--status", "scheduled")), [])
        self.assertEqual(json.loads(self.ok("schedule", "cancel", created["id"]))["status"], "cancelled")

    def test_create_keeps_stop_on_quota_exhausted_flag(self) -> None:
        code, out, err = self.ca(*self.create_args(), "--stop-on-quota-exhausted")
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["budget"]["stop_on_quota_exhausted"])
        self.assertEqual(err, schedule_cmd.QUOTA_NOTE_CREATE + "\n")
        _, _, tick_err = self.ca("schedule", "tick", "--now", "2026-01-01T00:00:00Z")
        self.assertIn(schedule_cmd.QUOTA_NOTE_TICK, tick_err)
        self.ok("schedule", "cancel", json.loads(out)["id"])
        self.assertNotIn(schedule_cmd.QUOTA_NOTE_TICK, self.ca("schedule", "tick", "--now", "2026-01-01T00:00:00Z")[2])

    def test_tick_dispatches_due_one_shot_and_summary_is_the_cli_result(self) -> None:
        created = json.loads(self.ok(*self.create_args(**{"--fire-at": "2020-01-01T00:00:00Z"})))
        summary = json.loads(self.ok("schedule", "tick", "--now", "2020-01-01T00:00:01Z"))
        self.assertEqual(len(summary["outcomes"]), 1)
        self.assertEqual((summary["outcomes"][0]["id"], summary["outcomes"][0]["action"]),
                         (created["id"], "completed"))
        fetched = json.loads(self.ok("schedule", "get", created["id"]))
        self.assertEqual((fetched["status"], fetched["attempts"]), ("completed", 1))

    def test_tick_is_empty_when_nothing_is_due(self) -> None:
        self.ok(*self.create_args())
        self.assertEqual(json.loads(self.ok("schedule", "tick", "--now", "2026-01-01T00:00:00Z"))["outcomes"], [])

    def test_tick_rejects_a_non_rfc3339_now(self) -> None:
        code, _, err = self.ca("schedule", "tick", "--now", "later")
        self.assertEqual(code, 1)
        self.assertEqual(err, 'Error: --now must be an RFC3339 timestamp, got "later"\n\n'
                              "Caused by:\n    premature end of input\n")

    def test_pending_proposal_count_is_zero_on_a_fresh_store(self) -> None:
        _, _, err = self.ca("schedule", "tick", "--now", "2026-01-01T00:00:00Z")
        self.assertNotIn("os_tool proposal", err)

    def test_invalid_handoff_options_do_not_persist_a_schedule(self) -> None:
        for extra in (["--handoff-metadata", '{"agent":"root"}'], ["--context-filter", "drop_all"],
                      ["--handoff-metadata", "not-json"]):
            self.assertEqual(self.ca(*self.create_args(), *extra)[0], 1, extra)
            self.assertEqual(json.loads(self.ok("schedule", "list")), [])
        created = json.loads(self.ok(*self.create_args(), "--handoff-metadata", '{"reason":"nightly","priority":1}',
                                     "--context-filter", "cap:2"))
        self.assertEqual(created["context_filter"], "cap:2")
        self.assertEqual(created["handoff_metadata"]["reason"], "nightly")


class MainTests(CliSandbox):
    def test_one_shot_task_restores_wiring_even_when_dispatch_fails(self) -> None:
        from src.agents.store import tasks, tasks_branch, schedule_gate

        with mock.patch.object(tasks_branch, "_gate_evaluator", None):
            def fail(hub, status):
                self.assertIs(tasks_branch._gate_evaluator, schedule_gate.evaluate_gate_subject)
                raise CliError("task lookup failed")

            with mock.patch.object(tasks, "list_tasks", fail):
                code, _, err = self.ca("task", "list")
            self.assertEqual(code, 1)
            self.assertIn("task lookup failed", err)
            self.assertIsNone(tasks_branch._gate_evaluator)

    def test_home_flag_and_blank_ca_home(self) -> None:
        """main.rs / helpers::default_home: ``--home`` wins; a blank ``CA_HOME`` is clap's empty-value error."""
        target = self.root / "explicit"
        self.assertEqual(self.ok("--home", str(target), "init"), f"initialized hub at {target}\n")
        code, _, err = self.ca("init", env={**self.env, "CA_HOME": ""})
        self.assertEqual(code, 2)
        self.assertIn("a value is required for '--home <HOME>' but none was supplied", err)

    def test_store_errors_print_like_anyhow(self) -> None:
        code, out, err = self.ca("memory", "delete", "00000000-0000-4000-8000-000000000000")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "Error: not found: 00000000-0000-4000-8000-000000000000\n")

    def test_memory_update_composes_get_and_update(self) -> None:
        """store/models/memories.rs ``patch_memory``: omitted fields kept, ``--title ''`` clears."""
        written = json.loads(self.ok("memory", "write", "--title", "T", "--tags", "a", "Body."))
        updated = json.loads(self.ok("memory", "update", written["id"], "--tags", " b , ,c"))
        self.assertEqual((updated["title"], updated["body"], updated["tags_json"]), ("T", "Body.", '["b","c"]'))
        cleared = json.loads(self.ok("memory", "update", written["id"], "--title", ""))
        self.assertEqual((cleared["title"], cleared["tags_json"]), (None, '["b","c"]'))

    def test_review_guardrail_and_bus_writes_reach_the_store(self) -> None:
        """Formerly the seam test: the writes now land in the store, and its checks speak."""
        code, _, err = self.ca("review", "finding", "--reviewer", "codex", "--severity", "major", "--origin",
                               "clarification")
        self.assertEqual((code, err), (1, 'Error: invalid argument: reviewer "codex" is not an enrolled roster agent\n'))
        added = json.loads(self.ok("guardrail", "add", "--name", "x", "--stage", "input", "--spec",
                                   '{"kind":"no_secrets"}'))
        self.assertNotIn("workspace", added)  # skip_serializing_if = "Option::is_none"
        self.assertEqual(json.loads(self.ok("journal", "list")), [])

    def test_shared_journal_round_trips_through_bus_entries(self) -> None:
        """Formerly the seam pick-up test: ``journal append --shared`` then ``journal list`` filters."""
        first = json.loads(self.ok("journal", "append", "--shared", "--agent", " muse ", "--issue", "#330",
                                   "claimed C15"))
        self.assertEqual((first["agent"], first["topic"], first["issue_ref"], first["task_id"]),
                         ("muse", "log", "#330", None))
        self.ok("journal", "append", "--shared", "--agent", "grok", "--topic", "task-board", "--task", "t-1", "second")
        listed = json.loads(self.ok("journal", "list"))
        self.assertEqual([e["body"] for e in listed], ["second", "claimed C15"])
        self.assertEqual([e["agent"] for e in json.loads(self.ok("journal", "list", "--task", "t-1"))], ["grok"])
        self.assertEqual(len(json.loads(self.ok("journal", "list", "--limit=-3"))), 1)  # max(1)
        code, _, err = self.ca("journal", "append", "--shared", "--agent", "muse", "   ")
        self.assertEqual((code, err), (1, "Error: invalid argument: bus entry body must not be empty\n"))

    def test_guardrail_and_review_store_writes_through_the_cli(self) -> None:
        """Formerly the seam fake test: add, toggle and remove a rule; record and correct a finding."""
        out = self.ok("guardrail", "add", "--name", "No push", "--stage", " INPUT ", "--spec",
                      '{"kind":"deny_phrases","phrases":["force push"]}')
        rule = json.loads(out)
        self.assertEqual((rule["name"], rule["stage"], rule["mode"], rule["spec"]),
                         ("No push", "input", "blocking",
                          {"kind": "deny_phrases", "phrases": ["force push"], "case_insensitive": False}))
        self.assertFalse(json.loads(self.ok("guardrail", "enable", rule["id"], "--on", "false"))["enabled"])
        self.assertEqual(self.ok("guardrail", "remove", rule["id"]), f"removed {rule['id']}\n")
        code, _, err = self.ca("guardrail", "add", "--name", "x", "--stage", "input", "--spec",
                               '{"kind":"max_chars","max":0}')
        self.assertEqual((code, err), (1, "Error: invalid argument: max_chars needs max > 0\n"))

        self.ok("agent", "register", "codex", "--name", "Codex")
        finding = json.loads(self.ok("review", "finding", "--reviewer", "codex", "--severity", "major", "--origin",
                                     "clarification"))
        self.assertEqual(finding["operation"], "review.finding")
        again = json.loads(self.ok("review", "finding", "--reviewer", "codex", "--severity", "major", "--origin",
                                   "clarification"))
        self.assertEqual(again["id"], finding["id"])  # an identical retry is the same row
        corrected = json.loads(self.ok("review", "correct", "--finding-id", finding["id"], "--reason", "moved"))
        self.assertEqual(json.loads(corrected["process_json"])["original_reviewer"], "codex")

    def test_inbox_watch_streams_and_forwards(self) -> None:
        """io/mod.rs: a ready line, then each pending message acked, also written to --forward."""
        self.ok("msg", "send", "--from", "claude", "--to", "codex", "Inbox record.")
        sink = self.root / "forwarded.txt"
        script = self.root / "bin" / "fake-adapter"
        script.parent.mkdir()
        script.write_text(f"#!/bin/sh\ncat > {sink}\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        rounds = []

        def stop_after_one(_seconds: float) -> None:
            rounds.append(1)
            raise KeyboardInterrupt
        children = self._capture_children()
        with mock.patch("src.agents.cli.inbox._sleep", stop_after_one):
            code, out, err = self.ca("inbox", "watch", "--agent", "codex", "--interval-ms", "10", "--forward",
                                     str(script))
        self.assertEqual(code, 130, err)
        # The forwarder got every line on stdin, saw EOF and was reaped before the command returned.
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)
        self.assertTrue(children[0].stdin.closed)
        self.assertEqual(sink.read_text(), out)
        lines = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(lines[0], {"accept_gated": False, "agent": "codex", "interval_ms": 10, "type": "ready"})
        self.assertEqual((lines[1]["type"], lines[1]["message"]["status"]), ("message", "acked"))
        self.assertEqual(json.loads(self.ok("msg", "list", "--to", "codex"))[0]["status"], "acked")
        code, _, err = self.ca("inbox", "watch", "--agent", "codex", "--forward-arg", "x")
        self.assertEqual((code, err), (1, "Error: --forward-arg requires --forward\n"))
        self.assertEqual(self.ca("inbox", "watch", "--agent", "codex", "--interval-ms", "0")[2],
                         "Error: --interval-ms must be greater than zero\n")

    def test_msg_tag_dispatch_reads_settings_from_ca_home_not_home_flag(self) -> None:
        """command/msg.rs ``Tag --dispatch``: ``SettingsStore::open(hub::default_hub_home())`` (CA_HOME, not
        ``--home``), then ``inject_harness_with_store`` per accepted target, one JSON line each on stderr."""
        from src.agents.harness import inject
        from src.agents.settings.store import SettingsStore

        other = self.root / "other-hub"
        workspace = self.root / "ws"
        workspace.mkdir()
        opened, requests = [], []
        real_open = SettingsStore.open.__func__

        def spy_open(cls, path=None):
            opened.append(path)
            return real_open(cls, path)

        def fake_inject(hub, request):
            from src.agents.harness import bridges, deliver_managed

            self.assertIs(bridges.deliver_kimi_task, deliver_managed.deliver_kimi_task)
            requests.append((hub.data_dir, request))
            return {"injected": True}
        with mock.patch.object(SettingsStore, "open", classmethod(spy_open)), \
                mock.patch.object(inject, "inject_harness_with_store", fake_inject):
            code, out, err = self.ca("--home", str(other), "msg", "tag", "--from", "claude", "--to", "codex",
                                     "--wake", "--dispatch", "--workspace", str(workspace), "Wake up.")
        self.assertEqual(code, 0, err)
        # The send's own policy reads follow the hub (--home); the dispatch's selection read does not.
        self.assertEqual(opened[-1], self.hub_home / "settings.toml")
        self.assertNotIn(self.hub_home / "settings.toml", opened[:-1])
        self.assertEqual(os.environ["CA_HOME"], str(self.hub_home))  # restored after the command
        outcome = json.loads(out)[0]
        self.assertEqual(len(requests), 1)
        self.assertEqual(Path(requests[0][0]), other)
        self.assertEqual(requests[0][1]["harness"], "codex")
        self.assertEqual(requests[0][1]["message_id"], outcome["message_id"])
        self.assertEqual(json.loads(err), {"error": None, "message_id": outcome["message_id"],
                                           "result": {"injected": True}, "target": "codex",
                                           "type": "harness_dispatch"})

    def _capture_children(self) -> list:
        """Record every Popen the inbox watch starts; kill any still running at cleanup."""
        children: list = []
        real = subprocess.Popen

        def spy(*args, **kwargs):
            child = real(*args, **kwargs)
            children.append(child)
            return child

        def reap() -> None:
            for child in children:
                if child.poll() is None:
                    child.kill()
                    child.wait()
                if child.stdin is not None and not child.stdin.closed:
                    child.stdin.close()
        self.addCleanup(reap)
        patcher = mock.patch("src.agents.cli.inbox.subprocess.Popen", spy)
        patcher.start()
        self.addCleanup(patcher.stop)
        return children

    def test_inbox_watch_ends_a_forwarder_that_ignores_eof(self) -> None:
        """A forwarder still running after EOF is terminated, not left behind (Rust drops the pipe only)."""
        script = self.root / "bin" / "stubborn-adapter"
        script.parent.mkdir(exist_ok=True)
        script.write_text("#!/bin/sh\nexec sleep 30\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        children = self._capture_children()

        def stop(_seconds: float) -> None:
            raise KeyboardInterrupt
        with mock.patch("src.agents.cli.inbox._sleep", stop), \
                mock.patch("src.agents.cli.inbox.FORWARD_GRACE", 0.2):
            code, _out, err = self.ca("inbox", "watch", "--agent", "codex", "--forward", str(script))
        self.assertEqual(code, 130, err)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)

    def test_audit_watch_records_a_created_file(self) -> None:
        """command/mod.rs ``audit watch`` (polled here: the stdlib has no inotify)."""
        root = self.root / "watched"
        root.mkdir()
        polls = []

        def poll(_seconds: float) -> None:
            polls.append(1)
            if len(polls) == 1:
                (root / "new.txt").write_text("x")
            else:
                raise KeyboardInterrupt
        with mock.patch("src.agents.cli.command.core.time.sleep", poll):
            code, out, err = self.ca("audit", "watch", str(root))
        self.assertEqual(code, 130, err)
        first, second = out.splitlines()
        self.assertEqual(first, f"watching {root.resolve()} (Ctrl-C to stop)")
        self.assertTrue(second.endswith(" created new.txt"), second)
        event = json.loads(self.ok("audit", "pending"))[0]
        self.assertEqual((event["operation"], event["path"]), ("created", "new.txt"))


class TuiTests(CliSandbox):
    def test_tui_runs_the_rust_binary_with_the_same_flags(self) -> None:
        """command/tui_command.rs: the options become ``ca-tui`` flags (exec is faked).

        command/mod.rs opens the hub (``HubStore::open(&home)?``) before the Tui arm, so hub.db exists
        by the time the TUI starts, and CA_HOME is the caller's, not rewritten.
        """
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "ca-tui"
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o755)
        env = {**self.env, "PATH": str(bin_dir)}
        home = self.root / "h"
        calls = []

        def execv(path, argv):
            calls.append((path, argv, (home / "hub.db").is_file(), os.environ.get("CA_HOME")))
        with mock.patch.object(tui_command.os, "execv", execv):
            code, _, err = self.ca("--home", str(home), "tui", "--workspace", "/w",
                                   "--set-as-default-workspace-settings", env=env)
        self.assertEqual(code, 0, err)
        self.assertEqual(calls, [(str(fake), [str(fake), f"--home={home}", "--workspace=/w",
                                              "--set-as-default-workspace-settings"], True, str(self.hub_home))])

    def test_tui_passes_values_that_start_with_a_dash_in_the_form_the_binary_accepts(self) -> None:
        """crates/tui/src/options.rs refuses ``--session -abc`` (a value that looks like a flag) but
        takes ``--session=-abc``, as the old in-process clap parser did; Python must emit the latter."""
        argv = tui_command.tui_argv("-h", {"workspace": "-w", "session": "-abc"})
        self.assertEqual(argv, ["--home=-h", "--workspace=-w", "--session=-abc"])
        calls = []
        with mock.patch.object(tui_command.os, "execv", lambda path, argv: calls.append(argv)):
            code, _, err = self.ca("tui", "--session=-abc", env={**self.env, "CA_TUI_BIN": "/x/ca-tui"})
        self.assertEqual(code, 0, err)
        self.assertEqual(calls[0][0], "/x/ca-tui")
        self.assertIn("--session=-abc", calls[0])
        self.assertNotIn("-abc", calls[0])

    def test_tui_without_a_binary_says_how_to_point_at_one(self) -> None:
        code, _, err = self.ca("tui", env={**self.env, "PATH": str(self.root)})
        self.assertEqual(code, 1)
        self.assertEqual(err, "Error: the Rust TUI binary was not found: set CA_TUI_BIN or put ca-tui on PATH\n")
        self.assertTrue((self.hub_home / "hub.db").is_file())

    def test_tui_fails_on_an_unopenable_home_before_looking_for_the_binary(self) -> None:
        blocker = self.root / "a-file"
        blocker.write_text("not a directory")
        code, out, err = self.ca("--home", str(blocker / "hub"), "tui", env={**self.env, "PATH": str(self.root)})
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("Error: "), err)
        self.assertNotIn("TUI binary", err)


class EntryPointTests(CliSandbox):
    def test_module_entry_runs_ca(self) -> None:
        """``python3 -m src.agents.cli`` from control/ is the same program."""
        import subprocess
        import sys
        control = Path(__file__).resolve().parents[1]
        done = subprocess.run([sys.executable, "-m", "src.agents.cli", "init"], cwd=control, env=self.env,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, f"initialized hub at {self.hub_home}\n", ""))

    def test_project_script_points_at_main(self) -> None:
        import tomllib
        pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
        scripts = tomllib.loads(pyproject.read_text())["project"]["scripts"]
        self.assertEqual(scripts["ca"], "src.agents.cli.main:main")
        self.assertTrue(callable(main))


if __name__ == "__main__":
    unittest.main()
