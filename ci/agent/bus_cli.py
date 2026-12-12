#!/usr/bin/env python3
"""CLI for the structured JSONL agent bus (``.agent/bus/events.jsonl``). Stdlib only.

    just bus::post    --from claude --type result --task T-0412 --title "..." --body "..."
    just bus::claim   --from gemini-1 --task T-0412 --file ci/agent/bus_log.py --title "..."
    just bus::release --from gemini-1 --reply-to ev-xxxx --body "done"
    just bus::ask     --from claude --to overseer --title "..." --option "a:Option A" --option "b:Option B"
    just bus::answer  --from overseer --reply-to ev-xxxx --body "a"
    just bus::open    [--json] [--limit 20]
    just bus::archive [--keep-month YYYY-MM]
    just bus::import-md [--dry-run | --only-id ID]

Exit codes: 0 ok, 1 operational/validation error, 3 claim conflict (file or GPU slot held).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus_import
import bus_log
import bus_parse


def _read_body(args: argparse.Namespace) -> str:
    body = getattr(args, "body", None) or ""
    body_file = getattr(args, "body_file", None)
    if body and body_file:
        raise bus_log.BusLogError("pass --body or --body-file, not both")
    if body_file:
        return sys.stdin.read() if body_file == "-" else Path(body_file).read_text(encoding="utf-8")
    return body


def _refs_from_args(args: argparse.Namespace) -> dict[str, Any]:
    refs: dict[str, Any] = {}
    for key in ("branch", "commit", "worktree"):
        val = getattr(args, key, None)
        if val:
            refs[key] = val
    files = list(getattr(args, "file", None) or [])
    if files:
        refs["files"] = files
    slots = list(getattr(args, "gpu_slot", None) or [])
    if slots:
        refs["gpu_slot"] = slots
    issue = getattr(args, "issue", None)
    if issue is not None:
        refs["issue"] = issue
    return refs


def _add_common_event_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--log", type=Path, default=None, help="override events.jsonl path")
    p.add_argument("--from", dest="sender", required=True, help="agent handle (e.g. gemini-1, claude, overseer)")
    p.add_argument("--to", action="append", default=[], help="recipient handle (repeatable)")
    p.add_argument("--title", default=None, help="short summary title")
    p.add_argument("--task", default=None, help="task id (e.g. T-0412)")
    p.add_argument("--status", choices=list(bus_log.TASK_STATUSES), default=None)
    p.add_argument("--reply-to", default=None, help="event id this replies to")
    p.add_argument("--branch", default=None)
    p.add_argument("--commit", default=None)
    p.add_argument("--worktree", default=None)
    p.add_argument("--file", action="append", default=[], help="file path or glob ref (repeatable)")
    p.add_argument("--gpu-slot", type=int, action="append", default=[], help="GPU slot id (repeatable)")
    p.add_argument("--issue", default=None)
    p.add_argument("--body", default="", help="Markdown body text")
    p.add_argument("--body-file", default=None, help="read Markdown body from file ('-' for stdin)")
    p.add_argument("--json", action="store_true", dest="as_json")


def _emit_created(ev: dict[str, Any], *, as_json: bool) -> int:
    if as_json:
        print(json.dumps(ev, indent=2, ensure_ascii=False))
    else:
        print(f"{ev['id']} {ev['ts']} {ev['from']} {ev['type']} {ev.get('title') or ev.get('task') or ''}".strip())
    return 0


def cmd_post(args: argparse.Namespace) -> int:
    log_path = bus_log.resolve_bus_log_path(args.log)
    ev = bus_log.make_event(
        sender=args.sender,
        ev_type=args.ev_type,
        title=args.title,
        to=args.to or None,
        task=args.task,
        refs=_refs_from_args(args),
        status=args.status,
        options=getattr(args, "option", None) or None,
        reply_to=args.reply_to,
        body=_read_body(args),
    )
    saved = bus_log.append_event(log_path, ev)
    return _emit_created(saved, as_json=args.as_json)


def render_open(state: dict[str, Any], *, limit: int = 20) -> str:
    lines: list[str] = [f"{state['bus_path_name']}: {state['posts']} events (now {state['now']} UTC)", ""]

    lines.append("== Board ==")
    active_tasks = [t for t in state["board"] if t["status"] != "done"]
    if not active_tasks:
        lines.append("  (no open tasks)")
    else:
        for t in active_tasks:
            who = t.get("assignee") or t.get("from") or "-"
            lines.append(f"  [{t['status']:<11}] {t['task']} ({who}): {t['title']}")

    lines.extend(["", "== Waiting on Cross =="])
    waiting = [q for q in state["questions"] if not q["answered"]]
    if not waiting:
        lines.append("  (none)")
    else:
        for q in waiting:
            opts = " | ".join(f"{o['key']}: {o['label']}" for o in q["options"])
            opt_str = f"  options: {opts}" if opts else ""
            lines.append(f"  {q['id']} ({q['from']}): {q['title']}{opt_str}")

    lines.extend(["", "== GPU Slots =="])
    for slot in state["gpu_slots"]:
        if slot["state"] == "free":
            lines.append(f"  slot {slot['slot']}: free")
        else:
            flag = " STALE" if slot["stale"] else ""
            lines.append(
                f"  slot {slot['slot']}: held by {slot['holder']} since {slot['since']}{flag} — {slot['title']}"
            )

    lines.extend(["", f"== Open Claims ({len(state['open_claims'])}, stale {len(state['stale'])}) =="])
    if not state["open_claims"]:
        lines.append("  (none)")
    else:
        for c in state["open_claims"]:
            flag = "STALE " if c["stale"] else ""
            files = f" files={','.join(c['files'])}" if c.get("files") else ""
            lines.append(f"  {flag}{c['id']} {c['ts']} {c['agent_label']}: {c['title']}{files}")

    lines.extend(["", f"== Recent Feed (last {min(limit, len(state['events']))}) =="])
    for ev in state["events"][-limit:]:
        task_tag = f" [{ev['task']}]" if ev.get("task") else ""
        lines.append(f"  {ev['id']} {ev['when']} {ev['from']} {ev['kind']}{task_tag}: {ev['title']}")

    return "\n".join(lines)


def cmd_open(args: argparse.Namespace) -> int:
    log_path = bus_log.resolve_bus_log_path(args.log)
    if not log_path.is_file():
        state = bus_log.project_state([], stale_after=timedelta(hours=args.stale_hours), bus_path_name=log_path.name)
    else:
        state = bus_log.analyze_log_file(log_path, stale_after=timedelta(hours=args.stale_hours))
    if args.as_json:
        print(json.dumps(state, indent=2, ensure_ascii=False))
    else:
        print(render_open(state, limit=args.limit))
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    log_path = bus_log.resolve_bus_log_path(args.log)
    summary = bus_log.archive_old_months(log_path, keep_month=args.keep_month)
    print(json.dumps(summary, indent=2))
    return 0


def cmd_import_md(args: argparse.Namespace) -> int:
    if not args.dry_run and not args.only_id:
        print(
            "refusing an unfiltered write; pass --dry-run or one or more --only-id",
            file=sys.stderr,
        )
        return 1
    md_path = bus_parse.resolve_bus_path(args.md)
    log_path = bus_log.resolve_bus_log_path(args.log)
    summary = bus_import.import_markdown_bus(
        md_path, log_path, dry_run=args.dry_run,
        only_ids=set(args.only_id) if args.only_id else None,
    )
    print(json.dumps(summary, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bus", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_post = sub.add_parser("post", help="append a general structured bus event")
    _add_common_event_args(p_post)
    p_post.add_argument("--type", dest="ev_type", choices=list(bus_log.EVENT_TYPES), required=True)
    p_post.add_argument("--option", action="append", default=[], help="option 'key:label' (repeatable)")

    p_claim = sub.add_parser("claim", help="claim files and/or GPU slots (refuses conflicts)")
    _add_common_event_args(p_claim)
    p_claim.set_defaults(ev_type="claim")

    p_release = sub.add_parser("release", help="release a claim by --reply-to, --gpu-slot, --file, or --task")
    _add_common_event_args(p_release)
    p_release.set_defaults(ev_type="release")

    p_ask = sub.add_parser("ask", help="post a question with optional choice buttons")
    _add_common_event_args(p_ask)
    p_ask.add_argument("--option", action="append", default=[], help="choice 'key:label' (repeatable)")
    p_ask.set_defaults(ev_type="question")

    p_answer = sub.add_parser("answer", help="answer a question event")
    _add_common_event_args(p_answer)
    p_answer.set_defaults(ev_type="answer")

    p_open = sub.add_parser("open", help="plain-text or JSON view of board, questions, claims, GPU, and feed")
    p_open.add_argument("--log", type=Path, default=None)
    p_open.add_argument("--limit", type=int, default=20)
    p_open.add_argument("--stale-hours", type=float, default=2.0)
    p_open.add_argument("--json", action="store_true", dest="as_json")

    p_arch = sub.add_parser("archive", help="gzip closed events from months older than current (or --keep-month)")
    p_arch.add_argument("--log", type=Path, default=None)
    p_arch.add_argument("--keep-month", default=None, help="YYYY-MM cutoff (default: current UTC month)")

    p_imp = sub.add_parser("import-md", help="one-time import of open claims and questions from AGENT_BUS.md")
    p_imp.add_argument("--md", type=Path, default=None)
    p_imp.add_argument("--log", type=Path, default=None)
    p_imp.add_argument("--dry-run", action="store_true")
    p_imp.add_argument("--only-id", action="append", help="Import only this reviewed ID (repeatable)")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd in ("post", "claim", "release", "ask", "answer"):
            return cmd_post(args)
        if args.cmd == "open":
            return cmd_open(args)
        if args.cmd == "archive":
            return cmd_archive(args)
        if args.cmd == "import-md":
            return cmd_import_md(args)
        raise bus_log.BusLogError(f"unknown command {args.cmd!r}")
    except bus_log.ClaimConflictError as exc:
        print(f"bus conflict: {exc}", file=sys.stderr)
        return 3
    except (bus_log.BusLogError, FileNotFoundError) as exc:
        print(f"bus error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
