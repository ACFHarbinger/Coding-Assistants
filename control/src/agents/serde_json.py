"""serde_json's reader for every JSON that comes from outside: request bodies, provider responses,
transcripts and CLI input. Python's ``json`` accepts more than serde_json does, so read with this.

* ``loads`` / ``loads_bytes``: ``serde_json::from_str`` / ``from_slice`` into a ``Value``. No NaN or
  Infinity literals, numbers read as serde_json 1.0.151 reads them without ``float_roundtrip``
  (an f64 that overflows is an error), no lone surrogates, at most 127 levels of nesting, and bytes
  must be UTF-8. Raises ``ValueError`` (never ``RecursionError``).
* ``serde_number``: one number token as serde_json's ``Value`` (int for U64/I64, else float).
* ``serde_value``: the same rules on a value that is already parsed (a direct route call).
"""

from __future__ import annotations

import copy
import json
import math
import re

I32 = (-(2**31), 2**31 - 1)


def _reject_constant(name: str) -> object:
    raise ValueError(f"{name} is not JSON")


# serde_json de.rs without ``float_roundtrip`` (the CA build does not enable it): a number is a
# u64 significand and a decimal exponent, and the f64 is ``significand as f64`` multiplied or
# divided once by a power of ten. That is not always the correctly rounded value ``float()`` gives.
_POW10 = tuple(float(f"1e{i}") for i in range(309))
_U64_DIV, _U64_MOD = divmod(2**64 - 1, 10)
_I32_DIV, _I32_MOD = divmod(2**31 - 1, 10)
_NUMBER = re.compile(r"(-?)([0-9]+)(?:\.([0-9]+))?(?:[eE]([+-]?)([0-9]+))?")


def _overflows(acc: int, digit: int, div: int, mod: int) -> bool:
    """serde_json's ``overflow!(acc * 10 + digit, MAX)``."""
    return acc >= div and (acc > div or digit > mod)


def _f64_from_parts(positive: bool, significand: int, exponent: int) -> float:
    f = float(significand)
    while True:
        if abs(exponent) < len(_POW10):
            power = _POW10[abs(exponent)]
            if exponent >= 0:
                f *= power
                if math.isinf(f):
                    raise ValueError("number out of range")
            else:
                f /= power
            break
        if f == 0.0:
            break
        if exponent >= 0:
            raise ValueError("number out of range")
        f /= 1e308
        exponent += 308
    return f if positive else -f


def serde_number(token: str) -> int | float:
    """One JSON number token as serde_json's ``Value``: an int for ``U64``/``I64``, else a float.
    ``-0`` and integers outside i64/u64 are floats; ``ValueError`` when the f64 overflows."""
    match = _NUMBER.fullmatch(token)
    if match is None:
        raise ValueError(f"invalid number {token!r}")
    sign, whole, frac, exp_sign, exp_digits = match.groups()
    positive = not sign
    significand = 0
    exponent = 0
    long = False
    for index, char in enumerate(whole):  # parse_integer
        digit = ord(char) - 48
        if _overflows(significand, digit, _U64_DIV, _U64_MOD):
            exponent = len(whole) - index  # parse_long_integer counts the rest
            long = True
            break
        significand = significand * 10 + digit
    if frac is None and exp_digits is None:
        if long:
            return _f64_from_parts(positive, significand, exponent)
        if positive:
            return significand
        if significand == 0 or significand > 2**63:  # "-0" or below i64::MIN
            return -float(significand)
        return -significand
    if frac is not None:  # parse_decimal, then parse_decimal_overflow drops the rest
        for char in frac:
            digit = ord(char) - 48
            if _overflows(significand, digit, _U64_DIV, _U64_MOD):
                break
            significand = significand * 10 + digit
            exponent -= 1
    if exp_digits is None:
        return _f64_from_parts(positive, significand, exponent)
    exp = 0
    for index, char in enumerate(exp_digits):  # parse_exponent
        digit = ord(char) - 48
        if index and _overflows(exp, digit, _I32_DIV, _I32_MOD):
            if significand != 0 and exp_sign != "-":  # parse_exponent_overflow
                raise ValueError("number out of range")
            return 0.0 if positive else -0.0
        exp = exp * 10 + digit
    final = exponent - exp if exp_sign == "-" else exponent + exp
    return _f64_from_parts(positive, significand, max(I32[0], min(I32[1], final)))


def _parse_int(token: str) -> int | float:
    if len(token) < 19 and token != "-0":
        return int(token)
    return serde_number(token)


_SURROGATE = re.compile("[\ud800-\udfff]")


def has_surrogate(text: str) -> bool:
    return _SURROGATE.search(text) is not None


def _check_no_surrogates(value: object) -> None:
    """serde_json refuses a ``\\uXXXX`` escape that leaves a lone UTF-16 surrogate; Python's
    decoder keeps it in the ``str``."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _SURROGATE.search(item):
                raise ValueError("lone leading surrogate in hex escape")
        elif isinstance(item, dict):
            for key, child in item.items():
                if _SURROGATE.search(key):
                    raise ValueError("lone leading surrogate in hex escape")
                stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)


# serde_json's recursion limit: 127 nested arrays/objects parse, 128 fail (de.rs remaining_depth).
MAX_DEPTH = 127


_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
_BRACKET = re.compile(r"[\[\]{}]")


def check_depth(text: str) -> None:
    """Refuse nesting deeper than serde_json allows, before ``json.loads`` can recurse."""
    if text.count("[") + text.count("{") <= MAX_DEPTH:  # exact: depth never exceeds the openers
        return
    depth = 0
    for match in _BRACKET.finditer(_STRING.sub("", text)):
        if match.group() in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("recursion limit exceeded")
        else:
            depth -= 1


def loads(text: str) -> object:
    """``serde_json::from_str::<Value>``; raises ``ValueError``."""
    check_depth(text)
    value = json.loads(text, parse_constant=_reject_constant, parse_float=serde_number,
                       parse_int=_parse_int)
    if "\\u" in text or _SURROGATE.search(text):
        _check_no_surrogates(value)
    return value


def loads_bytes(raw: bytes) -> object:
    """``serde_json::from_slice::<Value>``; invalid UTF-8 is an error."""
    return loads(raw.decode("utf-8"))


def serde_value(value: object) -> object:
    """A copy of a parsed JSON value as serde_json would hold it; raises ``ValueError``.

    Integers are re-read as ``serde_number`` reads them (past u64 / i64 they are f64); non-finite
    floats, integers no f64 holds and strings with lone surrogates are refused. Iterative, so a
    deeply nested value cannot exhaust the stack.
    """
    root = [value]
    stack: list[tuple[list | dict, object]] = [(root, 0)]
    while stack:
        holder, key = stack.pop()
        item = holder[key]  # type: ignore[index]
        if item is None or isinstance(item, bool):
            continue
        if isinstance(item, int):
            try:
                digits = str(item)
            except ValueError:  # past Python's int-to-str digit limit, far past f64
                raise ValueError("number out of range") from None
            holder[key] = serde_number(digits)  # type: ignore[index]
        elif isinstance(item, float):
            if not math.isfinite(item):
                raise ValueError("number out of range")
        elif isinstance(item, str):
            if has_surrogate(item):
                raise ValueError("lone surrogate in a string")
        elif isinstance(item, list):
            copy = list(item)
            holder[key] = copy  # type: ignore[index]
            stack.extend((copy, i) for i in range(len(copy)))
        elif isinstance(item, dict):
            copied: dict = {}
            for name, inner in item.items():
                if has_surrogate(name):
                    raise ValueError("lone surrogate in a string")
                copied[name] = inner
            holder[key] = copied  # type: ignore[index]
            stack.extend((copied, name) for name in copied)
        else:
            raise ValueError(f"not a JSON value: {type(item).__name__}")
    return root[0]


# ---------------------------------------------------------------------------- typed reads with positions
#
# ``from_str(text, ty)`` is ``serde_json::from_str::<T>``: one pass over the bytes, as serde_json's
# ``Deserializer<StrRead>`` (de.rs, read.rs) drives a derived ``Deserialize``. Errors read like
# serde's Display, ``<message> at line L column C``, with the position serde gives:
#
# * syntax errors where the reader stops (``error``) or one byte on (``peek_error``);
# * a visitor's error (wrong type, missing field) where the innermost JSON value that holds it
#   ends, after that seq or map has run ``end_seq``/``end_map`` (``fix_position``);
# * an internally tagged enum reads its object first and its fields afterwards, so their errors
#   have no position at the top level and take the enclosing seq's or struct's otherwise.
#
# ``ty`` is built from the classes below (``STRING``, ``Opt``, ``Seq``, ``Struct``, ``Tagged``, ...).
# The result is the value in serde's object form: a struct is a dict of the fields given, an
# internally tagged enum ``{"kind": .., **fields}``, an externally tagged unit variant its name.

_EOF_VALUE = "EOF while parsing a value"
_EOF_LIST = "EOF while parsing a list"
_EOF_OBJECT = "EOF while parsing an object"
_EOF_STRING = "EOF while parsing a string"
_KEY_STRING = "key must be a string"
_EXPECTED_VALUE = "expected value"
_TRAILING_COMMA = "trailing comma"
_TRAILING_CHARACTERS = "trailing characters"
_INVALID_NUMBER = "invalid number"
_INVALID_ESCAPE = "invalid escape"
_LONE_SURROGATE = "lone leading surrogate in hex escape"
_CONTROL = "control character (\\u0000-\\u001F) found while parsing a string"
_STRING_STOP = re.compile(rb'["\\\x00-\x1f]')
_SIMPLE_ESCAPES = {0x22: b'"', 0x5C: b"\\", 0x2F: b"/", 0x62: b"\b", 0x66: b"\f", 0x6E: b"\n", 0x72: b"\r",
                   0x74: b"\t"}
_HEX = frozenset(b"0123456789abcdefABCDEF")


class SerdeError(ValueError):
    """A ``serde_json::Error``; ``str()`` is its Display. ``line`` 0 means no position yet."""

    def __init__(self, message: str, line: int = 0, column: int = 0) -> None:
        super().__init__(message)
        self.message, self.line, self.column = message, line, column

    def __str__(self) -> str:
        if self.line == 0:
            return self.message
        return f"{self.message} at line {self.line} column {self.column}"


def custom(message: str) -> SerdeError:
    """``de::Error::custom`` (``make_error``): a message that ends in `` at line L column C`` takes
    that position, as serde_json reads it back."""
    start = message.rfind(" at line ")
    if start < 0:
        return SerdeError(message)
    line_start = start + len(" at line ")
    line_end = line_start
    while line_end < len(message) and "0" <= message[line_end] <= "9":
        line_end += 1
    if not message.startswith(" column ", line_end):
        return SerdeError(message)
    column_start = line_end + len(" column ")
    column_end = column_start
    while column_end < len(message) and "0" <= message[column_end] <= "9":
        column_end += 1
    if column_end < len(message) or line_end == line_start or column_end == column_start:
        return SerdeError(message)
    line, column = int(message[line_start:line_end]), int(message[column_start:column_end])
    if line >= 2**64 or column >= 2**64:  # usize::from_str fails
        return SerdeError(message)
    return SerdeError(message[:start], line, column)


def unexpected(kind: str, value: object = None) -> str:
    """serde_json's ``JsonUnexpected`` Display for a value of the wrong type."""
    if kind == "unit":
        return "null"
    if kind == "bool":
        return f"boolean `{'true' if value else 'false'}`"
    if kind in ("u64", "i64"):
        return f"integer `{value}`"
    if kind == "f64":
        from src.agents.store.jsontext import _float_text

        return f"floating point `{_float_text(value)}`"
    if kind == "str":
        from src.agents.settings.text import rust_debug

        return f"string {rust_debug(value)}"
    return {"seq": "sequence", "map": "map", "unit_variant": "unit variant"}[kind]


def invalid_type(kind: str, value: object, expecting: str) -> SerdeError:
    return custom(f"invalid type: {unexpected(kind, value)}, expected {expecting}")


def invalid_value(kind: str, value: object, expecting: str) -> SerdeError:
    return custom(f"invalid value: {unexpected(kind, value)}, expected {expecting}")


def _one_of(names: list[str]) -> str:
    """serde's ``OneOf``."""
    if len(names) == 1:
        return f"`{names[0]}`"
    if len(names) == 2:
        return f"`{names[0]}` or `{names[1]}`"
    return "one of " + ", ".join(f"`{n}`" for n in names)


def unknown_variant(variant: str, names: list[str]) -> SerdeError:
    if not names:
        return custom(f"unknown variant `{variant}`, there are no variants")
    return custom(f"unknown variant `{variant}`, expected {_one_of(names)}")


def _in_seq(count: int, what: str = "sequence") -> str:
    """``ExpectedInSeq`` / ``ExpectedInMap``."""
    return f"1 element in {what}" if count == 1 else f"{count} elements in {what}"


class _Reader:
    """serde_json's ``Deserializer<StrRead>``: the byte cursor, positions and token readers."""

    def __init__(self, text: str) -> None:
        self.data = text.encode("utf-8", "surrogatepass")
        self.i = 0
        self.depth = MAX_DEPTH + 1  # remaining_depth

    # -- positions --------------------------------------------------------------------------

    def _at(self, message: str, index: int) -> SerdeError:
        start_of_line = self.data.rfind(b"\n", 0, index) + 1
        line = 1 + self.data.count(b"\n", 0, start_of_line)
        return SerdeError(message, line, index - start_of_line)

    def error(self, message: str) -> SerdeError:
        """Caused by a byte already read."""
        return self._at(message, self.i)

    def peek_error(self, message: str) -> SerdeError:
        """Caused by the byte peeked at."""
        return self._at(message, min(len(self.data), self.i + 1))

    def fix(self, err: SerdeError) -> SerdeError:
        """``fix_position``: a visitor's error takes the current position."""
        return err if err.line else self.error(err.message)

    # -- bytes ------------------------------------------------------------------------------

    def peek(self) -> int | None:
        return self.data[self.i] if self.i < len(self.data) else None

    def eat(self) -> None:
        self.i += 1

    def next(self) -> int | None:
        byte = self.peek()
        if byte is not None:
            self.i += 1
        return byte

    def ws(self) -> int | None:
        """``parse_whitespace``: skip JSON whitespace, return the next byte (not consumed)."""
        data, i = self.data, self.i
        while i < len(data) and data[i] in b" \n\t\r":
            i += 1
        self.i = i
        return data[i] if i < len(data) else None

    def _digit(self) -> int | None:
        byte = self.peek()
        return byte - 0x30 if byte is not None and 0x30 <= byte <= 0x39 else None

    def ident(self, rest: bytes) -> None:
        for expected in rest:
            byte = self.next()
            if byte is None:
                raise self.error(_EOF_VALUE)
            if byte != expected:
                raise self.error("expected ident")

    def end(self) -> None:
        """``Deserializer::end``: only whitespace may follow the value."""
        if self.ws() is not None:
            raise self.peek_error(_TRAILING_CHARACTERS)

    # -- numbers ----------------------------------------------------------------------------

    def integer(self, positive: bool) -> tuple[str, int | float]:
        """``parse_integer`` (after any ``-``): ``("u64" | "i64" | "f64", value)``."""
        byte = self.next()
        if byte is None:
            raise self.error(_EOF_VALUE)
        if byte == 0x30:
            if self._digit() is not None:
                raise self.peek_error(_INVALID_NUMBER)
            return self._number(positive, 0)
        if not 0x31 <= byte <= 0x39:
            raise self.error(_INVALID_NUMBER)
        significand = byte - 0x30
        while (digit := self._digit()) is not None:
            if _overflows(significand, digit, _U64_DIV, _U64_MOD):
                return "f64", self._long_integer(positive, significand)
            self.eat()
            significand = significand * 10 + digit
        return self._number(positive, significand)

    def _number(self, positive: bool, significand: int) -> tuple[str, int | float]:
        byte = self.peek()
        if byte == 0x2E:
            return "f64", self._decimal(positive, significand, 0)
        if byte in (0x65, 0x45):
            return "f64", self._exponent(positive, significand, 0)
        if positive:
            return "u64", significand
        if significand == 0 or significand > 2**63:  # "-0" or below i64::MIN
            return "f64", -float(significand)
        return "i64", -significand

    def _long_integer(self, positive: bool, significand: int) -> float:
        exponent = 0
        while True:
            byte = self.peek()
            if byte is not None and 0x30 <= byte <= 0x39:
                self.eat()
                exponent += 1
            elif byte == 0x2E:
                return self._decimal(positive, significand, exponent)
            elif byte in (0x65, 0x45):
                return self._exponent(positive, significand, exponent)
            else:
                return self._from_parts(positive, significand, exponent)

    def _decimal(self, positive: bool, significand: int, before: int) -> float:
        self.eat()
        after = 0
        while (digit := self._digit()) is not None:
            if _overflows(significand, digit, _U64_DIV, _U64_MOD):
                while self._digit() is not None:  # parse_decimal_overflow drops the rest
                    self.eat()
                if self.peek() in (0x65, 0x45):
                    return self._exponent(positive, significand, before + after)
                return self._from_parts(positive, significand, before + after)
            self.eat()
            significand = significand * 10 + digit
            after -= 1
        if after == 0:
            raise self.peek_error(_INVALID_NUMBER if self.peek() is not None else _EOF_VALUE)
        if self.peek() in (0x65, 0x45):
            return self._exponent(positive, significand, before + after)
        return self._from_parts(positive, significand, before + after)

    def _exponent(self, positive: bool, significand: int, starting: int) -> float:
        self.eat()
        positive_exp = True
        if self.peek() == 0x2B:
            self.eat()
        elif self.peek() == 0x2D:
            self.eat()
            positive_exp = False
        byte = self.next()
        if byte is None:
            raise self.error(_EOF_VALUE)
        if not 0x30 <= byte <= 0x39:
            raise self.error(_INVALID_NUMBER)
        exp = byte - 0x30
        while (digit := self._digit()) is not None:
            self.eat()
            if _overflows(exp, digit, _I32_DIV, _I32_MOD):  # parse_exponent_overflow
                if significand != 0 and positive_exp:
                    raise self.error("number out of range")
                while self._digit() is not None:
                    self.eat()
                return 0.0 if positive else -0.0
            exp = exp * 10 + digit
        final = starting + exp if positive_exp else starting - exp
        return self._from_parts(positive, significand, max(I32[0], min(I32[1], final)))

    def _from_parts(self, positive: bool, significand: int, exponent: int) -> float:
        try:
            return _f64_from_parts(positive, significand, exponent)
        except ValueError:
            raise self.error("number out of range") from None

    def ignore_integer(self) -> None:
        byte = self.next() or 0
        if byte == 0x30:
            if self._digit() is not None:
                raise self.peek_error(_INVALID_NUMBER)
        elif 0x31 <= byte <= 0x39:
            while self._digit() is not None:
                self.eat()
        else:
            raise self.error(_INVALID_NUMBER)
        if self.peek() == 0x2E:
            self.eat()
            if self._digit() is None:
                raise self.peek_error(_INVALID_NUMBER)
            while self._digit() is not None:
                self.eat()
        if self.peek() in (0x65, 0x45):
            self.eat()
            if self.peek() in (0x2B, 0x2D):
                self.eat()
            byte = self.next() or 0
            if not 0x30 <= byte <= 0x39:
                raise self.error(_INVALID_NUMBER)
            while self._digit() is not None:
                self.eat()

    # -- strings ----------------------------------------------------------------------------

    def string(self) -> str:
        """``parse_str`` after the opening quote: escapes decoded, surrogate pairs joined."""
        data, scratch, start = self.data, bytearray(), self.i
        while True:
            found = _STRING_STOP.search(data, self.i)
            if found is None:
                self.i = len(data)
                raise self.error(_EOF_STRING)
            self.i = found.start()
            byte = data[self.i]
            scratch += data[start:self.i]
            self.i += 1
            if byte == 0x22:
                try:
                    return bytes(scratch).decode("utf-8")
                except UnicodeDecodeError:
                    # A raw surrogate (text decoded with surrogateescape): no Rust &str holds one;
                    # serde_json's from_slice refuses the bytes after the closing quote.
                    raise self.error("invalid unicode code point") from None
            if byte != 0x5C:
                raise self.error(_CONTROL)
            self._escape(scratch)
            start = self.i

    def _escape(self, scratch: bytearray) -> None:
        byte = self.next()
        if byte is None:
            raise self.error(_EOF_STRING)
        if byte in _SIMPLE_ESCAPES:
            scratch += _SIMPLE_ESCAPES[byte]
        elif byte == 0x75:
            scratch += chr(self._unicode_escape()).encode("utf-8")
        else:
            raise self.error(_INVALID_ESCAPE)

    def _hex4(self) -> int:
        """``SliceRead::decode_hex_escape``."""
        if len(self.data) - self.i < 4:
            self.i = len(self.data)
            raise self.error(_EOF_STRING)
        digits = self.data[self.i:self.i + 4]
        self.i += 4
        if not all(b in _HEX for b in digits):
            raise self.error(_INVALID_ESCAPE)
        return int(digits, 16)

    def _unicode_escape(self) -> int:
        """``parse_unicode_escape`` with ``validate``: a lone surrogate is an error."""
        n = self._hex4()
        if 0xDC00 <= n <= 0xDFFF:
            raise self.error(_LONE_SURROGATE)
        if not 0xD800 <= n <= 0xDBFF:
            return n
        for expected in (0x5C, 0x75):  # the trailing half must follow as \uXXXX
            byte = self.peek()
            if byte is None:
                raise self.error(_EOF_STRING)
            self.eat()
            if byte != expected:
                raise self.error("unexpected end of hex escape")
        n2 = self._hex4()
        if not 0xDC00 <= n2 <= 0xDFFF:
            raise self.error(_LONE_SURROGATE)
        return (((n - 0xD800) << 10) | (n2 - 0xDC00)) + 0x10000

    def ignore_str(self) -> None:
        """``SliceRead::ignore_str``: escapes checked, not decoded (a lone surrogate passes)."""
        while True:
            found = _STRING_STOP.search(self.data, self.i)
            if found is None:
                self.i = len(self.data)
                raise self.error(_EOF_STRING)
            self.i = found.start()
            byte = self.data[self.i]
            if byte == 0x22:
                self.i += 1
                return
            if byte != 0x5C:
                raise self.error(_CONTROL)  # SliceRead does not step past it here
            self.i += 1
            escape = self.next()
            if escape is None:
                raise self.error(_EOF_STRING)
            if escape == 0x75:
                self._hex4()
            elif escape not in _SIMPLE_ESCAPES:
                raise self.error(_INVALID_ESCAPE)

    # -- whole values -----------------------------------------------------------------------

    def ignore_value(self) -> None:
        """``ignore_value`` (an unknown field): iterative, so no depth limit."""
        stack: list[int] = []
        enclosing: int | None = None
        while True:
            peek = self.ws()
            if peek is None:
                raise self.peek_error(_EOF_VALUE)
            frame = None
            if peek == 0x6E:
                self.eat()
                self.ident(b"ull")
            elif peek == 0x74:
                self.eat()
                self.ident(b"rue")
            elif peek == 0x66:
                self.eat()
                self.ident(b"alse")
            elif peek == 0x2D:
                self.eat()
                self.ignore_integer()
            elif 0x30 <= peek <= 0x39:
                self.ignore_integer()
            elif peek == 0x22:
                self.eat()
                self.ignore_str()
            elif peek in (0x5B, 0x7B):
                if enclosing is not None:
                    stack.append(enclosing)
                    enclosing = None
                self.eat()
                frame = peek
            else:
                raise self.peek_error(_EXPECTED_VALUE)
            if frame is not None:
                accept_comma = False
            elif enclosing is not None:
                accept_comma, frame, enclosing = True, enclosing, None
            elif stack:
                accept_comma, frame = True, stack.pop()
            else:
                return
            while True:
                byte = self.ws()
                if byte == 0x2C and accept_comma:
                    self.eat()
                    break
                if not ((byte == 0x5D and frame == 0x5B) or (byte == 0x7D and frame == 0x7B)):
                    if byte is None:
                        raise self.peek_error(_EOF_LIST if frame == 0x5B else _EOF_OBJECT)
                    if accept_comma:
                        raise self.peek_error("expected `,` or `]`" if frame == 0x5B else "expected `,` or `}`")
                    break
                self.eat()
                if not stack:
                    return
                frame = stack.pop()
                accept_comma = True
            if frame == 0x7B:
                byte = self.ws()
                if byte is None:
                    raise self.peek_error(_EOF_OBJECT)
                if byte != 0x22:
                    raise self.peek_error(_KEY_STRING)
                self.eat()
                self.ignore_str()
                self.colon()
            enclosing = frame

    def scalar(self, peek: int) -> tuple[str, object]:
        """One scalar token as serde content: ``("unit" | "bool" | "u64" | "i64" | "f64" | "str", v)``."""
        if peek == 0x6E:
            self.eat()
            self.ident(b"ull")
            return "unit", None
        if peek in (0x74, 0x66):
            self.eat()
            self.ident(b"rue" if peek == 0x74 else b"alse")
            return "bool", peek == 0x74
        if peek == 0x2D:
            self.eat()
            return self.integer(False)
        if 0x30 <= peek <= 0x39:
            return self.integer(True)
        self.eat()
        return "str", self.string()

    def peek_invalid_type(self, expecting: str) -> SerdeError:
        """``peek_invalid_type``: read the token, then ``invalid type: <it>, expected <x>``."""
        peek = self.peek() or 0
        if peek == 0x5B:
            kind = "seq"
        elif peek == 0x7B:
            kind = "map"
        elif peek in b'ntf-0123456789"':
            try:
                kind, value = self.scalar(peek)
            except SerdeError as err:
                return err
            return self.fix(invalid_type(kind, value, expecting))
        else:
            return self.peek_error(_EXPECTED_VALUE)
        return self.fix(invalid_type(kind, None, expecting))

    def container(self, visit) -> object:
        """``[`` or ``{`` at the cursor: depth check, ``visit()``, then ``end_seq``/``end_map``
        whatever happened, then ``fix_position`` on the first error."""
        opener = self.peek()
        self.depth -= 1
        if self.depth == 0:
            raise self.peek_error("recursion limit exceeded")
        self.eat()
        err = None
        try:
            ret = visit()
        except SerdeError as caught:
            err, ret = caught, None
        self.depth += 1
        try:
            self.end_seq() if opener == 0x5B else self.end_map()
        except SerdeError as caught:
            err = err or caught
        if err is not None:
            raise self.fix(err)
        return ret

    def end_seq(self) -> None:
        byte = self.ws()
        if byte == 0x5D:
            self.eat()
            return
        if byte == 0x2C:
            self.eat()
            raise self.peek_error(_TRAILING_COMMA if self.ws() == 0x5D else _TRAILING_CHARACTERS)
        raise self.peek_error(_EOF_LIST if byte is None else _TRAILING_CHARACTERS)

    def end_map(self) -> None:
        byte = self.ws()
        if byte == 0x7D:
            self.eat()
            return
        if byte == 0x2C:
            raise self.peek_error(_TRAILING_COMMA)
        raise self.peek_error(_EOF_OBJECT if byte is None else _TRAILING_CHARACTERS)

    def colon(self) -> None:
        """``parse_object_colon``."""
        byte = self.ws()
        if byte == 0x3A:
            self.eat()
            return
        raise self.peek_error(_EOF_OBJECT if byte is None else "expected `:`")

    def has_next_element(self, state: list[bool]) -> bool:
        """``SeqAccess::next_element``'s check; ``state[0]`` is ``first``."""
        byte = self.ws()
        if byte is None:
            raise self.peek_error(_EOF_LIST)
        if byte == 0x5D:
            return False
        if state[0]:
            state[0] = False
            return True
        if byte != 0x2C:
            raise self.peek_error("expected `,` or `]`")
        self.eat()
        byte = self.ws()
        if byte == 0x5D:
            raise self.peek_error(_TRAILING_COMMA)
        if byte is None:
            raise self.peek_error(_EOF_VALUE)
        return True

    def next_key(self, state: list[bool]) -> str | None:
        """``MapAccess::next_key`` for a string key; ``state[0]`` is ``first``."""
        byte = self.ws()
        if byte is None:
            raise self.peek_error(_EOF_OBJECT)
        if byte == 0x7D:
            return None
        if state[0]:
            state[0] = False
            if byte != 0x22:
                raise self.peek_error(_KEY_STRING)
        elif byte == 0x2C:
            self.eat()
            byte = self.ws()
            if byte == 0x7D:
                raise self.peek_error(_TRAILING_COMMA)
            if byte is None:
                raise self.peek_error(_EOF_VALUE)
            if byte != 0x22:
                raise self.peek_error(_KEY_STRING)
        else:
            raise self.peek_error("expected `,` or `}`")
        self.eat()
        return self.string()

    def content(self) -> tuple[str, object]:
        """``deserialize_any`` into serde's buffered ``Content``; seq items and map pairs are lists."""
        peek = self.ws()
        if peek is None:
            raise self.peek_error(_EOF_VALUE)
        if peek == 0x5B:
            def items() -> list:
                out, state = [], [True]
                while self.has_next_element(state):
                    out.append(self.content())
                return out
            return "seq", self.container(items)
        if peek == 0x7B:
            def pairs() -> list:
                out, state = [], [True]
                while (key := self.next_key(state)) is not None:
                    self.colon()
                    out.append((("str", key), self.content()))
                return out
            return "map", self.container(pairs)
        if peek in b'ntf-0123456789"':
            return self.scalar(peek)
        raise self.peek_error(_EXPECTED_VALUE)


def content_value(content: tuple[str, object]) -> object:
    """Buffered content as a JSON value (``serde_json::Value``): a later duplicate key wins."""
    kind, value = content
    if kind == "seq":
        return [content_value(item) for item in value]  # type: ignore[union-attr]
    if kind == "map":
        return {key[1]: content_value(item) for key, item in value}  # type: ignore[union-attr]
    return value


class Type:
    """One Rust type a ``from_str`` reads: ``json`` from the reader, ``content`` from buffered content."""

    expecting = ""

    def json(self, d: _Reader) -> object:
        raise NotImplementedError

    def content(self, c: tuple[str, object]) -> object:
        raise NotImplementedError

    def missing(self, name: str) -> object:
        """``__private::de::missing_field``: an error, except for an ``Option``."""
        raise custom(f"missing field `{name}`")


class _Value(Type):
    """``serde_json::Value``."""

    expecting = "any valid JSON value"

    def json(self, d: _Reader) -> object:
        return content_value(d.content())

    def content(self, c: tuple[str, object]) -> object:
        return content_value(c)


class _Str(Type):
    expecting = "a string"

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek != 0x22:
            raise d.peek_invalid_type(self.expecting)
        d.eat()
        return d.string()

    def content(self, c: tuple[str, object]) -> object:
        if c[0] != "str":
            raise invalid_type(c[0], c[1], self.expecting)
        return c[1]


class _Bool(Type):
    expecting = "a boolean"

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek not in (0x74, 0x66):
            raise d.peek_invalid_type(self.expecting)
        return d.scalar(peek)[1]

    def content(self, c: tuple[str, object]) -> object:
        if c[0] != "bool":
            raise invalid_type(c[0], c[1], self.expecting)
        return c[1]


class UInt(Type):
    """``u32`` / ``u64`` / ``usize``: serde's primitive visitors."""

    def __init__(self, name: str, maximum: int) -> None:
        self.expecting, self.maximum = name, maximum

    def visit(self, kind: str, value: object) -> int:
        if kind == "u64" and value <= self.maximum:  # type: ignore[operator]
            return value  # type: ignore[return-value]
        if kind in ("u64", "i64"):
            raise invalid_value(kind, value, self.expecting)
        raise invalid_type(kind, value, self.expecting)

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek == 0x2D:
            d.eat()
            number = d.integer(False)
        elif 0x30 <= peek <= 0x39:
            number = d.integer(True)
        else:
            raise d.peek_invalid_type(self.expecting)
        try:
            return self.visit(*number)
        except SerdeError as err:
            raise d.fix(err) from None

    def content(self, c: tuple[str, object]) -> object:
        if c[0] not in ("u64", "i64"):
            raise invalid_type(c[0], c[1], self.expecting)
        return self.visit(*c)


class Opt(Type):
    """``Option<T>``: ``null`` is None."""

    def __init__(self, inner: Type) -> None:
        self.inner = inner
        self.expecting = "option"

    def json(self, d: _Reader) -> object:
        if d.ws() == 0x6E:
            d.eat()
            d.ident(b"ull")
            return None
        return self.inner.json(d)

    def content(self, c: tuple[str, object]) -> object:
        return None if c[0] == "unit" else self.inner.content(c)

    def missing(self, name: str) -> object:
        return None


class Seq(Type):
    """``Vec<T>``."""

    expecting = "a sequence"

    def __init__(self, inner: Type) -> None:
        self.inner = inner

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek != 0x5B:
            raise d.peek_invalid_type(self.expecting)

        def items() -> list:
            out, state = [], [True]
            while d.has_next_element(state):
                out.append(self.inner.json(d))
            return out
        return d.container(items)

    def content(self, c: tuple[str, object]) -> object:
        if c[0] != "seq":
            raise invalid_type(c[0], c[1], self.expecting)
        return [self.inner.content(item) for item in c[1]]  # type: ignore[union-attr]


REQUIRED = object()


class Field:
    """One struct field; ``default`` is the value ``#[serde(default)]`` gives when it is absent."""

    def __init__(self, name: str, ty: Type, default: object = REQUIRED) -> None:
        self.name, self.ty, self.default = name, ty, default

    def absent(self) -> object:
        if self.default is REQUIRED:
            return self.ty.missing(self.name)
        return copy.deepcopy(self.default)


class Struct(Type):
    """A derived struct (``struct X``) or struct variant (``struct variant E::V``); unknown fields are
    ignored. Reads from a JSON object or, by position, from a JSON array."""

    def __init__(self, name: str, fields: list[Field], variant: bool = False) -> None:
        self.expecting = f"{'struct variant' if variant else 'struct'} {name}"
        self.fields = fields
        self.by_name = {f.name: f for f in fields}

    def _finish(self, seen: dict) -> dict:
        return {f.name: seen[f.name] if f.name in seen else f.absent() for f in self.fields}

    def _too_short(self, index: int) -> SerdeError:
        count = len(self.fields)
        plural = "" if count == 1 else "s"
        return custom(f"invalid length {index}, expected {self.expecting} with {count} element{plural}")

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek == 0x7B:
            def visit_map() -> dict:
                seen: dict = {}
                state = [True]
                while (key := d.next_key(state)) is not None:
                    f = self.by_name.get(key)
                    if f is None:
                        d.colon()
                        d.ignore_value()
                        continue
                    if f.name in seen:
                        raise custom(f"duplicate field `{f.name}`")
                    d.colon()
                    seen[f.name] = f.ty.json(d)
                return self._finish(seen)
            return d.container(visit_map)
        if peek == 0x5B:
            def visit_seq() -> dict:
                seen: dict = {}
                state = [True]
                for index, f in enumerate(self.fields):
                    if d.has_next_element(state):
                        seen[f.name] = f.ty.json(d)
                    elif f.default is REQUIRED:
                        raise self._too_short(index)
                return self._finish(seen)
            return d.container(visit_seq)
        raise d.peek_invalid_type(self.expecting)

    def content(self, c: tuple[str, object]) -> object:
        kind, value = c
        seen: dict = {}
        if kind == "map":
            for key, item in value:  # type: ignore[union-attr]
                f = self.by_name.get(key[1]) if key[0] == "str" else None
                if f is None:
                    continue
                if f.name in seen:
                    raise custom(f"duplicate field `{f.name}`")
                seen[f.name] = f.ty.content(item)
            return self._finish(seen)
        if kind == "seq":
            items = list(value)  # type: ignore[arg-type]
            used = 0
            for index, f in enumerate(self.fields):
                if used < len(items):
                    seen[f.name] = f.ty.content(items[used])
                    used += 1
                elif f.default is REQUIRED:
                    raise self._too_short(index)
            if used < len(items):  # SeqDeserializer::end
                raise custom(f"invalid length {len(items)}, expected {_in_seq(used)}")
            return self._finish(seen)
        raise invalid_type(kind, value, self.expecting)


def _identifier(d: _Reader, names: list[str]) -> str:
    """A variant name read from JSON (``deserialize_identifier`` = ``deserialize_str``)."""
    peek = d.ws()
    if peek is None:
        raise d.peek_error(_EOF_VALUE)
    if peek != 0x22:
        raise d.peek_invalid_type("variant identifier")
    d.eat()
    name = d.string()
    if name not in names:
        raise d.fix(unknown_variant(name, names))
    return name


def _content_identifier(c: tuple[str, object], names: list[str]) -> str:
    """A variant name read from buffered content."""
    kind, value = c
    if kind == "str":
        if value not in names:
            raise unknown_variant(value, names)  # type: ignore[arg-type]
        return value  # type: ignore[return-value]
    if kind == "u64":
        if value < len(names):  # type: ignore[operator]
            return names[value]  # type: ignore[index]
        raise invalid_value("u64", value, f"variant index 0 <= i < {len(names)}")
    raise invalid_type(kind, value, "variant identifier")


class Tagged(Type):
    """``#[serde(tag = "kind")]``: the object is buffered, then the variant reads its fields from it.
    ``variants`` maps each name to its ``Struct`` (struct variant) or None (unit variant)."""

    def __init__(self, name: str, variants: dict[str, Struct | None], tag: str = "kind") -> None:
        self.name, self.variants, self.tag = name, variants, tag
        self.names = list(variants)
        self.expecting = f"internally tagged enum {name}"

    def _variant(self, tag: str, content: tuple[str, object]) -> dict:
        fields = self.variants[tag]
        if fields is None:  # InternallyTaggedUnitVisitor: any map, any seq (then nothing may be left)
            kind, value = content
            if kind == "seq" and value:
                raise custom(f"invalid length {len(value)}, expected {_in_seq(0)}")  # type: ignore[arg-type]
            if kind not in ("seq", "map"):
                raise invalid_type(kind, value, f"unit variant {self.name}::{tag}")
            return {self.tag: tag}
        return {self.tag: tag, **fields.content(content)}  # type: ignore[dict-item]

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek == 0x7B:
            def visit_map() -> tuple[str, tuple]:
                tag, pairs, state = None, [], [True]
                while (key := d.next_key(state)) is not None:
                    if key == self.tag:
                        if tag is not None:
                            raise custom(f"duplicate field `{self.tag}`")
                        d.colon()
                        tag = _identifier(d, self.names)
                    else:
                        d.colon()
                        pairs.append((("str", key), d.content()))
                if tag is None:
                    raise custom(f"missing field `{self.tag}`")
                return tag, ("map", pairs)
            tag, content = d.container(visit_map)
        elif peek == 0x5B:
            def visit_seq() -> tuple[str, tuple]:
                state = [True]
                if not d.has_next_element(state):
                    raise custom(f"missing field `{self.tag}`")
                tag = _identifier(d, self.names)
                rest = []
                while d.has_next_element(state):
                    rest.append(d.content())
                return tag, ("seq", rest)
            tag, content = d.container(visit_seq)
        elif peek in b'ntf-0123456789"':
            kind, value = d.scalar(peek)
            raise d.fix(invalid_type(kind, value, self.expecting))
        else:
            raise d.peek_error(_EXPECTED_VALUE)
        return self._variant(tag, content)

    def content(self, c: tuple[str, object]) -> object:
        kind, value = c
        if kind == "map":
            tag, pairs = None, []
            for key, item in value:  # type: ignore[union-attr]
                if key == ("str", self.tag):
                    if tag is not None:
                        raise custom(f"duplicate field `{self.tag}`")
                    tag = _content_identifier(item, self.names)
                else:
                    pairs.append((key, item))
            if tag is None:
                raise custom(f"missing field `{self.tag}`")
            return self._variant(tag, ("map", pairs))
        if kind == "seq":
            if not value:
                raise custom(f"missing field `{self.tag}`")
            tag = _content_identifier(value[0], self.names)  # type: ignore[index]
            return self._variant(tag, ("seq", list(value[1:])))  # type: ignore[index]
        raise invalid_type(kind, value, self.expecting)


class ExtEnum(Type):
    """An externally tagged enum: ``"unit_variant"`` or ``{"struct_variant": {..}}``."""

    def __init__(self, name: str, variants: dict[str, Struct | None]) -> None:
        self.variants = variants
        self.names = list(variants)
        self.expecting = f"enum {name}"

    def json(self, d: _Reader) -> object:
        peek = d.ws()
        if peek == 0x22:  # UnitVariantAccess
            name = _identifier(d, self.names)
            if self.variants[name] is not None:
                raise invalid_type("unit_variant", None, "struct variant")
            return name
        if peek is None:
            raise d.peek_error(_EOF_VALUE)
        if peek != 0x7B:
            raise d.peek_error(_EXPECTED_VALUE)
        d.depth -= 1
        if d.depth == 0:
            raise d.peek_error("recursion limit exceeded")
        d.eat()
        try:
            key = d.ws()  # VariantAccess::variant_seed reads a map key
            if key == 0x7D:
                raise d.peek_error(_EXPECTED_VALUE)
            if key is None:
                raise d.peek_error(_EOF_OBJECT)
            if key != 0x22:
                raise d.peek_error(_KEY_STRING)
            name = _identifier(d, self.names)
            d.colon()
            fields = self.variants[name]
            if fields is None:  # unit_variant: `()` from the value
                if d.ws() is None:
                    raise d.peek_error(_EOF_VALUE)
                if d.peek() != 0x6E:
                    raise d.peek_invalid_type("unit")
                d.eat()
                d.ident(b"ull")
                value: object = name
            else:
                value = {name: fields.json(d)}
        finally:
            d.depth += 1
        byte = d.ws()
        if byte == 0x7D:
            d.eat()
            return value
        raise d.error(_EOF_OBJECT if byte is None else _EXPECTED_VALUE)

    def content(self, c: tuple[str, object]) -> object:
        kind, value = c
        if kind == "map":
            if len(value) != 1:  # type: ignore[arg-type]
                raise invalid_value("map", None, "map with a single key")
            variant, inner = value[0]  # type: ignore[index]
        elif kind == "str":
            variant, inner = c, None
        else:
            raise invalid_type(kind, value, "string or map")
        name = _content_identifier(variant, self.names)
        fields = self.variants[name]
        if fields is None:
            if inner is not None and inner[0] != "unit" and inner != ("map", []):
                raise invalid_type(inner[0], inner[1], "unit")
            return name
        if inner is None:
            raise invalid_type("unit_variant", None, "struct variant")
        if inner[0] not in ("map", "seq"):
            raise invalid_type(inner[0], inner[1], "struct variant")
        return {name: fields.content(inner)}


VALUE: Type = _Value()
STRING: Type = _Str()
BOOL: Type = _Bool()
U32: Type = UInt("u32", 2**32 - 1)
U64: Type = UInt("u64", 2**64 - 1)
USIZE: Type = UInt("usize", 2**64 - 1)


def from_str(text: str, ty: Type = VALUE) -> object:
    """``serde_json::from_str::<T>(text)``; raises ``SerdeError`` with serde's text and position."""
    d = _Reader(text)
    value = ty.json(d)
    d.end()
    return value
