"""Generate the ``## 13. Task board`` section of ``docs/moon/ROADMAP.md`` from ``events.jsonl``.

Stdlib only. Prints the rendered section by default; ``--write`` updates only
the marked snapshot in place, and ``--check`` exits 1 when the file is out of sync.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

if not __package__:  # Direct invocation may start outside either checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ci.agent import bus_log
from common.paths import repo_root

SECTION_HEADER = "## 13. Task board"
SNAPSHOT_START = "<!-- bus-snapshot:start -->"
SNAPSHOT_END = "<!-- bus-snapshot:end -->"


def _cell(value: object) -> str:
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    return text.replace("|", "\\|")


def render_section(state: dict[str, Any]) -> str:
    """Render ``## 13. Task board`` Markdown from :func:`bus_log.analyze_events` output."""
    board = list(state.get("board") or [])
    active = [item for item in board if item.get("status") != "done"]
    done = [item for item in board if item.get("status") == "done"]

    lines = [
        SECTION_HEADER,
        "",
        "<!-- Generated from `.agent/bus/events.jsonl` by `just bus::roadmap`. -->",
        "",
        "#### In progress and open",
        "",
        "| Task / issue | Who | Status | Branch | Next step |",
        "|---|---|---|---|---|",
    ]
    if active:
        for item in active:
            task = _cell(item.get("task"))
            title = _cell(item.get("title"))
            label = f"{task}: {title}" if title and title != task else task
            who = _cell(item.get("assignee") or item.get("from") or "unclaimed")
            status = _cell(item.get("status") or "open")
            refs = item.get("refs") or {}
            branch = _cell(refs.get("branch") or "")
            updated = _cell(str(item.get("updated_at") or "")[:16])
            lines.append(f"| {label} | {who} | {status} | {branch} | updated {updated} |")
    else:
        lines.append("| *(none)* | — | — | — | — |")

    lines.extend(
        [
            "",
            "#### Done",
            "",
            "| Date | Task / issue | Who | Branch / commit | Result |",
            "|---|---|---|---|---|",
        ]
    )
    if done:
        for item in reversed(done):
            date = _cell(str(item.get("updated_at") or "")[:10])
            task = _cell(item.get("task"))
            title = _cell(item.get("title"))
            label = f"{task}: {title}" if title and title != task else task
            who = _cell(item.get("assignee") or item.get("from") or "")
            refs = item.get("refs") or {}
            branch = _cell(refs.get("branch") or "")
            commit = _cell(refs.get("commit") or "")
            bc = f"{branch} `{commit}`".strip() if commit else branch
            lines.append(f"| {date} | {label} | {who} | {bc} | done |")
    else:
        lines.append("| — | *(none)* | — | — | — |")

    return "\n".join(lines) + "\n"


def replace_section(roadmap_text: str, rendered: str) -> str:
    """Replace only the delimited snapshot, preserving handwritten roadmap entries."""
    if roadmap_text.count(SNAPSHOT_START) != 1 or roadmap_text.count(SNAPSHOT_END) != 1:
        raise ValueError("ROADMAP must contain exactly one bus snapshot marker pair")
    before, _, rest = roadmap_text.partition(SNAPSHOT_START)
    _, end, after = rest.partition(SNAPSHOT_END)
    if not end:
        raise ValueError("ROADMAP bus snapshot markers are out of order")
    _, _, body = rendered.partition("\n")
    return f"{before}{SNAPSHOT_START}\n{body.strip()}\n{SNAPSHOT_END}{after}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m ci.agent.bus_roadmap",
        description="Render or sync ROADMAP.md §13 Task board from .agent/bus/events.jsonl.",
    )
    parser.add_argument("--log", type=Path, default=None, help="Override events.jsonl path")
    parser.add_argument(
        "--roadmap",
        type=Path,
        default=repo_root() / "docs" / "moon" / "ROADMAP.md",
        help="Target ROADMAP.md path (used with --write or --check)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Update the marked bus snapshot in --roadmap")
    mode.add_argument("--check", action="store_true", help="Exit 1 if the bus snapshot is stale")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    log_path = args.log or bus_log.resolve_bus_log_path()
    if not log_path.is_file():
        print(f"bus-roadmap: log not found: {log_path}", file=sys.stderr)
        return 2
    state = bus_log.analyze_log_file(log_path)
    rendered = render_section(state)

    if not args.write and not args.check:
        sys.stdout.write(rendered)
        return 0

    if not args.roadmap.is_file():
        print(f"bus-roadmap: roadmap not found: {args.roadmap}", file=sys.stderr)
        return 2
    current = args.roadmap.read_text(encoding="utf-8")
    try:
        updated = replace_section(current, rendered)
    except ValueError as exc:
        print(f"bus-roadmap: {exc}", file=sys.stderr)
        return 2
    if args.check:
        if current == updated:
            print(f"bus-roadmap: {args.roadmap} bus snapshot is up to date")
            return 0
        print(f"bus-roadmap: {args.roadmap} bus snapshot is out of date", file=sys.stderr)
        return 1

    args.roadmap.write_text(updated, encoding="utf-8")
    print(f"bus-roadmap: updated the bus snapshot in {args.roadmap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
