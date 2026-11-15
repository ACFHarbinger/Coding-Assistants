"""A persistent JSON-lines subprocess bridge to the pipeline's LeasePool."""

from __future__ import annotations

import json
import os
import selectors
import subprocess
import sys
from pathlib import Path

from src.artlab.jobs import repo_root


class BrokerError(RuntimeError):
    """GPU allocation or broker communication failed; no unsafe fallback."""


def pipeline_command() -> list[str]:
    """The pipeline package is ``pipeline.src``, run from the repository root."""
    python = os.environ.get("ROGUE_PLAY_PIPELINE_PYTHON")
    if not python:
        venv = repo_root() / "pipeline/.venv/bin/python"
        python = str(venv) if venv.exists() else sys.executable
    return [python, "-m", "pipeline.src"]


def worker_environment(database: Path, *, job_token: str | None = None,
                       control_url: str | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["ROGUE_PLAY_JOB_DB"] = str(database)
    env["PYTHONPATH"] = str(repo_root()) + os.pathsep + env.get("PYTHONPATH", "")
    if job_token:
        env["ROGUE_PLAY_JOB_TOKEN"] = job_token
    else:
        env.pop("ROGUE_PLAY_JOB_TOKEN", None)
    if control_url:
        env["ROGUE_PLAY_CONTROL_URL"] = control_url
    return env


class GpuBroker:
    """Start lazily. A broken broker never restarts over possibly live GPU workers."""

    def __init__(self, database: Path, *, command=None, timeout: float = 5):
        self.command = command or [*pipeline_command(), "gpu-broker"]
        self.env = worker_environment(database)
        self.timeout = timeout
        self.process = None
        self.broken = False

    def call(self, operation: str, **args) -> dict:
        if self.broken:
            raise BrokerError("GPU broker unavailable; restart the supervisor after workers exit")
        try:
            if self.process is None:
                self.process = subprocess.Popen(
                    self.command, env=self.env, cwd=repo_root() / "pipeline",
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, bufsize=1, start_new_session=True,
                )
            self.process.stdin.write(json.dumps({"op": operation, **args}) + "\n")
            self.process.stdin.flush()
            with selectors.DefaultSelector() as selector:
                selector.register(self.process.stdout, selectors.EVENT_READ)
                if not selector.select(self.timeout):
                    raise TimeoutError("GPU broker timeout")
            line = self.process.stdout.readline()
            result = json.loads(line)
            if not isinstance(result, dict) or "ok" not in result:
                raise ValueError("invalid broker response")
        except (OSError, ValueError, TimeoutError) as exc:
            self.broken = True
            raise BrokerError("GPU broker communication failed") from exc
        if not result.get("ok"):
            raise BrokerError(result.get("error", "GPU request refused"))
        return result["result"]

    def close(self) -> None:
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()
