"""Keep live workbench data out of every control test.

The L4/L5 viewers also list ``<data>/workbench/runs``; point the data root at an empty
temp dir unless a test sets its own ``ROGUE_PLAY_DATA``.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_data_root(monkeypatch, tmp_path_factory):
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path_factory.mktemp("rp-data")))
