"""JSON routes for the dashboard. Returns None when the path belongs to the art job API."""

from __future__ import annotations

import re
from urllib.parse import parse_qs

from src.artlab.jobs import JobError, rate_job, repo_root
from src.dashboard.assist import assist
from src.dashboard.blind import get_review, list_packs, pack_info, pair_image, reveal, save_review
from src.dashboard.bible import bible
from src.dashboard.browse import browse
from src.dashboard.catalog import catalog
from src.dashboard.gallery import image_file, list_dir
from src.dashboard import media, meta, tasks, worktrees
from src.dashboard.drafts import accept_draft, create_draft, draft_text, list_drafts
from src.dashboard import extract as extract_dashboard
from src.dashboard import fsbrowse
from src.dashboard import stitch_ws
from src.dashboard import lore_index
from src.dashboard import lore_portraits
from src.dashboard import lore_changes  # Mistral Cross #294: GET /lore/changes route only
from src.dashboard import lore_decisions  # Mistral Cross #321: GET /lore/decisions route only
from src.dashboard import lore_open_questions  # Kimi Cross #299: GET /lore/open-questions route only
from src.dashboard import research_journals, research_runs  # round 11l: Research screen
from src.dashboard import hpo_studies, workbench_bridge
from src.dashboard import bench_api  # Bench Lab: /research/bench/*
from src.dashboard import playtests  # Playtests tab: /playtests/*
from src.dashboard import workbench_runs  # Workbench L2: /workbench/runs/*
from src.dashboard import bench_review  # REQUESTS lane 1: read-only /bench-review/*
from src.dashboard import bus as agent_bus  # Agent Bus panel: GET /bus/claims
from src.dashboard import viz_data  # Insights pages: read-only GET /research/viz/*
from src.dashboard import dataset_stats, gpu_usage  # Lane 27 telemetry: read-only sources
from src.dashboard.ledger import hash_model, ledger_rows
from src.dashboard.overview import overview
from src.dashboard.provenance_view import provenance
from src.dashboard.sets import (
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
from src.dashboard.economy import add_entry, summary as economy_summary
from src.dashboard.networks import network_plans
from src.dashboard.stats import current_report, ingest_path, ingest_text
from src.dashboard.studio import accept_variant, add_variant, assist_board, create_board, list_boards
from src.dashboard.training_plan import training_plan
from src.metrics.report import weekly_report
from src.workflows.check import check_workflows

_SET = re.compile(r"^/sets/([a-z0-9][a-z0-9-]{0,48})(?:/(image|move|caption|tags|rating|edit|undo|warnings|diversity|promote))?$")
_BLIND = re.compile(r"^/blind/([a-z0-9][a-z0-9-]{0,48})/(pair|review|reveal)$")
_DRAFT = re.compile(r"^/drafts/([a-f0-9]{32})/(accept|assist)$")
_BOARD = re.compile(r"^/studio/boards/([a-f0-9]{32})/(variant|assist|accept)$")
# #202: dashboard Extract routes (control/src/dashboard/extract.py).
_EXTRACT_RUN = re.compile(r"^/extract/runs/([a-f0-9]{32})/frames$")
_EXTRACT_PREVIEW_STATUS = re.compile(r"^/extract/preview/([^/]+)/status$")
_PORTRAIT = re.compile(r"^/lore/portrait/([a-z0-9_]{1,48})$")
_CHANGES_DIFF = re.compile(r"^/lore/changes/([^/]+)/diff$")  # Mistral Cross #316
# Round 11l Research screen: journals and style-lab runs (writes are overseer routes).
_R_JOURNAL = re.compile(r"^/research/journals/([a-z0-9][a-z0-9-]{0,63})(?:/(sessions|rows))?$")
_R_FIGURE = re.compile(r"^/research/journals/([a-z0-9][a-z0-9-]{0,63})/figures/([a-f0-9]{12,64})$")
_R_JOB = re.compile(r"^/research/runs/jobs/([a-f0-9]{32})(/cancel)?$")
_R_RUN = re.compile(r"^/research/runs/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})(?:/(image|graph|t1))?$")
_R_VIZ = re.compile(r"^/research/viz/(summary|flows|network|machines|activity|scores|diverging|radar|bubbles)$")
_HPO_NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}"
_HPO_STUDY = re.compile(rf"^/hpo/studies/({_HPO_NAME})$")
_HPO_FILES = re.compile(rf"^/hpo/studies/({_HPO_NAME})/trials/(\d+)/files$")
_HPO_MEDIA = re.compile(rf"^/hpo/studies/({_HPO_NAME})/trials/(\d+)/media$")
_HPO_SHEET = re.compile(rf"^/hpo/studies/({_HPO_NAME})/sheet$")


def _query_int(query: dict[str, list[str]], key: str, default: int) -> int:
    raw = (query.get(key) or [None])[0]
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise JobError(f"{key} must be an integer") from exc


def _research_claims(method: str, path: str) -> bool:
    if path.startswith("/research/bench/"):
        return bench_api.claims(method, path)
    if _R_VIZ.fullmatch(path):
        return method == "GET"
    if path in {"/research/gpu-usage", "/research/datasets"}:  # Lane 27 telemetry sources
        return method == "GET"
    if path == "/research/journals" or _R_FIGURE.fullmatch(path):
        return method == "GET"
    journal = _R_JOURNAL.fullmatch(path)
    if journal:
        return method == ("GET" if journal.group(2) is None else "POST")
    if path == "/research/runs":
        return method in {"GET", "POST"}
    if path in {"/research/runs/jobs", "/research/runs/lineage", "/research/comfy/queue", "/research/gpu-lock"}:
        return method == "GET"
    if path == "/research/runs/sweep":
        return method == "POST"
    job = _R_JOB.fullmatch(path)
    if job:
        return method == ("POST" if job.group(2) else "GET")
    run = _R_RUN.fullmatch(path)
    if run and run.group(1) not in {"jobs", "lineage", "sweep"}:
        action = run.group(2)
        return (method == "GET" and action in {None, "image", "graph"}) or (method == "PUT" and action == "t1")
    return False


def _research(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    json_type = "application/json; charset=utf-8"
    if path.startswith("/research/bench/"):
        return bench_api.handle(method, path, query, body)
    viz = _R_VIZ.fullmatch(path)
    if viz:
        return (200, viz_data.build(viz.group(1), query), json_type) if method == "GET" else None
    if method == "GET" and path == "/research/gpu-usage":  # Lane 27 telemetry sources
        return 200, gpu_usage.report(), json_type
    if method == "GET" and path == "/research/datasets":
        return 200, dataset_stats.report(), json_type
    if method == "GET" and path == "/research/journals":
        return 200, research_journals.list_journals(), json_type
    figure = _R_FIGURE.fullmatch(path)
    if figure and method == "GET":
        data, mime = research_journals.figure_image(*figure.groups())
        return 200, data, mime
    journal = _R_JOURNAL.fullmatch(path)
    if journal:
        jid, action = journal.groups()
        if method == "GET" and action is None:
            return 200, research_journals.get_journal(jid), json_type
        if method == "POST" and action == "sessions":
            return 201, research_journals.append_session(jid, body or {}), json_type
        if method == "POST" and action == "rows":
            return 201, research_journals.append_row(jid, body or {}), json_type
        return None
    if method == "GET" and path == "/research/runs":
        return 200, research_runs.list_runs((query.get("prefix") or [""])[0]), json_type
    if method == "POST" and path == "/research/runs":
        return 202, {"job": research_runs.launcher().submit(body or {})}, json_type
    if method == "GET" and path == "/research/runs/jobs":
        return 200, research_runs.launcher().list(), json_type
    if method == "GET" and path == "/research/runs/lineage":
        return 200, research_runs.lineage(), json_type
    if method == "POST" and path == "/research/runs/sweep":
        return 202, research_runs.launcher().submit_sweep(body or {}), json_type
    if method == "GET" and path == "/research/comfy/queue":
        return 200, research_runs.comfy_queue(), json_type
    if method == "GET" and path == "/research/gpu-lock":
        return 200, research_runs.gpu_lock_state(), json_type
    job = _R_JOB.fullmatch(path)
    if job:
        if method == "POST" and job.group(2):
            return 200, {"job": research_runs.launcher().cancel(job.group(1))}, json_type
        if method == "GET" and not job.group(2):
            return 200, {"job": research_runs.launcher().get(job.group(1))}, json_type
        return None
    run = _R_RUN.fullmatch(path)
    if run and run.group(1) not in {"jobs", "lineage", "sweep"}:
        name, action = run.groups()
        if method == "GET" and action is None:
            return 200, research_runs.get_run(name), json_type
        if method == "GET" and action == "image":
            data = research_runs.image_bytes(name, (query.get("file") or [""])[0], (query.get("set") or ["run"])[0])
            return 200, data, "image/png"
        if method == "GET" and action == "graph":
            return 200, research_runs.graph_bytes(name, (query.get("file") or [""])[0]), json_type
        if method == "PUT" and action == "t1":
            return 200, research_runs.save_t1(name, body or {}), json_type
    return None


def _hpo_claims(method: str, path: str) -> bool:
    if _HPO_SHEET.fullmatch(path):
        return method in {"GET", "POST"}
    if method != "GET":
        return False
    return (
        path == "/hpo/studies"
        or bool(_HPO_STUDY.fullmatch(path) or _HPO_FILES.fullmatch(path) or _HPO_MEDIA.fullmatch(path))
    )


def _hpo(method: str, path: str, query: dict[str, list[str]], body: dict | None = None):
    """``/hpo/studies*``. Workbench-run studies (``wb-<id>``, ``source: "workbench"``) are
    listed too; their ``dry_run: true`` placeholders only with ``GET /hpo/studies?include_dry_runs=1``.
    ``GET|POST /hpo/studies/<name>/sheet`` serves/builds the lane-12 comparison sheet."""
    json_type = "application/json; charset=utf-8"
    sheet = _HPO_SHEET.fullmatch(path)
    if sheet:
        if method == "POST":
            return 200, hpo_studies.build_sheet(sheet.group(1), body or {}), json_type
        if method == "GET":
            data, ctype = hpo_studies.sheet_bytes(sheet.group(1))
            return 200, data, ctype
        return None
    if method != "GET":
        return None
    if path == "/hpo/studies":
        return 200, hpo_studies.list_studies(workbench_bridge.want_dry(query)), json_type
    study = _HPO_STUDY.fullmatch(path)
    if study:
        return 200, hpo_studies.get_study(study.group(1)), json_type
    files = _HPO_FILES.fullmatch(path)
    if files:
        return 200, hpo_studies.trial_files(files.group(1), int(files.group(2))), json_type
    media = _HPO_MEDIA.fullmatch(path)
    if media:
        data, ctype = hpo_studies.media_bytes(
            media.group(1), int(media.group(2)), (query.get("rel") or [""])[0]
        )
        return 200, data, ctype
    return None


def claims(method: str, path: str) -> bool:
    if playtests.is_playtests(path):
        return playtests.claims(method, path)
    if path.startswith("/workbench/"):
        return workbench_runs.claims(method, path)
    if path.startswith("/hpo/"):
        return _hpo_claims(method, path)
    if path.startswith("/bench-review/"):
        return bench_review.claims(method, path)
    if path.startswith("/bus/"):
        return agent_bus.claims(method, path)
    if path.startswith("/research/"):
        return _research_claims(method, path)
    if path == "/worktrees" and method == "GET":
        return True
    if path == "/worktree" and method == "PUT":
        return True
    if path in {"/overview", "/catalog", "/ledger", "/provenance", "/bible", "/training", "/drafts", "/sets", "/browse"}:
        return method == "GET" or path in {"/ledger", "/training", "/drafts", "/sets"} and method == "POST"
    if path in {"/lore/index", "/lore/concordance", "/lore/docs-links", "/lore/decisions", "/lore/timeline"} and method == "GET":
        return True
    if path == "/lore/changes" and method == "GET":  # Mistral Cross #294
        return True
    if _CHANGES_DIFF.fullmatch(path) and method == "GET":  # Mistral Cross #316
        return True
    if path == "/lore/open-questions" and method == "GET":  # Kimi Cross #299
        return True
    if _PORTRAIT.fullmatch(path) and method == "GET":
        return True
    if path in {"/gallery", "/gallery/image"} and method == "GET":
        return True
    if path in {"/media", "/media/list", "/media/info", "/media/verdicts", "/media/unreviewed"} and method == "GET":
        return True
    if path == "/tasks" and method in {"GET", "POST"}:
        return True
    if re.fullmatch(r"/tasks/[a-f0-9]{32}", path) and method in {"GET", "PATCH"}:
        return True
    if path == "/tasks/read" and method == "POST":
        return True
    if re.fullmatch(r"/tasks/[a-f0-9]{32}/answers", path) and method == "PUT":
        return True
    if path in {"/media/verdict", "/media/seen", "/media/seen/dir"} and method == "POST":
        return True
    if path in {"/media/meta", "/media/meta/list", "/media/meta/suggest"} and method == "GET":
        return True
    if path in {"/media/meta", "/media/meta/sync"} and method == "POST":
        return True
    if path == "/blind" and method == "GET":
        return True
    if re.fullmatch(r"/blind/[a-z0-9][a-z0-9-]{0,48}", path) and method == "GET":
        return True
    if _BLIND.fullmatch(path) and method in {"GET", "POST"}:
        return True
    if path == "/ledger/hash" and method == "POST":
        return True
    if path == "/training/networks" and method == "GET":
        return True
    if path == "/metrics" and method == "GET":
        return True
    if path == "/workflows/check" and method == "GET":
        return True
    if path == "/stats" and method == "GET":
        return True
    if path == "/stats/ingest" and method == "POST":
        return True
    if path == "/economy" and method == "GET":
        return True
    if path == "/economy/entries" and method == "POST":
        return True
    if path == "/studio/boards" and method in {"GET", "POST"}:
        return True
    if _BOARD.fullmatch(path) and method == "POST":
        return True
    if _DRAFT.fullmatch(path) and method == "POST":
        return True
    if _SET.fullmatch(path):
        return True
    if method == "POST" and re.fullmatch(r"/jobs/[a-f0-9]{32}/rating", path):
        return True
    # #202: dashboard Extract routes (overseer-gated POSTs in artlab/server.py).
    if method == "POST" and path in {"/extract/probe", "/extract/snapshot", "/extract/export", "/extract/preview",
                                     "/extract/still", "/extract/delete"}:
        return True
    if method == "GET" and path in {"/extract/frame", "/extract/outputs"}:
        return True  # overseer-gated in artlab/server.py (frame bytes are served there)
    if method == "GET" and _EXTRACT_PREVIEW_STATUS.fullmatch(path):
        return True
    if method == "GET" and _EXTRACT_RUN.fullmatch(path):
        return True
    if method == "GET" and path in {"/fs/roots", "/fs/list"}:
        return True  # overseer-gated in artlab/server.py
    # Stitch workspace (overseer-gated in artlab/server.py).
    if method == "GET" and path == "/stitch/workspace":
        return True
    if method == "POST" and path in {"/stitch/adjustments", "/stitch/rerun"}:
        return True
    return False


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None, raw: bytes, image_name: str | None):
    """Return (status, payload, content_type) or None."""
    if playtests.is_playtests(path):
        return playtests.handle(method, path, query, body)
    if path.startswith("/workbench/"):
        return workbench_runs.handle(method, path, query, body)
    if path.startswith("/hpo/"):
        return _hpo(method, path, query, body)
    if path.startswith("/bench-review/"):
        return bench_review.handle(method, path, query, body)
    if path.startswith("/bus/"):
        return agent_bus.handle(method, path)
    if path.startswith("/research/"):
        return _research(method, path, query, body)
    if method == "GET" and path == "/worktrees":
        return 200, worktrees.state(), "application/json; charset=utf-8"
    if method == "PUT" and path == "/worktree":
        payload = body or {}
        return 200, worktrees.set_state(payload.get("read"), payload.get("write")), "application/json; charset=utf-8"
    if method == "GET" and path == "/gallery":
        return 200, list_dir((query.get("dir") or [""])[0], (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "GET" and path == "/media":
        return 200, media.list_roots(), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/list":
        return 200, media.list_dir((query.get("root") or [""])[0], (query.get("dir") or [""])[0],
                                   (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/info":
        return 200, media.record((query.get("root") or [""])[0], (query.get("path") or [""])[0],
                                 (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/verdicts":
        return 200, media.latest_verdicts((query.get("root") or [""])[0], (query.get("dir") or [""])[0],
                                          (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "POST" and path == "/media/verdict":
        payload = body or {}
        tree = payload.get("worktree")
        return 200, media.save_verdict(str(payload.get("root") or ""), str(payload.get("path") or ""), str(payload.get("verdict") or ""),
                                       str(payload.get("note") or ""), payload.get("watched_all") is True,
                                       str(tree) if tree else None, payload.get("score")), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/unreviewed":
        tree = (query.get("worktree") or [""])[0] or None
        return 200, media.unreviewed(tree), "application/json; charset=utf-8"
    if method == "POST" and path == "/media/seen":
        payload = body or {}
        tree = payload.get("worktree")
        return 200, media.mark_seen(str(payload.get("root") or ""), str(payload.get("path") or ""),
                                    str(tree) if tree else None), "application/json; charset=utf-8"
    if method == "POST" and path == "/media/seen/dir":
        payload = body or {}
        tree = payload.get("worktree")
        return 200, media.mark_dir_seen(str(payload.get("root") or ""), str(payload.get("dir") or ""),
                                        str(tree) if tree else None, payload.get("recursive") is not False), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/meta":
        return 200, meta.get((query.get("root") or [""])[0], (query.get("path") or [""])[0],
                             (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/meta/list":
        return 200, meta.badges((query.get("root") or [""])[0], (query.get("dir") or [""])[0],
                                (query.get("worktree") or [""])[0] or None), "application/json; charset=utf-8"
    if method == "GET" and path == "/media/meta/suggest":
        return 200, meta.suggestions(), "application/json; charset=utf-8"
    if method == "POST" and path == "/media/meta":
        payload = body or {}
        tree = payload.get("worktree")
        return 200, meta.save(str(payload.get("root") or ""), str(payload.get("path") or ""),
                              str(tree) if tree else None, payload.get("overrides")), "application/json; charset=utf-8"
    if method == "POST" and path == "/media/meta/sync":
        return 200, meta.sync_curated(), "application/json; charset=utf-8"
    if method == "GET" and path == "/tasks":
        status = (query.get("status") or [""])[0] or None
        open_only = (query.get("open") or [""])[0] in {"1", "true", "yes"}
        return 200, tasks.list_tasks(status, open_only=open_only), "application/json; charset=utf-8"
    if method == "POST" and path == "/tasks":
        payload = body or {}
        return 201, tasks.create(
            str(payload.get("title") or ""),
            str(payload.get("description") or ""),
            where=str(payload.get("where") or ""),
            link=str(payload.get("link") or ""),
            created_by=str(payload.get("created_by") or payload.get("by") or ""),
            items=payload.get("items"),
            markdown=payload.get("markdown"),
        ), "application/json; charset=utf-8"
    if method == "POST" and path == "/tasks/read":
        return 200, tasks.mark_all_read(), "application/json; charset=utf-8"
    task_answers = re.fullmatch(r"/tasks/([a-f0-9]{32})/answers", path)
    if task_answers and method == "PUT":
        payload = body or {}
        return 200, tasks.save_answers(
            task_answers.group(1), payload.get("answers") or {}, submit=payload.get("submit") is True
        ), "application/json; charset=utf-8"
    task_one = re.fullmatch(r"/tasks/([a-f0-9]{32})", path)
    if task_one and method == "GET":
        return 200, tasks.get_task(task_one.group(1)), "application/json; charset=utf-8"
    if task_one and method == "PATCH":
        payload = body or {}
        read = payload.get("read")
        read_flag = True if read is True else False if read is False else None
        status = payload.get("status")
        return 200, tasks.update(
            task_one.group(1),
            status=str(status) if status else None,
            note=str(payload.get("note") or ""),
            read=read_flag,
        ), "application/json; charset=utf-8"
    if method == "GET" and path == "/gallery/image":
        data, ctype = image_file((query.get("path") or [""])[0], (query.get("worktree") or [""])[0] or None)
        return 200, data, ctype
    if method == "GET" and path == "/blind":
        return 200, list_packs(), "application/json; charset=utf-8"
    blind_pack = re.fullmatch(r"/blind/([a-z0-9][a-z0-9-]{0,48})", path)
    if method == "GET" and blind_pack:
        return 200, pack_info(blind_pack.group(1)), "application/json; charset=utf-8"
    blind = _BLIND.fullmatch(path)
    if blind:
        pack, action = blind.groups()
        payload = body or {}
        if method == "GET" and action == "pair":
            return 200, pair_image(pack, (query.get("n") or [""])[0]), "image/png"
        if method == "GET" and action == "review":
            return 200, get_review(pack, (query.get("reviewer") or [""])[0]), "application/json; charset=utf-8"
        if method == "POST" and action == "review":
            return 200, save_review(pack, str(payload.get("reviewer") or ""), payload.get("criteria") or [],
                                    payload.get("picks") or {}, payload.get("submit") is True), "application/json; charset=utf-8"
        if method == "POST" and action == "reveal":
            return 200, reveal(pack, payload.get("confirm") is True), "application/json; charset=utf-8"
        return None
    if method == "GET" and path == "/overview":
        return 200, overview(), "application/json; charset=utf-8"
    if method == "GET" and path == "/catalog":
        return 200, catalog(), "application/json; charset=utf-8"
    if method == "GET" and path == "/ledger":
        return 200, ledger_rows(), "application/json; charset=utf-8"
    if method == "POST" and path == "/ledger/hash":
        return 200, hash_model(str((body or {}).get("key") or "")), "application/json; charset=utf-8"
    if method == "GET" and path == "/provenance":
        return 200, provenance(_query_int(query, "limit", 40)), "application/json; charset=utf-8"
    if method == "GET" and path == "/bible":
        return 200, bible(), "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/index":
        try:
            index = lore_index.build_index(repo_root())
        except lore_index.LoreIndexError as exc:
            raise JobError(f"lore index is not servable: {exc}", 500) from exc
        return 200, index, "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/concordance":
        from src.dashboard import lore_concordance
        term = (query.get("term") or [None])[0]
        try:
            report = lore_concordance.concordance(repo_root(), term)
        except (lore_index.LoreIndexError, OSError, UnicodeError) as exc:
            raise JobError(f"lore concordance is not servable: {exc}", 500) from exc
        return 200, report, "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/timeline":
        from src.dashboard import lore_timeline
        try:
            report = lore_timeline.build_timeline(repo_root())
        except (lore_index.LoreIndexError, OSError, UnicodeError) as exc:
            raise JobError(f"lore timeline not servable: {exc}", 500) from exc
        return 200, report, "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/docs-links":
        from src.dashboard import docs_links
        scope = (query.get("scope") or ["all"])[0]
        archive = (query.get("include_archive") or ["0"])[0]
        if scope not in docs_links.SCOPES:
            raise JobError("scope must be design, planning, or all", 400)
        if archive not in {"0", "1"}:
            raise JobError("include_archive must be 0 or 1", 400)
        try:
            report = docs_links.report(repo_root(), scope=scope, include_archive=archive == "1")
        except (OSError, ValueError) as exc:
            raise JobError(f"docs links report not servable: {exc}", 500) from exc
        return 200, report, "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/changes":
        since = (query.get("since") or [None])[0]
        try:
            feed = lore_changes.change_feed(repo_root(), since=since)
        except lore_changes.LoreChangesError as exc:
            raise JobError(f"lore changes not servable: {exc}", 400) from exc
        return 200, feed, "application/json; charset=utf-8"
    changes_diff = _CHANGES_DIFF.fullmatch(path)
    if changes_diff and method == "GET":  # Mistral Cross #316
        try:
            diff = lore_changes.commit_diff(repo_root(), changes_diff.group(1))
        except lore_changes.CommitNotFoundError as exc:
            raise JobError(str(exc), 404) from exc
        except lore_changes.LoreChangesError as exc:
            raise JobError(f"commit diff not servable: {exc}", 400) from exc
        return 200, diff, "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/decisions":  # Mistral Cross #321
        return 200, lore_decisions.decisions(repo_root()), "application/json; charset=utf-8"
    if method == "GET" and path == "/lore/open-questions":
        try:
            report = lore_open_questions.build_report(repo_root())
        except lore_open_questions.LoreQuestionsError as exc:
            raise JobError(f"lore open questions not servable: {exc}", 500) from exc
        if (query.get("format") or ["md"])[0] == "json":
            return 200, report, "application/json; charset=utf-8"
        return 200, lore_open_questions.summary_markdown(report), "text/markdown; charset=utf-8"
    portrait = _PORTRAIT.fullmatch(path)
    if portrait and method == "GET":
        size = (query.get("size") or ["full"])[0]
        if size not in ("full", "thumb"):
            raise JobError("size must be full or thumb", 400)
        safe = (query.get("safe") or ["0"])[0] in ("1", "true")
        try:
            data, ctype = lore_portraits.serve_portrait(
                repo_root(), portrait.group(1), size=size, safe=safe)
        except KeyError as exc:
            raise JobError(f"no portrait for {exc.args[0]!r}", 404) from exc
        except lore_index.LoreIndexError as exc:
            raise JobError(f"portrait not servable: {exc}", 500) from exc
        return 200, data, ctype
    if method == "GET" and path == "/training":
        return 200, training_plan(), "application/json; charset=utf-8"
    if method == "GET" and path == "/training/networks":
        return 200, network_plans(), "application/json; charset=utf-8"
    if method == "GET" and path == "/metrics":
        return 200, weekly_report(), "application/json; charset=utf-8"
    if method == "GET" and path == "/workflows/check":
        return 200, check_workflows(), "application/json; charset=utf-8"
    if method == "GET" and path == "/stats":
        return 200, current_report(), "application/json; charset=utf-8"
    if method == "POST" and path == "/stats/ingest":
        payload = body or {}
        if isinstance(payload.get("text"), str):
            return 200, ingest_text(payload["text"]), "application/json; charset=utf-8"
        if isinstance(payload.get("path"), str) and payload["path"].strip():
            return 200, ingest_path(payload["path"]), "application/json; charset=utf-8"
        raise JobError("ingest needs text or a path")
    if method == "GET" and path == "/economy":
        return 200, economy_summary(), "application/json; charset=utf-8"
    if method == "POST" and path == "/economy/entries":
        payload = body or {}
        return 201, add_entry(
            sku=str(payload.get("sku") or ""),
            kind=str(payload.get("kind") or ""),
            date=str(payload.get("date") or ""),
            units=payload.get("units"),
            price_cents=payload.get("price_cents"),
            note=str(payload.get("note") or ""),
        ), "application/json; charset=utf-8"
    if method == "GET" and path == "/studio/boards":
        return 200, {"boards": list_boards()}, "application/json; charset=utf-8"
    if method == "POST" and path == "/studio/boards":
        payload = body or {}
        return 201, create_board(
            asset_id=payload.get("asset_id"),
            brief=str(payload.get("brief") or ""),
            prompt=payload.get("prompt"),
            workflow=payload.get("workflow"),
            seed=payload.get("seed"),
        ), "application/json; charset=utf-8"
    board_match = _BOARD.fullmatch(path)
    if board_match and method == "POST":
        board_id, action = board_match.group(1), board_match.group(2)
        payload = body or {}
        if action == "variant":
            return 200, add_variant(board_id, payload.get("prompt")), "application/json; charset=utf-8"
        if action == "assist":
            return 200, assist_board(board_id), "application/json; charset=utf-8"
        return 200, accept_variant(board_id, str(payload.get("variant_id") or ""), queue=payload.get("queue") is True), "application/json; charset=utf-8"
    if method == "GET" and path == "/drafts":
        return 200, {"drafts": list_drafts()}, "application/json; charset=utf-8"
    if method == "POST" and path == "/drafts":
        payload = body or {}
        created = create_draft(
            title=str(payload.get("title") or ""),
            workflow=payload.get("workflow"),
            asset_id=str(payload.get("asset_id") or ""),
            prompt=payload.get("prompt"),
            seed=payload.get("seed"),
        )
        return 201, created, "application/json; charset=utf-8"
    match = _DRAFT.fullmatch(path)
    if match and method == "POST":
        draft_id, action = match.group(1), match.group(2)
        if action == "accept":
            return 200, accept_draft(draft_id), "application/json; charset=utf-8"
        payload = body or {}
        port = payload.get("port", 9933)
        if isinstance(port, bool) or not isinstance(port, int):
            raise JobError("port must be 9932 or 9933")
        prompt = payload.get("prompt")
        text = prompt if isinstance(prompt, str) and prompt.strip() else draft_text(draft_id)
        return 200, assist(text, port), "application/json; charset=utf-8"
    if method == "GET" and path == "/sets":
        return 200, {"sets": list_sets()}, "application/json; charset=utf-8"
    if method == "POST" and path == "/sets":
        return 201, create_set(str((body or {}).get("name") or "")), "application/json; charset=utf-8"
    if method == "GET" and path == "/browse":
        return 200, browse((query.get("path") or [""])[0] or ""), "application/json; charset=utf-8"
    # #202: dashboard Extract routes (must precede the set_match fall-through below).
    if method == "POST" and path == "/extract/probe":
        return 200, extract_dashboard.probe(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/extract/snapshot":
        return 200, extract_dashboard.snapshot(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/extract/export":
        return 200, extract_dashboard.export_range(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/extract/preview":
        return 200, extract_dashboard.preview_start(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/extract/still":
        return 200, extract_dashboard.still(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/extract/delete":
        return 200, extract_dashboard.delete(body or {}), "application/json; charset=utf-8"
    if method == "GET" and path == "/extract/outputs":
        return 200, extract_dashboard.outputs(query), "application/json; charset=utf-8"
    if method == "GET" and path == "/fs/roots":
        return 200, fsbrowse.roots(), "application/json; charset=utf-8"
    if method == "GET" and path == "/fs/list":
        return 200, fsbrowse.listing((query.get("path") or [""])[0], (query.get("kinds") or ["any"])[0],
                                     (query.get("hidden") or ["0"])[0] in {"1", "true"}), "application/json; charset=utf-8"
    if method == "GET" and path == "/stitch/workspace":
        return 200, stitch_ws.workspace((query.get("path") or [""])[0]), "application/json; charset=utf-8"
    if method == "POST" and path == "/stitch/adjustments":
        return 200, stitch_ws.write_adjustments(body or {}), "application/json; charset=utf-8"
    if method == "POST" and path == "/stitch/rerun":
        return 200, stitch_ws.rerun(body or {}), "application/json; charset=utf-8"
    preview_status = _EXTRACT_PREVIEW_STATUS.fullmatch(path)
    if method == "GET" and preview_status:
        return 200, extract_dashboard.preview_status(preview_status.group(1)), "application/json; charset=utf-8"
    extract_run = _EXTRACT_RUN.fullmatch(path)
    if method == "GET" and extract_run:
        return 200, extract_dashboard.run_frames(extract_run.group(1)), "application/json; charset=utf-8"
    set_match = _SET.fullmatch(path)
    if set_match is None:
        if method == "POST" and re.fullmatch(r"/jobs/[a-f0-9]{32}/rating", path):
            job_id = path.split("/")[2]
            payload = body or {}
            return 200, rate_job(job_id, overseer_rating=payload.get("overseer_rating"), note=str(payload.get("note") or "")), "application/json; charset=utf-8"
        return None
    set_id, action = set_match.group(1), set_match.group(2)
    if method == "GET" and action is None:
        return 200, get_set(set_id), "application/json; charset=utf-8"
    if method == "GET" and action == "image":
        name = (query.get("name") or [""])[0]
        bucket = (query.get("bucket") or [""])[0]
        return 200, image_bytes(set_id, name, bucket), "image/png"
    if method == "POST" and action == "image":
        return 200, add_image(set_id, raw, image_name), "application/json; charset=utf-8"
    payload = body or {}
    if method == "POST" and action == "move":
        return 200, move_image(set_id, str(payload.get("image") or ""), str(payload.get("to") or "")), "application/json; charset=utf-8"
    if method == "POST" and action == "caption":
        return 200, set_caption(set_id, str(payload.get("image") or ""), str(payload.get("text") or "")), "application/json; charset=utf-8"
    if method == "POST" and action == "tags":
        return 200, set_tags(set_id, str(payload.get("image") or ""), payload.get("tags")), "application/json; charset=utf-8"
    if method == "POST" and action == "rating":
        return 200, rate_image(set_id, str(payload.get("image") or ""), payload.get("overseer_rating")), "application/json; charset=utf-8"
    if method == "POST" and action == "edit":
        return 200, edit_image(
            set_id,
            str(payload.get("image") or ""),
            str(payload.get("bucket") or ""),
            x=payload.get("x"),
            y=payload.get("y"),
            w=payload.get("w"),
            h=payload.get("h"),
            rotate_degrees=payload.get("rotate"),
        ), "application/json; charset=utf-8"
    if method == "POST" and action == "undo":
        return 200, undo_image(set_id, str(payload.get("image") or ""), str(payload.get("bucket") or "")), "application/json; charset=utf-8"
    if method == "GET" and action == "warnings":
        return 200, warnings(set_id), "application/json; charset=utf-8"
    if method == "GET" and action == "diversity":
        return 200, diversity(set_id), "application/json; charset=utf-8"
    if method == "POST" and action == "promote":
        confirmed = payload.get("adult_confirmed") is True
        return 200, promote(set_id, adult_confirmed=confirmed), "application/json; charset=utf-8"
    return None


def query_map(raw_query: str) -> dict[str, list[str]]:
    return parse_qs(raw_query, keep_blank_values=False)
