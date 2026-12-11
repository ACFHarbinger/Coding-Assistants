"""Hypothesis profiles for the property and stateful tests (roadmap L3, control/).

Profiles (pick one with ``HYPOTHESIS_PROFILE``; default ``ci``):

- ``ci``: small budget, no deadline, derandomized so every run sees the same examples.
- ``nightly``: 10000 examples (override with ``HYPOTHESIS_NIGHTLY_EXAMPLES``), still no deadline; randomized so it explores new examples.

The example database is off (``database=None``) so nothing is written into the repo.
Hypothesis is optional: without it this conftest does nothing and every module in this
folder skips itself via ``pytest.importorskip("hypothesis")``.
"""

from __future__ import annotations

import os

try:
    from hypothesis import HealthCheck, settings
except ImportError:  # pragma: no cover - CI without hypothesis skips the folder
    settings = None  # type: ignore[assignment]

if settings is not None:
    _COMMON = {
        "deadline": None,
        "database": None,
        "suppress_health_check": [HealthCheck.too_slow, HealthCheck.data_too_large],
    }
    settings.register_profile("ci", max_examples=40, derandomize=True, **_COMMON)
    nightly_examples = int(os.environ.get("HYPOTHESIS_NIGHTLY_EXAMPLES", "10000"))
    settings.register_profile("nightly", max_examples=nightly_examples, stateful_step_count=60, **_COMMON)
    settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))
