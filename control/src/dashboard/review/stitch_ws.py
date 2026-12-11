"""Dashboard Stitch workspace routes (overseer-only; ASP sidecars from #205).

``GET /stitch/workspace?path=`` reads the ``poses`` / ``match_graph`` /
``adjustments`` sidecars next to a stitched panorama.
``POST /stitch/adjustments`` writes a NEW ``*_adjustments_vN.json`` (never
overwrites the original or an earlier version). ``POST /stitch/rerun`` runs the
pipeline's ``apply-adjustments`` CLI, which composites to the lowest unused
``{stem}_stitch{N}.png`` and never overwrites. Like extract.py this module is
stdlib-only: all pixel work is a subprocess ``python -m pipeline.src.anim``.

Path rules: a path must resolve under ``$ROGUE_PLAY_DATA`` or under the
``out_dir`` of a stitch job in the job store, and never under the forbidden
output roots (``~/Downloads/Data``, ``Rogue-Play-Datasets``, ``game/``).
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from src.dashboard.review import extract as _extract
from src.shared.errors import JobError
from src.shared.paths import data_root
from src.supervise.broker import pipeline_command

_CLI_TIMEOUT = 600
_SIDECAR = re.compile(r"^(?P<stem>.+?)_(?:poses|match_graph|adjustments(?:_v\d+)?)\.json$")
_BARE = {"poses.json", "match_graph.json", "adjustments.json"}
_ADJ_FILE = re.compile(r"^(?:.+_)?adjustments(?:_v\d+)?\.json$")
_MAX_OFFSET = 100000.0


def _json_path(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _allowed_roots() -> list[Path]:
    roots = [data_root()]
    try:
        for job in _extract._job_store().list(limit=None):
            if job.get("kind") != "stitch":
                continue
            out_dir = str((job.get("payload") or {}).get("out_dir") or "").strip()
            if out_dir:
                roots.append(Path(out_dir).expanduser().resolve())
    except Exception:  # job store unavailable: fall back to the data root only
        pass
    return roots


def _check_dir(path: Path) -> None:
    _extract._check_out_arg(str(path.parent))
    for root in _allowed_roots():
        if path == root or root in path.parents:
            return
    raise JobError("path is not under ROGUE_PLAY_DATA or a stitch job output folder", 403)


def _output_for(value: object) -> Path:
    raw = str(value or "").strip()
    if not raw:
        raise JobError("path is required")
    path = Path(raw).expanduser().resolve()
    if path.suffix.lower() == ".json":
        if path.name in _BARE:
            path = path.with_name("panorama.png")
        else:
            match = _SIDECAR.fullmatch(path.name)
            if not match:
                raise JobError("not a stitch sidecar name")
            path = path.with_name(match.group("stem") + ".png")
    elif path.suffix.lower() != ".png":
        raise JobError("path must be a stitched .png output or one of its .json sidecars")
    _check_dir(path)
    if not path.is_file():
        raise JobError("stitched output not found", 404)
    return path


def _sidecar(output: Path, kind: str) -> Path:
    if output.name == "panorama.png":
        return output.with_name(f"{kind}.json")
    return output.with_name(f"{output.stem}_{kind}.json")


def workspace(path: object) -> dict:
    output = _output_for(path)
    poses_p, graph_p, adj_p = (_sidecar(output, k) for k in ("poses", "match_graph", "adjustments"))
    poses, graph, adjustments = _json_path(poses_p), _json_path(graph_p), _json_path(adj_p)
    if graph is None:
        # Re-run outputs link back to the source stitch's match graph instead of copying it.
        for doc in (poses, adjustments):
            link = doc.get("match_graph_path") if isinstance(doc, dict) else None
            if not link:
                continue
            cand = Path(str(link)).expanduser().resolve()
            try:
                _check_dir(cand)
            except JobError:
                continue
            graph = _json_path(cand)
            if graph is not None:
                graph_p = cand
                break
    if poses is None and graph is None and adjustments is None:
        raise JobError("no ASP sidecars next to this output", 404)
    inputs: list[str] = []
    if isinstance(adjustments, dict):
        inputs = [str(f.get("path") or "") for f in adjustments.get("frames") or [] if isinstance(f, dict)]
    elif isinstance(graph, dict):
        inputs = [str(n.get("path") or "") for n in graph.get("nodes") or [] if isinstance(n, dict)]
    versions = sorted(p.name for p in output.parent.glob(f"{adj_p.stem}_v*.json"))
    return {
        "output_path": str(output),
        "poses_path": str(poses_p) if poses is not None else None,
        "match_graph_path": str(graph_p) if graph is not None else None,
        "adjustments_path": str(adj_p) if adjustments is not None else None,
        "adjustment_versions": versions,
        "poses": poses,
        "match_graph": graph,
        "adjustments": adjustments,
        "inputs": inputs,
    }


def _number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise JobError(f"{field} must be a finite number")
    return float(value)


def _apply_edits(doc: dict, edits: dict) -> dict:
    frames = doc.get("frames")
    if not isinstance(frames, list) or not frames:
        raise JobError("adjustments file has no frames", 400)
    per_frame = edits.get("frames") or {}
    if isinstance(per_frame, list):
        per_frame = {str(row.get("index")): row for row in per_frame if isinstance(row, dict)}
    if not isinstance(per_frame, dict):
        raise JobError("adjustments.frames must be an object keyed by frame index")
    for key, row in per_frame.items():
        if not isinstance(row, dict) or not str(key).isdigit() or int(key) >= len(frames):
            raise JobError(f"unknown frame index {key!r}")
        entry = frames[int(key)]
        for field in ("dtx", "dty"):
            if field in row:
                val = _number(row[field], field)
                if abs(val) > _MAX_OFFSET:
                    raise JobError(f"{field} out of range")
                entry[field] = val
        if "dscale" in row:
            entry["dscale"] = _number(row["dscale"], "dscale")
        if "enabled" in row:
            if not isinstance(row["enabled"], bool):
                raise JobError("enabled must be a boolean")
            entry["enabled"] = row["enabled"]
        if "note" in row:
            entry["note"] = str(row["note"])[:500]
    for i, entry in enumerate(frames):
        if not 0.05 <= float(entry["base_scale"]) + float(entry["dscale"]) <= 20.0:
            raise JobError(f"frame {i}: scale must stay within 0.05..20")
    if not any(f.get("enabled") for f in frames):
        raise JobError("at least one frame must stay enabled")
    disabled = edits.get("disabled_edges")
    if disabled is not None:
        pairs: list[list[int]] = []
        for pair in disabled if isinstance(disabled, list) else [None]:
            ok = (isinstance(pair, (list, tuple)) and len(pair) == 2
                  and all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(frames) for v in pair))
            if not ok:
                raise JobError("disabled_edges must be a list of [src_index, dst_index] pairs")
            pairs.append([int(pair[0]), int(pair[1])])
        doc["disabled_edges"] = pairs
    return doc


def write_adjustments(body: dict) -> dict:
    output = _output_for(body.get("output_path"))
    edits = body.get("adjustments")
    if not isinstance(edits, dict):
        raise JobError("adjustments object is required")
    base_path = _sidecar(output, "adjustments")
    doc = _json_path(base_path)
    if not isinstance(doc, dict):
        raise JobError("no adjustments sidecar next to this output", 404)
    doc = _apply_edits(doc, edits)
    doc["source_adjustments_path"] = str(base_path)
    n = 2
    while True:
        target = base_path.with_name(f"{base_path.stem}_v{n}.json")
        try:
            with open(target, "x", encoding="utf-8") as fh:  # exclusive: never overwrite
                fh.write(json.dumps(doc, indent=2) + "\n")
            break
        except FileExistsError:
            n += 1
    return {
        "adjustments_path": str(target),
        "version": n,
        "output_path": str(output),
        "disabled_edges": doc.get("disabled_edges", []),
        # apply-adjustments re-composites from poses; it does not re-solve the graph.
        "edge_disables_applied": False,
    }


def rerun(body: dict) -> dict:
    raw = str(body.get("adjustments_path") or "").strip()
    if not raw:
        raise JobError("adjustments_path is required")
    adj = Path(raw).expanduser().resolve()
    if not _ADJ_FILE.fullmatch(adj.name):
        raise JobError("adjustments_path must be an adjustments .json file")
    _check_dir(adj)
    if not adj.is_file():
        raise JobError("adjustments file not found", 404)
    result = _extract._cli(
        ["apply-adjustments", str(adj), "--out-dir", str(adj.parent)],
        command=[pipeline_command()[0], "-m", "pipeline.src.anim",
                 "apply-adjustments", str(adj), "--out-dir", str(adj.parent)],
        timeout=_CLI_TIMEOUT,
    )
    return result
