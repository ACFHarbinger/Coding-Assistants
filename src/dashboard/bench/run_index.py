"""W1-4: stdlib SQLite cross-run index over the research runs root (Bench Lab).

One SQLite file at ``$ROGUE_PLAY_DATA/research/run_index.sqlite`` holding every run
dir's ``run_meta.json``/``config.json``/``config_diff.json``/score scalars/sheet flag
plus one row per generated image. Rebuilt atomically (temp file + rename); the runs
root stays the source of truth. Names are validated and every read is confined to the
runs root; anything with "key" in the name is refused (de-anonymisation keys are never
read or indexed).

Runs recorded by the workbench launcher (``<data>/workbench/runs``) are indexed as
``kind: "workbench"`` rows named ``wb-<id>``. The index keeps their ``dry_run: true``
placeholders, but ``summary`` and ``list_runs`` hide them unless ``include_dry_runs``
(route flag ``include_dry_runs=1``); ``run_detail`` serves any run by exact name.
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bench import runs as bench_runs
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.research import runs as rr
from src.shared.errors import JobError
from src.shared.paths import data_root

SCHEMA = "rp-run-index@1"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (
    name TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    base TEXT,
    ref_split TEXT, tier TEXT,
    created_at TEXT, dry_run INTEGER,
    n_shots INTEGER, seeds TEXT,
    config TEXT, config_diff TEXT,
    scores TEXT,
    has_sheet INTEGER, has_annotations INTEGER,
    n_images INTEGER
);
CREATE TABLE IF NOT EXISTS images (
    run TEXT NOT NULL, shot TEXT NOT NULL, seed INTEGER, file TEXT NOT NULL,
    og_ref TEXT, elapsed_s REAL,
    PRIMARY KEY (run, file)
);
CREATE INDEX IF NOT EXISTS images_run ON images(run);
"""


def index_path() -> Path:
    return data_root() / "research" / "run_index.sqlite"


def _clean_name(name: str) -> str:
    if not rr._RUN_NAME.fullmatch(name or "") or "key" in name.lower():
        raise JobError("invalid run name", 404)
    return name


def _scan_run(run: Path) -> dict:
    meta = bench_runs.run_meta(run)
    config = rr._load_json(run / "config.json")
    config_diff = rr._load_json(run / "config_diff.json")
    scores = {key: bench_runs.scalars(score) for key, score in bench_runs.score_files(run).items()}
    images = []
    if meta is not None:
        for rec in meta.get("images") or []:
            if not isinstance(rec, dict) or not isinstance(rec.get("file"), str):
                continue
            file = Path(rec["file"]).name
            if not file or "key" in file.lower():
                continue
            seed = rec.get("seed")
            images.append({
                "shot": str(rec.get("shot") or Path(file).stem)[:64],
                "seed": seed if isinstance(seed, int) and not isinstance(seed, bool) else None,
                "file": file[:160],
                "og_ref": rec.get("og_ref") if isinstance(rec.get("og_ref"), str) and "key" not in rec["og_ref"].lower() else None,
                "elapsed_s": rec.get("elapsed_s") if isinstance(rec.get("elapsed_s"), (int, float)) else None,
            })
    elif (run / "images").is_dir():
        for name in rr._pngs(rr._images_dir(run)):
            if "key" in name.lower():
                continue
            m = bench_runs._SEED_FILE.fullmatch(name)
            images.append({"shot": m.group("shot") if m else name, "seed": int(m.group("seed")) if m else None,
                           "file": name, "og_ref": None, "elapsed_s": None})
    seeds = meta.get("seeds") if meta else None
    return {
        "name": run.name,
        "kind": "benchmark" if meta is not None else "style_lab",
        "base": bench_runs.base_run(meta) if meta else None,
        "ref_split": meta.get("ref_split") if meta else None,
        "tier": meta.get("tier") if meta else None,
        "created_at": meta.get("created_at") if meta and isinstance(meta.get("created_at"), str) else None,
        "dry_run": bool(meta.get("dry_run")) if meta else False,
        "n_shots": len(meta.get("shots") or []) if meta else len({i["shot"] for i in images}),
        "seeds": json.dumps([s for s in seeds if isinstance(s, int) and not isinstance(s, bool)]) if isinstance(seeds, list) else None,
        "config": json.dumps(config) if isinstance(config, dict) else None,
        "config_diff": json.dumps(config_diff) if isinstance(config_diff, dict) else None,
        "scores": json.dumps(scores),
        "has_sheet": int((run / "contact_sheet.jpg").is_file() and bench_runs._no_symlinks(run / "contact_sheet.jpg", run)),
        "has_annotations": int((run / "annotations.json").is_file()),
        "n_images": len(images),
        "images": images,
    }


_NOT_DRY_PLACEHOLDER = "NOT (kind = 'workbench' AND dry_run = 1)"


def _scan_workbench(name: str, run: Path, rec: dict) -> dict:
    config = rr._load_json(run / "config.json")
    scores = {key: bench_runs.scalars(score) for key, score in bench_analytics._style_lab_scores(run).items()}
    created = rec.get("created_at")
    return {
        "name": name, "kind": "workbench", "base": None, "ref_split": None, "tier": None,
        "created_at": created if isinstance(created, str) else None,
        "dry_run": bool(rec.get("dry_run")), "n_shots": 0, "seeds": None,
        "config": json.dumps(config) if isinstance(config, dict) else None,
        "config_diff": None, "scores": json.dumps(scores), "has_sheet": 0, "has_annotations": 0,
        "n_images": 0, "images": [],
    }


def rebuild() -> dict:
    """Rescan the runs root into a fresh SQLite index (atomic replace). Returns counts."""
    root = rr.runs_root()
    rows = []
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.is_dir() and rr._RUN_NAME.fullmatch(child.name) and "key" not in child.name.lower():
                try:
                    rows.append(_scan_run(child))
                except OSError:
                    continue
    for wb_name, wb_path, wb_rec in workbench_bridge.iter_runs(include_dry_runs=True, exclude_roots=(root,)):
        rows.append(_scan_workbench(wb_name, wb_path, wb_rec))
    path = index_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".sqlite")
    os.close(fd)
    try:
        con = sqlite3.connect(tmp)
        try:
            con.executescript(_SCHEMA_SQL)
            con.execute("INSERT OR REPLACE INTO meta VALUES ('schema', ?)", (SCHEMA,))
            for row in rows:
                images = row.pop("images")
                con.execute(
                    "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (row["name"], row["kind"], row["base"], row["ref_split"], row["tier"], row["created_at"],
                     int(row["dry_run"]), row["n_shots"], row["seeds"], row["config"], row["config_diff"],
                     row["scores"], row["has_sheet"], row["has_annotations"], row["n_images"]))
                con.executemany(
                    "INSERT OR REPLACE INTO images VALUES (?,?,?,?,?,?)",
                    [(row["name"], i["shot"], i["seed"], i["file"], i["og_ref"], i["elapsed_s"]) for i in images])
            con.commit()
        finally:
            con.close()
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return {"runs": len(rows), "images": sum(r["n_images"] for r in rows), "path": str(path)}


def _connect() -> sqlite3.Connection:
    path = index_path()
    if not path.is_file():
        rebuild()
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def summary(include_dry_runs: bool = False) -> dict:
    """Counts over the index; workbench dry-run placeholders only with ``include_dry_runs``."""
    cond = "1" if include_dry_runs else _NOT_DRY_PLACEHOLDER
    con = _connect()
    try:
        meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        runs = con.execute(f"SELECT COUNT(*) AS n FROM runs WHERE {cond}").fetchone()["n"]
        images = con.execute(
            f"SELECT COUNT(*) AS n FROM images WHERE run IN (SELECT name FROM runs WHERE {cond})").fetchone()["n"]
        by_kind = {r["kind"]: r["n"] for r in con.execute(
            f"SELECT kind, COUNT(*) AS n FROM runs WHERE {cond} GROUP BY kind")}
        return {"schema": meta.get("schema"), "runs": runs, "images": images, "by_kind": by_kind, "path": str(index_path())}
    finally:
        con.close()


def list_runs(limit: int = 500, include_dry_runs: bool = False) -> dict:
    """Indexed runs; each row has ``source`` (``workbench`` or ``research``). Workbench
    dry-run placeholders are hidden unless ``include_dry_runs``."""
    cond = "1" if include_dry_runs else _NOT_DRY_PLACEHOLDER
    con = _connect()
    try:
        rows = con.execute(
            "SELECT name, kind, base, ref_split, tier, created_at, dry_run, n_shots, seeds, scores, "
            f"has_sheet, has_annotations, n_images FROM runs WHERE {cond} ORDER BY name LIMIT ?",
            (max(1, min(limit, 5000)),)).fetchall()
        return {"runs": [{**dict(r), "source": workbench_bridge.SOURCE if r["kind"] == "workbench" else "research"}
                         for r in rows]}
    finally:
        con.close()


def _load_scores(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def run_detail(name: str) -> dict:
    name = _clean_name(name)
    con = _connect()
    try:
        row = con.execute("SELECT * FROM runs WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise JobError("unknown run", 404)
        images = con.execute(
            "SELECT shot, seed, file, og_ref, elapsed_s FROM images WHERE run = ? ORDER BY shot, seed, file",
            (name,)).fetchall()
        data = dict(row)
        scores = _load_scores(data.get("scores"))
        base = data.get("base")
        diff_vs_base = None
        if base:
            brow = con.execute("SELECT name, scores FROM runs WHERE name = ?", (base,)).fetchone()
            if brow is not None:
                base_scores = _load_scores(brow["scores"])
                deltas = {}
                for key in sorted(set(scores) & set(base_scores)):
                    deltas[key] = {m: round(scores[key][m] - base_scores[key][m], 6)
                                   for m in scores[key] if m in base_scores[key]}
                diff_vs_base = {"base": base, "deltas": deltas}
        return {
            "run": {**{k: v for k, v in data.items() if k not in ("config", "scores")},
                    "source": workbench_bridge.SOURCE if data.get("kind") == "workbench" else "research"},
            "seeds": json.loads(data["seeds"]) if data.get("seeds") else [],
            "config": json.loads(data["config"]) if data.get("config") else None,
            "config_diff": json.loads(data["config_diff"]) if data.get("config_diff") else None,
            "scores": scores,
            "images": [dict(i) for i in images],
            "compare_vs_base": diff_vs_base,
        }
    finally:
        con.close()
