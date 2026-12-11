"""Argument parsers for the control entrypoints.

``build_studio_parser`` is the studio CLI parser that used to live in
``src/main.py`` (serve, accounts, routes, task, jobs, lore-*, research-*, meta, ...). Modules that own
their subcommands (``src.dashboard.overseer.tasks``, ``meta``, ``research_journals``,
``research_runs``) still add them through their ``add_cli_parser(s)`` hooks.
"""

from __future__ import annotations

import argparse


def build_studio_parser(prog: str = "python -m src.main") -> argparse.ArgumentParser:
    from src.dashboard.overseer import tasks
    from src.dashboard.research import journals as research_journals
    from src.dashboard.research import runs as research_runs
    from src.dashboard.review import meta
    from src.server.serving import add_serve_arguments

    parser = argparse.ArgumentParser(prog=prog)
    sub = parser.add_subparsers(dest="command", required=True)
    add_serve_arguments(sub.add_parser(
        "serve", help="Serve control: CA's /ca/ routes and Rogue Play's (default 127.0.0.1:8878)"))
    accounts = sub.add_parser(
        "accounts", help="Manage bearer-token accounts (`accounts <name>` bootstraps the first overseer)")
    actions = accounts.add_subparsers(dest="action", required=True)
    actions.add_parser("bootstrap", help="Create the first overseer; prints its token once").add_argument("name")
    actions.add_parser("list", help="Names, roles and enabled flags (never tokens)")
    add = actions.add_parser("add", help="Create an account, or rotate its token; prints the token once")
    add.add_argument("name")
    add.add_argument("--role", choices=("overseer", "partner"), default=None,
                     help="new accounts default to partner; an existing account keeps its role")
    actions.add_parser("enable", help="Enable an account (rotates its token)").add_argument("name")
    actions.add_parser("disable", help="Disable an account").add_argument("name")
    sub.add_parser("jobs", help="List persisted pipeline jobs")
    sub.add_parser("routes", help="Print the HTTP route table and who may call each route")
    sub.add_parser("stats", help="Print the current telemetry report")
    sub.add_parser("economy", help="Print the local monetization ledger")
    sub.add_parser("networks", help="Print LoRA, LoHa, LoKr, and DoRA plans")
    sub.add_parser("report", help="Print the weekly telemetry and ledger report")
    sub.add_parser("workflows", help="Check pinned ComfyUI workflows against the model lock")
    lore_index_parser = sub.add_parser(
        "lore-index", help="Print the lore atlas index built from the design docs")
    lore_index_parser.add_argument(
        "--fixture", action="store_true",
        help="strip computed line numbers, for the committable fixture")
    concordance_parser = sub.add_parser(
        "lore-concordance", help="Print read-only lore occurrences and spelling findings")
    concordance_parser.add_argument("--term", help="Filter by canonical id or alias")
    loq_parser = sub.add_parser(
        "lore-open-questions",
        help="Print the aging open-questions report over the lore docs (#299)")
    loq_parser.add_argument("--json", action="store_true",
                            help="print the JSON report instead of the summary")
    loq_parser.add_argument("--top", type=int, default=0,
                            help="print only the N oldest questions plus group counts")
    sub.add_parser(
        "lore-decisions",
        help="Print the dated overseer-decision ledger over the design docs (#321)")
    docs_links_parser = sub.add_parser(
        "docs-links", help="Report broken relative links, anchors and art citations")
    docs_links_parser.add_argument("--json", action="store_true", help="Print JSON")
    docs_links_parser.add_argument(
        "--strict", action="store_true", help="Fail on breaks outside the baseline")
    research_journals.add_cli_parser(sub)
    research_runs.add_cli_parser(sub)
    tasks.add_cli_parsers(sub)
    meta.add_cli_parsers(sub)
    return parser
