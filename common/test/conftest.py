"""Keep the shared-code tests off the machine's agent bus."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _bus_gpu_claims_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each bridge test enables claims only after providing its own temporary bus."""
    monkeypatch.setenv("ROGUE_PLAY_BUS_GPU_CLAIMS", "0")
