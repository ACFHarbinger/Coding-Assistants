"""Overseer routes: tasks, telemetry ingest, the economy ledger and the file pickers."""

from __future__ import annotations

from src.artlab.jobs import rate_job
from src.dashboard.files import fsbrowse, worktrees
from src.dashboard.files.browse import browse
from src.dashboard.overseer import tasks
from src.dashboard.overseer.economy import add_entry
from src.dashboard.overseer.stats import ingest_path, ingest_text
from src.dashboard.review.provenance_view import provenance
from src.shared.errors import JobError
from src.shared.request import Request


def set_worktree(r: Request):
    payload = r.body
    return worktrees.set_state(payload.get("read"), payload.get("write"))


def list_tasks(r: Request):
    status = r.q("status") or None
    open_only = r.q("open") in {"1", "true", "yes"}
    return tasks.list_tasks(status, open_only=open_only)


def create_task(r: Request):
    payload = r.body
    return tasks.create(
        str(payload.get("title") or ""),
        str(payload.get("description") or ""),
        where=str(payload.get("where") or ""),
        link=str(payload.get("link") or ""),
        created_by=str(payload.get("created_by") or payload.get("by") or ""),
        items=payload.get("items"),
        markdown=payload.get("markdown"),
    )


def save_answers(r: Request):
    payload = r.body
    return tasks.save_answers(
        r.args[0], payload.get("answers") or {}, submit=payload.get("submit") is True)


def update_task(r: Request):
    payload = r.body
    read = payload.get("read")
    read_flag = True if read is True else False if read is False else None
    status = payload.get("status")
    return tasks.update(
        r.args[0],
        status=str(status) if status else None,
        note=str(payload.get("note") or ""),
        read=read_flag,
    )


def provenance_rows(r: Request):
    raw = r.q("limit", None)
    if raw is None or raw == "":
        return provenance(40)
    try:
        limit = int(raw)
    except ValueError as exc:
        raise JobError("limit must be an integer") from exc
    return provenance(limit)


def ingest(r: Request):
    payload = r.body
    if isinstance(payload.get("text"), str):
        return ingest_text(payload["text"])
    if isinstance(payload.get("path"), str) and payload["path"].strip():
        return ingest_path(payload["path"])
    raise JobError("ingest needs text or a path")


def add_economy_entry(r: Request):
    payload = r.body
    return add_entry(
        sku=str(payload.get("sku") or ""),
        kind=str(payload.get("kind") or ""),
        date=str(payload.get("date") or ""),
        units=payload.get("units"),
        price_cents=payload.get("price_cents"),
        note=str(payload.get("note") or ""),
    )


def browse_path(r: Request):
    return browse(r.q("path") or "")


def fs_list(r: Request):
    return fsbrowse.listing(r.q("path"), r.q("kinds", "any"), r.q("hidden", "0") in {"1", "true"})


def rate_art_job(r: Request):
    payload = r.body
    return rate_job(r.args[0], overseer_rating=payload.get("overseer_rating"),
                    note=str(payload.get("note") or ""))
