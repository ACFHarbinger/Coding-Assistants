"""Keep the shared-code tests off the machine's agent bus."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _bus_gpu_claims_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """GPU locks also claim the slot on the real agent bus (``ROGUE_PLAY_BUS_GPU_CLAIMS``).

    A test that takes a lock must not see, or leave, claims on the machine's bus: two stale claims
    once blocked every lock test. A test that checks the bridge sets the variables itself.
    ``unittest discover`` does not load this fixture; ``LockCase.setUp`` copies the same opt-out.
    """
    import os

    if "ROGUE_PLAY_BUS_LOG" not in os.environ:
        monkeypatch.setenv("ROGUE_PLAY_BUS_GPU_CLAIMS", "0")
