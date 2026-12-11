"""Run one OS tool with an explicit argv, never a shell (``crates/hub/src/os_tool/exec.rs``).

stdin is ``/dev/null``; stdout and stderr are captured and cut to 2048 characters plus ``…``.
Output that is not UTF-8 reads as empty, as ``read_to_string`` leaves it. After the timeout the
child is killed and the result is ``timed_out`` with stderr ``timed out``.

One difference from Rust: Rust reads the pipes only after the child exits, so a child that
writes more than a pipe buffer stalls until the timeout. Here the pipes are drained while the
child runs, so such a child finishes.
"""

from __future__ import annotations

import subprocess
import time

from src.agents.providers.values import io_error_text
from src.shared.errors import JobError

DEFAULT_TIMEOUT = 30.0
PREVIEW_CHARS = 2048


def preview(text: str) -> str:
    return text if len(text) <= PREVIEW_CHARS else text[:PREVIEW_CHARS] + "…"


def _text(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return ""


def run(request: dict, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """``run``: ``{exit_code, stdout, stderr, timed_out, duration_ms}``. Callers must have
    allowed the request, or hold a human approval for it."""
    program = request["program"]
    started = time.monotonic()
    try:
        child = subprocess.Popen([program, *request["args"]], cwd=request["cwd"], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as err:
        raise JobError(f"failed to spawn `{program}`: {io_error_text(err)}", 500) from err
    except ValueError as err:  # a NUL in the program, an argument or the cwd
        raise JobError(f"failed to spawn `{program}`: nul byte found in provided data", 500) from err
    try:
        out, err = child.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
        for pipe in (child.stdout, child.stderr):
            if pipe is not None:
                pipe.close()
        return {"exit_code": None, "stdout": "", "stderr": "timed out", "timed_out": True,
                "duration_ms": int((time.monotonic() - started) * 1000)}
    code = child.returncode
    return {
        "exit_code": code if code >= 0 else None,  # a signal has no exit code
        "stdout": preview(_text(out)),
        "stderr": preview(_text(err)),
        "timed_out": False,
        "duration_ms": int((time.monotonic() - started) * 1000),
    }
