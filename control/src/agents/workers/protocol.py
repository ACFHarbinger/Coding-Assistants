"""The worker side of the protocol in ``src/agents/workers/__init__.py``.

A worker's ``__main__`` builds its handlers and calls ``serve``. A handler takes the request's
``params`` and returns a JSON-able result; it refuses a request by raising
``src.shared.errors.JobError(message, status)``. Any other exception becomes a 500 reply with
the exception's type name only (local paths never leave the worker); the traceback goes to stderr.
"""

from __future__ import annotations

import json
import sys
import traceback
from collections.abc import Callable
from typing import TextIO

from src.shared.errors import JobError

Handler = Callable[[object], object]


def serve(handlers: dict[str, Handler], stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Answer requests until stdin closes."""
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    for line in source:
        if not line.strip():
            continue
        request_id = None
        try:
            try:
                request = json.loads(line)
            except ValueError as exc:
                raise JobError("request is not JSON", 400) from exc
            request_id = request.get("id") if isinstance(request, dict) else None
            if not isinstance(request, dict) or not isinstance(request.get("method"), str):
                raise JobError("request must be an object with a method", 400)
            handler = handlers.get(request["method"])
            if handler is None:
                raise JobError(f"unknown method {request['method']!r}", 404)
            reply = {"id": request_id, "result": handler(request.get("params"))}
        except JobError as exc:
            reply = {"id": request_id, "error": {"message": str(exc), "status": exc.status}}
        except Exception as exc:  # noqa: BLE001 — reply instead of dying
            traceback.print_exc(file=sys.stderr)
            reply = {"id": request_id, "error": {"message": f"worker error ({type(exc).__name__})", "status": 500}}
        try:
            text = json.dumps(reply, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            text = json.dumps({"id": request_id, "error": {
                "message": f"result is not JSON ({type(exc).__name__})", "status": 500}})
        sink.write(text + "\n")
        sink.flush()
