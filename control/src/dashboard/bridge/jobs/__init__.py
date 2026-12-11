"""Workbench L2 Launch & Monitor backend: train, finetune, solver and ComfyUI runs.

Extends ``control/src/core/fsm.py`` (``WORKBENCH_RUN_MACHINE`` + hash-chained
``TransitionLog``) and delegates execution to the existing controllers
(``pipeline.controllers.train``, ``pipeline.controllers.optim``, and the ComfyUI
job path) without duplicating them.

GPU runs follow the GPU CLAIM and RELEASE rules:
- ``common.gpu_lock`` on the card of the requested render-pool slot (the same lock
  ``harness/src/style_lab/gpu_slot.py`` takes), with its holder record.
- Optional append-only ``CLAIM`` / ``RELEASE`` audit lines to the agent bus
  (enabled when ``bus_audit=True`` or ``ROGUE_PLAY_WORKBENCH_BUS_AUDIT=1``).
- Child processes receive ``ROGUE_PLAY_GPU_SLOT``, ``CUDA_VISIBLE_DEVICES`` and
  ``common.gpu_lock``'s held-lock variables for that card.

Logs, metrics and checkpoints are persisted as append-only JSONL under
``$ROGUE_PLAY_DATA/workbench/runs/<id>/`` and served with monotonic sequence
cursors for live streaming to the ``training`` and ``jobs`` dashboard screens.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import datetime  # noqa: F401
import fcntl  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import signal  # noqa: F401
import subprocess  # noqa: F401
import sys  # noqa: F401
import tempfile  # noqa: F401
import threading  # noqa: F401
import time  # noqa: F401
import uuid  # noqa: F401
from collections.abc import Callable  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import Any  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.core.fsm import (  # noqa: F401
    WORKBENCH_RUN_MACHINE,
    IllegalTransition,
    TransitionLog,
    TransitionRecord,
    read_records,
    verify,
)
from src.shared.errors import JobError  # noqa: F401

from .manager import (  # noqa: F401
    _DEFAULT_MANAGER,
    WorkbenchRunManager,
    _qint,
    checkpoints_request,
    default_manager,
    get_request,
    list_request,
    logs_request,
    metrics_request,
    stop_request,
    submit_request,
    transitions_request,
)
from .requests import (  # noqa: F401
    _AGENT_RE,
    _KV_RE,
    _METRIC_KEYS,
    _NAME_RE,
    _RUN_ID_RE,
    CHECKPOINT_SUFFIXES,
    GPU_DEFAULT_KINDS,
    JSON_CTYPE,
    RUN_KINDS,
    _append_jsonl,
    _atomic_write_json,
    _coerce_number,
    _data_root,
    _publish_dry_run_viewers,
    _read_jsonl,
    _spec_numeric_params,
    _utc_now,
    default_bus_path,
    default_command,
    default_workbench_root,
    normalize_run_request,
    parse_checkpoint_line,
    parse_metric_line,
)
