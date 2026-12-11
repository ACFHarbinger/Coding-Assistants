"""Parse ``settings.toml`` with ``tomllib`` and report syntax errors as toml_edit 0.22 does.

toml_edit prints a framed message (``TOML parse error at line L, column C`` plus the
line and a caret). ``tomllib`` has its own wording and, for a duplicate key, points at
the end of the line instead of the key. Two error classes are mapped to toml_edit's
text: an unclosed table header and a duplicate key. Any other syntax error gets the
same frame around ``tomllib``'s own message. The texts follow toml_edit's
``parser/state.rs`` and winnow's ``ContextError`` display; only the two cases in
``load-errors.json`` were checked against Rust output.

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


class InlineTable(dict):
    """A table written as ``{ ... }`` (toml_edit ``Value::InlineTable``)."""


class InlineArray(list):
    """An array written as ``[ ... ]`` (toml_edit ``Value::Array``), not with ``[[...]]``."""


BOM = "\ufeff"


def loads(text: str) -> dict:
    """Parse ``text`` as toml_edit 0.22 does; inline values come back marked."""
    bom = text.startswith(BOM)
    body = text[1:] if bom else text
    try:
        document = tomllib.loads(body)
    except tomllib.TOMLDecodeError as err:
        raise TomlSyntaxError(_render(body, str(err), bom)) from None
    return _mark(document, (), _inline_paths(body), False)


def _render(text: str, raw: str, bom: bool = False) -> str:
    """toml_edit's frame for ``tomllib``'s error ``raw`` on ``text`` (the input minus any BOM)."""
    lines = text.split("\n")
    match = _POSITION.search(raw)
    if match:
        message = raw[: match.start()]
        line, column = int(match.group(1)), int(match.group(2)) - 1
    else:
        message = _END.sub("", raw)
        line, column = len(lines), len(lines[-1])
    duplicate = _duplicate_key(lines, line, message)
    if duplicate is not None:
        message, column = duplicate
    else:
        message = _MESSAGES.get(message, message)
    offset = sum(len(above) + 1 for above in lines[: line - 1]) + column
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

_BARE = re.compile(r"[A-Za-z0-9_\-]+")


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


def _skip_space(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t":
        i += 1
    return i


def _skip_blank(text: str, i: int) -> int:
    """Past whitespace, newlines and comments."""
    while i < len(text):
        char = text[i]
        if char in " \t\r\n":
            i += 1
        elif char == "#":
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline
        else:
            break
    return i


def _read_key(text: str, i: int) -> tuple[list[str], int]:
    """A dotted key of bare, ``"basic"`` or ``'literal'`` parts; stops after its spaces."""
    keys: list[str] = []
    while True:
        i = _skip_space(text, i)
        if text[i] in "\"'":
            stop = _skip_string(text, i)
            raw = text[i:stop]
            keys.append(raw[1:-1] if raw[0] == "'" else tomllib.loads(f"k = {raw}")["k"])
            i = stop
        else:
            match = _BARE.match(text, i)
            if match is None:
                raise ValueError(f"no key at offset {i}")
            keys.append(match.group())
            i = match.end()
        i = _skip_space(text, i)
        if i < len(text) and text[i] == ".":
            i += 1
            continue
        return keys, i


def _skip_string(text: str, i: int) -> int:
    """Index just past the string that starts at ``i`` (any of TOML's four kinds)."""
    quote = text[i]
    escapes = quote == '"'
    if text.startswith(quote * 3, i):
        j = i + 3
        while True:
            if escapes and text[j] == "\\":
                j += 2
            elif text.startswith(quote * 3, j):
                j += 3
                # Up to two more quotes still belong to the string: """a""""" is 'a""'.
                for _ in range(2):
                    if j < len(text) and text[j] == quote:
                        j += 1
                return j
            else:
                j += 1
    j = i + 1
    while text[j] != quote:
        j += 2 if escapes and text[j] == "\\" else 1
    return j + 1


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
