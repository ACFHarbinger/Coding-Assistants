# Ported from Project-Dark-Star control/src/cli/parser.py (build_datasets_parser) and control/src/cli/main.py (datasets_main) at 7d720ab; adapted for Rogue Play.
"""Headless curation-set CLI: ``python -m controllers datasets <command> [--json]``.

Works on the same sets as the art dashboard (``<data>/dashboard/sets``). Nothing is
deleted. Exit 0 on success, 2 when a request is refused, 1 when a tool (ffmpeg, the
storage guard) failed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.dashboard.review import set_quality, sets
from src.shared.errors import JobError

_BUCKETS = ("inbox", "kept", "rejected")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m controllers datasets",
        description="Curate dashboard image sets without the GUI. Nothing is deleted.",
    )
    parser.add_argument("--json", action="store_true", help="Print one JSON document")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="List sets with bucket counts")
    create = commands.add_parser("create", help="Create an empty set")
    create.add_argument("name")

    stage = commands.add_parser(
        "stage", help="Copy PNGs from one local folder into the inbox; the source is not changed"
    )
    stage.add_argument("set_id")
    stage.add_argument("folder", type=Path, help="One local directory, not a URL or a symlink")

    frames = commands.add_parser(
        "frames", help="Extract PNG stills from one local video into the inbox (ffmpeg)"
    )
    frames.add_argument("set_id")
    frames.add_argument("video", type=Path, help="One local video file, not a URL or a symlink")
    frames.add_argument(
        "--count",
        type=int,
        default=set_quality.DEFAULT_FRAMES,
        help=f"Stills to write (1 to {set_quality.MAX_FRAMES}, default {set_quality.DEFAULT_FRAMES})",
    )

    move = commands.add_parser("move", help="Move one image between inbox, kept and rejected")
    move.add_argument("set_id")
    move.add_argument("image")
    move.add_argument("bucket", choices=_BUCKETS)

    caption = commands.add_parser("caption", help="Save an image caption (atomic write)")
    caption.add_argument("set_id")
    caption.add_argument("image")
    caption.add_argument("text")

    tags = commands.add_parser("tags", help="Replace an image's tags")
    tags.add_argument("set_id")
    tags.add_argument("image")
    tags.add_argument("tags", nargs="*")

    for name, text in (
        ("warn", "Missing caption, duplicate, short side and soft images; moves nothing"),
        ("diversity", "Bucket, tag and aspect counts; moves nothing"),
        ("revision", "Stamp of the set folder listing; changes after any move or write"),
    ):
        commands.add_parser(name, help=text).add_argument("set_id")

    promote = commands.add_parser(
        "promote", help="Copy kept images and captions into <data>/dashboard/ready/<set>"
    )
    promote.add_argument("set_id")
    promote.add_argument(
        "--adult-confirmed",
        action="store_true",
        dest="adult_confirmed",
        help="Pass adult_confirmed=True to promote (writes the training manifest)",
    )
    # --json also works after the subcommand; SUPPRESS keeps the top-level value otherwise.
    for sub in commands.choices.values():
        sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    return parser


def _run(args: argparse.Namespace) -> object:
    command = args.command
    if command == "list":
        return {"sets": sets.list_sets()}
    if command == "create":
        return sets.create_set(args.name)
    if command == "stage":
        return sets.stage_folder(args.set_id, args.folder)
    if command == "frames":
        return sets.add_frames(args.set_id, args.video, args.count)
    if command == "move":
        return sets.move_image(args.set_id, args.image, args.bucket)
    if command == "caption":
        return sets.set_caption(args.set_id, args.image, args.text)
    if command == "tags":
        return sets.set_tags(args.set_id, args.image, list(args.tags))
    if command == "warn":
        return sets.warnings(args.set_id)
    if command == "diversity":
        return sets.diversity(args.set_id)
    if command == "revision":
        return sets.revision(args.set_id)
    if command == "promote":
        if args.adult_confirmed:
            return sets.promote(args.set_id, adult_confirmed=True)
        return sets.promote(args.set_id)
    raise JobError(f"unknown command {command!r}")


def _text(command: str, result: dict) -> str:
    """A short human summary. ``--json`` prints the whole result instead."""
    if command == "list":
        rows = [
            f"{item['id']}\t{item['name']}\t"
            + " ".join(f"{bucket}={item['counts'][bucket]}" for bucket in _BUCKETS)
            for item in result["sets"]
        ]
        return "\n".join(rows) or "(no sets)"
    if command == "warn":
        rows = [
            f"{w['bucket']}/{w['image']}: {w['code']}: {w['message']}" for w in result["warnings"]
        ]
        return "\n".join(rows) or "no warnings"
    if command == "stage":
        lines = [f"added {len(result['added'])}, skipped {len(result['skipped'])}"]
        lines += [f"  skipped {item['name']}: {item['reason']}" for item in result["skipped"]]
        return "\n".join(lines)
    if command == "frames":
        return f"added {result['count']} stills from {result['video']}"
    if command == "revision":
        return result["revision"]
    return json.dumps(result, indent=2, sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = _run(args)
    except JobError as exc:
        if args.json:
            print(json.dumps({"error": str(exc), "status": exc.status}))
        else:
            print(f"datasets {args.command}: {exc}", file=sys.stderr)
        return 1 if exc.status >= 500 else 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(_text(args.command, result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
