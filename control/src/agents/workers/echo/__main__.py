"""``python -m src.agents.workers.echo``: the worker the protocol tests drive."""

from __future__ import annotations

import os
import sys
import time

from src.agents.workers.protocol import serve
from src.shared.errors import JobError


def _fail(params: object) -> object:
    raise JobError(str(params), 422)


def _crash(params: object) -> object:
    raise RuntimeError("boom at /secret/path")


def _sleep(params: object) -> object:
    time.sleep(float(params))
    return "slept"


def _exit(params: object) -> object:
    sys.stdout.flush()
    os._exit(3)


serve({"echo": lambda params: params, "pid": lambda params: os.getpid(), "fail": _fail,
       "crash": _crash, "sleep": _sleep, "exit": _exit, "nan": lambda params: float("nan")})
