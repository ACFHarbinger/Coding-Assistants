"""CLI entrypoint for ``python3 -m pipeline.src.extract``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from pipeline.src.catalog import db as catalog_db

from .runner import benchmark_synthetic, extract_folder, extract_video


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python3 -m pipeline.src.extract",
        description="Rogue Play frame extractor v0 (ffmpeg + SBD + IVTC + MC hold dedup + quality)",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    p_vid = sub.add_parser("video", help="Extract frames and metadata from one video file.")
    p_vid.add_argument("video", type=Path, help="Input video file.")
    p_vid.add_argument("--out", type=Path, required=True, help="Output directory.")
    p_vid.add_argument("--parent-video-id", default=None, help="Explicit parent_video_id.")
    p_vid.add_argument("--bit-depth", type=int, choices=(8, 16), default=8)
    p_vid.add_argument("--max-frames", type=int, default=None)
    p_vid.add_argument("--content-tier", default="T1", choices=("T0", "T1", "T2"))
    p_vid.add_argument("--catalog", type=Path, default=None, help="Optional SQLite catalog path.")
    p_vid.add_argument("--keep-only", action="store_true", help="Write catalog rows only for kept frames.")
    p_vid.add_argument("--no-scenedetect", action="store_true", help="Force stdlib SBD fallback.")

    p_dir = sub.add_parser("folder", help="Extract all videos from an episode folder.")
    p_dir.add_argument("folder", type=Path, help="Input folder containing video files.")
    p_dir.add_argument("--out", type=Path, required=True, help="Output directory.")
    p_dir.add_argument("--bit-depth", type=int, choices=(8, 16), default=8)
    p_dir.add_argument("--max-frames", type=int, default=None)
    p_dir.add_argument("--content-tier", default="T1", choices=("T0", "T1", "T2"))
    p_dir.add_argument("--catalog", type=Path, default=None, help="Optional SQLite catalog path.")
    p_dir.add_argument("--keep-only", action="store_true", help="Write catalog rows only for kept frames.")
    p_dir.add_argument("--no-scenedetect", action="store_true", help="Force stdlib SBD fallback.")

    p_bench = sub.add_parser(
        "benchmark",
        help="Run extractor v0 against all tools/stitch_harness synthetic cases and score_extractor.",
    )
    p_bench.add_argument("--seed", type=int, default=137)
    p_bench.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd == "benchmark":
        scored = benchmark_synthetic(seed=args.seed)
        all_ok = all(score.passed for _, score in scored)
        if args.json:
            payload = {
                "passed": all_ok,
                "cases": [score.to_dict() for _, score in scored],
            }
            print(json.dumps(payload, indent=2))
        else:
            for report, score in scored:
                status = "PASS" if score.passed else "FAIL"
                details = ", ".join(
                    f"{g.name}={'ok' if g.passed else 'FAIL'}"
                    + (f"({g.value:.2f})" if g.value is not None else "")
                    for g in score.gates
                )
                print(f"[{status}] {report.case_id:<20} {details}")
            print(
                f"Benchmark: {sum(1 for _, s in scored if s.passed)}/{len(scored)} cases passed"
            )
        return 0 if all_ok else 1

    cat: catalog_db.Catalog | None = None
    try:
        if args.catalog is not None:
            cat = catalog_db.connect(args.catalog)
        if args.cmd == "video":
            res = extract_video(
                args.video,
                args.out,
                parent_video_id=args.parent_video_id,
                bit_depth=args.bit_depth,
                max_frames=args.max_frames,
                prefer_scenedetect=not args.no_scenedetect,
                content_tier=args.content_tier,
                catalog=cat,
                keep_only_in_catalog=args.keep_only,
            )
            print(
                json.dumps(
                    {
                        "video": str(res.video_path),
                        "parent_video_id": res.parent_video_id,
                        "cadence": res.cadence.mode,
                        "shots": len(res.shots),
                        "total_frames": res.total_frames,
                        "kept_frames": res.kept_frames,
                        "catalog_inserted": res.catalog_inserted,
                        "frames_jsonl": str(res.frames_jsonl),
                        "report_json": str(res.report_json),
                    },
                    indent=2,
                )
            )
            return 0
        if args.cmd == "folder":
            res = extract_folder(
                args.folder,
                args.out,
                bit_depth=args.bit_depth,
                max_frames_per_video=args.max_frames,
                prefer_scenedetect=not args.no_scenedetect,
                content_tier=args.content_tier,
                catalog=cat,
                keep_only_in_catalog=args.keep_only,
            )
            print(
                json.dumps(
                    {
                        "folder": str(res.folder),
                        "videos": len(res.videos),
                        "summary_json": str(res.summary_json),
                        "catalog_rows_jsonl": str(res.catalog_rows_jsonl),
                    },
                    indent=2,
                )
            )
            return 0
    finally:
        if cat is not None:
            cat.close()
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
