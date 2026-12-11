"""Read-only data for the Insights pages: ``GET /research/viz/<name>?range=1w|1m|3m|1y|all``.

Nine builders, one per route of the data contract (summary, flows, network, machines,
activity, scores, diverging, radar, bubbles). Every response is a JSON object with at least
``{"name", "range", "source", "empty", "note"}`` plus its payload. When a source is missing
or has nothing in the range the builder says so (``empty: true`` and a ``note``); it never
invents numbers.

Nothing here writes, creates a directory or opens a lock file. The existing readers that do
(``tasks.list_tasks`` takes a lock file, ``playtests_store.root`` makes its folder,
``run_index`` rebuilds SQLite, ``research_runs.launcher`` starts threads) are bypassed: the
same files are read directly with the same path rules. Scanned children that are symlinks
are skipped, so nothing outside the repo and data roots is followed. Work is bounded
(``MAX_RUNS`` run folders, ``MAX_CELLS`` heatmap cells, ``MAX_LOG_BYTES`` per log) so a
request stays well under a second on the real data.

Times: the agent bus writes naive local times; tasks, playtests and runs write UTC. All
stamps are turned into naive local time before they are compared.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import csv  # noqa: F401
import importlib  # noqa: F401
import math  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import sys  # noqa: F401
from collections import Counter, defaultdict  # noqa: F401
from datetime import datetime, timedelta  # noqa: F401
from pathlib import Path  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.core import fsm  # noqa: F401
from src.dashboard import bus as agent_bus  # noqa: F401
from src.dashboard.bench import analytics as bench_analytics  # noqa: F401
from src.dashboard.bench import runs as bench_runs  # noqa: F401
from src.dashboard.bridge import jobs as workbench_runs  # noqa: F401
from src.dashboard.overseer import tasks  # noqa: F401
from src.dashboard.research import hpo_studies  # noqa: F401
from src.dashboard.research import runs as rr  # noqa: F401
from src.shared.errors import JobError  # noqa: F401

from .charts import (  # noqa: F401
    _MACHINE_MODULES,
    _SCORE_METRICS,
    _heatmap,
    _log_counts,
    _lower_is_better,
    _machine_logs,
    _per_image_cells,
    _task_board_machine,
    build,
    build_activity,
    build_bubbles,
    build_diverging,
    build_machines,
    build_radar,
    build_scores,
    discover_machines,
)
from .sources import (  # noqa: F401
    _BRANCH,
    _BUS_CACHE,
    _CLOSERS,
    _EMPTY_HINT,
    _LANE,
    _PATHISH,
    _SESSION_DIR,
    _TICK,
    KINDS,
    MAX_CELLS,
    MAX_DAYS,
    MAX_FLOW_STEP,
    MAX_LOG_BYTES,
    MAX_RUNS,
    MAX_SESSIONS,
    NAMES,
    RADAR_SERIES,
    RANGES,
    SPARK_DAYS,
    Window,
    _asset_area,
    _asset_source,
    _envelope,
    _gpu_pct,
    _kpi,
    _licence_state,
    _local,
    _mtime,
    _num,
    _overlap_seconds,
    _readable_file,
    _round,
    _score_for,
    _spark,
    _status_at,
    _study_time,
    _task_events,
    bus_path,
    data_dir,
    gpu_intervals,
    list_runs,
    list_studies,
    load_posts,
    load_register,
    load_sessions,
    load_tasks,
    parse_ts,
    playtests_dir,
    post_time,
    register_file,
    tasks_file,
)
from .summary import (  # noqa: F401
    _flow_payload,
    _post_targets,
    build_flows,
    build_network,
    build_summary,
)
