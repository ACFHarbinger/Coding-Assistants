"""``Url::parse`` and ``Url::join`` (url 2.5.9) for a special scheme, then ``http::Uri::try_from``
(http 1.5.0): what tower-http 0.6's ``resolve_uri`` does with a redirect's ``Location``.

This follows the url crate's parser state for state: the scheme, the special relative state
(fewer than two slashes and the base's scheme), the authority after the slashes (user info at
the last ``@``, the host up to ``:`` outside brackets, the port), the path with ``\\`` read as
``/`` and dot segments removed, the query and the fragment, each percent-encoded with url's
sets. A host is parsed as ``Host::parse`` does: an IPv6 literal in brackets (written back in
url's compressed form), a domain percent-decoded and mapped to ASCII, and an IPv4 address in
any WHATWG form when the domain ends in a number (written back dotted).

Non-ASCII labels go through Python's IDNA 2003 nameprep instead of UTS 46 (with no length
limit, as ``DnsLength::Ignore``), so exotic international names can differ. Schemes that are
not special (and ``file``) are not parsed here.
"""

from __future__ import annotations

import encodings.idna
import re
from dataclasses import dataclass, replace
from urllib.parse import unquote_to_bytes

DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443, "ftp": 21}
URI_MAX_LEN = 65534  # http 1.5.0 uri::MAX_LEN, checked against the whole serialised URL

_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
_C0_OR_SPACE = "".join(chr(code) for code in range(0x21))
_TAB_OR_NEWLINE = {ord("\t"): None, ord("\n"): None, ord("\r"): None}
# url 2.5.9 parser.rs encode sets; CONTROLS (0x00-0x1F, 0x7F) and non-ASCII are always encoded.
_FRAGMENT = frozenset(' "<>`')
_SPECIAL_QUERY = frozenset(' "#<>\'')
_PATH = frozenset(' "#<>?^`{}')
_USERINFO = _PATH | frozenset("/:;=@[\\]|")
# idna's AsciiDenyList::URL, plus C0 controls, space and DEL.
_HOST_DENIED = frozenset("%#/:<>?@[\\]^|")
_DOTS = str.maketrans({"。": ".", "．": ".", "｡": "."})
_DIGITS = frozenset("0123456789")
_HEX = frozenset("0123456789abcdefABCDEF")
_OCTAL = frozenset("01234567")
# http 1.5.0 URI_CHARS: what an authority may hold besides '%'.
_URI_CHARS = frozenset("!#$&'()*+,-./0123456789:;=?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]_"
                       "abcdefghijklmnopqrstuvwxyz~")


@dataclass(frozen=True)
class Url:
    """A parsed special URL, every part already serialised."""

    scheme: str
    userinfo: str  # "user:password@" as url writes it, or ""
    host: str  # a domain, dotted IPv4, or IPv6 in brackets
    port: int | None  # None when absent or the scheme's default
    path: str  # starts with "/"
    query: str | None
    fragment: str | None

    def text(self, fragment: bool = True) -> str:
        """``Url::as_str``; without the fragment when ``fragment`` is false."""
        out = f"{self.scheme}://{self.userinfo}{self.host}"
        if self.port is not None:
            out += f":{self.port}"
        out += self.path
        if self.query is not None:
            out += "?" + self.query
        if fragment and self.fragment is not None:
            out += "#" + self.fragment
        return out


def parse(text: str) -> Url | None:
    """``Url::parse`` of an absolute special URL; None for another scheme or a parse error."""
    text = _clean(text)
    match = _SCHEME.match(text)
    if match is None:
        return None
    scheme = match.group(0)[:-1].lower()
    if scheme not in DEFAULT_PORTS:
        return None
    return _after_double_slash(scheme, text[match.end():].lstrip("/\\"))


def join(base: Url, location: str) -> Url | None:
    """``base.join(location)``; None on a parse error. ``location`` must not have a scheme
    other than a special one (see ``other_scheme``)."""
    text = _clean(location)
    match = _SCHEME.match(text)
    if match is not None:
        scheme = match.group(0)[:-1].lower()
        if scheme not in DEFAULT_PORTS:
            raise ValueError("not a special scheme")
        rest = text[match.end():]
        slashes = len(rest) - len(rest.lstrip("/\\"))
        if slashes >= 2 or scheme != base.scheme:
            return _after_double_slash(scheme, rest.lstrip("/\\"))
        text = rest  # special relative state
    return _relative(base, text)


def other_scheme(location: str) -> bool:
    """True when ``location`` names a scheme this module does not parse (``file`` included)."""
    match = _SCHEME.match(_clean(location))
    return match is not None and match.group(0)[:-1].lower() not in DEFAULT_PORTS


def to_uri(url: Url) -> str | None:
    """``http::Uri::try_from(String::from(url))``: None when the whole URL (fragment included)
    is longer than ``URI_MAX_LEN`` or the host holds a character an authority may not; else
    the text without the fragment, which ``Uri`` does not keep."""
    if len(url.text().encode("utf-8")) > URI_MAX_LEN:
        return None
    if not set(url.host) <= _URI_CHARS:
        return None
    return url.text(fragment=False)


def parse_host(text: str) -> str | None:
    """``Host::parse`` for a special scheme, serialised; None when url refuses it."""
    if not text:
        return None
    if text.startswith("["):
        if not text.endswith("]"):
            return None
        pieces = _ipv6(text[1:-1])
        return None if pieces is None else f"[{_write_ipv6(pieces)}]"
    domain = _domain_to_ascii(text)
    if not domain:
        return None
    if _ends_in_a_number(domain):
        address = _ipv4(domain)
        if address is None:
            return None
        return ".".join(str((address >> shift) & 0xFF) for shift in (24, 16, 8, 0))
    return domain


# ---------------------------------------------------------------------------- the parser


def _clean(text: str) -> str:
    """Trim C0 controls and spaces at the ends; drop tabs and newlines anywhere."""
    return text.strip(_C0_OR_SPACE).translate(_TAB_OR_NEWLINE)


def _encode(text: str, unsafe: frozenset[str]) -> str:
    """``utf8_percent_encode``: keep printable ASCII outside ``unsafe``; escape the rest."""
    out = []
    for ch in text:
        if 0x20 < ord(ch) < 0x7F and ch not in unsafe:
            out.append(ch)
        else:
            out.extend(f"%{byte:02X}" for byte in ch.encode("utf-8"))
    return "".join(out)


def _relative(base: Url, text: str) -> Url | None:
    """``Parser::parse_relative`` against a special base."""
    if not text:
        return replace(base, fragment=None)
    if text[0] == "?":
        _, query, fragment = _split_rest(text)
        return replace(base, query=query, fragment=fragment)
    if text[0] == "#":
        return replace(base, fragment=_encode(text[1:], _FRAGMENT))
    if text[0] in "/\\":
        if text[1:2] and text[1] in "/\\":
            # A literal "//" hands on what follows it; any other pair of slashes skips them all.
            rest = text[2:] if text.startswith("//") else text.lstrip("/\\")
            return _after_double_slash(base.scheme, rest)
        path, query, fragment = _split_rest(text)
        return replace(base, path=_path(path), query=query, fragment=fragment)
    path, query, fragment = _split_rest(text)
    directory = base.path[:base.path.rfind("/") + 1]  # pop_path
    return replace(base, path=_path(directory + path), query=query, fragment=fragment)


def _after_double_slash(scheme: str, rest: str) -> Url | None:
    """The authority state onwards: user info, host, port, path, query, fragment."""
    end = min((i for i in (rest.find(c) for c in "/\\?#") if i >= 0), default=len(rest))
    at = rest.rfind("@", 0, end)
    userinfo = ""
    if at >= 0:
        user, _, password = rest[:at].partition(":")
        userinfo = _encode(user, _USERINFO)
        if password:
            userinfo += ":" + _encode(password, _USERINFO)
        if user or password:
            userinfo += "@"
        rest = rest[at + 1:]
    inside = False
    cut = len(rest)
    for index, c in enumerate(rest):
        if (c == ":" and not inside) or c in "/\\?#":
            cut = index
            break
        if c == "[":
            inside = True
        elif c == "]":
            inside = False
    host = parse_host(rest[:cut])
    if host is None:
        return None
    rest = rest[cut:]
    port = None
    if rest.startswith(":"):
        rest = rest[1:]
        digits = 0
        while digits < len(rest) and rest[digits] in _DIGITS:
            digits += 1
        if digits < len(rest) and rest[digits] not in "/\\?#":
            return None
        if digits:
            value = int(rest[:digits])
            if value > 0xFFFF:
                return None
            port = None if value == DEFAULT_PORTS[scheme] else value
        rest = rest[digits:]
    path, query, fragment = _split_rest(rest)
    return Url(scheme, userinfo, host, port, _path(path), query, fragment)


def _split_rest(rest: str) -> tuple[str, str | None, str | None]:
    """Path text (``\\`` read as ``/``), then the encoded query and fragment (None when absent)."""
    fragment = None
    hash_at = rest.find("#")
    if hash_at >= 0:
        fragment = _encode(rest[hash_at + 1:], _FRAGMENT)
        rest = rest[:hash_at]
    query = None
    question = rest.find("?")
    if question >= 0:
        query = _encode(rest[question + 1:], _SPECIAL_QUERY)
        rest = rest[:question]
    return rest.replace("\\", "/"), query, fragment


def _is_dot(segment: str) -> bool:
    return segment.lower() in (".", "%2e")


def _is_dot_dot(segment: str) -> bool:
    return segment.lower() in ("..", ".%2e", "%2e.", "%2e%2e")


def _path(path: str) -> str:
    """The path state for a special URL: dot segments (``%2e`` counts) removed, then encoded."""
    out: list[str] = []
    segments = path[1:].split("/") if path.startswith("/") else path.split("/")
    for index, segment in enumerate(segments):
        last = index == len(segments) - 1
        if _is_dot_dot(segment):
            if out:
                out.pop()
            if last:
                out.append("")
        elif _is_dot(segment):
            if last:
                out.append("")
        else:
            out.append(segment)
    return _encode("/" + "/".join(out), _PATH)


# ---------------------------------------------------------------------------- hosts


def _domain_to_ascii(host: str) -> str | None:
    """Percent-decode, then map each label to ASCII; None on a forbidden code point."""
    try:
        text = unquote_to_bytes(host).decode("utf-8")
    except UnicodeError:
        return None
    labels = []
    for label in text.translate(_DOTS).split("."):
        if not label.isascii():
            try:
                label = encodings.idna.nameprep(label)
            except UnicodeError:
                return None
            if "�" in label:
                return None
        if any(c in _HOST_DENIED or ord(c) <= 0x20 or ord(c) == 0x7F for c in label):
            return None
        if label.isascii():
            label = label.lower()
            if label.startswith("xn--") and not _punycode_ok(label):
                return None
            labels.append(label)
        else:
            labels.append("xn--" + label.encode("punycode").decode("ascii"))
    return ".".join(labels)


def _punycode_ok(label: str) -> bool:
    if label.endswith("-"):
        return False
    try:
        decoded = label[4:].encode("ascii").decode("punycode")
        return bool(decoded) and encodings.idna.nameprep(decoded) == decoded
    except UnicodeError:
        return False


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


def _ipv4(domain: str) -> int | None:
    """``parse_ipv4addr``: the address as a number, or None."""
    parts = domain.split(".")
    if parts[-1] == "":
        parts.pop()
    if len(parts) > 4:
        return None
    numbers = []
    for part in parts:
        value = _ipv4_number(part)
        if value is None or value is _NOT_A_NUMBER:
            return None
        numbers.append(value)
    address = numbers.pop()
    if address > 0xFFFFFFFF >> (8 * len(numbers)) or any(n > 255 for n in numbers):
        return None
    for counter, number in enumerate(numbers):
        address += number << (8 * (3 - counter))
    return address


def _ipv6(text: str) -> list[int] | None:
    """``parse_ipv6addr``, step for step: the eight pieces, or None."""
    data = text.encode("utf-8", "surrogatepass")
    length = len(data)
    pieces = [0] * 8
    piece = 0
    compress = None
    i = 0
    if length < 2:
        return None
    if data[0] == ord(":"):
        if data[1] != ord(":"):
            return None
        i, piece, compress = 2, 1, 1
    is_v4 = False
    while i < length:
        if piece == 8:
            return None
        if data[i] == ord(":"):
            if compress is not None:
                return None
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
                    return None
                i = start
                is_v4 = True
            elif data[i] == ord(":"):
                i += 1
                if i == length:
                    return None
            else:
                return None
        if is_v4:
            break
        pieces[piece] = value
        piece += 1
    if is_v4:
        if piece > 6:
            return None
        seen = 0
        while i < length:
            if seen > 0:
                if seen < 4 and data[i] == ord("."):
                    i += 1
                else:
                    return None
            v4 = None
            while i < length and ord("0") <= data[i] <= ord("9"):
                digit = data[i] - ord("0")
                if v4 is None:
                    v4 = digit
                elif v4 == 0:
                    return None  # no leading zero
                else:
                    v4 = v4 * 10 + digit
                    if v4 > 255:
                        return None
                i += 1
            if v4 is None:
                return None
            pieces[piece] = pieces[piece] * 0x100 + v4
            seen += 1
            if seen in (2, 4):
                piece += 1
        if seen != 4:
            return None
    if i < length:
        return None
    if compress is not None:
        swaps = piece - compress
        piece = 7
        while swaps > 0:
            pieces[piece], pieces[compress + swaps - 1] = pieces[compress + swaps - 1], pieces[piece]
            swaps -= 1
            piece -= 1
    elif piece != 8:
        return None
    return pieces


def _write_ipv6(pieces: list[int]) -> str:
    """``write_ipv6``: the first longest run of two or more zero pieces becomes ``::``."""
    start, longest = -1, 1
    run_start = -1
    for index in range(9):
        if index < 8 and pieces[index] == 0:
            if run_start < 0:
                run_start = index
        else:
            if run_start >= 0 and index - run_start > longest:
                start, longest = run_start, index - run_start
            run_start = -1
    if start < 0:
        return ":".join(f"{p:x}" for p in pieces)
    head = ":".join(f"{p:x}" for p in pieces[:start])
    tail = ":".join(f"{p:x}" for p in pieces[start + longest:])
    return f"{head}::{tail}"
