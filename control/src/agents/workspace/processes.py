"""Agent CLI process discovery (``src-tauri/src/core/process_detector.rs``, ``crates/hub/src/proc.rs``).

Discovery only: the process table is read, never a process's stdin or stdout. Rust ran
``ps -eo pid=,args=``; this port reads the same thing from ``/proc/<pid>/cmdline`` (argv
joined by spaces, as ``ps`` prints ``args``). The reader is a parameter, so tests pass
recorded rows or a fake ``/proc`` tree.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from src.agents.providers.values import io_error_text
from src.agents.store.text import split_whitespace, trim
from src.agents.workspace import rustpath
from src.shared.errors import JobError

U32_MAX = 2**32 - 1
EXECUTABLES = {
    "claude": ("Claude", "anthropic"),
    "claude-code": ("Claude", "anthropic"),
    "codex": ("Codex", "openai"),
    "chatgpt": ("Codex", "openai"),
    "agy": ("Gemini", "google"),
    "gemini": ("Gemini", "google"),
    "grok": ("Grok", "xai"),
    "supergrok": ("Grok", "xai"),
    "opencode": ("OpenCode", "opencode"),
    "dsh": ("DeepSeek", "deepseek"),
    "vibe": ("Mistral", "mistral"),
    "qwen": ("Qwen", "alibaba"),
    "qwen-code": ("Qwen", "alibaba"),
}

# () -> [(pid, command line)]; raises JobError when the table cannot be read.
ProcessSource = Callable[[], list[tuple[int, str]]]


def _parse_u32(text: str) -> int | None:
    """``str::parse::<u32>``: an optional ``+`` and ASCII digits."""
    digits = text[1:] if text.startswith("+") else text
    if not digits or not all("0" <= c <= "9" for c in digits):
        return None
    value = int(digits)
    return value if value <= U32_MAX else None


def parse_process_row(line: str) -> tuple[int, str] | None:
    """``parse_process_row``: ``"  1234 /usr/bin/claude …"`` or ``"1234\\t…"`` to (pid, command)."""
    rest = line.lstrip()
    for index, char in enumerate(rest):
        if not trim(char):  # the first white-space character
            pid, command = rest[:index], trim(rest[index + len(char):])
            break
    else:
        return None
    parsed = _parse_u32(trim(pid))
    if parsed is None or not command:
        return None
    return parsed, command


def proc_process_lines(proc_root: str | Path = "/proc") -> list[tuple[int, str]]:
    """Every process under ``proc_root`` whose ``cmdline`` is not empty (kernel threads are)."""
    root = Path(proc_root)
    try:
        names = os.listdir(root)
    except OSError as err:
        raise JobError(f"failed to inspect local processes: {io_error_text(err)}", 500) from err
    rows: list[tuple[int, str]] = []
    for name in names:
        pid = _parse_u32(name) if not name.startswith("+") else None
        if pid is None:
            continue
        try:
            raw = (root / name / "cmdline").read_bytes()
        except OSError:
            continue  # the process ended while the table was read
        argv = raw.split(b"\0")
        if argv and argv[-1] == b"":
            argv.pop()
        command = trim(" ".join(arg.decode("utf-8", errors="replace") for arg in argv))
        if command:
            rows.append((pid, command))
    return rows


def classify_command(command: str) -> tuple[str, str] | None:
    """(agent, provider) when the executable itself is a known agent CLI; arguments never count."""
    words = split_whitespace(command)
    if not words:
        return None
    name = rustpath.file_name(words[0])
    if name is None:
        return None
    while name.endswith(".exe"):
        name = name[: -len(".exe")]
    return EXECUTABLES.get(name.encode("utf-8").lower().decode("utf-8"))


def detect_agent_processes(source: ProcessSource = proc_process_lines) -> list[dict]:
    """``detect_agent_processes``: the agent CLIs running now, by pid, one row per pid."""
    found = []
    for pid, command in source():
        match = classify_command(command)
        if match is None:
            continue
        agent, provider = match
        found.append({"pid": pid, "agent": agent, "provider": provider,
                      "model": "external-process", "command": command})
    found.sort(key=lambda row: row["pid"])
    out: list[dict] = []
    for row in found:
        if not out or out[-1]["pid"] != row["pid"]:
            out.append(row)
    return out
