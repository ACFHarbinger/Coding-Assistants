"""mcp/bin/coding-assistants-mcp knows the art and media servers beside the Rust bundle's tools.

The launcher runs against a fake ``uv`` on a temp PATH; no server starts.
"""

from __future__ import annotations

import os
import subprocess
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

MCP = Path(__file__).resolve().parents[2]
LAUNCHER = MCP / "bin" / "coding-assistants-mcp"
ART = ("colab", "comfyui", "inkscape", "media")


def _load():
    loader = SourceFileLoader("ca_mcp_launcher_art", str(LAUNCHER))
    spec = spec_from_loader("ca_mcp_launcher_art", loader)
    assert spec is not None
    module = module_from_spec(spec)
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


@pytest.fixture
def bin_dir(tmp_path):
    folder = tmp_path / "bin"
    folder.mkdir()
    return folder


def _fake_uv(folder: Path) -> None:
    uv = folder / "uv"
    uv.write_text('#!/bin/sh\npwd\nfor a in "$@"; do printf \'%s\\n\' "$a"; done\n', encoding="utf-8")
    uv.chmod(0o755)


def _run(folder: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(LAUNCHER), *args], capture_output=True, text=True,
                          env={"PATH": str(folder)}, cwd=cwd, timeout=30, check=False)


@pytest.mark.parametrize("name", ART)
def test_art_server_runs_through_uv_in_the_callers_directory(name, bin_dir, tmp_path):
    _fake_uv(bin_dir)
    work = tmp_path / "work"
    work.mkdir()
    done = _run(bin_dir, work, name, "--workspace", str(work))
    assert done.returncode == 0, done.stderr
    project = MCP / name
    assert done.stdout.splitlines() == [os.path.realpath(work), "run", "--project", str(project), "python",
                                        str(project / "src" / "server.py"), "--workspace", str(work)]


def test_every_launcher_tool_has_a_server_and_a_usage_line():
    module = _load()
    names = set(module.PORTED) | set(module.ART_SERVERS)
    assert set(ART) <= names
    assert not set(module.PORTED) & set(module.ART_SERVERS)
    for name in names:
        assert (MCP / module.DIRS.get(name, name) / "src" / "server.py").is_file(), name
        assert f"\n  {name} " in module.USAGE, name


def test_art_servers_do_not_widen_the_rust_bundle_list():
    module = _load()
    assert not set(ART) & set(module.PORTED)


def test_unknown_tool_is_still_refused(bin_dir, tmp_path):
    _fake_uv(bin_dir)
    done = _run(bin_dir, tmp_path, "nope")
    assert done.returncode == 1
    assert done.stderr.startswith("unknown MCP tool: nope\n\nUsage:")
    for name in ART:
        assert f"\n  {name} " in done.stderr


def test_art_server_without_uv_exits_1(bin_dir, tmp_path):
    done = _run(bin_dir, tmp_path, "media")
    assert done.returncode == 1
    assert done.stderr == "coding-assistants-mcp: uv not found on PATH\n"
