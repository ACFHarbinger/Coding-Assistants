"""Tests for control/validation/run_replay.py on synthetic run dirs. Run from the repo root:
``python -m pytest control/validation/test_run_replay.py -q``."""

from __future__ import annotations

import atexit
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

import pytest
from common.paths import repo_root

# run_replay judges hpo studies with pipeline.validation, which only Rogue Play's repository holds.
_HOST = repo_root()
if not (_HOST / "pipeline" / "validation" / "hpo_trial_check.py").is_file():
    pytest.skip(f"needs Rogue Play as the host repository (pipeline/validation/hpo_trial_check.py); "
                f"the host here is {_HOST} (set ROGUE_PLAY_HOST_ROOT)", allow_module_level=True)
if str(_HOST) not in sys.path:
    sys.path.append(str(_HOST))

from control.validation import run_replay as rr  # noqa: E402

SOURCE = Path(__file__).parent / "fixtures" / "run_replay"

# The fixtures' output images are not committed (run-folder images stay out of git): the runs name
# them, so the tests write them into a temp copy of the fixtures. The judge counts files by suffix.
IMAGES = (
    "runs/adhoc_done/t1/shot_a_s1.png",
    "runs/adhoc_unchecked/images/shot_a_s1.png",
    "runs/bench_done/images/shot_a_s1.png",
    "runs/bench_done/images/shot_a_s2.png",
    "runs/bench_missing/images/shot_a_s1.png",
    "runs/bench_noscore/images/shot_a_s1.png",
    "runs/bench_noscore/images/shot_a_s2.png",
    "runs/sl_badscore/images/shot_a_s1.png",
    "runs/sl_crashed/images/shot_a_s1.png",
    "runs/sl_done/full16/shot_a_s1.png",
    "runs/sl_done/images/shot_a_s1.png",
    "runs/sl_unscored/images/shot_a_s1.png",
)


def tiny_png() -> bytes:
    """A valid 1x1 grey PNG (standard library only)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"\x00\x80")) + chunk(b"IEND", b""))


def build_fixture() -> Path:
    """A temp copy of the committed fixtures plus the images they name; removed at exit."""
    root = Path(tempfile.mkdtemp(prefix="run-replay-")).resolve()
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    copy = root / "run_replay"
    shutil.copytree(SOURCE, copy)
    png = tiny_png()
    for rel in IMAGES:
        target = copy / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(png)
    return copy


FIX = build_fixture()
ROOTS = [FIX / "runs", FIX / "hpo", FIX / "workbench"]

EXPECTED = {
    # dir: (kind, verdict, state after replay)
    "runs/sl_done": ("style_lab", "done", "done"),
    "runs/sl_unscored": ("style_lab", "unchecked", "unchecked"),
    "runs/sl_badscore": ("style_lab", "failed", "failed"),
    "runs/sl_crashed": ("style_lab", "running-without-end", "running"),
    "runs/adhoc_done": ("adhoc", "done", "done"),
    "runs/adhoc_unchecked": ("adhoc", "unchecked", "unchecked"),
    "runs/empty_unknown": ("unknown", "unknown", None),
    "runs/bench_done": ("benchmark", "done", "done"),
    "runs/bench_noscore": ("benchmark", "unchecked", "unchecked"),
    "runs/bench_missing": ("benchmark", "failed", "failed"),
    "runs/bench_partial": ("benchmark-partial", "running-without-end", "running"),
    "hpo/study_done": ("hpo", "done", "done"),
    "hpo/study_all_failed": ("hpo", "failed", "failed"),
    "hpo/study_short": ("hpo", "running-without-end", "running"),
    "hpo/specs": ("unknown", "unknown", None),
    "workbench/wb_done": ("workbench", "unchecked", "unchecked"),
    "workbench/wb_failed": ("workbench", "failed", "failed"),
    "workbench/wb_running": ("workbench", "running-without-end", "running"),
    "workbench/wb_never_started": ("workbench", "failed", "failed"),
}


def _by_dir(runs: list[rr.Run]) -> dict[str, rr.Run]:
    return {str(Path(r.path).relative_to(FIX)): r for r in runs}


def _snapshot(root: Path) -> dict[str, tuple]:
    """Every path under root with mtime_ns, size and content hash (atime is not compared)."""
    out: dict[str, tuple] = {}
    for p in sorted([root, *root.rglob("*")]):
        st = p.stat()
        digest = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        out[str(p.relative_to(root))] = (st.st_mtime_ns, st.st_size if p.is_file() else None, digest)
    return out


@pytest.fixture(scope="module")
def scanned() -> dict[str, rr.Run]:
    runs, _ = rr.scan(ROOTS)
    return _by_dir(runs)


def test_every_fixture_dir_is_judged(scanned: dict[str, rr.Run]) -> None:
    assert set(scanned) == set(EXPECTED)


@pytest.mark.parametrize("rel", sorted(EXPECTED))
def test_verdict_kind_and_replayed_state(scanned: dict[str, rr.Run], rel: str) -> None:
    kind, verdict, state = EXPECTED[rel]
    r = scanned[rel]
    assert (r.kind, r.verdict, r.state) == (kind, verdict, state), r.reason
    assert r.reason


def test_every_verdict_is_covered() -> None:
    assert {v for _, v, _ in EXPECTED.values()} == set(rr.VERDICTS)


def test_done_carries_a_passing_checker(scanned: dict[str, rr.Run]) -> None:
    for r in scanned.values():
        if r.verdict == "done":
            assert r.checker and r.checker["passed"] is True
            assert r.events == ["new_attempt", "start", "finish"]
        else:
            assert "finish" not in r.events and "confirm" not in r.events


def test_unchecked_is_adopt_not_done(scanned: dict[str, rr.Run]) -> None:
    r = scanned["workbench/wb_done"]
    assert r.events == ["new_attempt", "start", "adopt"]
    assert r.checker is None


def test_running_without_end_needs_abandon_but_is_not_abandoned(scanned: dict[str, rr.Run]) -> None:
    r = scanned["runs/sl_crashed"]
    assert r.events == ["new_attempt", "start"]
    assert r.abandon_reason and "abandon" not in r.events


def test_never_started_workbench_fails_from_queued(scanned: dict[str, rr.Run]) -> None:
    assert scanned["workbench/wb_never_started"].events == ["new_attempt", "fail"]


def test_non_composite_score_files_are_ignored(scanned: dict[str, rr.Run]) -> None:
    # sl_done also holds score_extra_dev.json, which has no composite_score
    assert scanned["runs/sl_done"].verdict == "done"


def test_hpo_trial_dirs_are_skipped_not_counted() -> None:
    runs, skipped = rr.scan([FIX / "hpo"])
    assert [Path(s["path"]).name for s in skipped] == ["study_done_trials"]
    assert "hpo/study_done_trials" not in _by_dir(runs)


def test_walk_events_refuses_finish_without_checker_and_bad_pairs() -> None:
    with pytest.raises(rr.AttemptRefused):
        rr.walk_events(["new_attempt", "start", "finish"], None, None)
    with pytest.raises(rr.AttemptRefused):
        rr.walk_events(["new_attempt", "start", "finish"], {"passed": "yes"}, None)
    with pytest.raises(rr.AttemptRefused):
        rr.walk_events(["new_attempt", "adopt"], None, None)
    with pytest.raises(rr.AttemptRefused):
        rr.walk_events(["new_attempt", "start", "abandon"], None, "  ")
    assert rr.walk_events(["new_attempt", "start", "abandon"], None, "crashed") == "failed"


@pytest.mark.parametrize("rel,code", [
    ("runs/bench_done", 0),
    ("runs/sl_done", 0),
    ("runs/bench_missing", 1),
    ("runs/adhoc_unchecked", 2),
    ("runs/sl_crashed", 2),
    ("runs/empty_unknown", 2),
    ("workbench", 1),
])
def test_exit_codes(rel: str, code: int, capsys: pytest.CaptureFixture) -> None:
    assert rr.main(["scan", str(FIX / rel)]) == code
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert json.loads(last)["exit"] == code


def test_exit_two_when_no_run_found(tmp_path: Path) -> None:
    assert rr.main(["scan", str(tmp_path)]) == 2


def test_scan_is_read_only_and_writes_no_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                             capsys: pytest.CaptureFixture) -> None:
    before = _snapshot(FIX)
    monkeypatch.chdir(tmp_path)
    assert rr.main(["scan", *map(str, ROOTS), "--json"]) == 1
    doc = json.loads(capsys.readouterr().out)
    assert "out" not in doc and len(doc["results"]) == len(EXPECTED)
    assert _snapshot(FIX) == before
    assert list(tmp_path.iterdir()) == []


def test_out_writes_only_that_path_and_verifies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                capsys: pytest.CaptureFixture) -> None:
    before = _snapshot(FIX)
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "scratch" / "attempts.jsonl"
    assert rr.main(["scan", *map(str, ROOTS), "--out", str(out), "--json"]) == 1
    doc = json.loads(capsys.readouterr().out)
    assert _snapshot(FIX) == before
    assert sorted(p.name for p in tmp_path.rglob("*")) == ["attempts.jsonl", "scratch"]
    assert doc["out"]["verify_ok"] is True

    store = rr.RunAttempts(out)
    assert store.verify().ok
    states = store.replay()
    want = {f"{k}/{Path(rel).name}#1": s for rel, (k, _, s) in EXPECTED.items() if s is not None}
    assert states == want
    assert store.count_done() == sum(1 for _, v, _ in EXPECTED.values() if v == "done")


def test_out_rerun_skips_done_and_retries_failed(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    out = tmp_path / "attempts.jsonl"
    rr.main(["scan", str(FIX / "runs"), "--out", str(out)])
    capsys.readouterr()
    rr.main(["scan", str(FIX / "runs"), "--out", str(out), "--json"])
    res = {r["run"]: r["logged"] for r in json.loads(capsys.readouterr().out)["results"]}
    assert res["benchmark/bench_done"].startswith("skipped")
    assert res["style_lab/sl_badscore"] == "style_lab/sl_badscore#2"  # failed is rerunnable
    assert res["style_lab/sl_unscored"].startswith("refused")  # latest is unchecked
    assert res["style_lab/sl_crashed"].startswith("refused")  # latest still running
    assert rr.RunAttempts(out).verify().ok


def test_out_inside_a_scanned_dir_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    shutil.copytree(FIX / "runs" / "bench_done", root / "bench_done")
    before = _snapshot(root)
    with pytest.raises(SystemExit) as exc:
        rr.main(["scan", str(root), "--out", str(root / "log.jsonl")])
    assert exc.value.code == rr.EXIT_USAGE
    assert _snapshot(root) == before


def test_missing_dir_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        rr.main(["scan", str(tmp_path / "nope")])
    assert exc.value.code == rr.EXIT_USAGE


def test_fixtures_hold_no_real_names() -> None:
    # Synthetic shot names only; the real run data has character-like shot names.
    for p in FIX.rglob("*"):
        assert p.name.isascii()
        if p.suffix in (".json", ".jsonl"):
            text = p.read_text()
            assert "temp/" not in text and "/home/" not in text


def test_same_basename_in_two_roots_gets_distinct_ids(tmp_path: Path) -> None:
    # Review finding: kind/basename alone merged unrelated folders into one run history.
    a, b = tmp_path / "a" / "x", tmp_path / "b" / "x"
    shutil.copytree(FIX / "runs" / "sl_done", a)
    shutil.copytree(FIX / "runs" / "sl_badscore", b)
    runs, _ = rr.scan([tmp_path / "a", tmp_path / "b"])
    ids = {r.run for r in runs}
    assert len(ids) == 2 and all(i.startswith("style_lab/x@") for i in ids)
    out = tmp_path / "log.jsonl"
    rr.write_log(runs, out)
    assert {r.verdict for r in runs} == {"done", "failed"}
    assert all("#1" in str(r.logged) for r in runs)


def test_workbench_done_with_scores_but_no_outputs_is_not_done(tmp_path: Path) -> None:
    # Review finding: `outputs or 1` turned zero outputs into a done verdict.
    wb = tmp_path / "wb"
    shutil.copytree(FIX / "workbench" / "wb_done", wb)
    for p in wb.iterdir():
        if p.suffix in (".png", ".jpg", ".webp", ".safetensors", ".pt", ".ckpt") or p.is_dir():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    (wb / "score_all.json").write_text(json.dumps({"composite_score": 0.5, "n_cand": 1}))
    r = rr.judge(wb)
    assert r.verdict != "done"
    assert "output image" not in r.reason or r.reason.startswith("score record but no output")
