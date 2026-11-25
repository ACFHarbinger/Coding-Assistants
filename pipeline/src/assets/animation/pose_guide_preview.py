#!/usr/bin/env python3
"""Motion-guide candidate previews from real mocap (T116).

Wraps ``pose_from_bvh.py``: resolves the clip's skeleton, speed-scans it,
cuts a window around the fastest motion of the chosen joint group
(wrists for strikes/blocks, wrists+feet for step-and-counter), renders the
guide (skeleton + silhouette + strip + GIF), and produces the two owner
review artefacts:

- ``composite.png`` — the locked still with the fitted skeleton overlaid at
  frame 0 and at the wrist-speed peak, side by side;
- a printed numeric read of the T111 animation-principles checklist
  (upright height, weight transfer, anticipation, settle), plus a
  ``guide.json`` manifest next to the frames.

Nothing here judges the clip: the numbers are printed, not gated, and no
candidate is claimed good. GPU-free (Blender headless on CPU).

    python3 pose_guide_preview.py temp/mocap/cmu/02_05.bvh \
        --label cmu-02_05-thrust --kind thrust --out-dir <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.animation import pose_from_bvh, pose_motion  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR

STILL = Path("game/art/concepts/cards/measured_cut-locked.jpg")
WINDOW_S = 3.0

# Joint groups per candidate kind (OpenPose names on the scan output side we
# use bone names from the mapping; here we name the OpenPose joints).
GROUPS = {
    "thrust": ("Rwr", "Lwr"),
    "strike": ("Rwr", "Lwr"),
    "parry": ("Rwr", "Lwr"),
    "counter": ("Rwr", "Lwr", "Rank", "Lank"),
}

_WRIST = ("Rwr", "Lwr")


def checklist_metrics(fractions: Sequence[dict[str, tuple[float, float]]]) -> dict[str, Any]:
    """Numeric read of the T111 checklist on fitted joint fractions.

    Front-orthographic honesty: depth motion (a forward step toward the
    viewer) is invisible to these numbers; only its side-effects (pelvis
    sway, hip height, arm path) show.
    """
    n = len(fractions)
    nose_y = [f["nose"][1] for f in fractions]
    pelvis = [
        ((f["Rhip"][0] + f["Lhip"][0]) / 2, (f["Rhip"][1] + f["Lhip"][1]) / 2) for f in fractions
    ]
    wrists = [
        (
            abs(f["Rwr"][0] - fractions[i - 1]["Rwr"][0])
            + abs(f["Rwr"][1] - fractions[i - 1]["Rwr"][1])
            + abs(f["Lwr"][0] - fractions[i - 1]["Lwr"][0])
            + abs(f["Lwr"][1] - fractions[i - 1]["Lwr"][1])
        )
        / 2
        for i, f in enumerate(fractions)
        if i > 0
    ]
    peak = max(range(len(wrists)), key=lambda i: wrists[i]) + 1 if wrists else 0  # frame index
    upright_delta = max(nose_y) - min(nose_y)
    pelvis_x_range = max(p[0] for p in pelvis) - min(p[0] for p in pelvis)
    pelvis_y_range = max(p[1] for p in pelvis) - min(p[1] for p in pelvis)
    pre_travel = sum(wrists[:peak]) if wrists else 0.0
    total_travel = sum(wrists)
    settle = (
        sum(wrists[int(len(wrists) * 0.8) :]) / max(1, len(wrists) - int(len(wrists) * 0.8))
        if wrists
        else 0.0
    )
    peak_speed = max(wrists) if wrists else 0.0
    return {
        "frames": n,
        "upright_nose_y_range_frac": round(upright_delta, 4),
        "upright_within_3pct": bool(upright_delta <= 0.03),
        "pelvis_x_range_frac": round(pelvis_x_range, 4),
        "pelvis_y_range_frac": round(pelvis_y_range, 4),
        "wrist_peak_frame": peak,
        "wrist_peak_at_frac": round(peak / max(1, n - 1), 3),
        "wrist_pre_peak_travel_frac": round(pre_travel / total_travel, 3) if total_travel else 0.0,
        "wrist_settle_vs_peak": round(settle / peak_speed, 3) if peak_speed else 0.0,
        "depth_note": "front orthographic: forward steps are invisible except via pelvis sway",
    }


def constraints_3d(
    positions: Sequence[dict[str, tuple[float, float, float]]],
    mapping: dict[str, str],
    *,
    pelvis_drop_max: float = 0.08,
) -> list[str]:
    """Pre-render window check: pelvis (hip midpoint) must not sink.

    Heights are world-z, so this is view-independent; ``positions`` must
    cover the same frames as the window being considered.
    """
    pelvis = [(pose[mapping["Rhip"]][2] + pose[mapping["Lhip"]][2]) / 2 for pose in positions]
    z0 = pelvis[0]
    if z0 <= 0:
        return ["pelvis at or below ground level; window looks broken"]
    drop = 1.0 - min(pelvis) / z0
    if drop > pelvis_drop_max:
        return [f"pelvis sinks {drop:.1%} (limit {pelvis_drop_max:.0%})"]
    return []


def head_in_frame(fractions: Sequence[dict[str, tuple[float, float]]]) -> list[str]:
    """Post-fit check: the nose must stay inside the frame on every output frame."""
    for i, frac in enumerate(fractions):
        y = frac["nose"][1]
        if not 0.02 <= y <= 0.98:
            return [f"nose leaves the frame at output frame {i} (y={y:.3f})"]
    return []


def overlay_on_still(still: Path, joints: dict[str, tuple[float, float]], size: tuple[int, int]):
    """The still dimmed with the fitted skeleton drawn on top (review aid)."""
    from PIL import Image, ImageDraw, ImageEnhance

    with Image.open(still) as source:
        canvas = source.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    canvas = ImageEnhance.Brightness(canvas).enhance(0.5)
    draw = ImageDraw.Draw(canvas)
    width, height = size
    pixels = {name: (x * width, y * height) for name, (x, y) in joints.items()}
    stick = max(3, min(size) // pose_motion.STROKE_DIVISOR)
    for i, (a, b) in enumerate(pose_motion.BONES):
        color = pose_motion.BONE_COLORS[min(i, len(pose_motion.BONE_COLORS) - 1)]
        p_a, p_b = pixels[pose_motion.KEYPOINTS[a - 1]], pixels[pose_motion.KEYPOINTS[b - 1]]
        draw.line([p_a, p_b], fill=color, width=stick)
    dot = max(2, stick // 2)
    for name in pose_motion.KEYPOINTS:
        p = pixels[name]
        draw.ellipse(
            [p[0] - dot, p[1] - dot, p[0] + dot, p[1] + dot],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
        )
    return canvas


def composite_preview(
    still: Path,
    fractions: Sequence[dict[str, tuple[float, float]]],
    *,
    peak_frame: int,
    size: tuple[int, int],
    labels: Sequence[str] = ("locked still", "frame 0 (fit)", "peak frame"),
) -> Any:
    """Side-by-side: still | frame 0 overlay | peak-frame overlay."""
    from PIL import Image, ImageDraw

    with Image.open(still) as source:
        base = source.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    panels = [base, overlay_on_still(still, fractions[0], size)]
    peak = min(max(peak_frame, 0), len(fractions) - 1)
    if peak != 0:
        panels.append(overlay_on_still(still, fractions[peak], size))
    pad, label_h = 8, 18
    sheet = Image.new(
        "RGB",
        (pad + len(panels) * (size[0] + pad), pad + label_h + size[1] + pad),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    for index, panel in enumerate(panels):
        left = pad + index * (size[0] + pad)
        sheet.paste(panel, (left, pad + label_h))
        label = labels[index] if index < len(labels) else f"panel {index}"
        draw.text((left + 2, pad + 3), label, fill=(230, 230, 230))
    return sheet


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_candidate(
    bvh: Path,
    out_dir: Path,
    *,
    blender: Path,
    kind: str,
    label: str,
    still: Path = STILL,
    frames: int = 65,
    size: tuple[int, int] = (480, 640),
    window: tuple[int, int] | None = None,
    window_s: float = WINDOW_S,
    yaw: float = 0.0,
    ease_in: int = 0,
    speed: float = 1.0,
    hold_last: int = 0,
    start_pose: Path | None = None,
    constrain: bool = True,
    pelvis_drop_max: float = 0.08,
    max_trials: int = 8,
) -> dict[str, Any]:
    """One candidate guide: window -> fit -> render -> composite -> metrics.

    Auto windows are constraint-checked (pelvis sink, head leaving the
    frame); rejected trials are logged to the manifest. Fails loudly when
    no tried window passes. ``start_pose`` (T132) swaps the ease-in anchor
    from the still joints to another rp-still-joints@1 file (calm start).
    """
    total, source_fps = pose_from_bvh.parse_bvh_header(bvh)
    bones = pose_from_bvh.blender_bone_names(bvh, blender)
    mapping = pose_from_bvh.resolve_joints(bones)
    trials: list[str] = []
    if window is None:
        group = GROUPS.get(kind, GROUPS["strike"])
        bone_group = [mapping[j] for j in group]
        speeds = pose_from_bvh.blender_speed_scan(bvh, blender, list(mapping.values()))
        candidates = pose_from_bvh.pick_window(
            speeds,
            bone_group,
            fps=source_fps,
            total_frames=total,
            duration_s=window_s,
            top=max_trials,
        )
        result = None
        for start, end in candidates:
            if constrain:
                problems = constraints_3d(
                    pose_from_bvh.blender_positions(bvh, blender, start, end),
                    mapping,
                    pelvis_drop_max=pelvis_drop_max,
                )
                if problems:
                    trials.append(f"f{start}-{end}: {', '.join(problems)}")
                    continue
            attempt = pose_from_bvh.convert(
                bvh,
                out_dir,
                blender=blender,
                frame_start=start,
                frame_end=end,
                frames=frames,
                size=size,
                yaw=yaw,
                ease_in=ease_in,
                speed=speed,
                hold_last=hold_last,
                start_pose=start_pose,
            )
            problems = head_in_frame(attempt.fractions or ()) if constrain else []
            if problems:
                trials.append(f"f{start}-{end}: {', '.join(problems)}")
                continue
            window = (start, end)
            result = attempt
            break
        if result is None or window is None:
            raise RuntimeError(
                f"no window passed the constraints after {len(candidates)} tries: "
                + ("; ".join(trials) if trials else "no candidates")
            )
    else:
        result = pose_from_bvh.convert(
            bvh,
            out_dir,
            blender=blender,
            frame_start=window[0],
            frame_end=window[1],
            frames=frames,
            size=size,
            yaw=yaw,
            ease_in=ease_in,
            speed=speed,
            hold_last=hold_last,
            start_pose=start_pose,
        )
    if result.fractions is None:
        raise RuntimeError("convert() returned no fractions")
    metrics = checklist_metrics(result.fractions)
    composite = composite_preview(
        still, result.fractions, peak_frame=metrics["wrist_peak_frame"], size=size
    )
    composite_path = out_dir / "composite.png"
    composite.save(composite_path)
    manifest = {
        "format": "rp-guide-preview@1",
        "label": label,
        "kind": kind,
        "source_bvh": str(bvh),
        "source_sha256": _sha256(bvh),
        "source_fps": source_fps,
        "window_frames": list(result.source_span or window),
        "window_s": round(
            ((result.source_span or window)[1] - (result.source_span or window)[0] + 1)
            / source_fps,
            3,
        ),
        "output_frames": frames,
        "size": list(size),
        "fit_scale": result.fit_scale,
        "fit_mean_error_px": result.fit_error,
        "yaw": yaw,
        "ease_in": ease_in,
        "speed": speed,
        "hold_last": hold_last,
        "start_pose": str(start_pose) if start_pose is not None else None,
        "wrist_track": {
            "Rwr": [[round(x, 4), round(y, 4)] for x, y in (f["Rwr"] for f in result.fractions)],
            "Lwr": [[round(x, 4), round(y, 4)] for x, y in (f["Lwr"] for f in result.fractions)],
        },
        "window_trials_rejected": trials,
        "checklist": metrics,
        "note": "advisory preview; not claimed good; owner approval required before any generation",
    }
    manifest_path = out_dir / "guide.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "manifest": manifest,
        "composite": composite_path,
        "manifest_path": manifest_path,
        "result": result,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("bvh", type=Path, help="BVH motion clip")
    parser.add_argument("--label", required=True, help="candidate id (used for the out dir)")
    parser.add_argument(
        "--kind",
        choices=sorted(GROUPS),
        default="strike",
        help="joint group for the auto window (default: strike)",
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--still", type=Path, default=STILL)
    parser.add_argument("--frames", type=int, default=65)
    parser.add_argument("--window-start", type=int, default=None, help="manual BVH window start")
    parser.add_argument("--window-end", type=int, default=None, help="manual BVH window end")
    parser.add_argument("--yaw", type=float, default=0.0, help="rotate the figure (degrees)")
    parser.add_argument(
        "--ease-in",
        type=int,
        default=0,
        metavar="N",
        help="blend the first N frames from the still",
    )
    parser.add_argument(
        "--speed", type=float, default=1.0, help="time-stretch: < 1 slows, > 1 speeds up"
    )
    parser.add_argument(
        "--hold-last",
        type=int,
        default=0,
        metavar="N",
        help="repeat the final motion frame N times (held guard)",
    )
    parser.add_argument(
        "--start-pose",
        type=Path,
        default=None,
        help="rp-still-joints@1 ease-in anchor (default: the still joints)",
    )
    parser.add_argument(
        "--no-constraints",
        action="store_true",
        help="skip the pelvis-sink / head-in-frame window checks",
    )
    parser.add_argument(
        "--window-s",
        type=float,
        default=WINDOW_S,
        help="auto window length in seconds of source motion (default 3.0)",
    )
    parser.add_argument(
        "--pelvis-drop-max",
        type=float,
        default=0.08,
        help="max pelvis sink fraction for a passing window (default 0.08)",
    )
    parser.add_argument("--blender", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)

    blender = args.blender or pose_from_bvh._find_blender()
    if blender is None:
        print("pose_guide_preview: no Blender binary found", file=sys.stderr)
        return 2
    window = None
    if args.window_start is not None or args.window_end is not None:
        if args.window_start is None or args.window_end is None:
            print(
                "pose_guide_preview: --window-start and --window-end go together", file=sys.stderr
            )
            return 2
        window = (args.window_start, args.window_end)
    try:
        built = build_candidate(
            args.bvh,
            args.out_dir,
            blender=blender,
            kind=args.kind,
            label=args.label,
            still=args.still,
            frames=args.frames,
            window=window,
            yaw=args.yaw,
            ease_in=args.ease_in,
            speed=args.speed,
            hold_last=args.hold_last,
            start_pose=args.start_pose,
            constrain=not args.no_constraints,
            pelvis_drop_max=args.pelvis_drop_max,
            window_s=args.window_s,
        )
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"pose_guide_preview: {exc}", file=sys.stderr)
        return 2
    manifest = built["manifest"]
    checklist = manifest["checklist"]
    print(
        f"guide {manifest['label']}  window f{manifest['window_frames'][0]}-"
        f"f{manifest['window_frames'][1]} ({manifest['window_s']}s)"
    )
    print(f"  fit scale={manifest['fit_scale']:.4f} mean-err={manifest['fit_mean_error_px']:.2f}px")
    for key, value in checklist.items():
        print(f"  {key}: {value}")
    print(f"  wrote {built['composite']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
