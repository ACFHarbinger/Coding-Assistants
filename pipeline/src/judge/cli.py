"""CLI for ``python3 -m pipeline.src.judge {audit,benchmark,report}``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .features import extract_dinov2_features
from .labels import audit_coverage, default_verdicts_log, load_verdicts_jsonl
from .probes import build_synthetic_grouped_dataset, evaluate_hard_negatives
from .report import render_markdown_report


def _cmd_audit(args: argparse.Namespace) -> int:
    log_path = args.verdicts or default_verdicts_log()
    rows, raw_count = load_verdicts_jsonl(log_path)
    audit = audit_coverage(rows, source_path=str(log_path), raw_row_count=raw_count)
    print(json.dumps(audit.to_dict(), indent=2))
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    samples = build_synthetic_grouped_dataset(n_groups=args.groups)
    result = evaluate_hard_negatives(samples, n_splits=min(6, args.groups))
    print(json.dumps(result, indent=2))
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    log_path = args.verdicts or default_verdicts_log()
    rows, raw_count = load_verdicts_jsonl(log_path)
    audit = audit_coverage(rows, source_path=str(log_path), raw_row_count=raw_count)
    samples = build_synthetic_grouped_dataset(n_groups=args.groups)
    bench = evaluate_hard_negatives(samples, n_splits=min(6, args.groups))
    _, dino_status = extract_dinov2_features([], local_weights_dir=args.dinov2_dir)
    md = render_markdown_report(audit, bench, dinov2_status=dino_status)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
        print(f"wrote {args.out} ({len(md)} bytes)")
    else:
        print(md)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline.src.judge", description="Stage 0-1 advisory learned judge")
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Read-only Stage 0 label coverage & readiness audit")
    p_audit.add_argument("--verdicts", type=Path, default=None)
    p_audit.set_defaults(func=_cmd_audit)

    p_bench = sub.add_parser("benchmark", help="Stage 1 synthetic grouped CV, hard-negative & shortcut probes")
    p_bench.add_argument("--groups", type=int, default=12)
    p_bench.set_defaults(func=_cmd_benchmark)

    p_rep = sub.add_parser("report", help="Generate combined Stage 0 audit + Stage 1 benchmark Markdown report")
    p_rep.add_argument("--verdicts", type=Path, default=None)
    p_rep.add_argument("--dinov2-dir", type=Path, default=None)
    p_rep.add_argument("--groups", type=int, default=12)
    p_rep.add_argument("--out", type=Path, default=None)
    p_rep.set_defaults(func=_cmd_report)

    args = parser.parse_args(argv)
    return int(args.func(args))
