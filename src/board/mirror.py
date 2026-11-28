"""One-way idempotent mirror from ``$ROGUE_PLAY_DATA/dashboard/tasks.json`` to Project #34 (#139).

Guarantees:
- Strictly one-way: ``tasks.json`` is opened read-only and never modified.
- Idempotent: existing items are matched by Project #34's ``Dashboard task`` field
  (UUID) or by an issue body marker ``<!-- dashboard-task:<uuid> -->`` (legacy ``desk-task`` still matched). Re-running
  with unchanged tasks performs zero writes.
- Status mapping:
    pending     -> Needs ACFHarbinger (issue open)
    in_progress -> In progress        (issue open)
    done        -> Done               (issue closed)
    rejected    -> Ready              (issue open; latest rejection note echoed)
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path
from typing import Any

from .client import (
    FIELD_DASHBOARD_TASK,
    FIELD_HEARTBEAT,
    FIELD_NEXT_ACTION,
    FIELD_NOW,
    FIELD_STATUS,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_NEEDS_OWNER,
    STATUS_READY,
    BoardClient,
    BoardError,
    format_utc,
    utc_now,
)

MARKER_PREFIX = "<!-- dashboard-task:"
MARKER_RE = re.compile(r"<!--\s*(?:dashboard|desk)-task:([A-Za-z0-9._-]+)\s*-->")

DASHBOARD_TO_BOARD_STATUS: dict[str, str] = {
    "pending": STATUS_NEEDS_OWNER,
    "in_progress": STATUS_IN_PROGRESS,
    "done": STATUS_DONE,
    "rejected": STATUS_READY,
}


@dataclasses.dataclass
class MirrorSummary:
    dry_run: bool
    source_path: str
    total_tasks: int = 0
    created: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    updated: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    skipped: list[dict[str, Any]] = dataclasses.field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "source_path": self.source_path,
            "total_tasks": self.total_tasks,
            "created": list(self.created),
            "updated": list(self.updated),
            "skipped": list(self.skipped),
        }


def _task_marker(task_id: str) -> str:
    return f"<!-- dashboard-task:{task_id} -->"


def _latest_rejection_note(task: dict[str, Any]) -> str:
    history = task.get("history")
    if not isinstance(history, list):
        return ""
    for row in reversed(history):
        if isinstance(row, dict) and str(row.get("status") or "") == "rejected":
            note = str(row.get("note") or "").strip()
            if note:
                return note
    return ""


def _desired_next_action(task: dict[str, Any]) -> str:
    status = str(task.get("status") or "pending").strip().lower()
    where = str(task.get("where") or "").strip()
    if status == "rejected":
        note = _latest_rejection_note(task)
        return f"Address overseer rejection: {note}" if note else "Address overseer rejection"
    if status == "done":
        return "Completed in art dashboard"
    if status == "in_progress":
        return f"In review at {where}" if where else "In review in art dashboard"
    return f"Overseer review in {where}" if where else "Overseer review in art dashboard"


def _desired_now(task: dict[str, Any]) -> str:
    created_by = str(task.get("created_by") or "agent").strip()
    status = str(task.get("status") or "pending").strip().lower()
    return f"Dashboard task ({status}) by {created_by}"


def _format_issue_body(task: dict[str, Any]) -> str:
    task_id = str(task.get("id") or "")
    lines = [
        _task_marker(task_id),
        "",
        f"**Art Dashboard Task:** `{task_id}`",
        f"**Created by:** {task.get('created_by') or 'unknown'}",
    ]
    where = str(task.get("where") or "").strip()
    if where:
        lines.append(f"**Where:** {where}")
    link = str(task.get("link") or "").strip()
    if link:
        lines.append(f"**Dashboard link:** `{link}`")
    desc = str(task.get("description") or "").strip()
    if desc:
        lines.extend(["", desc])
    items = task.get("items")
    if isinstance(items, list) and items:
        lines.extend(["", "### Items"])
        for entry in items:
            if isinstance(entry, dict):
                wt = entry.get("worktree", "")
                root = entry.get("root", "")
                path = entry.get("path", "")
                lines.append(f"- `{wt}:{root}:{path}`")
            else:
                lines.append(f"- `{entry}`")
    lines.extend(["", "_Mirrored one-way from `$ROGUE_PLAY_DATA/dashboard/tasks.json` by `just board-mirror`._"])
    return "\n".join(lines)


def _load_dashboard_tasks(tasks_path: Path) -> list[dict[str, Any]]:
    if not tasks_path.is_file():
        return []
    try:
        raw = json.loads(tasks_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BoardError(f"failed reading {tasks_path}: {exc}") from exc
    if isinstance(raw, list):
        return [row for row in raw if isinstance(row, dict) and row.get("id")]
    if isinstance(raw, dict) and isinstance(raw.get("tasks"), list):
        return [row for row in raw["tasks"] if isinstance(row, dict) and row.get("id")]
    raise BoardError(f"unexpected tasks.json structure in {tasks_path}")


def _list_repo_dashboard_issues(client: BoardClient) -> dict[str, dict[str, Any]]:
    """Index existing GitHub issues containing ``<!-- dashboard-task:<uuid> -->`` (legacy ``desk-task`` still matched)."""
    raw = client._run_gh_json(
        [
            "issue",
            "list",
            "--repo",
            client.config.repo,
            "--state",
            "all",
            "--limit",
            "200",
            "--json",
            "number,state,title,body,url",
        ]
    )
    if not isinstance(raw, list):
        return {}
    by_task_id: dict[str, dict[str, Any]] = {}
    for row in raw:
        if not isinstance(row, dict):
            continue
        body = str(row.get("body") or "")
        match = MARKER_RE.search(body)
        if match:
            by_task_id[match.group(1)] = row
    return by_task_id


def _parse_issue_number_from_url(url: str) -> int:
    match = re.search(r"/issues/(\d+)\s*$", url.strip())
    if not match:
        raise BoardError(f"could not parse issue number from gh output: {url!r}")
    return int(match.group(1))


def mirror_dashboard_tasks(
    client: BoardClient,
    *,
    tasks_path: Path | None = None,
    dry_run: bool = False,
) -> MirrorSummary:
    """Mirror dashboard tasks one-way into Project #34."""
    resolved_path = tasks_path or (client.config.dashboard_dir / "tasks.json")
    tasks = _load_dashboard_tasks(resolved_path)
    summary = MirrorSummary(
        dry_run=dry_run,
        source_path=str(resolved_path),
        total_tasks=len(tasks),
    )
    if not tasks:
        return summary

    board_items = client.list_items()
    by_dashboard_id: dict[str, dict[str, Any]] = {}
    by_issue_num: dict[int, dict[str, Any]] = {}
    for item in board_items:
        dashboard_id = item["dashboard_task"].strip()
        if dashboard_id:
            by_dashboard_id[dashboard_id] = item
        if item["issue_number"] is not None:
            by_issue_num[item["issue_number"]] = item

    repo_issues = _list_repo_dashboard_issues(client)
    stamp = format_utc(utc_now(client._now_fn))

    for task in tasks:
        task_id = str(task["id"]).strip()
        dashboard_status = str(task.get("status") or "pending").strip().lower()
        target_status = DASHBOARD_TO_BOARD_STATUS.get(dashboard_status, STATUS_NEEDS_OWNER)
        desired_state = "CLOSED" if dashboard_status == "done" else "OPEN"
        desired_next = _desired_next_action(task)
        desired_now = _desired_now(task)
        title = f"[Dashboard] {str(task.get('title') or task_id).strip()}"

        existing_item = by_dashboard_id.get(task_id)
        existing_issue = repo_issues.get(task_id)
        if existing_item is None and existing_issue is not None:
            existing_item = by_issue_num.get(int(existing_issue["number"]))

        if existing_item is None and existing_issue is None:
            record = {
                "task_id": task_id,
                "title": title,
                "status": target_status,
                "issue_state": desired_state,
            }
            if dry_run:
                summary.created.append(record)
                continue
            issue_url = client._run_gh(
                [
                    "issue",
                    "create",
                    "--repo",
                    client.config.repo,
                    "--title",
                    title,
                    "--body",
                    _format_issue_body(task),
                ]
            ).strip()
            issue_num = _parse_issue_number_from_url(issue_url)
            item = client.ensure_issue_on_board(issue_num)
            client.update_item_fields(
                item["item_id"],
                {
                    FIELD_STATUS: target_status,
                    FIELD_DASHBOARD_TASK: task_id,
                    FIELD_NEXT_ACTION: desired_next,
                    FIELD_NOW: desired_now,
                    FIELD_HEARTBEAT: stamp,
                },
            )
            if desired_state == "CLOSED":
                client._run_gh(["issue", "close", str(issue_num), "--repo", client.config.repo])
            record["issue_number"] = issue_num
            record["item_id"] = item["item_id"]
            summary.created.append(record)
            continue

        # Existing issue (and maybe already on board).
        issue_num = (
            existing_item["issue_number"]
            if existing_item is not None and existing_item["issue_number"] is not None
            else int(existing_issue["number"])  # type: ignore[index]
        )
        cur_issue_state = str((existing_issue or {}).get("state") or "").upper()

        field_diff: dict[str, str | float | int] = {}
        if existing_item is None:
            field_diff = {
                FIELD_STATUS: target_status,
                FIELD_DASHBOARD_TASK: task_id,
                FIELD_NEXT_ACTION: desired_next,
                FIELD_NOW: desired_now,
            }
        else:
            if existing_item["status"].strip().lower() != target_status.lower():
                field_diff[FIELD_STATUS] = target_status
            if existing_item["dashboard_task"].strip() != task_id:
                field_diff[FIELD_DASHBOARD_TASK] = task_id
            if existing_item["next_action"].strip() != desired_next:
                field_diff[FIELD_NEXT_ACTION] = desired_next
            if existing_item["now"].strip() != desired_now:
                field_diff[FIELD_NOW] = desired_now

        need_close = desired_state == "CLOSED" and cur_issue_state not in ("", "CLOSED")
        need_reopen = desired_state == "OPEN" and cur_issue_state == "CLOSED"

        if not field_diff and not need_close and not need_reopen:
            summary.skipped.append({"task_id": task_id, "issue_number": issue_num, "status": target_status})
            continue

        record = {
            "task_id": task_id,
            "issue_number": issue_num,
            "changes": sorted(field_diff.keys()),
            "issue_action": "close" if need_close else ("reopen" if need_reopen else "none"),
        }
        if dry_run:
            summary.updated.append(record)
            continue

        item = existing_item or client.ensure_issue_on_board(issue_num)
        if field_diff:
            field_diff[FIELD_HEARTBEAT] = stamp
            client.update_item_fields(item["item_id"], field_diff)
        if need_close:
            client._run_gh(["issue", "close", str(issue_num), "--repo", client.config.repo])
        elif need_reopen:
            client._run_gh(["issue", "reopen", str(issue_num), "--repo", client.config.repo])
            rej_note = _latest_rejection_note(task)
            if dashboard_status == "rejected" and rej_note:
                client._post_issue_comment(issue_num, f"Dashboard task rejected by overseer: {rej_note}")
        summary.updated.append(record)

    return summary
