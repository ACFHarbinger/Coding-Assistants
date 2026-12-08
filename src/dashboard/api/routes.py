"""Route patterns, query helpers, research and HPO routes, and auth claims.

Part of :mod:`src.dashboard.api` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import re

from src.artlab.jobs import JobError
from src.dashboard import bus as agent_bus
from src.dashboard.bench import api as bench_api
from src.dashboard.bench import review as bench_review
from src.dashboard.bridge import jobs as workbench_runs
from src.dashboard.bridge import viz as viz_data
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.cast import routes as cast_routes
from src.dashboard.playtests import routes as playtests
from src.dashboard.research import dataset_stats, gpu_usage, hpo_studies
from src.dashboard.research import journals as research_journals
from src.dashboard.research import runs as research_runs
from src.dashboard.research.runs import t1_batch

_SET = re.compile(r"^/sets/([a-z0-9][a-z0-9-]{0,48})(?:/(image|move|caption|tags|rating|edit|undo|warnings|diversity|promote))?$")
_BLIND = re.compile(r"^/blind/([a-z0-9][a-z0-9-]{0,48})/(pair|review|reveal)$")
_DRAFT = re.compile(r"^/drafts/([a-f0-9]{32})/(accept|assist)$")
_BOARD = re.compile(r"^/studio/boards/([a-f0-9]{32})/(variant|assist|accept)$")
# #202: dashboard Extract routes (control/src/dashboard/review/extract/).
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
# Review listing alias: GET /media/<worktree>?root=&dir= (same payload as /media/list).
_MEDIA_TREE = re.compile(r"^/media/([A-Za-z0-9][A-Za-z0-9._-]{0,79})$")
_MEDIA_RESERVED = frozenset({
    "list", "file", "info", "verdicts", "unreviewed", "verdict", "seen", "meta",
})


def media_worktree_path(path: str) -> str | None:
    """Worktree id when ``path`` is ``/media/<id>`` and ``id`` is not a reserved route."""
    match = _MEDIA_TREE.fullmatch(path)
    if not match:
        return None
    ident = match.group(1)
    if ident in _MEDIA_RESERVED:
        return None
    return ident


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
    if path == "/research/runs/t1-batch":
        return method in {"GET", "POST"}
    if path == "/research/runs/t1-batch/undo":
        return method == "POST"
    if path in {"/research/runs/jobs", "/research/runs/lineage", "/research/comfy/queue", "/research/gpu-lock"}:
        return method == "GET"
    if path == "/research/runs/sweep":
        return method == "POST"
    job = _R_JOB.fullmatch(path)
    if job:
        return method == ("POST" if job.group(2) else "GET")
    run = _R_RUN.fullmatch(path)
    if run and run.group(1) not in {"jobs", "lineage", "sweep", "t1-batch"}:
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
    if method == "GET" and path == "/research/runs/t1-batch":
        return 200, t1_batch.preview((query.get("shot") or [None])[0], (query.get("seed") or [None])[0]), json_type
    if method == "POST" and path == "/research/runs/t1-batch":
        return 200, t1_batch.apply(body or {}), json_type
    if method == "POST" and path == "/research/runs/t1-batch/undo":
        return 200, t1_batch.undo(body or {}), json_type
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
        if name == "t1-batch":
            return None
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
    if path.startswith("/cast/"):
        return cast_routes.claims(method, path)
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
    if method == "GET" and media_worktree_path(path):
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
    if path == "/blind4/sheet" and method == "POST":
        return True
    if path == "/blind4/image" and method == "GET":
        return True
    if path == "/blind4/pick" and method == "POST":
        return True
    if path in {"/blind4/next", "/blind4/progress"} and method == "GET":
        return True
    if path == "/blind4/queue" and method == "POST":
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
