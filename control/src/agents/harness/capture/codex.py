"""Codex capture (``src-tauri/src/harness/codex.rs``).

Rollouts live under ``~/.codex/sessions/YYYY/MM/DD/*.jsonl``; the ``session_meta`` line in the
first 16 names the workspace (``cwd``) and the session. Only assistant ``output_text`` blocks
are captured, recorded as agent ``chat``. Spend comes from the ``token_count`` lines.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.providers import values as v
from src.agents.providers.spend.codex import codex_measured_turns
from src.agents.providers.spend.turns import record_harness_turn_usage
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 500
META_LINES = 16


def transcript_paths(sessions_root: str) -> list[str]:
    paths = []
    for year in files.entries(sessions_root):
        for month in files.entries(year):
            for day in files.entries(month):
                paths.extend(p for p in files.entries(day) if v.extension(p) == "jsonl")
    return paths


def _head_lines(path: str, count: int) -> list[str | None]:
    """``BufReader::lines().take(count)``; a line that is not UTF-8 is ``None``."""
    out: list[str | None] = []
    try:
        with open(path, "rb") as handle:
            while len(out) < count:
                raw = handle.readline()
                if not raw:
                    break
                if raw.endswith(b"\n"):
                    raw = raw[:-1]
                    if raw.endswith(b"\r"):
                        raw = raw[:-1]
                try:
                    out.append(raw.decode("utf-8"))
                except UnicodeDecodeError:
                    out.append(None)
    except (OSError, ValueError):
        return []
    return out


def transcript_metadata(path: str) -> tuple[str, str] | None:
    """``(cwd, session_id)`` from the first ``session_meta`` line that has both."""
    for line in _head_lines(path, META_LINES):
        if line is None:
            continue
        try:
            value = v.loads(line)
        except ValueError:
            continue
        if v.as_str(v.get(value, "type")) != "session_meta":
            continue
        payload = v.get(value, "payload")
        cwd, session_id = v.as_str(v.get(payload, "cwd")), v.as_str(v.get(payload, "session_id"))
        if cwd is not None and session_id is not None:
            return cwd, session_id
    return None


def latest_codex_transcript(sessions_root: str, workspace: str, disk_session_id: str | None) -> str | None:
    wanted = files.lossy(workspace)

    def candidates():
        for path in transcript_paths(sessions_root):
            meta = transcript_metadata(path)
            if meta is None:
                continue
            cwd, session_id = meta
            if cwd != wanted or (disk_session_id is not None and disk_session_id != session_id):
                continue
            stamp = files.mtime(path)
            if stamp is not None:
                yield stamp, path

    return files.newest(candidates())


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines, trimmed=False):
        if v.as_str(v.get(value, "type")) != "response_item":
            continue
        payload = v.get(value, "payload")
        if payload is None:
            continue
        if v.as_str(v.get(payload, "type")) != "message" or v.as_str(v.get(payload, "role")) != "assistant":
            continue
        content = v.get(payload, "content")
        if not isinstance(content, list):
            continue
        parts = [v.as_str(v.get(item, "text")) for item in content
                 if v.as_str(v.get(item, "type")) == "output_text"]
        text = "\n\n".join(p for p in parts if p is not None)
        if trim(text):
            texts.append(text)
    return texts


def capture_codex_session(hub: Hub, cx: Capture, workspace: str, disk_session_id: str | None,
                          hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "codex", workspace, disk_session_id)
    if session_id is None:
        return outcome()
    return capture_codex_session_from(cx.codex_sessions(), hub, cx, files.canonicalize(workspace),
                                      session_id, hub_session_id)


def capture_codex_session_from(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                               disk_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_codex_transcript(sessions_root, workspace, disk_session_id)
    if path is None:
        return outcome()
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "codex", "chat", hub_session_id, texts, workspace)
    for turn in codex_measured_turns(Path(path), TAIL_LINES):
        record_harness_turn_usage(hub, hub_session_id, turn)
    return outcome(True, len(texts), captured)
