"""Bench Lab step 2: defect annotations, one JSON sidecar per run (``annotations.json``).

Schema ``rp-bench-annotations@1``::

    {"schema": "rp-bench-annotations@1", "run": "<name>", "updated_at": "<iso>",
     "labels": ["anatomy", ...],                     # the vocabulary in use
     "items": [{"id": "a1b2c3d4", "image": {"kind": "gen", "file": "dev1_cap_s101.png"},
                "shape": "bbox" | "polyline" | "point",
                "points": [[x, y], ...],             # normalised 0..1, image space
                "label": "hands", "defect": "extra finger", "severity": 1 | 2 | 3,
                "note": "", "author": "overseer", "created_at": "<iso>"}]}

``image`` is ``{"kind": "gen", "file": <png in the run>}`` or ``{"kind": "og", "shot": <shot>}``.
A bbox has 2 points (corners), a polyline 2..256, a point 1. ``PUT`` replaces the whole
list (the dashboard sends what it shows), validated item by item; nothing is written on
a refusal. Writes are atomic (temp file + rename) and overseer-only (``/research/`` writes).
"""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
import threading
import time
from pathlib import Path

from pipeline.src.core import contracts

from src.dashboard.bench import runs as bench_runs
from src.dashboard.research import runs as rr
from src.shared.errors import JobError

SCHEMA = "rp-bench-annotations@1"
FILE = "annotations.json"
DEFAULT_LABELS = ("anatomy", "hands", "face", "eyes", "hair", "outfit", "lineart", "colour", "lighting",
                  "background", "artifact", "style-drift", "composition", "other")
MAX_ITEMS = 2000
MAX_POINTS = 256
SHAPES = {"bbox": (2, 2), "polyline": (2, MAX_POINTS), "point": (1, 1)}
_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_WORD = re.compile(r"^[A-Za-z0-9 _.,:;!?()'/+-]{1,64}$")
_ISO_TS = re.compile(r"^[0-9T:.+-Z]{10,32}$")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SAVE_LOCK = threading.Lock()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _empty(name: str) -> dict:
    return {"schema": SCHEMA, "run": name, "updated_at": None, "labels": list(DEFAULT_LABELS), "items": []}


def load(name: str) -> dict:
    run = rr.run_dir(name)
    data = rr._load_json(run / FILE)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("items"), list):
        return _empty(name)
    data["run"] = name
    if not isinstance(data.get("labels"), list):
        data["labels"] = list(DEFAULT_LABELS)
    return data


def _images(run_name: str) -> tuple[set[str], set[str]]:
    """(generated png names, shots with OG frames) a run's annotations may point at."""
    data = bench_runs.compare(run_name)
    files = {v["file"] for s in data["shots"] for v in s["variants"] if v.get("file") and v.get("exists", True)}
    shots = {s["shot"] for s in data["shots"] if s.get("og")}
    return files, shots


def _text(value, field: str, *, required: bool, limit: int = 64, pattern: re.Pattern | None = _WORD) -> str:
    if value is None or value == "":
        if required:
            raise JobError(f"{field} is required", 400)
        return ""
    if not isinstance(value, str) or len(value) > limit or _CTRL.search(value):
        raise JobError(f"bad {field}", 400)
    if pattern is not None and not pattern.fullmatch(value):
        raise JobError(f"bad {field}", 400)
    return value


def _item(raw, files: set[str], shots: set[str], index: int) -> dict:
    where = f"item {index}"
    if not isinstance(raw, dict):
        raise JobError(f"{where}: not an object", 400)
    image = raw.get("image")
    if not isinstance(image, dict):
        raise JobError(f"{where}: image must be {{kind, file|shot}}", 400)
    if image.get("kind") == "gen" and image.get("file") in files:
        img = {"kind": "gen", "file": image["file"]}
    elif image.get("kind") == "og" and image.get("shot") in shots:
        img = {"kind": "og", "shot": image["shot"]}
    else:
        raise JobError(f"{where}: image is not in this run", 400)
    shape = raw.get("shape")
    if shape not in SHAPES:
        raise JobError(f"{where}: shape must be bbox, polyline or point", 400)
    pts = raw.get("points")
    lo, hi = SHAPES[shape]
    if not isinstance(pts, list) or not lo <= len(pts) <= hi:
        raise JobError(f"{where}: {shape} needs {lo}..{hi} points", 400)
    points = []
    for p in pts:
        if (not isinstance(p, list) or len(p) != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1 for v in p)):
            raise JobError(f"{where}: points are [x, y] in 0..1", 400)
        points.append([round(float(p[0]), 5), round(float(p[1]), 5)])
    if shape == "bbox" and (points[0][0] == points[1][0] or points[0][1] == points[1][1]):
        raise JobError(f"{where}: empty bbox", 400)
    severity = raw.get("severity", 2)
    if isinstance(severity, bool) or severity not in (1, 2, 3):
        raise JobError(f"{where}: severity must be 1, 2 or 3", 400)
    raw_id = raw.get("id")
    if raw_id is None or raw_id == "":
        item_id = os.urandom(4).hex()
    elif not isinstance(raw_id, str) or not _ID.fullmatch(raw_id):
        raise JobError(f"{where}: bad id", 400)
    else:
        item_id = raw_id
    raw_author = raw.get("author")
    if raw_author is None or raw_author == "":
        author = "overseer"
    else:
        author = _text(raw_author, "author", required=True)
    raw_ts = raw.get("created_at")
    if raw_ts is None or raw_ts == "":
        created_at = _now()
    elif isinstance(raw_ts, str) and _ISO_TS.fullmatch(raw_ts):
        created_at = raw_ts
    else:
        raise JobError(f"{where}: bad created_at", 400)
    return {"id": item_id, "image": img, "shape": shape, "points": points,
            "label": _text(raw.get("label"), "label", required=True),
            "defect": _text(raw.get("defect"), "defect", required=False),
            "severity": severity,
            "note": _text(raw.get("note"), "note", required=False, limit=500, pattern=None),
            "author": author,
            "created_at": created_at}


def save(name: str, body: dict) -> dict:
    run = rr.run_dir(name)
    if not isinstance(body, dict) or not isinstance(body.get("items"), list):
        raise JobError("body must be {items: [...]}", 400)
    if len(body["items"]) > MAX_ITEMS:
        raise JobError(f"at most {MAX_ITEMS} annotations per run", 400)
    files, shots = _images(name)
    items = [_item(raw, files, shots, i) for i, raw in enumerate(body["items"])]
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise JobError("annotation ids must be unique", 400)
    with _SAVE_LOCK:
        labels = body.get("labels")
        if labels is None:
            labels = load(name)["labels"]
        if not isinstance(labels, list) or len(labels) > 64:
            raise JobError("labels must be a list (up to 64)", 400)
        labels = [_text(lbl, "label", required=True) for lbl in labels]
        data = {"schema": SCHEMA, "run": name, "updated_at": _now(), "labels": labels, "items": items}
        issues = contracts.validate(data, SCHEMA)  # the shared rp-bench-annotations@1 contract
        if issues:
            raise JobError("annotations refused: " + "; ".join(str(i) for i in issues[:5]), 400)
        fd, tmp = tempfile.mkstemp(prefix=".annotations.", suffix=".json", dir=run)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=1, allow_nan=False)
                fh.write("\n")
            os.replace(tmp, run / FILE)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
    return data


def counts(run: Path) -> dict[str, int]:
    """``{png name or "og:<shot>": n}`` for the compare view and analytics."""
    data = rr._load_json(run / FILE)
    out: dict[str, int] = {}
    if isinstance(data, dict) and data.get("schema") == SCHEMA:
        for it in data.get("items") or []:
            img = it.get("image") if isinstance(it, dict) else None
            if not isinstance(img, dict):
                continue
            if img.get("kind") == "gen" and isinstance(img.get("file"), str):
                key = img["file"]
            elif img.get("kind") == "og" and isinstance(img.get("shot"), str) and img["shot"]:
                key = f"og:{img['shot']}"
            else:
                continue
            out[key] = out.get(key, 0) + 1
    return out


def label_counts(run: Path) -> dict[str, int]:
    data = rr._load_json(run / FILE)
    out: dict[str, int] = {}
    if isinstance(data, dict) and data.get("schema") == SCHEMA:
        for it in data.get("items") or []:
            if isinstance(it, dict) and isinstance(it.get("label"), str):
                out[it["label"]] = out.get(it["label"], 0) + 1
    return out
