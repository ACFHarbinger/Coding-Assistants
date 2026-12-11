"""Playtest sessions: session.json storage, SQLite index, upload validation, compare.

Everything lives under ``ROGUE_PLAY_PLAYTESTS_DIR`` (default
``~/RoguePlay-Data/private/playtests``), never inside the repository. Playtest media may be
adult content: nothing here logs file contents, and the server exposes the files only on
overseer-only routes. ``session.json`` is the truth; ``playtests.db`` is a rebuildable index.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import json  # noqa: F401
import math  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import secrets  # noqa: F401
import shutil  # noqa: F401
import sqlite3  # noqa: F401
import subprocess  # noqa: F401
import threading  # noqa: F401
from datetime import UTC, datetime  # noqa: F401
from pathlib import Path  # noqa: F401
from urllib.parse import unquote  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.shared.errors import JobError  # noqa: F401

from .media import (  # noqa: F401
    _EXT_ALIAS,
    _IMAGE_TYPES,
    _VIDEO_TYPES,
    _caption,
    _clean_name,
    _find,
    _probe_duration,
    _sniff,
    _telemetry_module,
    _thumbnail,
    _timestamp,
    _tool,
    add_media,
    add_telemetry,
    compare,
    delete_media,
    delete_telemetry,
    media_file,
    patch_media,
    telemetry_candidates,
    telemetry_summary,
)
from .sessions import (  # noqa: F401
    _BUILD_STR,
    _DB_READY,
    _LOCK,
    _PROTO,
    _TESTER,
    IMAGE_MAX,
    ITEM_RE,
    MAX_CUSTOM,
    METRICS,
    NOTES_MAX,
    SCORE_KEYS,
    SESSION_RE,
    TELEMETRY_MAX,
    VIDEO_MAX,
    VIDEO_SECONDS_MAX,
    _apply,
    _check_item,
    _connect,
    _index,
    _int,
    _now,
    _num,
    _q,
    _reindex,
    _save,
    _score,
    _score_avg,
    _session_dir,
    _text,
    _write_json,
    create_session,
    delete_session,
    get_session,
    list_sessions,
    reindex,
    root,
    tmp_dir,
    update_session,
)
