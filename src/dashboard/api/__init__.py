"""JSON routes for the dashboard. Returns None when the path belongs to the art job API."""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import re
from urllib.parse import parse_qs

from src.artlab.jobs import JobError, rate_job, repo_root
from src.dashboard import bus as agent_bus
from src.dashboard.bench import api as bench_api
from src.dashboard.bench import review as bench_review
from src.dashboard.bible import bible
from src.dashboard.bridge import jobs as workbench_runs
from src.dashboard.bridge import viz as viz_data
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.files import (
    fsbrowse,
    worktrees,
)
from src.dashboard.files.browse import browse
from src.dashboard.lore import changes as lore_changes
from src.dashboard.lore import decisions as lore_decisions
from src.dashboard.lore import index as lore_index
from src.dashboard.lore import open_questions as lore_open_questions
from src.dashboard.lore import portraits as lore_portraits
from src.dashboard.overseer import tasks
from src.dashboard.overseer.assist import assist
from src.dashboard.overseer.economy import add_entry
from src.dashboard.overseer.economy import summary as economy_summary
from src.dashboard.overseer.ledger import hash_model, ledger_rows
from src.dashboard.overseer.stats import current_report, ingest_path, ingest_text
from src.dashboard.overview import overview
from src.dashboard.playtests import routes as playtests
from src.dashboard.research import (
    dataset_stats,
    gpu_usage,
    hpo_studies,
)
from src.dashboard.research import journals as research_journals
from src.dashboard.research import runs as research_runs
from src.dashboard.research.networks import network_plans
from src.dashboard.research.training_plan import training_plan
from src.dashboard.review import extract as extract_dashboard
from src.dashboard.review import (
    media,
    meta,
    stitch_ws,
)
from src.dashboard.review.blind.pairs import (
    get_review,
    list_packs,
    pack_info,
    pair_image,
    reveal,
    save_review,
)
from src.dashboard.review.catalog import catalog
from src.dashboard.review.drafts import accept_draft, create_draft, draft_text, list_drafts
from src.dashboard.review.gallery import image_file, list_dir
from src.dashboard.review.provenance_view import provenance
from src.dashboard.review.sets import (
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
from src.dashboard.review.studio import (
    accept_variant,
    add_variant,
    assist_board,
    create_board,
    list_boards,
)
from src.metrics.report import weekly_report
from src.workflows.check import check_workflows

from .dispatch import (
    handle,
    query_map,
)
from .routes import (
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
