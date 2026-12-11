"""The port 5555 wire: ``ClientRequest`` and ``ServerResponse`` (``server/tcp_server.rs``).

One JSON object per line, tagged by ``"type"`` (a serde internally tagged enum).

``decode_request`` reads a line as ``serde_json::from_str::<ClientRequest>`` does and raises
``SerdeError`` with serde's text, because an authenticated client sees it
(``Invalid request: <serde error>``). Syntax and tag errors carry serde_json's
`` at line L column C``; errors inside a variant's fields do not (serde reads them from a
buffered ``Content`` after the parser is done). serde_json's parser positions come from
``store.serde_reader.Reader``; ``_WireReader`` reads strings as serde_json's ``StrRead`` does,
so a lone surrogate fails where the parser meets it, with its position.

``response_line`` writes a ``ServerResponse`` with the tag first and every struct's fields
in declaration order, as serde does.
"""

from __future__ import annotations

from src.agents.serde_json import serde_number
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.serde_reader import Reader, SerdeError

TAG = "type"
VARIANTS = (
    "Authenticate", "GetModels", "StartTask", "CancelTask", "SubmitInput", "GetStatus",
    "GetPendingWakes", "ResolveWake", "GetAgentCards", "GetAgentResources",
)
ENUM_EXPECTING = "internally tagged enum ClientRequest"
ENDPOINT_STATES = ("connected", "disconnected")
MAX_DEPTH = 127  # serde_json's recursion limit: the 128th nested opener fails

DEFAULT_MIN_CLUSTERS = 2
DEFAULT_COOLDOWN_MINUTES = 60
U64_MAX = 2**64 - 1

# A field is (name, kind, default). ``_REQUIRED`` fails with ``missing field``; ``None`` is an
# ``Option`` (missing reads as None). ``_DEFAULT_ATTR`` marks ``#[serde(default)]``, which
# also lets a sequence end early.
_REQUIRED = object()
_DEFAULT_ATTR = "serde(default)"

_MODEL_FIELDS = (
    ("provider", "string", _REQUIRED),
    ("model", "string", _REQUIRED),
    ("endpoint", "opt_string", None),
    ("endpoint_state", "endpoint_state", (_DEFAULT_ATTR, "connected")),
    ("prompt_file", "opt_string", None),
    ("rule_file", "opt_string", None),
    ("workflow_file", "opt_string", None),
    ("skill_file", "opt_string", (_DEFAULT_ATTR, None)),
)
_ROLE_FIELDS = (("name", "string", _REQUIRED), ("config", "model_config", _REQUIRED))
_AGENT_CONFIG_FIELDS = (
    ("roles", "roles", _REQUIRED),
    ("work_dir", "string", _REQUIRED),
    ("mcp_config", "string", _REQUIRED),
    ("auto_consolidate_memories", "bool", (_DEFAULT_ATTR, False)),
    ("auto_consolidation_min_clusters", "usize", (_DEFAULT_ATTR, DEFAULT_MIN_CLUSTERS)),
    ("auto_consolidation_cooldown_minutes", "u64", (_DEFAULT_ATTR, DEFAULT_COOLDOWN_MINUTES)),
)
_VARIANT_FIELDS = {
    "Authenticate": (("token", "string", _REQUIRED),),
    "StartTask": (("config", "agent_config", _REQUIRED), ("task", "string", _REQUIRED)),
    "SubmitInput": (("input", "string", _REQUIRED),),
    "ResolveWake": (("wake_id", "string", _REQUIRED), ("approve", "bool", _REQUIRED)),
}
_STRUCTS = {
    "agent_config": ("AgentConfig", _AGENT_CONFIG_FIELDS),
    "role_config": ("RoleConfig", _ROLE_FIELDS),
    "model_config": ("ModelConfig", _MODEL_FIELDS),
}


class _Unpositioned(Exception):
    """A visitor error that serde_json gives a position only after the map or list ends."""


# ---------------------------------------------------------------------------- serde Content

# Content is (kind, value): "u64", "i64", "f64", "str", "bool", "unit", "seq" (a list of
# Content) or "map" (a list of (key, Content) in input order, duplicates kept).


def _unexpected(content: tuple) -> str:
    """serde_json's ``JsonUnexpected`` text for a Content value."""
    kind, value = content
    if kind in ("u64", "i64"):
        return f"integer `{value}`"
    if kind == "f64":
        return f"floating point `{to_compact(value)}`"
    if kind == "str":
        return f"string {string_text(value)}"
    if kind == "bool":
        return f"boolean `{'true' if value else 'false'}`"
    if kind == "unit":
        return "null"
    return "sequence" if kind == "seq" else "map"


def _number(r: Reader) -> tuple:
    start = r.i
    r.number()  # grammar and positions
    try:
        value = serde_number(r.b[start:r.i].decode("ascii"))
    except ValueError:
        raise r.error("number out of range") from None
    if isinstance(value, float):
        return ("f64", value)
    return ("u64", value) if value >= 0 else ("i64", value)


def _any(r: Reader, depth: int) -> tuple:
    """``deserialize_any`` into Content."""
    c = r.whitespace()
    if c is None:
        raise r.peek_error("EOF while parsing a value")
    if c == 0x6E:
        r.i += 1
        r.ident(b"ull")
        return ("unit", None)
    if c in (0x74, 0x66):
        r.i += 1
        r.ident(b"rue" if c == 0x74 else b"alse")
        return ("bool", c == 0x74)
    if c == 0x2D or 0x30 <= c <= 0x39:
        return _number(r)
    if c == 0x22:
        r.i += 1
        return ("str", r.string())
    if c in (0x5B, 0x7B):
        if depth >= MAX_DEPTH:
            raise r.peek_error("recursion limit exceeded")
        r.i += 1
        first = True
        if c == 0x5B:
            items = []
            while r.next_element(first):
                first = False
                items.append(_any(r, depth + 1))
            r.i += 1
            return ("seq", items)
        entries = []
        while (key := r.next_key(first)) is not None:
            first = False
            r.colon()
            entries.append((key, _any(r, depth + 1)))
        r.i += 1
        return ("map", entries)
    raise r.peek_error("expected value")


def _peek_unexpected(r: Reader) -> str:
    """``peek_invalid_type``: read a scalar (not an opening bracket) and name it."""
    c = r.peek()
    if c in (0x5B, 0x7B):
        return "sequence" if c == 0x5B else "map"
    if c is None or not (c in (0x6E, 0x74, 0x66, 0x22, 0x2D) or 0x30 <= c <= 0x39):
        raise r.peek_error("expected value")
    return _unexpected(_any(r, 0))


def _variant(r: Reader) -> str:
    """The tag value: ``deserialize_identifier`` (``deserialize_str``) of the variant."""
    c = r.whitespace()
    if c is None:
        raise r.peek_error("EOF while parsing a value")
    if c != 0x22:
        found = _peek_unexpected(r)
        raise r.error(f"invalid type: {found}, expected variant identifier")
    r.i += 1
    name = r.string()
    if name not in VARIANTS:
        raise r.error(f"unknown variant `{name}`, expected one of {_one_of(VARIANTS)}")
    return name


def _one_of(names: tuple[str, ...]) -> str:
    """serde's ``OneOf``."""
    quoted = [f"`{name}`" for name in names]
    if len(quoted) == 1:
        return quoted[0]
    if len(quoted) == 2:
        return f"{quoted[0]} or {quoted[1]}"
    return ", ".join(quoted)


def _end_map(r: Reader) -> None:
    """``end_map`` as far as it moves the reader: whitespace, then a ``}`` if it is next."""
    if r.whitespace() == 0x7D:
        r.i += 1


def _end_seq(r: Reader) -> None:
    c = r.whitespace()
    if c in (0x5D, 0x2C):
        r.i += 1


# ---------------------------------------------------------------------------- typed reads


def _typed(content: tuple, kind: str) -> object:
    ck, value = content
    if kind == "string":
        if ck != "str":
            raise SerdeError(f"invalid type: {_unexpected(content)}, expected a string")
        return value
    if kind == "opt_string":
        return None if ck == "unit" else _typed(content, "string")
    if kind == "bool":
        if ck != "bool":
            raise SerdeError(f"invalid type: {_unexpected(content)}, expected a boolean")
        return value
    if kind in ("usize", "u64"):
        if ck == "u64":
            return value
        if ck == "i64":
            raise SerdeError(f"invalid value: {_unexpected(content)}, expected {kind}")
        raise SerdeError(f"invalid type: {_unexpected(content)}, expected {kind}")
    if kind == "endpoint_state":
        return _endpoint_state(content)
    if kind == "roles":
        if ck != "seq":
            raise SerdeError(f"invalid type: {_unexpected(content)}, expected a sequence")
        return [_typed(item, "role_config") for item in value]
    name, fields = _STRUCTS[kind]
    return _struct(content, f"struct {name}", fields)


def _endpoint_state(content: tuple) -> str:
    ck, value = content
    if ck == "map":
        if len(value) != 1:
            raise SerdeError("invalid value: map, expected map with a single key")
        key, inner = value[0]
        if key not in ENDPOINT_STATES:
            raise SerdeError(f"unknown variant `{key}`, expected {_one_of(ENDPOINT_STATES)}")
        # VariantDeserializer::unit_variant reads the value as ``()``: ContentDeserializer's
        # deserialize_unit takes null or an empty map (serde 1.0.229 private/de.rs).
        if inner[0] != "unit" and inner != ("map", []):
            raise SerdeError(f"invalid type: {_unexpected(inner)}, expected unit")
        return key
    if ck != "str":
        raise SerdeError(f"invalid type: {_unexpected(content)}, expected string or map")
    if value not in ENDPOINT_STATES:
        raise SerdeError(f"unknown variant `{value}`, expected {_one_of(ENDPOINT_STATES)}")
    return value


def _default(spec: object) -> tuple[bool, object]:
    """(has a value when missing, that value)."""
    if spec is _REQUIRED:
        return False, None
    if isinstance(spec, tuple) and spec and spec[0] == _DEFAULT_ATTR:
        return True, spec[1]
    return True, spec  # Option: None


def _struct(content: tuple, expecting: str, fields: tuple) -> dict:
    """A derived struct from Content: a map by field name, or a sequence in field order."""
    ck, value = content
    names = [f[0] for f in fields]
    if ck == "map":
        found: dict[str, object] = {}
        for key, inner in value:
            if key not in names:
                continue  # unknown fields are ignored
            if key in found:
                raise SerdeError(f"duplicate field `{key}`")
            found[key] = _typed(inner, fields[names.index(key)][1])
        out = {}
        for name, _kind, spec in fields:
            if name in found:
                out[name] = found[name]
                continue
            has, default = _default(spec)
            if not has:
                raise SerdeError(f"missing field `{name}`")
            out[name] = default
        return out
    if ck == "seq":
        count = len(fields)
        plural = "element" if count == 1 else "elements"
        out = {}
        for index, (name, kind, spec) in enumerate(fields):
            if index < len(value):
                out[name] = _typed(value[index], kind)
            elif isinstance(spec, tuple) and spec and spec[0] == _DEFAULT_ATTR:
                out[name] = spec[1]
            else:
                raise SerdeError(f"invalid length {index}, expected {expecting} with {count} {plural}")
        if len(value) > count:
            raise SerdeError(f"invalid length {len(value)}, expected {count} {plural} in sequence")
        return out
    raise SerdeError(f"invalid type: {_unexpected(content)}, expected {expecting}")


# ---------------------------------------------------------------------------- strings

_SIMPLE_ESCAPES = {0x22: b'"', 0x5C: b"\\", 0x2F: b"/", 0x62: b"\b", 0x66: b"\f",
                   0x6E: b"\n", 0x72: b"\r", 0x74: b"\t"}
_HEX = b"0123456789abcdefABCDEF"


class _WireReader(Reader):
    """``Reader`` whose strings follow serde_json 1.0.151 ``read.rs`` with ``validate`` on
    (``from_str``): ``parse_escape``, ``parse_unicode_escape`` and ``SliceRead::decode_hex_escape``."""

    def string(self) -> str:
        """After the opening quote."""
        out = bytearray()
        while True:
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a string")
            if c == 0x22:
                return out.decode("utf-8")
            if c < 0x20:
                raise self.error("control character (\\u0000-\\u001F) found while parsing a string")
            if c != 0x5C:
                out.append(c)
                continue
            e = self.next()
            if e is None:
                raise self.error("EOF while parsing a string")
            if e in _SIMPLE_ESCAPES:
                out += _SIMPLE_ESCAPES[e]
            elif e == 0x75:
                out += chr(self._unicode_escape()).encode("utf-8")
            else:
                raise self.error("invalid escape")

    def _hex4(self) -> int:
        """``decode_hex_escape``: four bytes are taken before they are checked; fewer than four
        left is EOF at the end of the input."""
        if len(self.b) - self.i < 4:
            self.i = len(self.b)
            raise self.error("EOF while parsing a string")
        digits = self.b[self.i:self.i + 4]
        self.i += 4
        if any(d not in _HEX for d in digits):
            raise self.error("invalid escape")
        return int(digits, 16)

    def _unicode_escape(self) -> int:
        """``parse_unicode_escape``: one code point; a surrogate must be a leading one followed
        at once by ``\\u`` and a trailing one."""
        n = self._hex4()
        if 0xDC00 <= n <= 0xDFFF:
            raise self.error("lone leading surrogate in hex escape")
        if not 0xD800 <= n <= 0xDBFF:
            return n
        for expected in (0x5C, 0x75):
            c = self.peek()
            if c is None:
                raise self.error("EOF while parsing a string")
            self.i += 1  # read.discard()
            if c != expected:
                raise self.error("unexpected end of hex escape")
        n2 = self._hex4()
        if not 0xDC00 <= n2 <= 0xDFFF:
            raise self.error("lone leading surrogate in hex escape")
        return (((n - 0xD800) << 10) | (n2 - 0xDC00)) + 0x10000


# ---------------------------------------------------------------------------- decode


def decode_request(text: str) -> dict:
    """``serde_json::from_str::<ClientRequest>``: ``{"type": variant, **fields}`` with serde's
    defaults filled in; raises ``SerdeError``."""
    r = _WireReader(text)
    c = r.whitespace()
    if c is None:
        raise r.peek_error("EOF while parsing a value")
    if c == 0x7B:
        r.i += 1
        variant, content = _tagged_map(r)
    elif c == 0x5B:
        r.i += 1
        variant, content = _tagged_seq(r)
    else:
        found = _peek_unexpected(r)
        raise r.error(f"invalid type: {found}, expected {ENUM_EXPECTING}")
    fields = _VARIANT_FIELDS.get(variant)
    request: dict = {TAG: variant}
    if fields is not None:
        request.update(_struct(content, f"struct variant ClientRequest::{variant}", fields))
    else:
        _unit_variant(content)
    if r.whitespace() is not None:
        raise r.peek_error("trailing characters")
    return request


def _unit_variant(content: tuple) -> None:
    """``InternallyTaggedUnitVisitor`` over ``ContentDeserializer::deserialize_any``: a map's other
    entries are drained, but ``visit_seq`` reads nothing, so ``SeqDeserializer::end`` refuses
    any element after the tag (``ExpectedInSeq(0)``)."""
    kind, value = content
    if kind == "seq" and value:
        raise SerdeError(f"invalid length {len(value)}, expected 0 elements in sequence")


def _tagged_map(r: Reader) -> tuple[str, tuple]:
    """``TaggedContentVisitor::visit_map``: the tag and the other entries as Content."""
    tag: str | None = None
    entries: list = []
    first = True
    try:
        while (key := r.next_key(first)) is not None:
            first = False
            if key == TAG:
                if tag is not None:
                    raise _Unpositioned(f"duplicate field `{TAG}`")
                r.colon()
                tag = _variant(r)
            else:
                r.colon()
                entries.append((key, _any(r, 1)))
        if tag is None:
            raise _Unpositioned(f"missing field `{TAG}`")
    except _Unpositioned as err:
        _end_map(r)
        raise r.error(str(err)) from None
    _end_map(r)
    return tag, ("map", entries)


def _tagged_seq(r: Reader) -> tuple[str, tuple]:
    """``TaggedContentVisitor::visit_seq``: the first element is the tag."""
    if not r.next_element(True):
        _end_seq(r)
        raise r.error(f"missing field `{TAG}`")
    tag = _variant(r)
    items = []
    while r.next_element(False):
        items.append(_any(r, 1))
    _end_seq(r)
    return tag, ("seq", items)


# ---------------------------------------------------------------------------- encode


def struct_json(value: object) -> str:
    """Compact JSON keeping each dict's insertion order (serde's struct field order)."""
    if isinstance(value, dict):
        return "{" + ",".join(f"{string_text(k)}:{struct_json(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(struct_json(item) for item in value) + "]"
    return to_compact(value)


def response_line(variant: str, **fields: object) -> str:
    """One ``ServerResponse`` as serde writes it (no newline). ``fields`` in struct order."""
    return struct_json({TAG: variant, **fields})


def request_line(request: dict) -> str:
    """One decoded ``ClientRequest`` as serde writes it (tag first, struct field order)."""
    variant = request[TAG]
    out: dict = {TAG: variant}
    for name, kind, _spec in _VARIANT_FIELDS.get(variant, ()):
        out[name] = _ordered(request[name], kind)
    return struct_json(out)


def _ordered(value: object, kind: str) -> object:
    if kind == "roles":
        return [_ordered(item, "role_config") for item in value]  # type: ignore[union-attr]
    if kind in _STRUCTS:
        _name, fields = _STRUCTS[kind]
        return {name: _ordered(value[name], sub) for name, sub, _spec in fields}  # type: ignore[index]
    return value


def status(running: bool, message: str) -> str:
    return response_line("Status", running=running, message=message)


def error(message: str) -> str:
    return response_line("Error", message=message)
