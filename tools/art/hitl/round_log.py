#!/usr/bin/env python3
"""Log one generation round: the change, the counts, the exact prompts.

A round changes one thing (or a small subset you can name in one sentence).
It attempts at least 10 generations. passed + blocked + errors must equal
attempted, so a filtered image is counted instead of dropped.

    python3 tools/art/hitl/round_log.py \\
        --log rounds/boss2.jsonl --round r12 --change "open the lab-coat lapel" \\
        --attempted 10 --passed 8 --blocked 2 \\
        --prompt-file prompt.txt --seeds 1,2,3,4,5,6,7,8,9,10
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prompt_guard import check_positive_prompt

MIN_ATTEMPTED = 10


def check_counts(attempted, passed, blocked, errors, minimum=MIN_ATTEMPTED):
    problems = []
    if attempted < minimum:
        problems.append(f"attempted {attempted} is below the round minimum of {minimum}")
    if passed < 0 or blocked < 0 or errors < 0:
        problems.append("counts must be >= 0")
    if passed + blocked + errors != attempted:
        problems.append(
            f"passed ({passed}) + blocked ({blocked}) + errors ({errors}) "
            f"!= attempted ({attempted})"
        )
    return problems


def build_record(round_id, change, attempted, passed, blocked, errors, prompts, seeds, note=""):
    problems = check_counts(attempted, passed, blocked, errors)
    for prompt in prompts:
        problems.extend(check_positive_prompt(prompt))
    if not prompts:
        problems.append("log the exact prompt text")
    if not change.strip():
        problems.append("name the one change")
    if not round_id.strip():
        problems.append("round id is empty")
    if problems:
        raise ValueError("; ".join(problems))
    return {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "round": round_id,
        "change": change,
        "attempted": attempted,
        "passed": passed,
        "blocked": blocked,
        "errors": errors,
        "seeds": seeds,
        "prompts": prompts,
        "note": note,
    }


def append_record(log_path, record):
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", required=True)
    parser.add_argument("--round", required=True)
    parser.add_argument("--change", required=True)
    parser.add_argument("--attempted", type=int, required=True)
    parser.add_argument("--passed", type=int, required=True)
    parser.add_argument("--blocked", type=int, required=True)
    parser.add_argument("--errors", type=int, default=0)
    parser.add_argument("--prompt", action="append", default=[])
    parser.add_argument("--prompt-file", action="append", default=[])
    parser.add_argument("--seeds", default="")
    parser.add_argument("--note", default="")
    parser.add_argument(
        "--allow-short",
        action="store_true",
        help="record a round under 10; the guide's rule is still 10",
    )
    args = parser.parse_args(argv)
    prompts = list(args.prompt)
    for path in args.prompt_file:
        prompts.append(Path(path).read_text(encoding="utf-8"))
    seeds = [item for item in args.seeds.split(",") if item != ""]
    minimum = 0 if args.allow_short else MIN_ATTEMPTED
    try:
        # check_counts is inside build_record with the default minimum.
        # A short round is only for a dry note the owner asked to keep.
        if args.allow_short:
            problems = check_counts(
                args.attempted, args.passed, args.blocked, args.errors, minimum
            )
            if problems:
                raise ValueError("; ".join(problems))
            record = {
                "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "round": args.round,
                "change": args.change,
                "attempted": args.attempted,
                "passed": args.passed,
                "blocked": args.blocked,
                "errors": args.errors,
                "seeds": seeds,
                "prompts": prompts,
                "note": args.note,
            }
            for prompt in prompts:
                prompt_problems = check_positive_prompt(prompt)
                if prompt_problems:
                    raise ValueError("; ".join(prompt_problems))
        else:
            record = build_record(
                args.round, args.change, args.attempted, args.passed,
                args.blocked, args.errors, prompts, seeds, args.note,
            )
    except ValueError as exc:
        print(f"round_log: {exc}", file=sys.stderr)
        return 1
    append_record(args.log, record)
    print(
        f"{args.round}: attempted {args.attempted} passed {args.passed} "
        f"blocked {args.blocked} errors {args.errors}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
