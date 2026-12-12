"""Unit tests for `mcp/bridge/src/` (`runtime.py` and `tool_discovery.py`)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from runtime import (
    error_response,
    load_text_asset,
    ok_response,
    run_subprocess,
    safe_path,
    truncate_text,
)
from tool_discovery import (
    TOOL_SPECS,
    find_app_glob,
    find_system_binary,
    find_tool,
    version_sort_key,
)


def test_tool_specs_name_the_known_tools() -> None:
    assert "blender" in TOOL_SPECS
    assert TOOL_SPECS["krita"]["env"] == "KRITA_BIN"


def test_version_sort_key_orders_naturally() -> None:
    paths = [
        Path("tool-1.10.0-x86_64.appimage"),
        Path("tool-1.2.0-x86_64.appimage"),
        Path("tool-1.9.1-x86_64.appimage"),
    ]
    ordered = sorted(paths, key=version_sort_key)
    assert [p.name for p in ordered] == [
        "tool-1.2.0-x86_64.appimage",
        "tool-1.9.1-x86_64.appimage",
        "tool-1.10.0-x86_64.appimage",
    ]


def test_find_app_glob_picks_latest_version(tmp_path: Path) -> None:
    (tmp_path / "krita-1.2.0-x86_64.appimage").write_text("old")
    (tmp_path / "krita-1.10.0-x86_64.appimage").write_text("new")

    found = find_app_glob("krita-*-x86_64.appimage", apps_dir=tmp_path)
    assert found is not None
    assert found.name == "krita-1.10.0-x86_64.appimage"


def test_find_app_glob_respects_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override_bin = tmp_path / "custom-blender"
    override_bin.write_text("#!/bin/sh\n")
    monkeypatch.setenv("BLENDER_BIN", str(override_bin))

    found = find_tool("blender", apps_dir=tmp_path)
    assert found == override_bin.resolve()


def test_find_app_glob_returns_none_when_missing(tmp_path: Path) -> None:
    assert find_app_glob("nonexistent-*.bin", apps_dir=tmp_path) is None


def test_find_system_binary_finds_python() -> None:
    found = find_system_binary("python3")
    assert found is not None
    assert found.exists()


def test_system_binary_uses_only_the_configured_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    override = tmp_path / "custom-python"
    monkeypatch.setenv("TEST_PYTHON_BIN", str(override))
    assert find_system_binary("python3", env_var="TEST_PYTHON_BIN") is None
    override.touch(mode=0o600)
    assert find_system_binary("python3", env_var="TEST_PYTHON_BIN") is None
    override.chmod(0o700)
    assert find_system_binary("python3", env_var="TEST_PYTHON_BIN") == override


def test_find_tool_rejects_unknown_name() -> None:
    with pytest.raises(ValueError, match="Unknown tool name"):
        find_tool("not-a-real-tool")


def test_safe_path_validation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="empty"):
        safe_path("   ")
    with pytest.raises(ValueError, match="null"):
        safe_path("foo\x00bar")
    with pytest.raises(FileNotFoundError):
        safe_path(tmp_path / "missing.png", must_exist=True)

    out = safe_path(tmp_path / "nested" / "out.png", create_parent=True)
    assert out.parent.is_dir()


def test_truncate_text() -> None:
    assert truncate_text("short", max_chars=100) == "short"
    truncated = truncate_text("0123456789abcdef", max_chars=6)
    assert truncated.endswith("abcdef")
    assert "truncated 10 chars" in truncated


def test_run_subprocess_success_and_failure() -> None:
    ok = run_subprocess([sys.executable, "-c", "print('hello')"])
    assert ok["ok"] is True
    assert ok["returncode"] == 0
    assert "hello" in ok["stdout"]

    bad = run_subprocess([sys.executable, "-c", "import sys; sys.exit(2)"])
    assert bad["ok"] is False
    assert bad["returncode"] == 2
    assert "error" in bad

    missing = run_subprocess(["definitely-not-an-executable-xyz"])
    assert missing["ok"] is False
    assert "not found" in missing["error"].lower()


def test_response_builders() -> None:
    assert ok_response(count=3) == {"ok": True, "count": 3}
    assert error_response("boom", code=42) == {
        "ok": False,
        "error": "boom",
        "code": 42,
    }


def test_load_text_asset(tmp_path: Path) -> None:
    anchor = tmp_path / "mod.py"
    anchor.write_text("", encoding="utf-8")
    tpl = tmp_path / "templates" / "sample.xml"
    tpl.parent.mkdir()
    tpl.write_text("<root/>\n", encoding="utf-8")

    assert load_text_asset(anchor, "templates", "sample.xml") == "<root/>\n"
    assert load_text_asset(tmp_path, "templates", "sample.xml") == "<root/>\n"
    with pytest.raises(FileNotFoundError):
        load_text_asset(anchor, "templates", "missing.xml")
