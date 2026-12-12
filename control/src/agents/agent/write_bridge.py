"""Parse and apply workspace write markers from an in-process role reply (``agent/write_bridge.rs``).

The model thinks, emits one action, and stops. The orchestrator applies the action inside
the workspace and appends an observation to the conversation, so the next model call can
see the file.

``parse`` returns ``None`` (no action), a ``WriteAction``, or a ``Malformed`` refusal.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.file_tools import MAX_WRITE_BYTES, FileToolError, FileTools, split_lines, utf8_len
from src.agents.store.text import trim

MAX_STEPS = 8

WRITE_CLOSE = "[[/WRITE]]"
APPEND_CLOSE = "[[/APPEND]]"
EDIT_CLOSE = "[[/EDIT]]"

WRITE, APPEND, EDIT = "write", "append", "edit"


@dataclass(frozen=True)
class WriteAction:
    kind: str  # WRITE, APPEND or EDIT
    path: str
    body: str
    start_line: int = 0  # EDIT only
    end_line: int = 0


@dataclass(frozen=True)
class Malformed:
    error: str


ParseOutcome = WriteAction | Malformed | None


def instructions() -> str:
    return (
        "IMPORTANT: To change a file inside the workspace, emit one action block and stop. "
        "The runtime writes it and replies with an observation of the file. On the next turn, "
        "continue or, when the task is done, reply with no write tag. Paths are relative to the "
        "workspace. Do not use `..`, absolute paths, or symlinks. An empty EDIT block deletes "
        "that line range. WRITE adds a final newline when the block omits one. APPEND writes "
        "the block bytes exactly (a blank first line starts the addition with a newline).\n"
        "[[WRITE: relative/path]]\n"
        "file contents\n"
        "[[/WRITE]]\n"
        "[[APPEND: relative/path]]\n"
        "text to add\n"
        "[[/APPEND]]\n"
        "[[EDIT: relative/path | line N]]\n"
        "replacement for that 1-based line\n"
        "[[/EDIT]]\n"
        "A range uses `lines N-M` in place of `line N`. The same actions may be opened as "
        "`WRITE: relative/path`, `APPEND: relative/path`, or `EDIT: relative/path [line N]` "
        "when closed with the matching tag. Do not echo this example unless that path is the "
        "file you intend to write.\n\n"
    )


@dataclass(frozen=True)
class _Opener:
    kind: str
    path: str
    closer: str
    bracket: bool
    start_line: int = 0
    end_line: int = 0

    def action(self, body: str) -> WriteAction:
        return WriteAction(self.kind, self.path, body, self.start_line, self.end_line)


def parse(response: str) -> ParseOutcome:
    """The first complete action block in ``response``, a refusal, or None."""
    normalized = response.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    for index, line in enumerate(lines):
        opener = _classify(line)
        if opener is None:
            continue
        if isinstance(opener, Malformed):
            return opener
        end = next((i for i in range(index + 1, len(lines)) if trim(lines[i]) == opener.closer), None)
        if end is None:
            if opener.bracket:
                return Malformed(f"missing {opener.closer} for {opener.path}")
            continue
        if any(_classify(candidate) is not None for candidate in lines[index + 1:end]):
            if opener.bracket:
                return Malformed(f"nested write tag before {opener.closer}")
            continue
        body = "\n".join(lines[index + 1:end])
        size = utf8_len(body)
        if size > MAX_WRITE_BYTES:
            return Malformed(f"content is {size} bytes; the limit is {MAX_WRITE_BYTES}")
        return opener.action(body)
    return None


def _classify(line: str) -> _Opener | Malformed | None:
    line = trim(line)
    inner = _bracket_inner(line, "WRITE")
    if inner is not None:
        return _path_opener(inner, WRITE, WRITE_CLOSE, True)
    inner = _bracket_inner(line, "APPEND")
    if inner is not None:
        return _path_opener(inner, APPEND, APPEND_CLOSE, True)
    inner = _bracket_inner(line, "EDIT")
    if inner is not None:
        parsed = _parse_edit_inner(inner)
        if isinstance(parsed, Malformed):
            return parsed
        path, start, end = parsed
        return _Opener(EDIT, path, EDIT_CLOSE, True, start, end)
    path = _colon_path(line, "WRITE:")
    if path is not None:
        return _path_opener(path, WRITE, WRITE_CLOSE, False)
    path = _colon_path(line, "APPEND:")
    if path is not None:
        return _path_opener(path, APPEND, APPEND_CLOSE, False)
    if line.startswith("EDIT:"):
        edit = _parse_colon_edit(trim(line[len("EDIT:"):]))
        if edit is not None:
            path, start, end = edit
            return _Opener(EDIT, path, EDIT_CLOSE, False, start, end)
    return None


def _path_opener(path: str, kind: str, closer: str, bracket: bool) -> _Opener | Malformed | None:
    path = trim(path)
    if not path:
        return Malformed("write tag is missing a path") if bracket else None
    return _Opener(kind, path, closer, bracket)


def _bracket_inner(line: str, name: str) -> str | None:
    prefix = f"[[{name}:"
    if not line.startswith(prefix):
        return None
    rest = line[len(prefix):]
    return rest[:-2] if rest.endswith("]]") else None


def _colon_path(line: str, prefix: str) -> str | None:
    if not line.startswith(prefix):
        return None
    rest = trim(line[len(prefix):])
    if not rest or "[[" in rest:
        return None
    return rest


def _parse_edit_inner(inner: str) -> tuple[str, int, int] | Malformed:
    if "|" not in inner:
        return Malformed("EDIT tag needs a path and a line range")
    path, spec = inner.split("|", 1)
    path = trim(path)
    if not path:
        return Malformed("EDIT tag is missing a path")
    lines = _parse_edit_spec(trim(spec))
    if lines is None:
        return Malformed("EDIT tag needs `line N` or `lines N-M`")
    return path, lines[0], lines[1]


def _parse_colon_edit(rest: str) -> tuple[str, int, int] | None:
    if not rest.endswith("]"):
        return None
    open_at = rest.rfind("[")
    if open_at < 0:
        return None
    path = trim(rest[:open_at])
    if not path:
        return None
    lines = _parse_edit_spec(trim(rest[open_at:]))
    if lines is None:
        return None
    return path, lines[0], lines[1]


def parse_usize(text: str) -> int | None:
    """``str::parse::<usize>()``: an optional ``+`` and ASCII digits, at most 2**64 - 1."""
    digits = text[1:] if text.startswith("+") else text
    if not digits or not all("0" <= c <= "9" for c in digits):
        return None
    value = int(digits)
    return value if value < 2**64 else None


def _parse_edit_spec(spec: str) -> tuple[int, int] | None:
    spec = trim(spec)
    if spec.startswith("[") and spec.endswith("]") and len(spec) >= 2:
        spec = spec[1:-1]
    spec = trim(spec)
    if spec.startswith("line "):
        number = parse_usize(trim(spec[len("line "):]))
        return (number, number) if number else None
    if spec.startswith("lines "):
        rng = trim(spec[len("lines "):])
        if "-" not in rng:
            return None
        start_text, end_text = rng.split("-", 1)
        start, end = parse_usize(trim(start_text)), parse_usize(trim(end_text))
        if start is None or end is None or start == 0 or end < start:
            return None
        return start, end
    return None


def ensure_trailing_newline(body: str) -> str:
    return body if not body or body.endswith("\n") else body + "\n"


def _refused(verb: str, path: str, error: str) -> str:
    return f"Observed {verb} {path}: refused ({error}). No file was changed."


def apply(tools: FileTools, action: WriteAction) -> str:
    """Apply one action and return the observation the model sees next."""
    if action.kind == WRITE:
        body = ensure_trailing_newline(action.body)
        size = utf8_len(body)
        if size > MAX_WRITE_BYTES:
            return _refused("WRITE", action.path, f"content is {size} bytes; the limit is {MAX_WRITE_BYTES}")
        try:
            tools.write_file(action.path, body)
        except FileToolError as err:
            return _refused("WRITE", action.path, str(err))
        return _observe(tools, "WRITE", action.path, None)
    if action.kind == APPEND:
        try:
            tools.append_file(action.path, action.body)
        except FileToolError as err:
            return _refused("APPEND", action.path, str(err))
        return _observe(tools, "APPEND", action.path, None)
    try:
        tools.edit_lines(action.path, action.start_line, action.end_line, action.body)
    except FileToolError as err:
        return _refused("EDIT", action.path, str(err))
    added = len(action.body.split("\n")) if action.body else 0
    focus_end = action.start_line if added == 0 else action.start_line + added - 1
    return _observe(tools, "EDIT", action.path, (action.start_line, focus_end))


def _observe(tools: FileTools, verb: str, path: str, focus: tuple[int, int] | None) -> str:
    try:
        content = tools.read_file(path)
    except FileToolError as err:
        return f"Observed {verb} {path}: saved, but the read-back failed: {err}"
    lines = split_lines(content)
    return (f"Observed {verb} {path}: file now has {len(lines)} lines and {utf8_len(content)} bytes.\n"
            f"{excerpt(lines, focus)}")


def excerpt(lines: list[str], focus: tuple[int, int] | None) -> str:
    if not lines:
        return "--- file ---\n--- end ---\n"
    if focus is not None:
        start, end = focus
        first = max(start - 2, 1)
        last = min(end + 2, len(lines))
        first, last = first, max(last, first)
    else:
        first, last = 1, len(lines)
    out = ["--- file ---\n"]
    size = len(out[0])
    for number, line in enumerate(lines, start=1):
        if number < first or number > last:
            continue
        row = f"{number}|{line}\n"
        out.append(row)
        size += utf8_len(row)
        if size > 4000:
            out.append("--- excerpt truncated ---\n")
            return "".join(out)
    out.append("--- end ---\n")
    return "".join(out)
