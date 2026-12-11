"""serde_json error texts for ``serde_json::from_str`` of a struct of bools.

A port of serde_json 1.0.151's parser errors ("key must be a string at line 1 column 2")
and of serde's derive errors (missing field, duplicate field, invalid length, invalid type),
enough to reproduce what ``get_wake_policy`` reports for corrupt stored text. Positions follow
serde_json's ``StrRead``: ``error`` points at the last byte read, ``peek_error`` at the next.
"""

from __future__ import annotations

import math
from decimal import Decimal

from src.agents.store.jsontext import string_text


def f64_display(value: float) -> str:
    """Rust's ``Display`` for ``f64``: shortest digits, never an exponent, ``5`` not ``5.0``."""
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    text = repr(value)
    if "e" in text or "E" in text:
        text = format(Decimal(text), "f")
    if text.endswith(".0"):
        text = text[:-2]
    return text


class SerdeError(Exception):
    def __init__(self, message: str, line: int = 0, column: int = 0) -> None:
        text = f"{message} at line {line} column {column}" if line else message
        super().__init__(text)


class _Reader:
    """serde_json ``StrRead`` positions: ``error`` points at the last byte read,
    ``peek_error`` at the next one."""

    def __init__(self, text: str) -> None:
        self.b = text.encode("utf-8")
        self.i = 0

    def _position(self, index: int) -> tuple[int, int]:
        head = self.b[:index]
        line = head.count(b"\n") + 1
        start = head.rfind(b"\n") + 1
        return line, index - start

    def error(self, message: str) -> SerdeError:
        return SerdeError(message, *self._position(self.i))

    def peek_error(self, message: str) -> SerdeError:
        return SerdeError(message, *self._position(min(self.i + 1, len(self.b))))

    def peek(self) -> int | None:
        return self.b[self.i] if self.i < len(self.b) else None

    def next(self) -> int | None:
        c = self.peek()
        if c is not None:
            self.i += 1
        return c

    def whitespace(self) -> int | None:
        while self.peek() in (0x20, 0x0A, 0x09, 0x0D):
            self.i += 1
        return self.peek()

    def ident(self, rest: bytes) -> None:
        for expected in rest:
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if c != expected:
                raise self.error("expected ident")

    def string(self) -> str:
        """After the opening quote."""
        out = bytearray()
        while True:
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a string")
            if c == 0x22:
                return out.decode("utf-8", errors="replace")
            if c < 0x20:
                raise self.error("control character (\\u0000-\\u001F) found while parsing a string")
            if c != 0x5C:
                out.append(c)
                continue
            e = self.next()
            if e is None:
                raise self.error("EOF while parsing a string")
            simple = {0x22: b'"', 0x5C: b"\\", 0x2F: b"/", 0x62: b"\b", 0x66: b"\f",
                      0x6E: b"\n", 0x72: b"\r", 0x74: b"\t"}
            if e in simple:
                out += simple[e]
            elif e == 0x75:
                out += chr(self._hex4()).encode("utf-8", errors="surrogatepass")
            else:
                raise self.error("invalid escape")

    def _hex4(self) -> int:
        value = 0
        for _ in range(4):
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a string")
            digit = bytes([c]).decode("latin-1")
            if digit not in "0123456789abcdefABCDEF":
                raise self.error("invalid escape")
            value = value * 16 + int(digit, 16)
        return value

    def number(self) -> tuple[str, object]:
        """A JSON number from the current byte: ("integer", int) or ("float", float)."""
        start = self.i
        if self.peek() == 0x2D:
            self.i += 1
        c = self.next()
        if c is None:
            raise self.error("EOF while parsing a value")
        if not 0x30 <= c <= 0x39:
            raise self.error("invalid number")
        if c != 0x30:
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        is_float = False
        if self.peek() == 0x2E:
            is_float = True
            self.i += 1
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if not 0x30 <= c <= 0x39:
                raise self.error("invalid number")
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        if self.peek() in (0x65, 0x45):
            is_float = True
            self.i += 1
            if self.peek() in (0x2B, 0x2D):
                self.i += 1
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if not 0x30 <= c <= 0x39:
                raise self.error("invalid number")
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        text = self.b[start:self.i].decode("ascii")
        if not is_float and -(2**63) <= int(text) < 2**64:
            return "integer", int(text)
        return "float", float(text)

    def next_key(self, first: bool) -> str | None:
        """``MapAccess::next_key_seed``: the next key, or None at ``}`` (not consumed)."""
        c = self.whitespace()
        if c == 0x7D:
            return None
        if c == 0x2C and not first:
            self.i += 1
            c = self.whitespace()
        elif c is None:
            raise self.peek_error("EOF while parsing an object")
        elif not first:
            raise self.peek_error("expected `,` or `}`")
        if c == 0x22:
            self.i += 1
            return self.string()
        if c == 0x7D:
            raise self.peek_error("trailing comma")
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        raise self.peek_error("key must be a string")

    def colon(self) -> None:
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing an object")
        if c != 0x3A:
            raise self.peek_error("expected `:`")
        self.i += 1

    def next_element(self, first: bool) -> bool:
        """``SeqAccess::next_element_seed`` up to the element: False at ``]`` (not consumed)."""
        c = self.whitespace()
        if c == 0x5D:
            return False
        if c == 0x2C and not first:
            self.i += 1
            c = self.whitespace()
        elif c is None:
            raise self.peek_error("EOF while parsing a list")
        elif not first:
            raise self.peek_error("expected `,` or `]`")
        if c == 0x5D:
            raise self.peek_error("trailing comma")
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        return True

    def end_seq(self) -> None:
        c = self.whitespace()
        if c == 0x5D:
            self.i += 1
            return
        if c == 0x2C:
            self.i += 1
            raise self.peek_error("trailing comma" if self.whitespace() == 0x5D else "trailing characters")
        raise self.peek_error("EOF while parsing a list" if c is None else "trailing characters")

    def skip_value(self) -> None:
        """Parse and drop one value (``ignore_value``)."""
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        if c in (0x6E, 0x74, 0x66):
            self.i += 1
            self.ident({0x6E: b"ull", 0x74: b"rue", 0x66: b"alse"}[c])
        elif c == 0x2D or 0x30 <= c <= 0x39:
            self.number()
        elif c == 0x22:
            self.i += 1
            self.string()
        elif c == 0x5B:
            self.i += 1
            first = True
            while self.next_element(first):
                first = False
                self.skip_value()
            self.i += 1
        elif c == 0x7B:
            self.i += 1
            first = True
            while self.next_key(first) is not None:
                first = False
                self.colon()
                self.skip_value()
            self.i += 1
        else:
            raise self.peek_error("expected value")

    def unexpected(self) -> str:
        """``peek_invalid_type``: read the value and name it as serde's ``Unexpected``."""
        c = self.peek()
        if c == 0x6E:
            self.i += 1
            self.ident(b"ull")
            return "null"
        if c in (0x74, 0x66):
            self.i += 1
            self.ident(b"rue" if c == 0x74 else b"alse")
            return f"boolean `{'true' if c == 0x74 else 'false'}`"
        if c == 0x2D or (c is not None and 0x30 <= c <= 0x39):
            kind, value = self.number()
            if kind == "integer":
                return f"integer `{value}`"
            text = f64_display(value)
            return f"floating point `{text if any(ch in text for ch in '.inNa') else text + '.0'}`"
        if c == 0x22:
            self.i += 1
            return f"string {string_text(self.string())}"
        if c == 0x5B:
            return "sequence"
        if c == 0x7B:
            return "map"
        raise self.peek_error("expected value")

    def boolean(self) -> bool:
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        if c == 0x74:
            self.i += 1
            self.ident(b"rue")
            return True
        if c == 0x66:
            self.i += 1
            self.ident(b"alse")
            return False
        found = self.unexpected()
        raise self.error(f"invalid type: {found}, expected a boolean")


def parse_bool_struct(text: str, struct: str, fields: tuple[str, ...]) -> dict:
    """``serde_json::from_str`` of a derived struct whose fields are all ``bool``.

    Returns the fields in ``fields`` order; raises ``SerdeError`` with serde's text. Derive
    errors carry no position; serde_json's ``deserialize_struct`` adds one only after
    ``end_map``/``end_seq`` ran, so the column counts the closing bracket (or, for a
    duplicate key, the whitespace after it) that the visitor never reached.
    """
    r = _Reader(text)
    c = r.whitespace()
    if c is None:
        raise r.peek_error("EOF while parsing a value")
    expected = f"struct {struct}"
    found: dict[str, bool] = {}
    if c == 0x7B:
        r.i += 1
        first = True
        while (key := r.next_key(first)) is not None:
            first = False
            if key in fields:
                if key in found:
                    r.whitespace()  # end_map skips whitespace, then fails on the `:`
                    raise r.error(f"duplicate field `{key}`")
                r.colon()
                found[key] = r.boolean()
            else:
                r.colon()
                r.skip_value()
        r.i += 1  # end_map consumes the closing brace before the position is fixed
        for name in fields:
            if name not in found:
                raise r.error(f"missing field `{name}`")
    elif c == 0x5B:
        r.i += 1
        for index, name in enumerate(fields):
            if not r.next_element(index == 0):
                r.i += 1  # end_seq consumes the closing bracket before the position is fixed
                raise r.error(f"invalid length {index}, expected {expected} with {len(fields)} elements")
            found[name] = r.boolean()
        r.end_seq()
    else:
        found_text = r.unexpected()
        raise r.error(f"invalid type: {found_text}, expected {expected}")
    if r.whitespace() is not None:
        raise r.peek_error("trailing characters")
    return {name: found[name] for name in fields}
