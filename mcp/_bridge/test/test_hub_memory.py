"""``HubMemoryBackend`` over a temp ``CA_HOME`` (no model files, no network).

Without a model, recall is the keyword leg alone: the best hit scores ``1/61``, as the
Rust bundle did offline. Tests that need the memory worker's vectors use its ``test-hash``
embedder and are skipped when the worker interpreter cannot import its dependencies.
"""

from __future__ import annotations

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from mcp_bridge.hub_memory import CONTROL_DIR, HubMemoryBackend
from mcp_bridge.memory import MemoryTools

UUID_V4 = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
WORKER_IMPORTS = "import numpy, onnxruntime, tokenizers, sqlite_vec"


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fresh ``CA_HOME``; an embedder with no model so nothing is downloaded."""
    root = tmp_path / "ca"
    monkeypatch.setenv("CA_HOME", str(root))
    monkeypatch.setenv("CA_MEMORY_MODEL_DIR", str(tmp_path / "no-model"))
    monkeypatch.delenv("CA_MEMORY_EMBEDDER", raising=False)
    return root


def tools(tool: str, workspace: str | None) -> MemoryTools:
    return MemoryTools(tool, workspace, HubMemoryBackend())


def rows(home: Path) -> list[sqlite3.Row]:
    conn = sqlite3.connect(home / "hub.db")
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM memories ORDER BY created_at").fetchall()
    finally:
        conn.close()


def test_control_dir_is_this_checkouts() -> None:
    assert (CONTROL_DIR / "src" / "agents" / "store" / "hub.py").is_file()
    assert CONTROL_DIR.parent == Path(__file__).resolve().parents[3]


def test_isolated_by_tool_and_workspace() -> None:
    """Rust ``remember_and_recall_are_isolated_by_tool_and_workspace`` (``memory_tools.rs``)."""
    blender = tools("blender", "/project")
    krita = tools("krita", "/project")
    text, is_error = blender.call(
        "remember", {"body": "Use Eevee for previews", "tags": ["render"]}
    )
    assert not is_error and text.endswith("(workspace)")
    text, is_error = blender.call("recall", {"query": "Eevee"})
    assert not is_error and "Eevee" in text
    assert krita.call("recall", {"query": "Eevee"}) == ("No matching memories.", False)
    assert tools("blender", "/other").call("recall", {"query": "Eevee"}) == (
        "No matching memories.",
        False,
    )
    # No workspace means no workspace filter, as in Rust: every row of this tool.
    text, is_error = tools("blender", None).call("recall", {"query": "Eevee"})
    assert not is_error and "Eevee" in text


def test_remember_stores_a_short_term_row_for_the_tool(home: Path) -> None:
    text, is_error = tools("ableton", "/project").call(
        "remember", {"body": "Keep drums on 1", "tags": ["mix", "drums"]}
    )
    assert not is_error
    (row,) = rows(home)
    assert text == f"Remembered {row['id']} (workspace)"
    assert re.fullmatch(UUID_V4, row["id"])
    assert row["tier"] == "short_term"
    assert row["scope"] == "workspace"
    assert row["workspace_path"] == "/project"
    assert row["agent_id"] == "mcp-ableton"
    assert row["tool"] == "ableton"
    assert row["title"] is None
    assert row["tags_json"] == '["mix","drums"]'
    assert row["stale"] == 0


def test_global_scope_has_no_workspace(home: Path) -> None:
    text, _ = tools("unity", None).call("remember", {"body": "Global fact"})
    assert text.endswith("(global)")
    (row,) = rows(home)
    assert (row["scope"], row["workspace_path"]) == ("global", None)


def test_recall_keyword_leg_scores_by_rank_and_honours_limit() -> None:
    memory = tools("aseprite", "/project")
    for body in ("palette one", "palette two", "palette three"):
        memory.call("remember", {"body": body})
    text, is_error = memory.call("recall", {"query": "palette", "limit": 2})
    assert not is_error
    entries = text.split("\n\n")
    assert [entry.split("\n")[1] for entry in entries] == ["palette three", "palette two"]
    assert all(entry.split("\n")[0].endswith("| (untitled) | 0.016") for entry in entries)
    assert len(memory.call("recall", {"query": "palette"})[0].split("\n\n")) == 3


def test_store_errors_keep_rusts_texts() -> None:
    memory = tools("unreal", None)
    assert memory.call("remember", {"body": "  "}) == (
        "could not remember: invalid argument: memory body must not be empty",
        True,
    )
    assert memory.call("recall", {"query": " "}) == (
        "could not recall: invalid argument: hybrid search query must not be empty",
        True,
    )


def test_unopenable_store_is_reported_as_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")
    monkeypatch.setenv("CA_HOME", str(blocker))
    text, is_error = tools("unity", None).call("remember", {"body": "x"})
    # The text recorded from Rust (``memory_unopenable_store``).
    assert (text, is_error) == (
        "could not remember: memory store unavailable: io: File exists (os error 17)",
        True,
    )
    assert tools("unity", None).call("recall", {"query": "x"}) == (
        "could not recall: memory store unavailable: io: File exists (os error 17)",
        True,
    )


def test_missing_control_is_reported_as_unavailable(tmp_path: Path) -> None:
    memory = MemoryTools("unity", None, HubMemoryBackend(tmp_path))
    text, is_error = memory.call("remember", {"body": "x"})
    assert is_error
    assert text.startswith("could not remember: memory store unavailable: hub store not found")


def test_a_worker_that_cannot_run_leaves_a_keyword_only_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    HubMemoryBackend()._modules()  # loads control; a worker started by an earlier test must go
    sys.modules["src.agents.workers"].stop_all()
    monkeypatch.setenv("CA_WORKER_PYTHON", "/nonexistent/python")
    memory = tools("clipstudio", "/project")
    assert memory.call("remember", {"body": "Keep the grid"})[1] is False
    text, is_error = memory.call("recall", {"query": "grid"})
    assert not is_error and text.endswith("| (untitled) | 0.016\nKeep the grid")


def _worker_python() -> str | None:
    explicit = os.environ.get("CA_WORKER_PYTHON", "").strip()
    venv = CONTROL_DIR.parent / ".venv" / "bin" / "python"
    python = explicit or (str(venv) if venv.exists() else "")
    if not python:
        return None
    try:
        done = subprocess.run([python, "-c", WORKER_IMPORTS], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return python if done.returncode == 0 else None


def test_vectors_add_a_semantic_leg_when_the_worker_can_embed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    python = _worker_python()
    if python is None:
        pytest.skip("memory worker interpreter lacks numpy/onnxruntime/tokenizers/sqlite-vec")
    monkeypatch.setenv("CA_WORKER_PYTHON", python)
    monkeypatch.setenv("CA_MEMORY_EMBEDDER", "test-hash")
    memory = tools("ableton", "/project")
    memory.call("remember", {"body": "kick drum pattern"})
    memory.call("remember", {"body": "snare roll fill"})
    # Rust ``remember_and_recall_are_isolated_by_tool_and_workspace``: its query shares only
    # the word "previews" with the memory, so it can only hit through the vector leg.
    blender = tools("blender", "/project")
    krita = tools("krita", "/project")
    blender.call("remember", {"body": "Use Eevee for previews", "tags": ["render"]})
    text, is_error = blender.call("recall", {"query": "preview rendering"})
    assert not is_error and "Eevee" in text
    assert krita.call("recall", {"query": "preview rendering"}) == ("No matching memories.", False)
    # Both legs hit: 1/61 + 1/61.
    text, _ = memory.call("recall", {"query": "kick"})
    assert text.endswith("| (untitled) | 0.033\nkick drum pattern")
    # Only the vector leg hits ("kick drums" is not a substring): 1/61.
    text, _ = memory.call("recall", {"query": "kick drums"})
    assert text.endswith("| (untitled) | 0.016\nkick drum pattern")
