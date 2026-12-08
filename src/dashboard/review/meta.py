"""Overseer metadata for Review items: manual overrides on top of automatic data.

Fields: ``characters``, ``series``, ``concepts``, ``tags``, ``labels`` (lists or a
string), ``tier`` (T0/T1/T2) and ``note``. Every field is optional. A value the
overseer saves is a manual override and always wins over the automatic one; leaving a
field out of a save resets it to automatic.

Storage follows the verdict log: ``$ROGUE_PLAY_DATA/media/meta.jsonl``, append-only,
one row per save holding the full set of overrides for that item, tagged with the
worktree (none for the out-of-repo ``outfits`` root). The newest row per item wins.

Automatic data comes from the outfit-mining curated index (``curated/index.json``)
and the batch manifests (``batches/*/batch.json``) under the ``outfits`` root. When
an item maps to a curated record, a save (or ``meta sync``) exports every overseer
override to ``curated/overrides.json`` and runs the curated sync script so
``curated_query.py`` sees the manual values first. The dashboard never writes a verdict
or a metadata value on its own.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from src.dashboard.review import media
from src.shared.errors import JobError
from src.shared.paths import data_root

FIELDS = ("characters", "series", "concepts", "tags", "labels", "tier", "note")
LIST_FIELDS = {"characters", "concepts", "tags", "labels"}
TIERS = ("T0", "T1", "T2")
_LIST_MAX = {"characters": 20, "concepts": 20, "tags": 80, "labels": 40}
_ITEM_MAX = 80
_SERIES_MAX = 120
_NOTE_MAX = 2000
_AUTO_TAGS = 25
_SUGGEST_MAX = 500
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_SYNC_TIMEOUT = 60


# ---------------------------------------------------------------- storage

def _log() -> Path:
    path = data_root() / "media" / "meta.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _read_log() -> list[dict]:
    path = _log()
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("overrides"), dict):
            rows.append(row)
    return rows


def _clean_rel(rel: str) -> str:
    return "/".join(p for p in (rel or "").split("/") if p)


def _latest() -> dict[tuple[str, str, str], dict]:
    out: dict[tuple[str, str, str], dict] = {}
    for row in _read_log():
        out[(str(row.get("root") or ""), str(row.get("worktree") or ""), _clean_rel(str(row.get("path") or "")))] = row
    return out


def _clean_text(value: object, limit: int, field: str) -> str:
    if not isinstance(value, str):
        raise JobError(f"{field} must be text")
    text = " ".join(_CTRL.sub(" ", value).split())
    if len(text) > limit:
        raise JobError(f"{field} is too long (max {limit})")
    return text


def normalize(overrides: object) -> dict[str, Any]:
    """Validate an overrides object. Unknown fields are refused; lists are de-duplicated."""
    if overrides is None:
        return {}
    if not isinstance(overrides, dict):
        raise JobError("overrides must be an object")
    out: dict[str, Any] = {}
    for field, value in overrides.items():
        if field not in FIELDS:
            raise JobError(f"unknown metadata field: {field}")
        if field in LIST_FIELDS:
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list):
                raise JobError(f"{field} must be a list")
            items: list[str] = []
            seen: set[str] = set()
            for entry in value:
                text = _clean_text(entry, _ITEM_MAX, field)
                if text and text.lower() not in seen:
                    seen.add(text.lower())
                    items.append(text)
            if len(items) > _LIST_MAX[field]:
                raise JobError(f"too many {field} (max {_LIST_MAX[field]})")
            out[field] = items
        elif field == "tier":
            text = _clean_text(value, 4, field).upper()
            if text not in TIERS:
                raise JobError("tier must be T0, T1 or T2")
            out[field] = text
        elif field == "series":
            out[field] = _clean_text(value, _SERIES_MAX, field)
        else:
            if not isinstance(value, str):
                raise JobError("note must be text")
            note = _CTRL.sub(lambda m: m.group(0) if m.group(0) in "\n\t" else " ", value).strip()
            if len(note) > _NOTE_MAX:
                raise JobError(f"note is too long (max {_NOTE_MAX})")
            out[field] = note
    return out


# ---------------------------------------------------------------- automatic data

_CACHE: dict[str, Any] = {"key": None, "by_path": {}, "curated": {}}


def _outfits_base() -> Path:
    return media._root("outfits")


def _scripts_dir() -> Path:
    raw = os.environ.get("ROGUE_PLAY_OUTFIT_SCRIPTS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return _outfits_base().parent / "scripts"


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _original(record: dict) -> dict:
    """A curated record with any previously applied overrides undone."""
    base = dict(record)
    auto = base.pop("auto", None)
    base.pop("manual", None)
    base.pop("manual_fields", None)
    if isinstance(auto, dict):
        base.update(auto)
    return base


def _str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v) for v in value if isinstance(v, (str, int, float)) and str(v).strip()]


def _auto_from_curated(record: dict) -> tuple[dict, dict]:
    rec = _original(record)
    characters = []
    for ch in rec.get("characters") or []:
        if isinstance(ch, dict) and (ch.get("name") or ch.get("slug")):
            characters.append(str(ch.get("name") or ch.get("slug")))
    tags_raw = [t for t in rec.get("tags_general") or [] if isinstance(t, dict) and t.get("tag")]
    tags_raw.sort(key=lambda t: -(t.get("score") or 0))
    concepts = _str_list(rec.get("concepts")) or ([str(rec["concept"])] if rec.get("concept") else [])
    auto = {
        "characters": characters,
        "series": str(rec.get("series") or rec.get("franchise") or ""),
        "concepts": [c for c in concepts if c and c != "none"],
        "tags": [str(t["tag"]) for t in tags_raw[:_AUTO_TAGS]],
        "labels": _str_list(rec.get("labels")),
        "tier": str(rec.get("overseer_tier") or ""),
        "note": str(rec.get("notes") or ""),
    }
    info = {
        "curated_id": rec.get("id"),
        "batch": rec.get("batch"),
        "status": rec.get("status"),
        "caption": rec.get("outfit_description") or "",
        "garments": _str_list(rec.get("garments")),
        "warnings": _str_list(rec.get("warnings")),
        "school_flag": bool(rec.get("school_flag")),
        "school_tags": [str(t.get("tag") if isinstance(t, dict) else t) for t in rec.get("school_tags") or []],
        "vlm_tier": rec.get("vlm_tier") or "",
        "agent_tier": rec.get("agent_tier") or "",
        "allowed_target_tiers": _str_list(rec.get("allowed_target_tiers")),
        "source": "curated index",
    }
    return auto, info


def _auto_from_batch(item: dict, batch: str) -> tuple[dict, dict]:
    concept = str(item.get("concept") or "")
    tier = str(item.get("my_tier") or item.get("vlm_tier") or "")
    auto = {
        "characters": [],
        "series": "",
        "concepts": [concept] if concept and concept != "none" else [],
        "tags": [],
        "labels": [],
        "tier": tier if tier in TIERS else "",
        "note": "",
    }
    folder = str(item.get("folder") or "")
    if folder:
        auto["series"] = folder.split("/")[-1].replace("_", " ")
    info = {
        "curated_id": None,
        "batch": batch,
        "status": "batch",
        "caption": item.get("outfit_description") or "",
        "garments": _str_list(item.get("garments")),
        "warnings": _str_list(item.get("warnings")),
        "school_flag": bool(item.get("school_flag")),
        "school_tags": [str(t.get("tag") if isinstance(t, dict) else t) for t in item.get("school_tags") or []],
        "vlm_tier": item.get("vlm_tier") or "",
        "agent_tier": item.get("my_tier") or "",
        "allowed_target_tiers": [],
        "source": f"batch {batch}",
    }
    return auto, info


def _sources() -> list[Path]:
    try:
        base = _outfits_base()
    except JobError:
        return []
    out = [base / "curated" / "index.json"]
    batches = base / "batches"
    if batches.is_dir():
        out.extend(sorted(batches.glob("*/batch.json")))
    return out


def _abs(raw: str) -> str:
    try:
        return str(Path(raw).expanduser().resolve())
    except (OSError, RuntimeError):
        return raw


def _load_auto() -> dict:
    """Map absolute file path -> (auto, info, curated id). Cached on source mtimes."""
    sources = _sources()
    key = tuple((str(p), p.stat().st_mtime_ns if p.is_file() else 0) for p in sources)
    if _CACHE["key"] == key:
        return _CACHE
    by_path: dict[str, tuple[dict, dict]] = {}
    curated: dict[str, dict] = {}
    by_source: dict[str, dict] = {}
    if sources:
        index = _read_json(sources[0])
        rows = index.get("items") if isinstance(index, dict) else None
        for rec in rows or []:
            if not isinstance(rec, dict) or not rec.get("id"):
                continue
            curated[str(rec["id"])] = rec
            if rec.get("source_path"):
                by_source[str(rec["source_path"])] = rec
            if rec.get("image_path"):
                by_path[_abs(str(rec["image_path"]))] = _auto_from_curated(rec)
        for manifest in sources[1:]:
            payload = _read_json(manifest)
            if not isinstance(payload, dict):
                continue
            batch = str(payload.get("batch") or manifest.parent.name)
            for item in payload.get("items") or []:
                if not isinstance(item, dict) or not item.get("filename"):
                    continue
                path = _abs(str(manifest.parent / str(item["filename"])))
                rec = by_source.get(str(item.get("path") or ""))
                if rec is not None:
                    auto, info = _auto_from_curated(rec)
                    info = {**info, "batch": batch, "warnings": info["warnings"] or _str_list(item.get("warnings"))}
                    if not info["caption"]:
                        info["caption"] = item.get("outfit_description") or ""
                else:
                    auto, info = _auto_from_batch(item, batch)
                by_path[path] = (auto, info)
    _CACHE.update({"key": key, "by_path": by_path, "curated": curated})
    return _CACHE


def _empty_auto() -> dict:
    return {field: ([] if field in LIST_FIELDS else "") for field in FIELDS}


def _auto_for(root_name: str, rel: str, tree: str | None) -> tuple[dict, dict]:
    if not media.is_external(root_name):
        return _empty_auto(), {}
    path, _ = media.file_info(root_name, rel, tree)
    found = _load_auto()["by_path"].get(str(path))
    if found is None:
        return _empty_auto(), {}
    auto, info = found
    return {**_empty_auto(), **auto}, dict(info)


# ---------------------------------------------------------------- API

def _view(root_name: str, rel: str, tree: str | None, row: dict | None) -> dict:
    auto, info = _auto_for(root_name, rel, tree)
    manual = normalize(row.get("overrides")) if row else {}
    effective = {field: manual.get(field, auto.get(field)) for field in FIELDS}
    out = {
        "root": root_name,
        "path": rel,
        "worktree": tree or "",
        "auto": auto,
        "manual": manual,
        "manual_fields": [f for f in FIELDS if f in manual],
        "effective": effective,
        "info": info,
        "updated": row.get("ts") if row else None,
    }
    return out


def get(root_name: str, rel: str, worktree_id: str | None = None) -> dict:
    tree = media.pick_tree(root_name, worktree_id)
    media.file_info(root_name, rel, tree)
    rel = _clean_rel(rel)
    row = _latest().get((root_name, tree or "", rel))
    return _view(root_name, rel, tree, row)


def save(root_name: str, rel: str, worktree_id: str | None, overrides: object, *, sync: bool = True) -> dict:
    """Store the overseer's overrides for one item (the full set; omitted fields reset to automatic)."""
    clean = normalize(overrides)
    tree = media.pick_tree(root_name, worktree_id)
    media.file_info(root_name, rel, tree)
    rel = _clean_rel(rel)
    row: dict[str, Any] = {"ts": time.time(), "root": root_name, "path": rel, "overrides": clean}
    if tree:
        row["worktree"] = tree
    with _log().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    out = _view(root_name, rel, tree, row)
    out["sync"] = sync_curated() if sync and out["info"].get("curated_id") else {"status": "skipped"}
    return out


def badges(root_name: str, rel_dir: str = "", worktree_id: str | None = None) -> dict:
    """Effective tier, warnings and manual-field markers for one listed folder."""
    listing = media.list_dir(root_name, rel_dir, worktree_id)
    latest = _latest()
    base = listing.get("path") or ""
    out = []
    for entry in listing.get("files") or []:
        if entry.get("kind") != "image":
            continue
        rel = f"{base}/{entry['name']}" if base else entry["name"]
        tree = None if media.is_external(root_name) else (entry.get("worktree") or worktree_id)
        try:
            auto, info = _auto_for(root_name, rel, tree)
        except JobError:
            continue
        row = latest.get((root_name, tree or "", rel))
        manual = normalize(row.get("overrides")) if row else {}
        tier = manual.get("tier") or auto.get("tier") or ""
        if not tier and not manual and not info:
            continue
        out.append({
            "name": entry["name"],
            "path": rel,
            "worktree": tree or "",
            "tier": tier,
            "tier_source": "manual" if "tier" in manual else ("auto" if tier else ""),
            "school_flag": bool(info.get("school_flag")),
            "warnings": info.get("warnings") or [],
            "manual_fields": [f for f in FIELDS if f in manual],
        })
    return {"root": root_name, "path": base, "files": out}


def suggestions() -> dict:
    """Autocomplete values: everything in the curated index plus every overseer value."""
    counts: dict[str, dict[str, int]] = {f: {} for f in ("characters", "series", "concepts", "tags", "labels")}

    def bump(field: str, value: str) -> None:
        value = value.strip()
        if value:
            counts[field][value] = counts[field].get(value, 0) + 1

    try:
        loaded = _load_auto()
    except JobError:
        loaded = {"by_path": {}}
    for auto, _info in loaded["by_path"].values():
        for field in counts:
            value = auto.get(field)
            for entry in value if isinstance(value, list) else [value or ""]:
                bump(field, str(entry))
    for row in _latest().values():
        try:
            manual = normalize(row.get("overrides"))
        except JobError:
            continue
        for field in counts:
            value = manual.get(field)
            if value is None:
                continue
            for entry in value if isinstance(value, list) else [value]:
                bump(field, str(entry))
    return {
        field: [k for k, _ in sorted(values.items(), key=lambda kv: (-kv[1], kv[0].lower()))][:_SUGGEST_MAX]
        for field, values in counts.items()
    }


# ---------------------------------------------------------------- curated sync

def curated_overrides() -> dict[str, dict]:
    """Overseer overrides keyed by curated id. Newest save across every view of the image wins."""
    loaded = _load_auto()
    out: dict[str, tuple[float, dict]] = {}
    for (root_name, tree, rel), row in _latest().items():
        if not media.is_external(root_name):
            continue
        try:
            _auto, info = _auto_for(root_name, rel, tree or None)
            manual = normalize(row.get("overrides"))
        except JobError:
            continue
        ident = info.get("curated_id")
        if not ident or ident not in loaded["curated"]:
            continue
        ts = float(row.get("ts") or 0)
        if ident not in out or ts >= out[ident][0]:
            out[ident] = (ts, manual)
    return {ident: manual for ident, (_ts, manual) in sorted(out.items()) if manual}


def sync_curated() -> dict:
    """Write curated/overrides.json and run the curated sync script so queries see overseer values."""
    try:
        curated_dir = _outfits_base() / "curated"
    except JobError:
        return {"status": "no-curated-store"}
    if not curated_dir.is_dir():
        return {"status": "no-curated-store"}
    overrides = curated_overrides()
    target = curated_dir / "overrides.json"
    payload = json.dumps({"updated": int(time.time()), "source": str(_log()), "overrides": overrides},
                         ensure_ascii=False, indent=2) + "\n"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(payload, encoding="utf-8")
    os.replace(tmp, target)
    script = _scripts_dir() / "curated_sync.py"
    result = {"status": "exported", "overrides": len(overrides), "file": str(target)}
    if not script.is_file():
        result["status"] = "exported-no-script"
        return result
    try:
        run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                             timeout=_SYNC_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired):
        result["status"] = "sync-failed"
        return result
    result["status"] = "synced" if run.returncode == 0 else "sync-failed"
    if run.returncode != 0:
        result["detail"] = (run.stderr or run.stdout or "").strip()[-400:]
    _CACHE["key"] = None
    return result


# ---------------------------------------------------------------- outfit batch tasks

def batch_task(rel_dir: str, created_by: str = "rogue-play", *, dry_run: bool = False) -> dict:
    """File a dashboard task whose Go link opens Review on one outfit batch folder."""
    from src.dashboard.overseer import tasks

    rel_dir = _clean_rel(rel_dir)
    folder = media._resolve("outfits", rel_dir)
    if not folder.is_dir():
        raise JobError("unknown outfit batch folder", 404)
    listing = media.list_dir("outfits", rel_dir)
    images = [f["name"] for f in listing["files"] if f.get("kind") == "image"]
    if not images:
        raise JobError("no images in that folder")
    marks = {row["name"]: row for row in badges("outfits", rel_dir)["files"]}
    t2 = [name for name in images if marks.get(name, {}).get("tier") == "T2"]
    school = [name for name in images if marks.get(name, {}).get("school_flag")]
    payload = _read_json(folder / "batch.json")
    batch = str(payload.get("batch")) if isinstance(payload, dict) and payload.get("batch") else folder.name

    def short(names: list[str]) -> str:
        return ", ".join(n.split("_", 1)[0] for n in names) or "none"

    description = (
        f"Outfit batch {batch}: {len(images)} images in outfits/{rel_dir}. "
        f"⚠ T2: {len(t2)} ({short(t2)}). School-uniform flag (warning only): {len(school)} ({short(school)}). "
        "Nothing was left out for being T2; the badges mark them. Give each image a verdict and, where useful, "
        "fix its characters, series, outfit concepts, tags, labels or tier in the metadata panel; your values win "
        "over the automatic ones and sync into the curated index."
    )
    link = f"#/review?library=outfits&dir={rel_dir}"
    task = {
        "title": f"Review outfit batch {batch}",
        "description": description,
        "where": f"Review / outfits / {rel_dir}",
        "link": link,
        "created_by": created_by,
    }
    if dry_run:
        return task
    return tasks.create(task["title"], task["description"], where=task["where"], link=link,
                        created_by=created_by)


# ---------------------------------------------------------------- CLI

def add_cli_parsers(sub: argparse._SubParsersAction) -> None:
    meta = sub.add_parser("meta", help="Review metadata overrides and outfit batch tasks")
    meta_sub = meta.add_subparsers(dest="meta_command", required=True)
    show = meta_sub.add_parser("show", help="Print automatic, manual and effective metadata for one item")
    show.add_argument("--root", required=True)
    show.add_argument("--path", required=True)
    show.add_argument("--worktree", default="")
    meta_sub.add_parser("sync", help="Export overseer overrides to the curated index and rebuild its query tables")
    meta_sub.add_parser("export", help="Print overseer overrides keyed by curated id")
    batch = meta_sub.add_parser("batch-task", help="File a Review task for one outfit batch folder")
    batch.add_argument("--dir", required=True, help="Folder under the outfits root, e.g. batches/batch-01")
    batch.add_argument("--by", default="rogue-play", dest="created_by")
    batch.add_argument("--dry-run", action="store_true")


def run_cli(args: argparse.Namespace) -> int:
    try:
        if args.meta_command == "show":
            payload: Any = get(args.root, args.path, args.worktree or None)
        elif args.meta_command == "sync":
            payload = sync_curated()
        elif args.meta_command == "export":
            payload = curated_overrides()
        else:
            payload = batch_task(args.dir, args.created_by, dry_run=args.dry_run)
    except JobError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0
