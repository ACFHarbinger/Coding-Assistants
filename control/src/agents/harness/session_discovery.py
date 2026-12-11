"""Newest-session lookups for the bridges (lane WIRE-SEAMS).

The Rust ``latest_<harness>_session_id`` functions of ``crates/hub/src/bridge/*`` that the
relaunch core calls through ``bridges``: Codex (``channels/chat/mod.rs``), Muse, Cursor, Vibe,
Qwen, Kimi and Hermes, plus ``vibe_logs_root`` and ``kill_managed_agy_process``
(``channels/gemini/relaunch.rs``). Grok and Gemini live in ``discovery``.

Every lookup reads the environment when it is called (as Rust does, so a test's temp ``HOME``
applies) and never raises: an unreadable directory or file is "no session". ``capture`` has its
own finders (``Capture.*`` read an injected ``Deps``); these are the ones the Rust bridge used,
with their own tie and error rules, so they are not shared.

``wire`` installs these into ``bridges`` when control starts (``src.agents.seam_wiring``).
"""

from __future__ import annotations

import os
import signal
import subprocess
import tempfile
import time

from src.agents.harness import hermes_spawn
from src.agents.harness.capture import codex as capture_codex
from src.agents.harness.capture import files
from src.agents.harness.capture.dirnames import cursor_dir_name, qwen_dir_name
from src.agents.providers import values as v
from src.agents.serde_json import loads, loads_bytes
from src.agents.settings.harness_ids import kimi_executable
from src.agents.store.text import rust_lines, trim

CANDIDATE_CAP = 200
MAX_VISITED_DIRS = 2000
HEAD_BYTES = 64 * 1024
KILL_GRACE = 0.15
KILL_SETTLE = 0.05
I32_MAX = 2**31 - 1


def _home() -> str:
    """``std::env::var("HOME").unwrap_or(".")``."""
    return os.environ.get("HOME", ".")


def _is_dir(path: str) -> bool:
    return files.is_dir(path)


def _canonical(path: str) -> str | None:
    """``Path::canonicalize().ok()``."""
    try:
        return files.lossy(os.path.realpath(path, strict=True))
    except (OSError, ValueError):
        return None


def workspace_matches(recorded: str, workspace: str) -> bool:
    """``workspace_matches`` of ``bridge/muse.rs``, ``vibe.rs`` and ``kimi.rs`` (one body in Rust,
    copied three times): the literal path, then the canonical workspace, then the canonical
    recorded path."""
    if recorded == files.lossy(workspace):
        return True
    wanted = _canonical(workspace)
    if wanted is None:
        wanted = files.lossy(workspace)
    if recorded == wanted:
        return True
    return _canonical(recorded) == wanted


def _newest_first(entries: list[tuple[int, object]]) -> list[object]:
    """``sort_by_key(modified)`` then ``.rev()``: newest first, and of equal times the later entry."""
    return [item for _, item in sorted(entries, key=lambda pair: pair[0])][::-1]


# ---------------------------------------------------------------------------- Codex


def codex_sessions_dir() -> str:
    return os.path.join(_home(), ".codex", "sessions")


def _same_workspace(recorded: str, selected: str) -> bool:
    """Canonical equality when both paths exist, else the literal comparison."""
    first, second = _canonical(recorded), _canonical(selected)
    if first is not None and second is not None:
        return first == second
    return files.lossy(recorded) == files.lossy(selected)


def latest_codex_thread_id_from(sessions_root: str, workspace: str) -> str | None:
    """``latest_codex_thread_id_from``. The first of equal times wins, and a transcript whose
    metadata cannot be read ends the whole search with None (Rust ``?`` inside the loop)."""
    best: tuple[int, str] | None = None
    for path in capture_codex.transcript_paths(sessions_root):
        found = capture_codex.transcript_metadata(path)
        if found is None:
            continue
        cwd, session_id = found
        if not _same_workspace(cwd, workspace):
            continue
        modified = files.mtime(path)
        if modified is None:
            return None
        if best is None or modified > best[0]:
            best = (modified, session_id)
    return None if best is None else best[1]


def latest_codex_thread_id(workspace: str) -> str | None:
    return latest_codex_thread_id_from(codex_sessions_dir(), workspace)


# ---------------------------------------------------------------------------- Muse


def muse_sessions_root() -> str:
    """``${XDG_DATA_HOME:-$HOME/.local/share}/muse/sessions``; a relative ``XDG_DATA_HOME`` is ignored."""
    raw = os.environ.get("XDG_DATA_HOME")
    base = raw if raw is not None and raw.startswith("/") else os.path.join(_home(), ".local", "share")
    return os.path.join(base, "muse", "sessions")


def _muse_excluded(name: str) -> bool:
    return name.startswith(".") or name in ("tool-outputs", "subagent", "approval-review")


def _named_and_excluded(path: str, excluded) -> bool:  # noqa: ANN001
    """``file_name().and_then(to_str).is_some_and(excluded)``."""
    name = files.file_name(path)
    return name is not None and not v.has_surrogate(name) and excluded(name)


def muse_session_workspace(log_path: str) -> str | None:
    """``payload.record.workspace_root`` of the first identity record in the first 64 KiB."""
    try:
        with open(log_path, "rb") as handle:
            head = handle.read(HEAD_BYTES)
    except (OSError, ValueError):
        return None
    for line in rust_lines(head.decode("utf-8", "replace")):
        line = trim(line)
        if not line or "workspace_root" not in line:
            continue
        try:
            value = loads(line)
        except ValueError:
            continue
        if v.as_str(v.get(value, "payload_type")) not in ("runtime.session.metadata",
                                                           "session.workspace_branch.observed"):
            continue
        root = v.as_str(v.get(v.get(v.get(value, "payload"), "record"), "workspace_root"))
        if root is not None and trim(root):
            return trim(root)
    return None


def latest_muse_session_id_from(sessions_root: str, workspace: str, candidate_cap: int = CANDIDATE_CAP) -> str | None:
    logs: list[tuple[int, str]] = []
    stack = [sessions_root]
    visited = 0
    while stack:
        directory = stack.pop()
        visited += 1
        if visited > MAX_VISITED_DIRS:
            break
        log = files.join(directory, "session.jsonl")
        name = files.file_name(directory)
        if name is not None and not v.has_surrogate(name) and not _muse_excluded(name) and files.is_file(log):
            logs.append((files.mtime(log) or 0, log))
            continue
        stack.extend(path for path in files.entries(directory)
                     if _is_dir(path) and not _named_and_excluded(path, _muse_excluded))
    for log in _newest_first(logs)[:candidate_cap]:
        identity = files.file_name(files.parent(log) or "")
        recorded = muse_session_workspace(log)  # type: ignore[arg-type]
        if identity is not None and recorded is not None and workspace_matches(recorded, workspace):
            return files.lossy(identity)
    return None


def latest_muse_session_id(workspace: str) -> str | None:
    return latest_muse_session_id_from(muse_sessions_root(), workspace)


# ---------------------------------------------------------------------------- Cursor


def cursor_agent_transcripts_dir(workspace: str) -> str:
    return os.path.join(_home(), ".cursor", "projects", cursor_dir_name(workspace), "agent-transcripts")


def latest_cursor_session_id_from(root: str) -> str | None:
    def candidates():
        for directory in files.entries(root):
            if not _is_dir(directory):
                continue
            name = files.file_name(directory)
            if name is None:
                continue
            session_id = files.lossy(name)
            transcript = files.join(directory, f"{session_id}.jsonl")
            if not files.is_file(transcript):
                continue
            stamp = files.mtime(transcript)
            if stamp is not None:
                yield stamp, session_id

    return files.newest(candidates())


def latest_cursor_session_id(workspace: str) -> str | None:
    return latest_cursor_session_id_from(cursor_agent_transcripts_dir(workspace))


# ---------------------------------------------------------------------------- Vibe


def vibe_logs_root() -> str:
    """``${VIBE_HOME:-$HOME/.vibe}/logs/session``; ``VIBE_HOME`` is trimmed and ignored when blank."""
    raw = os.environ.get("VIBE_HOME")
    base = trim(raw) if raw is not None and trim(raw) else os.path.join(_home(), ".vibe")
    return os.path.join(base, "logs", "session")


def _vibe_excluded(name: str) -> bool:
    return name.startswith(".") or name in ("tool-outputs", "subagent")


def _meta_json(session_dir: str) -> object:
    try:
        with open(os.path.join(session_dir, "meta.json"), "rb") as handle:
            return loads_bytes(handle.read())
    except (OSError, ValueError):
        return None


def _meta_text(session_dir: str, *keys: str) -> str | None:
    value = _meta_json(session_dir)
    for key in keys:
        value = v.get(value, key)
    text = v.as_str(value)
    return trim(text) if text is not None and trim(text) else None


def vibe_session_workspace(session_dir: str) -> str | None:
    return _meta_text(session_dir, "environment", "working_directory")


def vibe_session_id(session_dir: str) -> str | None:
    """``meta.json.session_id``: the only valid ``--resume`` token (the directory name is not)."""
    return _meta_text(session_dir, "session_id")


def latest_vibe_session_id_from(sessions_root: str, workspace: str, candidate_cap: int = CANDIDATE_CAP) -> str | None:
    sessions: list[tuple[int, str]] = []
    stack = [sessions_root]
    visited = 0
    while stack:
        directory = stack.pop()
        visited += 1
        if visited > MAX_VISITED_DIRS:
            break
        subdirs: list[tuple[int, str]] = []
        for path in files.entries(directory):
            if not _is_dir(path):
                continue
            name = files.file_name(path)
            if name is not None and not v.has_surrogate(name) and _vibe_excluded(name):
                continue
            messages = files.join(path, "messages.jsonl")
            if files.is_file(messages):
                sessions.append((files.mtime(messages) or 0, path))
            else:
                subdirs.append((files.mtime(path) or 0, path))
        stack.extend(_newest_first(subdirs))  # type: ignore[arg-type]
    for session_dir in _newest_first(sessions)[:candidate_cap]:
        recorded = vibe_session_workspace(session_dir)  # type: ignore[arg-type]
        if recorded is None or not workspace_matches(recorded, workspace):
            continue
        found = vibe_session_id(session_dir)  # type: ignore[arg-type]
        if found is not None:
            return found
    return None


def latest_vibe_session_id(workspace: str) -> str | None:
    return latest_vibe_session_id_from(vibe_logs_root(), workspace)


# ---------------------------------------------------------------------------- Qwen


def qwen_projects_dir() -> str:
    return os.path.join(_home(), ".qwen", "projects")


def latest_qwen_session_id_from(projects_dir: str, workspace: str) -> str | None:
    chats = files.join(projects_dir, qwen_dir_name(workspace), "chats")

    def candidates():
        for path in files.entries(chats):
            if v.extension(path) != "jsonl":
                continue
            stamp = files.mtime(path)
            stem = v.file_stem(files.lossy(path))
            if stamp is not None and stem:
                yield stamp, stem

    return files.newest(candidates())


def latest_qwen_session_id(workspace: str) -> str | None:
    return latest_qwen_session_id_from(qwen_projects_dir(), workspace)


# ---------------------------------------------------------------------------- Kimi


def kimi_home_dir() -> str:
    raw = os.environ.get("KIMI_CODE_HOME")
    if raw is not None and trim(raw):
        return trim(raw)
    return os.path.join(_home(), ".kimi-code")


def kimi_sessions_root() -> str:
    return os.path.join(kimi_home_dir(), "sessions")


def _kimi_summaries(stdout: bytes) -> list[dict] | None:
    """``Vec<KimiSessionSummary>`` as serde reads it (``id`` a string; ``workDir``, ``sessionDir``
    and ``updatedAt`` optional; ``archived`` a bool, false when absent). None when serde refuses."""
    try:
        value = loads_bytes(stdout)
    except ValueError:
        return None
    if not isinstance(value, list):
        return None
    out = []
    for item in value:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            return None
        for key in ("workDir", "sessionDir"):
            if item.get(key) is not None and not isinstance(item[key], str):
                return None
        if item.get("updatedAt") is not None and v.as_u64(item["updatedAt"]) is None:
            return None
        if "archived" in item and not isinstance(item["archived"], bool):
            return None
        out.append(item)
    return out


def list_kimi_sessions(workspace: str) -> list[dict] | None:
    """``kimi session list --json --cwd <workspace>``; None when it cannot run or answers badly."""
    try:
        done = subprocess.run([kimi_executable(), "session", "list", "--json", "--cwd", workspace],
                              stdin=subprocess.DEVNULL, capture_output=True, check=False)
    except (OSError, ValueError):
        return None
    return _kimi_summaries(done.stdout) if done.returncode == 0 else None


def _kimi_state(session_dir: str) -> tuple[str, str, int, bool] | None:
    try:
        with open(os.path.join(session_dir, "state.json"), "rb") as handle:
            value = loads_bytes(handle.read())
    except (OSError, ValueError):
        return None
    ident, cwd = v.as_str(v.get(value, "id")), v.as_str(v.get(value, "cwd"))
    if ident is None or cwd is None:
        return None
    updated = v.as_u64(v.get(value, "updatedAt"))
    archived = v.as_bool(v.get(value, "archived"))
    return ident, cwd, 0 if updated is None else updated, bool(archived)


def latest_kimi_session_id_from(sessions_root: str, workspace: str, candidate_cap: int = CANDIDATE_CAP) -> str | None:
    """The newest unarchived session whose ``state.json`` names this workspace; of equal
    ``updatedAt`` the one read last."""
    if not _is_dir(sessions_root):
        return None
    matches: list[tuple[int, str]] = []
    for work_dir in files.entries(sessions_root):
        if not _is_dir(work_dir):
            continue
        for session_dir in files.entries(work_dir):
            if not _is_dir(session_dir):
                continue
            state = _kimi_state(session_dir)
            if state is not None and not state[3] and workspace_matches(state[1], workspace):
                matches.append((state[2], state[0]))
    newest = _newest_first(matches)[:candidate_cap]
    return newest[0] if newest else None  # type: ignore[return-value]


def latest_kimi_session_id(workspace: str) -> str | None:
    """The CLI's answer first, then the directory inspection."""
    for summary in list_kimi_sessions(workspace) or []:
        if summary.get("archived"):
            continue
        work_dir = summary.get("workDir")
        if work_dir is None or workspace_matches(work_dir, workspace):
            return summary["id"]
    return latest_kimi_session_id_from(kimi_sessions_root(), workspace)


# ---------------------------------------------------------------------------- Hermes


def parse_hermes_time(raw: str) -> int | None:
    """Epoch seconds, or the first 14 digits of ``YYYYMMDD_HHMMSS_*`` as an ordering key."""
    epoch = v.parse_f64(raw)
    if epoch is not None and epoch == epoch and epoch not in (float("inf"), float("-inf")) and epoch > 0.0:
        return v.to_i64(epoch)
    digits = "".join(c for c in raw if "0" <= c <= "9")
    return int(digits[:14]) if len(digits) >= 14 else None


def _export_line(value: object) -> tuple[str, int] | None:
    ident = v.as_str(v.get(value, "id"))
    if ident is None or not trim(ident):
        return None
    last = v.as_str(v.get(value, "last_activity_at"))
    activity = None if last is None else parse_hermes_time(last)
    if activity is None or activity <= 0:
        started = v.as_str(v.get(value, "started_at"))
        activity = None if started is None else parse_hermes_time(started)
    return ident, 0 if activity is None else activity


def latest_session_from_export(stdout: str, workspace: str | None) -> str | None:
    """The newest session of ``workspace`` (by ``cwd``), else the newest overall."""
    best: tuple[str, int] | None = None
    fallback: tuple[str, int] | None = None
    for line in rust_lines(stdout):
        line = trim(line)
        if not line:
            continue
        try:
            value = loads(line)
        except ValueError:
            continue
        entry = _export_line(value)
        if entry is None:
            continue
        cwd = v.as_str(v.get(value, "cwd")) or ""
        if workspace is not None and cwd == files.lossy(workspace):
            if best is None or entry[1] > best[1]:
                best = entry
        elif fallback is None or entry[1] > fallback[1]:
            fallback = entry
    chosen = best or fallback
    return None if chosen is None else chosen[0]


def export_workspace_sessions(workspace: str) -> str | None:
    """``hermes sessions export --format jsonl --cwd <workspace> <file>``, read back. The command
    also prints a summary line, so the file is the answer. None on any failure."""
    handle, out_path = tempfile.mkstemp(prefix="hermes-export-", suffix=".jsonl")
    os.close(handle)
    try:
        done = subprocess.run([hermes_spawn.resolve_hermes_path(), "sessions", "export", "--format", "jsonl",
                               "--cwd", workspace, out_path], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if done.returncode != 0:
            return None
        with open(out_path, "rb") as exported:
            return exported.read().decode("utf-8")
    except (OSError, ValueError):
        return None
    finally:
        try:
            os.remove(out_path)
        except OSError:
            pass


def latest_hermes_session_id(workspace: str) -> str | None:
    text = export_workspace_sessions(workspace)
    return None if text is None else latest_session_from_export(text, workspace)


# ---------------------------------------------------------------------------- Gemini kill


def is_pid_running(pid: int) -> bool:
    """``kill -0 <pid>`` succeeds. A pid that is not positive never counts (Rust's ``u32`` zero would
    make ``kill`` signal the whole process group)."""
    if pid <= 0 or pid > I32_MAX:  # a number no pid can be (`kill` fails on it in Rust)
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def kill_managed_agy_process(pid: int) -> bool:
    """SIGTERM a running ``agy``, wait 150 ms, SIGKILL if it is still there. False when it was not running."""
    if not is_pid_running(pid):
        return False
    _signal(pid, signal.SIGTERM)
    time.sleep(KILL_GRACE)
    if is_pid_running(pid):
        _signal(pid, signal.SIGKILL)
        time.sleep(KILL_SETTLE)
    return True


def _signal(pid: int, number: int) -> None:
    try:
        os.kill(pid, number)
    except (OSError, OverflowError):
        pass  # Rust ignores the `kill` result too


NAMES = (
    "kill_managed_agy_process", "latest_codex_thread_id", "latest_muse_session_id", "latest_cursor_session_id",
    "latest_vibe_session_id", "latest_qwen_session_id", "latest_kimi_session_id", "latest_hermes_session_id",
    "latest_vibe_session_id_from", "vibe_logs_root",
)
