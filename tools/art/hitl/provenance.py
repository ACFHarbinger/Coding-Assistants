#!/usr/bin/env python3
"""Append and verify a sha256 provenance row for one image.

The row records exact bytes. A later verify fails if the file was recompressed.
Conversation concepts stay in game/art/ai-register.csv. ComfyUI runs stay in
game/tools/art/comfyui/provenance.jsonl. This log is for rounds that did not
go through run_batch.py (hosted drafts, paint-overs, frame normalisation).

    python3 tools/art/hitl/provenance.py append \\
        --image draft.png --log rounds/draft.jsonl \\
        --tool grok-imagine --model grok-imagine-image-2.0 \\
        --prompt-file prompt.txt --seed unknown
    python3 tools/art/hitl/provenance.py verify \\
        --image draft.png --log rounds/draft.jsonl \\
        --expect-sha256 <hex> --expect-bytes 324510
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prompt_guard import SECRET_RE, check_positive_prompt


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_row(image, tool, model, prompt, seed, note=""):
    path = Path(image)
    data_len = path.stat().st_size
    prompt = prompt or ""
    if SECRET_RE.search(prompt) or SECRET_RE.search(note or "") or SECRET_RE.search(model or ""):
        raise ValueError("refusing to log a row that looks like it contains an API key")
    problems = check_positive_prompt(prompt) if prompt else []
    # An empty prompt is allowed for a paint-over of an already-logged image.
    # A non-empty prompt must pass the adult check.
    if prompt and problems:
        raise ValueError("; ".join(problems))
    row = {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "image": str(path),
        "bytes": data_len,
        "sha256": sha256_of(path),
        "tool": tool,
        "model": model,
        "seed": seed,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest() if prompt else "",
        "prompt": prompt,
        "note": note,
    }
    return row


def append_row(log_path, row):
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def load_rows(log_path):
    rows = []
    for line in Path(log_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def verify(image, log_path, expect_sha256=None, expect_bytes=None):
    """Return a list of problems. Empty means the file matches the log."""
    path = Path(image)
    actual_sha = sha256_of(path)
    actual_bytes = path.stat().st_size
    problems = []
    if expect_sha256 and expect_sha256 != actual_sha:
        problems.append(f"sha256 {actual_sha} != expected {expect_sha256}")
    if expect_bytes is not None and int(expect_bytes) != actual_bytes:
        problems.append(f"bytes {actual_bytes} != expected {expect_bytes}")
    matched = [
        row for row in load_rows(log_path)
        if row.get("sha256") == actual_sha and row.get("bytes") == actual_bytes
    ]
    if not matched:
        problems.append(f"no log row matches {actual_bytes} bytes and sha256 {actual_sha}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("append")
    add.add_argument("--image", required=True)
    add.add_argument("--log", required=True)
    add.add_argument("--tool", required=True)
    add.add_argument("--model", default="unknown")
    add.add_argument("--seed", default="unknown")
    add.add_argument("--prompt", default="")
    add.add_argument("--prompt-file")
    add.add_argument("--note", default="")

    check = sub.add_parser("verify")
    check.add_argument("--image", required=True)
    check.add_argument("--log", required=True)
    check.add_argument("--expect-sha256")
    check.add_argument("--expect-bytes", type=int)

    args = parser.parse_args(argv)
    if args.cmd == "append":
        prompt = args.prompt
        if args.prompt_file:
            prompt = Path(args.prompt_file).read_text(encoding="utf-8")
        row = build_row(args.image, args.tool, args.model, prompt, args.seed, args.note)
        append_row(args.log, row)
        print(f"{row['sha256']}  {row['bytes']}  {args.image}")
        return 0
    problems = verify(args.image, args.log, args.expect_sha256, args.expect_bytes)
    if problems:
        for problem in problems:
            print(f"provenance: {problem}", file=sys.stderr)
        return 1
    print(f"ok {args.image}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
