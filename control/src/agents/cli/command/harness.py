"""``ca harness capture`` (``command/harness.rs`` and ``harness/mod.rs``).

The CLI reads the four on-disk transcript formats itself, as the Rust CLI does (it does not link
the desktop's capture adapters), and records new assistant text through the store's
``record_harness_capture`` dedup path, so a headless capture and the desktop poll agree.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.agents.cli.errors import CliError
from src.agents.cli.output import print_pretty
from src.agents.harness.capture.record import record_harness_capture
from src.agents.serde_json import SerdeError, from_str
from src.agents.store.text import trim


def home_dir(env) -> Path:
    return Path(env.get("HOME", "."))


def recent_json_lines(path: Path, tail_lines: int) -> list[object]:
    """The last ``tail_lines`` lines that parse as JSON (unreadable or non-UTF-8 file: none)."""
    try:
        raw = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    lines = _rust_lines(raw)
    out = []
    for line in lines[max(0, len(lines) - tail_lines):]:
        try:
            out.append(from_str(trim(line)))
        except SerdeError:
            continue
    return out


def _rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``, drop one trailing ``\\r`` per line and a final empty line."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def _newest(candidates) -> Path | None:
    """``max_by_key(modified)``: the last of equal maxima wins, as in Rust."""
    best: tuple[int, Path] | None = None
    for path in candidates:
        try:
            modified = os.stat(path).st_mtime_ns
        except OSError:
            continue
        if best is None or modified >= best[0]:
            best = (modified, path)
    return None if best is None else best[1]


def _entries(directory: Path) -> list[Path]:
    try:
        return [Path(entry.path) for entry in os.scandir(directory)]
    except OSError:
        return []


def _get(value: object, key: str) -> object:
    return value.get(key) if isinstance(value, dict) else None


def _canonical(workspace: Path) -> Path:
    try:
        return Path(os.path.realpath(workspace, strict=True))
    except OSError:
        return workspace


# -- Grok TUI: ~/.grok/sessions/<percent-encoded-abs-workspace>/<session>/chat_history.jsonl


def grok_encode_workspace(workspace: Path) -> str:
    safe = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_."
    return "".join(chr(b) if b in safe else f"%{b:02X}" for b in os.fsencode(str(workspace)))


def grok_transcript_path(sessions_root: Path, workspace: Path, disk_session: str | None) -> Path | None:
    root = sessions_root / grok_encode_workspace(workspace)
    if disk_session is not None:
        candidate = root / disk_session / "chat_history.jsonl"
        if candidate.is_file():
            return candidate
    return _newest(d / "chat_history.jsonl" for d in _entries(root) if d.is_dir())


def grok_assistant_texts(path: Path) -> list[str]:
    out = []
    for value in recent_json_lines(path, 200):
        content = _get(value, "content")
        if _get(value, "type") == "assistant" and isinstance(content, str) and content.strip():
            out.append(content)
    return out


# -- Claude Code: ~/.claude/projects/<workspace-with-slashes-as-dashes>/<session>.jsonl


def claude_encode_workspace(workspace: Path) -> str:
    return str(workspace).replace("/", "-")


def claude_transcript_path(projects_dir: Path, workspace: Path, disk_session: str | None) -> Path | None:
    directory = projects_dir / claude_encode_workspace(workspace)
    if disk_session is not None:
        candidate = directory / f"{disk_session}.jsonl"
        if candidate.is_file():
            return candidate
    return _newest(p for p in _entries(directory) if p.suffix == ".jsonl" and p.name != ".jsonl")


def _joined_text(content: object, item_type: str) -> str | None:
    if not isinstance(content, list):
        return None
    texts = [item["text"] for item in content
             if _get(item, "type") == item_type and isinstance(_get(item, "text"), str)]
    text = "\n\n".join(texts)
    return text if text.strip() else None


def claude_assistant_texts(path: Path) -> list[str]:
    out = []
    for value in recent_json_lines(path, 500):
        if _get(value, "type") != "assistant":
            continue
        text = _joined_text(_get(_get(value, "message"), "content"), "text")
        if text is not None:
            out.append(text)
    return out


# -- Codex: ~/.codex/sessions/YYYY/MM/DD/*.jsonl, matched by session_meta.cwd


def codex_transcript_paths(sessions_root: Path) -> list[Path]:
    paths: list[Path] = []
    for year in _entries(sessions_root):
        for month in _entries(year):
            for day in _entries(month):
                paths.extend(p for p in _entries(day) if p.suffix == ".jsonl" and p.name != ".jsonl")
    return paths


def codex_transcript_metadata(path: Path) -> tuple[str, str] | None:
    try:
        raw = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    for line in _rust_lines(raw)[:16]:
        try:
            value = from_str(line)
        except SerdeError:
            continue
        if _get(value, "type") != "session_meta":
            continue
        payload = _get(value, "payload")
        cwd, session_id = _get(payload, "cwd"), _get(payload, "session_id")
        if isinstance(cwd, str) and isinstance(session_id, str):
            return cwd, session_id
    return None


def codex_transcript_path(sessions_root: Path, workspace: Path, disk_session: str | None) -> Path | None:
    wanted = str(workspace)

    def matching():
        for path in codex_transcript_paths(sessions_root):
            meta = codex_transcript_metadata(path)
            if meta is None or meta[0] != wanted or (disk_session is not None and disk_session != meta[1]):
                continue
            yield path
    return _newest(matching())


def codex_assistant_texts(path: Path) -> list[str]:
    out = []
    for value in recent_json_lines(path, 500):
        if _get(value, "type") != "response_item":
            continue
        payload = _get(value, "payload")
        if _get(payload, "type") != "message" or _get(payload, "role") != "assistant":
            continue
        text = _joined_text(_get(payload, "content"), "output_text")
        if text is not None:
            out.append(text)
    return out


# -- Antigravity CLI: ~/.gemini/antigravity-cli/brain/<conv-id>/.system_generated/logs/transcript.jsonl


def gemini_transcript_path(brain_dir: Path, disk_session: str | None) -> Path | None:
    def log_of(directory: Path) -> Path:
        return directory / ".system_generated" / "logs" / "transcript.jsonl"
    if disk_session is not None:
        candidate = log_of(brain_dir / disk_session)
        if candidate.is_file():
            return candidate
    return _newest(log_of(d) for d in _entries(brain_dir))


def gemini_assistant_texts(path: Path) -> list[str]:
    out = []
    for value in recent_json_lines(path, 500):
        if _get(value, "source") != "MODEL" and _get(value, "type") != "PLANNER_RESPONSE":
            continue
        content = _get(value, "content")
        if not isinstance(content, str):
            continue
        text = content.strip()
        if text and not text.startswith("```json"):
            out.append(text)
    return out


def capture_harness_session(hub, harness: str, workspace: Path, disk_session: str | None,
                            hub_session: str | None, env) -> dict:
    """``HarnessCaptureOutcome``: the transcript's new assistant texts, recorded once each."""
    home = home_dir(env)
    if harness == "grok":
        agent_id, path = "grok", grok_transcript_path(home / ".grok" / "sessions", _canonical(workspace),
                                                       disk_session)
        reader = grok_assistant_texts
    elif harness == "claude":
        agent_id, path = "claude", claude_transcript_path(home / ".claude" / "projects", workspace, disk_session)
        reader = claude_assistant_texts
    elif harness in ("chat", "codex"):
        agent_id, path = "chat", codex_transcript_path(home / ".codex" / "sessions", _canonical(workspace),
                                                       disk_session)
        reader = codex_assistant_texts
    elif harness in ("gemini", "agy"):
        agent_id, path = "gemini", gemini_transcript_path(home / ".gemini" / "antigravity-cli" / "brain",
                                                          disk_session)
        reader = gemini_assistant_texts
    else:
        raise CliError(f"unknown harness: {harness} (expected grok, claude, chat, or gemini)")
    texts = reader(path) if path is not None else []
    captured = []
    for text in texts:
        record = record_harness_capture(hub, harness, agent_id, hub_session, text, str(workspace))
        if record is not None:
            captured.append(record)
    return {"harness": harness, "transcript_found": path is not None, "scanned": len(texts), "captured": captured}


def run(hub, _home, action, io) -> None:
    _name, m = action
    print_pretty(io.stdout, capture_harness_session(hub, m.get("harness"), Path(m.get("workspace")),
                                                    m.get("disk_session"), m.get("hub_session"), io.env))
