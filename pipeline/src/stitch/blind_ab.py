"""Randomized blind A/B comparison and owner 0-4 rating recorder (#143).

Implements the Issue #143 final-roadmap amendment:
- Compare two stitchers on the same clips (synthetic or frozen) in randomized
  ``A`` / ``B`` display order so the reviewer does not know which method is which.
- Save owner preferences (``A``, ``B``, ``tie``) and 0-4 ratings per side.
- Track ``torn_face`` and ``duplicated_body`` as separate explicit vetoes.
- Emit ``rp-stitch-ratings@1``-compatible JSONL alongside session summary so
  ratings feed directly into ``tools/stitch_harness`` and the learned judge.
"""

from __future__ import annotations

import dataclasses
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image as PilImage

SCHEMA_BLIND_AB = "rp-stitch-blind-ab@1"
SCHEMA_STITCH_RATINGS = "rp-stitch-ratings@1"


@dataclasses.dataclass(frozen=True)
class BlindABPair:
    case_id: str
    a_image: str
    b_image: str
    a_method: str
    b_method: str
    a_metrics: dict[str, Any]
    b_metrics: dict[str, Any]


@dataclasses.dataclass
class ABComparisonSession:
    session_id: str
    seed: int
    candidate_method: str
    baseline_method: str
    created_at: str
    pairs: list[BlindABPair]
    out_dir: Path

    @property
    def review_manifest_path(self) -> Path:
        return self.out_dir / "ab_review.json"

    @property
    def key_path(self) -> Path:
        return self.out_dir / "ab_key.json"

    @property
    def ratings_path(self) -> Path:
        return self.out_dir / "ratings.jsonl"


def _utc_now_str() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_blind_ab_session(
    *,
    session_id: str,
    candidate_method: str,
    baseline_method: str,
    case_artifacts: list[dict[str, Any]],
    out_dir: Path,
    seed: int = 143,
) -> ABComparisonSession:
    """Write anonymized A/B PNG pairs + review manifest (no method names) + separate key.

    Each item in ``case_artifacts`` must contain:
      - ``case_id``: str
      - ``candidate_rgb``: uint8 ``(H, W, 3)`` ndarray
      - ``baseline_rgb``: uint8 ``(H, W, 3)`` ndarray
      - ``candidate_metrics``: dict (optional)
      - ``baseline_metrics``: dict (optional)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir = out_dir / "pairs"
    images_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    pairs: list[BlindABPair] = []

    for row in case_artifacts:
        case_id = str(row["case_id"])
        swap = bool(rng.getrandbits(1))
        if swap:
            a_rgb, b_rgb = row["baseline_rgb"], row["candidate_rgb"]
            a_method, b_method = baseline_method, candidate_method
            a_metrics = dict(row.get("baseline_metrics") or {})
            b_metrics = dict(row.get("candidate_metrics") or {})
        else:
            a_rgb, b_rgb = row["candidate_rgb"], row["baseline_rgb"]
            a_method, b_method = candidate_method, baseline_method
            a_metrics = dict(row.get("candidate_metrics") or {})
            b_metrics = dict(row.get("baseline_metrics") or {})

        a_rel = f"pairs/{case_id}_A.png"
        b_rel = f"pairs/{case_id}_B.png"
        PilImage.fromarray(a_rgb, mode="RGB").save(out_dir / a_rel)
        PilImage.fromarray(b_rgb, mode="RGB").save(out_dir / b_rel)

        pairs.append(
            BlindABPair(
                case_id=case_id,
                a_image=a_rel,
                b_image=b_rel,
                a_method=a_method,
                b_method=b_method,
                a_metrics=a_metrics,
                b_metrics=b_metrics,
            )
        )

    created_at = _utc_now_str()
    session = ABComparisonSession(
        session_id=session_id,
        seed=seed,
        candidate_method=candidate_method,
        baseline_method=baseline_method,
        created_at=created_at,
        pairs=pairs,
        out_dir=out_dir,
    )

    # Anonymized manifest for the owner: NO method names, NO automated winner hints.
    review_doc = {
        "schema": SCHEMA_BLIND_AB,
        "session_id": session_id,
        "created_at": created_at,
        "instructions": (
            "Rate A and B on 0-4 (4 keepable, 0 incoherent), pick preference "
            "('A', 'B', or 'tie'), and mark torn_face and duplicated_body vetoes separately."
        ),
        "cases": [
            {
                "case_id": p.case_id,
                "A": p.a_image,
                "B": p.b_image,
            }
            for p in pairs
        ],
    }
    session.review_manifest_path.write_text(json.dumps(review_doc, indent=2) + "\n", encoding="utf-8")

    # Separate hidden key for reveal after owner submits ratings.
    key_doc = {
        "schema": SCHEMA_BLIND_AB,
        "session_id": session_id,
        "seed": seed,
        "candidate_method": candidate_method,
        "baseline_method": baseline_method,
        "created_at": created_at,
        "mapping": {
            p.case_id: {
                "A": p.a_method,
                "B": p.b_method,
                "A_metrics": p.a_metrics,
                "B_metrics": p.b_metrics,
            }
            for p in pairs
        },
    }
    session.key_path.write_text(json.dumps(key_doc, indent=2) + "\n", encoding="utf-8")
    return session


def _validate_score(score: int, label: str) -> int:
    if isinstance(score, bool) or not isinstance(score, int) or not (0 <= score <= 4):
        raise ValueError(f"{label} must be an integer 0..4, got {score!r}")
    return score


def record_blind_rating(
    session_dir: Path,
    *,
    case_id: str,
    preference: str,
    score_a: int,
    score_b: int,
    torn_face_a: bool = False,
    duplicated_body_a: bool = False,
    torn_face_b: bool = False,
    duplicated_body_b: bool = False,
    note: str = "",
    reviewer: str = "owner",
) -> dict[str, Any]:
    """Append one blind A/B rating row (and two ``rp-stitch-ratings@1`` rows on reveal)."""
    pref = preference.strip().upper()
    if pref not in ("A", "B", "TIE"):
        raise ValueError(f"preference must be 'A', 'B', or 'tie', got {preference!r}")
    _validate_score(score_a, "score_a")
    _validate_score(score_b, "score_b")

    key_path = session_dir / "ab_key.json"
    if not key_path.is_file():
        raise FileNotFoundError(f"missing blind A/B key at {key_path}")
    key_doc = json.loads(key_path.read_text(encoding="utf-8"))
    mapping = key_doc.get("mapping") or {}
    if case_id not in mapping:
        raise KeyError(f"case_id {case_id!r} not in blind A/B session")

    row = {
        "schema": SCHEMA_BLIND_AB,
        "session_id": key_doc["session_id"],
        "case_id": case_id,
        "preference": "tie" if pref == "TIE" else pref,
        "A": {
            "score": score_a,
            "vetoes": {
                "torn_face": bool(torn_face_a),
                "duplicated_body": bool(duplicated_body_a),
            },
        },
        "B": {
            "score": score_b,
            "vetoes": {
                "torn_face": bool(torn_face_b),
                "duplicated_body": bool(duplicated_body_b),
            },
        },
        "note": note.strip(),
        "reviewer": reviewer,
        "at": _utc_now_str(),
    }

    ab_log = session_dir / "ab_ratings.jsonl"
    with ab_log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")

    # Also write harness-compatible rp-stitch-ratings@1 entries resolved via ab_key.json.
    case_map = mapping[case_id]
    ratings_log = session_dir / "ratings.jsonl"
    with ratings_log.open("a", encoding="utf-8") as handle:
        for side, sc, tf, db in (
            ("A", score_a, torn_face_a, duplicated_body_a),
            ("B", score_b, torn_face_b, duplicated_body_b),
        ):
            veto_tags = []
            if tf:
                veto_tags.append("torn_face")
            if db:
                veto_tags.append("duplicated_body")
            harness_row = {
                "schema": SCHEMA_STITCH_RATINGS,
                "case_id": case_id,
                "method": case_map[side],
                "score": sc,
                "vetoes": veto_tags,
                "note": note.strip(),
                "at": row["at"],
            }
            handle.write(json.dumps(harness_row, sort_keys=True) + "\n")
    return row


def reveal_blind_ab_session(session_dir: Path) -> dict[str, Any]:
    """Unblind recorded A/B preferences, 0-4 scores, and separate veto counts."""
    key_doc = json.loads((session_dir / "ab_key.json").read_text(encoding="utf-8"))
    cand = key_doc["candidate_method"]
    base = key_doc["baseline_method"]
    mapping = key_doc["mapping"]

    ab_log = session_dir / "ab_ratings.jsonl"
    latest_by_case: dict[str, dict[str, Any]] = {}
    if ab_log.is_file():
        for line in ab_log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            latest_by_case[row["case_id"]] = row

    wins = {cand: 0, base: 0, "tie": 0}
    scores: dict[str, list[int]] = {cand: [], base: []}
    vetoes: dict[str, dict[str, int]] = {
        cand: {"torn_face": 0, "duplicated_body": 0},
        base: {"torn_face": 0, "duplicated_body": 0},
    }
    cases_out: list[dict[str, Any]] = []

    for case_id, row in latest_by_case.items():
        cmap = mapping[case_id]
        pref = row["preference"]
        winner = "tie" if pref == "tie" else cmap[pref]
        wins[winner] = wins.get(winner, 0) + 1

        by_method: dict[str, Any] = {}
        for side in ("A", "B"):
            method = cmap[side]
            sdata = row[side]
            scores[method].append(int(sdata["score"]))
            if sdata["vetoes"]["torn_face"]:
                vetoes[method]["torn_face"] += 1
            if sdata["vetoes"]["duplicated_body"]:
                vetoes[method]["duplicated_body"] += 1
            by_method[method] = sdata

        cases_out.append({"case_id": case_id, "winner": winner, "by_method": by_method})

    cand_mean = sum(scores[cand]) / len(scores[cand]) if scores[cand] else None
    base_mean = sum(scores[base]) / len(scores[base]) if scores[base] else None
    cand_veto_total = vetoes[cand]["torn_face"] + vetoes[cand]["duplicated_body"]
    candidate_passed = (
        bool(cases_out)
        and cand_veto_total == 0
        and cand_mean is not None
        and base_mean is not None
        and cand_mean > base_mean
        and wins[cand] >= wins[base]
    )

    return {
        "session_id": key_doc["session_id"],
        "candidate_method": cand,
        "baseline_method": base,
        "rated_cases": len(cases_out),
        "wins": wins,
        "mean_scores": {cand: cand_mean, base: base_mean},
        "vetoes": vetoes,
        "candidate_passed": candidate_passed,
        "cases": cases_out,
    }
