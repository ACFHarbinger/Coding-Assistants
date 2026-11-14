"""Training HTTP adapter for metrics.

Provides:
- GET /training/runs/{id}/metrics: Serve metrics JSONL for a training run
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from src.artlab.jobs import JobError

# Path pattern: /training/runs/{id}/metrics
_METRICS_PATH = re.compile(r"^/training/runs/([a-f0-9]{32})/metrics$")


def handle(handler, method, path):
    """Handle training routes.

    Args:
        handler: The request handler
        method: HTTP method
        path: The request path

    Returns:
        True if the request was handled, False otherwise
    """
    if method != "GET":
        return False

    match = _METRICS_PATH.fullmatch(path)
    if not match:
        return False

    run_id = match.group(1)

    # Metrics are stored under $ROGUE_PLAY_DATA/training/runs/{id}/metrics.jsonl
    base = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    if not base:
        base = os.path.expanduser("~/RoguePlay-Data")

    metrics_path = Path(base) / "training" / "runs" / run_id / "metrics.jsonl"

    if not metrics_path.is_file():
        handler._send(404, {"ok": False, "error": f"Metrics not found for run {run_id}"})
        return True

    try:
        content = metrics_path.read_text(encoding="utf-8")
        # Send as text/plain for JSONL
        handler.send_response(200)
        handler.send_header("Content-Type", "application/x-ndjson")
        handler.send_header("Cache-Control", "no-cache")
        handler.end_headers()
        handler.wfile.write(content.encode("utf-8"))
        return True
    except OSError as e:
        handler._send(500, {"ok": False, "error": f"Failed to read metrics: {e}"})
        return True
