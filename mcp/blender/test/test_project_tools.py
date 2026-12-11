"""Unit and live headless smoke tests for the blender MCP server."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from unittest import mock

import pytest
import project_server as server
import runner

# The live tests start a real headless Blender. They run only when asked for with
# CA_BLENDER_LIVE=1 (Rogue Play ran them whenever a Blender binary was found).
HAS_BLENDER = (
    os.environ.get("CA_BLENDER_LIVE") == "1" and server.find_blender_binary() is not None
)
requires_blender = pytest.mark.skipif(
    not HAS_BLENDER, reason="live Blender tests need CA_BLENDER_LIVE=1 and a Blender binary"
)


def _make_executable(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


# ---------------------------------------------------------------------------
# Unit tests: binary discovery, command building, parsing, validation
# ---------------------------------------------------------------------------


def test_find_blender_binary_prefers_latest_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BLENDER_BIN", raising=False)
    monkeypatch.setattr(runner.shutil, "which", lambda _name: None)

    _make_executable(tmp_path / "blender-4.2.9-linux-x64" / "blender")
    _make_executable(tmp_path / "blender-4.2.10-linux-x64" / "blender")
    latest = _make_executable(tmp_path / "blender-5.3.0-linux-x64" / "blender")

    found = server.find_blender_binary(apps_dir=tmp_path)
    assert found == str(latest.resolve())


def test_find_blender_binary_respects_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = _make_executable(tmp_path / "custom" / "blender")
    monkeypatch.setenv("BLENDER_BIN", str(custom))

    assert server.find_blender_binary(apps_dir=tmp_path) == str(custom.resolve())


def test_find_blender_binary_returns_none_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BLENDER_BIN", raising=False)
    monkeypatch.setattr(runner.shutil, "which", lambda _name: None)

    assert server.find_blender_binary(apps_dir=tmp_path) is None


def test_build_blender_command_variants() -> None:
    cmd = server.build_blender_command("/opt/blender", "/tmp/script.py")
    assert cmd == [
        "/opt/blender",
        "-b",
        "--factory-startup",
        "--python",
        "/tmp/script.py",
    ]

    cmd2 = server.build_blender_command(
        "/opt/blender",
        "/tmp/script.py",
        blend_path="/tmp/scene.blend",
        args=["--foo", "bar"],
        factory_startup=False,
    )
    assert cmd2 == [
        "/opt/blender",
        "-b",
        "/tmp/scene.blend",
        "--python",
        "/tmp/script.py",
        "--",
        "--foo",
        "bar",
    ]


def test_parse_version_output() -> None:
    sample = (
        "Blender 5.3.0\n"
        "\tbuild date: 2026-11-10\n"
        "\tbuild hash: 02f0899d78e3\n"
        "\tbuild platform: Linux\n"
    )
    parsed = server._parse_version_output(sample)
    assert parsed["version"] == "5.3.0"
    assert parsed["build"]["date"] == "2026-11-10"
    assert parsed["build"]["hash"] == "02f0899d78e3"
    assert parsed["build"]["platform"] == "Linux"


def test_extract_sentinel_and_script_json() -> None:
    stdout = (
        "Blender 5.3.0\n"
        f'{server.JSON_SENTINEL}{{"ok": true, "count": 3}}\n'
        "Blender quit\n"
    )
    assert server._extract_sentinel_json(stdout) == {"ok": True, "count": 3}

    user_stdout = 'noise\nJSON_OUTPUT:{"hello": "world"}\nBlender quit\n'
    assert server._extract_script_json(user_stdout) == {"hello": "world"}

    fallback_stdout = "info\n[1, 2, 3]\nBlender quit\n"
    assert server._extract_script_json(fallback_stdout) == [1, 2, 3]


def test_validation_errors(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.blend"
    assert server.inspect_blend(str(missing))["ok"] is False

    wrong_ext = tmp_path / "notes.txt"
    wrong_ext.write_text("hi", encoding="utf-8")
    assert server.inspect_blend(str(wrong_ext))["ok"] is False
    assert server.export_glb(str(wrong_ext), str(tmp_path / "out.glb"))["ok"] is False

    fake_blend = tmp_path / "fake.blend"
    fake_blend.write_bytes(b"BLENDER")
    assert (
        server.export_glb(
            str(fake_blend), str(tmp_path / "out.glb"), export_format="INVALID"
        )["ok"]
        is False
    )
    assert (
        server.render_preview(str(fake_blend), str(tmp_path / "renders"), angles=0)[
            "ok"
        ]
        is False
    )
    assert (
        server.render_preview(
            str(fake_blend), str(tmp_path / "renders"), engine="UNKNOWN"
        )["ok"]
        is False
    )
    assert (
        server.render_preview(
            str(fake_blend), str(tmp_path / "renders"), camera_type="FISHEYE"
        )["ok"]
        is False
    )

    assert server.run_blender_script()["ok"] is False
    assert (
        server.run_blender_script(script="print(1)", script_path=str(wrong_ext))["ok"]
        is False
    )

    assert (
        server.create_primitive_scene(str(tmp_path / "a.blend"), primitive="teapot")[
            "ok"
        ]
        is False
    )
    assert server.create_primitive_scene(str(tmp_path / "a.txt"))["ok"] is False


def test_health_when_binary_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "find_blender_binary", lambda: None)
    res = server.health()
    assert res["ok"] is False
    assert res["server"] == "blender"
    assert res["binary"] is None
    assert "error" in res


def test_run_blender_script_timeout_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "find_blender_binary", lambda: "/fake/blender")

    def _raise_timeout(*_args, **_kwargs):
        raise runner.subprocess.TimeoutExpired(
            cmd=["/fake/blender"], timeout=1, output="out", stderr="err"
        )

    with mock.patch.object(runner.subprocess, "run", side_effect=_raise_timeout):
        res = server.run_blender_script(script="import time; time.sleep(5)", timeout=1)

    assert res["ok"] is False
    assert res.get("timed_out") is True


def test_bundled_scripts_and_constants_exist() -> None:
    constants_path = Path(runner.__file__).resolve().parent / "data" / "constants.json"
    assert constants_path.is_file()
    for name in (
        "probe_info.py",
        "inspect_blend.py",
        "export_glb.py",
        "render_preview.py",
        "create_primitive_scene.py",
    ):
        assert (runner.SCRIPTS_DIR / name).is_file()


# ---------------------------------------------------------------------------
# Live headless Blender smoke tests
# ---------------------------------------------------------------------------


@requires_blender
def test_live_health_and_blender_info() -> None:
    h = server.health(probe_engines=False)
    assert h["ok"] is True
    assert h["server"] == "blender"
    assert h["binary"] is not None
    assert h["version"] is not None
    assert "inspect_blend" in h["tools"]

    info = server.blender_info(probe_engines=True)
    assert info["ok"] is True
    assert isinstance(info.get("engines"), list)
    assert len(info["engines"]) >= 1


@requires_blender
def test_live_scene_inspect_export_render_roundtrip(tmp_path: Path) -> None:
    blend_path = tmp_path / "blockout.blend"
    glb_path = tmp_path / "blockout.glb"
    renders_dir = tmp_path / "renders"

    # 1. Create starter scene
    created = server.create_primitive_scene(
        output_path=str(blend_path),
        primitive="monkey",
        size=2.0,
        add_ground=True,
        three_point_lighting=True,
        camera_type="PERSP",
    )
    assert created["ok"] is True, created
    assert blend_path.is_file() and blend_path.stat().st_size > 0
    assert "Camera" in created["objects"]
    assert "KeyLight" in created["objects"]

    # 2. Inspect .blend
    inspected = server.inspect_blend(str(blend_path))
    assert inspected["ok"] is True, inspected
    assert inspected["summary"]["mesh_count"] >= 2
    assert inspected["summary"]["camera_count"] == 1
    assert inspected["summary"]["total_vertices"] > 100

    # 3. Export GLB
    exported = server.export_glb(
        input_path=str(blend_path),
        output_path=str(glb_path),
        export_format="GLB",
        apply_modifiers=True,
        y_up=True,
    )
    assert exported["ok"] is True, exported
    assert glb_path.is_file()
    assert glb_path.read_bytes()[:4] == b"glTF"

    # 4. Render 2-angle turntable of the exported GLB (CPU Cycles, fast low samples)
    rendered = server.render_preview(
        input_path=str(glb_path),
        output_dir=str(renders_dir),
        angles=2,
        width=64,
        height=64,
        camera_type="ORTHO",
        transparent=True,
        engine="CYCLES",
        samples=4,
        cycles_device="CPU",
    )
    assert rendered["ok"] is True, rendered
    assert len(rendered["renders"]) == 2
    for item in rendered["renders"]:
        png = Path(item["path"])
        assert png.is_file()
        assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@requires_blender
def test_live_run_blender_script_json_and_traceback() -> None:
    ok_res = server.run_blender_script(
        script=(Path(__file__).parent / "fixtures" / "echo_args.py").read_text(),
        args=["hello", "world"],
    )
    assert ok_res["ok"] is True, ok_res
    assert ok_res["json_output"]["args"] == ["hello", "world"]
    assert len(ok_res["json_output"]["ver"]) == 3

    err_res = server.run_blender_script(
        script="raise RuntimeError('intentional_test_boom')"
    )
    assert err_res["ok"] is False
    assert err_res["has_traceback"] is True
