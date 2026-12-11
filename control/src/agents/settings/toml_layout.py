"""Parse ``settings.toml`` into a ``toml_edit.DocumentMut`` that keeps its layout.

A port of toml_edit 0.22.27's parser (``parser/document.rs``, ``state.rs``, ``key.rs``,
``array.rs``, ``inline_table.rs``): where each comment, blank line and space ends up
(a key's leaf or dotted decor, a value's decor, a header's decor, an array's trailing
text, the document's trailing text), which tables are implicit or dotted, and the header
positions the printer sorts by.

It reads only text that ``toml_read.loads`` has accepted, so it does not repeat toml_edit's
errors: anything unexpected raises ``LayoutError``. Like toml_edit it drops one leading
byte-order mark, and like toml_edit's parser it does not keep the newline that ends a
key/value or header line (the printer writes ``\\n``).
"""

from __future__ import annotations

import re

from src.agents.settings.toml_edit import (
    Array,
    ArrayOfTables,
    Decor,
    DocumentMut,
    InlineTable,
    Key,
    Table,
    Value,
)
from src.agents.settings.toml_read import BOM
from src.agents.settings.toml_rules import BARE, Unreadable, decode_key_part, skip_string

_SCALAR = re.compile(r"[A-Za-z0-9_+\-.:]+")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
_TIME_AFTER_SPACE = re.compile(r" \d{2}:")


class LayoutError(Exception):
    """Text the layout parser cannot follow (it only expects text toml_edit accepts)."""


class _State:
    """``ParseState``: the current table is filled, then moved into the tree."""

    def __init__(self) -> None:
        self.root = Table()
        self.trailing: str | None = None
        self.position = 0
        self.current = Table()
        self.current_is_array = False
        self.current_path: list[Key] = []

    def on_ws(self, text: str) -> None:
        self.trailing = text if self.trailing is None else self.trailing + text

    def on_keyval(self, path: list[Key], key: Key, item: object) -> None:
        key.leaf.prefix = (self.trailing or "") + (key.leaf.prefix or "")
        self.trailing = None
        table = _descend(self.current, path, True)
        if key.name in table.items:
            raise LayoutError(f"duplicate key {key.name}")
        table.items[key.name] = [key, item]

    def on_header(self, path: list[Key], suffix: str, array: bool) -> None:
        self.finalize()
        leading = self.trailing or ""
        self.trailing = None
        parent = _descend(self.root, path[:-1], False)
        key = path[-1]
        if array:
            slot = parent.items.get(key.name)
            if slot is None:
                parent.items[key.name] = [key, ArrayOfTables()]
            elif not isinstance(slot[1], ArrayOfTables):
                raise LayoutError(f"duplicate key {key.name}")
        else:
            slot = parent.items.pop(key.name, None)
            if slot is not None:
                if isinstance(slot[1], Table) and slot[1].implicit and not slot[1].dotted:
                    self.current = slot[1]
                else:
                    raise LayoutError(f"duplicate key {key.name}")
        self.position += 1
        self.current.decor = Decor(leading, suffix)
        self.current.implicit = False
        self.current.dotted = False
        self.current.position = self.position
        self.current_is_array = array
        self.current_path = path

    def finalize(self) -> None:
        table, self.current = self.current, Table()
        path, self.current_path = self.current_path, []
        if not path:
            self.root = table
            return
        parent = _descend(self.root, path[:-1], False)
        key = path[-1]
        if self.current_is_array:
            slot = parent.items.get(key.name)
            if slot is None:
                slot = parent.items[key.name] = [key, ArrayOfTables()]
            slot[1].tables.append(table)
            return
        slot = parent.items.get(key.name)
        if slot is None:
            parent.items[key.name] = [key, table]
        elif isinstance(slot[1], Table) and slot[1].implicit:
            slot[1] = table  # ``mem::swap``: the key already in the map stays
        else:
            raise LayoutError(f"duplicate key {key.name}")


def _descend(table: Table, path: list[Key], dotted: bool) -> Table:
    """``ParseState::descend_path``."""
    for key in path:
        slot = table.items.get(key.name)
        if slot is None:
            child = Table(implicit=True, dotted=dotted)
            table.items[key.name] = [key, child]
            table = child
        elif isinstance(slot[1], ArrayOfTables):
            table = slot[1].tables[-1]
        elif isinstance(slot[1], Table):
            table = slot[1]
        else:
            raise LayoutError(f"key {key.name} is not a table")
    return table


def _inline_descend(table: InlineTable, path: list[Key]) -> InlineTable:
    for key in path:
        slot = table.items.get(key.name)
        if slot is None:
            child = InlineTable(implicit=True, dotted=True)
            table.items[key.name] = [key, child]
            table = child
        elif isinstance(slot[1], InlineTable):
            table = slot[1]
        else:
            raise LayoutError(f"key {key.name} is not a table")
    return table


class _Parser:
    def __init__(self, text: str) -> None:
        self.text = text
        self.end = len(text)

    def peek(self, i: int) -> str:
        return self.text[i] if i < self.end else ""

    def ws(self, i: int) -> int:
        while i < self.end and self.text[i] in " \t":
            i += 1
        return i

    def comment(self, i: int) -> int:
        """``comment``: ``#`` and the rest of the line, not its line ending."""
        while i < self.end and self.text[i] not in "\r\n":
            i += 1
        return i

    def newline(self, i: int) -> int | None:
        if self.text.startswith("\n", i):
            return i + 1
        if self.text.startswith("\r\n", i):
            return i + 2
        return None

    def line_ending(self, i: int) -> int:
        if i >= self.end:
            return i
        after = self.newline(i)
        if after is None:
            raise LayoutError(f"expected a newline at offset {i}")
        return after

    def line_trailing(self, i: int) -> tuple[str, int]:
        """``line_trailing``: ws and a comment (kept), then the line ending (dropped)."""
        start = i
        i = self.ws(i)
        if self.peek(i) == "#":
            i = self.comment(i)
        return self.text[start:i], self.line_ending(i)

    def ws_comment_newline(self, i: int) -> int:
        while True:
            i = self.ws(i)
            char = self.peek(i)
            if char == "#":
                i = self.comment(i)
                after = self.newline(i)
                if after is None:
                    raise LayoutError(f"expected a newline at offset {i}")
                i = after
            elif char in ("\n", "\r") and char:
                after = self.newline(i)
                if after is None:
                    return i
                i = after
            else:
                return i

    # -- keys --------------------------------------------------------------------------

    def key(self, i: int) -> tuple[list[Key], int]:
        """``key``: a dotted key; the first key's leading ws and last key's trailing ws
        become the leaf decor of the last key."""
        keys: list[Key] = []
        while True:
            start = i
            i = self.ws(i)
            pre = self.text[start:i]
            char = self.peek(i)
            if char in ("'", '"'):
                try:
                    stop = skip_string(self.text, i)
                except Unreadable as err:
                    raise LayoutError(str(err)) from None
                raw = self.text[i:stop]
                name = decode_key_part(raw)
            else:
                match = BARE.match(self.text, i)
                if match is None:
                    raise LayoutError(f"no key at offset {i}")
                stop = match.end()
                raw = name = match.group()
            i = stop
            start = i
            i = self.ws(i)
            keys.append(Key(name, raw, Decor(), Decor(pre, self.text[start:i])))
            if self.peek(i) != ".":
                break
            i += 1
        leaf = Decor("", "")
        leaf.prefix, keys[0].dotted.prefix = keys[0].dotted.prefix, ""
        leaf.suffix, keys[-1].dotted.suffix = keys[-1].dotted.suffix, ""
        keys[-1].leaf = leaf
        return keys, i

    # -- values ------------------------------------------------------------------------

    def value(self, i: int) -> tuple[object, int]:
        char = self.peek(i)
        if char in ("'", '"'):
            try:
                stop = skip_string(self.text, i)
            except Unreadable as err:
                raise LayoutError(str(err)) from None
            return Value(raw=self.text[i:stop]), stop
        if char == "[":
            return self.array(i)
        if char == "{":
            return self.inline_table(i)
        match = _SCALAR.match(self.text, i)
        if match is None:
            raise LayoutError(f"no value at offset {i}")
        stop = match.end()
        # A date-time may use a space between date and time: ``1979-05-27 07:32:00Z``.
        if _DATE.match(match.group()) and _TIME_AFTER_SPACE.match(self.text, stop):
            more = _SCALAR.match(self.text, stop + 1)
            if more is not None:
                stop = more.end()
        return Value(raw=self.text[i:stop]), stop

    def array(self, i: int) -> tuple[Array, int]:
        i += 1
        if self.peek(i) == "]":
            return Array(), i + 1
        array = Array()
        while True:
            start = i
            i = self.ws_comment_newline(i)
            if self.peek(i) in ("]", ","):
                i = start  # no element here: what was read is the trailing text
                break
            prefix = self.text[start:i]
            element, i = self.value(i)
            start = i
            i = self.ws_comment_newline(i)
            element.decor = Decor(prefix, self.text[start:i])
            array.values.append(element)
            if self.peek(i) != ",":
                break
            ahead = self.ws_comment_newline(i + 1)
            if self.peek(ahead) == "]":
                array.trailing_comma = True
                i += 1
                break
            i += 1
        start = i
        i = self.ws_comment_newline(i)
        array.trailing = self.text[start:i] if i > start else None
        if self.peek(i) != "]":
            raise LayoutError(f"expected ] at offset {i}")
        return array, i + 1

    def inline_table(self, i: int) -> tuple[InlineTable, int]:
        i += 1
        table = InlineTable()
        pairs: list[tuple[list[Key], Key, object]] = []
        start = i
        probe = self.ws(i)
        if self.peek(probe) != "}":
            while True:
                keys, i = self.key(i)
                if self.peek(i) != "=":
                    raise LayoutError(f"expected = at offset {i}")
                i += 1
                start_pre = i
                i = self.ws(i)
                pre = self.text[start_pre:i]
                item, i = self.value(i)
                start_suf = i
                i = self.ws(i)
                item.decor = Decor(pre, self.text[start_suf:i])
                pairs.append((keys[:-1], keys[-1], item))
                if self.peek(i) != ",":
                    break
                i += 1
            start = i
        i = self.ws(start)
        table.preamble = self.text[start:i] if i > start else None
        if self.peek(i) != "}":
            raise LayoutError(f"expected }} at offset {i}")
        for path, key, item in pairs:
            parent = _inline_descend(table, path)
            if key.name in parent.items:
                raise LayoutError(f"duplicate key {key.name}")
            parent.items[key.name] = [key, item]
        return table, i + 1

    # -- the document ------------------------------------------------------------------

    def document(self) -> DocumentMut:
        state = _State()
        i = 0
        if self.text.startswith(BOM):
            i = 1
        start, i = i, self.ws(i)
        state.on_ws(self.text[start:i])
        while i < self.end:
            char = self.text[i]
            start = i
            if char == "#":
                i = self.line_ending(self.comment(i))
                state.on_ws(self.text[start:i])
            elif char == "[":
                array = self.text.startswith("[[", i)
                path, i = self.key(i + (2 if array else 1))
                close = "]]" if array else "]"
                if not self.text.startswith(close, i):
                    raise LayoutError(f"expected {close} at offset {i}")
                suffix, i = self.line_trailing(i + len(close))
                state.on_header(path, suffix, array)
            elif char in "\r\n":
                after = self.newline(i)
                if after is None:
                    raise LayoutError(f"stray carriage return at offset {i}")
                i = after
                state.on_ws(self.text[start:i])
            else:
                keys, i = self.key(i)
                if self.peek(i) != "=":
                    raise LayoutError(f"expected = at offset {i}")
                i += 1
                start_pre = i
                i = self.ws(i)
                pre = self.text[start_pre:i]
                item, i = self.value(i)
                suffix, i = self.line_trailing(i)
                item.decor = Decor(pre, suffix)
                state.on_keyval(keys[:-1], keys[-1], item)
            start, i = i, self.ws(i)
            state.on_ws(self.text[start:i])
        state.finalize()
        doc = DocumentMut(root=state.root, trailing=state.trailing)
        return doc


def parse(text: str) -> DocumentMut:
    """The layout of ``text``, which ``toml_read.loads`` must already have accepted."""
    try:
        return _Parser(text).document()
    except IndexError as err:  # a scan ran off the end: not text toml_read accepted
        raise LayoutError(str(err)) from None
