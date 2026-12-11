"""Rogue Play's godot tools, ported from RP ``mcp/godot/test/test_server.py``.

Each test keeps its RP name and body; the changes are listed in ``mcp/UPSTREAM.md``:
the modules are ``project_server`` (RP ``server``) and ``godot_project`` (RP ``godot``),
the fixtures are under ``fixtures/project/``, the health test uses fake tool
binaries, and the two live tests run only when ``CA_MCP_GODOT_LIVE=1`` (a real
Godot or GIMP is never started by default).
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path
from unittest import mock

import pytest
from PIL import Image
import gimp, godot_project as godot, project_server as server, spritesheet

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "project"
LIVE = os.environ.get("CA_MCP_GODOT_LIVE") == "1"


def _fake_tool(path: Path, version: str) -> Path:
    path.write_text(f"#!/bin/sh\necho '{version}'\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _make_sprite(
    path: Path,
    size: tuple[int, int],
    rect: tuple[int, int, int, int],
    color: tuple[int, int, int, int],
) -> Path:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    for x in range(rect[0], rect[2]):
        for y in range(rect[1], rect[3]):
            im.putpixel((x, y), color)
    im.save(path, format="PNG")
    return path


# ---------------------------------------------------------------------------
# Binary discovery & health
# ---------------------------------------------------------------------------


def test_health_and_toolchain_info_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("GODOT_BIN", str(_fake_tool(bin_dir / "godot", "4.9.9.stable")))
    monkeypatch.setenv("GIMP_BIN", str(_fake_tool(bin_dir / "gimp", "GIMP version 3.2.2")))
    _fake_tool(bin_dir / "magick", "Version: ImageMagick 7.1.1")
    monkeypatch.setenv("PATH", str(bin_dir))
    h = server.health()
    t = server.toolchain_info()
    assert h["ok"] is True
    assert h["server"] == "godot"
    assert isinstance(h["capabilities"], list) and len(h["capabilities"]) > 0
    assert "health" in h["tools"]
    assert "pack_spritesheet" in h["tools"]
    assert h["toolchain"]["pillow"]["available"] is True
    assert t["toolchain"]["pillow"]["version"] == h["toolchain"]["pillow"]["version"]
    assert h["toolchain"]["godot"]["version"] == "4.9.9.stable"
    assert h["toolchain"]["gimp"]["major_version"] == 3
    assert h["toolchain"]["imagemagick"]["version"] == "Version: ImageMagick 7.1.1"


def test_find_godot_binary_prefers_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_godot = tmp_path / "Godot_custom"
    fake_godot.write_text("#!/bin/sh\necho 4.9.9.stable\n", encoding="utf-8")
    fake_godot.chmod(fake_godot.stat().st_mode | stat.S_IXUSR)

    monkeypatch.setenv("GODOT_BIN", str(fake_godot))
    assert server.find_godot_binary() == str(fake_godot.resolve())


def test_find_godot_binary_globs_and_picks_latest_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GODOT_BIN", raising=False)
    monkeypatch.delenv("GODOT", raising=False)
    apps = tmp_path / "Downloads" / "Apps"
    apps.mkdir(parents=True)

    older = apps / "Godot_v4.5.1-stable_linux.x86_64"
    newer = apps / "Godot_v4.10.0-stable_linux.x86_64"
    for p in (older, newer):
        p.write_text("#!/bin/sh\n", encoding="utf-8")
        p.chmod(p.stat().st_mode | stat.S_IXUSR)

    monkeypatch.setenv("HOME", str(tmp_path))
    assert server.find_godot_binary() == str(newer.resolve())


# ---------------------------------------------------------------------------
# Spritesheet pack & slice roundtrip
# ---------------------------------------------------------------------------


def test_pack_and_slice_grid_roundtrip(tmp_path: Path) -> None:
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()

    colors = [
        (255, 0, 0, 255),
        (0, 255, 0, 255),
        (0, 0, 255, 255),
        (255, 255, 0, 255),
    ]
    names = ["idle_0", "idle_1", "walk_0", "walk_1"]
    for name, color in zip(names, colors):
        _make_sprite(frames_dir / f"{name}.png", (16, 16), (2, 2, 14, 14), color)

    out_img = tmp_path / "out" / "hero.png"
    res = server.pack_spritesheet(
        output_image=str(out_img),
        input_dir=str(frames_dir),
        layout="grid",
        columns=2,
        padding=2,
        extrude=1,
        fps=10.0,
    )
    assert res["ok"] is True
    assert res["frame_count"] == 4
    assert res["columns"] == 2
    assert res["rows"] == 2
    assert set(res["animation_names"]) == {"idle", "walk"}
    assert out_img.is_file()

    meta_path = Path(res["output_json"])
    assert meta_path.is_file()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert len(meta["frames"]) == 4
    assert len(meta["godot_sprite_frames"]["animations"]) == 2

    sliced_dir = tmp_path / "sliced_meta"
    s_res = server.slice_spritesheet(
        sheet_path=str(out_img),
        output_dir=str(sliced_dir),
        metadata_json=str(meta_path),
    )
    assert s_res["ok"] is True
    assert s_res["mode"] == "metadata"
    assert s_res["frame_count"] == 4

    for name, color in zip(names, colors):
        sliced_im = Image.open(sliced_dir / f"{name}.png").convert("RGBA")
        assert sliced_im.size == (16, 16)
        assert sliced_im.getpixel((8, 8)) == color
        assert sliced_im.getpixel((0, 0)) == (0, 0, 0, 0)


def test_pack_tight_trimmed_pot_and_restore_roundtrip(tmp_path: Path) -> None:
    f1 = _make_sprite(
        tmp_path / "a_0.png", (32, 32), (10, 8, 18, 24), (200, 50, 100, 255)
    )
    f2 = _make_sprite(
        tmp_path / "a_1.png", (32, 32), (4, 12, 28, 20), (50, 200, 100, 255)
    )

    sheet_path = tmp_path / "tight.png"
    res = server.pack_spritesheet(
        output_image=str(sheet_path),
        inputs=[str(f1), str(f2)],
        layout="tight",
        padding=2,
        trim_alpha=True,
        power_of_two=True,
    )
    assert res["ok"] is True
    sw, sh = res["sheet_size"]["w"], res["sheet_size"]["h"]
    assert spritesheet.is_power_of_two(sw) and spritesheet.is_power_of_two(sh)

    meta = json.loads(Path(res["output_json"]).read_text(encoding="utf-8"))
    assert meta["frames"][0]["trimmed"] is True
    assert meta["frames"][0]["frame"]["w"] == 8
    assert meta["frames"][0]["frame"]["h"] == 16

    restored_dir = tmp_path / "restored"
    s_res = server.slice_spritesheet(
        sheet_path=str(sheet_path),
        output_dir=str(restored_dir),
        metadata_json=res["output_json"],
        restore_trimmed=True,
    )
    assert s_res["ok"] is True
    im1 = Image.open(restored_dir / "a_0.png").convert("RGBA")
    assert im1.size == (32, 32)
    assert im1.getpixel((10, 8)) == (200, 50, 100, 255)
    assert im1.getpixel((9, 8)) == (0, 0, 0, 0)


def test_slice_by_grid_and_tile_size_skip_empty(tmp_path: Path) -> None:
    sheet = Image.new("RGBA", (32, 16), (0, 0, 0, 0))
    for x in range(16):
        for y in range(16):
            sheet.putpixel((x, y), (10, 20, 30, 255))
    sheet_path = tmp_path / "two_tiles.png"
    sheet.save(sheet_path, format="PNG")

    out_grid = tmp_path / "out_grid"
    r1 = server.slice_spritesheet(
        sheet_path=str(sheet_path),
        output_dir=str(out_grid),
        columns=2,
        rows=1,
        skip_empty=True,
    )
    assert r1["ok"] is True
    assert r1["frame_count"] == 1

    out_tile = tmp_path / "out_tile"
    r2 = server.slice_spritesheet(
        sheet_path=str(sheet_path),
        output_dir=str(out_tile),
        tile_width=16,
        tile_height=16,
        skip_empty=False,
    )
    assert r2["ok"] is True
    assert r2["frame_count"] == 2


# ---------------------------------------------------------------------------
# Sprite analysis
# ---------------------------------------------------------------------------


def test_analyze_sprite(tmp_path: Path) -> None:
    p = _make_sprite(
        tmp_path / "knight.png", (32, 48), (8, 12, 24, 44), (120, 80, 200, 255)
    )
    res = server.analyze_sprite(str(p))
    assert res["ok"] is True
    assert res["dimensions"] == {"width": 32, "height": 48}
    assert res["alpha_bbox"] == {"x": 8, "y": 12, "w": 16, "h": 32}
    assert res["alignment"]["width_pot"] is True
    assert res["alignment"]["height_pot"] is False
    assert res["alignment"]["next_pot"] == {"w": 32, "h": 64}
    assert res["alignment"]["divisible_by_16"] is True
    assert res["colors"]["unique_rgb_count"] == 1
    assert res["trim_savings"]["can_trim"] is True
    assert res["pivot_suggestions"]["bbox_bottom_center"]["x"] == 16.0
    assert res["pivot_suggestions"]["bbox_bottom_center"]["y"] == 44.0


def test_analyze_sprite_missing_file(tmp_path: Path) -> None:
    res = server.analyze_sprite(str(tmp_path / "nope.png"))
    assert res["ok"] is False
    assert "not found" in res["error"].lower()


# ---------------------------------------------------------------------------
# Godot pure-Python project inspection
# ---------------------------------------------------------------------------


def test_godot_inspect_project_detects_valid_and_broken_refs(tmp_path: Path) -> None:
    proj = tmp_path / "mini_game"
    shutil.copytree(FIXTURES_DIR / "mini_game", proj)
    (proj / "art").mkdir(parents=True, exist_ok=True)
    (proj / "art" / "hero.png").write_bytes(b"png")

    res = server.godot_inspect_project(str(proj))
    assert res["ok"] is True
    assert res["project_name"] == "Mini Game"
    assert res["config_version"] == 5
    assert res["main_scene"] == "res://scenes/main.tscn"
    assert res["autoloads"] == {"GameState": "res://scripts/global.gd"}
    assert res["scene_count"] == 1
    assert res["scenes"][0]["root_name"] == "Main"
    assert res["scenes"][0]["root_type"] == "Node2D"
    assert res["scenes"][0]["node_count"] == 2
    assert res["broken_reference_count"] == 1
    assert res["broken_references"][0]["res_path"] == "res://art/missing_boss.png"


# ---------------------------------------------------------------------------
# GIMP convert & Godot headless check (mocked + live smoke if installed)
# ---------------------------------------------------------------------------


def test_gimp_convert_mocked(tmp_path: Path) -> None:
    src = _make_sprite(tmp_path / "in.png", (16, 16), (0, 0, 16, 16), (255, 0, 0, 255))
    dst = tmp_path / "out.png"

    def fake_run(cmd, env=None, **kwargs):
        assert "--batch-interpreter=python-fu-eval" in cmd
        assert env["GIMP_MCP_INPUT"] == str(src.resolve())
        assert env["GIMP_MCP_OUTPUT"] == str(dst.resolve())
        dst.write_bytes(b"fake-png")
        return mock.Mock(
            returncode=0, stdout="batch command executed successfully", stderr=""
        )

    with (
        mock.patch.object(gimp, "find_gimp_binary", return_value="/usr/bin/gimp"),
        mock.patch.object(
            gimp,
            "run_version_cmd",
            return_value="GNU Image Manipulation Program version 3.2.2",
        ),
        mock.patch.object(gimp.subprocess, "run", side_effect=fake_run),
    ):
        res = server.gimp_convert(str(src), str(dst), width=32, height=32)

    assert res["ok"] is True
    assert res["output_size_bytes"] > 0


def test_gimp2_script_fu_mocked(tmp_path: Path) -> None:
    src = _make_sprite(tmp_path / "in.png", (16, 16), (0, 0, 16, 16), (255, 0, 0, 255))
    dst = tmp_path / "out.png"

    def fake_run(cmd, env=None, **kwargs):
        assert "-b" in cmd
        assert "(gimp-quit 0)" in cmd
        assert "gimp-file-save" in cmd[cmd.index("-b") + 1]
        dst.write_bytes(b"fake-png")
        return mock.Mock(returncode=0, stdout="ok", stderr="")

    with (
        mock.patch.object(gimp, "find_gimp_binary", return_value="/usr/bin/gimp"),
        mock.patch.object(
            gimp,
            "run_version_cmd",
            return_value="GNU Image Manipulation Program version 2.10.38",
        ),
        mock.patch.object(gimp.subprocess, "run", side_effect=fake_run),
    ):
        res = server.gimp_convert(str(src), str(dst), width=32, height=32, flatten=True)

    assert res["ok"] is True
    assert res["output_size_bytes"] > 0


@pytest.mark.skipif(not LIVE, reason="runs a real GIMP; set CA_MCP_GODOT_LIVE=1")
def test_gimp_convert_live_xcf_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg_config"
    cache_dir = tmp_path / "xdg_cache"
    data_dir = tmp_path / "xdg_data"
    gimp_dir = tmp_path / "gimp_profile"
    for d in (cfg_dir, cache_dir, data_dir, gimp_dir):
        d.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_dir))
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache_dir))
    monkeypatch.setenv("XDG_DATA_HOME", str(data_dir))
    monkeypatch.setenv("GIMP3_DIRECTORY", str(gimp_dir))
    monkeypatch.setenv("GIMP2_DIRECTORY", str(gimp_dir))

    src = _make_sprite(
        tmp_path / "icon.png", (16, 16), (2, 2, 14, 14), (0, 180, 255, 255)
    )
    xcf = tmp_path / "icon.xcf"
    out = tmp_path / "icon_exported.png"

    r1 = server.gimp_convert(str(src), str(xcf))
    assert r1["ok"] is True, r1
    assert xcf.is_file()

    r2 = server.gimp_convert(str(xcf), str(out), width=32, height=32)
    assert r2["ok"] is True, r2
    im = Image.open(out)
    assert im.size == (32, 32)


def test_godot_headless_check_mocked_and_dirty_import_detection(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    shutil.copy2(FIXTURES_DIR / "live_proj" / "project.godot", proj / "project.godot")
    imp = proj / "icon.svg.import"
    imp.write_text("v1\n", encoding="utf-8")

    def fake_run(cmd, **kwargs):
        assert "--headless" in cmd
        assert "--check-only" in cmd
        assert "--import" not in cmd
        imp.write_text("v2-modified-contents\n", encoding="utf-8")
        return mock.Mock(returncode=0, stdout="ok", stderr="")

    with (
        mock.patch.object(godot, "find_godot_binary", return_value="/fake/godot"),
        mock.patch.object(godot.subprocess, "run", side_effect=fake_run),
    ):
        res = server.godot_headless_check(str(proj))

    assert res["ok"] is True
    assert "icon.svg.import" in res["dirty_import_files"]


@pytest.mark.skipif(not LIVE, reason="runs a real Godot; set CA_MCP_GODOT_LIVE=1")
def test_godot_headless_check_live_script_validation(tmp_path: Path) -> None:
    proj = tmp_path / "live_proj"
    shutil.copytree(FIXTURES_DIR / "live_proj", proj)

    r_good = server.godot_headless_check(str(proj), script_path="res://good.gd")
    assert r_good["ok"] is True, r_good

    r_bad = server.godot_headless_check(str(proj), script_path="res://bad.gd")
    assert r_bad["ok"] is False
    assert r_bad["error_count"] >= 1 or r_bad["returncode"] != 0
