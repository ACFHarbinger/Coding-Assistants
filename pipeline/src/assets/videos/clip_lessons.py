#!/usr/bin/env python3
"""Lessons ledger for clips: `docs/planning/clip-lessons.md` from the take records (T109).

Reads every `*.take.json` under the clips root and every `*.rig.json` under the
rigs root (`temp/renders/rigs`, T139) plus the dashboard verdict log (read-only),
and renders markdown tables — takes (prompt variant, route/branch, guide, verdict,
reason tags, the owner's note verbatim) and rig clips (keys, parts set, source
still, verdict) — plus a short "do / don't for prompts" section whose rules are
derived only from those notes (each rule cites the verdicts it comes from). Sprint-20
rule included: hand-placed joint motions are rejected as guides; guide motion must come
from a registered source
(`clips/motion-sources.jsonl`, see motion_sources.py).

GPU-free. Run from the repo root:

    python3 pipeline/src/assets/videos/clip_lessons.py            # regenerate the doc
    python3 pipeline/src/assets/videos/clip_lessons.py --check    # exit 1 when the doc is stale

With no take records present (bare CI) `--check` skips and exits 0: there is
nothing to be stale against.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.registry import verdict_export  # noqa: E402
from pipeline.src.assets.sprites import rig_record  # noqa: E402
from pipeline.src.assets.videos import motion_sources  # noqa: E402

REPO_ROOT = _paths.REPO_ROOT
CLIPS_ROOT = _paths.CLIPS_ROOT
RIGS_ROOT = _paths.RIGS_ROOT
DOC_PATH = REPO_ROOT / "docs" / "planning" / "clip-lessons.md"

# Do/don't rules derived from the owner verdict notes. Each cites the verdict
# timestamps it is drawn from; the generator fills in the tag counts from data.
RULES = [
    (
        "Never name an acting opponent in the prompt (a parry prompt spawned a hooded second "
        "character that walked in front of the camera). Mention a direction only, e.g. "
        '"toward the viewer".',
        "parry reject ts 1795362756",
    ),
    (
        'Keep her standing: no crouch or low lunge ("why is she squating???"). The beat is an '
        "upright strike, not a low commit.",
        "lunge reject ts 1795362647",
    ),
    (
        "Whole-body motion with a readable intent beats arm-only waving: aimless appears in "
        "{aimless} of {judged} judged takes, awkward in {awkward}.",
        "reason tags over all judged takes",
    ),
    (
        "The prop must stay in her hand: no floating knife and no blade clipping through skin "
        "(floating-prop {floating_prop}, clipping {clipping}).",
        "reason tags over all judged takes",
    ),
    (
        "Hand-placed joint motions are rejected as motion guides (owner decision, sprint 20): "
        "guide motion must come from a registered licensed source — see "
        "`clips/motion-sources.jsonl` and `motion_sources.py`.",
        "motion strip verdicts ts 1795369472/1795369475; sprint-20 decision",
    ),
    (
        "Fast branch (4-step LoRA) + Fun Control = unusable texture noise: point-cloud in "
        "{point_cloud}, texture-noise in {texture_noise} of {judged} judged takes (both fun-slash "
        "fast takes). Run fun_control on the 20-step branch only; slowing the guide does not "
        "help (the s075 preview was rejected too).",
        "fun-slash fast rejects ts 1795387531/1795387534; "
        "s075 preview reject ts 1795387553-1795387558",
    ),
    (
        "A full-body video-gen swing is rejected even on the 20-step branch — the body and "
        "face distort (distortion in {distortion} of {judged} judged takes). Build the attack "
        "as a 2D cut-out rig (sprite-rig-2d.md) and use Wan only for subtle motion on the "
        "locked still.",
        "fun-slash 20-step rejects ts 1795398547/1795398568; sprint-25 owner decision (T139)",
    ),
    (
        "Idle loops need visible motion (too-still in {too_still} of {judged} judged takes): a "
        "deeper chest breath, ponytail/hair sway, blazer-tail and skirt-hem ripple, a blade "
        "glint, a blink — stance, hands and dagger stay fixed. See the T143 variants "
        "measured-cut-idle-breeze / measured-cut-idle-alert.",
        "idle-breath verdicts ts 1795401217/1795401278 (T144)",
    ),
    (
        "The 20-step branch is NOT automatically better for idles: the keeper's 20-step was "
        "rejected as stiff, unnatural arm pumping (arm_R max_step 83.2 vs keeper 37.3, 2.23x). "
        "Fast stays the kept route for idle loops.",
        "idle-alert 20-step reject ts 1795450772 vs keep ts 1795444649; T167 metrics "
        "(docs/planning/idle-stiffness.md) (T173)",
    ),
    (
        "The strike idle roster (plain Wan i2v idle takes, shown side by side in a review montage) "
        'was kept and the owner rates it above the measured-cut idle takes ("much better than the '
        'measured cut ones"). The montage is only a review view, not a different way of making '
        "clips; the per-take keeps still come from the owner (strike-keeps question).",
        "roster-strike-montage keep ts 1795489750 (see non-take clips table)",
    ),
    (
        "Slash FX over an idle is not enough: the hand must travel with the swing. FX over a "
        'static idle was rejected ("her hand doesnt move with the swing animation"); the warp '
        'variant is only a maybe ("her hand still moves far less than the slash visual effects '
        "indicate\") — drive the hand/arm displacement to match the effect's arc.",
        "attack-fx reject ts 1795481701; attack-warp maybe ts 1795489783",
    ),
]

# Two-sided gate hints for idle takes, from the T167 per-region motion-energy analysis
# (handoff numbers; docs/planning/idle-stiffness.md). Floor flags too-still, ceiling
# flags stiff/snappy. Keeper idle-alert_seed7_fast sits in the sweet spot.
GATE_HINTS = [
    (
        "Idle gate hint (T167/T173): arm-region motion energy must sit ABOVE the too-still "
        "floor — arm_R >= 16.0, arm_L >= 3.0, torso >= 7.0 — and BELOW the stiffness ceiling — "
        "arm_R p95_step <= 42.0, max_step <= 50.0, torso jerk_ratio <= 1.52. Keeper "
        "idle-alert_seed7_fast: arm_R 20.33 / p95 32.29 / max 37.32, arm_L 3.92, torso 9.93 / "
        "jerkR 1.407 (sweet spot); its 20-step: arm_R max_step 83.20 (ceiling blown). "
        "Metrics: docs/planning/idle-stiffness.md."
    ),
]


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def collect_rows(clips_root: Path, log: Path) -> list[dict[str, Any]]:
    """One row per take record: record fields + latest verdict (record first, log fallback)."""
    latest = verdict_export.latest_per_ogv(verdict_export.load_verdicts(log))
    rows: list[dict[str, Any]] = []
    if not clips_root.is_dir():
        return rows
    for record_path in sorted(clips_root.rglob("*.take.json")):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rel_dir = record_path.parent.relative_to(clips_root).as_posix()
        stem = record_path.name[: -len(".take.json")]
        rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
        verdict = record.get("owner_verdict")
        if not isinstance(verdict, dict):
            row = latest.get(rel_ogv)
            if row is not None:
                note = str(row.get("note", ""))
                verdict = {
                    "verdict": str(row.get("verdict", "")),
                    "ts": int(row.get("ts", 0)),
                    "note": note,
                    "reason_tags": verdict_export.derive_reason_tags(note),
                }
        rows.append({"stem": stem, "record": record, "verdict": verdict})
    return rows


def collect_other_clips(clips_root: Path, log: Path) -> list[dict[str, Any]]:
    """Latest verdict per clips-root .ogv that has no take record (montages, attack clips).

    Montages (`roster-*-montage.ogv`) and FX/warp attack clips are composed from other
    clips, so no `<stem>.take.json` exists; without this they would silently drop out of
    the ledger. Read-only: nothing is folded into any record.
    """
    latest = verdict_export.latest_per_ogv(verdict_export.load_verdicts(log))
    known: set[str] = set()
    if clips_root.is_dir():
        for record_path in clips_root.rglob("*.take.json"):
            rel_dir = record_path.parent.relative_to(clips_root).as_posix()
            stem = record_path.name[: -len(".take.json")]
            known.add(f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv")
    rows = []
    for rel, row in sorted(latest.items()):
        if rel in known:
            continue
        note = str(row.get("note", ""))
        rows.append(
            {
                "path": rel,
                "verdict": str(row.get("verdict", "")),
                "ts": int(row.get("ts", 0)),
                "tags": verdict_export.derive_reason_tags(note),
                "note": note,
            }
        )
    return rows


def collect_rig_rows(rigs_root: Path, log: Path) -> list[dict[str, Any]]:
    """One row per rig-clip record (T139): record fields + latest verdict (log root "rigs")."""
    latest = verdict_export.latest_per_ogv(verdict_export.load_rig_verdicts(log))
    rows: list[dict[str, Any]] = []
    for record_path in rig_record.find_records(rigs_root):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rel_dir = record_path.parent.relative_to(rigs_root).as_posix()
        stem = record_path.name[: -len(rig_record.RECORD_SUFFIX)]
        rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
        verdict = record.get("owner_verdict")
        if not isinstance(verdict, dict):
            row = latest.get(rel_ogv)
            if row is not None:
                note = str(row.get("note", ""))
                verdict = {
                    "verdict": str(row.get("verdict", "")),
                    "ts": int(row.get("ts", 0)),
                    "note": note,
                    "reason_tags": verdict_export.derive_reason_tags(note),
                }
        rows.append({"stem": stem, "record": record, "verdict": verdict})
    return rows


def animation_status_rows(
    rows: list[dict[str, Any]], rig_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """One summary row per animation approach (T150): idle / Fun Control / rig attack / other."""
    buckets: dict[str, dict[str, Any]] = {}

    def bucket(key: str, label: str, source: str) -> dict[str, Any]:
        return buckets.setdefault(
            key, {"label": label, "source": source, "clips": 0, "verdicts": [], "rig": False}
        )

    for r in rows:
        rec = r["record"]
        route = str(rec.get("route", ""))
        prompt = str(rec.get("prompt_file", ""))
        verdict = r.get("verdict") if isinstance(r.get("verdict"), dict) else None
        if route == "fun_control":
            b = bucket(
                "fun_control",
                "Fun Control swing (Wan 2.2 + mocap guide)",
                "take records, route fun_control",
            )
        elif "idle" in prompt:
            b = bucket("idle", "Idle loop (Wan 2.2 i2v)", "take records, idle prompts")
        else:
            b = bucket("other", "Other beats (Wan 2.2 i2v)", "take records")
        b["clips"] += 1
        if verdict:
            b["verdicts"].append(verdict)
    b = bucket("rig", "2D rig attack (cut-out rig, CPU)", "rig records under temp/renders/rigs")
    b["rig"] = True
    b["clips"] = len(rig_rows)
    b["verdicts"] = [r["verdict"] for r in rig_rows if isinstance(r.get("verdict"), dict)]
    out = []
    for key in ("idle", "fun_control", "rig", "other"):
        if key not in buckets:
            continue
        b = buckets[key]
        verdicts = sorted(b["verdicts"], key=lambda v: int(v.get("ts", 0)))
        counts: dict[str, int] = {}
        for v in verdicts:
            counts[str(v.get("verdict", "?"))] = counts.get(str(v.get("verdict", "?")), 0) + 1
        last = verdicts[-1] if verdicts else None
        # state: a category with any owner keep is approved (the keeper may be an
        # earlier fast take while a later 20-step was rejected); otherwise the
        # last verdict decides
        if any(str(v.get("verdict")) == "keep" for v in verdicts):
            state = "approved"
        elif last:
            state = {"keep": "approved", "maybe": "maybe", "reject": "rejected"}.get(
                str(last.get("verdict", "")), "pending"
            )
        else:
            state = "pending"
        out.append(
            {
                "label": b["label"],
                "source": b["source"],
                "clips": b["clips"],
                "counts": counts,
                "last": last,
                "state": state,
            }
        )
    return out


def guide_rows(log: Path) -> list[dict[str, Any]]:
    """Register rows with a preview, each with its verdict-log status (T123)."""
    rows = []
    for row in motion_sources.load_register():
        if not row.get("preview"):
            continue
        rows.append(
            {
                "id": row.get("id", "?"),
                "kind": row.get("kind", "-"),
                "window": row.get("window_frames"),
                "preview": row.get("preview", ""),
                "status": motion_sources.guide_status(row, log),
            }
        )
    return rows


def render(
    rows: list[dict[str, Any]],
    guides: list[dict[str, Any]] | None = None,
    rig_rows: list[dict[str, Any]] | None = None,
    other_clips: list[dict[str, Any]] | None = None,
) -> str:
    judged = [r for r in rows if isinstance(r.get("verdict"), dict)]
    counts = dict.fromkeys(verdict_export.REASON_TAGS, 0)
    for r in judged:
        for tag in r["verdict"].get("reason_tags", []):
            if tag in counts:
                counts[tag] += 1
    fmt = {tag.replace("-", "_"): n for tag, n in counts.items()}
    lines = [
        "# Clip lessons (generated — do not hand-edit)",
        "",
        "Generated by `pipeline/src/assets/videos/clip_lessons.py` from the take records under "
        "`temp/renders/clips/` and the dashboard verdict log. Regenerate with "
        "`python3 pipeline/src/assets/videos/clip_lessons.py`; `--check` fails when this file is "
        "stale. Read this before writing clip prompts.",
        "",
        "## Takes and owner verdicts",
        "",
        "| take | prompt | route/branch | guide | verdict | reason tags | owner note (verbatim) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        rec = r["record"]
        verdict = r.get("verdict") if isinstance(r.get("verdict"), dict) else None
        v = str(verdict.get("verdict", "—")) if verdict else "— (unjudged)"
        tags = ", ".join(verdict.get("reason_tags", [])) if verdict else ""
        note = _cell(str(verdict.get("note", ""))) if verdict else ""
        prompt = str(rec.get("prompt_file", "")).split("/")[-1]
        route = f"{rec.get('route', '?')}/{rec.get('branch', '?')}"
        guide = rec.get("guide", {})
        guide_id = guide.get("id") if isinstance(guide, dict) else None
        if not guide_id:
            guide_id = rec.get("motion_source", "-")
        waiver = " (waived)" if rec.get("owner_waives_keep") else ""
        lines.append(
            f"| `{r['stem']}` | {prompt} | {route} | {guide_id}{waiver} | {v} | {tags} | {note} |"
        )
    lines += [
        "",
        "## Guide previews (motion-source register + verdict log)",
        "",
    ]
    if guides:
        lines += [
            "| guide | kind | window (source frames) | preview | status |",
            "| --- | --- | --- | --- | --- |",
        ]
        for g in guides:
            window = "-".join(str(f) for f in g["window"]) if g.get("window") else "-"
            lines.append(
                f"| `{g['id']}` | {g['kind']} | {window} | `{g['preview']}` | {g['status']} |"
            )
        lines.append("")
        lines.append(
            "A guide is approved only by a `keep` on its `composite.png` or `strip_skeleton.png`; "
            "`motion_sources.py --check` gates every fun_control take on that (T117/T123)."
        )
    else:
        lines.append("_No registered guide previews._")
    if guides:
        lines += [
            "",
            "## Guide vs take (read a guide verdict and its takes together, T128)",
            "",
            "| guide | status | takes citing it (stem: verdict, tags) |",
            "| --- | --- | --- |",
        ]
        for g in guides:
            citing = []
            for r in rows:
                rec = r["record"]
                gobj = rec.get("guide", {})
                gid = gobj.get("id") if isinstance(gobj, dict) else None
                if rec.get("motion_source") == g["id"] or gid == g["id"]:
                    ov = r.get("verdict") if isinstance(r.get("verdict"), dict) else None
                    v = str(ov.get("verdict", "—")) if ov else "unjudged"
                    tg = ",".join(ov.get("reason_tags", [])) if ov else ""
                    citing.append(f"`{r['stem']}`: {v} {tg}".strip())
            lines.append(f"| `{g['id']}` | {g['status']} | {'; '.join(citing) or '—'} |")
        lines.append("")
    rig_rows = rig_rows or []
    status = animation_status_rows(rows, rig_rows)
    lines += [
        "",
        "## Animation status (T150)",
        "",
        "| animation | clips | verdict counts | last verdict | state |",
        "| --- | --- | --- | --- | --- |",
    ]
    for s in status:
        counts_txt = ", ".join(f"{k} {v}" for k, v in sorted(s["counts"].items())) or "—"
        last = s["last"]
        last_txt = f"{last.get('verdict', '?')} (ts {last.get('ts', '?')})" if last else "—"
        lines.append(f"| {s['label']} | {s['clips']} | {counts_txt} | {last_txt} | {s['state']} |")
    for hint in GATE_HINTS:
        lines.append("")
        lines.append(f"{hint}")
    lines += [
        "",
        "## Rig clips (2D cut-out rig, T139)",
        "",
    ]
    if rig_rows:
        lines += [
            "| rig clip | keys | parts set | source still | verdict | reason tags | "
            "owner note (verbatim) |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for r in rig_rows:
            rec = r["record"]
            verdict = r.get("verdict") if isinstance(r.get("verdict"), dict) else None
            v = str(verdict.get("verdict", "—")) if verdict else "— (unjudged)"
            tags = ", ".join(verdict.get("reason_tags", [])) if verdict else ""
            note = _cell(str(verdict.get("note", ""))) if verdict else ""
            keys = str(rec.get("keys_file", "")).split("/")[-1]
            parts = rec.get("parts", {})
            parts_id = parts.get("id", "-") if isinstance(parts, dict) else "-"
            still = rec.get("source_still", {})
            still_name = (
                str(still.get("path", "-")).split("/")[-1] if isinstance(still, dict) else "-"
            )
            lines.append(
                f"| `{r['stem']}` | {keys} | {parts_id} | {still_name} | {v} | {tags} | {note} |"
            )
        lines.append("")
        lines.append(
            "Rig clips are traced by `rig_record.py --check` (part-set register "
            "`rigs/rig-parts.jsonl`: source still + parts.json + keys sha256 + tool version) "
            'and their owner verdicts fold from the dashboard log root "rigs" '
            "(verdict_export.py)."
        )
    else:
        lines.append("_No rig clips yet — the 2D rig path starts in sprint 25 (T136-T140)._")
    lines += ["", "## Clips without a take record (montages, FX/warp attacks)", ""]
    if other_clips:
        lines += [
            "| clip | verdict | reason tags | owner note (verbatim) |",
            "| --- | --- | --- | --- |",
        ]
        for o in other_clips:
            lines.append(
                f"| `{o['path']}` | {o['verdict']} | {', '.join(o['tags'])} | {_cell(o['note'])} |"
            )
    else:
        lines.append("_None: every judged clip has a take record._")
    lines += [
        "",
        "## Do / don't for prompts (derived from the notes above)",
        "",
    ]
    for rule, source in RULES:
        text = rule.format(judged=len(judged), **fmt)
        lines.append(f"- {text} _(source: {source})_")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--clips-root", type=Path, default=CLIPS_ROOT)
    parser.add_argument("--rigs-root", type=Path, default=RIGS_ROOT)
    parser.add_argument(
        "--log", type=Path, default=None, help="verdicts.jsonl (default: dashboard data root)"
    )
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument(
        "--check", action="store_true", help="exit 1 when the doc is stale (skips when no records)"
    )
    args = parser.parse_args(argv)
    log = args.log or verdict_export.default_log()
    rows = collect_rows(args.clips_root, log)
    rig_rows = collect_rig_rows(args.rigs_root, log)
    if not rows and not rig_rows:
        # bare CI has no temp records (and no dashboard log); nothing to be stale against
        print(f"clip-lessons: no take records under {args.clips_root}; nothing to check")
        return 0
    guides = guide_rows(log)
    text = render(rows, guides, rig_rows, collect_other_clips(args.clips_root, log))
    if args.check:
        current = args.doc.read_text(encoding="utf-8") if args.doc.is_file() else ""
        if current != text:
            print(
                f"clip-lessons: STALE — {args.doc} differs from the records; regenerate with "
                "`python3 pipeline/src/assets/videos/clip_lessons.py`",
                file=sys.stderr,
            )
            return 1
        print(f"clip-lessons: ok ({len(rows)} takes, {len(rig_rows)} rig clips, doc up to date)")
        return 0
    args.doc.write_text(text, encoding="utf-8")
    judged = sum(1 for r in rows if isinstance(r.get("verdict"), dict))
    print(
        f"clip-lessons: wrote {args.doc} ({len(rows)} takes, {judged} judged, "
        f"{len(rig_rows)} rig clips)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
