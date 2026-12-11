#!/usr/bin/env python3
"""One Bench Lab job: ``pipeline.benchmark`` run -> score -> sheet, for the Research launcher.

Run by ``research_runs.RunLauncher`` (see ``bench_launch.command``) with the repo root as
the working directory and the GPU slot env already set (``COMFYUI_URL``,
``ROGUE_PLAY_GPU_*``). Prints ``[style_lab] phase=<name>`` lines the launcher reads, and
``[style_lab] slot released`` once it gives back the lock the launcher lent it
(``common.gpu_lock``: after the renders, or after scoring when scoring runs on the slot's
card). CUDA scoring beside another slot (a remote one) locks the local card it runs on.

Standard library only; the steps run under this same interpreter.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[4]))  # repo root: run by path
from common import gpu_lock  # noqa: E402


def phase(name: str) -> None:
    print(f"[style_lab] phase={name}", flush=True)


def release_slot() -> None:
    for device in gpu_lock.inherited_devices():
        gpu_lock.release_inherited(device)
    print("[style_lab] slot released", flush=True)


def step(args: list[str]) -> int:
    cmd = [sys.executable, "-m", "pipeline.benchmark", *args]
    print("[bench_job] $ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--tier", default="t1")
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--shots", default="")
    ap.add_argument("--base-config", default="")
    ap.add_argument("--suite", default="")
    ap.add_argument("--score-device", default="cpu", choices=("cpu", "cuda", "none"))
    ap.add_argument("--dry-run", action="store_true", help="emit graphs only (tests, no GPU)")
    a = ap.parse_args(argv)

    phase("render")
    run = ["run", "--config", a.config, "--out-dir", a.out_dir, "--ref-split", a.split, "--tier", a.tier,
           "--seeds", a.seeds]
    for flag, value in (("--shots", a.shots), ("--base-config", a.base_config), ("--suite", a.suite)):
        if value:
            run += [flag, value]
    if os.environ.get("COMFYUI_URL"):
        run += ["--comfy-url", os.environ["COMFYUI_URL"]]
    if a.dry_run:
        run.append("--dry-run")
    rc = step(run)
    card = gpu_lock.torch_card("cuda") if a.score_device == "cuda" else None  # where scoring runs
    holds_for_scoring = card is not None and card in gpu_lock.inherited_devices()
    if not holds_for_scoring:
        release_slot()
    if rc != 0:
        if holds_for_scoring:
            release_slot()
        return rc
    if a.score_device != "none" and not a.dry_run:
        phase("score")
        score_cmd = ["score", "--run-dir", a.out_dir, "--ref-split", a.split, "--tier", a.tier,
                     "--device", a.score_device]
        if a.base_config:
            base_score = Path(a.base_config).parent / f"score_{a.split}_{a.tier}.json"
            if base_score.is_file():
                score_cmd += ["--baseline-score", str(base_score)]
        with contextlib.nullcontext() if card is None else gpu_lock.acquire(card, purpose="benchmark scoring"):
            rc = step(score_cmd)
        if holds_for_scoring:
            release_slot()
        if rc != 0:
            return rc
    elif holds_for_scoring:
        release_slot()
    phase("sheet")
    return step(["sheet", a.out_dir])


if __name__ == "__main__":
    sys.exit(main())
