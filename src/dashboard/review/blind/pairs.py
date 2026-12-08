"""Blind pair review: the humans choose criteria and verdicts, the dashboard only records them.

A pack lives in ``game/build/art_samples/<pack>/`` (override the base with
``ROGUE_PLAY_PACKS``). ``public/pair_NN.png`` holds two images side by side.
``PRIVATE/mapping.csv`` says which candidate sat on which side. The dashboard never
reads PRIVATE before an explicit reveal, never returns another reviewer's
submitted picks, and never scores, ranks or approves anything.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import threading
from pathlib import Path

from src.dashboard.files import worktrees
from src.shared.errors import JobError

_PACK = re.compile(r"^[a-z0-9][a-z0-9-]{0,48}$")
_PAIR_FILE = re.compile(r"^pair_(\d{2,3})\.png$")
_PAIR_NO = re.compile(r"^\d{2,3}$")
_REVIEWER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}$")
CHOICES = ("left", "right", "neither", "cannot_tell")
BASELINE_MARK = "B0_v11"
_LOCK = threading.Lock()


def packs_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_PACKS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (worktrees.write_path() / "game" / "build" / "art_samples").resolve()


def _pack_dir(pack: str) -> Path:
    if not _PACK.fullmatch(pack or ""):
        raise JobError("invalid pack name")
    path = packs_root() / pack
    if not (path / "public").is_dir():
        raise JobError("unknown pack", 404)
    return path


def _slug(reviewer: str) -> str:
    if not _REVIEWER.fullmatch(reviewer or ""):
        raise JobError("reviewer name must be 1-40 letters, digits, spaces, dot, dash or underscore")
    return re.sub(r"[^a-z0-9]+", "-", reviewer.lower()).strip("-") or "reviewer"


def _reviews_dir(pack_dir: Path) -> Path:
    path = pack_dir / "reviews"
    path.mkdir(exist_ok=True)
    return path


def _pairs(pack_dir: Path) -> list[str]:
    out = []
    for item in sorted((pack_dir / "public").iterdir()):
        match = _PAIR_FILE.fullmatch(item.name)
        if match and item.is_file():
            out.append(match.group(1))
    return out


def _atomic_write(path: Path, data: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _load(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_packs() -> dict:
    root = packs_root()
    names = sorted(p.name for p in root.iterdir() if p.is_dir() and _PACK.fullmatch(p.name) and (p / "public").is_dir()) if root.is_dir() else []
    return {"packs": names}


def pack_info(pack: str) -> dict:
    pack_dir = _pack_dir(pack)
    reviews = _reviews_dir(pack_dir)
    reviewers = []
    for item in sorted(reviews.glob("*.json")):
        if item.name == "reveal.json":
            continue
        data = _load(item) or {}
        reviewers.append({"name": data.get("reviewer", item.stem), "submitted": bool(data.get("submitted"))})
    return {
        "pack": pack,
        "pairs": _pairs(pack_dir),
        "reviewers": reviewers,
        "revealed": (reviews / "reveal.json").is_file(),
        "choices": list(CHOICES),
    }


def pair_image(pack: str, number: str) -> bytes:
    if not _PAIR_NO.fullmatch(number or ""):
        raise JobError("invalid pair number")
    path = _pack_dir(pack) / "public" / f"pair_{number}.png"
    if not path.is_file():
        raise JobError("unknown pair", 404)
    return path.read_bytes()


def get_review(pack: str, reviewer: str) -> dict:
    pack_dir = _pack_dir(pack)
    data = _load(_reviews_dir(pack_dir) / f"{_slug(reviewer)}.json")
    if data is None:
        return {"reviewer": reviewer, "exists": False, "submitted": False, "criteria": [], "picks": {}}
    if data.get("submitted"):
        # a submitted review is sealed: others (and the page) only learn that it exists
        return {"reviewer": data.get("reviewer", reviewer), "exists": True, "submitted": True}
    return {**data, "exists": True}


def _clean_picks(pack_dir: Path, picks: object) -> dict:
    if not isinstance(picks, dict):
        raise JobError("picks must be an object")
    valid = set(_pairs(pack_dir))
    cleaned = {}
    for number, entry in picks.items():
        if number not in valid or not isinstance(entry, dict):
            raise JobError(f"unknown pair {number!r}")
        choice = entry.get("choice")
        if choice not in CHOICES:
            raise JobError(f"pair {number}: choice must be one of {', '.join(CHOICES)}")
        per = entry.get("criteria") or {}
        if not isinstance(per, dict):
            raise JobError(f"pair {number}: criteria must be an object")
        per_clean = {}
        for key, value in per.items():
            if value not in CHOICES:
                raise JobError(f"pair {number}: criterion choice must be one of {', '.join(CHOICES)}")
            per_clean[str(key)[:80]] = value
        cleaned[number] = {"choice": choice, "note": str(entry.get("note") or "")[:2000], "criteria": per_clean}
    return cleaned


def save_review(pack: str, reviewer: str, criteria: object, picks: object, submit: bool) -> dict:
    pack_dir = _pack_dir(pack)
    slug = _slug(reviewer)
    if not isinstance(criteria, list) or any(not isinstance(c, str) for c in criteria):
        raise JobError("criteria must be a list of text")
    with _LOCK:
        reviews = _reviews_dir(pack_dir)
        if (reviews / "reveal.json").is_file():
            raise JobError("pack already revealed; picks are locked", 409)
        path = reviews / f"{slug}.json"
        existing = _load(path)
        if existing and existing.get("submitted"):
            raise JobError("this review was submitted and is locked", 409)
        data = {
            "reviewer": reviewer,
            "criteria": [c.strip()[:200] for c in criteria if c.strip()][:20],
            "picks": _clean_picks(pack_dir, picks),
            "submitted": bool(submit),
        }
        if submit:
            missing = [n for n in _pairs(pack_dir) if n not in data["picks"]]
            if missing:
                raise JobError(f"answer every pair before submitting (missing {', '.join(missing)})")
        _atomic_write(path, data)
    return {"reviewer": reviewer, "submitted": bool(submit), "answered": len(data["picks"])}


def _mapping(pack_dir: Path) -> dict[str, dict[str, dict]]:
    path = pack_dir / "PRIVATE" / "mapping.csv"
    if not path.is_file():
        raise JobError("this pack has no private mapping", 404)
    by_pair: dict[str, dict[str, dict]] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            match = re.fullmatch(r"Pair (\d+)", row.get("pair", ""))
            if not match:
                continue
            number = f"{int(match.group(1)):02d}"
            side = "left" if row.get("cell") == "L" else "right"
            by_pair.setdefault(number, {})[side] = row
    return by_pair


def _is_baseline(row: dict) -> bool:
    return BASELINE_MARK in Path(row.get("source", "")).name


def reveal(pack: str, confirm: bool) -> dict:
    if confirm is not True:
        raise JobError("reveal needs confirm=true; picks lock when the pack is revealed")
    pack_dir = _pack_dir(pack)
    with _LOCK:
        reviews = _reviews_dir(pack_dir)
        files = [p for p in sorted(reviews.glob("*.json")) if p.name != "reveal.json"]
        loaded = [_load(p) or {} for p in files]
        if not loaded:
            raise JobError("no reviews yet; nothing to reveal")
        waiting = [d.get("reviewer", "?") for d in loaded if not d.get("submitted")]
        if waiting:
            raise JobError("submit these reviews first: " + ", ".join(waiting), 409)
        mapping = _mapping(pack_dir)
        pair_rows = []
        counts: dict[str, dict[str, int]] = {}
        per_reviewer: dict[str, dict[str, dict[str, int]]] = {}
        for number in sorted(mapping):
            sides = mapping[number]
            if set(sides) != {"left", "right"}:
                raise JobError(f"mapping for pair {number} is incomplete")
            base_side = next((s for s, r in sides.items() if _is_baseline(r)), None)
            cand_side = "right" if base_side == "left" else "left"
            cand = sides.get(cand_side, {})
            variant = cand.get("variant") or Path(cand.get("source", "")).stem
            seed = cand.get("seed", "")
            pair_rows.append({"pair": number, "left_is": "baseline" if base_side == "left" else "candidate",
                              "variant": variant, "seed": seed})
            for data in loaded:
                choice = (data.get("picks", {}).get(number) or {}).get("choice")
                if choice is None:
                    continue
                if choice in ("left", "right"):
                    label = "baseline" if choice == base_side else "candidate"
                else:
                    label = choice
                for bucket in (counts.setdefault(variant, {}), per_reviewer.setdefault(data["reviewer"], {}).setdefault(variant, {})):
                    bucket[label] = bucket.get(label, 0) + 1
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["pair", "variant", "seed", "left_is"] + [f"{d['reviewer']}_choice" for d in loaded]
                        + [f"{d['reviewer']}_note" for d in loaded])
        for row in pair_rows:
            n = row["pair"]
            writer.writerow([n, row["variant"], row["seed"], row["left_is"]]
                            + [(d["picks"].get(n) or {}).get("choice", "") for d in loaded]
                            + [(d["picks"].get(n) or {}).get("note", "") for d in loaded])
        result = {"pack": pack, "pairs": pair_rows, "counts": counts, "per_reviewer": per_reviewer,
                  "reviewers": [d["reviewer"] for d in loaded], "csv": out.getvalue(),
                  "note": "counts only: how often each side was picked; no ranking or verdict"}
        (reviews / "reveal.csv").write_text(out.getvalue(), encoding="utf-8")
        _atomic_write(reviews / "reveal.json", {"revealed": True, "reviewers": result["reviewers"]})
    return result
