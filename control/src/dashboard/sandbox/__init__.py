"""Throwaway sandbox seeder & launcher for the native dashboard (#244).

Creates a throwaway ``ROGUE_PLAY_DATA`` under ``~/RoguePlay-Data/sandbox/``
(never the real ``~/RoguePlay-Data/`` root), starts a dedicated control server
on a spare loopback port, seeds SFW locally generated placeholder images and
records through the control server's own HTTP APIs, and launches the native
dashboard against it.

CLI usage (invoked by ``just dashboard-sandbox`` / ``just dashboard-sandbox-clean``)::

    PYTHONPATH=control python3 -m src.dashboard.sandbox run [--reseed] [--seed-only] [-- ...dashboard-args]
    PYTHONPATH=control python3 -m src.dashboard.sandbox clean
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import argparse  # noqa: F401
import csv  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import shutil  # noqa: F401
import signal  # noqa: F401
import socket  # noqa: F401
import struct  # noqa: F401
import subprocess  # noqa: F401
import sys  # noqa: F401
import time  # noqa: F401
import urllib.error
import urllib.parse
import urllib.request  # noqa: F401
import zlib  # noqa: F401
from datetime import datetime, timezone  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import Any  # noqa: F401

from .fixtures import (  # noqa: F401
    _SANDBOX_DIRNAME,
    _SEED_MANIFEST,
    _SPARE_PORT_END,
    _SPARE_PORT_START,
    _encode_png_rgb,
    default_sandbox_root,
    make_gradient_png,
    make_pair_png,
    make_pan_frame_png,
    real_data_root,
    repo_root,
    validate_sandbox_root,
)
from .runner import (  # noqa: F401
    clean_sandbox,
    find_dashboard_binary,
    main,
    run_sandbox,
)
from .seeding import (  # noqa: F401
    _http,
    detect_pipeline_python,
    find_spare_port,
    seed_blind_pack,
    seed_sandbox_via_api,
    wait_for_health,
)
