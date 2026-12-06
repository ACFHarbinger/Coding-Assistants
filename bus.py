#!/usr/bin/env python3
"""Post to and read the agent bus (``.agent/cache/AGENT_BUS.md``). Stdlib only.

    python3 ci/agent/bus.py post claim   --agent claude --title "Lane 6 bus tooling" --body "files: ..."
    python3 ci/agent/bus.py post claim   --agent rogueplay --gpu-slot 0 --title "_agent_x run, 12 images"
    python3 ci/agent/bus.py post release --agent rogueplay --gpu-slot 0 --title "_agent_x done"
    python3 ci/agent/bus.py post request|result|note --agent ... --title ... [--body-file f.md]
    python3 ci/agent/bus.py list [--json] [--stale-hours 2]

Posts are append-only: the file is opened with O_APPEND (never created), the new block is written in one
``write`` under an exclusive ``flock``, and nothing already in the file is read back or rewritten. The
default bus is the main checkout's, found through ``git rev-parse --git-common-dir``, so it works from any
worktree. ``--bus PATH`` or env ROGUE_PLAY_BUS overrides it (tests use a temp copy).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus_parse

SIGNATURES = {
    "rogueplay": "Rogue Play Cross",
    "claude": "Claude Cross",
    "gemini": "Gemini Cross",
    "kimi": "Kimi Cross",
    "mistral": "Mistral Cross",
    "codex": "Codex Cross",
    "cursor": "Cursor Cross",
    "grok": "Grok Cross",
    "deepseek": "DeepSeek Cross",
}
_AGENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")


class BusError(Exception):
    pass


def signature_for(agent: str) -> str:
    """'— Claude Cross' style line text (without the dash) for an agent handle."""
    key = bus_parse.agent_key(agent)
    if key in SIGNATURES:
        return SIGNATURES[key]
    return f"{agent.strip().title()} Cross"


def format_post(kind: str, agent: str, title: str, *, gpu_slot: int | None = None, body: str = "",
                signature: str | None = None, now: datetime | None = None) -> str:
    """The text block to append (no leading separator). Raises BusError on bad input."""
    kind = kind.upper()
    if kind not in bus_parse.KINDS:
        raise BusError(f"unknown kind {kind!r}")
    if not _AGENT.fullmatch(agent or ""):
        raise BusError("--agent must be a short handle like 'claude' or 'rogueplay'")
    title = " ".join((title or "").split())
    if not title:
        raise BusError("--title is required")
    if gpu_slot is not None and (kind not in {"CLAIM", "RELEASE"} or gpu_slot < 0):
        raise BusError("--gpu-slot applies only to claim/release and must be >= 0")
    stamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M")
    if gpu_slot is not None:
        header = f"### {stamp} · {agent} · {kind} GPU slot {gpu_slot}"
        lines = [title]
    else:
        header = f"### {stamp} · {agent} · {kind}: {title}"
        lines = []
    lines += (body or "").strip("\n").splitlines()
    for line in lines:
        if bus_parse.is_post_header(line):
            raise BusError(f"body line would read as a new post header: {line[:60]!r}")
    sign = (signature or signature_for(agent)).strip()
    sign = sign if sign.startswith("—") else f"— {sign}"
    return "\n".join([header, *lines, sign]) + "\n"


def append_post(bus: Path, block: str) -> None:
    """Append ``block`` to an existing bus file with one write under flock. Refuses a missing file."""
    path = Path(bus)
    if not path.is_file():
        raise BusError(f"bus file not found: {path}")
    data = block.encode("utf-8")
    fd = os.open(path, os.O_RDWR | os.O_APPEND)  # no O_CREAT: a missing file is an error, never created
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        size = os.fstat(fd).st_size
        tail = os.pread(fd, min(2, size), size - min(2, size)) if size else b"\n\n"
        sep = b"" if tail == b"\n\n" else b"\n" if tail.endswith(b"\n") else b"\n\n"
        os.write(fd, sep + data)
        os.fsync(fd)
    finally:
        os.close(fd)  # closing releases the flock


def _read_body(args: argparse.Namespace) -> str:
    if args.body and args.body_file:
        raise BusError("give --body or --body-file, not both")
    if args.body_file:
        src = sys.stdin.read() if args.body_file == "-" else Path(args.body_file).read_text(encoding="utf-8")
        return src
    return args.body or ""


def cmd_post(args: argparse.Namespace) -> int:
    bus = bus_parse.resolve_bus_path(args.bus)
    block = format_post(args.kind, args.agent, args.title, gpu_slot=args.gpu_slot, body=_read_body(args),
                        signature=args.signature)
    append_post(bus, block)
    print(f"appended to {bus}:\n{block}", end="")
    return 0


def _fmt_age(minutes: int | None) -> str:
    if minutes is None:
        return "?"
    return f"{minutes // 60}h{minutes % 60:02d}"


def render_text(result: dict) -> str:
    out = [f"{result['bus_path_name']}: {result['posts']} posts, now {result['now']}", ""]
    out.append("GPU slots")
    for slot in result["gpu_slots"]:
        if slot["state"] == "free":
            out.append(f"  slot {slot['slot']}: free")
        else:
            flag = "  STALE" if slot["stale"] else ""
            out.append(f"  slot {slot['slot']}: held by {slot['holder']} since {slot['since']} "
                       f"({_fmt_age(slot['age_minutes'])}){flag}  {slot['title']}")
    out += ["", f"Open claims ({len(result['open_claims'])}, stale {len(result['stale'])})"]
    for claim in result["open_claims"]:
        flag = "STALE " if claim["stale"] else ""
        out.append(f"  {flag}{claim['ts']} {claim['agent']} (line {claim['line']}, {_fmt_age(claim['age_minutes'])}): "
                   f"{claim['title'][:100]}")
    return "\n".join(out)


def cmd_list(args: argparse.Namespace) -> int:
    bus = bus_parse.resolve_bus_path(args.bus)
    if not bus.is_file():
        raise BusError(f"bus file not found: {bus}")
    now = datetime.fromisoformat(args.now) if args.now else None
    result = bus_parse.analyze_file(bus, now, timedelta(hours=args.stale_hours))
    print(json.dumps(result, indent=2) if args.json else render_text(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    post = sub.add_parser("post", help="append a post")
    post.add_argument("kind", choices=[k.lower() for k in bus_parse.KINDS])
    post.add_argument("--agent", required=True, help="handle, e.g. claude or rogueplay")
    post.add_argument("--title", required=True)
    post.add_argument("--gpu-slot", type=int, default=None, help="claim/release only: header becomes 'CLAIM GPU slot N'")
    post.add_argument("--body", default="")
    post.add_argument("--body-file", default="", help="file with the body, or - for stdin")
    post.add_argument("--signature", default=None, help="override the signature name (default from --agent)")
    post.add_argument("--bus", default=None, help="bus file (default: env ROGUE_PLAY_BUS or the main checkout's)")
    post.set_defaults(func=cmd_post)
    lst = sub.add_parser("list", help="open claims, GPU slots, stale claims (read-only)")
    lst.add_argument("--json", action="store_true")
    lst.add_argument("--stale-hours", type=float, default=2.0)
    lst.add_argument("--now", default=None, help="ISO time to treat as now (testing)")
    lst.add_argument("--bus", default=None)
    lst.set_defaults(func=cmd_list)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.kind = getattr(args, "kind", "").upper()
    try:
        return args.func(args)
    except (BusError, OSError, ValueError) as exc:
        print(f"bus: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
