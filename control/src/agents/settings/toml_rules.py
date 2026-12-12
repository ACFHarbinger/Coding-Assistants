"""toml_edit 0.22's refusals that ``tomllib`` does not make, found by a scan of the raw text.

``tomllib`` accepts some files that toml_edit refuses, and Rust then reports the file as
invalid. ``check`` walks the statements in order and reports the first of these:

- an integer outside i64 (``number too large/small to fit in target type``), and a float
  that parses to +inf (``invalid floating-point number``), at the literal's start;
- arrays and inline tables nested 80 deep, and dotted keys of 80 or more parts
  (``recursion limit exceeded``; toml_edit's ``RecursionCheck``, ``LIMIT = 80``);
- toml_edit's table rules (``parser/state.rs`` and ``inline_table.rs``): a port of its
  ``ParseState``, so duplicate keys, mixed dotted/header tables and dotted keys that
  extend a value get toml_edit's own text and position.

Texts, positions and the order of checks follow the toml_edit 0.22.27 and winnow 0.7.15
sources; none of them were recorded from cargo. The scan reads TOML that ``tomllib``
already parsed (or the part before ``tomllib``'s error). Anything it cannot read raises
``Unreadable``, and the caller keeps ``tomllib``'s own error.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass

LIMIT = 80
I64_MAX = (1 << 63) - 1
TOO_LARGE = "number too large to fit in target type"
TOO_SMALL = "number too small to fit in target type"
RECURSION = "recursion limit exceeded"
HEADER = "invalid table header\n"

BARE = re.compile(r"[A-Za-z0-9_\-]+")
_TOKEN = re.compile(r"[A-Za-z0-9_+\-.:]+")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_TIME = re.compile(r"\d{2}:")
_DEC = re.compile(r"[+-]?(?:0|[1-9](?:_?\d)*)")
_RADIX = re.compile(r"0(?:x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*|o[0-7](?:_?[0-7])*|b[01](?:_?[01])*)")
_BASES = {"x": 16, "o": 8, "b": 2}


@dataclass(frozen=True)
class Found:
    """A toml_edit error: its message, where the caret goes (``None``: no frame, as for
    an error from ``into_document``) and where toml_edit has read up to when it fails."""

    message: str
    report: int | None
    detect: int


class Unreadable(Exception):
    """Text the scan cannot read; only expected past ``tomllib``'s own error."""


class _Raise(Exception):
    def __init__(self, found: Found) -> None:
        self.found = found


class _Custom(Exception):
    """toml_edit ``CustomError``: ``str()`` is its ``Display``."""


@dataclass(frozen=True)
class _Key:
    name: str  # Key::get()
    raw: str  # the key as written, for spans

    def repr(self) -> str:
        """toml_edit's ``default_repr`` (toml_write 0.1.2 ``TomlKeyBuilder::as_default``).

        ``duplicate_key`` prints this: the parser keeps spans, not text, so ``as_raw``
        is empty and the default representation is used."""
        name = self.name
        if BARE.fullmatch(name):
            return name
        control = any(ord(c) <= 0x1F and c != "\t" or ord(c) == 0x7F for c in name)
        if not control and "\\" not in name and '"' not in name:
            return f'"{_escape(name)}"'
        if not control and "'" not in name:
            return f"'{name}'"
        return f'"{_escape(name)}"'


def _escape(text: str) -> str:
    out = []
    named = {"\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r", '"': '\\"', "\\": "\\\\"}
    for char in text:
        if char in named:
            out.append(named[char])
        elif ord(char) <= 0x1F or ord(char) == 0x7F:
            out.append(f"\\u{ord(char):04X}")
        else:
            out.append(char)
    return "".join(out)


def _dotted(keys: list[_Key]) -> str:
    return ".".join(key.name for key in keys)


def _duplicate(key: str, table: list[_Key] | None) -> _Custom:
    if table is None:
        return _Custom(f"duplicate key `{key}`")
    if not table:
        return _Custom(f"duplicate key `{key}` in document root")
    return _Custom(f"duplicate key `{key}` in table `{_dotted(table)}`")


def _extend_wrong_type(path: list[_Key], i: int, actual: str) -> _Custom:
    return _Custom(
        f"dotted key `{_dotted(path[: i + 1])}` attempted to extend non-table type ({actual})"
    )


# -- toml_edit parser/state.rs -------------------------------------------------------
#
# A table is ``_Table``; an array of tables is a ``list`` of them; a value is its
# ``Value::type_name`` (a ``str``).


class _Table:
    __slots__ = ("items", "implicit", "dotted")

    def __init__(self, implicit: bool = False, dotted: bool = False) -> None:
        self.items: dict[str, object] = {}
        self.implicit = implicit
        self.dotted = dotted


class _State:
    def __init__(self) -> None:
        self.root = _Table()
        self.current = _Table()
        self.current_path: list[_Key] = []
        self.current_is_array = False

    @staticmethod
    def descend(table: _Table, path: list[_Key], dotted: bool) -> _Table:
        for i, key in enumerate(path):
            item = table.items.get(key.name)
            if item is None:
                child = _Table(implicit=True, dotted=dotted)
                table.items[key.name] = child
                table = child
            elif isinstance(item, str):
                raise _extend_wrong_type(path, i, item)
            elif isinstance(item, list):
                if not item:
                    raise Unreadable("empty array of tables")
                table = item[-1]
            else:
                assert isinstance(item, _Table)
                if dotted and not item.implicit:
                    raise _duplicate(key.name, None)
                table = item
        return table

    def on_keyval(self, path: list[_Key], key: _Key, value: str) -> None:
        table = self.descend(self.current, path, True)
        if table.dotted == (not path):
            raise _duplicate(key.name, None)
        if key.name in table.items:
            raise _duplicate(key.name, self.current_path)
        table.items[key.name] = value

    def on_header(self, path: list[_Key], array: bool) -> None:
        self.finalize()
        parent = self.descend(self.root, path[:-1], False)
        key = path[-1]
        self.current = _Table()
        if array:
            entry = parent.items.setdefault(key.name, [])
            if not isinstance(entry, list):
                raise _duplicate(key.repr(), path[:-1])
        else:
            entry = parent.items.pop(key.name, None)
            if entry is not None:
                if isinstance(entry, _Table) and entry.implicit and not entry.dotted:
                    self.current = entry
                else:
                    raise _duplicate(key.repr(), path[:-1])
        self.current.implicit = False
        self.current.dotted = False
        self.current_is_array = array
        self.current_path = path

    def finalize(self) -> None:
        table, path = self.current, self.current_path
        self.current, self.current_path = _Table(), []
        if not path:
            self.root = table
            return
        parent = self.descend(self.root, path[:-1], False)
        key = path[-1]
        entry = parent.items.get(key.name)
        if self.current_is_array:
            if entry is None:
                entry = parent.items[key.name] = []
            if not isinstance(entry, list):
                raise _duplicate(key.repr(), path[:-1])
            entry.append(table)
        elif entry is None:
            parent.items[key.name] = table
        elif isinstance(entry, _Table) and entry.implicit:
            parent.items[key.name] = table
        else:
            raise _duplicate(key.repr(), path[:-1])


def _table_from_pairs(pairs: list[tuple[list[_Key], _Key, str]]) -> None:
    """toml_edit ``inline_table.rs`` ``table_from_pairs``; ``"inline table"`` is a written one."""
    root = _Table()
    for path, key, value in pairs:
        table = root
        for i, part in enumerate(path):
            item = table.items.get(part.name)
            if item is None:
                child = _Table(implicit=True, dotted=True)
                table.items[part.name] = child
                table = child
            elif isinstance(item, _Table):
                table = item  # made here, so implicit
            elif item == "inline table":
                raise _duplicate(part.name, None)  # a written table is not implicit
            else:
                raise _extend_wrong_type(path, i, item)
        if table.dotted == (not path):
            raise _duplicate(key.name, None)
        if key.name in table.items:
            raise _duplicate(key.name, None)
        table.items[key.name] = value


# -- the scan --------------------------------------------------------------------------


def check(text: str, limit: int | None = None) -> Found | None:
    """The first toml_edit-only error in ``text``, or ``None``.

    With ``limit`` (the offset of ``tomllib``'s error) the scan starts no statement at or
    past it. Text it cannot read gives ``None``, so the caller keeps ``tomllib``'s error.
    """
    try:
        _Scan(text).document(limit)
    except _Raise as raised:
        return raised.found
    except (Unreadable, IndexError, ValueError, RecursionError):
        return None
    return None


class _Scan:
    def __init__(self, text: str) -> None:
        self.text = text

    def document(self, limit: int | None) -> None:
        text, state = self.text, _State()
        i = 0
        while True:
            i = skip_blank(text, i)
            if i >= len(text):
                break
            if limit is not None and i >= limit:
                return
            start = i
            if text[i] == "[":
                array = text.startswith("[[", i)
                i += 2 if array else 1
                keys, i = self.key(i)
                if len(keys) >= LIMIT:  # the key's own try_map, under "table header"
                    raise _Raise(Found(HEADER + RECURSION, start + (2 if array else 1), i))
                close = "]]" if array else "]"
                if not text.startswith(close, i):
                    raise Unreadable("header")
                i = self.line_end(i + len(close))
                try:
                    state.on_header(keys, array)
                except _Custom as err:
                    raise _Raise(Found(HEADER + str(err), start, i)) from None
            else:
                keys, i = self.key(i)
                if len(keys) >= LIMIT:
                    raise _Raise(Found(RECURSION, start, i))
                if text[i] != "=":
                    raise Unreadable("=")
                value, i = self.value(skip_space(text, i + 1), 0)
                i = self.line_end(i)
                try:
                    state.on_keyval(keys[:-1], keys[-1], value)
                except _Custom as err:
                    raise _Raise(Found(str(err), start, i)) from None
        try:
            state.finalize()
        except _Custom as err:
            raise _Raise(Found(str(err), None, len(text))) from None

    def line_end(self, i: int) -> int:
        """Past spaces and a comment, to the newline (or the end)."""
        text = self.text
        i = skip_space(text, i)
        if i < len(text) and text[i] == "#":
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline
        if i < len(text) and not text.startswith(("\n", "\r\n"), i):
            raise Unreadable("line end")
        return i

    def key(self, i: int) -> tuple[list[_Key], int]:
        """A dotted key; stops after its trailing spaces."""
        text, keys = self.text, []
        while True:
            i = skip_space(text, i)
            if text[i] in "\"'":
                stop = skip_string(text, i)
                raw = text[i:stop]
                keys.append(_Key(decode_key_part(raw), raw))
                i = stop
            else:
                match = BARE.match(text, i)
                if match is None:
                    raise Unreadable("key")
                keys.append(_Key(match.group(), match.group()))
                i = match.end()
            i = skip_space(text, i)
            if i < len(text) and text[i] == ".":
                i += 1
                continue
            return keys, i

    def value(self, i: int, depth: int) -> tuple[str, int]:
        """One value at ``i``: its ``type_name`` and the offset just past it."""
        text = self.text
        char = text[i]
        if char in "\"'":
            return "string", skip_string(text, i)
        if char in "[{":
            depth += 1
            if depth >= LIMIT:
                raise _Raise(Found(RECURSION, i, i))
            if char == "[":
                return "array", self.array(i + 1, depth)
            return "inline table", self.inline_table(i + 1, depth)
        match = _TOKEN.match(text, i)
        if match is None:
            raise Unreadable("value")
        token, end = match.group(), match.end()
        if token in ("true", "false"):
            return "boolean", end
        if _DATE.match(token) or ":" in token:
            if _DATE.fullmatch(token) and text[end : end + 1] == " " and _TIME.match(text, end + 1):
                end = _TOKEN.match(text, end + 1).end()
            return "datetime", end
        if _RADIX.fullmatch(token) or _DEC.fullmatch(token):
            message = _integer_error(token)
            if message is not None:
                raise _Raise(Found(message, i, end))
            return "integer", end
        if token.lstrip("+-") not in ("inf", "nan") and float(token.replace("_", "")) == float("inf"):
            # float's verify(|f| *f != f64::INFINITY), under the "floating-point number" label
            raise _Raise(Found("invalid floating-point number", i, end))
        return "float", end

    def array(self, i: int, depth: int) -> int:
        text = self.text
        while True:
            i = skip_blank(text, i)
            if text[i] == "]":
                return i + 1
            _, i = self.value(i, depth)
            i = skip_blank(text, i)
            if text[i] == ",":
                i += 1
            elif text[i] == "]":
                return i + 1
            else:
                raise Unreadable("array")

    def inline_table(self, start: int, depth: int) -> int:
        """``start`` is just past ``{``; returns the offset past ``}``."""
        text, pairs = self.text, []
        i = skip_space(text, start)
        separator: int | None = None
        while text[i] != "}":
            key_start = i
            keys, i = self.key(i)
            if len(keys) >= LIMIT:
                # The key fails softly, so the pairs so far are checked and then `}` is missing.
                self.pairs(pairs, start, i)
                where = key_start if separator is None else separator
                raise _Raise(Found("invalid inline table\nexpected `}`", where, i))
            if text[i] != "=":
                raise Unreadable("=")
            value, i = self.value(skip_space(text, i + 1), depth)
            pairs.append((keys[:-1], keys[-1], value))
            i = skip_space(text, i)
            if text[i] == ",":
                separator = i
                i = skip_space(text, i + 1)
            elif text[i] != "}":
                raise Unreadable("inline table")
        self.pairs(pairs, start, i + 1)
        return i + 1

    @staticmethod
    def pairs(pairs: list, start: int, detect: int) -> None:
        try:
            _table_from_pairs(pairs)
        except _Custom as err:
            raise _Raise(Found(str(err), start, detect)) from None


def _integer_error(token: str) -> str | None:
    """Rust's ``ParseIntError`` text if the literal does not fit in an i64."""
    body = token.replace("_", "")
    if body[:2] in ("0x", "0o", "0b"):
        digits = body[2:].lstrip("0") or "0"
        if len(digits) > 64 or int(digits, _BASES[body[1]]) > I64_MAX:
            return TOO_LARGE
        return None
    negative = body.startswith("-")
    digits = body.lstrip("+-")
    # i64 has at most 19 digits; checking the length first keeps int() off huge literals.
    if len(digits) > 19 or int(digits) > I64_MAX + negative:
        return TOO_SMALL if negative else TOO_LARGE
    return None


# -- lexing helpers, shared with toml_read ------------------------------------------


def skip_space(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t":
        i += 1
    return i


def skip_blank(text: str, i: int) -> int:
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


def decode_key_part(raw: str) -> str:
    """A quoted key part as written to its text."""
    return raw[1:-1] if raw[0] == "'" else tomllib.loads(f"k = {raw}")["k"]


def skip_string(text: str, i: int) -> int:
    """Index just past the string that starts at ``i`` (any of TOML's four kinds).

    Raises ``Unreadable`` if the string is not closed."""
    quote = text[i]
    escapes = quote == '"'
    end = len(text)
    if text.startswith(quote * 3, i):
        j = i + 3
        while j < end:
            if escapes and text[j] == "\\":
                j += 2
            elif text.startswith(quote * 3, j):
                j += 3
                # Up to two more quotes still belong to the string: """a""""" is 'a""'.
                for _ in range(2):
                    if j < end and text[j] == quote:
                        j += 1
                return j
            else:
                j += 1
        raise Unreadable("unclosed string")
    j = i + 1
    while j < end and text[j] != quote:
        j += 2 if escapes and text[j] == "\\" else 1
    if j >= end:
        raise Unreadable("unclosed string")
    return j + 1
