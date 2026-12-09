"""Control tests do not see the checkout GPU pool or a shell ComfyUI URL."""

from __future__ import annotations

import os
from pathlib import Path

from harness.src.agent.gpu_env import CLEARED_ENV
from harness.src.style_lab import lab_paths

CHECKOUT_RUNS = lab_paths.REPO / "temp" / "ref-frames" / "runs"


def test_pytest_autouse_hides_the_checkout_pool() -> None:
    for name in CLEARED_ENV:
        assert name not in os.environ
    assert lab_paths._main_runs().resolve() != CHECKOUT_RUNS.resolve()
    assert Path(os.environ["ROGUE_PLAY_HOT"]).is_dir()
    assert Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]).is_dir()
