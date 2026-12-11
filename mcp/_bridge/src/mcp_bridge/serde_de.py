"""JSON reading ported from ``serde_json`` 1.0.151 (``de.rs`` and ``read.rs``).

The Rust bridges read JSON with ``serde_json::from_str`` and print its errors,
so the Python servers parse with this port instead of ``json.loads``: the
same inputs are accepted, numbers come out as the same ``f64``/``i64``/``u64``
(serde's default build, without ``float_roundtrip``), and refusals carry
serde's message and ``at line L column C`` (columns count UTF-8 bytes).

``from_str`` reads a ``serde_json::Value``. ``from_str_struct`` reads a
``#[derive(Deserialize)]`` struct whose fields are ``String`` or
``#[serde(default)] Vec<String>``, the shape of clipstudio's ``RawConfig``.
"""

from __future__ import annotations

import re
from typing import Any

from . import serde_text

EOF_LIST = "EOF while parsing a list"
EOF_OBJECT = "EOF while parsing an object"
EOF_STRING = "EOF while parsing a string"
EOF_VALUE = "EOF while parsing a value"
EXPECTED_COLON = "expected `:`"
EXPECTED_LIST_COMMA_OR_END = "expected `,` or `]`"
EXPECTED_OBJECT_COMMA_OR_END = "expected `,` or `}`"
EXPECTED_IDENT = "expected ident"
EXPECTED_VALUE = "expected value"
INVALID_ESCAPE = "invalid escape"
INVALID_NUMBER = "invalid number"
NUMBER_OUT_OF_RANGE = "number out of range"
CONTROL_CHARACTER = "control character (\\u0000-\\u001F) found while parsing a string"
KEY_MUST_BE_A_STRING = "key must be a string"
LONE_LEADING_SURROGATE = "lone leading surrogate in hex escape"
TRAILING_COMMA = "trailing comma"
TRAILING_CHARACTERS = "trailing characters"
UNEXPECTED_END_OF_HEX_ESCAPE = "unexpected end of hex escape"
RECURSION_LIMIT_EXCEEDED = "recursion limit exceeded"

_U64_MAX = 2**64 - 1
_I32_MAX = 2**31 - 1
_I32_MIN = -(2**31)
_POW10 = [float(f"1e{k}") for k in range(309)]
_STRING_STOP = re.compile(rb'["\\\x00-\x1f]')
_WHITESPACE = re.compile(rb"[ \n\t\r]*")
_DIGITS = re.compile(rb"[0-9]*")
_HEX = frozenset(b"0123456789abcdefABCDEF")
_ESCAPES = {
    ord('"'): b'"',
    ord("\\"): b"\\",
    ord("/"): b"/",
    ord("b"): b"\x08",
    ord("f"): b"\x0c",
    ord("n"): b"\n",
    ord("r"): b"\r",
    ord("t"): b"\t",
}

STRING = "string"  # a String field
STRING_LIST = "string_list"  # a #[serde(default)] Vec<String> field


class SerdeError(ValueError):
    """A ``serde_json::Error``; ``str()`` is its ``Display``."""


class _Custom(Exception):
    """A ``de::Error::custom`` error, positioned later by ``fix_position``."""


def _overflow(a: int, b: int, c: int) -> bool:
    return a >= c // 10 and (a > c // 10 or b > c % 10)


def _is_digit(ch: int) -> bool:
    return 0x30 <= ch <= 0x39


class _Deserializer:
    def __init__(self, text: str) -> None:
        self.s = text.encode("utf-8", "surrogatepass")
        self.n = len(self.s)
        self.i = 0
        self.remaining_depth = 128

    # -- Read --------------------------------------------------------------

    def _position(self, index: int) -> tuple[int, int]:
        start = self.s.rfind(b"\n", 0, index) + 1
        return 1 + self.s.count(b"\n", 0, start), index - start

    def error(self, message: str) -> SerdeError:
        line, column = self._position(self.i)
        return SerdeError(f"{message} at line {line} column {column}")

    def peek_error(self, message: str) -> SerdeError:
        line, column = self._position(min(self.n, self.i + 1))
        return SerdeError(f"{message} at line {line} column {column}")

    def fix(self, exc: _Custom) -> SerdeError:
        return self.error(str(exc))

    def peek(self) -> int | None:
        return self.s[self.i] if self.i < self.n else None

    def peek_or_null(self) -> int:
        return self.s[self.i] if self.i < self.n else 0

    def next_char(self) -> int | None:
        if self.i < self.n:
            self.i += 1
            return self.s[self.i - 1]
        return None

    def next_char_or_null(self) -> int:
        ch = self.next_char()
        return 0 if ch is None else ch

    def parse_whitespace(self) -> int | None:
        self.i = _WHITESPACE.match(self.s, self.i).end()
        return self.peek()

    def end(self) -> None:
        if self.parse_whitespace() is not None:
            raise self.peek_error(TRAILING_CHARACTERS)

    # -- strings -----------------------------------------------------------

    def parse_str(self) -> str:
        """After the opening quote; ``SliceRead::parse_str_bytes`` validating."""
        scratch = bytearray()
        start = self.i
        while True:
            match = _STRING_STOP.search(self.s, self.i)
            if match is None:
                self.i = self.n
                raise self.error(EOF_STRING)
            self.i = match.start()
            ch = self.s[self.i]
            if ch == 0x22:
                scratch += self.s[start : self.i]
                self.i += 1
                return scratch.decode("utf-8", "surrogatepass")
            if ch == 0x5C:
                scratch += self.s[start : self.i]
                self.i += 1
                self._parse_escape(scratch)
                start = self.i
            else:
                self.i += 1
                raise self.error(CONTROL_CHARACTER)

    def _next_or_eof(self) -> int:
        ch = self.next_char()
        if ch is None:
            raise self.error(EOF_STRING)
        return ch

    def _peek_or_eof(self) -> int:
        ch = self.peek()
        if ch is None:
            raise self.error(EOF_STRING)
        return ch

    def _parse_escape(self, scratch: bytearray) -> None:
        ch = self._next_or_eof()
        simple = _ESCAPES.get(ch)
        if simple is not None:
            scratch += simple
        elif ch == 0x75:
            self._parse_unicode_escape(scratch)
        else:
            raise self.error(INVALID_ESCAPE)

    def _decode_hex_escape(self) -> int:
        if self.n - self.i < 4:
            self.i = self.n
            raise self.error(EOF_STRING)
        digits = self.s[self.i : self.i + 4]
        self.i += 4
        if not all(d in _HEX for d in digits):
            raise self.error(INVALID_ESCAPE)
        return int(digits, 16)

    def _parse_unicode_escape(self, scratch: bytearray) -> None:
        n = self._decode_hex_escape()
        if 0xDC00 <= n <= 0xDFFF:
            raise self.error(LONE_LEADING_SURROGATE)
        if n < 0xD800 or n > 0xDBFF:
            scratch += chr(n).encode("utf-8")
            return
        n1 = n
        if self._peek_or_eof() == 0x5C:
            self.i += 1
        else:
            self.i += 1
            raise self.error(UNEXPECTED_END_OF_HEX_ESCAPE)
        if self._peek_or_eof() == 0x75:
            self.i += 1
        else:
            self.i += 1
            raise self.error(UNEXPECTED_END_OF_HEX_ESCAPE)
        n2 = self._decode_hex_escape()
        if n2 < 0xDC00 or n2 > 0xDFFF:
            raise self.error(LONE_LEADING_SURROGATE)
        scratch += chr((((n1 - 0xD800) << 10) | (n2 - 0xDC00)) + 0x10000).encode("utf-8")

    def ignore_str(self) -> None:
        while True:
            match = _STRING_STOP.search(self.s, self.i)
            if match is None:
                self.i = self.n
                raise self.error(EOF_STRING)
            self.i = match.start()
            ch = self.s[self.i]
            if ch == 0x22:
                self.i += 1
                return
            if ch == 0x5C:
                self.i += 1
                self._ignore_escape()
            else:
                raise self.error(CONTROL_CHARACTER)

    def _ignore_escape(self) -> None:
        ch = self._next_or_eof()
        if ch in _ESCAPES:
            return
        if ch == 0x75:
            self._decode_hex_escape()
            return
        raise self.error(INVALID_ESCAPE)

    # -- idents and numbers -------------------------------------------------

    def parse_ident(self, ident: bytes) -> None:
        for expected in ident:
            ch = self.next_char()
            if ch is None:
                raise self.error(EOF_VALUE)
            if ch != expected:
                raise self.error(EXPECTED_IDENT)

    def parse_integer(self, positive: bool) -> int | float:
        ch = self.next_char()
        if ch is None:
            raise self.error(EOF_VALUE)
        if ch == 0x30:
            if _is_digit(self.peek_or_null()):
                raise self.peek_error(INVALID_NUMBER)
            return self.parse_number(positive, 0)
        if not _is_digit(ch):
            raise self.error(INVALID_NUMBER)
        significand = ch - 0x30
        while True:
            c = self.peek_or_null()
            if not _is_digit(c):
                return self.parse_number(positive, significand)
            digit = c - 0x30
            if _overflow(significand, digit, _U64_MAX):
                return self.parse_long_integer(positive, significand)
            self.i += 1
            significand = significand * 10 + digit

    def parse_number(self, positive: bool, significand: int) -> int | float:
        c = self.peek_or_null()
        if c == 0x2E:
            return self.parse_decimal(positive, significand, 0)
        if c in (0x65, 0x45):
            return self.parse_exponent(positive, significand, 0)
        if positive:
            return significand
        # (significand as i64).wrapping_neg(); a non-negative result is -0 or
        # an underflow, which serde reads as an f64.
        as_i64 = significand - 2**64 if significand >= 2**63 else significand
        neg = -as_i64 if as_i64 != -(2**63) else as_i64
        if neg >= 0:
            return -float(significand)
        return neg

    def parse_decimal(self, positive: bool, significand: int, exponent_before: int) -> float:
        self.i += 1
        exponent_after = 0
        while _is_digit(c := self.peek_or_null()):
            digit = c - 0x30
            if _overflow(significand, digit, _U64_MAX):
                return self.parse_decimal_overflow(
                    positive, significand, exponent_before + exponent_after
                )
            self.i += 1
            significand = significand * 10 + digit
            exponent_after -= 1
        if exponent_after == 0:
            if self.peek() is not None:
                raise self.peek_error(INVALID_NUMBER)
            raise self.peek_error(EOF_VALUE)
        exponent = exponent_before + exponent_after
        if self.peek_or_null() in (0x65, 0x45):
            return self.parse_exponent(positive, significand, exponent)
        return self.f64_from_parts(positive, significand, exponent)

    def parse_exponent(self, positive: bool, significand: int, starting_exp: int) -> float:
        self.i += 1
        positive_exp = True
        c = self.peek_or_null()
        if c == 0x2B:
            self.i += 1
        elif c == 0x2D:
            self.i += 1
            positive_exp = False
        ch = self.next_char()
        if ch is None:
            raise self.error(EOF_VALUE)
        if not _is_digit(ch):
            raise self.error(INVALID_NUMBER)
        exp = ch - 0x30
        while _is_digit(c := self.peek_or_null()):
            self.i += 1
            digit = c - 0x30
            if _overflow(exp, digit, _I32_MAX):
                return self.parse_exponent_overflow(positive, significand == 0, positive_exp)
            exp = exp * 10 + digit
        final = starting_exp + exp if positive_exp else starting_exp - exp
        return self.f64_from_parts(positive, significand, max(_I32_MIN, min(_I32_MAX, final)))

    def parse_exponent_overflow(self, positive: bool, zero: bool, positive_exp: bool) -> float:
        if not zero and positive_exp:
            raise self.error(NUMBER_OUT_OF_RANGE)
        self.i = _DIGITS.match(self.s, self.i).end()
        return 0.0 if positive else -0.0

    def parse_long_integer(self, positive: bool, significand: int) -> float:
        end = _DIGITS.match(self.s, self.i).end()
        exponent = end - self.i
        self.i = end
        c = self.peek_or_null()
        if c == 0x2E:
            return self.parse_decimal(positive, significand, exponent)
        if c in (0x65, 0x45):
            return self.parse_exponent(positive, significand, exponent)
        return self.f64_from_parts(positive, significand, exponent)

    def parse_decimal_overflow(self, positive: bool, significand: int, exponent: int) -> float:
        self.i = _DIGITS.match(self.s, self.i).end()
        if self.peek_or_null() in (0x65, 0x45):
            return self.parse_exponent(positive, significand, exponent)
        return self.f64_from_parts(positive, significand, exponent)

    def f64_from_parts(self, positive: bool, significand: int, exponent: int) -> float:
        f = float(significand)
        while True:
            k = abs(exponent)
            if k < len(_POW10):
                if exponent >= 0:
                    f *= _POW10[k]
                    if f == float("inf"):
                        raise self.error(NUMBER_OUT_OF_RANGE)
                else:
                    f /= _POW10[k]
                break
            if f == 0.0:
                break
            if exponent >= 0:
                raise self.error(NUMBER_OUT_OF_RANGE)
            f /= 1e308
            exponent += 308
        return f if positive else -f

    def ignore_integer(self) -> None:
        ch = self.next_char_or_null()
        if ch == 0x30:
            if _is_digit(self.peek_or_null()):
                raise self.peek_error(INVALID_NUMBER)
        elif _is_digit(ch):
            self.i = _DIGITS.match(self.s, self.i).end()
        else:
            raise self.error(INVALID_NUMBER)
        c = self.peek_or_null()
        if c == 0x2E:
            self.ignore_decimal()
        elif c in (0x65, 0x45):
            self.ignore_exponent()

    def ignore_decimal(self) -> None:
        self.i += 1
        end = _DIGITS.match(self.s, self.i).end()
        if end == self.i:
            raise self.peek_error(INVALID_NUMBER)
        self.i = end
        if self.peek_or_null() in (0x65, 0x45):
            self.ignore_exponent()

    def ignore_exponent(self) -> None:
        self.i += 1
        if self.peek_or_null() in (0x2B, 0x2D):
            self.i += 1
        if not _is_digit(self.next_char_or_null()):
            raise self.error(INVALID_NUMBER)
        self.i = _DIGITS.match(self.s, self.i).end()

    # -- Value -------------------------------------------------------------

    def _descend(self) -> None:
        self.remaining_depth -= 1
        if self.remaining_depth == 0:
            raise self.peek_error(RECURSION_LIMIT_EXCEEDED)

    def end_seq(self) -> None:
        peek = self.parse_whitespace()
        if peek == 0x5D:
            self.i += 1
        elif peek == 0x2C:
            self.i += 1
            if self.parse_whitespace() == 0x5D:
                raise self.peek_error(TRAILING_COMMA)
            raise self.peek_error(TRAILING_CHARACTERS)
        elif peek is not None:
            raise self.peek_error(TRAILING_CHARACTERS)
        else:
            raise self.peek_error(EOF_LIST)

    def end_map(self) -> None:
        peek = self.parse_whitespace()
        if peek == 0x7D:
            self.i += 1
        elif peek == 0x2C:
            raise self.peek_error(TRAILING_COMMA)
        elif peek is not None:
            raise self.peek_error(TRAILING_CHARACTERS)
        else:
            raise self.peek_error(EOF_OBJECT)

    def _compound(self, visit: Any, end: Any) -> Any:
        """``check_recursion!`` around a visit, then ``end_seq``/``end_map``.

        The end runs even when the visit failed (its error wins), so a custom
        error is positioned after it, as in Rust.
        """
        self._descend()
        self.i += 1
        failure: BaseException | None = None
        result = None
        try:
            result = visit()
        except (SerdeError, _Custom) as exc:
            failure = exc
        self.remaining_depth += 1
        try:
            end()
        except SerdeError as exc:
            if failure is None:
                failure = exc
        if failure is not None:
            raise failure
        return result

    def has_next_element(self, state: list[bool]) -> bool:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_LIST)
        if peek == 0x5D:
            return False
        if state[0]:
            state[0] = False
            return True
        if peek == 0x2C:
            self.i += 1
            peek = self.parse_whitespace()
            if peek == 0x5D:
                raise self.peek_error(TRAILING_COMMA)
            if peek is None:
                raise self.peek_error(EOF_VALUE)
            return True
        raise self.peek_error(EXPECTED_LIST_COMMA_OR_END)

    def has_next_key(self, state: list[bool]) -> bool:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_OBJECT)
        if peek == 0x7D:
            return False
        if state[0]:
            state[0] = False
            if peek == 0x22:
                return True
            raise self.peek_error(KEY_MUST_BE_A_STRING)
        if peek == 0x2C:
            self.i += 1
            peek = self.parse_whitespace()
            if peek == 0x22:
                return True
            if peek == 0x7D:
                raise self.peek_error(TRAILING_COMMA)
            if peek is not None:
                raise self.peek_error(KEY_MUST_BE_A_STRING)
            raise self.peek_error(EOF_VALUE)
        raise self.peek_error(EXPECTED_OBJECT_COMMA_OR_END)

    def map_key(self) -> str:
        self.i += 1
        return self.parse_str()

    def parse_object_colon(self) -> None:
        peek = self.parse_whitespace()
        if peek == 0x3A:
            self.i += 1
        elif peek is not None:
            raise self.peek_error(EXPECTED_COLON)
        else:
            raise self.peek_error(EOF_OBJECT)

    def deserialize_any(self) -> Any:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_VALUE)
        if peek == 0x6E:
            self.i += 1
            self.parse_ident(b"ull")
            return None
        if peek == 0x74:
            self.i += 1
            self.parse_ident(b"rue")
            return True
        if peek == 0x66:
            self.i += 1
            self.parse_ident(b"alse")
            return False
        if peek == 0x2D:
            self.i += 1
            return self.parse_integer(False)
        if _is_digit(peek):
            return self.parse_integer(True)
        if peek == 0x22:
            self.i += 1
            return self.parse_str()
        if peek == 0x5B:
            return self._compound(self._value_seq, self.end_seq)
        if peek == 0x7B:
            return self._compound(self._value_map, self.end_map)
        raise self.peek_error(EXPECTED_VALUE)

    def _value_seq(self) -> list[Any]:
        state = [True]
        out = []
        while self.has_next_element(state):
            out.append(self.deserialize_any())
        return out

    def _value_map(self) -> dict[str, Any]:
        state = [True]
        out: dict[str, Any] = {}
        while self.has_next_key(state):
            key = self.map_key()
            self.parse_object_colon()
            out[key] = self.deserialize_any()
        return out

    # -- derived structs ---------------------------------------------------

    def ignore_value(self) -> None:
        stack = bytearray()
        enclosing: int | None = None
        while True:
            peek = self.parse_whitespace()
            if peek is None:
                raise self.peek_error(EOF_VALUE)
            frame: int | None = None
            if peek == 0x6E:
                self.i += 1
                self.parse_ident(b"ull")
            elif peek == 0x74:
                self.i += 1
                self.parse_ident(b"rue")
            elif peek == 0x66:
                self.i += 1
                self.parse_ident(b"alse")
            elif peek == 0x2D:
                self.i += 1
                self.ignore_integer()
            elif _is_digit(peek):
                self.ignore_integer()
            elif peek == 0x22:
                self.i += 1
                self.ignore_str()
            elif peek in (0x5B, 0x7B):
                if enclosing is not None:
                    stack.append(enclosing)
                    enclosing = None
                self.i += 1
                frame = peek
            else:
                raise self.peek_error(EXPECTED_VALUE)

            if frame is not None:
                accept_comma = False
            elif enclosing is not None:
                accept_comma, frame, enclosing = True, enclosing, None
            elif stack:
                accept_comma, frame = True, stack.pop()
            else:
                return

            while True:
                peek = self.parse_whitespace()
                if peek == 0x2C and accept_comma:
                    self.i += 1
                    break
                if (peek == 0x5D and frame == 0x5B) or (peek == 0x7D and frame == 0x7B):
                    pass
                elif peek is not None:
                    if accept_comma:
                        raise self.peek_error(
                            EXPECTED_LIST_COMMA_OR_END if frame == 0x5B else EXPECTED_OBJECT_COMMA_OR_END
                        )
                    break
                else:
                    raise self.peek_error(EOF_LIST if frame == 0x5B else EOF_OBJECT)
                self.i += 1
                if not stack:
                    return
                frame = stack.pop()
                accept_comma = True

            if frame == 0x7B:
                peek = self.parse_whitespace()
                if peek == 0x22:
                    self.i += 1
                elif peek is not None:
                    raise self.peek_error(KEY_MUST_BE_A_STRING)
                else:
                    raise self.peek_error(EOF_OBJECT)
                self.ignore_str()
                peek = self.parse_whitespace()
                if peek == 0x3A:
                    self.i += 1
                elif peek is not None:
                    raise self.peek_error(EXPECTED_COLON)
                else:
                    raise self.peek_error(EOF_OBJECT)
            enclosing = frame

    def peek_invalid_type(self, expected: str) -> SerdeError:
        """``Deserializer::peek_invalid_type``: the error to raise."""
        peek = self.peek_or_null()
        try:
            if peek == 0x6E:
                self.i += 1
                self.parse_ident(b"ull")
                unexpected = "null"
            elif peek == 0x74:
                self.i += 1
                self.parse_ident(b"rue")
                unexpected = "boolean `true`"
            elif peek == 0x66:
                self.i += 1
                self.parse_ident(b"alse")
                unexpected = "boolean `false`"
            elif peek == 0x2D or _is_digit(peek):
                if peek == 0x2D:
                    self.i += 1
                number = self.parse_integer(peek != 0x2D)
                if isinstance(number, float):
                    unexpected = f"floating point `{serde_text.format_float(number)}`"
                else:
                    unexpected = f"integer `{number}`"
            elif peek == 0x22:
                self.i += 1
                unexpected = f"string {serde_text.debug_str(self.parse_str())}"
            elif peek == 0x5B:
                unexpected = "sequence"
            elif peek == 0x7B:
                unexpected = "map"
            else:
                return self.peek_error(EXPECTED_VALUE)
        except SerdeError as exc:
            return exc
        return self.error(f"invalid type: {unexpected}, expected {expected}")

    def deserialize_str(self) -> str:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_VALUE)
        if peek == 0x22:
            self.i += 1
            return self.parse_str()
        raise self.peek_invalid_type("a string")

    def deserialize_string_seq(self) -> list[str]:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_VALUE)
        if peek != 0x5B:
            raise self.peek_invalid_type("a sequence")

        def visit() -> list[str]:
            state = [True]
            out = []
            while self.has_next_element(state):
                out.append(self.deserialize_str())
            return out

        try:
            return self._compound(visit, self.end_seq)
        except _Custom as exc:
            raise self.fix(exc) from None

    def _field(self, kind: str) -> Any:
        return self.deserialize_str() if kind == STRING else self.deserialize_string_seq()

    def deserialize_struct(self, name: str, fields: list[tuple[str, str]]) -> dict[str, Any]:
        peek = self.parse_whitespace()
        if peek is None:
            raise self.peek_error(EOF_VALUE)
        try:
            if peek == 0x5B:
                return self._compound(lambda: self._struct_seq(name, fields), self.end_seq)
            if peek == 0x7B:
                return self._compound(lambda: self._struct_map(fields), self.end_map)
            raise self.peek_invalid_type(f"struct {name}")
        except _Custom as exc:
            raise self.fix(exc) from None

    def _struct_seq(self, name: str, fields: list[tuple[str, str]]) -> dict[str, Any]:
        count = len(fields)
        expecting = f"struct {name} with {count} element{'' if count == 1 else 's'}"
        state = [True]
        out: dict[str, Any] = {}
        for index, (field, kind) in enumerate(fields):
            if self.has_next_element(state):
                out[field] = self._field(kind)
            elif kind == STRING:
                raise _Custom(f"invalid length {index}, expected {expecting}")
            else:
                out[field] = []
        return out

    def _struct_map(self, fields: list[tuple[str, str]]) -> dict[str, Any]:
        kinds = dict(fields)
        state = [True]
        out: dict[str, Any] = {}
        while self.has_next_key(state):
            key = self.map_key()
            kind = kinds.get(key)
            if kind is not None and key in out:
                raise _Custom(f"duplicate field `{key}`")
            self.parse_object_colon()
            if kind is None:
                self.ignore_value()
            else:
                out[key] = self._field(kind)
        for field, kind in fields:
            if field not in out:
                if kind == STRING:
                    raise _Custom(f"missing field `{field}`")
                out[field] = []
        return out


def from_str(text: str) -> Any:
    """``serde_json::from_str::<Value>``; raises ``SerdeError``."""
    de = _Deserializer(text)
    value = de.deserialize_any()
    de.end()
    return value


def from_str_struct(text: str, name: str, fields: list[tuple[str, str]]) -> dict[str, Any]:
    """``serde_json::from_str`` into a derived struct of ``(field, kind)`` pairs.

    ``kind`` is ``STRING`` (required) or ``STRING_LIST`` (defaults to ``[]``).
    Unknown fields are skipped unread, as ``derive(Deserialize)`` does.
    """
    de = _Deserializer(text)
    value = de.deserialize_struct(name, fields)
    de.end()
    return value
