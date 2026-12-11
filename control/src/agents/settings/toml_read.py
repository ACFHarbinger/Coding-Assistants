"""Parse ``settings.toml`` with ``tomllib`` and report errors as toml_edit 0.22 does.

toml_edit prints a framed message (``TOML parse error at line L, column C`` plus the
line and a caret). ``tomllib`` has its own wording and, for a duplicate key, points at
the end of the line instead of the key. ``toml_rules.check`` re-reads the text with
toml_edit's own rules (table and duplicate-key rules, i64 integers, +inf floats and the
nesting limit of 80) and its error is used when toml_edit would meet it first. An
unclosed table header is mapped to toml_edit's text. Any other syntax error gets the
same frame around ``tomllib``'s own message. The texts follow toml_edit's sources; only
the two cases in ``load-errors.json`` were checked against Rust output.

toml_edit drops one leading byte-order mark before parsing and ``tomllib`` refuses it,
so ``loads`` strips one. Frames are placed by a port of toml_edit's
``translate_position`` on the raw input: line 1 shows the BOM and counts it as a column,
and the column counts bytes, not characters, when the error sits on a multi-byte
character. Both follow the source and were not checked against Rust output.

``tomllib`` also forgets how a table was written, and Rust's accessors care
(``Item::as_table`` is false for ``{ ... }``, ``Item::as_inline_table`` is false for a
``[header]`` or dotted table). ``loads`` therefore marks every value written after a
statement-level ``key =``: a ``{ ... }`` becomes an ``InlineTable`` and a ``[ ... ]`` an
``InlineArray``, with everything inside them. A plain ``dict`` is a header, dotted or
implicit table; a plain ``list`` is an array of ``[[tables]]``.
"""

from __future__ import annotations

import re
import tomllib

from src.agents.settings import toml_rules
from src.agents.settings.toml_rules import (
    BARE,
    decode_key_part,
    skip_blank as _skip_blank,
    skip_space as _skip_space,
    skip_string as _skip_string,
)

_POSITION = re.compile(r"\s*\(at line (\d+), column (\d+)\)$")
_END = re.compile(r"\s*\(at end of document\)$")
_HEADER = re.compile(r"^[ \t]*\[\[?[ \t]*([A-Za-z0-9_.\- \t]+?)[ \t]*\]\]?[ \t]*(?:#.*)?$")
_BARE_KEY = re.compile(r"^[ \t]*([A-Za-z0-9_\-]+(?:[ \t]*\.[ \t]*[A-Za-z0-9_\-]+)*)[ \t]*=")
_LONG_DIGITS = re.compile(r"[+-]?\d[\d_]{4000,}")

_MESSAGES = {
    "Expected ']' at the end of a table declaration": "invalid table header\nexpected `.`, `]`",
    "Expected ']]' at the end of an array declaration": "invalid table header\nexpected `.`, `]]`",
}
# tomllib's messages for a well-formed statement that breaks a table rule.
_RULE_MESSAGES = ("Cannot overwrite", "Cannot declare", "Cannot mutate", "Cannot redefine", "Duplicate")


class TomlSyntaxError(Exception):
    """A syntax error; ``str()`` is toml_edit's rendered text."""


class InlineTable(dict):
    """A table written as ``{ ... }`` (toml_edit ``Value::InlineTable``)."""


class InlineArray(list):
    """An array written as ``[ ... ]`` (toml_edit ``Value::Array``), not with ``[[...]]``."""


BOM = "\ufeff"


def loads(text: str) -> dict:
    """Parse ``text`` as toml_edit 0.22 does; inline values come back marked.

    Raises only ``TomlSyntaxError``."""
    bom = text.startswith(BOM)
    body = text[1:] if bom else text
    try:
        document = tomllib.loads(body)
    except tomllib.TOMLDecodeError as err:
        raise TomlSyntaxError(_render(body, str(err), bom)) from None
    except (ValueError, RecursionError) as err:
        # tomllib's own limits: an integer literal over 4300 digits, or deep nesting.
        raise TomlSyntaxError(_limit_error(body, err, bom)) from None
    found = toml_rules.check(body)
    if found is not None:
        raise TomlSyntaxError(_frame(body, found.report, found.message, bom))
    return _mark(document, (), _inline_paths(body), False)


def _limit_error(text: str, err: Exception, bom: bool) -> str:
    """toml_edit's error for a file ``tomllib`` gave up on with ``err``.

    toml_edit refuses both cases itself (i64 range, nesting limit 80), so the scan
    normally finds the error. If it does not, the frame is placed as well as can be."""
    found = toml_rules.check(text, len(text))
    if found is not None:
        return _frame(text, found.report, found.message, bom)
    if isinstance(err, RecursionError):
        return _frame(text, len(text), toml_rules.RECURSION, bom)
    match = _LONG_DIGITS.search(text)
    negative = match is not None and match.group().startswith("-")
    message = toml_rules.TOO_SMALL if negative else toml_rules.TOO_LARGE
    return _frame(text, match.start() if match else len(text), message, bom)


def _render(text: str, raw: str, bom: bool = False) -> str:
    """toml_edit's error for ``tomllib``'s error ``raw`` on ``text`` (the input minus any BOM)."""
    lines = text.split("\n")
    match = _POSITION.search(raw)
    if match:
        message = raw[: match.start()]
        line, column = int(match.group(1)), int(match.group(2)) - 1
    else:
        message = _END.sub("", raw)
        line, column = len(lines), len(lines[-1])
    offset = sum(len(above) + 1 for above in lines[: line - 1]) + column
    # toml_edit's own check wins if toml_edit meets it first: before tomllib's error, or
    # in the same statement when tomllib's error is a table rule.
    found = toml_rules.check(text, offset)
    if found is not None and (
        found.detect <= offset
        or (message.startswith(_RULE_MESSAGES) and (found.report or 0) <= offset)
    ):
        return _frame(text, found.report, found.message, bom)
    duplicate = _duplicate_key(lines, line, message)
    if duplicate is not None:
        message, column = duplicate
        offset = sum(len(above) + 1 for above in lines[: line - 1]) + column
    else:
        message = _MESSAGES.get(message, message)
    return _frame(text, offset, message, bom)


def _frame(text: str, offset: int | None, message: str, bom: bool) -> str:
    """toml_edit's ``TomlError`` text for ``message`` at char ``offset`` of ``text``.

    ``None`` is an error without a place (toml_edit's ``into_document``): no frame."""
    if offset is None:
        return f"{message}\n"
    # toml_edit renders the raw input, BOM included, from the error's byte offset.
    source = (BOM + text) if bom else text
    data = source.encode("utf-8")
    index = len(source[: offset + (1 if bom else 0)].encode("utf-8"))
    row, col = _translate_position(data, index)
    content = source.split("\n")[row]
    pad = " " * (len(str(row + 1)) + 1)
    return (
        f"TOML parse error at line {row + 1}, column {col + 1}\n"
        f"{pad}|\n"
        f"{row + 1} | {content}\n"
        f"{pad}|{' ' * (col + 1)}^\n"
        f"{message}\n"
    )


def _translate_position(data: bytes, index: int) -> tuple[int, int]:
    """toml_edit 0.22 ``error.rs`` ``translate_position``: zero-based line and column.

    The column counts characters, unless the slice up to and including the byte at
    ``index`` is not valid UTF-8 (a multi-byte character there); then it counts bytes.
    An index past the end (an error at end of input) stands on the last byte, plus one.
    """
    if not data:
        return 0, index
    safe = min(index, len(data) - 1)
    extra = index - safe
    newline = data.rfind(b"\n", 0, safe)
    line_start = newline + 1
    line = data.count(b"\n", 0, line_start)
    try:
        column = len(data[line_start : safe + 1].decode("utf-8")) - 1
    except UnicodeDecodeError:
        column = safe - line_start
    return line, column + extra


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


# -- how values were written --------------------------------------------------------

def _mark(value: object, path: tuple, inline_paths: set[tuple], inline: bool) -> object:
    """Copy ``value`` with inline tables and arrays wrapped in their marker types."""
    inline = inline or path in inline_paths
    if isinstance(value, dict):
        table = InlineTable() if inline else {}
        for key, item in value.items():
            table[key] = _mark(item, path + (key,), inline_paths, inline)
        return table
    if isinstance(value, list):
        items = [_mark(item, path + (n,), inline_paths, inline) for n, item in enumerate(value)]
        return InlineArray(items) if inline else items
    return value


def _inline_paths(text: str) -> set[tuple]:
    """Paths of the ``{ ... }`` and ``[ ... ]`` values on the right of statement-level keys.

    ``text`` must already have parsed. A path holds keys and, for ``[[array]]`` tables,
    the element's index, so ``[[workspace]]`` then ``orchestration = {...}`` gives
    ``("workspace", 0, "orchestration")``.
    """
    paths: set[tuple] = set()
    arrays: dict[tuple, int] = {}  # elements so far of each [[array]], by concrete path
    section: tuple = ()
    i, end = 0, len(text)
    while True:
        i = _skip_blank(text, i)
        if i >= end:
            return paths
        if text[i] == "[":
            array = text.startswith("[[", i)
            keys, i = _read_key(text, i + (2 if array else 1))
            i += 2 if array else 1  # _read_key stops on the closing bracket
            section = _section(keys, array, arrays)
        else:
            keys, i = _read_key(text, i)
            i = _skip_space(text, i + 1)  # _read_key stops on "="
            if text[i] in "{[":
                paths.add(section + tuple(keys))
            i = _skip_value(text, i)


def _section(keys: list[str], array: bool, arrays: dict[tuple, int]) -> tuple:
    """The concrete path a header names; a prefix that is an array means its last element."""
    path: tuple = ()
    for key in keys[:-1]:
        path += (key,)
        if path in arrays:
            path += (arrays[path] - 1,)
    path += (keys[-1],)
    if array:
        index = arrays.get(path, 0)
        arrays[path] = index + 1
        path += (index,)
    return path


def _read_key(text: str, i: int) -> tuple[list[str], int]:
    """A dotted key of bare, ``"basic"`` or ``'literal'`` parts; stops after its spaces."""
    keys: list[str] = []
    while True:
        i = _skip_space(text, i)
        if text[i] in "\"'":
            stop = _skip_string(text, i)
            keys.append(decode_key_part(text[i:stop]))
            i = stop
        else:
            match = BARE.match(text, i)
            if match is None:
                raise ValueError(f"no key at offset {i}")
            keys.append(match.group())
            i = match.end()
        i = _skip_space(text, i)
        if i < len(text) and text[i] == ".":
            i += 1
            continue
        return keys, i


def _skip_value(text: str, i: int) -> int:
    """Past one value and its trailing comment, to the end of its line."""
    depth = 0
    while i < len(text):
        char = text[i]
        if char in "\"'":
            i = _skip_string(text, i)
            continue
        if char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
        elif char == "#":
            newline = text.find("\n", i)
            if newline < 0:
                return len(text)
            i = newline
            continue
        elif char == "\n" and depth == 0:
            return i
        i += 1
    return i
