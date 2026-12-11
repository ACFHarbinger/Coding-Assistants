"""serde_json 1.0.151's error text for the JSON the CLI reads into typed values.

``--steps``, ``--spec``, ``--gate-criteria`` and ``agent register-card`` print serde's message
(``missing field `description` at line 1 column 30``). ``check_json`` walks the text as serde's
``Deserializer`` does (``de.rs``) and returns the first syntax error; ``tree`` gives each value's
byte span, so the typed checks below can put a missing field or unknown variant where serde does.

Only the shapes the CLI reads are modelled: structs of strings, numbers, booleans, string lists
and free ``Value`` fields, and internally tagged enums. Anything deeper falls back to the store's
own check, whose text says the same thing without serde's position.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.agents.store.jsontext import _float_text, string_text

_WS = b" \n\t\r"


class SerdeError(ValueError):
    """A serde_json error: ``str()`` is its Display (message plus position)."""


@dataclass
class Node:
    kind: str  # null | bool | int | float | str | list | map
    value: object
    start: int
    end: int
    items: list = field(default_factory=list)  # list: [Node]; map: [(key, Node, key_end)]


def _position(data: bytes, index: int) -> str:
    start_of_line = data.rfind(b"\n", 0, index) + 1
    line = 1 + data.count(b"\n", 0, start_of_line)
    return f"line {line} column {index - start_of_line}"


class _Reader:
    def __init__(self, text: str) -> None:
        self.data = text.encode("utf-8")
        self.i = 0

    def fail(self, message: str, index: int | None = None) -> SerdeError:
        return SerdeError(f"{message} at {_position(self.data, self.i if index is None else index)}")

    def peek_fail(self, message: str) -> SerdeError:
        return self.fail(message, min(len(self.data), self.i + 1))

    def peek(self) -> int | None:
        return self.data[self.i] if self.i < len(self.data) else None

    def whitespace(self) -> int | None:
        while self.i < len(self.data) and self.data[self.i] in _WS:
            self.i += 1
        return self.peek()

    def ident(self, rest: bytes) -> None:
        for expected in rest:
            if self.i >= len(self.data):
                raise self.fail("EOF while parsing a value")
            got = self.data[self.i]
            self.i += 1
            if got != expected:
                raise self.fail("expected ident")

    def value(self, depth: int = 0) -> Node:
        peek = self.whitespace()
        if peek is None:
            raise self.peek_fail("EOF while parsing a value")
        start = self.i
        if peek == ord("n"):
            self.i += 1
            self.ident(b"ull")
            return Node("null", None, start, self.i)
        if peek in (ord("t"), ord("f")):
            self.i += 1
            self.ident(b"rue" if peek == ord("t") else b"alse")
            return Node("bool", peek == ord("t"), start, self.i)
        if peek == ord("-") or ord("0") <= peek <= ord("9"):
            return self.number(start)
        if peek == ord('"'):
            self.i += 1
            return Node("str", self.string(), start, self.i)
        if peek == ord("["):
            if depth >= 127:
                raise self.peek_fail("recursion limit exceeded")
            self.i += 1
            return self.seq(start, depth + 1)
        if peek == ord("{"):
            if depth >= 127:
                raise self.peek_fail("recursion limit exceeded")
            self.i += 1
            return self.map(start, depth + 1)
        raise self.peek_fail("expected value")

    def number(self, start: int) -> Node:
        if self.peek() == ord("-"):
            self.i += 1
        if self.i >= len(self.data):
            raise self.fail("EOF while parsing a value")
        first = self.data[self.i]
        self.i += 1
        if first == ord("0"):
            if self.peek() is not None and ord("0") <= self.peek() <= ord("9"):
                raise self.peek_fail("invalid number")
        elif not ord("1") <= first <= ord("9"):
            raise self.fail("invalid number")
        self._digits()
        is_float = False
        if self.peek() == ord("."):
            is_float = True
            self.i += 1
            if not self._digits():
                raise self.peek_fail("invalid number" if self.peek() is not None else "EOF while parsing a value")
        if self.peek() in (ord("e"), ord("E")):
            is_float = True
            self.i += 1
            if self.peek() in (ord("+"), ord("-")):
                self.i += 1
            if self.i >= len(self.data):
                raise self.fail("EOF while parsing a value")
            got = self.data[self.i]
            self.i += 1
            if not ord("0") <= got <= ord("9"):
                raise self.fail("invalid number")
            self._digits()
        text = self.data[start:self.i].decode("ascii")
        if is_float:
            return Node("float", float(text), start, self.i)
        return Node("int", int(text), start, self.i)

    def _digits(self) -> bool:
        seen = False
        while self.peek() is not None and ord("0") <= self.peek() <= ord("9"):
            self.i += 1
            seen = True
        return seen

    def string(self) -> str:
        out = bytearray()
        while True:
            if self.i >= len(self.data):
                raise self.fail("EOF while parsing a string")
            byte = self.data[self.i]
            self.i += 1
            if byte == ord('"'):
                return out.decode("utf-8")
            if byte == ord("\\"):
                if self.i >= len(self.data):
                    raise self.fail("EOF while parsing a string")
                esc = self.data[self.i]
                self.i += 1
                simple = {ord('"'): b'"', ord("\\"): b"\\", ord("/"): b"/", ord("b"): b"\b",
                          ord("f"): b"\f", ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t"}
                if esc in simple:
                    out += simple[esc]
                elif esc == ord("u"):
                    hex_text = self.data[self.i:self.i + 4]
                    if len(hex_text) < 4:
                        self.i = len(self.data)
                        raise self.fail("EOF while parsing a string")
                    try:
                        code = int(hex_text.decode("ascii"), 16)
                    except ValueError:
                        raise self.fail("invalid escape") from None
                    self.i += 4
                    out += chr(code).encode("utf-8", "surrogatepass")
                else:
                    raise self.fail("invalid escape")
            elif byte < 0x20:
                raise self.fail("control character (\\u0000-\\u001F) found while parsing a string")
            else:
                out.append(byte)

    def seq(self, start: int, depth: int) -> Node:
        node = Node("list", None, start, start)
        first = True
        while True:
            peek = self.whitespace()
            if peek == ord("]"):
                self.i += 1
                break
            if peek == ord(",") and not first:
                self.i += 1
                peek = self.whitespace()
            elif peek is None:
                raise self.peek_fail("EOF while parsing a list")
            elif not first:
                raise self.peek_fail("expected `,` or `]`")
            first = False
            if peek == ord("]"):
                raise self.peek_fail("trailing comma")
            if peek is None:
                raise self.peek_fail("EOF while parsing a value")
            node.items.append(self.value(depth))
        node.end = self.i
        node.value = [item.value for item in node.items]
        return node

    def map(self, start: int, depth: int) -> Node:
        node = Node("map", None, start, start)
        first = True
        while True:
            peek = self.whitespace()
            if peek == ord("}"):
                self.i += 1
                break
            if peek == ord(",") and not first:
                self.i += 1
                peek = self.whitespace()
            elif peek is None:
                raise self.peek_fail("EOF while parsing an object")
            elif not first:
                raise self.peek_fail("expected `,` or `}`")
            first = False
            if peek == ord('"'):
                self.i += 1
                key = self.string()
                key_end = self.i
            elif peek == ord("}"):
                raise self.peek_fail("trailing comma")
            elif peek is None:
                raise self.peek_fail("EOF while parsing a value")
            else:
                raise self.peek_fail("key must be a string")
            colon = self.whitespace()
            if colon == ord(":"):
                self.i += 1
            elif colon is None:
                raise self.peek_fail("EOF while parsing an object")
            else:
                raise self.peek_fail("expected `:`")
            node.items.append((key, self.value(depth), key_end))
        node.end = self.i
        node.value = {key: item.value for key, item, _ in node.items}
        return node


def tree(text: str) -> tuple[Node, bytes]:
    """Parse ``text`` as ``serde_json::from_str`` does; ``SerdeError`` on the first syntax error."""
    reader = _Reader(text)
    node = reader.value()
    if reader.whitespace() is not None:
        raise reader.peek_fail("trailing characters")
    return node, reader.data


def check_json(text: str) -> object:
    """The parsed value, or ``SerdeError`` with serde's syntax-error text."""
    return tree(text)[0].value


# ---------------------------------------------------------------------------- typed checks


def unexpected(node: Node) -> str:
    """serde_json's ``JsonUnexpected`` for a value of the wrong type."""
    if node.kind == "null":
        return "null"
    if node.kind == "bool":
        return f"boolean `{'true' if node.value else 'false'}`"
    if node.kind == "int":
        return f"integer `{node.value}`"
    if node.kind == "float":
        return f"floating point `{_float_text(node.value)}`"
    if node.kind == "str":
        return f"string {string_text(node.value)}"
    return "sequence" if node.kind == "list" else "map"


def _at(node: Node) -> int:
    """Where serde reports a wrong type: before ``[``/``{`` (peeked), after a scalar."""
    return node.start if node.kind in ("list", "map") else node.end


def _error(data: bytes, message: str, index: int) -> SerdeError:
    return SerdeError(f"{message} at {_position(data, index)}")


_UNSIGNED = {"u32": 2**32 - 1, "u64": 2**64 - 1, "usize": 2**64 - 1}


def _check_field(data: bytes, node: Node, shape: str, index: int | None = None) -> None:
    """One field of a known shape; ``index`` overrides where the error is reported."""
    def bad(expected: str) -> SerdeError:
        return _error(data, f"invalid type: {unexpected(node)}, expected {expected}", _at(node) if index is None else index)

    if shape == "value" or (shape.startswith("opt_") and node.kind == "null"):
        return
    base = shape[4:] if shape.startswith("opt_") else shape
    if base == "string":
        if node.kind != "str":
            raise bad("a string")
    elif base == "bool":
        if node.kind != "bool":
            raise bad("a boolean")
    elif base in _UNSIGNED:
        if node.kind == "int":
            if not 0 <= node.value <= _UNSIGNED[base]:
                raise _error(data, f"invalid value: integer `{node.value}`, expected {base}",
                             node.end if index is None else index)
        else:
            raise bad(base)
    elif base == "vec_string":
        if node.kind != "list":
            raise bad("a sequence")
        for item in node.items:
            _check_field(data, item, "string", index)


def check_struct(text: str, fields: dict[str, str], required: tuple[str, ...], name: str) -> dict:
    """A derived struct: the first wrong-typed field in text order, then the first missing one."""
    node, data = tree(text)
    if node.kind != "map":
        raise _error(data, f"invalid type: {unexpected(node)}, expected struct {name}", _at(node))
    for key, item, _ in node.items:
        if key in fields:
            _check_field(data, item, fields[key])
    for key in required:
        if key not in node.value:
            raise _error(data, f"missing field `{key}`", node.end)
    return node.value


def check_tagged(node: Node, data: bytes, name: str, variants: dict[str, tuple[dict[str, str], tuple[str, ...]]]) -> None:
    """``#[serde(tag = "kind")]``: the tag is read in place; the other fields after the map ends."""
    if node.kind != "map":
        raise _error(data, f"invalid type: {unexpected(node)}, expected internally tagged enum {name}", _at(node))
    expected = ", ".join(f"`{v}`" for v in variants)
    kind = None
    for key, item, _ in node.items:
        if key == "kind":
            if item.kind != "str":
                raise _error(data, f"invalid type: {unexpected(item)}, expected variant identifier", _at(item))
            if item.value not in variants:
                raise _error(data, f"unknown variant `{item.value}`, expected one of {expected}", item.end)
            kind = item.value
            break
    if kind is None:
        raise _error(data, "missing field `kind`", node.end)
    fields, required = variants[kind]
    for key, item, _ in node.items:
        if key in fields:
            _check_field(data, item, fields[key], node.end)
    for key in required:
        if key not in node.value:
            raise _error(data, f"missing field `{key}`", node.end)


GUARDRAIL_SPEC = {
    "deny_phrases": ({"phrases": "vec_string", "case_insensitive": "bool"}, ("phrases",)),
    "require_phrases": ({"phrases": "vec_string", "case_insensitive": "bool"}, ("phrases",)),
    "max_chars": ({"max": "usize"}, ("max",)),
    "no_secrets": ({}, ()),
}

GATE_CRITERION = {
    "command": ({"program": "string", "args": "vec_string", "check": "value"}, ("program", "args", "check")),
    "max_lines_per_file": ({"max_lines": "u64", "globs": "vec_string"}, ("max_lines", "globs")),
    "min_tokens_written": ({"min_tokens": "u64"}, ("min_tokens",)),
}

AGENT_CARD = ({"name": "string", "description": "string", "specializations": "vec_string",
               "input_schema": "value", "output_format": "opt_string"}, ("name", "description"))

WORKFLOW_STEP = ({"agent": "string", "role": "opt_string", "instruction": "string", "max_retries": "u32",
                  "parallel_group": "opt_string", "peer": "opt_string", "branch": "value",
                  "sub_task_id": "opt_string", "handoff_metadata": "value", "context_filter": "opt_string"},
                 ("agent", "instruction"))


def check_guardrail_spec(text: str) -> dict:
    node, data = tree(text)
    check_tagged(node, data, "GuardrailSpec", GUARDRAIL_SPEC)
    return node.value


def check_gate_criteria(text: str) -> list:
    """``Vec<GateCriterion>``."""
    node, data = tree(text)
    if node.kind != "list":
        raise _error(data, f"invalid type: {unexpected(node)}, expected a sequence", _at(node))
    for item in node.items:
        check_tagged(item, data, "GateCriterion", GATE_CRITERION)
    return node.value


def check_steps(text: str) -> list:
    """``Vec<WorkflowStep>``."""
    node, data = tree(text)
    if node.kind != "list":
        raise _error(data, f"invalid type: {unexpected(node)}, expected a sequence", _at(node))
    fields, required = WORKFLOW_STEP
    for item in node.items:
        if item.kind != "map":
            raise _error(data, f"invalid type: {unexpected(item)}, expected struct WorkflowStep", _at(item))
        for key, value, _ in item.items:
            if key in fields:
                _check_field(data, value, fields[key])
        for key in required:
            if key not in item.value:
                raise _error(data, f"missing field `{key}`", item.end)
    return node.value


def check_agent_card(text: str) -> dict:
    fields, required = AGENT_CARD
    return check_struct(text, fields, required, "AgentCard")
