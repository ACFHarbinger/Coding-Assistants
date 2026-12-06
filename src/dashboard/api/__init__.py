"""JSON routes for the dashboard. Returns None when the path belongs to the art job API."""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import re  # noqa: F401
from urllib.parse import parse_qs  # noqa: F401

from src.artlab.jobs import JobError, rate_job, repo_root  # noqa: F401
from src.dashboard import bus as agent_bus  # noqa: F401
from src.dashboard.bench import api as bench_api  # noqa: F401
from src.dashboard.bench import review as bench_review  # noqa: F401
from src.dashboard.bible import bible  # noqa: F401
from src.dashboard.blind.pairs import (  # noqa: F401
    get_review,
    list_packs,
    pack_info,
    pair_image,
    reveal,
    save_review,
)
from src.dashboard.files import (
    fsbrowse,  # noqa: F401
    worktrees,  # noqa: F401
)
from src.dashboard.files.browse import browse  # noqa: F401
from src.dashboard.lore import changes as lore_changes  # noqa: F401
from src.dashboard.lore import decisions as lore_decisions  # noqa: F401
from src.dashboard.lore import index as lore_index  # noqa: F401
from src.dashboard.lore import open_questions as lore_open_questions  # noqa: F401
from src.dashboard.lore import portraits as lore_portraits  # noqa: F401
from src.dashboard.overseer import tasks  # noqa: F401
from src.dashboard.overseer.assist import assist  # noqa: F401
from src.dashboard.overseer.economy import add_entry  # noqa: F401
from src.dashboard.overseer.economy import summary as economy_summary  # noqa: F401
from src.dashboard.overseer.ledger import hash_model, ledger_rows  # noqa: F401
from src.dashboard.overseer.stats import current_report, ingest_path, ingest_text  # noqa: F401
from src.dashboard.overview import overview  # noqa: F401
from src.dashboard.playtests import routes as playtests  # noqa: F401
from src.dashboard.research import (
    dataset_stats,  # noqa: F401
    gpu_usage,  # noqa: F401
    hpo_studies,  # noqa: F401
)
from src.dashboard.research import journals as research_journals  # noqa: F401
from src.dashboard.research import runs as research_runs  # noqa: F401
from src.dashboard.research.networks import network_plans  # noqa: F401
from src.dashboard.research.training_plan import training_plan  # noqa: F401
from src.dashboard.review import extract as extract_dashboard  # noqa: F401
from src.dashboard.review import (
    media,  # noqa: F401
    meta,  # noqa: F401
    stitch_ws,  # noqa: F401
)
from src.dashboard.review.catalog import catalog  # noqa: F401
from src.dashboard.review.drafts import accept_draft, create_draft, draft_text, list_drafts  # noqa: F401
from src.dashboard.review.gallery import image_file, list_dir  # noqa: F401
from src.dashboard.review.provenance_view import provenance  # noqa: F401
from src.dashboard.review.sets import (  # noqa: F401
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
from src.dashboard.review.studio import (  # noqa: F401
    accept_variant,
    add_variant,
    assist_board,
    create_board,
    list_boards,
)
from src.dashboard.workbench import bridge as workbench_bridge  # noqa: F401
from src.dashboard.workbench import runs as workbench_runs  # noqa: F401
from src.dashboard.workbench import viz_data  # noqa: F401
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
