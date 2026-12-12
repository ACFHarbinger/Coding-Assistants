"""Read-only replay of existing run directories into the run-attempt model.

Report-only tool, run by hand from the repo root:

    python -m control.validation.run_replay scan DIR [DIR ...] [--json] [--out PATH]

Each DIR is either one run directory or a folder whose immediate subdirectories are
runs. Every run gets one verdict and the event list it would have produced under
``control/src/core/run_attempts.py`` (``EVENTS``; the table is read, never edited):

- ``done``: outputs present and a passing checker record (``new_attempt, start, finish``).
- ``unchecked``: outputs present, no checker record (``... adopt``). Never counted as done.
- ``failed``: the run says it failed, or its record is broken (``... fail``).
- ``running-without-end``: started, no end marker (``new_attempt, start``); a human would
  ``abandon`` it with a reason. A run that is live right now looks the same.
- ``unknown``: not a format this tool reads, or nothing to judge; no events.

The events are walked in memory. Nothing is written into the scanned directories, and a
``RunAttempts`` log is written only to ``--out PATH`` (never inside a scanned directory).

Exit 0 when every run is done, 1 when any run failed, 2 when any run is unchecked,
running-without-end or unknown (and none failed), or when no run was found. Usage
errors exit 3. Text mode prints one line per run, then a JSON summary as the last line.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_CONTROL = str(Path(__file__).resolve().parents[2] / "control")
if _CONTROL not in sys.path:
    sys.path.insert(0, _CONTROL)

from src.core.run_attempts import (
    CREATE_EVENT,
    EVENTS,
    NEEDS_CHECKER,
    NEEDS_REASON,
    AttemptRefused,
    RunAttempts,
    passing,
)


def _hpo_checker() -> Any:
    """``pipeline.validation.hpo_trial_check`` of the host repository, or ``None``.

    Only Rogue Play's repository holds it. Run alone, hpo studies are judged ``unknown`` (with the
    reason) and every other kind of run is judged as usual."""
    try:
        from pipeline.validation import hpo_trial_check
    except ImportError:
        pass
    else:
        return hpo_trial_check
    try:
        from common.paths import repo_root
        host = repo_root()
    except ImportError:
        return None
    if (host / "pipeline" / "validation" / "hpo_trial_check.py").is_file():
        sys.path.append(str(host))  # ROGUE_PLAY_HOST_ROOT names a Rogue Play checkout
        try:
            from pipeline.validation import hpo_trial_check
        except ImportError:
            return None
        return hpo_trial_check
    return None


def _load_jsonl(path: Path) -> list[Any]:
    """Rows of a JSONL file; an unparsable line is kept as text (as ``hpo_trial_check`` does)."""
    rows: list[Any] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                rows.append(line)
    return rows


VERDICTS = ("done", "unchecked", "failed", "running-without-end", "unknown")
WORKBENCH_KINDS = ("train", "finetune", "solver", "comfyui")
WORKBENCH_LIVE = ("queued", "waiting_gpu", "running", "stopping")
OUTPUT_DIRS = ("images", "full16", "full16_images", "t1", "t2")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
EXIT_USAGE = 3
# Composite style scores (score_ref_style.py): score_<split|tier|all>[...].json. Other
# score_*.json families (extra deltas, identity) have no composite_score and are not read.
COMPOSITE_SCORE = re.compile(r"score_(?:dev|eval|test|t\d|all)(?:[._][^/]*)?\.json")
STYLE_LAB_SCORES = ("score_dev_t1.json", "score_eval_t1.json")


@dataclass
class Run:
    """One run directory and what the replay made of it."""

    path: str
    run: str
    kind: str
    verdict: str
    reason: str
    events: list[str] = field(default_factory=list)
    checker: dict[str, Any] | None = None
    abandon_reason: str | None = None
    notes: list[str] = field(default_factory=list)
    state: str | None = None
    logged: str | None = None


# ------------------------------------------------------------------ reading helpers

def _load_json(path: Path) -> tuple[Any, str | None]:
    """(document, error). Reads only."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError) as exc:
        return None, f"unreadable: {type(exc).__name__}"


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def count_outputs(d: Path) -> int:
    """Images at the top level of ``d`` and of its usual output folders."""
    n = 0
    for sub in (d, *(d / name for name in OUTPUT_DIRS)):
        if sub.is_dir():
            n += sum(1 for f in sub.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES)
    return n


def score_record(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Checker record built from one score JSON, or (None, why it does not pass).

    A score file has no pass flag. It passes here when it parses to an object with a
    finite ``composite_score`` and, if given, ``n_cand`` > 0: the scorer ran to the end
    over at least one image. That is a pre-check of the record, not a quality judgement.
    """
    doc, err = _load_json(path)
    if err:
        return None, f"{path.name} {err}"
    if not isinstance(doc, dict) or not _num(doc.get("composite_score")):
        return None, f"{path.name} has no finite composite_score"
    n_cand = doc.get("n_cand")
    if n_cand is not None and not (_num(n_cand) and n_cand > 0):
        return None, f"{path.name} n_cand is {n_cand!r}"
    return {"passed": True, "source": path.name, "composite_score": doc["composite_score"],
            "basis": "score file parses, composite_score finite, n_cand > 0"}, None


def score_files(d: Path) -> list[Path]:
    """Composite score files at the top level of ``d``."""
    return sorted(p for p in d.glob("score_*.json") if p.is_file() and COMPOSITE_SCORE.fullmatch(p.name))


def judge_scores(files: Sequence[Path]) -> tuple[dict[str, Any] | None, list[str]]:
    """Checker record when every score file passes; else (None, problems)."""
    records, problems = [], []
    for p in files:
        rec, why = score_record(p)
        if rec:
            records.append(rec)
        else:
            problems.append(why or p.name)
    if not records or problems:
        return None, problems
    return {"passed": True, "source": [r["source"] for r in records],
            "basis": records[0]["basis"]}, []


# ------------------------------------------------------------------ verdicts

def _verdict(r: Run, verdict: str, reason: str, *, checker: dict[str, Any] | None = None,
             never_started: bool = False) -> Run:
    r.verdict, r.reason, r.checker = verdict, reason, checker
    if verdict == "done":
        r.events = [CREATE_EVENT, "start", "finish"]
    elif verdict == "unchecked":
        r.events = [CREATE_EVENT, "start", "adopt"]
    elif verdict == "failed":
        r.events = [CREATE_EVENT, "fail"] if never_started else [CREATE_EVENT, "start", "fail"]
    elif verdict == "running-without-end":
        r.events = [CREATE_EVENT, "start"]
        r.abandon_reason = f"found running without an end marker: {reason}"
    else:
        r.events = []
    return r


def _outputs_and_scores(r: Run, d: Path, files: Sequence[Path], outputs: int,
                        what: str) -> Run:
    """Shared tail: outputs + passing scores = done, outputs only = unchecked."""
    checker, problems = judge_scores(files)
    if problems:
        return _verdict(r, "failed", "score record does not pass: " + "; ".join(problems))
    if outputs and checker:
        return _verdict(r, "done", f"{outputs} output image(s), {what}, scores pass", checker=checker)
    if outputs:
        return _verdict(r, "unchecked", f"{outputs} output image(s), {what}, no score record")
    if checker:
        return _verdict(r, "unknown", "score record but no output images found")
    return _verdict(r, "unknown", "no output images and no score record")


def judge_benchmark(r: Run, d: Path) -> Run:
    """``pipeline/benchmark/runner.py``: run_meta.json is written after rendering."""
    meta, err = _load_json(d / "run_meta.json")
    if err or not isinstance(meta, dict):
        return _verdict(r, "failed", f"run_meta.json {err or 'is not an object'}")
    if meta.get("dry_run") is True:
        return _verdict(r, "unchecked", "dry run: no images rendered, nothing to check")
    images = meta.get("images") if isinstance(meta.get("images"), list) else []
    listed = [i.get("file") for i in images if isinstance(i, dict) and isinstance(i.get("file"), str)]
    if not listed:
        return _verdict(r, "failed", "run_meta.json lists no images")
    missing = [f for f in listed if not (d / f).is_file()]
    if missing:
        return _verdict(r, "failed", f"{len(missing)} of {len(listed)} listed image(s) missing")
    name = f"score_{meta.get('ref_split')}_{meta.get('tier')}.json"
    if not (d / name).is_file():
        return _verdict(r, "unchecked", f"{len(listed)} listed image(s) present, no {name}")
    checker, why = score_record(d / name)
    if not checker:
        return _verdict(r, "failed", f"score record does not pass: {why}")
    return _verdict(r, "done", f"{len(listed)} listed image(s) present, {name} passes", checker=checker)


def judge_style_lab(r: Run, d: Path) -> Run:
    """``harness/src/style_lab/exp.py``: summary.json is written last."""
    files = [d / n for n in STYLE_LAB_SCORES if (d / n).is_file()]
    outputs = count_outputs(d)
    if not (d / "summary.json").is_file():
        r.notes.append("exp.py deletes old scores and summary.json on a rerun, so these files "
                       "belong to the latest attempt only")
        return _verdict(r, "running-without-end",
                        f"config.json and change.txt without summary.json ({outputs} image(s), "
                        f"{len(files)} score file(s))")
    summary, err = _load_json(d / "summary.json")
    if err or not isinstance(summary, dict):
        return _verdict(r, "failed", f"summary.json {err or 'is not an object'}")
    if files and len(files) < len(STYLE_LAB_SCORES):
        r.notes.append("only " + ", ".join(f.name for f in files) + " of the two exp.py score files")
    return _outputs_and_scores(r, d, files, outputs, "summary.json present")


def judge_hpo(r: Run, d: Path) -> Run:
    """``pipeline/src/hpo/study.py``: trials.jsonl rows, study.json budget and best."""
    hpo_trial_check = _hpo_checker()
    if hpo_trial_check is None:
        return _verdict(r, "unknown", "hpo studies are judged with pipeline/validation/hpo_trial_check.py, "
                                      "which the host repository does not hold (it is not Rogue Play's)")
    rows = hpo_trial_check.load_jsonl(d / "trials.jsonl")
    study, err = _load_json(d / "study.json")
    if err or not isinstance(study, dict):
        return _verdict(r, "running-without-end", f"trials.jsonl without a readable study.json ({err})")
    ok_rows = [x for x in rows if isinstance(x, dict) and x.get("status") == "ok"]
    budget = study.get("budget")
    rep = hpo_trial_check.check(rows, space=study.get("spec"), budget=budget, best=study.get("best"))
    if rep["verdict"] != "ok":
        n = len(rep["malformed"]) + len(rep["violations"])
        return _verdict(r, "failed", f"hpo_trial_check verdict {rep['verdict']} ({n} finding(s))")
    if _num(budget) and len(rows) < budget:
        return _verdict(r, "running-without-end", f"{len(rows)} of {budget} trial(s) recorded")
    if not ok_rows:
        return _verdict(r, "failed", f"all {len(rows)} trial(s) have status failed")
    missing = [x for x in ok_rows
               if isinstance(x.get("info"), dict) and isinstance(x["info"].get("run_dir"), str)
               and not Path(x["info"]["run_dir"]).is_dir()]
    if missing:
        r.notes.append(f"{len(missing)} ok trial run_dir(s) not on disk")
    checker = {"passed": True, "source": "hpo_trial_check", "rules_checked": len(rep["rules_checked"]),
               "basis": "independent trial-row checker verdict ok"}
    return _verdict(r, "done", f"{len(ok_rows)} of {len(rows)} trial(s) ok, hpo_trial_check ok",
                    checker=checker)


def judge_workbench(r: Run, d: Path) -> Run:
    """``control/src/dashboard/bridge/jobs/manager.py``: run.json status; done means exit 0 only."""
    run, err = _load_json(d / "run.json")
    if err or not isinstance(run, dict):
        return _verdict(r, "unknown", f"run.json {err or 'is not an object'}")
    status = run.get("status")
    if status in ("failed", "cancelled"):
        return _verdict(r, "failed", f"workbench status {status} ({run.get('error') or 'no error text'})",
                        never_started=not run.get("started_at") and run.get("pid") is None)
    if status in WORKBENCH_LIVE:
        return _verdict(r, "running-without-end", f"workbench status {status}, no terminal record")
    if status != "done":
        return _verdict(r, "unknown", f"workbench status {status!r}")
    files = score_files(d)
    outputs = count_outputs(d) + len([p for p in d.iterdir() if p.suffix in (".safetensors", ".pt", ".ckpt")])
    if not files:
        return _verdict(r, "unchecked", f"workbench status done (exit {run.get('returncode')}), no checker record")
    return _outputs_and_scores(r, d, files, outputs, "workbench status done")


def judge_adhoc(r: Run, d: Path) -> Run:
    """Older hand-run folders: no config/end marker; outputs and scores only."""
    files = score_files(d)
    r.notes.append("no end marker in this layout")
    return _outputs_and_scores(r, d, files, count_outputs(d), "ad-hoc layout")


def classify(d: Path) -> str | None:
    """Kind of run in ``d``, or None when it holds nothing a run would leave."""
    if (d / "run_meta.json").is_file():
        return "benchmark"
    if (d / "trials.jsonl").is_file():
        return "hpo"
    run_json = d / "run.json"
    if run_json.is_file():
        doc, _ = _load_json(run_json)
        if isinstance(doc, dict) and doc.get("kind") in WORKBENCH_KINDS:
            return "workbench"
    if (d / "config.json").is_file() and (d / "change.txt").is_file():
        return "style_lab"
    if (d / "config.json").is_file() and (d / "config_diff.json").is_file():
        return "benchmark-partial"
    if count_outputs(d) or score_files(d) or (d / "run.log").is_file() or (d / "config.json").is_file():
        return "adhoc"
    return None


def judge(d: Path) -> Run:
    kind = classify(d)
    r = Run(path=str(d), run=f"{kind or 'unknown'}/{d.name}", kind=kind or "unknown",
            verdict="unknown", reason="")
    if kind == "benchmark":
        return judge_benchmark(r, d)
    if kind == "benchmark-partial":
        return _verdict(r, "running-without-end", "config.json and config_diff.json without run_meta.json")
    if kind == "hpo":
        return judge_hpo(r, d)
    if kind == "workbench":
        return judge_workbench(r, d)
    if kind == "style_lab":
        return judge_style_lab(r, d)
    if kind == "adhoc":
        return judge_adhoc(r, d)
    return _verdict(r, "unknown", "no run files (no run_meta.json, trials.jsonl, run.json, config.json, "
                                  "score file, run.log or images)")


def _study_trial_roots(study_dir: Path) -> set[Path]:
    """Folders holding a study's per-trial dirs (``info.run_dir`` parents, ``<name>_trials``)."""
    roots = {study_dir.parent / f"{study_dir.name}_trials"}
    for row in _load_jsonl(study_dir / "trials.jsonl"):
        info = row.get("info") if isinstance(row, dict) else None
        if isinstance(info, dict) and isinstance(info.get("run_dir"), str):
            roots.add(Path(info["run_dir"]).parent)
    return {p.resolve() for p in roots}


def collect(dirs: Sequence[Path]) -> tuple[list[Path], list[dict[str, str]]]:
    """Run directories under ``dirs`` and the subdirectories skipped as part of a study."""
    runs: list[Path] = []
    skipped: list[dict[str, str]] = []
    for top in dirs:
        # A scan root is one run only with a run record; loose images or logs in a
        # folder of runs do not make the folder a run.
        if classify(top) not in (None, "adhoc"):
            runs.append(top)
            continue
        subs = sorted(p for p in top.iterdir() if p.is_dir())
        trial_roots: set[Path] = set()
        for s in subs:
            if (s / "trials.jsonl").is_file():
                trial_roots |= _study_trial_roots(s)
        for s in subs:
            if s.resolve() in trial_roots:
                skipped.append({"path": str(s), "why": "per-trial dirs of an HPO study in the same scan"})
            else:
                runs.append(s)
    return runs, skipped


# ------------------------------------------------------------------ replay

def walk_events(events: Sequence[str], checker: Mapping | None, reason: str | None) -> str | None:
    """Final state after ``events`` under the EVENTS table, in memory. Raises AttemptRefused."""
    state: str | None = None
    for ev in events:
        if ev == CREATE_EVENT:
            if state is not None:
                raise AttemptRefused("new_attempt twice in one replay")
            state = "queued"
            continue
        target = EVENTS.get((state, ev)) if state else None
        if target is None:
            raise AttemptRefused(f"event {ev!r} is not allowed from {state}")
        if ev in NEEDS_CHECKER and not passing(checker):
            raise AttemptRefused(f"{ev} needs a passing checker record")
        if ev in NEEDS_REASON and not (reason and reason.strip()):
            raise AttemptRefused(f"{ev} needs a reason")
        state = target
    return state


def write_log(runs: Sequence[Run], out: Path) -> dict[str, Any]:
    """Append each run's events to the RunAttempts log at ``out``; then verify it."""
    store = RunAttempts(out)
    for r in runs:
        if not r.events:
            continue
        if store.is_done(r.run):
            r.logged = "skipped: latest attempt already done"
            continue
        try:
            attempt = store.new_attempt(r.run, actor="run_replay")
            for ev in r.events[1:]:
                store.apply(attempt, ev, actor="run_replay",
                            checker=r.checker if ev in NEEDS_CHECKER else None)
            r.logged = attempt
        except AttemptRefused as exc:
            r.logged = f"refused: {exc}"
    res = store.verify()
    return {"path": str(out), "verify_ok": res.ok, "records": res.count, "verify_reason": res.reason}


def disambiguate(runs: Sequence[Run]) -> None:
    """Give runs that share ``kind/basename`` but live in different folders distinct ids.

    Without this, two unrelated folders named alike under different scan roots would be
    logged as attempts #1 and #2 of one run. Colliding ids get ``@<sha1(path)[:8]>``.
    """
    by_id: dict[str, set[str]] = {}
    for r in runs:
        by_id.setdefault(r.run, set()).add(str(Path(r.path).resolve()))
    for r in runs:
        if len(by_id[r.run]) > 1:
            digest = hashlib.sha1(str(Path(r.path).resolve()).encode()).hexdigest()[:8]
            r.run = f"{r.run}@{digest}"


def scan(dirs: Sequence[Path]) -> tuple[list[Run], list[dict[str, str]]]:
    paths, skipped = collect(dirs)
    runs = [judge(p) for p in paths]
    disambiguate(runs)
    for r in runs:
        try:
            r.state = walk_events(r.events, r.checker, None)
        except AttemptRefused as exc:  # a bug here, not in the data
            r.notes.append(f"replay refused: {exc}")
    return runs, skipped


def exit_code(runs: Sequence[Run]) -> int:
    verdicts = {r.verdict for r in runs}
    if "failed" in verdicts:
        return 1
    if not runs or verdicts - {"done"}:
        return 2
    return 0


def summary(runs: Sequence[Run], skipped: Sequence[dict[str, str]]) -> dict[str, Any]:
    counts = {v: 0 for v in VERDICTS}
    by_kind: dict[str, dict[str, int]] = {}
    for r in runs:
        counts[r.verdict] += 1
        k = by_kind.setdefault(r.kind, {})
        k[r.verdict] = k.get(r.verdict, 0) + 1
    return {"check": "run_replay", "runs": len(runs), "counts": counts, "by_kind": by_kind,
            "skipped": len(skipped), "needs_abandon": counts["running-without-end"],
            "done_counted": counts["done"]}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # usage errors exit 3, not argparse's 2
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def main(argv: Sequence[str] | None = None) -> int:
    ap = _Parser(prog="run_replay", description=__doc__,
                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("scan",))
    ap.add_argument("dirs", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true", help="print one JSON document")
    ap.add_argument("--out", type=Path, help="RunAttempts log to append to (never inside a scanned dir)")
    args = ap.parse_args(argv)

    dirs = [p.resolve() for p in args.dirs]
    for p in dirs:
        if not p.is_dir():
            ap.error(f"not a directory: {p}")
    if args.out is not None:
        out = args.out.resolve()
        if any(out == p or out.is_relative_to(p) for p in dirs):
            ap.error(f"--out {out} is inside a scanned directory; the scan is read-only")

    runs, skipped = scan(dirs)
    doc = summary(runs, skipped)
    if args.out is not None:
        doc["out"] = write_log(runs, args.out.resolve())
    code = exit_code(runs)
    doc["exit"] = code

    if args.json:
        full = {**doc, "results": [asdict(r) for r in runs], "skipped_dirs": list(skipped)}
        print(json.dumps(full, indent=1, sort_keys=True))
    else:
        for r in runs:
            print(f"{r.verdict:20} {r.run}: {r.reason}" + (f" [{r.logged}]" if r.logged else ""))
        print(json.dumps(doc, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
