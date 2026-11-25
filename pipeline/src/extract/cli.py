"""CLI entrypoint for ``python3 -m pipeline.src.extract``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from pipeline.src.catalog import db as catalog_db

from . import desk, still
from . import job as desk_job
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
        help="Run extractor v0 against all harness/ synthetic cases and score_extractor.",
    )
    p_bench.add_argument("--seed", type=int, default=137)
    p_bench.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    # #198 desk backend calls (same module, routed by control in #202).
    p_probe = sub.add_parser("probe", help="Probe one video or folder (desk #198).")
    p_probe.add_argument("source", type=Path)

    p_snap = sub.add_parser("snapshot", help="Write {stem}_snap_{t_ms}ms.png (desk #198).")
    p_snap.add_argument("source", type=Path)
    p_snap.add_argument("--t-ms", type=int, required=True)
    p_snap.add_argument("--out", type=Path, default=None)
    p_snap.add_argument("--size", default="native", choices=sorted(desk.SIZE_PRESETS))
    p_snap.add_argument("--vertical", action="store_true")
    p_snap.add_argument("--fit", default="pad", choices=desk.FIT_MODES)

    p_export = sub.add_parser("export", help="Muted GIF/MP4 range export (desk #198).")
    p_export.add_argument("source", type=Path)
    p_export.add_argument("--start-ms", type=int, required=True)
    p_export.add_argument("--end-ms", type=int, required=True)
    p_export.add_argument("--format", default="mp4", choices=("gif", "mp4"))
    p_export.add_argument("--fps", type=int, default=24)
    p_export.add_argument("--size", default="native", choices=sorted(desk.SIZE_PRESETS))
    p_export.add_argument("--vertical", action="store_true")
    p_export.add_argument("--out", type=Path, default=None)
    p_export.add_argument("--fit", default="pad", choices=desk.FIT_MODES)
    p_export.add_argument("--colors", type=int, default=256, help="GIF palette size 2..256")
    p_export.add_argument("--audio", action="store_true", help="mp4 only; default muted")
    p_export.add_argument("--speed", type=float, default=1.0, help="0.25..4")
    p_export.add_argument("--cuts-ms", default=None,
                          help='JSON [[start,end],...] ranges CUT OUT of the export (absolute ms)')
    p_export.add_argument("--progress", action="store_true", help="print progress to stderr")

    p_still = sub.add_parser("still", help="One JPEG frame at t_ms (fast scrub preview).")
    p_still.add_argument("source", type=Path)
    p_still.add_argument("--t-ms", type=int, required=True)
    p_still.add_argument("--out", type=Path, required=True, help="output .jpg path")
    p_still.add_argument("--width", type=int, default=640)
    p_still.add_argument("--fast", action="store_true", help="snap to keyframe (no accurate seek)")

    p_thumb = sub.add_parser("thumb", help="Resize an image to a max width as JPEG.")
    p_thumb.add_argument("source", type=Path)
    p_thumb.add_argument("--out", type=Path, required=True, help="output .jpg path")
    p_thumb.add_argument("--width", type=int, default=240)

    p_desk = sub.add_parser(
        "desk-extract", help="Run the desk extract modes (interval/scene/mpdecimate/v0, #198)."
    )
    p_desk.add_argument("source", type=Path)
    p_desk.add_argument("--out", type=Path, required=True)
    p_desk.add_argument("--mode", default="v0", choices=sorted(desk.EXTRACT_MODES))
    p_desk.add_argument("--interval", type=int, default=1)
    p_desk.add_argument("--scene-threshold", type=float, default=0.2)
    p_desk.add_argument("--start-ms", type=int, default=None)
    p_desk.add_argument("--end-ms", type=int, default=None)
    p_desk.add_argument("--size", default="native", choices=sorted(desk.SIZE_PRESETS))
    p_desk.add_argument("--vertical", action="store_true")
    p_desk.add_argument("--fit", default="pad", choices=desk.FIT_MODES)
    p_desk.add_argument("--smart", default=None, choices=desk.SMART_METHODS,
                        help="with --mode interval: also apply mpdecimate/scene (Image-Toolkit chain)")
    p_desk.add_argument("--naming", default="index", choices=desk.NAMING_MODES,
                        help="t_ms -> {stem}_{t_ms}ms.png")
    p_desk.add_argument("--bit-depth", type=int, choices=(8, 16), default=8)
    p_desk.add_argument("--max-frames", type=int, default=None)
    p_desk.add_argument("--content-tier", default="T1", choices=("T0", "T1", "T2"))
    p_desk.add_argument("--catalog", type=Path, default=None)
    p_desk.add_argument("--no-resume", action="store_true",
                        help="#206: re-extract even when a complete run dir exists")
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

    if args.cmd == "probe":
        print(json.dumps(desk.probe_source(args.source), indent=2))
        return 0
    if args.cmd == "snapshot":
        print(
            json.dumps(
                desk.snapshot_frame(
                    args.source,
                    args.t_ms,
                    args.out,
                    size=args.size,
                    vertical=args.vertical,
                    fit=args.fit,
                ),
                indent=2,
            )
        )
        return 0
    if args.cmd == "still":
        print(json.dumps(still.still_frame(args.source, args.t_ms, args.out, width=args.width,
                                           accurate=not args.fast)))
        return 0
    if args.cmd == "thumb":
        print(json.dumps(still.thumb_image(args.source, args.out, width=args.width)))
        return 0
    if args.cmd == "export":
        params = {
            "action": "export", "source": str(args.source), "start_ms": args.start_ms,
            "end_ms": args.end_ms, "format": args.format, "fps": args.fps, "size": args.size,
            "vertical": args.vertical, "fit": args.fit, "colors": args.colors,
            "audio": args.audio, "speed": args.speed,
            "cuts_ms": json.loads(args.cuts_ms) if args.cuts_ms else None,
            "out_dir": str(args.out) if args.out else None,
        }
        emit = (lambda p, s: print(f"[{p:.0%}] {s}", file=sys.stderr)) if args.progress else None
        try:
            print(json.dumps(desk_job.run(params, emit), indent=2))
        except desk_job._Cancelled:
            print(json.dumps({"ok": False, "state": "cancelled"}), file=sys.stderr)
            return 130
        return 0
    if args.cmd == "desk-extract":
        params: dict = {
            "source": str(args.source),
            "out_dir": str(args.out),
            "mode": args.mode,
            "interval": args.interval,
            "scene_threshold": args.scene_threshold,
            "size": args.size,
            "vertical": args.vertical,
            "fit": args.fit,
            "smart": args.smart,
            "naming": args.naming,
            "bit_depth": args.bit_depth,
            "max_frames": args.max_frames,
            "content_tier": args.content_tier,
            "catalog": args.catalog is not None,
            "catalog_path": str(args.catalog) if args.catalog is not None else None,
        }
        if args.start_ms is not None and args.end_ms is not None:
            params["range"] = {"start_ms": args.start_ms, "end_ms": args.end_ms}
        params["resume"] = not args.no_resume
        try:
            result = desk_job.run(params, lambda p, s: print(f"[{p:.0%}] {s}", file=sys.stderr))
        except desk_job._Cancelled:
            print(json.dumps({"ok": False, "state": "cancelled"}), file=sys.stderr)
            return 130
        print(json.dumps({k: v for k, v in result.items() if k != "catalog_rows"}, indent=2))
        return 0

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
