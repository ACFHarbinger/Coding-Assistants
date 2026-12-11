"""One-time idempotent importer of open claims and questions from ``AGENT_BUS.md`` into ``events.jsonl``."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import bus_log
import bus_parse

_QUESTION_RE = re.compile(r"\bQUESTION\b")


def _import_id(prefix: str, line: int, header: str) -> str:
    digest = hashlib.sha256(f"{prefix}:{line}:{header}".encode()).hexdigest()[:12]
    return f"ev-imp-{digest}"


def extract_open_items(md_path: Path) -> list[dict[str, Any]]:
    """Extract open claims and QUESTION posts from a Markdown bus file without mutating it."""
    text = Path(md_path).read_text(encoding="utf-8")
    posts = bus_parse.parse_posts(text)
    analysis = bus_parse.analyze(posts, datetime.now())
    open_claim_lines = {c["line"] for c in analysis["open_claims"]}

    imported: list[dict[str, Any]] = []
    for post in posts:
        body = "\n".join(post.body).strip()
        ts = post.ts.replace(tzinfo=bus_log.UTC) if post.ts else bus_log.utc_now()
        if post.line in open_claim_lines:
            refs: dict[str, Any] = {}
            if post.slots:
                refs["gpu_slot"] = list(post.slots)
            imported.append(
                bus_log.make_event(
                    sender=post.agent_key,
                    ev_type="claim",
                    title=post.title,
                    refs=refs,
                    body=body or post.title,
                    event_id=_import_id("claim", post.line, post.header),
                    now=ts,
                )
            )
        elif _QUESTION_RE.search(post.header):
            imported.append(
                bus_log.make_event(
                    sender=post.agent_key,
                    ev_type="question",
                    to=["overseer"],
                    title=post.title,
                    body=body or post.title,
                    event_id=_import_id("question", post.line, post.header),
                    now=ts,
                )
            )
    return imported


def import_markdown_bus(
    md_path: Path,
    log_path: Path,
    *,
    dry_run: bool = False,
    only_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Import open claims and questions from ``md_path`` into ``log_path`` (skips already-imported ids)."""
    candidates = extract_open_items(md_path)
    if only_ids is not None:
        unknown = only_ids - {ev["id"] for ev in candidates}
        if unknown:
            raise bus_log.BusLogError("unknown import candidate IDs: " + ", ".join(sorted(unknown)))
        candidates = [ev for ev in candidates if ev["id"] in only_ids]
    existing_ids: set[str] = set()
    if Path(log_path).is_file():
        existing_ids = {str(ev["id"]) for ev in bus_log.read_events(log_path)}

    added = 0
    skipped = 0
    conflicts: list[str] = []
    for ev in candidates:
        if ev["id"] in existing_ids:
            skipped += 1
            continue
        if dry_run:
            added += 1
            continue
        try:
            bus_log.append_event(log_path, ev)
            added += 1
        except bus_log.ClaimConflictError as exc:
            conflicts.append(f"{ev['id']}: {exc}")
    return {
        "candidates": len(candidates),
        "added": added,
        "skipped": skipped,
        "conflicts": conflicts,
        "dry_run": dry_run,
        **({"review": [
            {"id": ev["id"], "type": ev["type"], "from": ev["from"], "title": ev["title"]}
            for ev in candidates
        ]} if dry_run else {}),
    }
