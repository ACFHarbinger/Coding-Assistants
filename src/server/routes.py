"""Every HTTP route, one row each: method, path, who may call it, what answers it.

``claims()``, ``handle()`` and the role checks of the server all read this table;
``python -m src.main routes`` prints it.

The last column of a row is one of three things:

* a function: a dashboard route, answered by ``handle()``;
* a name (``_BY_SERVER``): answered by ``handler.py`` itself, before ``handle()`` is asked,
  because it streams, serves byte ranges, takes signed URLs or needs the server object. The
  order of those checks is in ``ArtLabHandler._dispatch``;
* ``None``: claimed by the dashboard API although nothing answers it, so it ends in 404.

Access has a second layer, the prefix defaults below the table. They apply to a path whether
or not it has a row, so a new write under one of them is overseer-only without saying so.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import NamedTuple

from src.dashboard import bus as agent_bus
from src.dashboard import project_board
from src.dashboard.api import lore, media, overseer, research, review
from src.dashboard.bench import annotations as bench_annotations
from src.dashboard.bench import api as bench_api
from src.dashboard.bench import launch as bench_launch
from src.dashboard.bench import lora_norms as bench_lora_norms
from src.dashboard.bench import review as bench_review
from src.dashboard.bench import run_index
from src.dashboard.bench import runs as bench_runs
from src.dashboard.bench import training as bench_training
from src.dashboard.bible import bible
from src.dashboard.bridge import jobs as workbench
from src.dashboard.cast import routes as cast
from src.dashboard.files import fsbrowse, worktrees
from src.dashboard.overseer import tasks
from src.dashboard.overseer.economy import summary as economy_summary
from src.dashboard.overseer.ledger import hash_model, ledger_rows
from src.dashboard.overseer.stats import current_report
from src.dashboard.overview import overview
from src.dashboard.playtests import routes as playtests
from src.dashboard.playtests import store as playtest_store
from src.dashboard.research import dataset_stats, gpu_usage
from src.dashboard.research import journals as research_journals
from src.dashboard.research import runs as research_runs
from src.dashboard.research.networks import network_plans
from src.dashboard.research.runs import t1_batch
from src.dashboard.research.training_plan import training_plan
from src.dashboard.review import extract, stitch_ws
from src.dashboard.review import media as media_store
from src.dashboard.review import meta as media_meta
from src.dashboard.review.blind import best_of_four
from src.dashboard.review.blind import bt as blind_bt
from src.dashboard.review.blind.pairs import list_packs, pack_info
from src.dashboard.review.catalog import catalog
from src.dashboard.review.drafts import accept_draft, list_drafts
from src.dashboard.review.sets import create_set, diversity, get_set, list_sets, warnings
from src.dashboard.review.studio import assist_board, list_boards
from src.metrics.report import weekly_report
from src.shared.request import Request
from src.workflows.check import check_workflows

# Who may call a route. Before the first account exists, every caller is the local overseer.
OPEN = "open"  # answered before authentication
JOB_TOKEN = "job-token"  # the running job's own token, not an account
ANY = "any"  # any account
OVERSEER = "overseer"  # role checked and audited before any route runs
OVERSEER_READ = "overseer-read"  # role checked, not audited: Range requests are chatty
OVERSEER_IN_ADAPTER = "overseer (adapter)"  # settings_routes checks and audits it
EXPORT_GRANT = "overseer or dataset_export"  # checked by catalog_routes
BY_JOB_KIND = "any (overseer by job kind)"  # checked by ArtLabHandler._pipeline

JSON = "application/json; charset=utf-8"
PNG = "image/png"
# As the content type: the function returns (data, content type).
# As the status and the content type: it returns (status, data, content type).
FROM_CALL = None


class Route(NamedTuple):
    method: str  # "*" is every method
    path: str  # {name} is a parameter of the kind ``name`` in ``_PARAMS``
    role: str
    call: Callable[[Request], object] | str | None
    status: int | None = 200
    ctype: str | None = JSON


_RUN = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}"
# Review listing alias: these names under /media/ are routes of their own, not worktrees.
_MEDIA_RESERVED = "list|file|info|verdicts|unreviewed|verdict|seen|meta"
_PARAMS = {
    "id32": r"[a-f0-9]{32}",
    "item": r"[a-f0-9]{12}",
    "workbench": r"[a-f0-9]{12,32}",
    "sha": r"[a-f0-9]{12,64}",
    "slug": r"[a-z0-9][a-z0-9-]{0,48}",
    "journal": r"[a-z0-9][a-z0-9-]{0,63}",
    "portrait": r"[a-z0-9_]{1,48}",
    "study": r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}",
    "run": _RUN,
    "style_run": rf"(?!(?:jobs|lineage|sweep|t1-batch)(?:/|\Z)){_RUN}",
    "index_run": rf"(?!rebuild\Z){_RUN}",
    "worktree": rf"(?!(?:{_MEDIA_RESERVED})\Z)[A-Za-z0-9][A-Za-z0-9._-]{{0,79}}",
    "int": r"\d+",
    "segment": r"[^/]+",
    "image_id": r"[^/]{1,256}",
    "rest": r".*",
    "viz": r"summary|flows|network|machines|activity|scores|diverging|radar|bubbles",
    "set_action": r"image|move|caption|tags|rating|edit|undo|warnings|diversity|promote",
    "video": r"mp4|ogv",
    # Under /cast/, whatever has no row of its own for that method.
    "cast_get_other": r"(?!(?:meta|view|profile|health|composition|art)\Z).*",
    "cast_post_other": r"(?!(?:whatif|suggest|stub|html)\Z).*",
}

# Served by handler.py ahead of the dashboard routes.
_STATIC = "security._static"
_BY_SERVER = (
    ("GET", "/", OPEN, _STATIC),
    ("GET", "/studio", OPEN, _STATIC),
    ("GET", "/benchlab", OPEN, _STATIC),
    ("GET", "/benchlab/{rest}", OPEN, _STATIC),
    ("POST", "/jobs/pipeline/{id32}/heartbeat", JOB_TOKEN, "_pipeline_heartbeat"),
    ("GET", "/accounts", OVERSEER, "_admin"),
    ("POST", "/accounts", OVERSEER, "_admin"),
    ("PUT", "/accounts", OVERSEER, "_admin"),
    ("GET", "/health", ANY, "_dispatch"),
    ("GET", "/extract/preview/{id32}.{video}", OVERSEER_READ, "_send_ranged"),
    ("HEAD", "/extract/preview/{id32}.{video}", OVERSEER_READ, "_send_ranged"),
    ("GET", "/media/file", ANY, "_media_file"),
    ("HEAD", "/media/file", ANY, "_media_file"),
    ("GET", "/playtests/sessions/{id32}/media/{item}", OVERSEER, "_playtests_stream"),
    ("HEAD", "/playtests/sessions/{id32}/media/{item}", OVERSEER, "_playtests_stream"),
    ("POST", "/playtests/sessions/{id32}/media", OVERSEER, "_playtests_stream"),
    ("GET", "/catalog/images", ANY, "catalog_routes"),
    ("GET", "/catalog/images/{image_id}", ANY, "catalog_routes"),
    ("GET", "/catalog/search", ANY, "catalog_routes"),
    ("GET", "/catalog/stats", ANY, "catalog_routes"),
    ("GET", "/ingest/tag-vocab", ANY, "catalog_routes"),
    ("POST", "/pipeline/query/preview", ANY, "catalog_routes"),
    ("POST", "/catalog/search", ANY, "catalog_routes"),
    ("POST", "/catalog/datasets", EXPORT_GRANT, "catalog_routes"),
    ("GET", "/settings/cloud", OVERSEER_IN_ADAPTER, "settings_routes"),
    ("PUT", "/settings/cloud", OVERSEER, "settings_routes"),
    ("GET", "/training/runs/{id32}/metrics", ANY, "training_routes"),
    ("GET", "/jobs/pipeline", ANY, "_pipeline"),
    ("GET", "/jobs/pipeline/{id32}", ANY, "_pipeline"),
    ("POST", "/jobs/pipeline", BY_JOB_KIND, "_pipeline"),
    ("POST", "/jobs/pipeline/{id32}/cancel", BY_JOB_KIND, "_pipeline"),
    ("GET", "/extract/frame", OVERSEER_READ, "_send_ranged"),
    ("HEAD", "/extract/frame", OVERSEER_READ, "_send_ranged"),
    ("POST", "/extract/export-job", OVERSEER, "_dispatch"),
    ("GET", "/workflows", ANY, "_dispatch"),
    ("GET", "/presets", ANY, "_dispatch"),
    ("GET", "/jobs", ANY, "_dispatch"),
    ("POST", "/jobs", ANY, "_dispatch"),
    ("GET", "/jobs/{id32}", ANY, "_job"),
    ("GET", "/jobs/{id32}/image", ANY, "_job"),
    ("POST", "/jobs/{id32}/image", ANY, "_job"),
    ("POST", "/jobs/{id32}/edit", ANY, "_job"),
    ("POST", "/jobs/{id32}/undo", ANY, "_job"),
    ("POST", "/jobs/{id32}/decision", ANY, "_job"),
    ("POST", "/jobs/{id32}/comfy", ANY, "_job"),
)

_OVERVIEW = (
    ("GET", "/overview", ANY, lambda r: overview()),
    ("GET", "/worktrees", ANY, lambda r: worktrees.state()),
    ("PUT", "/worktree", OVERSEER, overseer.set_worktree),
    ("GET", "/catalog", ANY, lambda r: catalog()),
    ("GET", "/browse", ANY, overseer.browse_path),
    ("GET", "/provenance", ANY, overseer.provenance_rows),
    ("GET", "/bible", ANY, lambda r: bible()),
    ("GET", "/ledger", ANY, lambda r: ledger_rows()),
    ("POST", "/ledger", ANY, None),
    ("POST", "/ledger/hash", ANY, lambda r: hash_model(str(r.body.get("key") or ""))),
    ("GET", "/training", ANY, lambda r: training_plan()),
    ("POST", "/training", OVERSEER, None),
    ("GET", "/training/networks", ANY, lambda r: network_plans()),
    ("GET", "/metrics", ANY, lambda r: weekly_report()),
    ("GET", "/workflows/check", ANY, lambda r: check_workflows()),
    ("GET", "/stats", ANY, lambda r: current_report()),
    ("POST", "/stats/ingest", ANY, overseer.ingest),
    ("GET", "/economy", ANY, lambda r: economy_summary()),
    ("POST", "/economy/entries", ANY, overseer.add_economy_entry, 201),
    ("POST", "/jobs/{id32}/rating", ANY, overseer.rate_art_job),
)

_TASKS = (
    ("GET", "/tasks", ANY, overseer.list_tasks),
    ("POST", "/tasks", OVERSEER, overseer.create_task, 201),
    ("POST", "/tasks/read", OVERSEER, lambda r: tasks.mark_all_read()),
    ("GET", "/tasks/{id32}", ANY, lambda r: tasks.get_task(r.args[0])),
    ("PATCH", "/tasks/{id32}", OVERSEER, overseer.update_task),
    ("PUT", "/tasks/{id32}/answers", OVERSEER, overseer.save_answers),
)

_MEDIA = (
    ("GET", "/gallery", ANY, media.gallery),
    ("GET", "/gallery/image", ANY, media.gallery_image, 200, FROM_CALL),
    ("GET", "/media", ANY, lambda r: media_store.list_roots()),
    ("GET", "/media/list", ANY, media.listing),
    ("GET", "/media/{worktree}", ANY, media.worktree_listing),
    ("GET", "/media/info", ANY, media.info),
    ("GET", "/media/verdicts", ANY, media.verdicts),
    ("GET", "/media/unreviewed", ANY, media.unreviewed),
    ("POST", "/media/verdict", ANY, media.save_verdict),
    ("POST", "/media/seen", ANY, media.seen),
    ("POST", "/media/seen/dir", ANY, media.seen_dir),
    ("GET", "/media/meta", ANY, media.meta_get),
    ("GET", "/media/meta/list", ANY, media.meta_list),
    ("GET", "/media/meta/suggest", ANY, lambda r: media_meta.suggestions()),
    ("POST", "/media/meta", ANY, media.meta_save),
    ("POST", "/media/meta/sync", ANY, lambda r: media_meta.sync_curated()),
)

_LORE = (
    ("GET", "/lore/index", ANY, lore.index),
    ("GET", "/lore/concordance", ANY, lore.concordance),
    ("GET", "/lore/timeline", ANY, lore.timeline),
    ("GET", "/lore/docs-links", ANY, lore.docs_links),
    ("GET", "/lore/changes", ANY, lore.changes),
    ("GET", "/lore/changes/{segment}/diff", ANY, lore.changes_diff),
    ("GET", "/lore/decisions", ANY, lore.decisions),
    ("GET", "/lore/open-questions", ANY, lore.open_questions, 200, FROM_CALL),
    ("GET", "/lore/portrait/{portrait}", ANY, lore.portrait, 200, FROM_CALL),
)

_BLIND = (
    ("POST", "/blind4/sheet", OVERSEER, lambda r: best_of_four.create_sheet(r.body), 201),
    ("GET", "/blind4/image", OVERSEER, review.blind4_image, 200, PNG),
    ("GET", "/blind4/next", OVERSEER, lambda r: best_of_four.next_sheet()),
    ("GET", "/blind4/progress", OVERSEER, lambda r: best_of_four.progress()),
    ("POST", "/blind4/queue", OVERSEER, review.blind4_queue, 201),
    ("POST", "/blind4/pick", OVERSEER, lambda r: best_of_four.record_pick(r.body), 201),
    ("GET", "/blind", ANY, lambda r: list_packs()),
    ("GET", "/blind/{slug}", ANY, lambda r: pack_info(r.args[0])),
    ("GET", "/blind/{slug}/pair", ANY, review.blind_pair, 200, PNG),
    ("POST", "/blind/{slug}/pair", ANY, None),
    ("GET", "/blind/{slug}/review", ANY, review.blind_review),
    ("POST", "/blind/{slug}/review", ANY, review.blind_save_review),
    ("GET", "/blind/{slug}/reveal", ANY, None),
    ("POST", "/blind/{slug}/reveal", ANY, review.blind_reveal),
)

_STUDIO = (
    ("GET", "/studio/boards", ANY, lambda r: {"boards": list_boards()}),
    ("POST", "/studio/boards", ANY, review.board_create, 201),
    ("POST", "/studio/boards/{id32}/variant", ANY, review.board_variant),
    ("POST", "/studio/boards/{id32}/assist", ANY, lambda r: assist_board(r.args[0])),
    ("POST", "/studio/boards/{id32}/accept", ANY, review.board_accept),
    ("GET", "/drafts", ANY, lambda r: {"drafts": list_drafts()}),
    ("POST", "/drafts", ANY, review.draft_create, 201),
    ("POST", "/drafts/{id32}/accept", ANY, lambda r: accept_draft(r.args[0])),
    ("POST", "/drafts/{id32}/assist", ANY, review.draft_assist),
)

_SETS = (
    ("GET", "/sets", ANY, lambda r: {"sets": list_sets()}),
    ("POST", "/sets", ANY, lambda r: create_set(str(r.body.get("name") or "")), 201),
    ("GET", "/sets/{slug}", ANY, lambda r: get_set(r.args[0])),
    ("GET", "/sets/{slug}/image", ANY, review.set_image, 200, PNG),
    ("POST", "/sets/{slug}/image", ANY, review.set_add_image),
    ("POST", "/sets/{slug}/move", ANY, review.set_move),
    ("POST", "/sets/{slug}/caption", ANY, review.set_set_caption),
    ("POST", "/sets/{slug}/tags", ANY, review.set_set_tags),
    ("POST", "/sets/{slug}/rating", ANY, review.set_rate),
    ("POST", "/sets/{slug}/edit", ANY, review.set_edit),
    ("POST", "/sets/{slug}/undo", ANY, review.set_undo),
    ("GET", "/sets/{slug}/warnings", ANY, lambda r: warnings(r.args[0])),
    ("GET", "/sets/{slug}/diversity", ANY, lambda r: diversity(r.args[0])),
    ("POST", "/sets/{slug}/promote", OVERSEER, review.set_promote),
    # Any other method on a set path is claimed too. These two stay below the rows above.
    ("*", "/sets/{slug}", ANY, None),
    ("*", "/sets/{slug}/{set_action}", ANY, None),
)

_FILES = (
    ("POST", "/extract/probe", OVERSEER, lambda r: extract.probe(r.body)),
    ("POST", "/extract/snapshot", OVERSEER, lambda r: extract.snapshot(r.body)),
    ("POST", "/extract/export", OVERSEER, lambda r: extract.export_range(r.body)),
    ("POST", "/extract/preview", OVERSEER, lambda r: extract.preview_start(r.body)),
    ("POST", "/extract/still", OVERSEER, lambda r: extract.still(r.body)),
    ("POST", "/extract/delete", OVERSEER, lambda r: extract.delete(r.body)),
    ("GET", "/extract/outputs", OVERSEER_READ, lambda r: extract.outputs(r.query)),
    ("GET", "/extract/preview/{segment}/status", OVERSEER_READ,
     lambda r: extract.preview_status(r.args[0])),
    ("GET", "/extract/runs/{id32}/frames", OVERSEER_READ, lambda r: extract.run_frames(r.args[0])),
    ("GET", "/extract/frame", OVERSEER_READ, None),  # the server's row above answers it
    ("GET", "/fs/roots", OVERSEER_READ, lambda r: fsbrowse.roots()),
    ("GET", "/fs/list", OVERSEER_READ, overseer.fs_list),
    ("GET", "/stitch/workspace", OVERSEER, lambda r: stitch_ws.workspace(r.q("path"))),
    ("POST", "/stitch/adjustments", OVERSEER, lambda r: stitch_ws.write_adjustments(r.body)),
    ("POST", "/stitch/rerun", OVERSEER, lambda r: stitch_ws.rerun(r.body)),
)

_PT = "/playtests/sessions/{id32}"
_PLAYTESTS = (
    ("GET", "/playtests/sessions", OVERSEER, lambda r: playtest_store.list_sessions(r.query)),
    ("POST", "/playtests/sessions", OVERSEER,
     lambda r: playtest_store.create_session(r.body), 201),
    ("GET", "/playtests/telemetry/candidates", OVERSEER,
     lambda r: playtest_store.telemetry_candidates()),
    ("GET", "/playtests/compare", OVERSEER, playtests.compare),
    ("POST", "/playtests/reindex", OVERSEER, lambda r: playtest_store.reindex()),
    ("GET", _PT, OVERSEER, lambda r: playtest_store.get_session(r.args[0])),
    ("PATCH", _PT, OVERSEER, lambda r: playtest_store.update_session(r.args[0], r.body)),
    ("DELETE", _PT, OVERSEER, lambda r: playtest_store.delete_session(r.args[0])),
    ("PATCH", _PT + "/media/{item}", OVERSEER,
     lambda r: playtest_store.patch_media(*r.args, r.body)),
    ("DELETE", _PT + "/media/{item}", OVERSEER, lambda r: playtest_store.delete_media(*r.args)),
    # A raw upload to this path is streamed by the server (_playtests_stream).
    ("POST", _PT + "/telemetry", OVERSEER, playtests.add_telemetry_auto, 201),
    ("GET", _PT + "/telemetry/{item}/summary", OVERSEER,
     lambda r: playtest_store.telemetry_summary(*r.args)),
    ("DELETE", _PT + "/telemetry/{item}", OVERSEER,
     lambda r: playtest_store.delete_telemetry(*r.args)),
)

_WB = "/workbench/runs/{workbench}"
_WORKBENCH = (
    ("GET", "/workbench/runs", ANY, workbench.list_request),
    ("POST", "/workbench/runs", ANY, workbench.submit_request, 201),
    ("GET", "/workbench/runs/transitions", ANY, workbench.transitions_request),
    ("GET", _WB, ANY, workbench.get_request),
    ("GET", _WB + "/logs", ANY, workbench.logs_request),
    ("GET", _WB + "/metrics", ANY, workbench.metrics_request),
    ("GET", _WB + "/checkpoints", ANY, workbench.checkpoints_request),
    ("POST", _WB + "/stop", ANY, workbench.stop_request),
)

_HPO = "/hpo/studies/{study}"
_STUDIES = (
    ("GET", "/hpo/studies", ANY, research.studies),
    ("GET", _HPO, ANY, research.study),
    ("GET", _HPO + "/trials/{int}/files", ANY, research.trial_files),
    ("GET", _HPO + "/trials/{int}/media", ANY, research.trial_media, 200, FROM_CALL),
    ("GET", _HPO + "/sheet", ANY, research.sheet, 200, FROM_CALL),
    ("POST", _HPO + "/sheet", ANY, research.build_sheet),
    ("GET", "/bench-review/runs", ANY, lambda r: bench_review.list_runs()),
    ("GET", "/bench-review/trends", ANY, lambda r: bench_review.trends(
        r.q("metric", "composite_score"), r.q("split", "both"))),
    ("GET", "/bench-review/deltas", ANY, lambda r: bench_review.deltas(
        r.q("run"), r.q("base"), r.q("split", "both"))),
    ("GET", "/bench-review/sheets", ANY, lambda r: bench_review.sheets(r.q("run"))),
    ("GET", "/bench-review/sheet", ANY,
     lambda r: bench_review.sheet_bytes(r.q("run"), r.q("file")), 200, FROM_CALL),
    ("GET", "/bus/claims", OVERSEER, lambda r: agent_bus.claims_report()),
    ("GET", "/bus/feed", ANY, lambda r: agent_bus.feed()),
    ("GET", "/bus/board", OVERSEER, lambda r: agent_bus.board_report()),
    ("GET", "/bus/questions", OVERSEER, lambda r: agent_bus.questions_report(
        include_answered=r.q("all") in ("1", "true", "yes"))),
    ("POST", "/bus/answer", OVERSEER, lambda r: agent_bus.post_answer(r.body), 201),
    ("GET", "/board/project", OVERSEER, lambda r: project_board.report()),
    ("POST", "/board/project/move", OVERSEER, lambda r: project_board.move(r.body)),
)

_RJ = "/research/journals/{journal}"
_RR = "/research/runs"
_RESEARCH = (
    ("GET", "/research/viz/{viz}", OVERSEER, research.viz),
    ("GET", "/research/gpu-usage", ANY, lambda r: gpu_usage.report()),  # Lane 27 telemetry
    ("GET", "/research/datasets", ANY, lambda r: dataset_stats.report()),
    ("GET", "/research/journals", ANY, lambda r: research_journals.list_journals()),
    ("GET", _RJ, ANY, research.journal),
    ("GET", _RJ + "/figures/{sha}", ANY, research.figure, 200, FROM_CALL),
    ("POST", _RJ + "/sessions", OVERSEER, research.append_session, 201),
    ("POST", _RJ + "/rows", OVERSEER, research.append_row, 201),
    ("GET", _RR, ANY, research.runs),
    ("POST", _RR, OVERSEER, research.submit_run, 202),
    ("GET", _RR + "/t1-batch", OVERSEER, research.t1_preview),
    ("POST", _RR + "/t1-batch", OVERSEER, lambda r: t1_batch.apply(r.body)),
    ("POST", _RR + "/t1-batch/undo", OVERSEER, lambda r: t1_batch.undo(r.body)),
    ("GET", _RR + "/jobs", ANY, research.jobs),
    ("GET", _RR + "/jobs/{id32}", ANY, research.job),
    ("POST", _RR + "/jobs/{id32}/cancel", OVERSEER, research.cancel_job),
    ("GET", _RR + "/lineage", ANY, lambda r: research_runs.lineage()),
    ("POST", _RR + "/sweep", OVERSEER, research.sweep, 202),
    ("GET", "/research/comfy/queue", ANY, lambda r: research_runs.comfy_queue()),
    ("GET", "/research/gpu-lock", ANY, lambda r: research_runs.gpu_lock_state()),
    ("GET", _RR + "/{style_run}", ANY, research.run),
    ("GET", _RR + "/{style_run}/image", ANY, research.run_image, 200, PNG),
    ("GET", _RR + "/{style_run}/graph", ANY, research.run_graph),
    ("PUT", _RR + "/{style_run}/t1", OVERSEER, research.save_t1),
)

_B = "/research/bench"
_BENCH = (
    ("GET", _B + "/configs", OVERSEER, lambda r: bench_launch.list_configs()),
    ("GET", _B + "/analytics", OVERSEER, bench_api.analytics),
    ("GET", _B + "/importance", OVERSEER, bench_api.importance),
    ("GET", _B + "/compare", OVERSEER, bench_api.compare),
    ("GET", _B + "/embedding", OVERSEER, bench_api.embedding),
    ("GET", _B + "/training", OVERSEER, bench_api.trainings),
    ("GET", _B + "/training/{run}", OVERSEER, lambda r: bench_training.get_training(r.args[0])),
    # LoRA layer norms / stable rank per saved epoch (read-only)
    ("GET", _B + "/training/{run}/norms", OVERSEER,
     lambda r: bench_lora_norms.get_norms(r.args[0])),
    ("GET", _B + "/runs/{run}", OVERSEER, lambda r: bench_runs.compare(r.args[0])),
    ("GET", _B + "/runs/{run}/image", OVERSEER, bench_api.image, 200, FROM_CALL),
    ("GET", _B + "/runs/{run}/image_info", OVERSEER, bench_api.image_info),
    ("GET", _B + "/runs/{run}/annotations", OVERSEER,
     lambda r: bench_annotations.load(r.args[0])),
    ("PUT", _B + "/runs/{run}/annotations", OVERSEER, bench_api.save_annotations),
    ("GET", _B + "/index", OVERSEER, bench_api.index),
    ("POST", _B + "/index/rebuild", OVERSEER, lambda r: run_index.rebuild()),
    ("GET", _B + "/index/{index_run}", OVERSEER, lambda r: run_index.run_detail(r.args[0])),
    ("GET", _B + "/blind/leaderboard", OVERSEER,
     lambda r: blind_bt.pack_leaderboard(r.q("pack"))),
    ("GET", _B + "/blind/verdicts", OVERSEER, lambda r: blind_bt.verdict_summary()),
    ("GET", _B + "/blind/next-pair", OVERSEER, bench_api.next_pair),
)

# Character statistics. The service picks the status, so every row returns all three values.
_CAST_OWN = (
    ("GET", "/cast/meta", lambda r: cast.get("meta", r.query)),
    ("GET", "/cast/view", lambda r: cast.get("view", r.query, "category", "forms")),
    ("GET", "/cast/profile", lambda r: cast.profile(r.query)),
    ("GET", "/cast/health", lambda r: cast.get("health", r.query)),
    ("GET", "/cast/composition", lambda r: cast.get("composition", r.query)),
    ("GET", "/cast/art", lambda r: cast.art(r.query)),
    ("POST", "/cast/whatif",
     lambda r: cast.post("whatif", r.body, "traits", "category", "forms")),
    ("POST", "/cast/suggest",
     lambda r: cast.post("suggest", r.body, "fixed", "count", "seed", "category", "forms")),
    ("POST", "/cast/stub", lambda r: cast.post("stub", r.body, "traits", "category")),
    ("POST", "/cast/html", lambda r: cast.post("html", r.body)),
)
# Unknown /cast/ requests get the 404 in the cast envelope. HEAD is not claimed.
_CAST_OTHER = tuple(
    (method, f"/cast/{{{kind}}}",
     lambda r, method=method: cast.unknown(method, "/cast/" + r.args[0]))
    for method, kind in (("GET", "cast_get_other"), ("POST", "cast_post_other"),
                         ("PUT", "rest"), ("PATCH", "rest"), ("DELETE", "rest"))
)
_CAST = tuple((method, path, ANY, call, FROM_CALL, FROM_CALL)
              for method, path, call in (*_CAST_OWN, *_CAST_OTHER))

ROUTES: tuple[Route, ...] = tuple(
    Route(*row)
    for group in (_BY_SERVER, _OVERVIEW, _TASKS, _MEDIA, _LORE, _BLIND, _STUDIO, _SETS, _FILES,
                  _PLAYTESTS, _WORKBENCH, _STUDIES, _RESEARCH, _BENCH, _CAST)
    for row in group
)

# --- prefix defaults ------------------------------------------------------------------------
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_READ_METHODS = frozenset({"GET", "HEAD"})

# Overseer-only for every method.
_ALL_PATHS = frozenset({
    "/stitch/workspace", "/stitch/adjustments", "/stitch/rerun",  # pipeline output sidecars
    "/playtests",
    "/bus/claims", "/bus/board", "/bus/questions", "/bus/answer",  # agent bus claims/board/questions/answers
    "/board/project", "/board/project/move",  # GitHub Project kanban mirror and card moves
    "/research/runs/t1-batch", "/research/runs/t1-batch/undo",  # a shot+seed T1 batch
    "/accounts",
})
_ALL_PREFIXES = (
    "/playtests/",  # playtest media may be adult content
    "/research/bench/",  # benchmark and training runs, OG frames
    "/blind4/",  # pick sheets, images, queue, progress and picks
    "/research/viz/",  # aggregates bus agents and paths, playtest scores and bench runs
    "/accounts/",
)
# Overseer-only for writes.
_WRITE_PATHS = frozenset({
    "/filters", "/settings", "/sources", "/training", "/comfy", "/worktree", "/tasks",
    "/tasks/read",
    "/extract/probe", "/extract/snapshot", "/extract/export", "/extract/preview",  # #202
    "/extract/still", "/extract/export-job", "/extract/delete",
})
_WRITE_PREFIXES = (
    "/filters/", "/settings/", "/sources/", "/training/", "/comfy/", "/tasks/",
    "/research/",  # round 11l: journal appends, T1 checks, run launches
)
_WRITE_SUFFIXES = ("/promote", "/adult-confirm")
# Overseer-only for reads, without an audit line.
_READ_PREFIXES = ("/extract/", "/fs/")


def _compile(template: str) -> re.Pattern[str]:
    parts = re.split(r"\{(\w+)\}", template)  # literal, kind, literal, kind, ...
    return re.compile("".join(
        f"({_PARAMS[part]})" if index % 2 else re.escape(part)
        for index, part in enumerate(parts)))


_COMPILED = tuple((row, _compile(row.path)) for row in ROUTES)


def _matching(method: str, path: str):
    """``(row, path parameters)`` for every row that covers this request, in table order."""
    for row, pattern in _COMPILED:
        if row.method in (method, "*"):
            found = pattern.fullmatch(path)
            if found:
                yield row, found.groups()


def find(method: str, path: str) -> tuple[Route, tuple[str | None, ...]] | None:
    """The first row for this request, with its path parameters."""
    return next(_matching(method, path), None)


def claims(method: str, path: str) -> bool:
    """True when the request is a dashboard route, so ``handle()`` gets it."""
    return any(not isinstance(row.call, str) for row, _ in _matching(method, path))


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None, raw: bytes,
           image_name: str | None):
    """Return (status, payload, content_type), or None when nothing answers."""
    for row, args in _matching(method, path):
        if isinstance(row.call, str):
            continue
        if row.call is None:
            return None
        result = row.call(Request(args, query, body, raw, image_name))
        if row.status is FROM_CALL:
            return result
        if row.ctype is FROM_CALL:
            data, ctype = result
            return row.status, data, ctype
        return row.status, result, row.ctype
    return None


def overseer_route(method: str, path: str) -> bool:
    """True when the server must check the overseer role, and audit, before anything else."""
    if path in _ALL_PATHS or path.startswith(_ALL_PREFIXES):
        return True
    if method in _WRITE_METHODS and (path in _WRITE_PATHS or path.startswith(_WRITE_PREFIXES)
                                     or path.endswith(_WRITE_SUFFIXES)):
        return True
    return any(row.role == OVERSEER for row, _ in _matching(method, path))


def overseer_read(method: str, path: str) -> bool:
    """True for an overseer-only read that is not audited."""
    if method not in _READ_METHODS:
        return False
    return path.startswith(_READ_PREFIXES) or any(
        row.role == OVERSEER_READ for row, _ in _matching(method, path))


def _served_by(call: Callable | str | None) -> str:
    if call is None:
        return "nothing (404)"
    if isinstance(call, str):
        return f"server: {call}"
    if call.__name__ == "<lambda>":
        return f"server/routes.py:{call.__code__.co_firstlineno}"
    return f"{call.__module__.removeprefix('src.')}.{call.__name__}"


def format_table() -> str:
    """The table and the prefix defaults as text."""
    rows = [("METHOD", "PATH", "WHO", "ANSWERED BY")]
    rows += [(r.method, r.path, r.role, _served_by(r.call)) for r in ROUTES]
    widths = [max(len(row[column]) for row in rows) for column in range(3)]
    lines = ["  ".join([*(cell.ljust(width) for cell, width in zip(row, widths)), row[3]])
             for row in rows]
    lines += ["", "Prefix defaults (they apply with or without a row; a trailing * is a prefix):"]
    for label, paths, prefixes, suffixes in (
        ("overseer, every method", _ALL_PATHS, _ALL_PREFIXES, ()),
        ("overseer, writes", _WRITE_PATHS, _WRITE_PREFIXES, _WRITE_SUFFIXES),
        ("overseer-read, reads", (), _READ_PREFIXES, ()),
    ):
        shown = [*sorted(paths), *(p + "*" for p in prefixes), *("*" + s for s in suffixes)]
        lines.append(f"  {label}: {' '.join(shown)}")
    return "\n".join(lines)
