"""Lore routes: the design-doc reports and the character portraits."""

from __future__ import annotations

from common.paths import repo_root

from src.dashboard.lore import changes as lore_changes
from src.dashboard.lore import decisions as lore_decisions
from src.dashboard.lore import index as lore_index
from src.dashboard.lore import open_questions as lore_open_questions
from src.dashboard.lore import portraits as lore_portraits
from src.shared.errors import JobError
from src.shared.request import Request


def index(r: Request):
    try:
        return lore_index.build_index(repo_root())
    except lore_index.LoreIndexError as exc:
        raise JobError(f"lore index is not servable: {exc}", 500) from exc


def concordance(r: Request):
    from src.dashboard.lore import concordance as lore_concordance

    term = r.q("term", None)
    try:
        return lore_concordance.concordance(repo_root(), term)
    except (lore_index.LoreIndexError, OSError, UnicodeError) as exc:
        raise JobError(f"lore concordance is not servable: {exc}", 500) from exc


def timeline(r: Request):
    from src.dashboard.lore import timeline as lore_timeline

    try:
        return lore_timeline.build_timeline(repo_root())
    except (lore_index.LoreIndexError, OSError, UnicodeError) as exc:
        raise JobError(f"lore timeline not servable: {exc}", 500) from exc


def docs_links(r: Request):
    from src.dashboard.files import docs_links as report_module

    scope = r.q("scope", "all")
    archive = r.q("include_archive", "0")
    if scope not in report_module.SCOPES:
        raise JobError("scope must be design, planning, or all", 400)
    if archive not in {"0", "1"}:
        raise JobError("include_archive must be 0 or 1", 400)
    try:
        return report_module.report(repo_root(), scope=scope, include_archive=archive == "1")
    except (OSError, ValueError) as exc:
        raise JobError(f"docs links report not servable: {exc}", 500) from exc


def changes(r: Request):
    since = r.q("since", None)
    try:
        return lore_changes.change_feed(repo_root(), since=since)
    except lore_changes.LoreChangesError as exc:
        raise JobError(f"lore changes not servable: {exc}", 400) from exc


def changes_diff(r: Request):  # Mistral Cross #316
    try:
        return lore_changes.commit_diff(repo_root(), r.args[0])
    except lore_changes.CommitNotFoundError as exc:
        raise JobError(str(exc), 404) from exc
    except lore_changes.LoreChangesError as exc:
        raise JobError(f"commit diff not servable: {exc}", 400) from exc


def decisions(r: Request):  # Mistral Cross #321
    return lore_decisions.decisions(repo_root())


def open_questions(r: Request):
    """Markdown by default, the report itself with ``format=json``."""
    try:
        report = lore_open_questions.build_report(repo_root())
    except lore_open_questions.LoreQuestionsError as exc:
        raise JobError(f"lore open questions not servable: {exc}", 500) from exc
    if r.q("format", "md") == "json":
        return report, "application/json; charset=utf-8"
    return lore_open_questions.summary_markdown(report), "text/markdown; charset=utf-8"


def portrait(r: Request):
    size = r.q("size", "full")
    if size not in ("full", "thumb"):
        raise JobError("size must be full or thumb", 400)
    safe = r.q("safe", "0") in ("1", "true")
    try:
        data, ctype = lore_portraits.serve_portrait(repo_root(), r.args[0], size=size, safe=safe)
    except KeyError as exc:
        raise JobError(f"no portrait for {exc.args[0]!r}", 404) from exc
    except lore_index.LoreIndexError as exc:
        raise JobError(f"portrait not servable: {exc}", 500) from exc
    return data, ctype
