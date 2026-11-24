"""Write a generated suite to disk. Pixels stay in PNG files; truth stays in JSON."""

from __future__ import annotations

import json
from pathlib import Path

from .cases import SyntheticCase
from .image import write_png

SCHEMA_SUITE = "rp-synth-suite@1"


def write_suite(dest: Path, cases: tuple[SyntheticCase, ...]) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    ids: list[str] = []
    for case in cases:
        case_dir = dest / case.case_id
        frame_dir = case_dir / "frames"
        frame_dir.mkdir(parents=True, exist_ok=True)
        for frame in case.frames:
            name = f"{frame.truth.index:03d}.png"
            (frame_dir / name).write_bytes(write_png(frame.image))
        (case_dir / "gt.json").write_text(
            json.dumps(case.to_gt_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        ids.append(case.case_id)
    manifest = dest / "manifest.json"
    manifest.write_text(
        json.dumps({"schema": SCHEMA_SUITE, "cases": ids}, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest
