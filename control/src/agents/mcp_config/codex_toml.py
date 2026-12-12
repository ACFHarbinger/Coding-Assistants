"""The Codex ``[mcp_servers.<key>]`` snippet, byte for byte as ``toml_edit`` 0.22 prints a fresh
document (``render_codex_toml`` in ``crates/hub/src/mcp/mod.rs``).

Only the fresh-document case is ported: the commands only ever render a snippet from an empty
config. Editing an existing ``config.toml`` while keeping its layout needs a TOML editor, which
the standard library does not have.

String and key quoting follow ``toml_write`` 0.1: a basic string when nothing needs escaping, a
literal string when only backslashes or double quotes would, and so on (``as_default``).
"""

from __future__ import annotations

from collections.abc import Iterable


class _Metrics:
    def __init__(self, data: bytes) -> None:
        self.max_single = self.max_double = 0
        self.escape_codes = self.escape = self.newline = False
        single = double = 0
        for byte in data:
            single = single + 1 if byte == 0x27 else 0
            double = double + 1 if byte == 0x22 else 0
            self.max_single, self.max_double = max(self.max_single, single), max(self.max_double, double)
            if byte == 0x5C:
                self.escape = True
            elif byte == 0x09:
                pass
            elif byte == 0x0A:
                self.newline = True
            elif byte <= 0x1F or byte == 0x7F:
                self.escape_codes = True


def _escaped(data: bytes, multiline: bool) -> str:
    """``write_toml_value``'s escaping loop for basic strings."""
    out = bytearray()
    max_quotes = 2 if multiline else 0
    stream = data
    simple = {0x08: b"\\b", 0x09: b"\\t", 0x0C: b"\\f", 0x0D: b"\\r", 0x5C: b"\\\\"}
    while stream:
        end, escape, quotes = 0, None, 0
        for i, byte in enumerate(stream):
            if byte == 0x22:
                quotes += 1
                if quotes > max_quotes:
                    escape = b'\\"'
                    break
            else:
                quotes = 0
            if byte in simple:
                escape = simple[byte]
                break
            if byte == 0x0A and not multiline:
                escape = b"\\n"
                break
            if byte != 0x0A and byte != 0x22 and (byte <= 0x1F or byte == 0x7F):
                break
            end = i + 1
        out += stream[:end]
        if escape is not None:
            out += escape
            stream = stream[end + 1:]
        else:
            stream = stream[end:]
            if stream:
                out += f"\\u{stream[0]:04X}".encode("ascii")
                stream = stream[1:]
    return out.decode("utf-8")


def _write(text: str, encoding: str, newline: bool) -> str:
    data = text.encode("utf-8")
    delimiter = {"literal": "'", "basic": '"', "ml_literal": "'''", "ml_basic": '"""'}[encoding]
    multiline = encoding.startswith("ml_")
    body = _escaped(data, multiline) if encoding.endswith("basic") else text
    return delimiter + ("\n" if newline and multiline else "") + body + delimiter


def string_repr(text: str) -> str:
    """``TomlStringBuilder::as_default``."""
    m = _Metrics(text.encode("utf-8"))
    if not (m.escape_codes or m.escape or m.max_double or m.newline):
        return _write(text, "basic", m.newline)
    if not (m.escape_codes or m.max_single or m.newline):
        return _write(text, "literal", m.newline)
    if not (m.escape_codes or m.escape or m.max_double > 2):
        return _write(text, "ml_basic", m.newline)
    if not (m.escape_codes or m.max_single > 2):
        return _write(text, "ml_literal", m.newline)
    return _write(text, "ml_basic" if m.newline else "basic", m.newline)


def key_repr(key: str) -> str:
    """``TomlKeyBuilder::as_default``."""
    data = key.encode("utf-8")
    if data and all(chr(b).isascii() and (chr(b).isalnum() or b in b"-_") for b in data):
        return key
    single = b"'" in data
    double = b'"' in data
    escape = b"\\" in data
    codes = any((b <= 0x1F and b != 0x09) or b == 0x7F for b in data)
    if not (codes or escape or double):
        return _write(key, "basic", False)
    if not (codes or single):
        return _write(key, "literal", False)
    return _write(key, "basic", False)


def render_fresh(entries: Iterable) -> str:
    """One ``[mcp_servers.<key>]`` table per entry, keys sorted, a blank line between tables."""
    ordered: dict[str, object] = {}
    for entry in entries:
        ordered[entry.key] = entry
    blocks = []
    for key in sorted(ordered, key=lambda k: k.encode("utf-8")):
        entry = ordered[key]
        if getattr(entry, "url", None) is not None:
            blocks.append(f"[mcp_servers.{key_repr(key)}]\nurl = {string_repr(entry.url)}\n")
            continue
        args = ", ".join(string_repr(arg) for arg in entry.args)
        blocks.append(f"[mcp_servers.{key_repr(key)}]\ncommand = {string_repr(entry.command)}\nargs = [{args}]\n")
    return "\n".join(blocks)
