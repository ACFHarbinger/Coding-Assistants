"""Stage 0 label collection, source-group clustering, and coverage readiness gate.

Read-only toward dashboard verdict logs (``~/RoguePlay-Data/media/verdicts.jsonl``)
and stitch-harness rating files (``rp-stitch-ratings@1``). Groups all variants of
one source clip / subject together so no variant leaks across train/test splits.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_LABELS = "rp-judge-labels@1"
SCHEMA_AUDIT = "rp-judge-audit@1"

# Minimum coverage bar before claiming a fitted Stage 1 judge on real owner scores.
MIN_SCORED_GROUPS = 5
MIN_SCORE_CLASSES = 3
MIN_SCORED_ITEMS = 15

# Default fallback ordinal mapping only for exploratory verdict-only diagnostics
# (never substitutes for real 0-4 owner scores in the readiness gate).
VERDICT_PROXY_SCORE: dict[str, int] = {"reject": 0, "maybe": 2, "keep": 4}

_SEED_SUFFIX_RE = re.compile(r"(_seed\d+|_fast|_20step|_x\d+|_v\d+|_skin\d*|_warp\d*|_fx).*$")


def default_verdicts_log() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return root / "media" / "verdicts.jsonl"


def infer_source_group(root: str, rel_path: str) -> str:
    """Group all takes/variants of one underlying source clip/subject together.

    Examples:
    - ``clips`` + ``measured-cut/measured-cut_attack-skin3_idle-alert_seed7.ogv``
      -> ``clips:measured-cut``
    - ``clips`` + ``roster-strike-more-montage.ogv`` -> ``clips:strike``
    - ``concepts`` + ``cards/measured_cut-rig/attack-warp.png`` -> ``concepts:cards/measured_cut-rig``
    """
    norm = rel_path.replace("\\", "/").strip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return f"{root or 'unknown'}:root"

    if root == "clips":
        if len(parts) >= 2:
            if parts[0] == "motions" and len(parts) >= 3:
                return f"clips:motions/{parts[1]}"
            return f"clips:{parts[0]}"
        stem = Path(parts[0]).stem
        if stem.startswith("roster-"):
            tokens = stem.split("-")
            if len(tokens) >= 2:
                return f"clips:{tokens[1]}"
        cleaned = _SEED_SUFFIX_RE.sub("", stem)
        return f"clips:{cleaned or stem}"

    if root == "concepts":
        if len(parts) >= 3:
            return f"concepts:{parts[0]}/{parts[1]}"
        if len(parts) == 2:
            return f"concepts:{parts[0]}"
        return f"concepts:{Path(parts[0]).stem}"

    if len(parts) >= 2:
        return f"{root or 'item'}:{parts[0]}"
    return f"{root or 'item'}:{Path(parts[0]).stem}"


@dataclass(frozen=True)
class LabelRow:
    item_id: str
    root: str
    path: str
    source_group: str
    verdict: str | None
    score: int | None
    note: str
    ts: int
    watched_all: bool | None
    worktree: str
    source_file: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "root": self.root,
            "path": self.path,
            "source_group": self.source_group,
            "verdict": self.verdict,
            "score": self.score,
            "note": self.note,
            "ts": self.ts,
            "watched_all": self.watched_all,
            "worktree": self.worktree,
            "source_file": self.source_file,
        }


def load_verdicts_jsonl(path: Path, *, roots: tuple[str, ...] | None = None) -> tuple[list[LabelRow], int]:
    """Read and newest-wins deduplicate a dashboard ``verdicts.jsonl`` file.

    Returns ``(deduplicated_rows, raw_row_count)``. Never modifies ``path``.
    """
    if not path.is_file():
        return [], 0
    latest: dict[tuple[str, str], tuple[tuple[int, int], LabelRow]] = {}
    raw_count = 0
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        raw_count += 1
        root = str(obj.get("root") or "unknown")
        if roots is not None and root not in roots:
            continue
        rel_path = str(obj.get("path") or obj.get("item") or "")
        if not rel_path:
            continue
        ts_raw = obj.get("ts")
        ts = int(ts_raw) if isinstance(ts_raw, int) and not isinstance(ts_raw, bool) else 0
        score_raw = obj.get("score")
        score: int | None = None
        if isinstance(score_raw, int) and not isinstance(score_raw, bool) and 0 <= score_raw <= 4:
            score = score_raw
        verdict_raw = obj.get("verdict")
        verdict = str(verdict_raw) if verdict_raw in ("keep", "maybe", "reject") else None
        watched_raw = obj.get("watched_all")
        watched = watched_raw if isinstance(watched_raw, bool) else None
        row = LabelRow(
            item_id=f"{root}:{rel_path}",
            root=root,
            path=rel_path,
            source_group=infer_source_group(root, rel_path),
            verdict=verdict,
            score=score,
            note=str(obj.get("note") or ""),
            ts=ts,
            watched_all=watched,
            worktree=str(obj.get("worktree") or ""),
            source_file=str(path),
        )
        key = (root, rel_path)
        rank = (ts, idx)
        if key not in latest or rank >= latest[key][0]:
            latest[key] = (rank, row)
    rows = [entry[1] for _, entry in sorted(latest.items(), key=lambda kv: kv[0])]
    return rows, raw_count


def load_stitch_ratings_json(path: Path) -> list[LabelRow]:
    """Read a ``rp-stitch-ratings@1`` JSON document into ``LabelRow``s (newest-wins)."""
    if not path.is_file():
        return []
    obj = json.loads(path.read_text(encoding="utf-8"))
    items = obj.get("ratings", []) if isinstance(obj, dict) else (obj if isinstance(obj, list) else [])
    latest: dict[tuple[str, str], tuple[tuple[int, int], LabelRow]] = {}
    for idx, raw in enumerate(items):
        if not isinstance(raw, dict):
            continue
        case_id = str(raw.get("case_id") or "")
        side = str(raw.get("side") or "candidate")
        item = str(raw.get("item") or raw.get("path") or f"{case_id}/{side}")
        score_raw = raw.get("score")
        score = score_raw if isinstance(score_raw, int) and not isinstance(score_raw, bool) and 0 <= score_raw <= 4 else None
        verdict_raw = raw.get("verdict")
        verdict = str(verdict_raw) if verdict_raw in ("keep", "maybe", "reject") else None
        ts_raw = raw.get("ts")
        ts = int(ts_raw) if isinstance(ts_raw, int) and not isinstance(ts_raw, bool) else 0
        group = f"stitch:{case_id}" if case_id else infer_source_group("stitch", item)
        row = LabelRow(
            item_id=f"stitch:{case_id}:{side}:{item}",
            root="stitch",
            path=item,
            source_group=group,
            verdict=verdict,
            score=score,
            note=str(raw.get("note") or ""),
            ts=ts,
            watched_all=None,
            worktree=str(raw.get("rater") or ""),
            source_file=str(path),
        )
        key = (case_id, side)
        if key not in latest or (ts, idx) >= latest[key][0]:
            latest[key] = ((ts, idx), row)
    return [entry[1] for _, entry in sorted(latest.items(), key=lambda kv: kv[0])]


@dataclass
class CoverageAudit:
    source_path: str
    raw_row_count: int
    unique_item_count: int
    scored_item_count: int
    verdict_item_count: int
    total_source_groups: int
    scored_source_groups: int
    scored_classes: list[int]
    verdict_counts: dict[str, int]
    score_counts: dict[int, int]
    root_counts: dict[str, int]
    group_counts: dict[str, int]
    ready_to_fit: bool
    blocking_reasons: list[str] = field(default_factory=list)
    priority_queue: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_AUDIT,
            "source_path": self.source_path,
            "raw_row_count": self.raw_row_count,
            "unique_item_count": self.unique_item_count,
            "scored_item_count": self.scored_item_count,
            "verdict_item_count": self.verdict_item_count,
            "total_source_groups": self.total_source_groups,
            "scored_source_groups": self.scored_source_groups,
            "scored_classes": list(self.scored_classes),
            "verdict_counts": dict(self.verdict_counts),
            "score_counts": {str(k): v for k, v in sorted(self.score_counts.items())},
            "root_counts": dict(self.root_counts),
            "group_counts": dict(self.group_counts),
            "ready_to_fit": self.ready_to_fit,
            "blocking_reasons": list(self.blocking_reasons),
            "priority_queue": list(self.priority_queue),
        }


def audit_coverage(
    rows: list[LabelRow],
    *,
    source_path: str = "",
    raw_row_count: int | None = None,
    min_scored_groups: int = MIN_SCORED_GROUPS,
    min_score_classes: int = MIN_SCORE_CLASSES,
    min_scored_items: int = MIN_SCORED_ITEMS,
    queue_limit: int = 12,
) -> CoverageAudit:
    """Evaluate whether collected labels support leakage-free grouped Stage 1 fitting."""
    verdict_counts = Counter(r.verdict for r in rows if r.verdict is not None)
    score_counts = Counter(r.score for r in rows if r.score is not None)
    root_counts = Counter(r.root for r in rows)
    group_counts = Counter(r.source_group for r in rows)
    scored_rows = [r for r in rows if r.score is not None]
    scored_groups = {r.source_group for r in scored_rows}
    scored_classes = sorted(score_counts.keys())

    reasons: list[str] = []
    if len(scored_rows) < min_scored_items:
        reasons.append(
            f"only {len(scored_rows)} items carry explicit 0-4 scores (need >= {min_scored_items})"
        )
    if len(scored_groups) < min_scored_groups:
        reasons.append(
            f"only {len(scored_groups)} independent source groups carry 0-4 scores (need >= {min_scored_groups})"
        )
    if len(scored_classes) < min_score_classes:
        reasons.append(
            f"only {len(scored_classes)} score classes represented ({scored_classes}; need >= {min_score_classes})"
        )

    # Build a prioritized queue of unscored items stratified across independent source groups
    # (favoring clips first, then covering keep/maybe/reject diversity per group).
    by_group: dict[str, list[LabelRow]] = defaultdict(list)
    for row in rows:
        if row.score is None:
            by_group[row.source_group].append(row)

    queue: list[dict[str, str]] = []
    # Prioritize groups with zero scored items first, clips before concepts.
    ordered_groups = sorted(
        by_group.keys(),
        key=lambda g: (0 if g not in scored_groups else 1, 0 if g.startswith("clips:") else 1, g),
    )
    verdict_priority = {"keep": 0, "maybe": 1, "reject": 2, None: 3}
    for group in ordered_groups:
        if len(queue) >= queue_limit:
            break
        candidates = sorted(
            by_group[group],
            key=lambda r: (verdict_priority.get(r.verdict, 3), -r.ts, r.path),
        )
        # Pick up to 2 diverse-verdict items per group.
        picked_verdicts: set[str | None] = set()
        for cand in candidates:
            if len(queue) >= queue_limit:
                break
            if cand.verdict in picked_verdicts and len(picked_verdicts) < 2:
                continue
            picked_verdicts.add(cand.verdict)
            queue.append(
                {
                    "item_id": cand.item_id,
                    "source_group": cand.source_group,
                    "existing_verdict": cand.verdict or "unrated",
                    "reason": (
                        "unscored group (adds independent group coverage)"
                        if group not in scored_groups
                        else "adds verdict-class balance within group"
                    ),
                }
            )
            if len(picked_verdicts) >= 2:
                break

    return CoverageAudit(
        source_path=source_path,
        raw_row_count=len(rows) if raw_row_count is None else raw_row_count,
        unique_item_count=len(rows),
        scored_item_count=len(scored_rows),
        verdict_item_count=sum(verdict_counts.values()),
        total_source_groups=len(group_counts),
        scored_source_groups=len(scored_groups),
        scored_classes=scored_classes,
        verdict_counts=dict(verdict_counts),
        score_counts=dict(score_counts),
        root_counts=dict(root_counts),
        group_counts=dict(sorted(group_counts.items())),
        ready_to_fit=len(reasons) == 0,
        blocking_reasons=reasons,
        priority_queue=queue,
    )
