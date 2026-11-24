"""Command line for the synthetic harness.

    python3 -m stitch_harness ci
    python3 -m stitch_harness list
    python3 -m stitch_harness generate --out /tmp/synth
    python3 -m stitch_harness import-ratings --file ratings.jsonl
    python3 -m stitch_harness score --case flat_pan --report report.json
    python3 -m stitch_harness frozen-status
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cases import SCHEMA_EXTRACTOR, SCHEMA_STITCH, ExtractorReport, HarnessError, StitchReport
from .ci import run_self_check
from .frozen import FROZEN_ENV, load_frozen
from .gates import score_extractor, score_stitch
from .generator import CASE_IDS, generate, generate_suite
from .image import read_png
from .known_bad import KNOWN_BAD
from .ratings import dump_ratings, latest, load_ratings, lookup
from .store import write_suite


def _cmd_ci() -> int:
    errors = run_self_check()
    if errors:
        print("stitch harness self-check failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print(f"stitch harness self-check ok ({len(CASE_IDS)} synthetic cases, gpu-free)")
    return 0


def _cmd_list() -> int:
    print("synthetic cases:")
    for case_id in CASE_IDS:
        print(f"  {case_id}")
    print("known-bad placeholders (synthetic stand-ins until the owner freezes the real clips):")
    for spec in KNOWN_BAD:
        print(f"  {spec.case_id}: {spec.failure}")
    return 0


def _cmd_generate(out: Path, seed: int) -> int:
    manifest = write_suite(out, generate_suite(seed=seed))
    print(manifest)
    return 0


def _cmd_import(path: Path, out: Path | None) -> int:
    rows = load_ratings(path)
    payload = dump_ratings(list(latest(rows).values()))
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if out is None:
        sys.stdout.write(text)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(out)
    return 0


def _cmd_score(case_id: str, report_path: Path, panorama: Path | None, ratings: Path | None, side: str) -> int:
    case = generate(case_id)
    try:
        raw = json.loads(report_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"{report_path}: {exc}", file=sys.stderr)
        return 2
    human = None
    if ratings is not None:
        row = lookup(load_ratings(ratings), case_id, side)
        if row is not None:
            human = row.score
    schema = raw.get("schema") if isinstance(raw, dict) else None
    if schema == SCHEMA_STITCH:
        report = StitchReport.from_dict(raw)
        image = read_png(panorama.read_bytes()) if panorama is not None else None
        scored = score_stitch(case, report, image, human_score=human)
    elif schema == SCHEMA_EXTRACTOR:
        if human is not None:
            print(
                "owner scores decide stitch reports; extractor scoring ignores them",
                file=sys.stderr,
            )
        scored = score_extractor(case, ExtractorReport.from_dict(raw))
    else:
        print(f"report schema must be {SCHEMA_STITCH} or {SCHEMA_EXTRACTOR}", file=sys.stderr)
        return 2
    json.dump(scored.to_dict(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if scored.passed else 1


def _cmd_frozen(root: Path | None) -> int:
    status = load_frozen(root)
    json.dump(status.to_dict(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if not status.errors else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stitch_harness", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ci", help="run the GPU-free self-check")
    sub.add_parser("list", help="list synthetic cases and known-bad placeholders")

    generate = sub.add_parser("generate", help="write the synthetic suite to a directory")
    generate.add_argument("--out", type=Path, required=True)
    generate.add_argument("--seed", type=int, default=137)

    ratings = sub.add_parser("import-ratings", help="read an Inspect verdict log or ratings JSON")
    ratings.add_argument("--file", type=Path, required=True)
    ratings.add_argument("--out", type=Path)

    score = sub.add_parser("score", help="score a stitch or extractor report against a synthetic case")
    score.add_argument("--case", required=True, choices=CASE_IDS)
    score.add_argument("--report", type=Path, required=True)
    score.add_argument("--panorama", type=Path)
    score.add_argument("--ratings", type=Path)
    score.add_argument("--side", default="candidate", choices=("candidate", "baseline"))

    frozen = sub.add_parser(
        "frozen-status",
        help=f"report the owner's frozen set ({FROZEN_ENV}); missing is normal in CI",
    )
    frozen.add_argument("--root", type=Path)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ci":
            return _cmd_ci()
        if args.command == "list":
            return _cmd_list()
        if args.command == "generate":
            return _cmd_generate(args.out, args.seed)
        if args.command == "import-ratings":
            return _cmd_import(args.file, args.out)
        if args.command == "score":
            return _cmd_score(args.case, args.report, args.panorama, args.ratings, args.side)
        if args.command == "frozen-status":
            return _cmd_frozen(args.root)
    except HarnessError as exc:
        print(exc, file=sys.stderr)
        return 2
    return 2
