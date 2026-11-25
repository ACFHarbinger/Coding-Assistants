#!/usr/bin/env python3
"""BVH mocap -> OpenPose-style pose video (T112).

Imports a ``.bvh`` clip with Blender headless (``.agent/skills/blender``),
maps the skeleton to the OpenPose-18 layout, projects it with an
orthographic front camera, **retarget-fits** frame 0 to the locked still's
body proportions (uniform scale + offset against
``clips/motions/measured_cut-locked.joints.json``), and writes the same
outputs ``pose_motion.py`` writes: skeleton PNG sequence (ControlNet
annotator colours), flat silhouette variant, a GIF, and a labelled contact
strip, at the take's size and frame count (480x640, 65 frames by default).

This is the motion-guide source the Fun Control route consumes (see
``clips/motions/README.md``): real mocap (T111 recommends the CMU database,
commercial-OK with a credit) instead of hand-placed keyframes, which the
owner rejected. Nothing here runs a model; Blender only converts BVH to
per-frame 3D joint positions and Pillow draws the pixels.

    python3 pose_from_bvh.py take.bvh --out-dir temp/renders/clips/motions/<id> \
        [--frame-start N] [--frame-end N] [--frames 65] [--size 480x640] \
        [--yaw 0] [--no-fit] [--blender PATH]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.animation import pose_motion  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
DEFAULT_STILL_JOINTS = TOOLS_DIR / "clips" / "motions" / "measured_cut-locked.joints.json"
DEFAULT_SIZE = (480, 640)
DEFAULT_FRAMES = 65
DEFAULT_FPS = 16.0
STRIP_PICK = 13

# Blender-side probe with three modes. Kept tiny on purpose; all decisions
# happen out here in plain Python:
#   bones     -> dump the sorted bone-name list
#   positions -> dump world bone heads for BVH frames start..end (all bones)
#   scan      -> dump per-frame 3D speeds of the named bones over the whole
#                clip (speeds[i] is the move between BVH frames i+1 and i+2)
_BLENDER_PROBE = r"""
import bpy, json, math, sys
argv = sys.argv[sys.argv.index("--") + 1:]
mode, bvh = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
if not hasattr(bpy.ops.import_anim, "bvh"):
    raise SystemExit("io_anim_bvh not available in this Blender build")
bpy.ops.import_anim.bvh(filepath=bvh)
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if arm is None:
    raise SystemExit("no armature after BVH import")
action = arm.animation_data.action if arm.animation_data else None
if action is None:
    raise SystemExit("no action after BVH import")
base = int(action.frame_range[0])  # BVH frame 1 lands here
last = int(action.frame_range[1])
scene = bpy.context.scene

def world_head(pb):
    w = arm.matrix_world @ pb.head
    return (round(w.x, 5), round(w.y, 5), round(w.z, 5))

if mode == "bones":
    out = {"bones": sorted(pb.name for pb in arm.pose.bones)}
else:
    if mode == "positions":
        start, end = int(argv[2]), int(argv[3])
        frames = []
        for k in range(start, end + 1):
            scene.frame_set(base + k - 1)
            bones = {pb.name: world_head(pb) for pb in arm.pose.bones}
            frames.append({"frame": k, "bones": bones})
        out = {"frames": frames}
    elif mode == "scan":
        wanted = [n for n in argv[2].split(",") if n]
        targets = [pb for pb in arm.pose.bones if pb.name in wanted]
        speeds = {pb.name: [] for pb in targets}
        prev = None
        n = 0
        for f in range(base, last + 1):
            scene.frame_set(f)
            cur = {pb.name: world_head(pb) for pb in targets}
            if prev is not None:
                for name, p in cur.items():
                    speeds[name].append(round(math.dist(p, prev[name]), 5))
            prev = cur
            n += 1
        out = {"frames": n, "speeds": speeds}
    else:
        raise SystemExit(f"unknown probe mode {mode}")
with open(argv[-1], "w", encoding="utf-8") as fh:
    json.dump(out, fh)
"""

# OpenPose-18 joint -> accepted BVH bone aliases, normalized (lowercase,
# no "mixamorig:"/"bip" prefixes, no spaces/underscores/dots, no ".001").
_ALIASES: dict[str, tuple[str, ...]] = {
    "head": ("head", "head1"),
    "neck": ("neck", "neck1", "neck01", "neck_01"),
    "Rsho": ("rightarm", "rarm", "upperarmr", "rightupperarm", "armr"),
    "Relb": ("rightforearm", "rforearm", "forearmr", "rightlowerarm", "lowerarmr"),
    "Rwr": ("righthand", "rhand", "handr", "rightwrist", "wristr"),
    "Lsho": ("leftarm", "larm", "upperarml", "leftupperarm", "arml"),
    "Lelb": ("leftforearm", "lforearm", "forearml", "leftlowerarm", "lowerarml"),
    "Lwr": ("lefthand", "lhand", "handl", "leftwrist", "wristl"),
    "Rhip": ("rightupleg", "rupleg", "thighr", "rightthigh", "rightupperleg"),
    "Rknee": ("rightleg", "rleg", "shinr", "rightshin", "rightlowerleg", "calf_r"),
    "Rank": ("rightfoot", "rfoot", "footr"),
    "Lhip": ("leftupleg", "lupleg", "thighl", "leftthigh", "leftupperleg"),
    "Lknee": ("leftleg", "lleg", "shinl", "leftshin", "leftlowerleg", "calf_l"),
    "Lank": ("leftfoot", "lfoot", "footl"),
}
_FITTED = tuple(_ALIASES)  # the 14 joints the fit uses
_SYNTHESIZED = ("nose", "Leye", "Reye", "Lear", "Rear")


def _normalize_bone(name: str) -> str:
    for prefix in ("mixamorig:", "mixamorig", "bip01", "bip"):
        if name.lower().startswith(prefix):
            name = name[len(prefix) :]
    name = name.rsplit(".", 1)[0] if name[-4:].startswith(".") and name[-3:].isdigit() else name
    return "".join(ch for ch in name.lower() if ch.isalnum())


def resolve_joints(bones: Sequence[str]) -> dict[str, str]:
    """Map OpenPose joint -> actual BVH bone name; raise on missing limbs."""
    normalized = {_normalize_bone(b): b for b in bones}
    mapping: dict[str, str] = {}
    missing: list[str] = []
    for joint, aliases in _ALIASES.items():
        hit = next((normalized[a] for a in aliases if a in normalized), None)
        if hit is None:
            missing.append(joint)
        else:
            mapping[joint] = hit
    if missing:
        raise ValueError(
            f"BVH skeleton misses required joints {sorted(missing)}; "
            f"available bones: {sorted(bones)[:12]}"
        )
    return mapping


def parse_bvh_header(path: Path) -> tuple[int, float]:
    """(frame_count, fps) from the BVH MOTION header."""
    frames, fps = 0, 0.0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped.startswith("Frames:"):
                frames = int(stripped.split(":", 1)[1])
            elif stripped.startswith("Frame Time:"):
                fps = 1.0 / float(stripped.split(":", 1)[1])
                break  # nothing after this line is header
    if frames < 1 or fps <= 0:
        raise ValueError(f"{path}: no valid MOTION header")
    return frames, fps


def _run_probe(blender: Path, args: Sequence[str], timeout: int = 900) -> dict:
    """Run the Blender probe; args are everything between ``--`` and out.json."""
    with tempfile.TemporaryDirectory() as raw:
        out = Path(raw) / "out.json"
        proc = subprocess.run(
            [
                str(blender),
                "-b",
                "--factory-startup",
                "--python-expr",
                _BLENDER_PROBE,
                "--",
                *args,
                str(out),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
        if proc.returncode != 0 or not out.is_file():
            raise RuntimeError(
                f"Blender probe failed (exit {proc.returncode}): {proc.stderr[-800:]}"
            )
        return json.loads(out.read_text(encoding="utf-8"))


def blender_bone_names(bvh: Path, blender: Path) -> list[str]:
    """Sorted bone names of the imported skeleton (for alias resolution)."""
    return sorted(str(name) for name in _run_probe(blender, ["bones", str(bvh)])["bones"])


def blender_positions(
    bvh: Path,
    blender: Path,
    frame_start: int,
    frame_end: int,
) -> list[dict[str, tuple[float, float, float]]]:
    """Per-frame world joint positions via a headless Blender probe."""
    raw_frames = _run_probe(blender, ["positions", str(bvh), str(frame_start), str(frame_end)])[
        "frames"
    ]
    return [
        {name: (p[0], p[1], p[2]) for name, p in frame["bones"].items()} for frame in raw_frames
    ]


def blender_speed_scan(
    bvh: Path,
    blender: Path,
    bones: Sequence[str],
) -> dict[str, list[float]]:
    """Per-frame 3D speed of the named bones over the whole clip.

    CMU clips start with a bind pose: frame 1 is all-zero rotations and the
    frame1->frame2 interval is an artificial pop, so the first interval is
    dropped. Afterwards ``speeds[bone][i]`` is the distance moved between
    BVH frames i+2 and i+3 (1-based), so index i describes motion around
    BVH frame i+2.
    """
    raw = _run_probe(blender, ["scan", str(bvh), ",".join(bones)], timeout=1800)
    return {
        name: [float(v) for v in series[1:]] for name, series in raw["speeds"].items() if series
    }


def aggregate_speed(speeds: dict[str, list[float]], joints: Sequence[str]) -> list[float]:
    """Mean per-frame speed across the given joints (shortest series length)."""
    series = [speeds[j] for j in joints if speeds.get(j)]
    if not series:
        raise ValueError(f"none of the joints {joints} appear in the scan")
    n = min(len(s) for s in series)
    return [sum(s[i] for s in series) / len(series) for i in range(n)]


def pick_window(
    speeds: dict[str, list[float]],
    joints: Sequence[str],
    *,
    fps: float,
    total_frames: int,
    duration_s: float = 3.0,
    min_gap_s: float = 2.0,
    top: int = 1,
) -> list[tuple[int, int]]:
    """Top ``top`` non-overlapping BVH frame windows around the fastest motion.

    The aggregate speed curve is scanned for peaks; each window is
    ``duration_s`` long centred on a peak, clamped to 1..total_frames.
    """
    agg = aggregate_speed(speeds, joints)
    width = max(2, min(round(duration_s * fps), total_frames))
    gap = max(1, round(min_gap_s * fps))
    work = list(agg)
    picks: list[tuple[int, int]] = []
    for _ in range(top):
        best = max(range(len(work)), key=lambda i: work[i])
        # agg index i describes motion around BVH frame i+2 (1-based; the
        # scan dropped the bind-pose pop at frame 1)
        centre = best + 2
        start = max(1, min(centre - width // 2, total_frames - width + 1))
        picks.append((start, start + width - 1))
        lo, hi = max(0, best - gap // 2), min(len(work), best + gap // 2)
        work[lo:hi] = [0.0] * (hi - lo)
    return picks


def project(
    joints3d: dict[str, tuple[float, float, float]],
    mapping: dict[str, str],
    yaw_deg: float,
) -> dict[str, tuple[float, float]]:
    """Orthographic front projection (Blender z-up world) after a yaw spin."""
    theta = math.radians(yaw_deg)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    out: dict[str, tuple[float, float]] = {}
    for joint, bone in mapping.items():
        x, y, z = joints3d[bone]
        x2 = x * cos_t - y * sin_t
        out[joint] = (x2, -z)  # image y grows downward; world z is up
    return out


def synthesize_face(points: dict[str, tuple[float, float]]) -> None:
    """Fill nose/eyes/ears around the head (BVH has no facial bones).

    Deterministic: the eye line is perpendicular to the head-neck direction,
    and Reye is always placed image-left of Leye regardless of facing.
    """
    head, neck = points["head"], points["neck"]
    dx, dy = head[0] - neck[0], head[1] - neck[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length  # up, along the neck
    px, py = -uy, ux  # one perpendicular; sign fixed below
    points["nose"] = head
    eye = (head[0] + ux * length * 0.2, head[1] + uy * length * 0.2)
    left = (eye[0] + px * length * 0.28, eye[1] + py * length * 0.28)
    right = (eye[0] - px * length * 0.28, eye[1] - py * length * 0.28)
    if left[0] > right[0]:  # her right must read image-left
        left, right = right, left
    points["Reye"], points["Leye"] = left, right
    points["Rear"] = (eye[0] + (left[0] - eye[0]) * 2.2, eye[1] + (left[1] - eye[1]) * 2.2)
    points["Lear"] = (eye[0] + (right[0] - eye[0]) * 2.2, eye[1] + (right[1] - eye[1]) * 2.2)
    del points["head"]  # OpenPose-18 has no head key; the face keys carry it


def resample(
    frames: Sequence[dict[str, tuple[float, float, float]]],
    bones: Sequence[str],
    count: int,
) -> list[dict[str, tuple[float, float, float]]]:
    """Resample M 3D poses to ``count`` frames with linear interpolation."""
    if not frames:
        raise ValueError("resample needs at least one frame")
    if count < 2:
        raise ValueError("resample needs count >= 2")
    if len(frames) == 1:
        return [dict(frames[0]) for _ in range(count)]
    last = len(frames) - 1
    out = []
    for i in range(count):
        pos = i * last / (count - 1)
        lo, hi = math.floor(pos), math.ceil(pos)
        u = pos - lo
        a, b = frames[lo], frames[min(hi, last)]
        out.append(
            {
                bone: (
                    a[bone][0] + (b[bone][0] - a[bone][0]) * u,
                    a[bone][1] + (b[bone][1] - a[bone][1]) * u,
                    a[bone][2] + (b[bone][2] - a[bone][2]) * u,
                )
                for bone in bones
            }
        )
    return out


def fit_similarity(
    src: dict[str, tuple[float, float]],
    dst: dict[str, tuple[float, float]],
) -> tuple[float, tuple[float, float]]:
    """Closed-form uniform scale + offset mapping src joints onto dst."""
    names = [n for n in _FITTED if n in src and n in dst]
    if len(names) < 4:
        raise ValueError("fit needs at least 4 common joints")
    sp = [(src[n][0], src[n][1]) for n in names]
    dq = [(dst[n][0], dst[n][1]) for n in names]
    sp_c = (sum(p[0] for p in sp) / len(sp), sum(p[1] for p in sp) / len(sp))
    dq_c = (sum(p[0] for p in dq) / len(dq), sum(p[1] for p in dq) / len(dq))
    num = sum(
        (p[0] - sp_c[0]) * (q[0] - dq_c[0]) + (p[1] - sp_c[1]) * (q[1] - dq_c[1])
        for p, q in zip(sp, dq, strict=True)
    )
    den = sum((p[0] - sp_c[0]) ** 2 + (p[1] - sp_c[1]) ** 2 for p in sp)
    if den <= 0:
        raise ValueError("degenerate source pose: all joints coincide")
    scale = num / den
    offset = (dq_c[0] - scale * sp_c[0], dq_c[1] - scale * sp_c[1])
    return scale, offset


def load_still_fractions(path: Path) -> dict[str, tuple[float, float]]:
    """Still joints as picture fractions (size-independent)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("format") != "rp-still-joints@1":
        raise ValueError(f"{path}: not an rp-still-joints@1 file")
    return {name: (float(xy[0]), float(xy[1])) for name, xy in raw["joints"].items()}


def load_still_joints(path: Path, size: tuple[int, int]) -> dict[str, tuple[float, float]]:
    """Still joints as pixel coordinates at the output size (fractions file)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("format") != "rp-still-joints@1":
        raise ValueError(f"{path}: not an rp-still-joints@1 file")
    out_w, out_h = size
    return {
        name: (float(xy[0]) * out_w, float(xy[1]) * out_h) for name, xy in raw["joints"].items()
    }


def fit_error(src: dict[str, tuple[float, float]], dst: dict[str, tuple[float, float]]) -> float:
    names = [n for n in _FITTED if n in src and n in dst]
    if not names:
        return float("inf")
    return sum(math.dist(src[n], dst[n]) for n in names) / len(names)


def _apply(
    points: dict[str, tuple[float, float]], mirror: bool, scale: float, offset: tuple[float, float]
):
    return {
        name: (scale * (-x if mirror else x) + offset[0], scale * y + offset[1])
        for name, (x, y) in points.items()
    }


def best_fit(points: dict[str, tuple[float, float]], target: dict[str, tuple[float, float]]):
    """Similarity fit trying both facings; returns (mirror, scale, offset, error).

    An orthographic front projection cannot tell a figure facing the camera
    from its mirror image, and BVH files disagree on which way is front — so
    both orientations are fitted and the lower-residual one wins.
    """
    candidates = []
    for mirror in (False, True):
        src = {n: (-p[0], p[1]) for n, p in points.items()} if mirror else dict(points)
        scale, offset = fit_similarity(src, target)
        error = fit_error(_apply(points, mirror, scale, offset), target)
        candidates.append((error, mirror, scale, offset))
    error, mirror, scale, offset = min(candidates, key=lambda c: c[0])
    return mirror, scale, offset, error


@dataclass(frozen=True)
class PoseVideoResult:
    frames: int
    written: tuple[Path, ...]
    fit_scale: float | None
    fit_error: float | None
    # Fitted joint fractions per output frame (post-fit, before pixel
    # scaling); None only when convert() was never run.
    fractions: tuple[dict[str, tuple[float, float]], ...] | None = None
    # The BVH frame span actually used (speed shortens/extends the window).
    source_span: tuple[int, int] | None = None


def convert(
    bvh: Path,
    out_dir: Path,
    *,
    blender: Path,
    frame_start: int | None = None,
    frame_end: int | None = None,
    frames: int = DEFAULT_FRAMES,
    size: tuple[int, int] = DEFAULT_SIZE,
    fps: float = DEFAULT_FPS,
    yaw: float = 0.0,
    fit: bool = True,
    ease_in: int = 0,
    speed: float = 1.0,
    hold_last: int = 0,
    still_joints: Path = DEFAULT_STILL_JOINTS,
    start_pose: Path | None = None,
    kinds: Sequence[str] = ("skeleton", "silhouette"),
    gif: bool = True,
    strip: bool = True,
) -> PoseVideoResult:
    """Full pipeline: BVH -> fitted OpenPose fractions -> rendered outputs.

    ``start_pose`` (T132) is an optional rp-still-joints@1 file that replaces
    the still as the ease-in anchor: the first ``ease_in`` frames blend from
    that pose into the mocap instead of from the still joints. Unused when
    ``ease_in`` is 0.
    """
    if speed <= 0:
        raise ValueError(f"speed must be > 0, got {speed}")
    if hold_last < 0:
        raise ValueError(f"hold_last must be >= 0, got {hold_last}")
    motion_frames = frames - hold_last
    if motion_frames < 2:
        raise ValueError(f"hold_last {hold_last} leaves no motion frames in {frames}")
    total, _bvh_fps = parse_bvh_header(bvh)
    start = 1 if frame_start is None else frame_start
    end = total if frame_end is None else frame_end
    if not (1 <= start <= end <= total):
        raise ValueError(f"frame range {start}-{end} outside 1..{total}")
    if speed != 1.0:
        # speed < 1 slows the guide: keep the window start and use only the
        # first `speed` fraction of the source; > 1 extends toward the end.
        span = max(2, round((end - start + 1) * speed))
        end = min(total, start + span - 1)

    positions = blender_positions(bvh, blender, start, end)
    mapping = resolve_joints(sorted(positions[0]))
    sampled = resample(positions, list(mapping.values()), motion_frames)

    scale: float | None = None
    fit_err: float | None = None
    fractions: list[dict[str, tuple[float, float]]] = []
    target_px = load_still_joints(still_joints, size) if fit else {}
    mirror = False
    offset = (0.0, 0.0)
    for index, pose3d in enumerate(sampled):
        points = project(pose3d, mapping, yaw)
        synthesize_face(points)
        if fit:
            if index == 0:
                mirror, scale, offset, fit_err = best_fit(points, target_px)
            points = _apply(points, mirror, scale or 1.0, offset)
        fractions.append({n: (p[0] / size[0], p[1] / size[1]) for n, p in points.items()})

    if ease_in > 0:
        # T132: an optional start pose replaces the still as the ease-in
        # anchor — the calm-start guide blends from a relaxed guard instead
        # of the lock's outstretched arm (T131 diagnosis).
        anchor_path = start_pose if start_pose is not None else still_joints
        anchor = load_still_fractions(anchor_path)
        missing = sorted(set(fractions[0]) - set(anchor))
        if missing:
            raise ValueError(f"{anchor_path}: start pose misses joints {missing}")
        for i in range(min(ease_in, len(fractions))):
            # frame 0 = pure anchor pose, last blend frame = pure mocap
            u = i / (ease_in - 1) if ease_in > 1 else 1.0
            fractions[i] = {
                name: (
                    anchor[name][0] * (1 - u) + frac[0] * u,
                    anchor[name][1] * (1 - u) + frac[1] * u,
                )
                for name, frac in fractions[i].items()
            }

    if hold_last:
        guard = dict(fractions[-1])
        fractions.extend(dict(guard) for _ in range(hold_last))

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    picks = sorted({round(i * (frames - 1) / (STRIP_PICK - 1)) for i in range(STRIP_PICK)})
    for kind in kinds:
        sub = out_dir / kind
        sub.mkdir(parents=True, exist_ok=True)
        draw = pose_motion.draw_skeleton if kind == "skeleton" else pose_motion.draw_silhouette
        kept: dict[int, Any] = {}
        pngs: list[Path] = []
        for index, joints in enumerate(fractions):
            image = draw(joints, size)
            png = sub / f"f{index:04d}.png"
            image.save(png)
            pngs.append(png)
            if index in picks:
                kept[index] = image
            else:
                image.close()
        written.append(sub)
        if strip:
            strip_path = out_dir / f"strip_{kind}.png"
            pose_motion.write_strip(kept, strip_path)
            written.append(strip_path)
        if gif and kind == "skeleton":
            gif_path = out_dir / f"{bvh.stem}.gif"
            pose_motion.write_gif(pngs, gif_path, fps=fps, half_size=(size[0] // 2, size[1] // 2))
            written.append(gif_path)
    return PoseVideoResult(
        frames=frames,
        written=tuple(written),
        fit_scale=scale,
        fit_error=fit_err,
        fractions=tuple(fractions),
        source_span=(start, end),
    )


def _find_blender() -> Path | None:
    env = os.environ.get("POSE_FROM_BVH_BLENDER", "").strip()
    if env and Path(env).is_file():
        return Path(env)
    apps = Path.home() / "Downloads" / "Apps"
    hits = sorted(apps.glob("blender-*-linux-x64/blender"))
    return hits[-1] if hits else None


def _size(text: str) -> tuple[int, int]:
    width, height = (int(part) for part in text.split("x"))
    if width < 16 or height < 16:
        raise argparse.ArgumentTypeError("size must be like 480x640")
    return width, height


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("bvh", type=Path, help="BVH motion clip")
    parser.add_argument("--out-dir", type=Path, required=True, help="output directory")
    parser.add_argument("--frame-start", type=int, default=None, help="first BVH frame (default 1)")
    parser.add_argument("--frame-end", type=int, default=None, help="last BVH frame (default last)")
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES, help="output frame count")
    parser.add_argument("--size", type=_size, default=DEFAULT_SIZE, help="WxH output size")
    parser.add_argument("--fps", type=float, default=DEFAULT_FPS, help="GIF timing fps")
    parser.add_argument("--yaw", type=float, default=0.0, help="rotate the figure (degrees)")
    parser.add_argument(
        "--ease-in",
        type=int,
        default=0,
        metavar="N",
        help="blend the first N output frames from the still joints into the mocap",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="time-stretch: < 1 slows (uses less of the window), > 1 speeds up",
    )
    parser.add_argument(
        "--hold-last",
        type=int,
        default=0,
        metavar="N",
        help="repeat the final motion frame N times (held guard at the end)",
    )
    parser.add_argument("--no-fit", action="store_true", help="skip the still retarget fit")
    parser.add_argument(
        "--still-joints",
        type=Path,
        default=DEFAULT_STILL_JOINTS,
        help="rp-still-joints@1 fit target (default: the measured_cut lock)",
    )
    parser.add_argument(
        "--start-pose",
        type=Path,
        default=None,
        help="rp-still-joints@1 ease-in anchor (default: the still joints)",
    )
    parser.add_argument(
        "--blender", type=Path, default=None, help="Blender binary (default: find-tool glob)"
    )
    parser.add_argument(
        "--kind",
        choices=("skeleton", "silhouette", "both"),
        default="both",
        help="which variant(s) to render (default: both)",
    )
    parser.add_argument("--no-gif", action="store_true", help="skip the skeleton GIF")
    parser.add_argument("--no-strip", action="store_true", help="skip the contact strips")
    args = parser.parse_args(list(argv) if argv is not None else None)

    blender = args.blender or _find_blender()
    if blender is None:
        print(
            "pose_from_bvh: no Blender binary found (see .agent/tools/find-tool.sh)",
            file=sys.stderr,
        )
        return 2
    kinds = ("skeleton", "silhouette") if args.kind == "both" else (args.kind,)
    try:
        result = convert(
            args.bvh,
            args.out_dir,
            blender=blender,
            frame_start=args.frame_start,
            frame_end=args.frame_end,
            frames=args.frames,
            size=args.size,
            fps=args.fps,
            yaw=args.yaw,
            fit=not args.no_fit,
            ease_in=args.ease_in,
            speed=args.speed,
            hold_last=args.hold_last,
            still_joints=args.still_joints,
            start_pose=args.start_pose,
            kinds=kinds,
            gif=not args.no_gif,
            strip=not args.no_strip,
        )
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"pose_from_bvh: {exc}", file=sys.stderr)
        return 2
    if result.fit_scale is not None:
        print(
            f"pose-from-bvh {args.bvh.name}  {result.frames} frames  "
            f"fit scale={result.fit_scale:.4f} mean-err={result.fit_error:.2f}px"
        )
    else:
        print(f"pose-from-bvh {args.bvh.name}  {result.frames} frames  (no fit)")
    for path in result.written:
        print(f"  wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
