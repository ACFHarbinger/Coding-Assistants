"""What the Claude Channel and Grok leader code reach outside the hub, behind one object.

``Channel()`` is the production wiring. Tests pass a scripted ``spawn``, a fake clock and
``sleep``, ``Deps.offline`` and fake seams, so no terminal, CLI or daemon ever starts.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from src.agents.harness.capture.context import Capture

# spawn(argv, cwd, env) -> pid; raises OSError when the program cannot start.
Spawn = Callable[[Sequence[str], "str | None", Mapping[str, str]], int]


def spawn_detached(argv: Sequence[str], cwd: str | None, env: Mapping[str, str]) -> int:
    """Start a terminal or daemon that outlives the request (``Command::spawn``).

    The child gets its own session and no stdio; a daemon thread reaps it when it exits.
    """
    child = subprocess.Popen(list(argv), cwd=cwd, env=dict(env), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    threading.Thread(target=child.wait, daemon=True).start()
    return child.pid


@dataclass(frozen=True)
class Channel:
    capture: Capture = field(default_factory=Capture)
    spawn: Spawn = spawn_detached
    sleep: Callable[[float], None] = time.sleep
    monotonic: Callable[[], float] = time.monotonic
    own_pid: Callable[[], int] = os.getpid

    @property
    def deps(self):  # noqa: ANN201
        return self.capture.deps

    @property
    def seams(self):  # noqa: ANN201
        return self.capture.seams
