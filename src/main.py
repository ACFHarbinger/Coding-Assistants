"""Studio CLI. Run ``python -m src.main <command>`` from ``control/``."""

from __future__ import annotations

import argparse
import json
import sys

from src.artlab.server import main as serve_main
from src.artlab.jobs import repo_root
from src.config import host, port
from src.dashboard.economy import summary
from src.dashboard.networks import network_plans
from src.dashboard.stats import current_report
from src.metrics.report import weekly_report
from src.pipeline.store import JobStore
from src.dashboard import meta, research_journals, research_runs, tasks
from src.workflows.check import check_workflows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.main")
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
    args = parser.parse_args(argv)
    if args.command == "serve":
        serve_main(["--host", args.host, "--port", str(args.port),
                    "--cpu-job-cap", str(args.cpu_job_cap), "--session-kind", args.session_kind])
        return 0
    if args.command == "jobs":
        print(json.dumps({"jobs": JobStore().list(newest_first=True)}, indent=2))
        return 0
    if args.command == "stats":
        print(json.dumps(current_report(), indent=2))
        return 0
    if args.command == "economy":
        print(json.dumps(summary(), indent=2))
        return 0
    if args.command == "networks":
        print(json.dumps(network_plans(), indent=2))
        return 0
    if args.command == "report":
        print(json.dumps(weekly_report(), indent=2))
        return 0
    if args.command == "lore-index":
        from src.dashboard import lore_index
        print(lore_index.dumps(
            lore_index.build_index(repo_root(), include_lines=not args.fixture)), end="")
        return 0
    if args.command == "lore-concordance":
        from src.dashboard import lore_concordance
        print(json.dumps(lore_concordance.concordance(repo_root(), args.term),
                         ensure_ascii=False, indent=2))
        return 0
    if args.command == "lore-open-questions":
        from src.dashboard import lore_open_questions
        argv = ["--repo", str(repo_root())]
        if args.json:
            argv.append("--json")
        if args.top:
            argv += ["--top", str(args.top)]
        return lore_open_questions.main(argv)
    if args.command == "lore-decisions":
        from src.dashboard import lore_decisions
        print(json.dumps(lore_decisions.decisions(repo_root()),
                         ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "docs-links":
        from src.dashboard import docs_links
        return docs_links.run(repo_root(), as_json=args.json, strict=args.strict)
    if args.command == "research-journals":
        return research_journals.run_cli(args)
    if args.command == "research-runs":
        return research_runs.run_cli(args)
    if args.command == "task":
        return tasks.run_cli(args)
    if args.command == "meta":
        return meta.run_cli(args)
    report = check_workflows()
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
