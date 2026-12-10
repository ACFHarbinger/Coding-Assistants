"""CA control CLI. Run ``python3 -m src.main <command>`` from ``control/``.

The dashboard launches ``cd control && PYTHONPATH=. python3 -m src.main serve --host H --port P``.
"""

from __future__ import annotations

import argparse
import json
import sys

from src.shared.errors import JobError


def build_parser(prog: str = "python3 -m src.main") -> argparse.ArgumentParser:
    from src.server.serving import add_serve_arguments

    parser = argparse.ArgumentParser(prog=prog, description="CA control.")
    sub = parser.add_subparsers(dest="command", required=True)
    add_serve_arguments(sub.add_parser("serve", help="Serve CA control (default 127.0.0.1:8878)"))
    sub.add_parser("routes", help="Print the HTTP route table and who may call each route")
    accounts = sub.add_parser("accounts", help="Manage bearer-token accounts")
    actions = accounts.add_subparsers(dest="action", required=True)
    actions.add_parser("bootstrap", help="Create the first overseer; prints its token once").add_argument("name")
    actions.add_parser("list", help="Names, roles and enabled flags (never tokens)")
    add = actions.add_parser("add", help="Create an account, or rotate its token; prints the token once")
    add.add_argument("name")
    add.add_argument("--role", choices=("overseer", "partner"), default=None,
                     help="new accounts default to partner; an existing account keeps its role")
    actions.add_parser("enable", help="Enable an account (rotates its token)").add_argument("name")
    actions.add_parser("disable", help="Disable an account").add_argument("name")
    return parser


def dispatch_accounts(args: argparse.Namespace) -> int:
    from src.server import accounts

    if args.action == "bootstrap":
        print(accounts.bootstrap_overseer(args.name))
    elif args.action == "list":
        print(json.dumps({"accounts": accounts.list_accounts()}, indent=2))
    elif args.action == "add":
        role = args.role or accounts.role_of(args.name) or "partner"
        print(accounts.save_account(args.name, role)["token"])
    elif args.action == "enable":
        print(accounts.set_enabled(args.name, True)["token"])
    else:
        accounts.set_enabled(args.name, False)
        print(f"disabled {args.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "serve":
            from src.server.serving import run

            return run(args)
        if args.command == "routes":
            from src.server.routes import format_table

            print(format_table())
            return 0
        return dispatch_accounts(args)
    except JobError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
