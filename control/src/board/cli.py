"""CLI frontend for ``just board-*`` (``PYTHONPATH=control python3 -m src.board``)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .client import BoardClient, BoardConfig, BoardError
from .mirror import mirror_dashboard_tasks


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def _print_items_table(items: list[dict[str, Any]]) -> None:
    if not items:
        print("No matching board items.")
        return
    for item in items:
        num = f"#{item['issue_number']}" if item["issue_number"] is not None else "(draft)"
        status = item["status"] or "-"
        agent = item["agent"] or "-"
        lane = item["lane"] or "-"
        day = item["day"] or "-"
        title = item["title"] or ""
        print(f"{num:>5}  [{status:<18}]  {agent:<12}  {day:<3}  {lane:<26}  {title}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="board",
        description="GitHub Project #34 task board CLI and one-way dashboard-task mirror (#139).",
    )
    parser.add_argument("--owner", default=None, help="GitHub project owner (default ACFHarbinger)")
    parser.add_argument("--project", type=int, default=None, help="GitHub project number (default 34)")
    parser.add_argument("--repo", default=None, help="GitHub repo slug (default ACFHarbinger/Project-Rogue-Play)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List items on Project #34")
    p_list.add_argument("--status", default=None, help="Filter by Status (e.g. Ready, 'In progress')")
    p_list.add_argument("--ready", action="store_true", help="Shorthand for --status Ready")
    p_list.add_argument("--agent", default=None, help="Filter by Agent")
    p_list.add_argument("--lane", default=None, help="Filter by Lane substring")
    p_list.add_argument("--day", default=None, help="Filter by Day (e.g. D1)")
    p_list.add_argument("--limit", type=int, help="Max items to fetch (default: all)")

    p_claim = sub.add_parser("claim", help="Claim an issue (local flock + GitHub comment tie-break)")
    p_claim.add_argument("issue", type=int, help="GitHub issue number")
    p_claim.add_argument("--agent", required=True, help="Agent name (e.g. 'Gemini 1', claude, kimi)")
    p_claim.add_argument("--now", dest="now_text", default=None, help="Optional initial Now summary")
    p_claim.add_argument("--next", dest="next_action", default=None, help="Optional Next action")
    p_claim.add_argument("--force", action="store_true", help="Override existing claim check")

    p_start = sub.add_parser("start", help="Move an issue to In progress with a Now message")
    p_start.add_argument("issue", type=int, help="GitHub issue number")
    p_start.add_argument("--now", dest="now_text", required=True, help="Current work summary")
    p_start.add_argument("--agent", default=None, help="Optional Agent update")
    p_start.add_argument("--next", dest="next_action", default=None, help="Optional Next action")

    p_beat = sub.add_parser("beat", help="Refresh the Heartbeat timestamp on an issue")
    p_beat.add_argument("issue", type=int, help="GitHub issue number")
    p_beat.add_argument("--now", dest="now_text", default=None, help="Optional updated Now summary")
    p_beat.add_argument("--next", dest="next_action", default=None, help="Optional updated Next action")

    p_block = sub.add_parser("block", help="Mark an issue Blocked or Needs ACFHarbinger")
    p_block.add_argument("issue", type=int, help="GitHub issue number")
    p_block.add_argument("--on", required=True, help="Who/what blocks it ('afonso' -> Needs ACFHarbinger)")
    p_block.add_argument("--note", default="", help="Optional blocker context")
    p_block.add_argument("--comment", action="store_true", help="Also post blocker note as issue comment")

    p_done = sub.add_parser("done", help="Hand an issue off to Review (never Done)")
    p_done.add_argument("issue", type=int, help="GitHub issue number")
    p_done.add_argument("--note", default="", help="Commit/branch review summary")
    p_done.add_argument("--next", dest="next_action", default="Overseer review", help="Next action text")
    p_done.add_argument("--comment", action="store_true", help="Also post review handoff comment")

    p_stale = sub.add_parser("stale", help="Report stale In progress items (read-only; never auto-releases)")
    p_stale.add_argument("--hours", type=float, default=2.0, help="Stale threshold in hours (default 2.0)")
    p_stale.add_argument("--include-claimed", action="store_true", help="Also check Claimed items")

    p_mirror = sub.add_parser("mirror", help="Mirror $ROGUE_PLAY_DATA/dashboard/tasks.json one-way to Project #34")
    p_mirror.add_argument("--tasks-file", type=Path, default=None, help="Override tasks.json path")
    p_mirror.add_argument("--dry-run", action="store_true", help="Report planned changes without writing")

    return parser


def main(argv: list[str] | None = None, *, client: BoardClient | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    board = client
    if board is None:
        cfg = BoardConfig.from_env(owner=args.owner, project_number=args.project, repo=args.repo)
        board = BoardClient(cfg)

    try:
        if args.command == "list":
            status = "Ready" if args.ready and not args.status else args.status
            items = board.list_items(
                status=status,
                agent=args.agent,
                lane=args.lane,
                day=args.day,
                limit=args.limit,
            )
            if args.as_json:
                _print_json(items)
            else:
                _print_items_table(items)
            return 0

        if args.command == "claim":
            res = board.claim_issue(
                args.issue,
                args.agent,
                now_text=args.now_text,
                next_action=args.next_action,
                force=args.force,
            )
            if args.as_json:
                _print_json(res)
            else:
                print(f"Claimed #{res['issue_number']} for {res['agent']} (heartbeat {res['heartbeat']})")
            return 0

        if args.command == "start":
            res = board.start_issue(
                args.issue,
                now_text=args.now_text,
                agent=args.agent,
                next_action=args.next_action,
            )
            if args.as_json:
                _print_json(res)
            else:
                print(f"Started #{res['issue_number']} -> {res['status']} ({res['heartbeat']})")
            return 0

        if args.command == "beat":
            res = board.heartbeat_issue(args.issue, now_text=args.now_text, next_action=args.next_action)
            if args.as_json:
                _print_json(res)
            else:
                print(f"Heartbeat #{res['issue_number']} -> {res['heartbeat']}")
            return 0

        if args.command == "block":
            res = board.block_issue(args.issue, on=args.on, note=args.note, comment=args.comment)
            if args.as_json:
                _print_json(res)
            else:
                print(f"Blocked #{res['issue_number']} -> {res['status']} ({res['next_action']})")
            return 0

        if args.command == "done":
            res = board.done_issue(
                args.issue,
                note=args.note,
                next_action=args.next_action,
                comment=args.comment,
            )
            if args.as_json:
                _print_json(res)
            else:
                print(f"Handed off #{res['issue_number']} -> {res['status']} ({res['next_action']})")
            return 0

        if args.command == "stale":
            stale = board.find_stale(hours=args.hours, include_claimed=args.include_claimed)
            if args.as_json:
                _print_json(stale)
            else:
                if not stale:
                    print(f"No stale items older than {args.hours:g}h.")
                else:
                    for row in stale:
                        num = f"#{row['issue_number']}" if row["issue_number"] is not None else "(draft)"
                        age = "missing" if row["age_hours"] is None else f"{row['age_hours']:.2f}h"
                        print(f"{num:>5}  {row['agent'] or '-':<12}  age={age:<8}  {row['title']}")
            return 0

        if args.command == "mirror":
            summary = mirror_dashboard_tasks(board, tasks_path=args.tasks_file, dry_run=args.dry_run)
            if args.as_json:
                _print_json(summary.to_dict())
            else:
                tag = "[dry-run] " if summary.dry_run else ""
                print(
                    f"{tag}Dashboard mirror ({summary.total_tasks} tasks): "
                    f"created={len(summary.created)} updated={len(summary.updated)} skipped={len(summary.skipped)}"
                )
            return 0

    except BoardError as exc:
        print(f"board error: {exc}", file=sys.stderr)
        return 1

    return 2
