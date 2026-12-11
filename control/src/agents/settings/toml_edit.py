"""A format-keeping TOML document, as toml_edit 0.22.27 keeps and prints one.

Rust saves ``settings.toml`` through ``toml_edit::DocumentMut``: comments and spacing of the
parts it does not touch survive, values it sets lose their trailing comment, and tables it
creates land where toml_edit puts them. This module is the part of that model the settings
writers use, ported from ``table.rs``, ``inline_table.rs``, ``index.rs`` and ``encode.rs``,
with string and key quoting from toml_write 0.1.2 (``string.rs``). ``toml_layout.parse``
builds a document from text; ``DocumentMut()`` is ``DocumentMut::new()``.

Decor and raw text are ``None`` where toml_edit holds no value, so the printer's defaults
apply there and only there, as in Rust. Python ``None`` in an item slot is ``Item::None``:
the key keeps its slot (and its spelling) but nothing is printed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT_ROOT_DECOR = ("", "")
DEFAULT_KEY_DECOR = ("", " ")
DEFAULT_TABLE_DECOR = ("\n", "")
DEFAULT_KEY_PATH_DECOR = ("", "")
DEFAULT_INLINE_KEY_DECOR = (" ", " ")
DEFAULT_VALUE_DECOR = (" ", "")
DEFAULT_TRAILING_VALUE_DECOR = (" ", " ")
DEFAULT_LEADING_VALUE_DECOR = ("", "")


class TomlEditPanic(RuntimeError):
    """Where toml_edit's ``IndexMut`` panics (``index not found``): Rust would abort the call."""


@dataclass
class Decor:
    prefix: str | None = None
    suffix: str | None = None


@dataclass
class Key:
    name: str
    raw: str | None = None  # the key as written; None = toml_write's default spelling
    leaf: Decor = field(default_factory=Decor)
    dotted: Decor = field(default_factory=Decor)


@dataclass
class Value:
    """A scalar: ``raw`` as written, or a fresh ``fresh`` (str, int or bool) printed by default."""

    raw: str | None = None
    fresh: object = None
    decor: Decor = field(default_factory=Decor)


@dataclass
class Array:
    values: list = field(default_factory=list)  # Value, Array or InlineTable
    trailing_comma: bool = False
    trailing: str | None = None
    decor: Decor = field(default_factory=Decor)


@dataclass
class InlineTable:
    items: dict = field(default_factory=dict)  # name -> [Key, item]
    preamble: str | None = None
    decor: Decor = field(default_factory=Decor)
    implicit: bool = False
    dotted: bool = False


@dataclass
class Table:
    items: dict = field(default_factory=dict)  # name -> [Key, item]
    decor: Decor = field(default_factory=Decor)
    implicit: bool = False
    dotted: bool = False
    position: int | None = None


@dataclass
class ArrayOfTables:
    tables: list = field(default_factory=list)


@dataclass
class DocumentMut:
    root: Table = field(default_factory=lambda: Table(position=0))
    trailing: str | None = None

    def to_string(self) -> str:
        return render(self)


# -- the map operations the writers use ----------------------------------------------------


def value(fresh: object) -> Value:
    """``toml_edit::value``: a new value with no decor and the default spelling."""
    return Value(fresh=fresh)


def get(container: Table | InlineTable, name: str) -> object:
    """``Table::get``: the item, or ``None`` when missing or ``Item::None``."""
    slot = container.items.get(name)
    return None if slot is None else slot[1]


def contains_key(container: Table | InlineTable, name: str) -> bool:
    return get(container, name) is not None


def entry(container: Table | InlineTable, name: str) -> list:
    """``entry(name).or_insert(Item::None)``: the ``[key, item]`` slot, kept in place."""
    slot = container.items.get(name)
    if slot is None:
        slot = container.items[name] = [Key(name), None]
    return slot


def index_mut(slot: list, name: str) -> list:
    """``item[name]`` on a mutable item held in ``slot`` (``index.rs``)."""
    if slot[1] is None:
        slot[1] = InlineTable(items={name: [Key(name), None]})
    item = slot[1]
    if isinstance(item, (Table, InlineTable)):
        return entry(item, name)
    raise TomlEditPanic("index not found")


def set_item(container: Table | InlineTable, name: str, item: object) -> None:
    """``container[name] = item``."""
    entry(container, name)[1] = item


def remove(container: Table | InlineTable, name: str) -> object:
    """``Table::remove`` (``shift_remove``): later keys move up."""
    slot = container.items.pop(name, None)
    return None if slot is None else slot[1]


def iter_items(container: Table | InlineTable) -> list[tuple[str, object]]:
    """``Table::iter``: every key whose item is not ``Item::None``."""
    return [(name, slot[1]) for name, slot in container.items.items() if slot[1] is not None]


# -- printing (encode.rs) -------------------------------------------------------------------


def _decor_text(text: str | None, default: str) -> str:
    """``RawString::encode_with_default``: explicit text without its ``\\r``s, else the default."""
    return default if text is None else text.replace("\r", "")


def render(doc: DocumentMut) -> str:
    """``impl Display for DocumentMut``."""
    out: list[str] = [_decor_text(doc.root.decor.prefix, DEFAULT_ROOT_DECOR[0])]
    tables: list[tuple[int, Table, list[Key], bool]] = []
    last = [0]

    def visit(table: Table, path: list[Key], is_array: bool) -> None:
        if not table.dotted:
            if table.position is not None:
                last[0] = table.position
            tables.append((last[0], table, list(path), is_array))
        for slot in table.items.values():
            key, item = slot
            if isinstance(item, Table):
                visit(item, path + [key], False)
            elif isinstance(item, ArrayOfTables):
                for child in item.tables:
                    visit(child, path + [key], True)

    visit(doc.root, [], False)
    tables.sort(key=lambda row: row[0])  # stable, as Rust's sort_by_key
    first = [True]
    for _, table, path, is_array in tables:
        _visit_table(out, table, path, is_array, first)
    out.append(_decor_text(doc.root.decor.suffix, DEFAULT_ROOT_DECOR[1]))
    out.append(_decor_text(doc.trailing, ""))
    return "".join(out)


def _visit_table(out: list[str], table: Table, path: list[Key], is_array: bool, first: list[bool]) -> None:
    children = table_values(table)
    visible = not (table.implicit and not children)
    if not path:
        if children:
            first[0] = False
    elif is_array or visible:
        default = ("", DEFAULT_TABLE_DECOR[1]) if first[0] else DEFAULT_TABLE_DECOR
        first[0] = False
        out.append(_decor_text(table.decor.prefix, default[0]))
        out.append("[[" if is_array else "[")
        out.append(_key_path(path, DEFAULT_KEY_PATH_DECOR))
        out.append("]]" if is_array else "]")
        out.append(_decor_text(table.decor.suffix, default[1]))
        out.append("\n")
    for key_path, item in children:
        out.append(_key_path(key_path, DEFAULT_KEY_DECOR))
        out.append("=")
        out.append(encode_value(item, DEFAULT_VALUE_DECOR))
        out.append("\n")


def table_values(table: Table) -> list[tuple[list[Key], object]]:
    """``Table::get_values``: key paths and values, dotted tables flattened in place."""
    values: list[tuple[list[Key], object]] = []

    def walk(container: Table, parent: list[Key]) -> None:
        for key, item in container.items.values():
            path = parent + [key]
            if isinstance(item, Table):
                if item.dotted:
                    walk(item, path)
            elif isinstance(item, InlineTable) and item.dotted:
                _inline_walk(item, path, values)
            elif isinstance(item, (Value, Array, InlineTable)):
                values.append((path, item))

    walk(table, [])
    return values


def _inline_walk(table: InlineTable, parent: list[Key], values: list) -> None:
    for key, item in table.items.values():
        path = parent + [key]
        if isinstance(item, InlineTable) and item.dotted:
            _inline_walk(item, path, values)
        elif isinstance(item, (Value, Array, InlineTable)):
            values.append((path, item))


def _key_path(path: list[Key], default: tuple[str, str]) -> str:
    """``encode_key_path``: the leaf's decor outside, each key's dotted decor between."""
    leaf = path[-1].leaf
    out: list[str] = []
    for index, key in enumerate(path):
        if index == 0:
            out.append(_decor_text(leaf.prefix, default[0]))
        else:
            out.append(".")
            out.append(_decor_text(key.dotted.prefix, DEFAULT_KEY_PATH_DECOR[0]))
        out.append(key.raw if key.raw is not None else key_repr(key.name))
        if index == len(path) - 1:
            out.append(_decor_text(leaf.suffix, default[1]))
        else:
            out.append(_decor_text(key.dotted.suffix, DEFAULT_KEY_PATH_DECOR[1]))
    return "".join(out)


def encode_value(item: object, default: tuple[str, str]) -> str:
    if isinstance(item, Value):
        text = item.raw if item.raw is not None else value_repr(item.fresh)
        return _decor_text(item.decor.prefix, default[0]) + text + _decor_text(item.decor.suffix, default[1])
    if isinstance(item, Array):
        return _encode_array(item, default)
    if isinstance(item, InlineTable):
        return _encode_inline(item, default)
    raise TypeError(f"not a value: {type(item).__name__}")


def _encode_array(array: Array, default: tuple[str, str]) -> str:
    out = [_decor_text(array.decor.prefix, default[0]), "["]
    for index, element in enumerate(array.values):
        if index:
            out.append(",")
        out.append(encode_value(element, DEFAULT_LEADING_VALUE_DECOR if index == 0 else DEFAULT_VALUE_DECOR))
    if array.trailing_comma and array.values:
        out.append(",")
    out.append(_decor_text(array.trailing, ""))
    out.append("]")
    out.append(_decor_text(array.decor.suffix, default[1]))
    return "".join(out)


def _encode_inline(table: InlineTable, default: tuple[str, str]) -> str:
    out = [_decor_text(table.decor.prefix, default[0]), "{", _decor_text(table.preamble, "")]
    children: list = []
    _inline_walk(table, [], children)
    for index, (key_path, item) in enumerate(children):
        if index:
            out.append(",")
        inner = DEFAULT_TRAILING_VALUE_DECOR if index == len(children) - 1 else DEFAULT_VALUE_DECOR
        out.append(_key_path(key_path, DEFAULT_INLINE_KEY_DECOR))
        out.append("=")
        out.append(encode_value(item, inner))
    out.append("}")
    out.append(_decor_text(table.decor.suffix, default[1]))
    return "".join(out)


# -- default spellings (toml_write 0.1.2) ----------------------------------------------------


def value_repr(fresh: object) -> str:
    if isinstance(fresh, bool):
        return "true" if fresh else "false"
    if isinstance(fresh, int):
        return str(fresh)
    if isinstance(fresh, str):
        return string_repr(fresh)
    raise TypeError(f"no TOML spelling for {type(fresh).__name__}")


def _value_metrics(data: bytes) -> tuple[int, int, bool, bool, bool]:
    """``ValueMetrics::calculate``: (max ' run, max " run, escape_codes, escape, newline)."""
    singles = doubles = run_single = run_double = 0
    escape_codes = escape = newline = False
    for byte in data:
        run_single = run_single + 1 if byte == 0x27 else 0
        singles = max(singles, run_single)
        run_double = run_double + 1 if byte == 0x22 else 0
        doubles = max(doubles, run_double)
        if byte == 0x5C:
            escape = True
        elif byte == 0x09:
            pass
        elif byte == 0x0A:
            newline = True
        elif byte <= 0x1F or byte == 0x7F:
            escape_codes = True
    return singles, doubles, escape_codes, escape, newline


LITERAL, BASIC, ML_LITERAL, ML_BASIC = "'", '"', "'''", '"""'


def string_repr(text: str) -> str:
    """``TomlStringBuilder::as_default``: basic, literal, multi-line basic, multi-line literal."""
    data = text.encode("utf-8", "surrogatepass")
    singles, doubles, escape_codes, escape, newline = _value_metrics(data)
    if not (escape_codes or escape or doubles or newline):
        encoding = BASIC
    elif not (escape_codes or singles or newline):
        encoding = LITERAL
    elif not (escape_codes or escape or doubles > 2):
        encoding = ML_BASIC
    elif not (escape_codes or singles > 2):
        encoding = ML_LITERAL
    else:
        encoding = ML_BASIC if newline else BASIC
    return _write_string(data, encoding, newline)


def key_repr(name: str) -> str:
    """``TomlKeyBuilder::as_default``: bare, basic, literal, then basic with escapes."""
    data = name.encode("utf-8", "surrogatepass")
    if data and all(chr(b).isascii() and (chr(b).isalnum() or b in b"-_") for b in data):
        return name
    single = 0x27 in data
    double = 0x22 in data
    escape = 0x5C in data
    escape_codes = any((b <= 0x1F and b != 0x09) or b == 0x7F for b in data)
    if not (escape_codes or escape or double):
        encoding = BASIC
    elif not (escape_codes or single):
        encoding = LITERAL
    else:
        encoding = BASIC
    return _write_string(data, encoding, False)


_ESCAPES = {0x08: b"\\b", 0x09: b"\\t", 0x0C: b"\\f", 0x0D: b"\\r", 0x5C: b"\\\\"}


def _write_string(data: bytes, encoding: str, newline: bool) -> str:
    """``write_toml_value`` in toml_write's ``string.rs``."""
    multi = encoding in (ML_LITERAL, ML_BASIC)
    out = bytearray(encoding.encode())
    if newline and multi:
        out += b"\n"
    if encoding in (LITERAL, ML_LITERAL):
        out += data
    else:
        limit = 2 if multi else 0
        stream = data
        while stream:
            end = 0
            escaped = None
            run = 0
            for index, byte in enumerate(stream):
                if byte == 0x22:
                    run += 1
                    if run > limit:
                        escaped = b'\\"'
                        break
                else:
                    run = 0
                if byte in _ESCAPES:
                    escaped = _ESCAPES[byte]
                    break
                if byte == 0x0A and not multi:
                    escaped = b"\\n"
                    break
                if byte != 0x0A and byte != 0x22 and (byte <= 0x1F or byte == 0x7F):
                    break
                end = index + 1
            out += stream[:end]
            if escaped is not None:
                out += escaped
                stream = stream[end + 1 :]
            else:
                stream = stream[end:]
                if stream:
                    out += f"\\u{stream[0]:04X}".encode()
                    stream = stream[1:]
    out += encoding.encode()
    return out.decode("utf-8", "surrogatepass")
