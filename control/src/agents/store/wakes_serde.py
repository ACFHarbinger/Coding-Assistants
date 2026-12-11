"""serde_json error texts for ``serde_json::from_str`` of a struct of bools.

A port of serde_json 1.0.151's parser errors ("key must be a string at line 1 column 2")
and of serde's derive errors (missing field, duplicate field, invalid length, invalid type),
enough to reproduce what ``get_wake_policy`` reports for corrupt stored text. Positions follow
serde_json's ``StrRead``: ``error`` points at the last byte read, ``peek_error`` at the next.
"""

from __future__ import annotations

from src.agents.store.jsontext import f64_display, string_text  # noqa: F401  (f64_display re-exported)
from src.agents.store.serde_reader import Reader as _Reader, SerdeError  # noqa: F401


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
