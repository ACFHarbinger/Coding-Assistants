"""Isolate GPU pool, budget and lock lookups for tests.

One helper for pytest (autouse in a ``conftest.py``) and for ``unittest`` (``GpuEnvTestCase``). It puts
``ROGUE_PLAY_HOT`` and the research runs root in a temp folder and clears ``ROGUE_PLAY_GPU_POOL``,
``ROGUE_PLAY_BUDGET_USD``, ``ROGUE_PLAY_GPU_SLOT`` and ``COMFYUI_URL``, so a test cannot read the
machine's pool, spend a real budget or find a shell's ComfyUI.

Standard library only. The style lab also redirects its own ``_main_runs`` lookup:
``harness.src.agent.gpu_env`` wraps these functions and adds that one patch.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

CLEARED_ENV = (
    "ROGUE_PLAY_GPU_POOL",
    "ROGUE_PLAY_BUDGET_USD",
    "ROGUE_PLAY_GPU_SLOT",
    "COMFYUI_URL",
)


@dataclass(frozen=True)
class GpuEnv:
    """Temp folders this helper owns for one test."""

    root: Path
    hot: Path
    runs: Path
    main_runs: Path


def layout(root: Path) -> GpuEnv:
    """Create the temp tree under ``root``.

    ``main_runs`` is the same empty runs tree: tests that write a pool file at
    ``<root>/runs/_claude_lab/`` still find it through a patched ``_main_runs`` lookup."""
    runs = root / "runs"
    env = GpuEnv(root=root, hot=root / "hot", runs=runs, main_runs=runs)
    env.hot.mkdir(parents=True, exist_ok=True)
    env.runs.mkdir(parents=True, exist_ok=True)
    return env


def apply_gpu_env(monkeypatch: object, root: Path) -> GpuEnv:
    """Point GPU lookups at ``root`` using a pytest ``monkeypatch``."""
    env = layout(root)
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(env.hot))  # type: ignore[attr-defined]
    monkeypatch.setenv("ROGUE_PLAY_RESEARCH_RUNS", str(env.runs))  # type: ignore[attr-defined]
    for name in CLEARED_ENV:
        monkeypatch.delenv(name, raising=False)  # type: ignore[attr-defined]
    return env


def install_gpu_env(monkeypatch: object, tmp_path_factory: object) -> GpuEnv:
    """Autouse entry: a fresh temp tree per test. Not named pytest_* (that is a hook)."""
    root = Path(tmp_path_factory.mktemp("gpu-env"))  # type: ignore[attr-defined]
    return apply_gpu_env(monkeypatch, root)


def attach_gpu_env(case: unittest.TestCase, root: Path | None = None) -> GpuEnv:
    """The same isolation for a ``unittest.TestCase``."""
    if root is None:
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
    env = layout(root)
    patcher = mock.patch.dict(
        os.environ,
        {
            "ROGUE_PLAY_HOT": str(env.hot),
            "ROGUE_PLAY_RESEARCH_RUNS": str(env.runs),
        },
    )
    patcher.start()
    case.addCleanup(patcher.stop)
    removed = {name: os.environ.pop(name) for name in CLEARED_ENV if name in os.environ}
    case.addCleanup(lambda saved=removed: os.environ.update(saved))
    return env


class GpuEnvTestCase(unittest.TestCase):
    """``unittest`` base that installs the GPU fixture in ``setUp``."""

    gpu_env: GpuEnv

    def setUp(self) -> None:
        super().setUp()
        self.gpu_env = attach_gpu_env(self)
