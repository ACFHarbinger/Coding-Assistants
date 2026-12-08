# Ported from Project-Dark-Star control/src/training/norms.py at 7d720ab; adapted for Rogue Play.
"""Bench Lab: LoRA layer norms and stable rank per saved epoch of one training run.

Read-only. The run folder is resolved exactly like the training detail view
(:func:`src.dashboard.bench.training._run_dir`: ``ROGUE_PLAY_TRAINING_RUNS`` / HPO
roots, ``wb-<id>`` workbench runs, no symlinks, a ``metrics.jsonl`` required). The
numbers come from ``python -m pipeline.src.train.lora.norms <run> --json`` run as a
subprocess: control stays stdlib-only and never imports numpy or the pipeline.

The numbers are a warning. They do not pick an epoch.
"""

from __future__ import annotations

import json
import os
import subprocess

from common.paths import repo_root

from src.dashboard.bench.training import _run_dir
from src.shared.errors import JobError
from src.supervise.broker import pipeline_command

MODULE = "pipeline.src.train.lora.norms"
TIMEOUT = 300


def get_norms(name: str, *, command: list[str] | None = None, timeout: int = TIMEOUT) -> dict:
    """``{"name", "warning", "epochs": [...]}`` for the training run ``name``.

    ``command`` replaces the interpreter + module prefix (tests); the run path and
    ``--json`` are always appended by this function.
    """
    run = _run_dir(name)
    cmd = [*(command or [pipeline_command()[0], "-m", MODULE]), str(run), "--json"]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root()) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(cmd, env=env, cwd=repo_root(), capture_output=True, text=True,
                              timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise JobError("norms call timed out", 504) from exc
    except OSError as exc:
        raise JobError(f"norms call failed to start: {exc}", 500) from exc
    if proc.returncode != 0:
        detail = (proc.stderr.strip().splitlines() or ["norms call failed"])[-1]
        raise JobError(detail[:300], 400 if proc.returncode == 2 else 500)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise JobError("norms call returned invalid JSON", 500) from exc
    if not isinstance(report, dict) or not isinstance(report.get("epochs"), list):
        raise JobError("norms call returned invalid JSON", 500)
    return {"name": name, "warning": report.get("warning"), "epochs": report["epochs"]}
