"""Rogue Play's opentoonz tests (CLI and XML tools), run against project_server.py."""

from __future__ import annotations

import os
import struct
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
import project_server as server
import project_tcomposer as tcomposer
import project_utils as utils

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "project"
SAMPLE_TNZ = (FIXTURES_DIR / "sample.tnz").read_text(encoding="utf-8")
SAMPLE_TPL = (FIXTURES_DIR / "sample.tpl").read_text(encoding="utf-8")


def _make_minimal_png(width: int = 320, height: int = 240) -> bytes:
    """Return a minimal valid PNG header + IHDR chunk (enough for dimension sniffing)."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr_chunk = (
        struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    )
    iend_chunk = struct.pack(">I", 0) + b"IEND" + b"\xae\x42\x60\x82"
    return sig + ihdr_chunk + iend_chunk


# ---------------------------------------------------------------------------
# .tnz parsing tests
# ---------------------------------------------------------------------------


def test_parse_tnz_xml_extracts_scene_metadata() -> None:
    data = server.parse_tnz_xml(SAMPLE_TNZ, source_path="/tmp/test.tnz")
    assert data["ok"] is True
    assert data["frame_count"] == 48
    assert data["xsheet_max_frame"] == 24
    assert data["fps"] == 24.0
    assert data["camera_resolution"] == [1920, 1080]
    assert data["bg_color"] == [255, 255, 255, 0]
    assert data["generator"] == "OpenToonz 1.8"
    assert data["level_count"] == 2
    assert data["levels"][0]["name"] == "AttackSmear"
    assert data["levels"][0]["path"] == "+drawings/AttackSmear..png"
    assert data["levels"][1]["kind"] == "soundLevel"
    assert data["column_count"] == 1
    assert data["columns"][0]["cell_count"] == 2
    assert data["columns"][0]["cells"][0] == {
        "row": 0,
        "length": 12,
        "level_id": "1",
        "frame_id": "0001",
        "increment": 0,
    }


def test_inspect_tnz_file_and_errors(tmp_path: Path) -> None:
    tnz_file = tmp_path / "shot01.tnz"
    tnz_file.write_text(SAMPLE_TNZ, encoding="utf-8")

    ok_res = server.inspect_tnz(str(tnz_file))
    assert ok_res["ok"] is True
    assert ok_res["frame_count"] == 48

    missing = server.inspect_tnz(str(tmp_path / "missing.tnz"))
    assert missing["ok"] is False
    assert "not found" in missing["error"].lower()

    bad_file = tmp_path / "broken.tnz"
    bad_file.write_text("<not_tnz><broken>", encoding="utf-8")
    bad_res = server.inspect_tnz(str(bad_file))
    assert bad_res["ok"] is False
    assert "parse" in bad_res["error"].lower()


# ---------------------------------------------------------------------------
# .tpl palette parsing tests
# ---------------------------------------------------------------------------


def test_parse_tpl_xml_extracts_styles_and_pages() -> None:
    data = server.parse_tpl_xml(SAMPLE_TPL, source_path="/tmp/hero.tpl")
    assert data["ok"] is True
    assert data["palette_name"] == "hero_palette"
    assert data["version"] == "71 0"
    assert data["style_count"] == 4

    s0, s1, s2, s3 = data["styles"]
    assert s0["name"] == "color_0"
    assert s0["global_id"] == "|-1464902312_19169-0"
    assert s0["rgba"] == [255, 255, 255, 0]
    assert s0["hex_rgba"] == "#ffffff00"

    assert s1["name"] == "ink_black"
    assert s1["hex"] == "#000000"

    assert s2["name"] == "crimson cloak"
    assert s2["rgba"] == [220, 20, 60, 255]
    assert s2["hex"] == "#dc143c"

    assert s3["name"] == "cleanup_line"
    assert s3["style_type"] == 2002
    assert s3["rgba"] == [10, 20, 30, 255]
    assert len(s3["extra_params"]) > 0

    assert data["pages"] == [{"name": "colors", "indices": [0, 1, 2, 3]}]
    assert data["shortcuts"] == [0, 1, 2, -1]


def test_inspect_palette_missing(tmp_path: Path) -> None:
    missing = server.inspect_palette(str(tmp_path / "nope.tpl"))
    assert missing["ok"] is False


def test_inspect_palette_in_a_fake_home_studio_palette(tmp_path: Path) -> None:
    """The live-palette case reads a fixture under the (temp) HOME, never the real one."""
    live = (
        Path.home() / ".config" / "OpenToonz" / "stuff" / "studiopalette"
        / "Global Palettes" / "basics.tpl"
    )
    assert str(live).startswith(str(tmp_path))
    live.parent.mkdir(parents=True)
    live.write_text(SAMPLE_TPL, encoding="utf-8")
    res = server.inspect_palette(str(live))
    assert res["ok"] is True
    assert res["style_count"] == 4


# ---------------------------------------------------------------------------
# Project scanning tests
# ---------------------------------------------------------------------------


def test_list_scenes_and_levels(tmp_path: Path) -> None:
    (tmp_path / "demo_otprj.xml").write_text("<project/>", encoding="utf-8")
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "cut01.tnz").write_text(SAMPLE_TNZ, encoding="utf-8")
    (tmp_path / "drawings").mkdir()
    (tmp_path / "drawings" / "hero.pli").write_bytes(b"PLI")
    (tmp_path / "drawings" / "fx.tlv").write_bytes(b"TLV")
    for i in range(1, 5):
        (tmp_path / "drawings" / f"walk.{i:04d}.png").write_bytes(_make_minimal_png())
    (tmp_path / "drawings" / "bg_ref.png").write_bytes(_make_minimal_png())
    (tmp_path / "palettes").mkdir()
    (tmp_path / "palettes" / "hero.tpl").write_text(SAMPLE_TPL, encoding="utf-8")

    res = server.list_scenes_and_levels(str(tmp_path))
    assert res["ok"] is True
    assert res["project_files"] == ["demo_otprj.xml"]
    assert res["counts"]["scenes"] == 1
    assert res["counts"]["vector_levels"] == 1
    assert res["counts"]["toonz_raster_levels"] == 1
    assert res["counts"]["raster_sequences"] == 1
    assert res["counts"]["standalone_rasters"] == 1
    assert res["counts"]["palettes"] == 1

    seq = res["levels"]["raster_sequences"][0]
    assert seq["pattern"] == "drawings/walk..png"
    assert seq["frame_count"] == 4
    assert seq["first_frame"] == 1
    assert seq["last_frame"] == 4


# ---------------------------------------------------------------------------
# Command building & render_scene tests
# ---------------------------------------------------------------------------


def test_build_tcomposer_command_options() -> None:
    cmd = server.build_tcomposer_command(
        "/work/scene.tnz",
        output_path="/work/out/frame.png",
        start_frame=1,
        end_frame=48,
        step=2,
        shrink=2,
        nthreads=4,
        toonz_root="/work/stuff",
        flatpak_bin="/usr/bin/flatpak",
        app_id="io.github.OpenToonz",
    )
    assert cmd == [
        "/usr/bin/flatpak",
        "run",
        "--command=tcomposer",
        "io.github.OpenToonz",
        "/work/scene.tnz",
        "-o",
        "/work/out/frame.png",
        "-range",
        "1",
        "48",
        "-step",
        "2",
        "-shrink",
        "2",
        "-nthreads",
        "4",
        "-TOONZROOT",
        "/work/stuff",
    ]


def test_build_tcomposer_command_single_frame_and_validation() -> None:
    cmd = server.build_tcomposer_command(
        "/work/scene.tnz", start_frame=5, flatpak_bin="flatpak"
    )
    assert "-frame" in cmd and "5" in cmd

    with pytest.raises(ValueError):
        server.build_tcomposer_command("/work/scene.tnz", start_frame=10, end_frame=5)

    with pytest.raises(ValueError):
        server.build_tcomposer_command("/work/scene.tnz", step=0)


def test_render_scene_dry_run_and_mocked_execution(tmp_path: Path) -> None:
    scene = tmp_path / "shot.tnz"
    scene.write_text(SAMPLE_TNZ, encoding="utf-8")
    out_file = tmp_path / "renders" / "shot.png"

    dry = server.render_scene(
        str(scene), output_path=str(out_file), start_frame=1, end_frame=12, dry_run=True
    )
    assert dry["ok"] is True
    assert dry["dry_run"] is True
    assert "-range" in dry["command"]

    fake_proc = subprocess.CompletedProcess(
        args=[], returncode=0, stdout="Rendered 12 frames\n", stderr=""
    )
    with (
        patch.object(tcomposer, "find_flatpak_binary", return_value="/usr/bin/flatpak"),
        patch.object(utils.subprocess, "run", return_value=fake_proc),
    ):
        res = server.render_scene(
            str(scene), output_path=str(out_file), start_frame=1, end_frame=12
        )
        assert res["ok"] is True
        assert res["returncode"] == 0
        assert "Rendered 12 frames" in res["stdout"]

    bad_ext = tmp_path / "not_a_scene.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    err = server.render_scene(str(bad_ext))
    assert err["ok"] is False


# ---------------------------------------------------------------------------
# create_level_from_frames roundtrip tests
# ---------------------------------------------------------------------------


def test_create_level_from_frames_and_tnz_roundtrip(tmp_path: Path) -> None:
    src_dir = tmp_path / "raw_frames"
    src_dir.mkdir()
    for name in ["f1.png", "f2.png", "f10.png"]:
        (src_dir / name).write_bytes(_make_minimal_png(640, 360))

    out_dir = tmp_path / "level_out"
    res = server.create_level_from_frames(
        output_dir=str(out_dir),
        level_name="smear",
        source_dir=str(src_dir),
        fps=12.0,
        hold_frames=2,
        create_tnz=True,
    )
    assert res["ok"] is True
    assert res["frame_count"] == 3
    assert res["total_xsheet_frames"] == 6
    assert res["resolution"] == [640, 360]
    assert res["level_pattern"] == "smear..png"
    assert (out_dir / "smear.0001.png").is_file()
    assert (out_dir / "smear.0002.png").is_file()
    assert (out_dir / "smear.0003.png").is_file()
    assert res["tnz_path"] is not None

    inspected = server.inspect_tnz(res["tnz_path"])
    assert inspected["ok"] is True
    assert inspected["frame_count"] == 6
    assert inspected["fps"] == 12.0
    assert inspected["camera_resolution"] == [640, 360]
    assert inspected["levels"][0]["name"] == "smear"
    assert inspected["levels"][0]["path"] == "smear..png"
    assert inspected["columns"][0]["cell_count"] == 3


# ---------------------------------------------------------------------------
# Real discovery & MCP registration check
# ---------------------------------------------------------------------------


def test_health_and_opentoonz_info_with_the_guard_flatpak(tmp_path: Path) -> None:
    """No Flatpak app is installed behind the conftest guard: health reports that and runs nothing."""
    info = server.health()
    assert info["server"] == "opentoonz"
    assert set(server.TOOLS).issubset(set(info["tools"]))
    assert "tcomposer" in info
    assert "directories" in info
    assert info["installed"] is False
    log = Path(os.environ["FLATPAK_BIN"]).with_name("flatpak.log")
    calls = log.read_text(encoding="utf-8").splitlines()
    assert calls and all(line.startswith("info ") for line in calls)


def test_health_with_an_installed_fake_flatpak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    flatpak = tmp_path / "fake-flatpak"
    flatpak.write_text(
        "#!/bin/sh\n"
        f'echo "$@" >> {tmp_path}/calls\n'
        'case "$1" in\n'
        '  info) echo "Version: 1.7.1"; exit 0;;\n'
        '  run) echo "OpenToonz  v1.7.1"; exit 1;;\n'
        "esac\n",
        encoding="utf-8",
    )
    flatpak.chmod(0o755)
    monkeypatch.setenv("FLATPAK_BIN", str(flatpak))
    info = server.health()
    assert info["ok"] is True
    assert info["installed"] is True
    assert info["tcomposer"]["available"] is True
    assert info["version"] == "1.7.1"
    assert "-version" in (tmp_path / "calls").read_text(encoding="utf-8")
