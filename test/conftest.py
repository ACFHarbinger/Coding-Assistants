"""Keep live workbench data and the machine GPU pool out of every control test.

The L4/L5 viewers also list ``<data>/workbench/runs``; point the data root at an empty
temp dir unless a test sets its own ``ROGUE_PLAY_DATA``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from harness.src.agent.gpu_env import install_gpu_env


@pytest.fixture(autouse=True)
def _isolated_data_root(monkeypatch, tmp_path_factory):
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path_factory.mktemp("rp-data")))


@pytest.fixture(autouse=True)
def _isolated_gpu_env(monkeypatch, tmp_path_factory):
    return install_gpu_env(monkeypatch, tmp_path_factory)


@pytest.fixture(autouse=True)
def _bus_gpu_claims_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """GPU locks also claim the slot on the real agent bus (``ROGUE_PLAY_BUS_GPU_CLAIMS``).

    A test that takes a lock must not see, or leave, claims on the machine's bus: two stale claims
    once blocked every lock test. A test that checks the bridge sets the variables itself.
    """
    import os

    if "ROGUE_PLAY_BUS_LOG" not in os.environ:
        monkeypatch.setenv("ROGUE_PLAY_BUS_GPU_CLAIMS", "0")
