"""Long-lived web-app harnesses.

A web harness is a local HTTP server embedded in the desktop dashboard, not a PTY. DeepSeek's
official ``dsh --profile web`` is the first one: startup prints ``dsh web: <tokenized url>``
and ``--no-open`` keeps the OS browser closed so the grid can open that URL.

One server is reused per ``(harness, workspace)``. Control owns the process (plain pipes, in
the harness child registry) and stops it with the other children. The API key is passed only
in the child environment.
"""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from src.agents.harness import ids, processes, surface
from src.agents.harness.deepseek_spawn import (
    DSH_WEB_HOST,
    child_env,
    deepseek_web_spawn_args,
    dsh_command,
    parse_dsh_web_port,
    parse_dsh_web_url,
)
from src.agents.providers.values import io_error_text
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

WEB_LAUNCH_TIMEOUT = 25.0
NO_URL = (
    "dsh web did not print a `dsh web:` URL. Install @deepseek-ai/dsh, or build "
    "vendor/deepseek-harness (`pnpm install && pnpm run build`) so the web frontend exists."
)

_LOCK = threading.Lock()
_RUNNING: dict[str, tuple[processes.Child, dict]] = {}


def _key(harness: str, workspace: str) -> str:
    return f"{harness}\n{workspace}"


def _require_web(harness: str) -> str:
    parsed = ids.parse(harness)
    if not surface.is_web_app(parsed):
        raise JobError(f"{harness} is a {surface.surface_label(surface.surface(parsed))} harness, not a web app")
    return parsed


def _session(harness: str, workspace: str, url: str, pid: int | None) -> dict:
    port = parse_dsh_web_port(url) or 0
    if port == 0:
        detail = "DeepSeek web app is serving on loopback"
    else:
        detail = f"DeepSeek web app on http://{DSH_WEB_HOST}:{port}"
    return {"harness": harness, "workspace": workspace, "url": url, "port": port, "pid": pid,
            "detail": detail}


def _reap(child: processes.Child) -> None:
    stream = child.popen.stdout
    if stream is not None:
        try:
            stream.close()
        except OSError:
            pass
    try:
        child.popen.kill()
    except OSError:
        pass
    child.wait_exit(1.0)


def _alive(session: dict) -> bool:
    pid = session.get("pid")
    return isinstance(pid, int) and processes.is_pid_running(pid)


def _read_launch_url(child: processes.Child, timeout: float) -> str:
    stream = child.popen.stdout
    if stream is None:
        raise JobError("dsh web produced no stdout")
    found = threading.Event()
    url_box: list[str] = []
    combined: list[str] = []

    def reader() -> None:
        try:
            for raw in iter(stream.readline, b""):
                line = raw.decode("utf-8", "replace")
                if not found.is_set():
                    combined.append(line)
                    url = parse_dsh_web_url("".join(combined))
                    if url is not None:
                        url_box.append(url)
                        found.set()
        except (OSError, ValueError):
            pass
        finally:
            found.set()

    threading.Thread(target=reader, name=f"dsh-web-stdout-{child.pid}", daemon=True).start()
    if not found.wait(timeout):
        _reap(child)
        raise JobError(NO_URL)
    if url_box:
        return url_box[0]
    tail = child.stderr.decode("utf-8", "replace")
    code = child.returncode
    status = f" ({code})" if code is not None else ""
    raise JobError(f"dsh web exited{status} before printing a URL. {tail}".rstrip())


def start(harness: str, workspace: str) -> dict:
    """Start (or reuse) the official web harness for ``workspace``."""
    parsed = _require_web(harness)
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    key = _key(parsed, workspace)
    with _LOCK:
        running = _RUNNING.get(key)
        if running is not None:
            child, session = running
            if _alive(session):
                return dict(session)
            _reap(child)
            del _RUNNING[key]

    if parsed != "deepseek":
        raise JobError(f"{parsed} is marked as a web app but has no launch argv yet")
    program, prefix = dsh_command()
    args = [*prefix, *deepseek_web_spawn_args(0)]
    try:
        child = processes.spawn_explicit_owned(
            program, workspace, args, label="dsh-web", extra_env=child_env(), stdout=subprocess.PIPE,
        )
    except OSError as err:
        raise JobError(
            f"DeepSeek web harness unavailable: could not start {program} ({io_error_text(err)}). "
            "Install @deepseek-ai/dsh or build vendor/deepseek-harness."
        ) from None
    try:
        url = _read_launch_url(child, WEB_LAUNCH_TIMEOUT)
    except JobError:
        _reap(child)
        raise
    session = _session(parsed, workspace, url, child.pid)
    with _LOCK:
        existing = _RUNNING.get(key)
        if existing is not None and _alive(existing[1]):
            _reap(child)
            return dict(existing[1])
        if existing is not None:
            _reap(existing[0])
        _RUNNING[key] = (child, session)
    return dict(session)


def status(harness: str, workspace: str) -> dict | None:
    parsed = _require_web(harness)
    key = _key(parsed, workspace)
    with _LOCK:
        running = _RUNNING.get(key)
        if running is None:
            return None
        child, session = running
        if not _alive(session):
            _reap(child)
            del _RUNNING[key]
            return None
        return dict(session)


def stop(harness: str, workspace: str) -> dict:
    parsed = _require_web(harness)
    key = _key(parsed, workspace)
    with _LOCK:
        running = _RUNNING.pop(key, None)
    if running is not None:
        _reap(running[0])
    return {}


def checkout_hint() -> Path:
    return Path("vendor/deepseek-harness")
