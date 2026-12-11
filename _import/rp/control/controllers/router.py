"""Top-level router for ``PYTHONPATH=control python3 -m controllers <command> [args]``.

Studio verbs (serve, task, jobs, lore-*, research-*, meta, ...) go to
``studio_dispatch``; tool names (board, accounts, lore-lint, lore-sync,
lore-changes, sandbox, character-stats, character-cards) go to ``tools_dispatch``.
"""

from __future__ import annotations

import sys

PROG = "python -m controllers"


def _usage() -> str:
    from controllers.studio_dispatch import COMMANDS
    from controllers.tools_dispatch import HELP

    lines = [f"usage: {PROG} <command> [args...]", "", "studio commands (same as python -m src.main):"]
    lines += [f"  {name}" for name in sorted(COMMANDS)]
    lines += ["", "tools:"]
    lines += [f"  {name:<14} {text}" for name, text in sorted(HELP.items())]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from controllers import studio_dispatch, tools_dispatch

    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(_usage())
        return 0 if args else 2
    if args[0] in tools_dispatch.TOOLS:
        return tools_dispatch.dispatch_tool(args[0], args[1:])
    if args[0] in studio_dispatch.COMMANDS:
        return studio_dispatch.main(args, prog=PROG)
    print(f"{PROG}: unknown command {args[0]!r}\n\n{_usage()}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
