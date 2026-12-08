"""Research runs: list and inspect style-lab run folders, serve their images, record T1
checks, and launch new experiments through ``harness/src/style_lab/exp.py``.

Roots come from the environment (never hard-coded home paths):

- ``ROGUE_PLAY_RESEARCH_RUNS``: run folders, default ``<repo>/temp/ref-frames/runs``.
- ``ROGUE_PLAY_REF_FRAMES``: reference frames, default ``<repo>/temp/ref-frames``.
- ``ROGUE_PLAY_STYLE_PYTHON``: the python that runs the experiment, default ``python3``.
- ``COMFYUI_URL``: ComfyUI, default ``http://127.0.0.1:8188``. Launching refuses with 503
  when ``GET /system_stats`` does not answer.

The launcher is an in-process queue with one worker thread: one job at a time. The
worker holds ``<runs root>/_claude_lab/gpu.lock`` (``fcntl.flock`` LOCK_EX) for the render,
and tells ``exp.py`` it already holds it (``ROGUE_PLAY_GPU_LOCK_HELD=1``). ``exp.py``
releases that hold when its renders are done (``ROGUE_PLAY_GPU_LOCK_FD``), so scoring does
not block the slot.

Read-only views for the Runs tab: ``lineage()`` (runs as a forest by base, joined with
the journal rows that cite them; the leaderboard reads the same nodes), ``comfy_queue()``
(ComfyUI ``/queue`` summary, 503 when ComfyUI is down) and ``gpu_lock_state()``.
``RunLauncher.submit_sweep`` queues one edit template over up to 12 values.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import argparse  # noqa: F401
import collections  # noqa: F401
import fcntl  # noqa: F401
import json  # noqa: F401
import logging  # noqa: F401
import math  # noqa: F401
import os  # noqa: F401
import queue  # noqa: F401
import re  # noqa: F401
import signal  # noqa: F401
import subprocess  # noqa: F401
import sys  # noqa: F401
import tempfile  # noqa: F401
import threading  # noqa: F401
import time  # noqa: F401
import urllib.error
import urllib.request  # noqa: F401
import uuid  # noqa: F401
from collections.abc import Callable  # noqa: F401
from pathlib import Path  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.core.fsm import IllegalTransition, Machine, TransitionLog, TransitionRecord  # noqa: F401
from src.shared.errors import JobError  # noqa: F401
from src.shared.paths import data_root  # noqa: F401

from .lab import (  # noqa: F401
    _LAB_PATHS,
    _cited_run,
    _lock_state,
    _seeds,
    _split_node,
    comfy_interrupt,
    comfy_queue,
    comfy_up,
    default_command,
    gpu_lock_state,
    journal_index,
    lab_paths,
    lineage,
    pool_slots,
)
from .paths import (  # noqa: F401
    _AGENT,
    _AGENT_RUN,
    _EXP_NAME,
    _EXTRA_FILES,
    _GRAPH_FILE,
    _IMAGE_FILE,
    _NOTE_FILES,
    _RESERVED,
    _RUN_NAME,
    _SCORE_FILES,
    _SHOT,
    DEFAULT_BASE,
    DEV_SHOTS,
    LAB_DIR,
    METRICS,
    STANDARD_SEEDS,
    SWEEP_MAX,
    _base,
    _change,
    _config,
    _full16_dir,
    _images_dir,
    _inside,
    _is_run,
    _load_json,
    _n_scored,
    _pngs,
    _score_pair,
    _shot_of,
    _shots,
    _sig_label,
    _sig_splits,
    _significance,
    _slot_dict,
    _slot_fields,
    _split_score_dict,
    _t1_map,
    comfy_url,
    gpu_lock_path,
    ref_root,
    run_dir,
    runs_root,
    style_python,
    transition_log_path,
)
from .run_launcher import (  # noqa: F401
    _LAUNCHER,
    _LAUNCHER_LOCK,
    _PHASE,
    _TERMINAL,
    LAUNCHER_FSM,
    RunLauncher,
    _logger,
    _slot_view,
    _terminate,
    add_cli_parser,
    launcher,
    main,
    run_cli,
    set_launcher,
)
from .runs import (  # noqa: F401
    _T1_LOCK,
    _atomic_json,
    _extra,
    _graphs,
    _number,
    _resolved_base,
    get_run,
    graph_bytes,
    image_bytes,
    image_file,
    journal_base,
    list_runs,
    og_frames,
    save_t1,
)
