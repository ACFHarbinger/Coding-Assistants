"""JSON routes for the dashboard. Returns None when the path belongs to the art job API."""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import re  # noqa: F401
from urllib.parse import parse_qs  # noqa: F401

from src.artlab.jobs import JobError, rate_job, repo_root  # noqa: F401
from src.dashboard import (  # noqa: F401  # noqa: F401  # noqa: F401  # noqa: F401
    bench_api,
    bench_review,
    dataset_stats,
    fsbrowse,
    gpu_usage,
    hpo_studies,
    lore_changes,
    lore_decisions,
    lore_index,
    lore_open_questions,
    lore_portraits,
    media,
    meta,
    playtests,
    research_journals,
    research_runs,
    stitch_ws,
    tasks,
    viz_data,
    workbench_bridge,
    workbench_runs,
    worktrees,
)
from src.dashboard import bus as agent_bus  # noqa: F401
from src.dashboard import extract as extract_dashboard  # noqa: F401
from src.dashboard.assist import assist  # noqa: F401
from src.dashboard.bible import bible  # noqa: F401
from src.dashboard.blind import get_review, list_packs, pack_info, pair_image, reveal, save_review  # noqa: F401
from src.dashboard.browse import browse  # noqa: F401
from src.dashboard.catalog import catalog  # noqa: F401
from src.dashboard.drafts import accept_draft, create_draft, draft_text, list_drafts  # noqa: F401
from src.dashboard.economy import add_entry  # noqa: F401
from src.dashboard.economy import summary as economy_summary  # noqa: F401
from src.dashboard.gallery import image_file, list_dir  # noqa: F401
from src.dashboard.ledger import hash_model, ledger_rows  # noqa: F401
from src.dashboard.networks import network_plans  # noqa: F401
from src.dashboard.overview import overview  # noqa: F401
from src.dashboard.provenance_view import provenance  # noqa: F401
from src.dashboard.sets import (  # noqa: F401
    add_image,
    create_set,
    diversity,
    edit_image,
    get_set,
    image_bytes,
    list_sets,
    move_image,
    promote,
    rate_image,
    set_caption,
    set_tags,
    undo_image,
    warnings,
)
from src.dashboard.stats import current_report, ingest_path, ingest_text  # noqa: F401
from src.dashboard.studio import (  # noqa: F401
    accept_variant,
    add_variant,
    assist_board,
    create_board,
    list_boards,
)
from src.dashboard.training_plan import training_plan  # noqa: F401
from src.metrics.report import weekly_report  # noqa: F401
from src.workflows.check import check_workflows  # noqa: F401

from .dispatch import (  # noqa: F401
    handle,
    query_map,
)
from .routes import (  # noqa: F401
    _BLIND,
    _BOARD,
    _CHANGES_DIFF,
    _DRAFT,
    _EXTRACT_PREVIEW_STATUS,
    _EXTRACT_RUN,
    _HPO_FILES,
    _HPO_MEDIA,
    _HPO_NAME,
    _HPO_SHEET,
    _HPO_STUDY,
    _PORTRAIT,
    _R_FIGURE,
    _R_JOB,
    _R_JOURNAL,
    _R_RUN,
    _R_VIZ,
    _SET,
    _hpo,
    _hpo_claims,
    _query_int,
    _research,
    _research_claims,
    claims,
)
