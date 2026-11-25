#!/usr/bin/env python3
"""Direction metrics for motion guides, per the T122 rubric (T123).

Implements §1.2 of `docs/planning/guide-attack-read-rubric.md` on a 2D fitted
OpenPose-18 joint sequence (list of frames, each `{joint: [x, y]}` in [0..1]
fractions, x right, y down — the same layout `pose_from_bvh.py` emits):

- facing/strike axis f-hat = normalize(Rwr_peak - neck_peak) (2D fallback of the
  rubric's 3D chest normal; falls back to the locked still's viewer-left attack
  direction [-0.85, 0.15] when degenerate);
- `pelvis_forward_travel` / `wrist_forward_travel` = net progress to the wrist
  peak along f-hat (frame-width fractions), pelvis = midpoint of Rhip/Lhip;
- `weapon_hand_leads` = at t_peak, (Rwr - Rsho)·f-hat >= +0.08 and
  wrist_forward_travel > pelvis_forward_travel;
- `retreat` = strike-phase retreat (pelvis_forward_travel <= -0.04 while not
  weapon_hand_leads) OR post-peak retreat ((pelvis_end - pelvis_peak)·f-hat <= -0.06
  while Rwr pulls within 0.10 of the torso midline);
- `head_in_frame` = 0.05 <= nose.y <= 0.35 and 0.15 <= nose.x <= 0.85 on every frame;
- `head_toward_viewer` = |Leye.x - Reye.x| >= 0.35 * spread_f0 on >= 75% of frames.

The `read` verdict is advisory: retreat / aimless / parry / attack, from the rubric
thresholds (aimless: Rwr peak displacement < 0.10 or t_peak < f5; parry: lateral
|ΔRwr_x| >= 0.12 cross-guard sweep at chest height without retreat).

Pure Python, no Blender, no BVH — tested on synthetic joint arrays. GPU-free.

Run from the repo root:

    python3 pipeline/src/assets/videos/guide_checks.py joints.json            # score one sequence
    python3 pipeline/src/assets/videos/guide_checks.py --scan temp/renders/clips  # all guides
    python3 pipeline/src/assets/videos/guide_checks.py joints.json --guide <dir>/guide.json --write
        # merge the metrics into guide.json's checklist.direction (refuses to clobber)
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

TOOLS = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT
CLIPS_ROOT = _paths.CLIPS_ROOT

# Locked still's viewer-left attack direction (rubric §1.2 fallback).
DEFAULT_STRIKE_AXIS = (-0.85, 0.15)

JOINTS = (
    "nose",
    "neck",
    "Rsho",
    "Lsho",
    "Relb",
    "Lelb",
    "Rwr",
    "Lwr",
    "Rhip",
    "Lhip",
    "Rknee",
    "Lknee",
    "Rank",
    "Lank",
    "Leye",
    "Reye",
)
REQUIRED = ("nose", "neck", "Rsho", "Rwr", "Rhip", "Lhip", "Leye", "Reye")


def _sub(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] - b[0], a[1] - b[1])


def _dot(a: tuple[float, float], b: tuple[float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _norm(a: tuple[float, float]) -> tuple[float, float]:
    length = (a[0] ** 2 + a[1] ** 2) ** 0.5
    if length < 1e-9:
        return DEFAULT_STRIKE_AXIS
    return (a[0] / length, a[1] / length)


def _pelvis(frame: dict[str, list[float]]) -> tuple[float, float]:
    rhip = frame["Rhip"]
    lhip = frame["Lhip"]
    return ((rhip[0] + lhip[0]) / 2.0, (rhip[1] + lhip[1]) / 2.0)


def _xy(frame: dict[str, list[float]], joint: str) -> tuple[float, float]:
    v = frame[joint]
    return (float(v[0]), float(v[1]))


def validate_frames(frames: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    if not frames:
        return ["no frames"]
    for i, frame in enumerate(frames):
        for joint in REQUIRED:
            if joint not in frame or len(frame[joint]) != 2:
                errors.append(f"frame {i}: missing/invalid joint {joint!r}")
    return errors


def check_frames(frames: list[dict[str, Any]]) -> dict[str, Any]:
    """Rubric §1.2 metrics for one 2D joint sequence (T123)."""
    errors = validate_frames(frames)
    if errors:
        raise ValueError(f"invalid joint sequence: {'; '.join(errors[:3])}")
    n = len(frames)
    rwr = [_xy(f, "Rwr") for f in frames]
    neck = [_xy(f, "neck") for f in frames]
    rsho = [_xy(f, "Rsho") for f in frames]
    pelvis = [_pelvis(f) for f in frames]
    nose = [_xy(f, "nose") for f in frames]
    leye = [_xy(f, "Leye") for f in frames]
    reye = [_xy(f, "Reye") for f in frames]

    # wrist peak: max displacement of Rwr from Rwr_0
    disp = [_dot(_sub(rwr[i], rwr[0]), _sub(rwr[i], rwr[0])) ** 0.5 for i in range(n)]
    t_peak = max(range(n), key=lambda i: disp[i])
    peak_disp = disp[t_peak]

    # facing axis from the strike itself (rubric 2D fallback)
    f_hat = _norm(_sub(rwr[t_peak], neck[t_peak]))

    pelvis_forward = _dot(_sub(pelvis[t_peak], pelvis[0]), f_hat)
    wrist_forward = _dot(_sub(rwr[t_peak], rwr[0]), f_hat)
    hand_leads = (
        _dot(_sub(rwr[t_peak], rsho[t_peak]), f_hat) >= 0.08 and wrist_forward > pelvis_forward
    )
    post_peak = _dot(_sub(pelvis[-1], pelvis[t_peak]), f_hat)
    torso_mid_x = (rsho[t_peak][0] + _xy(frames[t_peak], "Lsho")[0]) / 2.0
    wrist_tucked = (
        abs(rwr[-1][0] - torso_mid_x) <= 0.10 or abs(rwr[t_peak][0] - torso_mid_x) <= 0.10
    )
    retreat = (pelvis_forward <= -0.04 and not hand_leads) or (post_peak <= -0.06 and wrist_tucked)

    head_in_frame = all(0.05 <= p[1] <= 0.35 and 0.15 <= p[0] <= 0.85 for p in nose)
    spread0 = abs(leye[0][0] - reye[0][0])
    toward = sum(1 for i in range(n) if abs(leye[i][0] - reye[i][0]) >= 0.35 * spread0)
    head_toward = spread0 > 1e-9 and toward / n >= 0.75

    lateral_sweep = max(abs(rwr[i][0] - rwr[0][0]) for i in range(n))
    if retreat:
        read = "retreat"
    elif peak_disp < 0.10 or t_peak < 5:
        read = "aimless"
    elif lateral_sweep >= 0.12 and not hand_leads:
        read = "parry"
    else:
        read = "attack"
    return {
        "frames": n,
        "t_peak": t_peak,
        "t_peak_frac": t_peak / max(n - 1, 1),
        "wrist_peak_displacement": peak_disp,
        "strike_axis": [round(f_hat[0], 4), round(f_hat[1], 4)],
        "pelvis_forward_travel": pelvis_forward,
        "wrist_forward_travel": wrist_forward,
        "weapon_hand_leads": hand_leads,
        "post_peak_pelvis_travel": post_peak,
        "retreat": retreat,
        "head_in_frame": head_in_frame,
        "head_toward_viewer": head_toward,
        "lateral_wrist_sweep": lateral_sweep,
        "read": read,
    }


def scan_guides(clips_root: Path) -> list[dict[str, Any]]:
    """Direction metrics for every guide dir under clips_root that has joints.json."""
    rows: list[dict[str, Any]] = []
    if not clips_root.is_dir():
        return rows
    for guide_path in sorted(clips_root.rglob("motions/*/guide.json")):
        joints_path = guide_path.parent / "joints.json"
        row: dict[str, Any] = {"guide": guide_path.parent.name, "guide_json": str(guide_path)}
        if joints_path.is_file():
            frames = json.loads(joints_path.read_text(encoding="utf-8"))
            try:
                row["direction"] = check_frames(frames)
            except ValueError as exc:
                row["error"] = str(exc)
        else:
            row["error"] = "no joints.json (run pose_from_bvh/pose_guide_preview to emit one)"
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "joints", type=Path, nargs="?", help="joints.json: [ {joint: [x,y], ...}, ... ]"
    )
    parser.add_argument(
        "--scan", type=Path, default=None, help="report direction metrics for all guides"
    )
    parser.add_argument("--guide", type=Path, default=None, help="guide.json to merge metrics into")
    parser.add_argument(
        "--write", action="store_true", help="write the direction block into --guide"
    )
    args = parser.parse_args(argv)
    if args.scan is not None:
        for row in scan_guides(args.scan):
            direction = row.get("direction")
            if direction:
                d = direction
                print(
                    f"{row['guide']}: read={d['read']} t_peak={d['t_peak']} "
                    f"pelvis_fwd={d['pelvis_forward_travel']:.3f} "
                    f"wrist_fwd={d['wrist_forward_travel']:.3f} "
                    f"leads={d['weapon_hand_leads']} retreat={d['retreat']} "
                    f"head_in_frame={d['head_in_frame']} "
                    f"head_toward={d['head_toward_viewer']}"
                )
            else:
                print(f"{row['guide']}: {row.get('error', '?')}")
        return 0
    if args.joints is None:
        parser.error("joints.json or --scan is required")
    frames = json.loads(args.joints.read_text(encoding="utf-8"))
    try:
        metrics = check_frames(frames)
    except ValueError as exc:
        print(f"guide-checks: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(metrics, indent=2))
    if args.guide is not None and args.write:
        guide = json.loads(args.guide.read_text(encoding="utf-8"))
        checklist = guide.setdefault("checklist", {})
        if "direction" in checklist:
            print(
                f"guide-checks: {args.guide} already has checklist.direction; not clobbering",
                file=sys.stderr,
            )
            return 1
        checklist["direction"] = metrics
        args.guide.write_text(json.dumps(guide, indent=2) + "\n", encoding="utf-8")
        print(f"guide-checks: wrote checklist.direction into {args.guide}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
