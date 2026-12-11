"""``ca inbox watch`` (``io/mod.rs``): stream an agent's pending messages as JSONL.

Each pending message is marked ``acked`` and printed as one compact line; a wake whose message was
delivered becomes ``delivered``. Human-gated wakes (and their messages) wait unless
``--accept-gated``. With ``--forward`` every line also goes to that program's stdin.
"""

from __future__ import annotations

import subprocess
import sys
import time

from src.agents.cli.errors import CliError
from src.agents.cli.output import compact_sorted, println
from src.agents.store import messages, sync_lock, wakes

FORWARD_GRACE = 5.0  # seconds a forwarder gets to exit after EOF


def run(hub, _home, action, io, rounds: int | None = None) -> None:
    _name, m = action
    agent, interval_ms, accept_gated = m.get("agent"), m.get("interval_ms"), bool(m.get("accept_gated"))
    if interval_ms == 0:
        raise CliError("--interval-ms must be greater than zero")
    sync_lock.ensure_mutable(hub.data_dir)
    forward_args = list(m.get("forward_args") or [])
    child = None
    if m.get("forward") is not None:
        child = subprocess.Popen([m.get("forward"), *forward_args], stdin=subprocess.PIPE, text=True)
    elif forward_args:
        raise CliError("--forward-arg requires --forward")

    try:
        _watch(hub, agent, interval_ms, accept_gated, child, io, rounds)
    finally:
        if child is not None:
            _close_forwarder(child)


def _close_forwarder(child: subprocess.Popen) -> None:
    """End of the watch: the forwarder sees EOF on stdin, as when Rust drops the pipe.

    Rust leaves the child running; here it gets ``FORWARD_GRACE`` seconds to exit, then is
    terminated, so no forwarder outlives the command.
    """
    try:
        if child.stdin is not None:
            child.stdin.close()
    except OSError:
        pass  # the forwarder already went away
    try:
        try:
            child.wait(timeout=FORWARD_GRACE)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=FORWARD_GRACE)
    except BaseException:  # a timeout again, or a second Ctrl-C while waiting
        child.kill()
        child.wait()
        if not isinstance(sys.exc_info()[1], subprocess.TimeoutExpired):
            raise


def _sleep(seconds: float) -> None:
    """The poll pause (tests replace this one, not ``time.sleep``, which ``Popen.wait`` also uses)."""
    time.sleep(seconds)


def _watch(hub, agent, interval_ms, accept_gated, child, io, rounds) -> None:
    def emit(value: dict) -> None:
        line = compact_sorted(value)
        println(io.stdout, line)
        if child is not None and child.stdin is not None:
            child.stdin.write(line + "\n")
            child.stdin.flush()

    emit({"type": "ready", "agent": agent, "interval_ms": interval_ms, "accept_gated": accept_gated})
    done = 0
    while rounds is None or done < rounds:
        done += 1
        pending_wakes = wakes.list_wakes(hub, agent, True)
        delivered: list[str] = []
        for message in messages.list_messages(hub, agent, "pending"):
            gated = any(w["message_id"] == message["id"] and w["requires_human_gate"] for w in pending_wakes)
            if gated and not accept_gated:
                continue
            acked = messages.set_message_status(hub, message["id"], "acked")
            delivered.append(acked["id"])
            emit({"type": "message", "agent": agent, "message": acked})
        for wake in pending_wakes:
            if wake["requires_human_gate"] and not accept_gated:
                continue
            if wake["message_id"] is not None and wake["message_id"] not in delivered:
                continue
            wakes.set_wake_status(hub, wake["id"], "delivered")
        _sleep(interval_ms / 1000)
