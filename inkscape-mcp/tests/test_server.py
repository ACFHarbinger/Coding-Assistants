"""Unit and live Inkscape smoke tests for inkscape-mcp."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import server

HAS_INKSCAPE = server.find_inkscape_binary() is not None
requires_inkscape = pytest.mark.skipif(not HAS_INKSCAPE, reason="Inkscape binary not available")

SAMPLE_INKSCAPE_SVG = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg
   xmlns="http://www.w3.org/2000/svg"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns:xlink="http://www.w3.org/1999/xlink"
   width="128"
   height="128"
   viewBox="0 0 128 128"
   id="svg_root"
   inkscape:version="1.4"
   sodipodi:docname="sample_icon.svg">
  <sodipodi:namedview id="namedview1" pagecolor="#ffffff" />
  <defs id="defs1">
    <linearGradient id="unused_grad">
      <stop offset="0%" stop-color="#ff0000" />
    </linearGradient>
  </defs>
  <g inkscape:groupmode="layer" id="layer_bg" inkscape:label="Background" style="opacity:0.9">
    <rect id="bg_rect" x="0" y="0" width="128" height="128" fill="#1e293b" />
  </g>
  <g inkscape:groupmode="layer" id="layer_icon" inkscape:label="Badge">
    <circle id="badge_circle" cx="64" cy="64" r="40" fill="#38bdf8" />
    <text id="badge_label" x="64" y="70" style="font-family:Sans;font-size:18px" text-anchor="middle"><tspan id="tspan1">RP</tspan></text>
    <image id="embedded_px" x="4" y="4" width="16" height="16" xlink:href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=" />
    <image id="ext_img" x="24" y="4" width="16" height="16" href="assets/ref.png" />
  </g>
  <g inkscape:groupmode="layer" id="layer_hidden" inkscape:label="Guides" style="display:none">
    <rect id="guide_rect" x="8" y="8" width="112" height="112" fill="none" stroke="#ffffff" />
  </g>
</svg>
"""


@pytest.fixture
def sample_svg(tmp_path: Path) -> Path:
    svg_file = tmp_path / "sample_icon.svg"
    svg_file.write_text(SAMPLE_INKSCAPE_SVG, encoding="utf-8")
    return svg_file


# ---------------------------------------------------------------------------
# Health & discovery
# ---------------------------------------------------------------------------


@requires_inkscape
def test_health_and_inkscape_info_live() -> None:
    h = server.health()
    info = server.inkscape_info()
    assert h == info
    assert h["ok"] is True
    assert h["server"] == "inkscape-mcp"
    assert h["binary"] is not None
    assert Path(h["binary"]).is_file()
    assert h["version"] is not None
    assert "inkscape" in h["version"].lower()
    assert "png" in h["supported_export_formats"]
    assert "svg" in h["supported_export_formats"]
    assert "export_svg" in h["tools"]


def test_health_missing_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INKSCAPE_BIN", "/nonexistent/path/to/inkscape")
    res = server.health()
    assert res["ok"] is False
    assert res["binary"] is None
    assert "error" in res


# ---------------------------------------------------------------------------
# inspect_svg (pure Python XML)
# ---------------------------------------------------------------------------


def test_inspect_svg_full(sample_svg: Path) -> None:
    res = server.inspect_svg(str(sample_svg))
    assert res["ok"] is True
    assert res["width"] == "128"
    assert res["height"] == "128"
    assert res["viewBox"] == "0 0 128 128"
    assert res["viewBox_values"] == [0.0, 0.0, 128.0, 128.0]
    assert res["docname"] == "sample_icon.svg"
    assert res["has_inkscape_metadata"] is True

    layers = res["layers"]
    assert len(layers) == 3
    assert layers[0]["id"] == "layer_bg"
    assert layers[0]["label"] == "Background"
    assert layers[0]["visible"] is True
    assert layers[0]["opacity"] == pytest.approx(0.9)

    assert layers[1]["id"] == "layer_icon"
    assert layers[1]["label"] == "Badge"
    assert layers[1]["visible"] is True

    assert layers[2]["id"] == "layer_hidden"
    assert layers[2]["visible"] is False

    ids = {obj["id"] for obj in res["named_objects"]}
    assert {"bg_rect", "badge_circle", "badge_label", "embedded_px", "ext_img"}.issubset(ids)
    assert "unused_grad" not in ids  # inside <defs>

    assert len(res["text_elements"]) == 1
    assert res["text_elements"][0]["id"] == "badge_label"
    assert res["text_elements"][0]["text"] == "RP"
    assert res["text_elements"][0]["font_family"] == "Sans"

    assert len(res["embedded_images"]) == 2
    by_img = {img["id"]: img for img in res["embedded_images"]}
    assert by_img["embedded_px"]["href_type"] == "data_uri"
    assert by_img["embedded_px"]["mime_type"] == "image/png"
    assert by_img["ext_img"]["href_type"] == "external"
    assert by_img["ext_img"]["href_preview"] == "assets/ref.png"


def test_inspect_svg_truncation(sample_svg: Path) -> None:
    res = server.inspect_svg(str(sample_svg), max_objects=2)
    assert res["ok"] is True
    assert len(res["named_objects"]) == 2
    assert res["named_objects_truncated"] is True
    assert res["total_named_objects"] > 2


def test_inspect_svg_errors(tmp_path: Path) -> None:
    missing = server.inspect_svg(str(tmp_path / "does_not_exist.svg"))
    assert missing["ok"] is False
    assert "not found" in missing["error"].lower()

    bad_xml = tmp_path / "bad.svg"
    bad_xml.write_text("<svg><unclosed>", encoding="utf-8")
    res_bad = server.inspect_svg(str(bad_xml))
    assert res_bad["ok"] is False
    assert "xml" in res_bad["error"].lower()

    not_svg = tmp_path / "other.xml"
    not_svg.write_text("<html/>", encoding="utf-8")
    res_other = server.inspect_svg(str(not_svg))
    assert res_other["ok"] is False
    assert "expected <svg>" in res_other["error"]


# ---------------------------------------------------------------------------
# export_svg
# ---------------------------------------------------------------------------


def test_export_svg_validation(sample_svg: Path, tmp_path: Path) -> None:
    res_missing = server.export_svg(str(tmp_path / "missing.svg"), str(tmp_path / "out.png"))
    assert res_missing["ok"] is False

    res_fmt = server.export_svg(str(sample_svg), str(tmp_path / "out.bmp"))
    assert res_fmt["ok"] is False
    assert "unsupported" in res_fmt["error"].lower()

    res_area = server.export_svg(str(sample_svg), str(tmp_path / "out.png"), area="invalid")
    assert res_area["ok"] is False

    res_w = server.export_svg(str(sample_svg), str(tmp_path / "out.png"), width=-10)
    assert res_w["ok"] is False

    res_op = server.export_svg(str(sample_svg), str(tmp_path / "out.png"), background_opacity=1.5)
    assert res_op["ok"] is False

    existing = tmp_path / "exists.png"
    existing.write_bytes(b"placeholder")
    res_ow = server.export_svg(str(sample_svg), str(existing), overwrite=False)
    assert res_ow["ok"] is False
    assert "overwrite" in res_ow["error"].lower()


@requires_inkscape
def test_export_svg_png_and_id_and_pdf_live(sample_svg: Path, tmp_path: Path) -> None:
    out_png = tmp_path / "exports" / "icon_64.png"
    res = server.export_svg(
        str(sample_svg),
        str(out_png),
        width=64,
        height=64,
        background="#000000",
        background_opacity=0.0,
    )
    assert res["ok"] is True, res
    assert out_png.is_file()
    assert res["export_type"] == "png"
    assert res["pixel_width"] == 64
    assert res["pixel_height"] == 64
    assert res["file_size_bytes"] > 0

    out_id_png = tmp_path / "exports" / "badge_only.png"
    res_id = server.export_svg(
        str(sample_svg),
        str(out_id_png),
        export_id="badge_circle",
        export_id_only=True,
        width=80,
    )
    assert res_id["ok"] is True, res_id
    assert out_id_png.is_file()
    assert res_id["pixel_width"] == 80
    assert res_id["pixel_height"] == 80

    out_pdf = tmp_path / "exports" / "icon.pdf"
    res_pdf = server.export_svg(str(sample_svg), str(out_pdf), export_type="pdf")
    assert res_pdf["ok"] is True, res_pdf
    assert out_pdf.is_file()
    assert out_pdf.read_bytes()[:4] == b"%PDF"


# ---------------------------------------------------------------------------
# batch_export_icons
# ---------------------------------------------------------------------------


@requires_inkscape
def test_batch_export_icons_live(sample_svg: Path, tmp_path: Path) -> None:
    out_dir = tmp_path / "icons"
    res = server.batch_export_icons(
        str(sample_svg),
        str(out_dir),
        sizes=[16, 32, 64],
    )
    assert res["ok"] is True, res
    assert res["total_exported"] == 3
    assert res["failed_count"] == 0
    for entry in res["files"]:
        assert entry["ok"] is True
        assert entry["pixel_width"] == entry["size"]
        assert entry["pixel_height"] == entry["size"]
        assert Path(entry["path"]).is_file()


@requires_inkscape
def test_batch_export_icons_all_layers_live(sample_svg: Path, tmp_path: Path) -> None:
    out_dir = tmp_path / "layer_icons"
    res = server.batch_export_icons(
        str(sample_svg),
        str(out_dir),
        sizes=[32],
        all_layers=True,
    )
    assert res["ok"] is True, res
    assert res["total_exported"] == 2
    assert res["skipped_hidden_layers"] == ["layer_hidden"]
    targets = {f["target"] for f in res["files"]}
    assert targets == {"layer_bg", "layer_icon"}


# ---------------------------------------------------------------------------
# query_bounds
# ---------------------------------------------------------------------------


@requires_inkscape
def test_query_bounds_live(sample_svg: Path) -> None:
    res = server.query_bounds(str(sample_svg))
    assert res["ok"] is True, res
    assert res["count"] >= 3
    by_id = {obj["id"]: obj for obj in res["objects"]}
    assert "bg_rect" in by_id
    assert by_id["bg_rect"]["x"] == pytest.approx(0.0, abs=0.5)
    assert by_id["bg_rect"]["y"] == pytest.approx(0.0, abs=0.5)
    assert by_id["bg_rect"]["width"] == pytest.approx(128.0, abs=0.5)
    assert by_id["bg_rect"]["height"] == pytest.approx(128.0, abs=0.5)

    assert "badge_circle" in by_id
    assert by_id["badge_circle"]["width"] == pytest.approx(80.0, abs=1.0)
    assert by_id["badge_circle"]["height"] == pytest.approx(80.0, abs=1.0)

    filtered = server.query_bounds(
        str(sample_svg),
        object_ids=["badge_circle", "nonexistent_id"],
    )
    assert filtered["ok"] is True
    assert [o["id"] for o in filtered["objects"]] == ["badge_circle"]
    assert filtered["missing_ids"] == ["nonexistent_id"]


# ---------------------------------------------------------------------------
# optimize_plain_svg
# ---------------------------------------------------------------------------


@requires_inkscape
def test_optimize_plain_svg_live(sample_svg: Path, tmp_path: Path) -> None:
    out_svg = tmp_path / "clean.svg"
    res = server.optimize_plain_svg(
        str(sample_svg),
        str(out_svg),
        text_to_path=True,
        vacuum_defs=True,
    )
    assert res["ok"] is True, res
    assert out_svg.is_file()
    assert res["output_size_bytes"] > 0

    inspected = server.inspect_svg(str(out_svg))
    assert inspected["ok"] is True
    assert inspected["has_inkscape_metadata"] is False
    assert inspected["text_elements"] == []  # text converted to paths


# ---------------------------------------------------------------------------
# MCP stdio JSON-RPC smoke test
# ---------------------------------------------------------------------------


def test_mcp_stdio_initialize_and_list_tools() -> None:
    server_script = Path(server.__file__).resolve()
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
        init_line = proc.stdout.readline()
        init_resp = json.loads(init_line)
        assert init_resp["id"] == 1
        assert "result" in init_resp
        assert init_resp["result"]["serverInfo"]["name"] == "inkscape-mcp"

        initialized_notif = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }
        proc.stdin.write(json.dumps(initialized_notif) + "\n")

        list_req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        proc.stdin.write(json.dumps(list_req) + "\n")
        proc.stdin.flush()
        list_line = proc.stdout.readline()
        list_resp = json.loads(list_line)
        assert list_resp["id"] == 2
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        assert set(server.TOOL_NAMES).issubset(tool_names)
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)
