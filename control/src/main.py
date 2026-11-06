"""Studio CLI. Run ``python -m src.main <command>`` from ``control/``."""

from __future__ import annotations

import argparse
import json
import sys

from src.artlab.server import main as serve_main
from src.config import host, port
from src.desk.economy import summary
from src.desk.networks import network_plans
from src.desk.stats import current_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.main")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Serve the loopback desk")
    serve.add_argument("--host", default=host())
    serve.add_argument("--port", type=int, default=port())
    sub.add_parser("stats", help="Print the current telemetry report")
    sub.add_parser("economy", help="Print the local monetization ledger")
    sub.add_parser("networks", help="Print LoRA, LoHa, LoKr, and DoRA plans")
    args = parser.parse_args(argv)
    if args.command == "serve":
        serve_main(["--host", args.host, "--port", str(args.port)])
        return 0
    if args.command == "stats":
        print(json.dumps(current_report(), indent=2))
        return 0
    if args.command == "economy":
        print(json.dumps(summary(), indent=2))
        return 0
    print(json.dumps(network_plans(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
