# Ported from Project-Dark-Star control/src/cli/parser.py and control/src/cli/main.py (datasets) at 7d720ab; adapted for Rogue Play.
"""``python -m controllers datasets`` round trip through tools_dispatch. CPU only."""

from __future__ import annotations

import json

from controllers import tools_dispatch
from src.artlab.png_edit import encode_png
from src.dashboard.review import sets


def _run(capsys, *argv: str) -> tuple[int, object]:
    code = tools_dispatch.main(["datasets", "--json", *argv])
    out = capsys.readouterr().out
    return code, json.loads(out)


def _png(value: int) -> bytes:
    return encode_png(2, 2, 3, [bytearray([value] * 6), bytearray([value] * 6)])


def test_cli_round_trip(tmp_path, capsys, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.png").write_bytes(_png(10))
    (source / "b.png").write_bytes(_png(200))

    code, created = _run(capsys, "create", "CLI Set")
    assert code == 0
    set_id = created["id"]

    code, staged = _run(capsys, "stage", set_id, str(source))
    assert code == 0 and [item["name"] for item in staged["added"]] == ["a.png", "b.png"]

    code, listed = _run(capsys, "list")
    assert code == 0
    assert listed["sets"][0]["counts"] == {"inbox": 2, "kept": 0, "rejected": 0}

    code, first = _run(capsys, "revision", set_id)
    code, moved = _run(capsys, "move", set_id, "a.png", "kept")
    assert code == 0 and moved["bucket"] == "kept"
    code, second = _run(capsys, "revision", set_id)
    assert first["revision"] != second["revision"]

    code, captioned = _run(capsys, "caption", set_id, "a.png", "a red square")
    assert code == 0 and captioned["caption"] == "a red square"
    code, tagged = _run(capsys, "tags", set_id, "a.png", "red", "square")
    assert code == 0 and tagged["tags"] == ["red", "square"]

    code, warned = _run(capsys, "warn", set_id)
    assert code == 0
    codes = {(w["image"], w["code"]) for w in warned["warnings"]}
    assert ("b.png", "missing_caption") in codes
    assert ("a.png", "missing_caption") not in codes

    code, report = _run(capsys, "diversity", set_id)
    assert (
        code == 0 and report["aspects"]["square"] == 2 and report["tags"] == {"red": 1, "square": 1}
    )

    seen: list[bool] = []
    real_promote = sets.promote

    def spy(set_id_arg, **kwargs):
        seen.append(kwargs.get("adult_confirmed", "absent"))
        return real_promote(set_id_arg, **kwargs)

    monkeypatch.setattr(sets, "_enforce_storage_guard", lambda _needed: None)
    monkeypatch.setattr(sets, "promote", spy)
    code, promoted = _run(capsys, "promote", set_id)
    assert code == 0 and promoted["files"] == ["a.png"] and promoted["training_manifest"] is False
    code, promoted = _run(capsys, "promote", set_id, "--adult-confirmed")
    assert code == 0 and promoted["training_manifest"] is True
    assert seen == ["absent", True]


def test_cli_refusal_exits_2_and_json_after_subcommand(capsys):
    code = tools_dispatch.main(["datasets", "revision", "no-such-set", "--json"])
    body = json.loads(capsys.readouterr().out)
    assert code == 2 and body["status"] == 404


def test_cli_frames_refuses_a_url(capsys):
    set_id = sets.create_set("frames")["id"]
    code = tools_dispatch.main(["datasets", "frames", set_id, "https://example.invalid/a.mp4"])
    assert code == 2
    assert "URL" in capsys.readouterr().err


def test_cli_text_output(capsys):
    set_id = sets.create_set("text")["id"]
    assert tools_dispatch.main(["datasets", "warn", set_id]) == 0
    assert capsys.readouterr().out.strip() == "no warnings"
