"""Playtests telemetry parser, summary and candidate lookup (stdlib, runs for real on synthetic logs)."""

from __future__ import annotations

import os
from pathlib import Path

from rp_host import package

pytest = package("pytest")
from src.dashboard.playtests import telemetry as tele

from _playtests_util import SAMPLE_JSONL, jsonl_lines


def test_sample_parse_counts() -> None:
    events, malformed = tele.parse_jsonl(SAMPLE_JSONL)
    assert malformed >= 1  # "not json at all" (and any truncated tail the fixture carries)
    kinds = [e["event"] for e in events]
    assert kinds[0] == "run_start"
    assert "future_event" in kinds  # unknown events are kept, not dropped


def test_sample_summary() -> None:
    events, malformed = tele.parse_jsonl(SAMPLE_JSONL)
    s = tele.summarise(events, malformed)
    assert s["schema_version"] == 1
    assert s["run_id"].startswith("run-7-")
    assert s["deck_id"] == "sample_deck"
    assert s["rules_build"] == "0.0.0-test"
    assert s["run_seed"] == 7
    assert s["fights"] == 2
    assert (s["wins"], s["losses"]) == (1, 1)
    assert s["cards_played"] == 4
    assert s["cards_by_id"] == {"strike": 2, "guard": 2}
    assert s["meter_bands"] == {"1": 2, "2": 1}
    assert s["stance_changes"] == 2
    assert s["turns_total"] == 5
    assert s["run_finished"] is True and s["run_won"] is False
    assert s["fights_completed"] == 1  # run_end value wins over counted fight_end rows
    assert s["run_length_s"] is None  # v1 writer has no ended_at
    assert s["malformed_lines"] == malformed
    assert s["events"] == len(events)


def test_truncated_and_malformed_tolerated(tmp_path: Path) -> None:
    raw = jsonl_lines({"event": "run_start", "run_id": "r"}, {"event": "card_played", "card_id": "x"})
    raw += b'{"event": "card_played", "card_id": "y'  # truncated last line, no newline
    raw += b"\n[1,2]\n{\"no_event\": 1}\n{\"event\": 5}\n\xff\xfe junk\n"
    p = tmp_path / "t.jsonl"
    p.write_bytes(raw)
    events, malformed = tele.parse_jsonl(p)
    assert [e["event"] for e in events] == ["run_start", "card_played"]
    assert malformed == 5
    s = tele.summarise(events, malformed)
    assert s["cards_by_id"] == {"x": 1}
    assert s["malformed_lines"] == 5


def test_empty_file_and_blank_lines(tmp_path: Path) -> None:
    p = tmp_path / "e.jsonl"
    p.write_bytes(b"")
    assert tele.parse_jsonl(p) == ([], 0)
    assert tele.parse_jsonl(b"\n\n  \n") == ([], 0)
    s = tele.summarise([], 0)
    assert s["events"] == 0 and s["fights"] == 0 and s["run_finished"] is False
    assert s["fights_completed"] == 0


def test_unknown_events_counted_only_in_events() -> None:
    events, malformed = tele.parse_jsonl(b'{"event": "mystery", "x": 1}\n{"event": "other"}\n')
    s = tele.summarise(events, malformed)
    assert s["events"] == 2 and s["fights"] == 0 and s["cards_played"] == 0


def test_bom_and_bytes_and_text_sources() -> None:
    line = '{"event": "fight_start"}'
    assert tele.parse_jsonl(("﻿" + line).encode())[0][0]["event"] == "fight_start"
    assert tele.parse_jsonl(line)[0][0]["event"] == "fight_start"


def test_bad_field_types_do_not_raise() -> None:
    evs = [{"event": "fight_end", "outcome": "win", "turns": "many"},
           {"event": "fight_end", "outcome": "win", "turns": True},
           {"event": "meter_changed", "band": None},
           {"event": "run_end", "won": True, "fights_completed": "x"}]
    s = tele.summarise(evs, 0)
    assert s["wins"] == 2 and s["turns_total"] == 0 and s["meter_bands"] == {"0": 1}
    assert s["run_won"] is True


def test_run_length_from_ended_at() -> None:
    evs = [{"event": "run_start", "started_at": "2026-01-01T12:00:00Z"},
           {"event": "run_end", "ended_at": "2026-01-01T12:01:30Z"}]
    assert tele.summarise(evs)["run_length_s"] == 90.0


def test_candidates_newest_by_mtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_TELEMETRY_DIR", str(tmp_path))
    assert tele.list_candidates()["runs"] == []
    assert tele.newest_candidate() is None
    old, new, mid = (tmp_path / n for n in ("a-old.jsonl", "z-new.jsonl", "m-mid.jsonl"))
    for i, p in enumerate((old, mid, new)):
        p.write_text('{"event": "run_start"}\n')
        os.utime(p, (1_000_000 + i * 100, 1_000_000 + i * 100))
    (tmp_path / "notes.txt").write_text("x")
    (tmp_path / "sub.jsonl").mkdir()
    link = tmp_path / "link.jsonl"
    link.symlink_to(new)
    runs = tele.list_candidates()["runs"]
    assert [r["path_name"] for r in runs] == ["z-new.jsonl", "m-mid.jsonl", "a-old.jsonl"]
    assert runs[0]["run_id"] == "z-new" and runs[0]["bytes"] > 0
    assert tele.newest_candidate() == tmp_path / "z-new.jsonl"


def test_candidates_missing_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_TELEMETRY_DIR", str(tmp_path / "nope"))
    out = tele.list_candidates()
    assert out["runs"] == [] and out["folder"].endswith("nope")


def test_default_dir_resolution(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ROGUE_PLAY_TELEMETRY_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    d = tele.telemetry_dir()
    assert d.name == "telemetry" and str(d).startswith(str(tmp_path))
