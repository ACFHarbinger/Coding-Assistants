"""``parse_tnz`` and the ``scene_info`` link, ported from the Rust unit tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from link import OpenToonzLink
from mcp_bridge.app_link import LinkError, result_to_text
from tnz import parse_tnz

# SAMPLE_TNZ in crates/mcp/opentoonz/src/lib.rs
SAMPLE_TNZ = """<?xml version="1.0"?>
<tnzscene>
  <scene frameCount="48">
    <camera width="1920" height="1080"/>
    <levels>
      <level name="bg" type="raster" scenePath="+drawings/bg.tlv"/>
      <level name="char" type="vector" scenePath="+drawings/char.pli"/>
    </levels>
  </scene>
</tnzscene>"""


# Rust test: parse_tnz_pulls_frames_camera_and_levels.
def test_parse_tnz_pulls_frames_camera_and_levels() -> None:
    value = parse_tnz(SAMPLE_TNZ, "/x/a.tnz")
    assert value["frame_count"] == 48
    assert value["camera_width"] == "1920"
    assert value["camera_height"] == "1080"
    assert value["level_count"] == 2
    assert value["levels"][0]["name"] == "bg"
    assert value["levels"][1]["type"] == "vector"
    assert value["levels"][1]["path"] == "+drawings/char.pli"
    assert value["path"] == "/x/a.tnz"


# Rust test: scene_info_reads_a_file_through_the_link.
def test_scene_info_reads_a_file_through_the_link(tmp_path: Path) -> None:
    scene = tmp_path / "s.tnz"
    scene.write_text(SAMPLE_TNZ, encoding="utf-8")
    link = OpenToonzLink("opentoonz", False)
    text = result_to_text(link.request("scene_info", {"path": str(scene)}))
    assert '"frame_count": 48' in text


def test_scene_info_needs_a_string_path() -> None:
    link = OpenToonzLink("opentoonz", False)
    for arguments in (None, {}, {"path": 5}, [1], "s"):
        with pytest.raises(LinkError, match="scene_info needs a `path`"):
            link.request("scene_info", arguments)


def test_scene_info_reads_bytes_not_text(tmp_path: Path) -> None:
    link = OpenToonzLink("opentoonz", False)
    scene = tmp_path / "bom.tnz"
    scene.write_bytes(b"\xef\xbb\xbf" + SAMPLE_TNZ.replace("\n", "\r\n").encode())
    assert link.request("scene_info", {"path": str(scene)})["frame_count"] == 48
    scene.write_bytes(b"<scene frameCount='1'/>\xff")
    with pytest.raises(LinkError, match="stream did not contain valid UTF-8"):
        link.request("scene_info", {"path": str(scene)})


def test_missing_fields_are_absent_not_an_error() -> None:
    value = parse_tnz("", "p")
    assert value["frame_count"] is None
    assert value["camera_width"] is None
    assert value["levels"] == []
    assert value["level_count"] == 0


def test_frame_count_follows_str_parse_i64() -> None:
    def frames(text: str) -> int | None:
        return parse_tnz(f'<scene frameCount="{text}"/>', "p")["frame_count"]

    assert frames("+7") == 7
    assert frames("-3") == -3
    assert frames("9223372036854775807") == 2**63 - 1
    for refused in ("9223372036854775808", " 5", "5 ", "1_000", "٣", "", "+", "0x10"):
        assert frames(refused) is None


def test_frame_count_with_very_long_digit_strings() -> None:
    # CPython refuses int() on more than 4300 digits; Rust's parse::<i64> just
    # returns Err (too large) or the value (leading zeros).
    def frames(text: str) -> int | None:
        return parse_tnz(f'<scene frameCount="{text}"/>', "p")["frame_count"]

    assert frames("1" * 4301) is None
    assert frames("-" + "1" * 4301) is None
    assert frames("0" * 5000 + "7") == 7
    assert frames("-" + "0" * 4400) == 0
    assert frames("+" + "0" * 4400 + "5") == 5
    assert frames("0" * 4400) == 0
    assert frames("9" * 20) is None
    assert frames("-9223372036854775808") == -(2**63)
    assert frames("-9223372036854775809") is None


def test_unparsable_scene_frame_count_does_not_fall_back() -> None:
    xml = '<scene frameCount="x"/><frameCount value="12"/>'
    assert parse_tnz(xml, "p")["frame_count"] is None
    assert parse_tnz('<frameCount value="12"/>', "p")["frame_count"] == 12


def test_tag_prefix_and_attribute_suffix_matches() -> None:
    assert parse_tnz('<sceneProperties frameCount="9"/>', "p")["frame_count"] == 9
    assert parse_tnz('<camera xwidth="5"/>', "p")["camera_width"] == "5"


def test_an_unclosed_level_runs_to_the_end_of_the_text() -> None:
    value = parse_tnz('<level name="a"></level><level name="b" type="t"', "p")
    assert [level["name"] for level in value["levels"]] == ["a", "b"]
    assert value["levels"][1]["type"] == "t"
