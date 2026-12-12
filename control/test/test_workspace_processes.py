"""Agent CLI process discovery (``workspace/processes.py``) on recorded process rows and a fake
``/proc`` tree; the real process table is never read. Ported from the
``core/process_detector.rs`` and ``crates/hub/src/proc.rs`` tests, named per test.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.routes import workspace as workspace_routes
from src.agents.workspace import processes
from src.shared.errors import JobError
from src.shared.request import Request

# Rows as `ps -eo pid=,args=` printed them on a developer machine (paths shortened).
RECORDED = [
    (4242, "/usr/local/bin/claude --continue"),
    (77, "codex --dangerously-bypass-approvals-and-sandbox"),
    (4242, "/usr/local/bin/claude --continue"),
    (900, "/usr/lib/claude-desktop/resources/co-work-linux-helper --socket /run/user/1000/claude.sock"),
    (12, "node /opt/gemini/worker.js"),
    (13, "C:\\Tools\\GROK.EXE --x"),
    (14, "/home/u/.local/bin/Qwen-Code.exe -y"),
]


class ClassifyTest(unittest.TestCase):
    def test_classifies_agent_executables_only(self) -> None:
        # process_detector.rs: classifies_agent_executables_only
        c = processes.classify_command
        self.assertEqual(c("claude --continue"), ("Claude", "anthropic"))
        self.assertEqual(c("/usr/local/bin/codex --dangerously-bypass-approvals-and-sandbox"), ("Codex", "openai"))
        self.assertEqual(c("agy --dangerously-skip-permissions"), ("Gemini", "google"))
        self.assertEqual(c("grok"), ("Grok", "xai"))
        self.assertEqual(c("gemini --resume"), ("Gemini", "google"))
        self.assertEqual(c("/home/user/.opencode/bin/opencode run -m deepseek/deepseek-chat"), ("OpenCode", "opencode"))
        self.assertEqual(c("dsh --profile web --no-open --port 3080"), ("DeepSeek", "deepseek"))
        self.assertEqual(c("/usr/local/bin/dsh --profile headless review"), ("DeepSeek", "deepseek"))
        self.assertEqual(c("vibe -p review --trust --output text"), ("Mistral", "mistral"))
        self.assertEqual(c("qwen --session-id abc -y review"), ("Qwen", "alibaba"))

    def test_ignores_helpers_and_runtime_processes(self) -> None:
        # process_detector.rs: ignores_helpers_and_runtime_processes
        c = processes.classify_command
        self.assertIsNone(c("/usr/lib/claude-desktop/resources/co-work-linux-helper --socket /run/user/1000/claude.sock"))
        self.assertIsNone(c("/proc/self/exe --type=utility --utility-sub-type=node.mojom.NodeService"))
        self.assertIsNone(c("/home/user/.codex/packages/standalone/releases/0.147.0/bin/codex-code-mode"))
        self.assertIsNone(c("node /opt/gemini/worker.js"))
        self.assertIsNone(c("/usr/share/antigravity/antigravity"))
        self.assertIsNone(c("   "))

    def test_exe_suffix_and_ascii_case_fold(self) -> None:
        self.assertEqual(processes.classify_command("CLAUDE.exe.exe"), ("Claude", "anthropic"))
        self.assertEqual(processes.classify_command("/opt/x/Codex"), ("Codex", "openai"))


class ParseRowTest(unittest.TestCase):
    def test_parses_a_space_padded_ps_row(self) -> None:
        # proc.rs: parses_a_space_padded_ps_row
        self.assertEqual(processes.parse_process_row("  1234 /usr/local/bin/claude --continue"),
                         (1234, "/usr/local/bin/claude --continue"))

    def test_parses_a_tab_delimited_powershell_row(self) -> None:
        # proc.rs: parses_a_tab_delimited_powershell_row
        self.assertEqual(processes.parse_process_row("4321\tC:\\Program Files\\codex\\codex.exe --flag"),
                         (4321, "C:\\Program Files\\codex\\codex.exe --flag"))

    def test_drops_rows_with_no_command_text(self) -> None:
        # proc.rs: drops_rows_with_no_command_text
        self.assertIsNone(processes.parse_process_row("4\t"))
        self.assertIsNone(processes.parse_process_row("4"))

    def test_drops_rows_with_a_non_numeric_pid(self) -> None:
        # proc.rs: drops_rows_with_a_non_numeric_pid
        self.assertIsNone(processes.parse_process_row("PID   COMMAND"))
        self.assertIsNone(processes.parse_process_row(""))
        self.assertIsNone(processes.parse_process_row("4294967296 claude"))


class ProcTreeTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-fake-proc-")
        self.addCleanup(tmp.cleanup)
        self.proc = Path(tmp.name)

    def entry(self, name: str, cmdline: bytes | None) -> None:
        (self.proc / name).mkdir()
        if cmdline is not None:
            (self.proc / name / "cmdline").write_bytes(cmdline)

    def test_reads_cmdline_as_ps_prints_args(self) -> None:
        self.entry("501", b"/usr/bin/claude\0--continue\0")
        self.entry("2", b"")  # a kernel thread
        self.entry("88", b"node\0/opt/x.js\0")
        self.entry("self", b"python\0")
        self.entry("99", None)  # ended while the table was read
        self.entry("7", b"grok\0caf\xc3\xa9\0\xff\0")
        rows = sorted(processes.proc_process_lines(self.proc))
        self.assertEqual(rows, [(7, "grok café \ufffd"), (88, "node /opt/x.js"),
                                (501, "/usr/bin/claude --continue")])

    def test_detects_from_a_fake_proc_tree(self) -> None:
        self.entry("501", b"/usr/bin/claude\0--continue\0")
        self.entry("88", b"node\0/opt/gemini/worker.js\0")
        self.entry("31", b"codex\0")
        found = processes.detect_agent_processes(lambda: processes.proc_process_lines(self.proc))
        self.assertEqual([(p["pid"], p["agent"]) for p in found], [(31, "Codex"), (501, "Claude")])

    def test_unreadable_table_is_rusts_error(self) -> None:
        with self.assertRaises(JobError) as caught:
            processes.proc_process_lines(self.proc / "missing")
        self.assertEqual(str(caught.exception), "failed to inspect local processes: No such file or directory (os error 2)")


class DetectTest(unittest.TestCase):
    def test_recorded_rows_are_sorted_deduplicated_and_shaped(self) -> None:
        found = processes.detect_agent_processes(lambda: list(RECORDED))
        self.assertEqual(found, [
            # On Unix "\\" is not a separator and ".EXE" is not ".exe": pid 13 is not an agent.
            {"pid": 14, "agent": "Qwen", "provider": "alibaba", "model": "external-process",
             "command": "/home/u/.local/bin/Qwen-Code.exe -y"},
            {"pid": 77, "agent": "Codex", "provider": "openai", "model": "external-process",
             "command": "codex --dangerously-bypass-approvals-and-sandbox"},
            {"pid": 4242, "agent": "Claude", "provider": "anthropic", "model": "external-process",
             "command": "/usr/local/bin/claude --continue"},
        ])

    def test_route_reads_the_injected_source(self) -> None:
        with mock.patch.object(workspace_routes, "PROCESS_SOURCE", lambda: [(5, "vibe -p x")]):
            found = workspace_routes.detect_agent_processes(Request(args=(), query={}))
        self.assertEqual([(p["pid"], p["agent"], p["provider"]) for p in found], [(5, "Mistral", "mistral")])


if __name__ == "__main__":
    unittest.main()
