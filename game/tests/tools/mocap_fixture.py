"""Shared test fixtures for the pose-pipeline tests (synthetic BVH, Blender)."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

# A minimal humanoid stick figure in Y-up BVH space (heights ~ hip 90 units).
# Frame 0 is a rest pose; the right arm waves via Z rotations. Licence-clean
# test data — no downloaded mocap.
SYNTHETIC_JOINTS = [
    # (name, parent, offset xyz, n_channels)
    ("Hips", None, (0, 90, 0), 6),
    ("Spine", "Hips", (0, 12, 0), 3),
    ("Neck", "Spine", (0, 18, 0), 3),
    ("Head", "Neck", (0, 10, 0), 3),
    ("LeftArm", "Spine", (14, 10, 0), 3),
    ("LeftForeArm", "LeftArm", (22, 0, 0), 3),
    ("LeftHand", "LeftForeArm", (20, 0, 0), 3),
    ("RightArm", "Spine", (-14, 10, 0), 3),
    ("RightForeArm", "RightArm", (-22, 0, 0), 3),
    ("RightHand", "RightForeArm", (-20, 0, 0), 3),
    ("LeftUpLeg", "Hips", (10, 0, 0), 3),
    ("LeftLeg", "LeftUpLeg", (0, -42, 0), 3),
    ("LeftFoot", "LeftLeg", (0, -42, 0), 3),
    ("RightUpLeg", "Hips", (-10, 0, 0), 3),
    ("RightLeg", "RightUpLeg", (0, -42, 0), 3),
    ("RightFoot", "RightLeg", (0, -42, 0), 3),
]


def find_blender() -> str | None:
    tool = REPO_ROOT / ".agent" / "tools" / "find-tool.sh"
    if tool.is_file():
        proc = subprocess.run(
            ["bash", str(tool), "blender"], capture_output=True, text=True, check=False
        )
        candidate = proc.stdout.strip()
        if proc.returncode == 0 and candidate and Path(candidate).is_file():
            return candidate
    return None


def write_synthetic_bvh(path: Path, frames: int = 10) -> Path:
    """A stick-figure BVH: hips bob, right arm waves."""
    lines = ["HIERARCHY"]
    offsets = {j[0]: j[2] for j in SYNTHETIC_JOINTS}
    channels = {j[0]: j[3] for j in SYNTHETIC_JOINTS}

    def emit(name: str, parent: str | None, depth: int) -> None:
        indent = "\t" * depth
        offset = offsets[name]
        keyword = "ROOT" if parent is None else "JOINT"
        lines.append(f"{indent}{keyword} {name}")
        lines.append(f"{indent}{{")
        lines.append(f"{indent}\tOFFSET {offset[0]} {offset[1]} {offset[2]}")
        if channels[name] == 6:
            lines.append(
                f"{indent}\tCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation"
            )
        else:
            lines.append(f"{indent}\tCHANNELS 3 Zrotation Xrotation Yrotation")
        children = [j[0] for j in SYNTHETIC_JOINTS if j[1] == name]
        if not children:
            lines.append(f"{indent}\tEnd Site")
            lines.append(f"{indent}\t{{")
            lines.append(f"{indent}\t\tOFFSET 0 8 0")
            lines.append(f"{indent}\t}}")
        for child in children:
            emit(child, name, depth + 1)
        lines.append(f"{indent}}}")

    emit("Hips", None, 0)
    lines.append("MOTION")
    lines.append(f"Frames: {frames}")
    lines.append("Frame Time: 0.0833333")
    order = [j[0] for j in SYNTHETIC_JOINTS]
    for i in range(frames):
        hips_y = 90 + 2 * math.sin(i / (frames - 1) * math.pi)
        row: list[str] = []
        for name in order:
            if channels[name] == 6:
                row.extend(["0.0", f"{hips_y:.4f}", "0.0"])
            if name == "RightArm":
                angle = 40 * math.sin(i / (frames - 1) * 2 * math.pi)
                row.extend([f"{angle:.4f}", "0.0", "0.0"])
            elif name == "RightForeArm":
                row.extend(["15.0", "0.0", "0.0"])
            else:
                row.extend(["0.0", "0.0", "0.0"])
        lines.append(" ".join(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
