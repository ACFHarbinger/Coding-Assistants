"""``validate_openai_compatible_endpoint`` (``src-tauri/src/client/endpoint_link.rs``).

The address of an attached OpenAI-compatible service: trimmed, at most 2048 bytes, no control
character, and an ``http``/``https`` URL with a host and no user name or password. The answer
is the trimmed text itself, so only accept/reject has to match Rust.

Rust parses with the ``url`` crate (2.5.9, WHATWG). This follows its code for the parts an
``http``/``https`` URL can fail on: the scheme, the authority slashes, the user info, the host
(IPv6 in brackets, percent-decoding, the forbidden domain code points, the IPv4 "ends in a
number" rule) and the port. The path, query and fragment never fail. Non-ASCII hosts and
``xn--`` labels go through Python's IDNA 2003 nameprep instead of UTS 46, so exotic
international names can be judged differently.

No lane owned this (the plan names no endpoint-link lane), so it lives here as the default of
``secret.endpoint``'s validator seam.
"""

from __future__ import annotations

import encodings.idna
import unicodedata
from urllib.parse import unquote_to_bytes

from src.agents.store.text import trim
from src.shared.errors import JobError

ENDPOINT_URL_ERROR = ("OpenAI-compatible endpoint must be an http or https URL with a host and no "
                      "username or password.")
MAX_ENDPOINT_LEN = 2048
_SCHEME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-.")
# idna's AsciiDenyList::URL: C0 controls, space and DEL, plus these.
_DENIED = frozenset("%#/:<>?@[\\]^|")
_DOTS = ("。", "．", "｡")  # map to "." under UTS 46
_DIGITS = frozenset("0123456789")
_HEX = frozenset("0123456789abcdefABCDEF")
_OCTAL = frozenset("01234567")


class _Invalid(Exception):
    pass


def validate_openai_compatible_endpoint(raw: str) -> str:
    """The trimmed address, or ``JobError(ENDPOINT_URL_ERROR, 400)``."""
    endpoint = trim(raw)
    if not endpoint or len(endpoint.encode("utf-8", "surrogatepass")) > MAX_ENDPOINT_LEN:
        raise JobError(ENDPOINT_URL_ERROR)
    if any(unicodedata.category(c) == "Cc" for c in endpoint):  # char::is_control
        raise JobError(ENDPOINT_URL_ERROR)
    try:
        _check_url(endpoint)
    except _Invalid:
        raise JobError(ENDPOINT_URL_ERROR) from None
    return endpoint


def _check_url(text: str) -> None:
    # Parser::parse_scheme: an ASCII letter, scheme characters, then ':'.
    colon = text.find(":")
    scheme = text[:colon] if colon > 0 else ""
    if not scheme or not scheme[0].isascii() or not scheme[0].isalpha() or not set(scheme) <= _SCHEME_CHARS:
        raise _Invalid  # RelativeUrlWithoutBase
    if scheme.lower() not in ("http", "https"):
        raise _Invalid
    rest = text[colon + 1:].lstrip("/\\")  # special authority (ignore) slashes state
    rest = _skip_userinfo(rest)
    host, rest = _split_host(rest)
    _check_host(host)
    if rest.startswith(":"):
        _check_port(rest[1:])


def _skip_userinfo(rest: str) -> str:
    """``Parser::parse_userinfo``: refuse a user name or password; return what follows the '@'."""
    last_at = -1
    for index, c in enumerate(rest):
        if c in "/?#\\":
            break
        if c == "@":
            last_at = index
    if last_at < 0:
        return rest
    remaining = rest[last_at + 1:]
    if last_at == 0:
        if remaining[:1] and remaining[0] in "/?#\\":
            raise _Invalid  # EmptyHost
        return remaining
    username, _, password = rest[:last_at].partition(":")
    if username or password:
        raise _Invalid
    return remaining


def _split_host(rest: str) -> tuple[str, str]:
    """``Parser::parse_host``: the host text up to ':' (outside brackets), '\\', '/', '?' or '#'."""
    inside = False
    for index, c in enumerate(rest):
        if (c == ":" and not inside) or c in "\\/?#":
            return rest[:index], rest[index:]
        if c == "[":
            inside = True
        elif c == "]":
            inside = False
    return rest, ""


def _check_port(rest: str) -> None:
    """``Parser::parse_port``: digits up to '/', '?', '#' or '\\'; at most 65535."""
    port = 0
    for c in rest:
        if c in _DIGITS:
            port = port * 10 + int(c)
            if port > 0xFFFF:
                raise _Invalid
        elif c in "/?#\\":
            return
        else:
            raise _Invalid


def _check_host(host: str) -> None:
    """``Host::parse_cow`` for a special scheme."""
    if not host:
        raise _Invalid  # EmptyHost
    if host.startswith("["):
        if not host.endswith("]"):
            raise _Invalid
        _check_ipv6(host[1:-1].encode("utf-8"))
        return
    domain = _domain_to_ascii(host)
    if not domain:
        raise _Invalid
    if _ends_in_a_number(domain):
        _check_ipv4(domain)


def _domain_to_ascii(host: str) -> str:
    """Percent-decode, then map each label; raise on a forbidden code point or a bad label."""
    try:
        text = unquote_to_bytes(host).decode("utf-8")
    except UnicodeDecodeError:
        raise _Invalid from None
    for dot in _DOTS:
        text = text.replace(dot, ".")
    labels = []
    for label in text.split("."):
        if label.isascii():
            labels.append(_ascii_label(label))
        else:
            try:
                mapped = encodings.idna.nameprep(label)
            except UnicodeError:
                raise _Invalid from None
            if "�" in mapped or any(_denied(c) for c in mapped):
                raise _Invalid
            labels.append(_ascii_label(mapped) if mapped.isascii() else "xn--")
    return ".".join(labels)


def _denied(c: str) -> bool:
    return c in _DENIED or ord(c) <= 0x20 or ord(c) == 0x7F


def _ascii_label(label: str) -> str:
    if any(_denied(c) for c in label):
        raise _Invalid
    lower = label.lower()
    if lower.startswith("xn--"):
        if lower.endswith("-"):
            raise _Invalid
        try:
            decoded = lower[4:].encode("ascii").decode("punycode")
            if not decoded or encodings.idna.nameprep(decoded) != decoded:
                raise _Invalid
        except UnicodeError:
            raise _Invalid from None
    return lower


def _ends_in_a_number(domain: str) -> bool:
    parts = domain.split(".")
    last = parts.pop()
    if not last:
        if not parts:
            return False
        last = parts.pop()
    if last and set(last) <= _DIGITS:
        return True
    return _ipv4_number(last) is not _NOT_A_NUMBER


_NOT_A_NUMBER = object()


def _ipv4_number(part: str) -> object:
    """``parse_ipv4number``: an int, ``None`` past ``u32::MAX``, or ``_NOT_A_NUMBER``."""
    if not part:
        return _NOT_A_NUMBER
    radix, digits = 10, _DIGITS
    if part[:2] in ("0x", "0X"):
        part, radix, digits = part[2:], 16, _HEX
    elif len(part) >= 2 and part[0] == "0":
        part, radix, digits = part[1:], 8, _OCTAL
    if not part:
        return 0
    if not set(part) <= digits:
        return _NOT_A_NUMBER
    value = int(part, radix)
    return value if value <= 0xFFFFFFFF else None


def _check_ipv4(domain: str) -> None:
    """``parse_ipv4addr``."""
    parts = domain.split(".")
    if parts[-1] == "":
        parts.pop()
    if len(parts) > 4:
        raise _Invalid
    numbers = []
    for part in parts:
        value = _ipv4_number(part)
        if value is None or value is _NOT_A_NUMBER:
            raise _Invalid
        numbers.append(value)
    last = numbers.pop()
    if last > 0xFFFFFFFF >> (8 * len(numbers)) or any(n > 255 for n in numbers):
        raise _Invalid


def _check_ipv6(data: bytes) -> None:
    """``parse_ipv6addr``, step for step (only success matters here)."""
    length = len(data)
    pieces = [0] * 8
    piece = 0
    compress = None
    i = 0
    if length < 2:
        raise _Invalid
    if data[0] == ord(":"):
        if data[1] != ord(":"):
            raise _Invalid
        i, piece, compress = 2, 1, 1
    is_v4 = False
    while i < length:
        if piece == 8:
            raise _Invalid
        if data[i] == ord(":"):
            if compress is not None:
                raise _Invalid
            i += 1
            piece += 1
            compress = piece
            continue
        start = i
        end = min(length, start + 4)
        value = 0
        while i < end and chr(data[i]) in _HEX:
            value = value * 16 + int(chr(data[i]), 16)
            i += 1
        if i < length:
            if data[i] == ord("."):
                if i == start or piece > 6:
                    raise _Invalid
                i = start
                is_v4 = True
            elif data[i] == ord(":"):
                i += 1
                if i == length:
                    raise _Invalid
            else:
                raise _Invalid
        if is_v4:
            break
        pieces[piece] = value
        piece += 1
    if is_v4:
        if piece > 6:
            raise _Invalid
        seen = 0
        while i < length:
            if seen > 0:
                if seen < 4 and data[i] == ord("."):
                    i += 1
                else:
                    raise _Invalid
            v4 = None
            while i < length and ord("0") <= data[i] <= ord("9"):
                digit = data[i] - ord("0")
                if v4 is None:
                    v4 = digit
                elif v4 == 0:
                    raise _Invalid  # no leading zero
                else:
                    v4 = v4 * 10 + digit
                    if v4 > 255:
                        raise _Invalid
                i += 1
            if v4 is None:
                raise _Invalid
            seen += 1
            if seen in (2, 4):
                piece += 1
        if seen != 4:
            raise _Invalid
    if i < length:
        raise _Invalid
    if compress is None and piece != 8:
        raise _Invalid
