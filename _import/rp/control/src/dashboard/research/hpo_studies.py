"""HPO studies under ``temp/hpo`` (or ``ROGUE_PLAY_HPO_DIR``).

Studies written by workbench-launched runs (``<data>/workbench/runs/<id>/study.json``) are
listed too, named ``wb-<id>`` with ``source: "workbench"``. Those whose run record has
``dry_run: true`` are placeholders and are hidden unless ``list_studies(include_dry_runs=True)``
(route flag ``GET /hpo/studies?include_dry_runs=1``); a study asked for by name is always served.

A study is a directory whose ``study.json`` uses schema ``rp-hpo-study@1``
(see ``pipeline/src/hpo/study.py``). Listing and trial images are read-only; ``build_sheet``
is the one write and adds ``comparison_sheet.png`` next to ``study.json`` (REQUESTS lane 12).
Trial images are served only when ``info.run_dir`` resolves inside the
studies root and the requested file is an image under that directory.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from common.paths import repo_root

from src.dashboard.bridge import workbench as workbench_bridge
from src.shared.errors import JobError

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
_IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_MAX_FILES = 48


def studies_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_HPO_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (repo_root() / "temp" / "hpo").resolve()


def list_studies(include_dry_runs: bool = False) -> dict:
    """Studies under the studies root plus workbench-run studies (``source: "workbench"``).
    Workbench dry-run placeholders are hidden unless ``include_dry_runs``."""
    root = studies_root()
    rows: list[dict] = []
    if root.is_dir():
        for child in sorted(root.iterdir(), key=lambda p: p.name):
            if not child.is_dir() or not _NAME.fullmatch(child.name):
                continue
            path = child / "study.json"
            if not path.is_file():
                continue
            try:
                doc = _read_json(path)
            except JobError as exc:
                rows.append({"name": child.name, "error": str(exc)})
                continue
            rows.append({**_row(child.name, doc, path.stat().st_mtime), "source": "hpo"})
    for name, run, rec in workbench_bridge.iter_runs(include_dry_runs, (root,)):
        path = run / "study.json"
        if not path.is_file() or path.is_symlink():
            continue
        try:
            doc = _read_json(path)
        except JobError as exc:
            rows.append({"name": name, "error": str(exc), **workbench_bridge.marker(name, rec)})
            continue
        rows.append({**_row(name, doc, path.stat().st_mtime), **workbench_bridge.marker(name, rec)})
    return {"root": str(root), "studies": rows}


def get_study(name: str) -> dict:
    path = _study_file(name)
    doc = _read_json(path)
    if not isinstance(doc, dict):
        raise JobError("study.json is not an object", 400)
    pareto = [int(i) for i in doc.get("pareto") or [] if isinstance(i, int)]
    pareto_set = set(pareto)
    trials = []
    for trial in doc.get("trials") or []:
        if not isinstance(trial, dict):
            continue
        info = trial.get("info") if isinstance(trial.get("info"), dict) else {}
        run_dir = info.get("run_dir") if isinstance(info.get("run_dir"), str) else ""
        index = trial.get("index")
        trials.append(
            {
                "index": index if isinstance(index, int) else len(trials),
                "status": trial.get("status") if isinstance(trial.get("status"), str) else "",
                "objective": _num(trial.get("objective")),
                "mean": _num(trial.get("mean")),
                "se": _num(trial.get("se")),
                "fidelity": trial.get("fidelity")
                if isinstance(trial.get("fidelity"), int)
                else None,
                "values": [v for v in (trial.get("values") or []) if isinstance(v, (int, float))],
                "params": trial.get("params") if isinstance(trial.get("params"), dict) else {},
                "error": trial.get("error") if isinstance(trial.get("error"), str) else "",
                "run_dir": run_dir,
                "on_pareto": isinstance(index, int) and index in pareto_set,
            }
        )
    best = doc.get("best") if isinstance(doc.get("best"), dict) else None
    return {
        "name": name,
        "schema": doc.get("schema") if isinstance(doc.get("schema"), str) else "",
        "strategy": doc.get("strategy") if isinstance(doc.get("strategy"), str) else "",
        "evaluator": doc.get("evaluator") if isinstance(doc.get("evaluator"), str) else "",
        "budget": doc.get("budget") if isinstance(doc.get("budget"), int) else 0,
        "seed": doc.get("seed") if isinstance(doc.get("seed"), int) else 0,
        "n_trials": doc.get("n_trials") if isinstance(doc.get("n_trials"), int) else len(trials),
        "n_failed": doc.get("n_failed") if isinstance(doc.get("n_failed"), int) else 0,
        "best": _best(best),
        "pareto": pareto,
        "pareto_representative": doc.get("pareto_representative")
        if isinstance(doc.get("pareto_representative"), int)
        else None,
        "importance": _importance(doc.get("importance")),
        "trials": trials,
        "source": workbench_bridge.SOURCE if name.startswith(workbench_bridge.PREFIX) else "hpo",
    }


def trial_files(name: str, index: int) -> dict:
    base = _run_dir(name, index)
    files: list[dict] = []
    if base is not None:
        for path in sorted(base.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            if path.suffix.lower() not in _IMAGES:
                continue
            if not _inside(base, path):
                continue
            rel = path.relative_to(base).as_posix()
            files.append({"name": path.name, "rel": rel, "bytes": path.stat().st_size})
            if len(files) >= _MAX_FILES:
                break
    return {"study": name, "index": index, "files": files}


def media_bytes(name: str, index: int, rel: str) -> tuple[bytes, str]:
    base = _run_dir(name, index)
    if base is None:
        raise JobError("trial has no images", 404)
    path = _safe_file(base, rel)
    return path.read_bytes(), _IMAGES[path.suffix.lower()]


def build_sheet(name: str, body: dict | None = None) -> dict:
    """Write ``comparison_sheet.png`` for ``name``. Only that file is created."""
    study_dir = _study_file(name).parent
    payload = body or {}
    top = payload.get("top", 3)
    if isinstance(top, bool) or not isinstance(top, int) or top < 0 or top > 32:
        raise JobError("top must be an integer 0..32", 400)
    base = payload.get("base")
    if base is not None and (isinstance(base, bool) or not isinstance(base, int)):
        raise JobError("base must be an integer trial index", 400)
    picked = payload.get("trials")
    if picked is not None and (
        not isinstance(picked, list) or not all(isinstance(i, int) and not isinstance(i, bool) for i in picked)
    ):
        raise JobError("trials must be a list of integers", 400)
    out_name = payload.get("out") or "comparison_sheet.png"
    if not isinstance(out_name, str) or Path(out_name).name != out_name or "/" in out_name or "\\" in out_name:
        raise JobError("out must be a file name inside the study directory", 400)
    dest = study_dir / out_name
    if dest.suffix.lower() not in _IMAGES:
        raise JobError("out must be an image", 400)
    # The sheet builder lives in the pipeline package; control never imports it
    # (test_control_never_imports_pipeline_package), so shell out to its CLI.
    anchors = repo_root() / "generation" / "benchmark" / "cast" / "anchors.json"
    cmd = [
        sys.executable, "-m", "pipeline.controllers.hpo", "sheet",
        "--study", str(study_dir), "--out", str(dest),
    ]
    if anchors.is_file():
        cmd += ["--anchors", str(anchors)]
    if picked is not None:
        cmd += ["--trials", ",".join(str(i) for i in picked)]
    else:
        cmd += ["--top", str(top)]
    if base is not None:
        cmd += ["--base", str(base)]
    proc = subprocess.run(cmd, cwd=repo_root(), capture_output=True, text=True)
    if proc.returncode != 0 or not dest.is_file():
        detail = (proc.stderr or proc.stdout or "").strip()[-500:]
        raise JobError(f"sheet build failed: {detail}", 400)
    rel = dest.name
    return {"study": name, "path": str(dest), "rel": rel, "bytes": dest.stat().st_size}


def sheet_bytes(name: str) -> tuple[bytes, str]:
    path = _study_file(name).parent / "comparison_sheet.png"
    if not path.is_file() or path.is_symlink() or not _inside(studies_root(), path):
        raise JobError("no comparison sheet; POST /hpo/studies/<name>/sheet first", 404)
    suffix = path.suffix.lower()
    if suffix not in _IMAGES:
        raise JobError("not an image", 404)
    return path.read_bytes(), _IMAGES[suffix]


def _row(name: str, doc: dict, mtime: float) -> dict:
    best = doc.get("best") if isinstance(doc.get("best"), dict) else {}
    pareto = doc.get("pareto") if isinstance(doc.get("pareto"), list) else []
    return {
        "name": name,
        "strategy": doc.get("strategy") if isinstance(doc.get("strategy"), str) else "",
        "evaluator": doc.get("evaluator") if isinstance(doc.get("evaluator"), str) else "",
        "updated_at": datetime.fromtimestamp(mtime, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_trials": doc.get("n_trials") if isinstance(doc.get("n_trials"), int) else 0,
        "n_failed": doc.get("n_failed") if isinstance(doc.get("n_failed"), int) else 0,
        "best_objective": _num(best.get("objective")),
        "pareto_n": len(pareto),
    }


def _best(best: dict | None) -> dict | None:
    if not best:
        return None
    return {
        "index": best.get("index") if isinstance(best.get("index"), int) else None,
        "objective": _num(best.get("objective")),
        "params": best.get("params") if isinstance(best.get("params"), dict) else {},
    }


def _importance(raw: object) -> list[dict]:
    if not isinstance(raw, dict):
        return []
    rows = []
    for key, value in raw.items():
        if not isinstance(key, str) or not isinstance(value, dict):
            continue
        rows.append(
            {
                "name": key,
                "eta2": _num(value.get("eta2")) or 0.0,
                "share": _num(value.get("share")) or 0.0,
                "p": _num(value.get("p")) if value.get("p") is not None else 1.0,
            }
        )
    rows.sort(key=lambda row: -float(row["eta2"]))
    return rows


def _study_root(name: str) -> Path:
    """The tree a study (and its trial images) must stay inside."""
    if name.startswith(workbench_bridge.PREFIX):
        hit = workbench_bridge.resolve(name)
        if hit is None:
            raise JobError("unknown study", 404)
        return hit[0]
    return studies_root()


def _study_file(name: str) -> Path:
    if not _NAME.fullmatch(name or ""):
        raise JobError("unknown study", 404)
    if name.startswith(workbench_bridge.PREFIX):
        path = _study_root(name) / "study.json"
        root = path.parent
    else:
        root = studies_root()
        path = root / name / "study.json"
    if not path.is_file() or path.is_symlink() or not _inside(root, path):
        raise JobError("unknown study", 404)
    return path


def _run_dir(name: str, index: int) -> Path | None:
    study = get_study(name)
    trial = next((row for row in study["trials"] if row["index"] == index), None)
    if trial is None:
        raise JobError("unknown trial", 404)
    raw = trial.get("run_dir") or ""
    if not raw:
        return None
    base = Path(raw)
    if not base.is_absolute():
        base = (_study_root(name) if name.startswith(workbench_bridge.PREFIX) else studies_root() / name) / base
    try:
        resolved = base.resolve()
    except OSError as exc:
        raise JobError("trial images are outside the studies root", 403) from exc
    if not _inside(_study_root(name) if name.startswith(workbench_bridge.PREFIX) else studies_root(), resolved):
        raise JobError("trial images are outside the studies root", 403)
    if not resolved.is_dir():
        return None
    return resolved


def _safe_file(base: Path, rel: str) -> Path:
    parts = Path(rel or "").parts
    if not rel or Path(rel).is_absolute() or ".." in parts or any("\\" in part for part in parts):
        raise JobError("bad path", 400)
    raw_path = base / rel
    if raw_path.is_symlink():
        raise JobError("not an image", 404)
    path = raw_path.resolve()
    if not _inside(base, path) or not path.is_file() or path.is_symlink():
        raise JobError("not an image", 404)
    if path.suffix.lower() not in _IMAGES:
        raise JobError("not an image", 404)
    return path


def _inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _read_json(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise JobError("study.json is unreadable", 400) from exc
    if not isinstance(doc, dict):
        raise JobError("study.json is not an object", 400)
    return doc


def _num(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)
