"""Control tool entrypoints that have their own ``main``: board, artlab and dashboard tools.

``python -m controllers <tool> [args]`` runs the same code as the old
``python -m src.board ...`` / ``python -m src.dashboard.<tool> ...`` forms, which
still work.
"""

from __future__ import annotations

import sys

from controllers.cli.runner import call_main

# name -> "module:main". main(argv) is preferred; main() reads sys.argv.
TOOLS: dict[str, str] = {
    "board": "src.board.cli:main",
    "accounts": "src.artlab.accounts:main",
    "lore-lint": "src.dashboard.lore.lint:main",
    "lore-sync": "src.dashboard.lore.sync:main",
    "lore-changes": "src.dashboard.lore.changes:main",
    "character-stats": "src.dashboard.cast.__main__:main",
    "character-cards": "src.dashboard.cast.validate_cards:main",
    "sandbox": "src.dashboard.sandbox:main",
    "blind4-queue": "src.dashboard.review.blind.best_of_four_queue:main",
    "datasets": "src.dashboard.review.sets_cli:main",
}

HELP: dict[str, str] = {
    "board": "GitHub Project #34 board CLI (list/claim/start/beat/block/done/stale/mirror)",
    "accounts": "bootstrap the first local dashboard overseer account",
    "lore-lint": "lore lint on the live repo",
    "lore-sync": "report-only engine-vs-lore sync",
    "lore-changes": "lore change feed",
    "character-stats": "cast statistics: Markdown summary, JSON and the HTML explorer",
    "character-cards": "validate character cards: SCHEMA PATH [PATH ...]",
    "sandbox": "seed/launch or clean the throwaway dashboard sandbox",
    "blind4-queue": "fill the Best of 4 queue from T1-checked, scored runs (--limit N, --dry-run)",
    "datasets": "headless curation sets: list/create/stage/frames/move/caption/tags/warn/"
    "diversity/revision/promote (--json)",
}


def dispatch_tool(name: str, argv: list[str]) -> int:
    return call_main(TOOLS[name], argv, prog=f"python -m controllers {name}")


def dispatch_board(argv: list[str]) -> int:
    return dispatch_tool("board", argv)


def dispatch_sandbox(argv: list[str]) -> int:
    return dispatch_tool("sandbox", argv)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in TOOLS:
        print("usage: python -m controllers {" + ",".join(sorted(TOOLS)) + "} [args...]",
              file=sys.stderr)
        return 2
    return dispatch_tool(args[0], args[1:])


if __name__ == "__main__":
    sys.exit(main())
