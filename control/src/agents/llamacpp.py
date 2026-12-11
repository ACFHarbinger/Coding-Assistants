"""Launch llama.cpp's ``llama-server`` as a job control supervises (``src-tauri/src/llamacpp.rs``).

Rust ran it in a terminal-grid PTY. Here (plan §3) it is a child of control, so it keeps
running after the dashboard window closes; control stops it on shutdown, or when a launch
reuses its ``session_id``. Its stdout and stderr go to
``<data root>/control/llamacpp/<session_id>.log`` (an id that is not a safe file name gets a
cleaned name plus a hash, so ids never share a log).

The model file is only the ``-m`` argument: it is not executed and not read. The argv is
explicit; there is no shell.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from src.agents import paths
from src.agents.harness import processes
from src.agents.providers.values import io_error_text

LLAMA_SERVER_BIN = "llama-server"
LLAMA_SERVER_HOST = "127.0.0.1"

MODEL_REQUIRED = "A model file path is required."
MODEL_NUL = "Model path must not contain NUL."
MODEL_ABSOLUTE = "Model path must be absolute and must not contain '..'."
MODEL_SYMLINK = "Model path must be a regular file, not a symlink."
MODEL_MISSING = "Model file was not found."
MODEL_NOT_FILE = "Model path must be a regular file."
PORT_RANGE = "Port must be an integer from 1 to 65535."
NO_CWD = "No absolute working directory for llama-server."
LLAMA_SERVER_MISSING = "llama-server was not found on PATH. Install llama.cpp's llama-server and try again."
ARGV_REJECTED = "llama.cpp launch only runs llama-server with the validated arguments."
BAD_SESSION = "terminal session id is invalid"

# char::is_whitespace
_WHITE_SPACE = re.compile("[\t\n\x0b\x0c\r \x85\xa0  -     　]*")


class LlamaError(Exception):
    """A refused launch; ``str()`` is Rust's message."""


@dataclass(frozen=True)
class LlamaServerPlan:
    args: list[str]
    cwd: Path
    base_url: str


def validate_port(port: int) -> int:
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise LlamaError(PORT_RANGE)
    return port


def llama_server_args(port: int, model_path: str) -> list[str]:
    """``--host 127.0.0.1 --port <port> -m <model>``. No other flags."""
    return ["--host", LLAMA_SERVER_HOST, "--port", str(port), "-m", model_path]


def _validate_model_path(model_path: str) -> Path:
    if _WHITE_SPACE.fullmatch(model_path):
        raise LlamaError(MODEL_REQUIRED)
    if "\0" in model_path:
        raise LlamaError(MODEL_NUL)
    # `..` is refused before lstat: the kernel would resolve it during lookup.
    if not model_path.startswith("/") or ".." in model_path.split("/"):
        raise LlamaError(MODEL_ABSOLUTE)
    try:
        mode = os.lstat(model_path).st_mode
    except FileNotFoundError:
        raise LlamaError(MODEL_MISSING) from None
    except OSError:
        raise LlamaError(MODEL_NOT_FILE) from None
    if stat.S_ISLNK(mode):
        raise LlamaError(MODEL_SYMLINK)
    if not stat.S_ISREG(mode):
        raise LlamaError(MODEL_NOT_FILE)
    return Path(model_path)


def _is_dir(path: Path) -> bool:
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except (OSError, ValueError):
        return False


def _launch_cwd(workspace: str, model: Path) -> Path:
    if workspace.startswith("/") and _is_dir(Path(workspace)):
        return Path(workspace)
    parent = model.parent
    if parent.is_absolute() and _is_dir(parent):
        return parent
    raise LlamaError(NO_CWD)


def plan_llama_server_launch(model_path: str, port: int, workspace: str) -> LlamaServerPlan:
    port = validate_port(port)
    model = _validate_model_path(model_path)
    cwd = _launch_cwd(workspace, model)
    return LlamaServerPlan(llama_server_args(port, model_path), cwd, f"http://{LLAMA_SERVER_HOST}:{port}")


def _launchable(path: Path) -> bool:
    try:
        mode = os.stat(path).st_mode
    except (OSError, ValueError):
        return False
    return stat.S_ISREG(mode) and mode & 0o111 != 0


def resolve_llama_server_on_path(path_var: str) -> Path:
    """The first absolute ``PATH`` entry holding an executable named exactly ``llama-server``."""
    for entry in path_var.split(":"):
        if not entry.startswith("/"):
            continue
        candidate = Path(entry) / LLAMA_SERVER_BIN
        if _launchable(candidate):
            return candidate
    raise LlamaError(LLAMA_SERVER_MISSING)


def resolve_llama_server() -> Path:
    return resolve_llama_server_on_path(os.environ.get("PATH", ""))


# ---------------------------------------------------------------------------- jobs


@dataclass
class Job:
    session_id: str
    child: processes.Child
    base_url: str
    log: Path

    def to_json(self) -> dict:
        returncode = self.child.returncode
        return {"sessionId": self.session_id, "baseUrl": self.base_url, "pid": self.child.pid,
                "running": returncode is None, "exitCode": returncode, "log": str(self.log)}


_JOBS: dict[str, Job] = {}
_LOCK = threading.Lock()
# Serialises launches, so two launches of one session id cannot both spawn and leave one
# child outside ``_JOBS``.
_LAUNCH = threading.Lock()


def _stop(job: Job, grace: float = processes.STOP_GRACE) -> None:
    if job.child.popen.poll() is None:
        try:
            job.child.popen.terminate()
        except OSError:
            pass
        if job.child.wait_exit(grace) is None:
            try:
                job.child.popen.kill()
            except OSError:
                pass
            job.child.wait_exit(grace)


def _log_name(session_id: str) -> str:
    """``<id>.log`` when the id is already a safe file name; otherwise the cleaned id plus
    ``+`` and a hash of the id, so two ids never share a log (``+`` is never in a plain name)."""
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id)[:120]
    if safe == session_id and safe not in ("", ".", ".."):
        return f"{safe}.log"
    digest = hashlib.sha256(session_id.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return f"{safe}+{digest}.log"


def _log_path(session_id: str) -> Path:
    return paths.data_root() / "control" / "llamacpp" / _log_name(session_id)


def launch_llamacpp_server(session_id: str, model_path: str, port: int, workspace: str, program: str,
                           args: list[str]) -> dict:
    """Start ``llama-server``; ``LlamaCppLaunchOutcome`` ``{sessionId, baseUrl}``.

    ``program`` must be the literal name ``llama-server`` and ``args`` exactly the planned
    argv; the process image is the absolute ``PATH`` match."""
    if not session_id or "\0" in session_id:
        raise LlamaError(BAD_SESSION)
    plan = plan_llama_server_launch(model_path, port, workspace)
    if program != LLAMA_SERVER_BIN or args != plan.args:
        raise LlamaError(ARGV_REJECTED)
    resolved = resolve_llama_server()
    if resolved.name != LLAMA_SERVER_BIN:
        raise LlamaError(LLAMA_SERVER_MISSING)
    with _LAUNCH:
        with _LOCK:
            previous = _JOBS.pop(session_id, None)
        if previous is not None:  # pty_spawn kills the session it replaces
            _stop(previous)
        log = _log_path(session_id)
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "ab") as out:
                popen = subprocess.Popen([str(resolved), *plan.args], cwd=plan.cwd, stdin=subprocess.DEVNULL,
                                         stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as err:
            raise LlamaError(f"failed to spawn {resolved}: {io_error_text(err)}") from err
        child = processes.track(popen, "llamacpp")
        with _LOCK:
            _JOBS[session_id] = Job(session_id, child, plan.base_url, log)
    return {"sessionId": session_id, "baseUrl": plan.base_url}


def list_jobs() -> list[dict]:
    with _LOCK:
        jobs = sorted(_JOBS.values(), key=lambda job: job.session_id)
    return [job.to_json() for job in jobs]


def stop_job(session_id: str) -> dict | None:
    """Stop and forget one job; None when no job has that id."""
    with _LOCK:
        job = _JOBS.pop(session_id, None)
    if job is None:
        return None
    _stop(job)
    return job.to_json()


def stop_all() -> None:
    with _LOCK:
        jobs = list(_JOBS.values())
        _JOBS.clear()
    for job in jobs:
        _stop(job)
