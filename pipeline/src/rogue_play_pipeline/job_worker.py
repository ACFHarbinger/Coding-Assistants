"""Phase 1 row-reading worker stub. No model, training, or network work runs here."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

from rogue_play_pipeline import config

JOB_KINDS = ("crawl", "frames", "enrich", "train", "eval", "sweep", "asset")


def run(kind: str, argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog=f"rogue_play_pipeline {kind}")
    parser.add_argument("--job", required=True)
    args = parser.parse_args(argv)
    raw = os.environ.get("ROGUE_PLAY_JOB_DB")
    path = Path(raw) if raw else config.load_storage()["roots"]["hot"] / "jobs.sqlite3"
    try:
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM jobs WHERE id=?", (args.job,)).fetchone()
        if row is None or row["kind"] != kind or row["state"] != "running":
            raise ValueError("job missing, not running, or kind mismatch")
        payload = json.loads(row["payload"])
        if not isinstance(payload, dict):
            raise TypeError("payload must be an object")
    except (sqlite3.Error, ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    print(json.dumps({"id": row["id"], "kind": kind, "stub": True,
                      "dry_run": payload.get("dry_run", True)}))
    return 0
