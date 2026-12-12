"""Control tests do not see the checkout GPU pool or a shell ComfyUI URL."""

from __future__ import annotations

import os
from pathlib import Path

from common.gpu_env import CLEARED_ENV


def test_pytest_autouse_hides_the_machine_pool() -> None:
    for name in CLEARED_ENV:
        assert name not in os.environ
    assert Path(os.environ["ROGUE_PLAY_HOT"]).is_dir()
    assert Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]).is_dir()
