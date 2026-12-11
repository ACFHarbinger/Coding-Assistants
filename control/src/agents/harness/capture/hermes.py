"""Hermes Agent capture (``src-tauri/src/harness/hermes.rs``).

Runs ``hermes sessions export --format jsonl --session-id <id> <file>`` and captures each
session's assistant messages with non-blank string ``content`` (the ``reasoning`` field is never
read). The ``--usage-file`` reports under ``<data root>/hermes-usage`` are recorded first, even
when the export then fails.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.providers import values as v
from src.agents.providers.spend.hermes import record_hermes_session_usage
from src.agents.store.hub import Hub
from src.agents.store.text import rust_lines, trim
from src.shared.errors import JobError

EXPORT_TIMEOUT = 60.0
TAIL_MESSAGES = 200


class ExportError(JobError):
    """The export did not produce a transcript; ``str()`` is Rust's error text."""

    def __init__(self, message: str) -> None:
        super().__init__(message, 502)


def assistant_texts_from_export(stdout: str, tail_messages: int) -> list[str]:
    """Assistant texts of every session line, each session's last ``tail_messages`` messages."""
    texts = []
    for line in rust_lines(stdout):
        line = trim(line)
        if not line:
            continue
        try:
            session = v.loads(line)
        except ValueError:
            continue
        messages = v.get(session, "messages")
        if not isinstance(messages, list):
            continue
        for message in messages[max(len(messages) - tail_messages, 0):]:
            if v.as_str(v.get(message, "role")) != "assistant":
                continue
            content = v.as_str(v.get(message, "content"))
            if content is not None and trim(content):
                texts.append(content)
    return texts


def export_session_text(cx: Capture, session_id: str) -> str:
    """Run the export into a temp file and return its text (60 s timeout)."""
    if cx.hermes_export is not None:
        return cx.hermes_export(session_id)
    millis = int(cx.deps.clock() * 1000)
    out_path = os.path.join(tempfile.gettempdir(), f"hermes-capture-{os.getpid()}-{millis}.jsonl")
    program = cx.deps.which("hermes")
    argv = [str(program) if program is not None else "hermes", "sessions", "export", "--format", "jsonl",
            "--session-id", session_id, out_path]
    try:
        ran = cx.deps.run(argv, timeout=EXPORT_TIMEOUT, capture_stderr=True, max_lines=10**9)
    except OSError as err:
        raise ExportError(f"could not run `hermes sessions export`: {v.io_error_text(err)}") from err
    if ran.timed_out:
        raise ExportError("hermes sessions export timed out")
    if ran.returncode != 0:
        _remove(out_path)
        detail = trim(ran.stderr)[:200]
        raise ExportError(f"`hermes sessions export` failed: {detail}")
    try:
        text = Path(out_path).read_bytes().decode("utf-8")
    except OSError as err:
        raise ExportError(f"cannot read hermes export: {v.io_error_text(err)}") from err
    except UnicodeDecodeError as err:
        raise ExportError("cannot read hermes export: stream did not contain valid UTF-8") from err
    _remove(out_path)
    return text


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def capture_hermes_session(hub: Hub, cx: Capture, workspace: str, hermes_session_id: str | None,
                           hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "hermes", workspace, hermes_session_id)
    if session_id is None:
        return outcome()
    return capture_hermes_session_from(hub, cx, files.canonicalize(workspace), session_id, hub_session_id)


def capture_hermes_session_from(hub: Hub, cx: Capture, workspace: str, session_id: str,
                                hub_session_id: str | None) -> dict:
    key = files.lossy(workspace)
    if cx.seams.get_harness_session(hub, "hermes", key) is None:
        cx.seams.register_harness_session(hub, "hermes", key, session_id, None)
    try:
        export: str | ExportError = export_session_text(cx, session_id)
    except ExportError as err:
        export = err
    return capture_with_export(hub, workspace, session_id, hub_session_id, cx.hermes_usage_dir(), export)


def capture_with_export(hub: Hub, workspace: str, session_id: str, hub_session_id: str | None,
                        usage_dir: str, export: str | ExportError) -> dict:
    """Record the usage reports, then raise the export's error or capture its text."""
    record_hermes_session_usage(hub, hub_session_id, Path(usage_dir), session_id)
    if isinstance(export, ExportError):
        raise export
    texts = assistant_texts_from_export(export, TAIL_MESSAGES)
    captured = record_texts(hub, "hermes", "hermes", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
