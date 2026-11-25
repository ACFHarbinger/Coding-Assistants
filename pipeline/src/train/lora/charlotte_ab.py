#!/usr/bin/env python3
"""Charlotte A/B dataset prep for the #146 spike (CPU dry run only).

Builds the two training arms from the owner's Character-1 manifest
(``/run/media/.../Rogue-Play-Datasets/Character-1/manifest.csv``, 256 rows):

- **Arm A (full)**: every manifest row, including rejected/unrecorded tier.
- **Arm B (curated)**: arm A minus ``owner_rejected_as_unusable`` rows.

Held-out examples are reserved **by source** (``series``) before training:
for each series with >= 2 rows, the row with the highest sha256 is held out
(deterministic). The SAME files are reserved in both arms so the held-out
grid is comparable across runs. Held-out rows never enter training; they are
the 7-probe evaluation material (see README.md in the output dir).

CPU dry run: every referenced PNG is probed with PIL (exists, dims); starter
kohya captions are written into the arm tree (the source drive is read-only
input; images stay where they are and are referenced by absolute path).
**No training, no GPU, no copies of the images.**

    python3 pipeline/src/train/lora/charlotte_ab.py \
        --dataset "/run/media/.../Rogue-Play-Datasets/Character-1" \
        --out pipeline/data/generation/lora/dataset/charlotte-ab
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

TRIGGER = "charlotte_rp"
REJECTED = "owner_rejected_as_unusable"


def load_manifest(dataset: Path) -> list[dict[str, str]]:
    with (dataset / "manifest.csv").open(newline="", encoding="utf-8") as f:
        return [dict(row) for row in csv.DictReader(f)]


def caption_for(row: dict[str, str]) -> str:
    parts = [TRIGGER, "1girl", row.get("kind", "").strip() or "solo"]
    desc = row.get("description", "").strip().replace("\n", " ")
    if desc and len(desc) <= 120 and "," not in desc:
        parts.append(desc)
    return ", ".join(p for p in parts if p)


OTHER_TRIGGER = "scarlett_rp"
OTHER_TAGS = ("long hair", "wavy hair", "blonde hair")  # the second character's constant look, tagged so the
# Charlotte trigger does not absorb it; Charlotte's own constant features stay untagged on purpose.


def caption_v2(row: dict[str, str]) -> str:
    """v2 captions (owner review 2026-11-24: wrong-hair bleed from multi-character images captioned 1girl).

    Solo rows: trigger + 1girl + solo. Multi-character rows (every one is Charlotte with Scarlett in the
    manifest): 2girls, both triggers, and the second character's look tagged explicitly."""
    kind = row.get("kind", "").strip() or "solo"
    if kind == "multiple":
        return ", ".join(["2girls", TRIGGER, OTHER_TRIGGER, *OTHER_TAGS])
    return ", ".join([TRIGGER, "1girl", "solo"])


CAPTION_FNS = {"v1": caption_for, "v2": caption_v2}


def stage(arm_dir: Path, out: Path) -> int:
    """Symlink each training image next to its caption (kohya layout) under ``out``; returns the count."""
    import os

    out.mkdir(parents=True, exist_ok=True)
    rows = json.loads((arm_dir / "training_rows.json").read_text(encoding="utf-8"))
    n = 0
    for r in rows:
        src = Path(r["file"])
        cap = arm_dir / "captions" / (src.stem + ".txt")
        if not cap.is_file():
            continue
        dst = out / src.name
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        os.symlink(src, dst)
        (out / cap.name).write_text(cap.read_text(encoding="utf-8"), encoding="utf-8")
        n += 1
    return n


def build_arms(rows: list[dict[str, str]]) -> tuple[list[dict], list[dict]]:
    arm_a = [dict(r) for r in rows]
    arm_b = [dict(r) for r in rows if not r.get("owner_status", "").startswith(REJECTED)]
    return arm_a, arm_b


def reserve_held_out(rows: list[dict[str, str]]) -> set[str]:
    """One held-out file per series (>= 2 rows), deterministic by sha256."""
    by_series: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_series.setdefault(row.get("series", "") or "unknown", []).append(row)
    held: set[str] = set()
    for series, members in sorted(by_series.items()):
        if len(members) < 2:
            continue
        pick = max(members, key=lambda r: r.get("sha256", ""))
        held.add(pick["new_name"])
    return held


def dry_run(arm: list[dict], held: set[str], dataset: Path, out: Path, captions: str = "v1") -> dict:
    out.mkdir(parents=True, exist_ok=True)
    (out / "captions").mkdir(exist_ok=True)
    from PIL import Image

    training: list[dict] = []
    held_rows: list[dict] = []
    problems: list[str] = []
    for row in arm:
        name = row["new_name"]
        path = dataset / name
        if not path.is_file():
            problems.append(f"missing file: {name}")
            continue
        try:
            with Image.open(path) as im:
                dims = list(im.size)
        except Exception as exc:  # noqa: BLE001 - report any probe failure
            problems.append(f"unreadable {name}: {exc}")
            continue
        entry = {
            "file": str(path),
            "series": row.get("series", ""),
            "tier": row.get("tier", ""),
            "owner_status": row.get("owner_status", ""),
            "resolution": dims,
        }
        (out / "captions" / (Path(name).stem + ".txt")).write_text(
            CAPTION_FNS[captions](row) + "\n", encoding="utf-8"
        )
        (held_rows if name in held else training).append(entry)
    report = {
        "arm_size": len(arm),
        "training_rows": len(training),
        "held_out_rows": len(held_rows),
        "series_counts_training": dict(
            Counter(e["series"] or "unknown" for e in training)
        ),
        "tier_counts_training": dict(Counter(e["tier"] or "unrecorded" for e in training)),
        "status_counts_training": dict(
            Counter(e["owner_status"] or "unrecorded" for e in training)
        ),
        "held_out_files": sorted(e["file"] for e in held_rows),
        "problems": problems,
    }
    (out / "training_rows.json").write_text(
        json.dumps(training, indent=2) + "\n", encoding="utf-8"
    )
    (out / "held_out.json").write_text(
        json.dumps(held_rows, indent=2) + "\n", encoding="utf-8"
    )
    (out / "dry_run_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", type=Path, required=True, help="Character-1 dir")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("pipeline/data/generation/lora/dataset/charlotte-ab"),
    )
    parser.add_argument("--captions", choices=sorted(CAPTION_FNS), default="v1", help="caption style")
    parser.add_argument("--solo-only", action="store_true", help="drop multi-character rows from training (held-out set unchanged)")
    parser.add_argument("--stage", type=Path, help="also symlink images + captions under STAGE/arm_{a,b}/images")
    args = parser.parse_args(argv)

    rows = load_manifest(args.dataset)
    arm_a, arm_b = build_arms(rows)
    held = reserve_held_out(arm_a)
    if args.solo_only:
        solo = lambda r: r.get("kind", "").strip() != "multiple" or r["new_name"] in held  # noqa: E731
        arm_a, arm_b = [r for r in arm_a if solo(r)], [r for r in arm_b if solo(r)]
    print(f"manifest rows: {len(rows)}; arm A {len(arm_a)}, arm B {len(arm_b)}; held-out {len(held)}")
    report_a = dry_run(arm_a, held, args.dataset, args.out / "arm_a", args.captions)
    report_b = dry_run(arm_b, held, args.dataset, args.out / "arm_b", args.captions)
    for arm, report in (("A", report_a), ("B", report_b)):
        status = "OK" if not report["problems"] else f"{len(report['problems'])} PROBLEMS"
        print(
            f"arm {arm}: training {report['training_rows']}, held-out {report['held_out_rows']} — {status}"
        )
        for problem in report["problems"][:5]:
            print(f"  ! {problem}")
    ok = not report_a["problems"] and not report_b["problems"]
    if args.stage and ok:
        for arm in ("a", "b"):
            print(f"staged arm {arm}: {stage(args.out / f'arm_{arm}', args.stage / f'arm_{arm}' / 'images')} images")
    print("dry run: PASS" if ok else "dry run: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
