"""OS tool policy and spawn (``os_tool/policy.py``, ``os_tool/exec.py``). Ported from
``crates/hub/src/os_tool/policy_tests.rs`` and the ``exec.rs`` tests, named per test. The spawn
tests run only ``echo``, ``sleep``, ``printf`` and ``false`` inside a temp dir.
"""

from __future__ import annotations

import tempfile
import time
import unittest

from src.agents.os_tool import exec as os_exec
from src.agents.os_tool.policy import ALLOW, DENY, NEEDS_APPROVAL, decide, program_basename
from src.shared.errors import JobError


def req(program: str, args: list[str], cwd: str, workspace: str | None) -> dict:
    return {"program": program, "args": args, "cwd": cwd, "workspace": workspace}


class PolicyTest(unittest.TestCase):
    def test_default_standard_allows_read_git_and_echo(self) -> None:
        # policy_tests.rs: default_standard_allows_read_git_and_echo
        self.assertEqual(decide(req("git", ["status"], "/abs/ws", "/abs/ws"), "standard"), (ALLOW, None))
        self.assertEqual(decide(req("echo", ["p5"], "/abs/ws/src", "/abs/ws"), "standard"), (ALLOW, None))

    def test_standard_requires_approval_for_mutating_git(self) -> None:
        # policy_tests.rs: standard_requires_approval_for_mutating_git
        self.assertEqual(decide(req("git", ["commit", "-m", "x"], "/abs/ws", "/abs/ws"), "standard")[0], NEEDS_APPROVAL)
        self.assertEqual(decide(req("git", ["branch", "-d", "old"], "/abs/ws", "/abs/ws"), "standard")[0], NEEDS_APPROVAL)
        # The subcommand is the first argument that is not a flag, so "-C x log" reads as "x".
        self.assertEqual(decide(req("git", ["-C", "x", "log"], "/abs/ws", "/abs/ws"), "standard")[0], NEEDS_APPROVAL)
        self.assertEqual(decide(req("git", ["--no-pager", "log"], "/abs/ws", "/abs/ws"), "standard"), (ALLOW, None))

    def test_shells_and_sudo_are_always_denied(self) -> None:
        # policy_tests.rs: shells_and_sudo_are_always_denied
        for program in ("bash", "sh", "sudo", "powershell", "/bin/BASH", "C:\\Windows\\cmd.exe"):
            with self.subTest(program=program):
                self.assertEqual(decide(req(program, ["-c", "echo hi"], "/abs/ws", "/abs/ws"), "permissive")[0], DENY)

    def test_never_treats_args_as_a_shell_string(self) -> None:
        # policy_tests.rs: never_treats_args_as_a_shell_string
        self.assertEqual(decide(req("echo", ["; rm -rf /", "$(whoami)"], "/abs/ws", "/abs/ws"), "standard"), (ALLOW, None))

    def test_standard_rejects_relative_cwd_and_missing_workspace(self) -> None:
        # policy_tests.rs: standard_rejects_relative_cwd_and_missing_workspace
        self.assertEqual(decide(req("echo", ["x"], "rel", "/abs/ws"), "standard"), (DENY, "cwd must be an absolute path"))
        self.assertEqual(decide(req("echo", ["x"], "/abs/ws", None), "standard"),
                         (DENY, "sandbox requires an absolute workspace"))
        self.assertEqual(decide(req("echo", ["x"], "/other", "/abs/ws"), "standard"),
                         (DENY, "cwd must be inside the workspace"))

    def test_prefix_workspace_does_not_match_sibling(self) -> None:
        # policy_tests.rs: prefix_workspace_does_not_match_sibling
        self.assertEqual(decide(req("echo", ["x"], "/abs/workspace2", "/abs/workspace"), "standard")[0], DENY)
        self.assertEqual(decide(req("echo", ["x"], "/abs//workspace/./src", "/abs/workspace/"), "standard"), (ALLOW, None))

    def test_strict_auto_allows_only_the_tiny_list(self) -> None:
        # policy_tests.rs: strict_auto_allows_only_the_tiny_list
        self.assertEqual(decide(req("pwd", [], "/abs/ws", "/abs/ws"), "strict"), (ALLOW, None))
        self.assertEqual(decide(req("echo", ["x"], "/abs/ws", "/abs/ws"), "strict"),
                         (NEEDS_APPROVAL, "strict sandbox requires approval to run `echo`"))

    def test_permissive_allows_absolute_program_but_not_relative_path(self) -> None:
        # policy_tests.rs: permissive_allows_absolute_program_but_not_relative_path
        self.assertEqual(decide(req("/usr/bin/echo", ["x"], "/tmp", None), "permissive"), (ALLOW, None))
        self.assertEqual(decide(req("./echo", ["x"], "/tmp", None), "permissive"),
                         (DENY, "program must be a PATH name or an absolute path"))

    def test_empty_or_flag_program_is_denied(self) -> None:
        # policy_tests.rs: empty_or_flag_program_is_denied
        self.assertEqual(decide(req("", [], "/abs/ws", "/abs/ws"), "standard"), (DENY, "program must not be empty"))
        self.assertEqual(decide(req("-c", ["echo"], "/abs/ws", "/abs/ws"), "standard"),
                         (DENY, "program must be an executable name, not a flag"))

    def test_find_and_unlisted_tools(self) -> None:
        self.assertEqual(decide(req("find", [".", "-exec", "rm"], "/w", "/w"), "standard"),
                         (NEEDS_APPROVAL, "find -delete/-exec requires approval"))
        self.assertEqual(decide(req("find", ["."], "/w", "/w"), "standard"),
                         (NEEDS_APPROVAL, "`find` is not on the standard auto-allow list"))
        self.assertEqual(program_basename(" /usr/bin/ls "), "ls")


class ExecTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-os-tool-exec-")
        self.addCleanup(tmp.cleanup)
        self.cwd = tmp.name

    def run_tool(self, program: str, args: list[str], timeout: float = 5.0) -> dict:
        return os_exec.run(req(program, args, self.cwd, self.cwd), timeout)

    def test_echo_keeps_metacharacters_as_data(self) -> None:
        # exec.rs: echo_keeps_metacharacters_as_data
        dangerous = "; rm -rf / && echo pwned $(whoami)"
        output = self.run_tool("echo", [dangerous])
        self.assertEqual(output["exit_code"], 0)
        self.assertIn(dangerous, output["stdout"])
        self.assertFalse(output["timed_out"])

    def test_timeout_kills_a_sleeping_child(self) -> None:
        # exec.rs: timeout_kills_a_sleeping_child
        started = time.monotonic()
        output = self.run_tool("sleep", ["30"], timeout=0.25)
        self.assertTrue(output["timed_out"])
        self.assertEqual((output["exit_code"], output["stdout"], output["stderr"]), (None, "", "timed out"))
        self.assertLess(time.monotonic() - started, 5)

    def test_preview_exit_code_and_bad_utf8(self) -> None:
        long = self.run_tool("printf", ["%03000d", "0"])
        self.assertEqual((len(long["stdout"]), long["stdout"][-1]), (2049, "…"))
        self.assertEqual(self.run_tool("false", [])["exit_code"], 1)
        self.assertEqual(self.run_tool("printf", ["\\377"])["stdout"], "")

    def test_spawn_failure_is_rusts_text(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.run_tool("definitely-not-a-ca-test-program", [])
        self.assertEqual(str(caught.exception),
                         "failed to spawn `definitely-not-a-ca-test-program`: No such file or directory (os error 2)")


if __name__ == "__main__":
    unittest.main()
