"""Stream a spawned CLI child's output onto the event stream (``src-tauri/src/client/stream.rs``).

Each stdout line (newline kept) is an ``agent-event`` ``stream`` event and part of the result;
each stderr line is a ``log`` event. A set token kills the child and fails with
``Task cancelled``; the child is killed too if the caller is interrupted. A child that exits
non-zero fails with ``<label> failed with status: <status>.``, the status in Rust's
``ExitStatus`` words (``exit status: 1``, ``signal: 9 (SIGKILL)``).
"""

from __future__ import annotations

import queue
import signal
import subprocess
import threading

from src.agents.llm._bus import agent_event
from src.agents.llm._wire import is_cancelled
from src.shared.errors import JobError

CANCELLED = "Task cancelled"
CANCEL_POLL = 0.1  # Rust looks every 500 ms


def exit_status_text(returncode: int) -> str:
    """``std::process::ExitStatus``'s ``Display`` on Unix."""
    if returncode >= 0:
        return f"exit status: {returncode}"
    number = -returncode
    try:
        name = signal.Signals(number).name
    except ValueError:
        return f"signal: {number}"
    return f"signal: {number} ({name})"


def _kill(child: subprocess.Popen) -> None:
    if child.poll() is None:
        try:
            child.kill()
        except OSError:
            pass
    try:
        child.wait(5)
    except subprocess.TimeoutExpired:
        pass


def stream_cli_child(child: subprocess.Popen, bus: object, source: str, token: object,
                     fail_label: str) -> str:
    """Read ``child`` to the end and return its stdout. ``child`` must have binary pipes for
    stdout and stderr."""
    if child.stdout is None:
        _kill(child)
        raise JobError("Failed to open stdout", 502)
    if child.stderr is None:
        _kill(child)
        raise JobError("Failed to open stderr", 502)
    stderr = child.stderr

    def pump_stderr() -> None:
        try:
            for raw in iter(stderr.readline, b""):
                try:
                    line = raw.decode("utf-8")
                except UnicodeDecodeError:
                    # read_line fails on invalid UTF-8; Rust's task ends there and drops the
                    # reader, so the child's later stderr writes fail rather than fill the pipe.
                    stderr.close()
                    return
                agent_event(bus, source, "log", line)
        except (OSError, ValueError):
            return

    lines: queue.Queue = queue.Queue()
    stdout = child.stdout

    def pump_stdout() -> None:
        try:
            for raw in iter(stdout.readline, b""):
                lines.put(raw)
        except (OSError, ValueError) as exc:
            lines.put(exc)
        lines.put(None)

    err_thread = threading.Thread(target=pump_stderr, name="llm-cli-stderr", daemon=True)
    out_thread = threading.Thread(target=pump_stdout, name="llm-cli-stdout", daemon=True)
    err_thread.start()
    out_thread.start()
    output: list[str] = []
    try:
        while True:
            if is_cancelled(token):
                raise JobError(CANCELLED, 409)
            try:
                item = lines.get(timeout=CANCEL_POLL)
            except queue.Empty:
                continue
            if item is None:
                break
            if isinstance(item, Exception):
                raise JobError(str(item), 502)
            try:
                line = item.decode("utf-8")
            except UnicodeDecodeError:
                raise JobError("stream did not contain valid UTF-8", 502) from None
            agent_event(bus, source, "stream", line)
            output.append(line)
        returncode = child.wait()
    except BaseException:
        _kill(child)
        raise
    finally:
        for thread in (out_thread, err_thread):
            thread.join(1.0)
        for pipe in (stdout, stderr):
            if not any(t.is_alive() for t in (out_thread, err_thread)):
                pipe.close()
    if returncode == 0:
        return "".join(output)
    raise JobError(f"{fail_label} failed with status: {exit_status_text(returncode)}.", 502)
