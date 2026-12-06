"""Argument parsers for the control entrypoints.

``build_studio_parser`` is the studio CLI parser that used to live in
``src/main.py`` (serve, task, jobs, lore-*, research-*, meta, ...). Modules that own
their subcommands (``src.dashboard.overseer.tasks``, ``meta``, ``research_journals``,
``research_runs``) still add them through their ``add_cli_parser(s)`` hooks.
"""

from __future__ import annotations

import argparse


def build_studio_parser(prog: str = "python -m src.main") -> argparse.ArgumentParser:
    from src.config import host, port
    from src.dashboard.overseer import tasks
    from src.dashboard.research import journals as research_journals
    from src.dashboard.research import runs as research_runs
    from src.dashboard.review import meta

    parser = argparse.ArgumentParser(prog=prog)
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Serve the loopback dashboard")
    serve.add_argument("--host", default=host())
    serve.add_argument("--port", type=int, default=port())
    serve.add_argument("--cpu-job-cap", type=int, default=2)
    serve.add_argument("--session-kind", choices=("loopback", "ssh-forwarded"),
                       default="loopback")
    sub.add_parser("jobs", help="List persisted pipeline jobs")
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


def build_router_parser(prog: str, areas: dict[str, str], epilog: str = "") -> argparse.ArgumentParser:
    """A help-only parser listing the router's areas; area args are passed through."""
    parser = argparse.ArgumentParser(
        prog=prog, epilog=epilog, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("area", choices=sorted(areas), metavar="area",
                        help="; ".join(f"{name}: {text}" for name, text in sorted(areas.items())))
    parser.add_argument("args", nargs=argparse.REMAINDER, help="arguments for the area")
    return parser
