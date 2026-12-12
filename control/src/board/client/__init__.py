"""Thin stdlib client for GitHub Project #34 over the ``gh`` CLI (#139).

Design invariants (from docs/planning/research/task-board/):
- Multi-field item updates use a single aliased GraphQL mutation (not N
  ``gh project item-edit`` calls).
- Project/field/option IDs are cached under
  ``$ROGUE_PLAY_DATA/dashboard/board_schema_cache.json`` and refreshed on miss.
- ``claim_issue`` serializes local processes with ``fcntl.flock`` and uses
  GitHub issue-comment ``createdAt`` order as the server-side tie-breaker.
- ``done_issue`` moves Status to ``Review`` (never ``Done``).
- ``block_issue`` maps overseer blockers (``afonso`` / ``owner`` / ``acfharbinger``)
  to ``Needs ACFHarbinger``, and other blockers to ``Blocked``.
- ``find_stale`` is strictly read-only and never auto-releases claims.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import contextlib  # noqa: F401
import dataclasses  # noqa: F401
import fcntl  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import random  # noqa: F401
import re  # noqa: F401
import subprocess  # noqa: F401
import time  # noqa: F401
from collections.abc import Callable, Iterator  # noqa: F401
from datetime import datetime, timedelta, timezone  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import Any  # noqa: F401

from .board_client import (  # noqa: F401
    BoardClient,
)
from .config import (  # noqa: F401
    _AGENT_ALIASES,
    _CLAIM_COMMENT_RE,
    _OWNER_BLOCK_TARGETS,
    _TRANSIENT_MARKERS,
    DEFAULT_OWNER,
    DEFAULT_PROJECT_NUMBER,
    DEFAULT_REPO,
    FIELD_AGENT,
    FIELD_DASHBOARD_TASK,
    FIELD_DAY,
    FIELD_HEARTBEAT,
    FIELD_LANE,
    FIELD_NEXT_ACTION,
    FIELD_NOW,
    FIELD_PRIORITY,
    FIELD_SIZE,
    FIELD_STATUS,
    STATUS_BACKLOG,
    STATUS_BLOCKED,
    STATUS_CLAIMED,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_NEEDS_OWNER,
    STATUS_READY,
    STATUS_REJECTED,
    STATUS_REVIEW,
    BoardConfig,
    BoardError,
    GhResult,
    GhRunner,
    _extract_issue_number,
    _is_transient,
    _lookup_case_insensitive,
    _normalize_item,
    default_gh_runner,
    format_utc,
    normalize_agent,
    parse_utc,
    utc_now,
)
