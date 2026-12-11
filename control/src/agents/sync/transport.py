"""The HTTP seam of the cloud adapters (``google_http.rs``) and helpers they share.

Every adapter takes a ``Transport``; tests inject ``ScriptedTransport`` and never reach the
network. There is no production HTTP transport in this port yet: the sync commands use
``FsDrive``, as Rust's do. A real transport must apply ``Authorization`` itself and keep the
token out of ``repr``, recorded headers and error text.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from typing import Protocol

from src.agents.sync.errors import invalid, not_found, precondition


@dataclass
class HttpResponse:
    status: int
    etag: str | None = None
    body: bytes = b""


class Transport(Protocol):
    def send(self, method: str, url: str, extra_headers: list[tuple[str, str]],
             body: bytes | None) -> HttpResponse: ...


def _debug_str(text: str) -> str:
    """Rust's ``{:?}`` of a ``&str`` (quotes, backslash escapes, ``\\u{..}`` for controls)."""
    out = ['"']
    for char in text:
        if char in '"\\':
            out.append("\\" + char)
        elif char == "\n":
            out.append("\\n")
        elif char == "\r":
            out.append("\\r")
        elif char == "\t":
            out.append("\\t")
        elif char == "\0":
            out.append("\\0")
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append(f"\\u{{{ord(char):x}}}")
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def _debug_list(items: list[str]) -> str:
    return "[" + ", ".join(_debug_str(item) for item in items) + "]"


@dataclass
class ScriptedTransport:
    """Test transport: answers from a queue and records each request without credentials.

    A record is ``"<method> <url> headers=[names] extra=["name:value"] body=<utf-8 or empty>"``;
    ``Authorization`` is never in ``extra``. An empty queue fails like a dropped request.
    """

    responses: list[HttpResponse] = field(default_factory=list)
    recorded: list[str] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def send(self, method: str, url: str, extra_headers: list[tuple[str, str]],
             body: bytes | None) -> HttpResponse:
        names = [name for name, _ in extra_headers]
        extras = [f"{name}:{value}" for name, value in extra_headers if name.lower() != "authorization"]
        try:
            body_text = body.decode("utf-8") if body is not None else ""
        except UnicodeDecodeError:
            body_text = ""
        with self._lock:
            self.recorded.append(f"{method} {url} headers={_debug_list(names)} extra={_debug_list(extras)} body={body_text}")
            if not self.responses:
                raise invalid("google drive request failed")
            return self.responses.pop(0)


# ---------------------------------------------------------------------------- shared by adapters


def url_encode(value: str) -> str:
    """Percent-encode every byte but ``A-Z a-z 0-9 - _ . ~`` (spaces too, as ``%20``)."""
    out = []
    for byte in value.encode("utf-8"):
        char = chr(byte)
        if char.isascii() and (char.isalnum() or char in "-_.~"):
            out.append(char)
        else:
            out.append(f"%{byte:02X}")
    return "".join(out)


def encode_object_path(name: str) -> str:
    """Each ``/`` segment encoded on its own (``replica/<id>`` stays two segments)."""
    return "/".join(url_encode(segment) for segment in name.split("/"))


_U64 = re.compile(r"\+?[0-9]+")


def parse_u64(text: str) -> int | None:
    """``str::parse::<u64>``."""
    if _U64.fullmatch(text):
        value = int(text)
        if value < 2**64:
            return value
    return None


def json_size(value: object) -> int:
    """A size given as a decimal string or a non-negative integer; anything else is 0."""
    if isinstance(value, str):
        return parse_u64(value) or 0
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 2**64:
        return value
    return 0


def status_check(status: int, failed: str, conflict_is_precondition: bool = True) -> None:
    """200/201/204 pass; 404 is NotFound; 412 (and 409 when asked) is Precondition."""
    if status in (200, 201, 204):
        return
    if status == 404:
        raise not_found()
    if status == 412 or (conflict_is_precondition and status == 409):
        raise precondition()
    raise invalid(failed)


class BadPayload(Exception):
    """A response body that serde would refuse; adapters turn it into their own message."""


def load_object(body: bytes) -> dict:
    """The body as a JSON object (a derived serde struct needs one)."""
    try:
        value = json.loads(body)
    except (ValueError, RecursionError) as error:
        raise BadPayload from error
    if not isinstance(value, dict):
        raise BadPayload
    return value


def opt_str(row: dict, name: str, default: str | None = "") -> str | None:
    """A ``#[serde(default)] String`` (or ``Option<String>`` when ``default`` is None)."""
    if name not in row:
        return default
    value = row[name]
    if value is None and default is None:
        return None
    if not isinstance(value, str):
        raise BadPayload
    return value


def list_of_objects(value: object) -> list[dict]:
    """``#[serde(default)] Vec<Struct>``: every element must be an object."""
    if value is None:
        raise BadPayload
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise BadPayload
    return value
