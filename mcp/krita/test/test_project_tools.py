"""Rogue Play's krita tools, moved from RP ``mcp/krita/test/test_server.py``.

Each test keeps its RP name and body. Changes: the module is ``project_server`` (RP ``server``),
the fixtures are under ``fixtures/project/``, the stdio test runs ``project_server.py`` (the
standalone FastMCP server), and the live-Krita test skips when the binary cannot run here
(an AppImage that cannot mount is a skip, not a failure). It starts a real Krita, so it runs
only when ``CA_MCP_KRITA_LIVE=1`` (as godot's live tests do).
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
import project_server as server
from PIL import Image

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "project"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_png(
    path: Path, size: tuple[int, int], color: tuple[int, int, int, int]
) -> Path:
    img = Image.new("RGBA", size, color)
    img.save(path, format="PNG")
    return path


def _make_executable(path: Path) -> Path:
    shutil.copyfile(FIXTURES_DIR / "fake_krita.sh", path)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


# ---------------------------------------------------------------------------
# Binary discovery & health
# ---------------------------------------------------------------------------


def test_find_krita_binary_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_bin = _make_executable(tmp_path / "krita-custom")
    monkeypatch.setenv("KRITA_BIN", str(fake_bin))

    binary, source = server.find_krita_binary()
    assert binary == str(fake_bin.resolve())
    assert source == "env:KRITA_BIN"


def test_find_krita_binary_glob_picks_latest_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KRITA_BIN", raising=False)
    apps = tmp_path / "Downloads" / "Apps"
    apps.mkdir(parents=True)
    _make_executable(apps / "krita-5.2.0-x86_64.appimage")
    latest = _make_executable(apps / "krita-5.10.1-x86_64.appimage")
    _make_executable(apps / "krita-5.3.4-x86_64.appimage")

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    binary, source = server.find_krita_binary()
    assert binary == str(latest.resolve())
    assert source == "glob:~/Downloads/Apps"


def test_health_and_krita_info_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        server, "find_krita_binary", lambda: ("/fake/krita", "env:KRITA_BIN")
    )
    monkeypatch.setattr(server, "get_krita_version", lambda _b: "krita 5.x (test)")

    h = server.health()
    info = server.krita_info()
    assert h == info
    assert h["ok"] is True
    assert h["server"] == "krita"
    assert h["binary"] == "/fake/krita"
    assert h["version"] == "krita 5.x (test)"
    assert isinstance(h["capabilities"], list)
    assert "headless_cli_export" in h["capabilities"]
    assert "health" in h["tools"]
    assert "inspect_kra" in h["tools"]


# ---------------------------------------------------------------------------
# create_kra_from_layers + inspect_kra + extract_kra_merged roundtrip
# ---------------------------------------------------------------------------


def test_create_inspect_extract_kra_roundtrip(tmp_path: Path) -> None:
    base_png = _make_png(tmp_path / "base.png", (32, 24), (200, 10, 20, 255))
    overlay_png = _make_png(tmp_path / "paint.png", (16, 12), (0, 255, 0, 255))
    kra_path = tmp_path / "scene.kra"

    created = server.create_kra_from_layers(
        output_path=str(kra_path),
        layers=[
            {"path": str(base_png), "name": "AI Base", "locked": True},
            {
                "path": str(overlay_png),
                "name": "Paint-Over",
                "x": 4,
                "y": 4,
                "opacity": 255,
                "compositeop": "normal",
            },
            {
                "name": "Notes (Hidden)",
                "visible": False,
                "opacity": 128,
                "compositeop": "multiply",
            },
        ],
        name="Concept01",
        dpi=150,
        title="Hero Concept",
        author="Cross Team",
    )
    assert created["ok"] is True
    assert created["width"] == 32
    assert created["height"] == 24
    assert created["layer_count"] == 3
    assert kra_path.is_file()

    # Verify mimetype is first and uncompressed (ZIP_STORED)
    with zipfile.ZipFile(kra_path, "r") as zf:
        infos = zf.infolist()
        assert infos[0].filename == "mimetype"
        assert infos[0].compress_type == zipfile.ZIP_STORED
        assert zf.read("mimetype") == b"application/x-krita"

    # Inspect pure Python
    inspected = server.inspect_kra(str(kra_path))
    assert inspected["ok"] is True
    assert inspected["mimetype"] == "application/x-krita"
    assert inspected["image"]["width"] == 32
    assert inspected["image"]["height"] == 24
    assert inspected["image"]["x_res"] == 150.0
    assert inspected["layer_count"] == 3
    assert inspected["has_mergedimage"] is True
    assert inspected["has_preview"] is True
    assert inspected["document_info"]["about"]["title"] == "Hero Concept"
    assert inspected["document_info"]["author"]["full_name"] == "Cross Team"

    # Top-most layer in XML is "Notes (Hidden)"
    assert [layer["name"] for layer in inspected["layers"]] == [
        "Notes (Hidden)",
        "Paint-Over",
        "AI Base",
    ]
    assert inspected["layers"][0]["visible"] is False
    assert inspected["layers"][0]["opacity"] == 128
    assert inspected["layers"][0]["compositeop"] == "multiply"
    assert inspected["layers"][2]["locked"] is True

    # Extract merged PNG without CLI
    merged_out = tmp_path / "extracted.png"
    extracted = server.extract_kra_merged(str(kra_path), str(merged_out))
    assert extracted["ok"] is True
    assert extracted["method"] == "zip_mergedimage"
    assert extracted["width"] == 32
    assert extracted["height"] == 24

    with Image.open(merged_out) as img:
        rgba = img.convert("RGBA")
        # Inside overlay (4..19, 4..15) -> green
        assert rgba.getpixel((6, 6)) == (0, 255, 0, 255)
        # Outside overlay -> red base
        assert rgba.getpixel((1, 1)) == (200, 10, 20, 255)


def test_inspect_kra_nested_groups_and_animation(tmp_path: Path) -> None:
    kra_path = tmp_path / "nested.kra"
    maindoc = (FIXTURES_DIR / "nested_maindoc.xml").read_text(encoding="utf-8")
    with zipfile.ZipFile(kra_path, "w") as zf:
        zf.writestr("mimetype", "application/x-krita", compress_type=zipfile.ZIP_STORED)
        zf.writestr("maindoc.xml", maindoc)

    res = server.inspect_kra(str(kra_path))
    assert res["ok"] is True
    assert res["layer_count"] == 3
    assert res["layers"][0]["name"] == "Group A"
    assert res["layers"][0]["children"][0]["name"] == "Child Paint"
    assert res["animation"] == {
        "framerate": 12,
        "range_from": 0,
        "range_to": 24,
        "current_time": 5,
    }


def test_locked_file_guard(tmp_path: Path) -> None:
    src = _make_png(tmp_path / "src.png", (8, 8), (10, 20, 30, 255))
    locked_kra = tmp_path / "hero-locked.kra"

    res = server.create_kra_from_layers(
        output_path=str(locked_kra),
        layers=[{"path": str(src)}],
    )
    assert res["ok"] is False
    assert "locked" in res["error"].lower()

    # Override works
    res2 = server.create_kra_from_layers(
        output_path=str(locked_kra),
        layers=[{"path": str(src)}],
        allow_overwrite_locked=True,
    )
    assert res2["ok"] is True


# ---------------------------------------------------------------------------
# Mocked CLI export & batch_export
# ---------------------------------------------------------------------------


def test_export_image_mocked_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = _make_png(tmp_path / "in.png", (16, 16), (255, 0, 0, 255))
    dst = tmp_path / "out.webp"
    monkeypatch.setattr(server, "find_krita_binary", lambda: ("/usr/bin/krita", "PATH"))

    def fake_run(cmd, **_kwargs):
        assert cmd == [
            "/usr/bin/krita",
            "--nosplash",
            "--export",
            "--export-filename",
            str(dst.resolve()),
            str(src.resolve()),
        ]
        _make_png(dst, (16, 16), (255, 0, 0, 255))
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    with patch("runtime.subprocess.run", side_effect=fake_run):
        res = server.export_image(str(src), str(dst))
    assert res["ok"] is True
    assert res["width"] == 16
    assert res["height"] == 16


def test_export_image_error_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = server.export_image(str(tmp_path / "nope.kra"), str(tmp_path / "out.png"))
    assert missing["ok"] is False

    src = _make_png(tmp_path / "in.png", (8, 8), (0, 0, 0, 255))
    bad_ext = server.export_image(str(src), str(tmp_path / "out.xyz"))
    assert bad_ext["ok"] is False

    monkeypatch.setattr(server, "find_krita_binary", lambda: (None, "not_found"))
    no_bin = server.export_image(str(src), str(tmp_path / "out.png"))
    assert no_bin["ok"] is False
    assert "not found" in no_bin["error"].lower()


def test_batch_export_zip_merged(tmp_path: Path) -> None:
    in_dir = tmp_path / "kras"
    sub_dir = in_dir / "nested"
    sub_dir.mkdir(parents=True)
    out_dir = tmp_path / "exports"

    p1 = _make_png(tmp_path / "a.png", (10, 10), (255, 0, 0, 255))
    p2 = _make_png(tmp_path / "b.png", (12, 12), (0, 0, 255, 255))
    server.create_kra_from_layers(str(in_dir / "shot1.kra"), [{"path": str(p1)}])
    server.create_kra_from_layers(str(sub_dir / "shot2.kra"), [{"path": str(p2)}])

    res = server.batch_export(
        input_dir=str(in_dir),
        output_dir=str(out_dir),
        output_format="png",
        recursive=True,
        prefer_zip_merged=True,
        suffix="-end",
    )
    assert res["ok"] is True
    assert res["total"] == 2
    assert res["succeeded"] == 2
    assert (out_dir / "shot1-end.png").is_file()
    assert (out_dir / "nested" / "shot2-end.png").is_file()


# ---------------------------------------------------------------------------
# list_krita_presets (filesystem + sqlite)
# ---------------------------------------------------------------------------


def test_list_krita_presets_fs_and_sqlite(tmp_path: Path) -> None:
    (tmp_path / "paintoppresets").mkdir()
    (tmp_path / "paintoppresets" / "Ink_Pen.kpp").write_bytes(b"")
    (tmp_path / "palettes").mkdir()
    (tmp_path / "palettes" / "Skin_Tones.kpl").write_bytes(b"")
    (tmp_path / "MyPack.bundle").write_bytes(b"")

    db = tmp_path / "resourcecache.sqlite"
    conn = sqlite3.connect(db)
    conn.executescript((FIXTURES_DIR / "resourcecache.sql").read_text(encoding="utf-8"))
    conn.commit()
    conn.close()

    all_res = server.list_krita_presets(category="all", resource_dir=str(tmp_path))
    assert all_res["ok"] is True
    names = {item["name"] for item in all_res["items"]}
    assert {"Ink_Pen", "Skin_Tones", "MyPack", "b)_Basic-5_Size"} == names
    assert "Inactive_Brush" not in names

    filtered = server.list_krita_presets(
        category="paintoppresets", query="basic", resource_dir=str(tmp_path)
    )
    assert filtered["ok"] is True
    assert [i["name"] for i in filtered["items"]] == ["b)_Basic-5_Size"]


# ---------------------------------------------------------------------------
# MCP stdio JSON-RPC smoke test
# ---------------------------------------------------------------------------


def test_mcp_stdio_initialize_and_list_tools() -> None:
    server_script = Path(server.__file__).resolve()  # project_server.py: the standalone RP server
    proc = subprocess.Popen(
        [sys.executable, str(server_script)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdin is not None
    assert proc.stdout is not None

    try:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "0.1.0"},
            },
        }
        proc.stdin.write(json.dumps(init_req) + "\n")
        proc.stdin.flush()
        init_resp = json.loads(proc.stdout.readline())
        assert init_resp["id"] == 1
        assert init_resp["result"]["serverInfo"]["name"] == "krita"

        proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        proc.stdin.write(
            json.dumps(
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
            )
            + "\n"
        )
        proc.stdin.flush()
        list_resp = json.loads(proc.stdout.readline())
        assert list_resp["id"] == 2
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        assert set(server.TOOL_NAMES).issubset(tool_names)
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)


# ---------------------------------------------------------------------------
# Live Krita integration tests (run when Krita binary is present locally)
# ---------------------------------------------------------------------------


def _krita_unavailable() -> str | None:
    """Why the live test cannot run, or None.

    Without ``CA_MCP_KRITA_LIVE=1`` nothing is started. With it, only ``--version`` is
    started to see whether the binary can run (an AppImage that cannot mount, "no suitable
    fusermount binary", is a skip).
    """
    if os.environ.get("CA_MCP_KRITA_LIVE") != "1":
        return "live Krita test: set CA_MCP_KRITA_LIVE=1 to run it (it starts a real Krita)"
    binary, _ = server.find_krita_binary()
    if not binary:
        return "Local Krita binary not installed"
    try:
        probe = subprocess.run(
            [binary, "--version"], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"Krita binary cannot run here: {exc}"
    text = (probe.stdout or "") + (probe.stderr or "")
    if probe.returncode != 0 or "fusermount" in text or "krita" not in text.lower():
        detail = " ".join(text.split())[:160] or f"exit {probe.returncode}"
        return f"Krita binary cannot run here (AppImage cannot mount?): {detail}"
    return None


_LIVE_SKIP = _krita_unavailable()


@pytest.mark.skipif(_LIVE_SKIP is not None, reason=_LIVE_SKIP or "")
def test_live_krita_discovery_and_kra_roundtrip(tmp_path: Path) -> None:
    info = server.krita_info()
    assert info["ok"] is True
    assert info["binary"] is not None
    assert info["version"] is not None
    assert "krita" in info["version"].lower()

    base = _make_png(tmp_path / "base.png", (24, 24), (255, 0, 0, 255))
    top = _make_png(tmp_path / "top.png", (10, 10), (0, 255, 0, 255))
    kra = tmp_path / "live_layers.kra"
    out_png = tmp_path / "live_flat.png"

    c = server.create_kra_from_layers(
        output_path=str(kra),
        layers=[
            {"path": str(base), "name": "Base"},
            {"path": str(top), "name": "Top", "x": 0, "y": 0},
        ],
    )
    assert c["ok"] is True

    exported = server.export_image(str(kra), str(out_png))
    assert exported["ok"] is True, exported
    assert exported["width"] == 24
    assert exported["height"] == 24

    with Image.open(out_png) as rendered:
        rgba = rendered.convert("RGBA")
        assert rgba.getpixel((3, 3)) == (0, 255, 0, 255)
        assert rgba.getpixel((20, 20)) == (255, 0, 0, 255)
