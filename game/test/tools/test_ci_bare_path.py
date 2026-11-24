"""The bare runner must keep ninja when it is not in the system directories.

`ci_bare.sh` replaces PATH with a directory of links. Ninja from a venv or the
uv cache is on the incoming PATH and absent from /usr/bin, so the link has to
happen before that replacement.
"""

from pathlib import Path
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "game" / "tools" / "ci" / "ci_bare.sh"
SYSTEM_TOOLS = ("python3", "cmake", "g++", "git", "bash", "ctest")


def _link_system_tools(directory: Path) -> None:
    for name in SYSTEM_TOOLS:
        source = shutil.which(name)
        if source is None:
            raise unittest.SkipTest(f"missing {name}")
        os.symlink(source, directory / name)


def _run_setup(path: str, system_dirs: Path, log: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = path
    env["RP_CI_BARE_SYSTEM_DIRS"] = str(system_dirs)
    env["RP_CI_BARE_SETUP_ONLY"] = "1"
    env["RP_CI_BARE_LOG"] = str(log)
    return subprocess.run(
        ["bash", str(SCRIPT)],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def _cleanup(proc: subprocess.CompletedProcess[str]) -> None:
    text = proc.stdout + proc.stderr
    for match in re.finditer(r"^tree: (\S+)", text, re.MULTILINE):
        tree = Path(match.group(1))
        if tree.is_dir() and tree.name.startswith("rp-ci-bare-"):
            shutil.rmtree(tree, ignore_errors=True)


class BarePathNinjaTest(unittest.TestCase):
    def test_ninja_on_incoming_path_is_linked_before_path_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            system_dirs = root / "system"
            incoming = root / "incoming"
            system_dirs.mkdir()
            incoming.mkdir()
            _link_system_tools(system_dirs)
            ninja = incoming / "ninja"
            ninja.write_text("#!/bin/sh\nprintf 'fixture\\n'\n", encoding="utf-8")
            ninja.chmod(ninja.stat().st_mode | stat.S_IEXEC)
            log = root / "bare.log"
            path = f"{incoming}{os.pathsep}{os.environ.get('PATH', '')}"
            proc = _run_setup(path, system_dirs, log)
            try:
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertNotIn("missing a tool the runner provides: ninja", proc.stdout)
                match = re.search(r"^bare ninja: (\S+)", proc.stdout, re.MULTILINE)
                self.assertIsNotNone(match, proc.stdout)
                linked = Path(match.group(1))
                self.assertTrue(linked.is_symlink(), linked)
                self.assertEqual(linked.resolve(), ninja.resolve())
                self.assertNotIn("just", proc.stdout.split("bare PATH:")[-1].split("log:")[0])
            finally:
                _cleanup(proc)

    def test_system_dir_ninja_is_not_replaced_by_the_incoming_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            system_dirs = root / "system"
            incoming = root / "incoming"
            system_dirs.mkdir()
            incoming.mkdir()
            _link_system_tools(system_dirs)
            system_ninja = system_dirs / "ninja"
            system_ninja.write_text("#!/bin/sh\nprintf 'system\\n'\n", encoding="utf-8")
            system_ninja.chmod(system_ninja.stat().st_mode | stat.S_IEXEC)
            incoming_ninja = incoming / "ninja"
            incoming_ninja.write_text("#!/bin/sh\nprintf 'incoming\\n'\n", encoding="utf-8")
            incoming_ninja.chmod(incoming_ninja.stat().st_mode | stat.S_IEXEC)
            log = root / "bare.log"
            path = f"{incoming}{os.pathsep}{os.environ.get('PATH', '')}"
            proc = _run_setup(path, system_dirs, log)
            try:
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                match = re.search(r"^bare ninja: (\S+)", proc.stdout, re.MULTILINE)
                self.assertIsNotNone(match, proc.stdout)
                linked = Path(match.group(1))
                self.assertEqual(linked.resolve(), system_ninja.resolve())
            finally:
                _cleanup(proc)


if __name__ == "__main__":
    unittest.main()
