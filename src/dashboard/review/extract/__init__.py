"""Dashboard Extract routes (#202, contract: docs/planning/extract-tab.md).

Routes ``POST /extract/probe``, ``POST /extract/snapshot``, ``POST /extract/export``
(synchronous, small) and ``GET /extract/runs/{id}/frames``. The HTTP process
never imports the pipeline (same rule as catalog_bridge): every extractor call
is a stdlib-only subprocess ``python -m pipeline.src.operations ...`` run from the
pipeline package dir, exactly like the job worker. Output-root rules are
enforced pipeline-side (``pipeline.src.operations.dashboard._check_out_dir``) and
re-checked here before spawning: outputs never go under ``~/Downloads/Data``,
``Rogue-Play-Datasets`` or the repo ``game/`` tree; sources are read-only local
paths.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import hashlib  # noqa: F401
import hmac  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import secrets  # noqa: F401
import shutil  # noqa: F401
import subprocess  # noqa: F401
import threading  # noqa: F401
import time  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import Any  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.shared.errors import JobError  # noqa: F401
from src.supervise.broker import pipeline_command, worker_environment  # noqa: F401
from src.supervise.store import JobStore, database_path  # noqa: F401

from .files import (  # noqa: F401
    _FRAME_URL_TTL,
    _IMAGE_TYPES,
    _MAX_DELETE,
    _MAX_OUTPUTS,
    _NATURAL,
    _RESERVED,
    _SIZES,
    _T_MS,
    _VIDEO_TYPES,
    THUMB_W,
    _allowed_roots,
    _extract_root,
    _jpeg_size,
    _jsonl_times,
    _kind,
    _natural,
    _registered_roots,
    _roots_file,
    _sig,
    _thumb_file,
    _thumb_slots,
    _under,
    confine,
    delete,
    export_job,
    export_job_payload,
    frame_file,
    frame_url,
    outputs,
    register_root,
    still,
    verify_frame,
)
from .frames import (  # noqa: F401
    _CLI_TIMEOUT,
    _FORBIDDEN_OUT,
    _check_out_arg,
    _check_source,
    _cli,
    _job_store,
    _out_for,
    _stores,
    export_range,
    frame_row,
    probe,
    run_frames,
    snapshot,
)
from .previews import (  # noqa: F401
    _PREVIEW_DEFAULT_MS,
    _PREVIEW_EXT,
    _PREVIEW_EXTS,
    _PREVIEW_KEEP,
    _PREVIEW_MAX_BYTES,
    _PREVIEW_MAX_MS,
    _PREVIEW_TIMEOUT,
    _PREVIEW_URL_TTL,
    _PREVIEW_VF,
    PREVIEW_ID,
    _cancel_superseded_previews,
    _evict_previews,
    _preview_build,
    _preview_dir,
    _preview_jobs,
    _preview_lock,
    _preview_secret,
    _preview_sig,
    _preview_slots,
    _preview_state,
    _PreviewCancelled,
    _run_ffmpeg,
    _set_progress,
    _window_arg,
    preview_id,
    preview_path,
    preview_start,
    preview_status,
    sign_preview,
    verify_preview,
)
