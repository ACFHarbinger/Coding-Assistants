"""CLI for Stitcher v0 benchmark, single-clip run, and blind A/B rating workflow (#143)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image as PilImage

from .asp_sidecars import (
    build_adjustments_payload,
    build_match_graph_payload,
    rerun_from_adjustments,
)
from .blind_ab import record_blind_rating, reveal_blind_ab_session
from .job import run as run_stitch_job
from .layouts import ALIGNMENT_MODES, PAN_ENGINES, PAN_MODES, STITCH_MODES
from .runner import load_frame_dir, run_benchmark, stitch_frames


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stitch",
        description="Clean-room Stitcher v0 benchmark and blind A/B harness (#143).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_bench = sub.add_parser("benchmark", help="Run Stitcher v0 vs adjacent_sad on harness/")
    p_bench.add_argument("--case", action="append", dest="cases", default=None, help="Restrict to specific case id(s)")
    p_bench.add_argument("--blind-ab-dir", type=Path, default=None, help="Emit randomized blind A/B review bundle")
    p_bench.add_argument("--seed", type=int, default=143, help="Random seed for blind A/B ordering")
    p_bench.add_argument("--json", action="store_true", dest="as_json", help="Emit raw JSON report")

    p_run = sub.add_parser("run", help="Stitch a directory of PNG/JPG frames")
    p_run.add_argument("frames_dir", type=Path, help="Directory of sorted RGB frames")
    p_run.add_argument("--out", type=Path, required=True, help="Output directory for panorama + poses.json")
    p_run.add_argument("--mode", choices=("skip", "adjacent"), default="skip")
    p_run.add_argument("--max-skip", type=int, default=4)

    p_rate = sub.add_parser("rate", help="Record one blind A/B owner rating (0-4 + separate vetoes)")
    p_rate.add_argument("session_dir", type=Path, help="Blind A/B session directory")
    p_rate.add_argument("--case", required=True, help="Case id")
    p_rate.add_argument("--prefer", required=True, choices=("A", "B", "tie", "a", "b"))
    p_rate.add_argument("--score-a", type=int, required=True)
    p_rate.add_argument("--score-b", type=int, required=True)
    p_rate.add_argument("--torn-face-a", action="store_true")
    p_rate.add_argument("--duplicated-body-a", action="store_true")
    p_rate.add_argument("--torn-face-b", action="store_true")
    p_rate.add_argument("--duplicated-body-b", action="store_true")
    p_rate.add_argument("--note", default="")

    p_rev = sub.add_parser("reveal", help="Unblind and summarize a rated A/B session")
    p_rev.add_argument("session_dir", type=Path, help="Blind A/B session directory")

    p_merge = sub.add_parser("merge", help="Run a Merge-tab stitch job (all 7 modes, #199)")
    p_merge.add_argument("inputs", nargs="+", help="Ordered input image paths")
    p_merge.add_argument("--mode", choices=STITCH_MODES, default="horizontal")
    p_merge.add_argument("--spacing", type=int, default=0)
    p_merge.add_argument("--alignment", choices=ALIGNMENT_MODES, default="default")
    p_merge.add_argument("--gif-ms", type=int, default=100)
    p_merge.add_argument("--pan-engine", choices=PAN_ENGINES, default="asp")
    p_merge.add_argument("--pan-mode", choices=PAN_MODES, default="skip")
    p_merge.add_argument("--out-dir", default=None)
    p_merge.add_argument("--stem", required=True)
    p_merge.add_argument("--no-catalog", action="store_true")

    p_adj = sub.add_parser(
        "apply-adjustments",
        help="Re-run ASP compositing from an edited adjustments.json file (#205)",
    )
    p_adj.add_argument("adjustments", type=Path, help="Path to rp-stitch-adjustments@1 JSON")
    p_adj.add_argument("--out-dir", type=Path, default=None, help="Output directory (defaults to adjustments parent)")
    p_adj.add_argument("--stem", default=None, help="Override output stem (defaults to adjustments stem)")
    p_adj.add_argument("--catalog", action="store_true", help="Insert resulting stitch into the catalog")

    return parser


def _print_benchmark_table(result: dict) -> None:
    print(
        f"{'Case':<20}  {'Base RMSE':>9}  {'Adj RMSE':>9}  {'Skip RMSE':>9}  "
        f"{'ScaleErr':>8}  {'Vetoes':<16}  {'BeatsBase':<9}  {'Pass'}"
    )
    print("-" * 98)
    for row in result["cases"]:
        b = row["baseline_adjacent_sad"]
        a = row["stitcher_v0_adjacent"]
        s = row["stitcher_v0_skip"]
        vetoes = ",".join(s["failed_vetoes"]) if s["failed_vetoes"] else "none"
        print(
            f"{row['case_id']:<20}  {b['translation_rmse']:9.4f}  {a['translation_rmse']:9.4f}  "
            f"{s['translation_rmse']:9.4f}  {s['scale_error']:8.4f}  {vetoes:<16}  "
            f"{str(row['beats_adjacent_sad']):<9}  {s['passed']}"
        )
    print("-" * 98)
    print(
        f"Summary: all_passed={result['all_passed']}  "
        f"all_beat_baseline={result['all_beat_baseline']}  "
        f"zero_vetoes={result['zero_vetoes']}"
    )
    frozen = result.get("frozen_eval") or {}
    print(f"Frozen set: available={frozen.get('available')} ({frozen.get('reason')})")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "benchmark":
        cases = tuple(args.cases) if args.cases else None
        result = run_benchmark(cases=cases, blind_ab_dir=args.blind_ab_dir, ab_seed=args.seed)
        if args.as_json:
            print(json.dumps(result, indent=2))
        else:
            _print_benchmark_table(result)
        return 0 if (result["all_passed"] and result["all_beat_baseline"]) else 1

    if args.command == "run":
        frame_paths = sorted(
            p
            for p in args.frames_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
        )
        frames = load_frame_dir(args.frames_dir)
        out = stitch_frames(frames, mode=args.mode, max_skip=args.max_skip)
        args.out.mkdir(parents=True, exist_ok=True)
        pano_path = args.out / "panorama.png"
        poses_path = args.out / "poses.json"
        mg_path = args.out / "match_graph.json"
        adj_path = args.out / "adjustments.json"
        PilImage.fromarray(out.anchor_rgb, mode="RGB").save(args.out / "anchor_composite.png")
        PilImage.fromarray(out.panorama_rgb, mode="RGB").save(pano_path)
        meta = {
            "schema": "rp-stitch-poses@1",
            "engine": "asp",
            "method": out.method,
            "mode": out.mode,
            "pan_mode": out.mode,
            "anchor": out.poses.anchor,
            "used_edges": out.poses.used_edges,
            "inlier_edges": out.poses.inlier_edges,
            "mean_residual_px": out.poses.mean_residual_px,
            "panorama_origin": list(out.panorama_origin),
            "match_graph_path": str(mg_path),
            "adjustments_path": str(adj_path),
            "poses": [{"tx": p.tx, "ty": p.ty, "scale": p.scale} for p in out.poses.poses],
        }
        poses_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        mg_payload = build_match_graph_payload(
            out, input_paths=frame_paths, output_path=pano_path, poses_path=poses_path
        )
        mg_path.write_text(json.dumps(mg_payload, indent=2) + "\n", encoding="utf-8")
        adj_payload = build_adjustments_payload(
            out,
            input_paths=frame_paths,
            output_path=pano_path,
            stem=args.frames_dir.name or "panorama",
            poses_path=poses_path,
            match_graph_path=mg_path,
            adjustments_path=adj_path,
        )
        adj_path.write_text(json.dumps(adj_payload, indent=2) + "\n", encoding="utf-8")
        print(
            f"Wrote {pano_path}, {poses_path}, {mg_path}, and {adj_path} ({len(frames)} frames)"
        )
        return 0

    if args.command == "rate":
        row = record_blind_rating(
            args.session_dir,
            case_id=args.case,
            preference=args.prefer,
            score_a=args.score_a,
            score_b=args.score_b,
            torn_face_a=args.torn_face_a,
            duplicated_body_a=args.duplicated_body_a,
            torn_face_b=args.torn_face_b,
            duplicated_body_b=args.duplicated_body_b,
            note=args.note,
        )
        print(json.dumps(row, indent=2))
        return 0

    if args.command == "reveal":
        summary = reveal_blind_ab_session(args.session_dir)
        print(json.dumps(summary, indent=2))
        return 0

    if args.command == "merge":
        res = run_stitch_job(
            {
                "inputs": list(args.inputs),
                "mode": args.mode,
                "spacing": args.spacing,
                "alignment": args.alignment,
                "gif_ms": args.gif_ms,
                "pan_engine": args.pan_engine,
                "pan_mode": args.pan_mode,
                "out_dir": args.out_dir,
                "stem": args.stem,
                "catalog": not args.no_catalog,
            }
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "apply-adjustments":
        res = rerun_from_adjustments(
            args.adjustments,
            out_dir=args.out_dir,
            stem=args.stem,
            catalog=bool(args.catalog),
        )
        print(json.dumps(res, indent=2))
        return 0

    return 2
