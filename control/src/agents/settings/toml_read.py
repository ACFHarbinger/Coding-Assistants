"""Parse ``settings.toml`` with ``tomllib`` and report syntax errors as toml_edit 0.22 does.

toml_edit prints a framed message (``TOML parse error at line L, column C`` plus the
line and a caret). ``tomllib`` has its own wording and, for a duplicate key, points at
the end of the line instead of the key. Two error classes are mapped to toml_edit's
text: an unclosed table header and a duplicate key. Any other syntax error gets the
same frame around ``tomllib``'s own message. The texts follow toml_edit's
``parser/state.rs`` and winnow's ``ContextError`` display; only the two cases in
``load-errors.json`` were checked against Rust output.
"""

from __future__ import annotations

import re
import tomllib

_POSITION = re.compile(r"\s*\(at line (\d+), column (\d+)\)$")
_END = re.compile(r"\s*\(at end of document\)$")
_HEADER = re.compile(r"^[ \t]*\[\[?[ \t]*([A-Za-z0-9_.\- \t]+?)[ \t]*\]\]?[ \t]*(?:#.*)?$")
_BARE_KEY = re.compile(r"^[ \t]*([A-Za-z0-9_\-]+(?:[ \t]*\.[ \t]*[A-Za-z0-9_\-]+)*)[ \t]*=")

_MESSAGES = {
    "Expected ']' at the end of a table declaration": "invalid table header\nexpected `.`, `]`",
    "Expected ']]' at the end of an array declaration": "invalid table header\nexpected `.`, `]]`",
}


class TomlSyntaxError(Exception):
    """A syntax error; ``str()`` is toml_edit's rendered text."""


def loads(text: str) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise TomlSyntaxError(_render(text, str(err))) from None


def _render(text: str, raw: str) -> str:
    lines = text.split("\n")
    match = _POSITION.search(raw)
    if match:
        message = raw[: match.start()]
        line, column = int(match.group(1)), int(match.group(2)) - 1
    else:
        message = _END.sub("", raw)
        line = len(lines)
        column = len(lines[-1])
    duplicate = _duplicate_key(lines, line, message)
    if duplicate is not None:
        message, column = duplicate
    else:
        message = _MESSAGES.get(message, message)
    content = lines[line - 1] if 0 < line <= len(lines) else ""
    pad = " " * (len(str(line)) + 1)
    return (
        f"TOML parse error at line {line}, column {column + 1}\n"
        f"{pad}|\n"
        f"{line} | {content}\n"
        f"{pad}|{' ' * (column + 1)}^\n"
        f"{message}\n"
    )


def _duplicate_key(lines: list[str], line: int, message: str) -> tuple[str, int] | None:
    """toml_edit's ``duplicate key`` text and the column of the key or header, for bare keys.

    For a key the table is the current header (a dotted prefix is not added); for a
    repeated header it is the header's parent, and toml_edit adds its header label.
    """
    if not (message == "Cannot overwrite a value" or message.startswith("Cannot declare")):
        return None
    if not 0 < line <= len(lines):
        return None
    content = lines[line - 1]
    header = _HEADER.match(content)
    found = header or _BARE_KEY.match(content)
    if found is None:
        return None
    parts = [part.strip() for part in found.group(1).split(".")]
    if header:
        table, prefix = parts[:-1], "invalid table header\n"
    else:
        table, prefix = [], ""
        for previous in reversed(lines[: line - 1]):
            above = _HEADER.match(previous)
            if above:
                table = [part.strip() for part in above.group(1).split(".")]
                break
    where = f"in table `{'.'.join(table)}`" if table else "in document root"
    column = len(content) - len(content.lstrip(" \t"))
    return f"{prefix}duplicate key `{parts[-1]}` {where}", column
