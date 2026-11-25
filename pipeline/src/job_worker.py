"""Phase 1 row-reading worker stub. No model, training, or network work runs here."""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from pipeline.src import config
from pipeline.src.storage import StorageError, retention
from pipeline.src.train import runner as train_runner
from pipeline.src.train.runner import run_dry_train

# #202: "extract"/"stitch" run the Round 10 desk job modules; "frames" stays
# as a legacy alias routed to the extract job.
JOB_KINDS = ("crawl", "frames", "extract", "stitch", "enrich", "embed", "train", "eval", "sweep", "asset", "retain")
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}

# Captured per-rank keys become metrics JSONL rows for GET /training/runs/{id}/metrics.
_METRIC_KEYS = ("per_rank_batch", "gradient_accumulation", "process_count",
                "effective_batch", "learning_rate")
_RUN_ID_SAFE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")


def send_heartbeat(job_id: str) -> None:
    """POST the per-job token to the loopback desk. The stub calls this once."""
    token = os.environ.get("ROGUE_PLAY_JOB_TOKEN")
    base = os.environ.get("ROGUE_PLAY_CONTROL_URL")
    if not token or not base:
        return
    parsed = urlparse(base)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in _LOOPBACK:
        return
    url = f"{base.rstrip('/')}/jobs/pipeline/{job_id}/heartbeat"
    request = urllib.request.Request(
        url, data=b"{}", method="POST",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        response.read()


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

    # Handle train job kind specially
    if kind == "train":
        return _run_train(args.job, payload)
    if kind == "retain":
        return _run_retain(args.job, payload)
    # #202: the Round 10 desk job kinds run their pipeline job modules.
    if kind in ("extract", "frames", "stitch"):
        return _run_desk_job(kind, args.job, payload)

    try:
        send_heartbeat(args.job)
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        pass
    print(json.dumps({"id": row["id"], "kind": kind, "stub": True,
                      "dry_run": payload.get("dry_run", True)}))
    return 0


def _safe_print(obj: dict) -> None:
    """Print one JSON line, ignoring a closed/broken stdout (orphaned worker)."""
    try:
        print(json.dumps(obj), flush=True)
    except (OSError, ValueError):
        pass


def _run_desk_job(kind: str, job_id: str, payload: dict) -> int:
    """Run an ``extract``/``stitch`` desk job via its pipeline job module (#202).

    ``emit`` reports progress as a heartbeat and as a JSON line on stdout; the
    supervisor drains stdout for the progress/result lines. Workers outlive a
    supervisor restart, though, and then their pipes are closed: every print
    here tolerates ``OSError`` (BrokenPipe) so a dead pipe never fails the job.
    The job result is printed as JSON and the outputs land on disk under the
    payload's out_dir, which is what the desk routes read back.
    """
    try:
        send_heartbeat(job_id)
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        pass

    def emit(progress: float, status: str) -> None:
        try:
            send_heartbeat(job_id)
        except (OSError, urllib.error.URLError, TimeoutError, ValueError):
            pass
        _safe_print({"id": job_id, "kind": kind, "progress": progress, "status": status})

    try:
        if kind in ("extract", "frames"):
            from pipeline.src.extract import job as extract_job

            payload = dict(payload)
            payload.setdefault("job_id", job_id)
            result = extract_job.run(payload, emit)
        else:
            from pipeline.src.stitch import job as stitch_job

            payload = dict(payload)
            payload.setdefault("job_id", job_id)
            result = stitch_job.run(payload, emit)
    except (ValueError, TypeError, OSError) as exc:
        _safe_print({"id": job_id, "kind": kind, "error": str(exc)})
        return 1
    _safe_print({"id": job_id, "kind": kind, "ok": True, "result": result})
    return 0


def _run_train(job_id: str, payload: dict) -> int:
    """Run a train job (dry-run only).

    If the payload contains a run_record, builds the train_lora.sh command
    from the run record and the lease's CUDA_VISIBLE_DEVICES, records the
    printed per-rank numbers into the run record, and NEVER starts a real run.

    If the payload does not contain a run_record (e.g., in basic stub tests),
    returns the stub format like other job kinds.

    Args:
        job_id: The job ID
        payload: The job payload containing the run record

    Returns:
        0 on success, 1 on error
    """
    try:
        send_heartbeat(job_id)
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        pass

    # Check if this is a basic stub test (no run_record)
    run_record = payload.get("run_record")
    if not isinstance(run_record, dict):
        # Return stub format for backward compatibility with tests
        print(json.dumps({"id": job_id, "kind": "train", "stub": True,
                          "dry_run": payload.get("dry_run", True)}))
        return 0

    # Get GPU devices from the lease (passed via CUDA_VISIBLE_DEVICES)
    gpu_devices = os.environ.get("CUDA_VISIBLE_DEVICES", "")

    # Run dry training and capture per-rank metrics
    try:
        updated_record = run_dry_train(run_record, gpu_devices)
    except OSError as e:
        print(json.dumps({"error": f"dry-run failed: {e}"}))
        return 1

    # Supervisor._spawn redirects worker stdout to DEVNULL, so the record must
    # be persisted, not printed: run_record.json plus a metrics JSONL row per
    # captured key under $ROGUE_PLAY_DATA/training/runs/{run_id}/, which is
    # what GET /training/runs/{id}/metrics serves.
    try:
        run_dir = _persist_run_outputs(updated_record)
    except (OSError, ValueError) as e:
        print(json.dumps({"error": f"failed to persist run outputs: {e}"}))
        return 1

    # Output the updated run record (also visible in dev runs)
    print(json.dumps({
        "id": job_id,
        "kind": "train",
        "dry_run": True,
        "run_record": updated_record,
        "run_dir": str(run_dir),
    }))
    return 0


def _retain_options(payload: dict) -> dict:
    """Validate the retain payload. Safety-hit paths never come from a job payload."""
    dry_run = payload.get("dry_run", True)
    prune_rejected = payload.get("prune_rejected", False)
    if not isinstance(dry_run, bool) or not isinstance(prune_rejected, bool):
        raise TypeError("dry_run and prune_rejected must be true or false")
    lists = {}
    for key in ("retired_datasets", "pinned"):
        value = payload.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise TypeError(f"{key} must be a list of strings")
        lists[key] = value
    return {"dry_run": dry_run, "prune_rejected": prune_rejected, **lists}


def _run_retain(job_id: str, payload: dict) -> int:
    """Run the §3.2 retention sweeper. ``dry_run`` (the default) touches no file.

    The plan is written to ``$ROGUE_PLAY_DATA/retention/{job_id}.json`` because
    the supervisor discards worker stdout.
    """
    try:
        send_heartbeat(job_id)
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        pass
    try:
        if not _RUN_ID_SAFE.fullmatch(job_id):
            raise ValueError(f"job id {job_id!r} is not a safe file name")
        options = _retain_options(payload)
        result = retention.plan(**options).to_dict()
        report_dir = train_runner.data_root() / "retention"
        report_dir.mkdir(parents=True, exist_ok=True)
        report = report_dir / f"{job_id}.json"
        report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except (OSError, StorageError, ValueError, TypeError) as exc:
        print(json.dumps({"error": f"retain failed: {exc}"}))
        return 1
    print(json.dumps({"id": job_id, "kind": "retain", "dry_run": result["dry_run"],
                      "executed": result["executed"], "action_count": result["action_count"],
                      "report": str(report)}))
    return 0


def _persist_run_outputs(updated_record: dict) -> Path:
    """Write run_record.json and metrics.jsonl under the run's data directory."""
    run_id = str(updated_record.get("run_id") or "")
    if not _RUN_ID_SAFE.fullmatch(run_id):
        raise ValueError(f"run_id {run_id!r} is not a safe directory name")
    run_dir = train_runner.data_root() / "training" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_record.json").write_text(
        json.dumps(updated_record, indent=2) + "\n", encoding="utf-8")
    metrics = {key: updated_record[key] for key in _METRIC_KEYS if key in updated_record}
    ts = datetime.now(UTC).isoformat()
    with open(run_dir / "metrics.jsonl", "a", encoding="utf-8") as handle:
        handle.writelines(json.dumps({
            "run_id": run_id,
            "step": 0,
            "key": key,
            "value": value,
            "ts": ts,
            "gpu_id": None,
        }) + "\n" for key, value in metrics.items())
    return run_dir
