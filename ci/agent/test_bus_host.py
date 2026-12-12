"""Public bus entry points share host data when the application is a submodule."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[2]


class BusHostTest(unittest.TestCase):
    def test_submodule_uses_host_main_log_and_host_worktree_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            main, host, caller = root / "main", root / "linked", root / "caller"
            caller.mkdir()
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("ROGUE_PLAY_", "GIT_")) and k != "PYTHONPATH"}

            def run(*args, cwd=caller, **overrides):
                result = subprocess.run(args, cwd=cwd, env={**env, **overrides}, timeout=15,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout

            def git(*args):
                run("git", "-c", "user.name=Test", "-c", "user.email=test@localhost",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args)

            # A real linked host worktree and a submodule gitdir pointer in its working tree.
            git("init", "-q", main)
            git("-C", main, "commit", "-q", "--allow-empty", "-m", "host")
            git("-C", main, "worktree", "add", "-q", host)
            app = host / "app"
            scripts = app / "ci" / "agent"
            scripts.mkdir(parents=True)
            for name in ("bus_cli", "bus_import", "bus_log", "bus_parse", "bus_roadmap", "sync_agent_config"):
                shutil.copy(APP / "ci" / "agent" / f"{name}.py", scripts)
            (app / "common").mkdir()
            for name in ("__init__", "paths"):
                shutil.copy(APP / "common" / f"{name}.py", app / "common")
            host_gitdir = Path(run("git", "-C", host, "rev-parse", "--absolute-git-dir").strip())
            module_gitdir = host_gitdir / "modules" / "app"
            module_gitdir.mkdir(parents=True)
            (app / ".git").write_text(f"gitdir: {module_gitdir}\n")

            log = main / ".agent" / "bus" / "events.jsonl"
            def post(task, *args, **overrides):
                return run(sys.executable, scripts / "bus_cli.py", "post", "--from", "tester",
                           "--type", "task", "--task", task, "--title", task, *args, **overrides)

            post("host")
            self.assertEqual(json.loads(log.read_text())["task"], "host")
            post("env", ROGUE_PLAY_BUS_LOG="env.jsonl")
            post("explicit", "--log", "explicit.jsonl", ROGUE_PLAY_BUS_LOG="env.jsonl")
            self.assertEqual(json.loads((caller / "explicit.jsonl").read_text())["task"], "explicit")
            self.assertEqual(json.loads((caller / "env.jsonl").read_text())["task"], "env")

            roadmap = host / "docs" / "moon" / "ROADMAP.md"
            roadmap.parent.mkdir(parents=True)
            roadmap.write_text("## 13. Task board\n\n<!-- bus-snapshot:start -->\n\n<!-- bus-snapshot:end -->\n")
            run(sys.executable, scripts / "bus_roadmap.py", "--write")
            self.assertIn("| host |", roadmap.read_text())
            self.assertFalse((main / "docs").exists())
            self.assertFalse((app / ".agent").exists())

            registry = host / ".agent" / "mcp" / "servers.json"
            registry.parent.mkdir(parents=True)
            registry.write_text('{"servers":{}}\n')
            run(sys.executable, scripts / "sync_agent_config.py")
            run(sys.executable, scripts / "sync_agent_config.py", "--check")
            self.assertTrue((host / ".mcp.json").is_file())
            self.assertFalse((app / ".mcp.json").exists())

            # This host has no copy of ci/agent. Its installed control server still serves the bus.
            code = ("from src.dashboard import bus; "
                    "assert bus.feed()['events'][0]['task'] == 'host'")
            run(sys.executable, "-c", code, cwd=APP / "control", ROGUE_PLAY_HOST_ROOT=str(host))
