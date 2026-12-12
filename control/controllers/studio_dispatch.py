"""Studio CLI dispatch: ``python -m src.main <command>`` (and ``python -m controllers <command>``).

Each ``dispatch_<verb>(args)`` lazily imports the module that does the work and
returns an exit code. The parser is ``controllers.cli.arg_parser.build_studio_parser``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable


def _print_json(payload: object, **kwargs: object) -> int:
    print(json.dumps(payload, indent=2, **kwargs))  # type: ignore[arg-type]
    return 0


def dispatch_serve(args: argparse.Namespace) -> int:
    from src import server

    # Left out, the server picks the host (settings.toml, then default.yaml) and the session kind.
    argv = ["--host", args.host] if args.host is not None else []
    argv += ["--port", str(args.port), "--cpu-job-cap", str(args.cpu_job_cap)]
    for name in args.allow_host:
        argv += ["--allow-host", name]
    if args.session_kind is not None:
        argv += ["--session-kind", args.session_kind]
    server.main(argv)
    return 0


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


def dispatch_routes(args: argparse.Namespace) -> int:
    from src.server.routes import format_table

    print(format_table())
    return 0


def dispatch_jobs(args: argparse.Namespace) -> int:
    from src.supervise.store import JobStore

    return _print_json({"jobs": JobStore().list(newest_first=True)})


def dispatch_stats(args: argparse.Namespace) -> int:
    from src.dashboard.overseer.stats import current_report

    return _print_json(current_report())


def dispatch_economy(args: argparse.Namespace) -> int:
    from src.dashboard.overseer.economy import summary

    return _print_json(summary())


def dispatch_networks(args: argparse.Namespace) -> int:
    from src.dashboard.research.networks import network_plans

    return _print_json(network_plans())


def dispatch_report(args: argparse.Namespace) -> int:
    from src.metrics.report import weekly_report

    return _print_json(weekly_report())


def dispatch_workflows(args: argparse.Namespace) -> int:
    from src.workflows.check import check_workflows

    report = check_workflows()
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def dispatch_lore_index(args: argparse.Namespace) -> int:
    from common.paths import repo_root
    from src.dashboard.lore import index as lore_index

    print(lore_index.dumps(
        lore_index.build_index(repo_root(), include_lines=not args.fixture)), end="")
    return 0


def dispatch_lore_concordance(args: argparse.Namespace) -> int:
    from common.paths import repo_root
    from src.dashboard.lore import concordance as lore_concordance

    return _print_json(lore_concordance.concordance(repo_root(), args.term), ensure_ascii=False)


def dispatch_lore_open_questions(args: argparse.Namespace) -> int:
    from common.paths import repo_root
    from src.dashboard.lore import open_questions as lore_open_questions

    argv = ["--repo", str(repo_root())]
    if args.json:
        argv.append("--json")
    if args.top:
        argv += ["--top", str(args.top)]
    return lore_open_questions.main(argv)


def dispatch_lore_decisions(args: argparse.Namespace) -> int:
    from common.paths import repo_root
    from src.dashboard.lore import decisions as lore_decisions

    return _print_json(lore_decisions.decisions(repo_root()), ensure_ascii=False, sort_keys=True)


def dispatch_docs_links(args: argparse.Namespace) -> int:
    from common.paths import repo_root
    from src.dashboard.files import docs_links

    return docs_links.run(repo_root(), as_json=args.json, strict=args.strict)


def dispatch_research_journals(args: argparse.Namespace) -> int:
    from src.dashboard.research import journals as research_journals

    return research_journals.run_cli(args)


def dispatch_research_runs(args: argparse.Namespace) -> int:
    from src.dashboard.research import runs as research_runs

    return research_runs.run_cli(args)


def dispatch_task(args: argparse.Namespace) -> int:
    from src.dashboard.overseer import tasks

    return tasks.run_cli(args)


def dispatch_meta(args: argparse.Namespace) -> int:
    from src.dashboard.review import meta

    return meta.run_cli(args)


COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "serve": dispatch_serve,
    "routes": dispatch_routes,
    "accounts": dispatch_accounts,
    "jobs": dispatch_jobs,
    "stats": dispatch_stats,
    "economy": dispatch_economy,
    "networks": dispatch_networks,
    "report": dispatch_report,
    "workflows": dispatch_workflows,
    "lore-index": dispatch_lore_index,
    "lore-concordance": dispatch_lore_concordance,
    "lore-open-questions": dispatch_lore_open_questions,
    "lore-decisions": dispatch_lore_decisions,
    "docs-links": dispatch_docs_links,
    "research-journals": dispatch_research_journals,
    "research-runs": dispatch_research_runs,
    "task": dispatch_task,
    "meta": dispatch_meta,
}


_ACCOUNT_ACTIONS = ("bootstrap", "list", "add", "enable", "disable")


def main(argv: list[str] | None = None, prog: str = "python -m src.main") -> int:
    from src.shared.errors import JobError

    from controllers.cli.arg_parser import build_studio_parser

    words = list(sys.argv[1:] if argv is None else argv)
    # Rogue Play's form, `accounts <name>`, is `accounts bootstrap <name>`.
    if (words[:1] == ["accounts"] and len(words) == 2
            and words[1] not in _ACCOUNT_ACTIONS and not words[1].startswith("-")):
        words.insert(1, "bootstrap")
    args = build_studio_parser(prog).parse_args(words)
    try:
        return COMMANDS[args.command](args)
    except JobError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
