"""Animated V-Tuber avatar presence (U17 / #307): the agent preference
(``crates/hub/src/store/agents/vtuber.rs``) and the local Open-LLM-VTuber bridge probe and
speech forward (``src-tauri/src/commands/hub/vtuber.rs``).

The bridge is only ever a loopback HTTP(S) server, and nothing here calls it on its own: the
probe and the forward run when a route asks. A forward that fails answers
``forwarded: false`` with a reason instead of an error, so message delivery never waits on it.

Where Python differs from Rust on purpose (all refuse more, never less):

* Redirects are not followed (reqwest follows up to 10). A 3xx is a failed attempt, so a
  redirect can never lead the call off the loopback host.
* A URL with a user name or password, a percent-encoded or non-ASCII host, or a bracketed
  IPv6 host is refused. Rust refuses IPv6 too (``"[::1]"`` is not an ``IpAddr``); it accepts
  the other two forms.
* For schemes other than http and https the text is always "must begin with"; the ``url``
  crate gives the parse error for a few malformed ones (``ftp://``).
"""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import quote

from src.agents.store import agents
from src.agents.store.audit import record_settings_audit_event
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.shared.errors import JobError

DEFAULT_VTUBER_URL = "http://127.0.0.1:12393"
MAX_CHARACTER_CHARS = 64
PROBE_TIMEOUT = 1.5
FORWARD_TIMEOUT = 2.0
PROBE_PATHS = ("/health", "/", "/web-tool")
SPEAK_PATHS = ("/speak", "/tts", "/web-tool/speak")

PARSE_ERROR = "Bridge URL must be a valid http:// or https:// URL"
SCHEME_ERROR = "Bridge URL must begin with http:// or https://"
LOOPBACK_ERROR = "V-Tuber bridge must use a loopback host"

_SCHEME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-.")
# The url crate's forbidden domain code points (C0 controls, space and DEL are refused too).
_FORBIDDEN_HOST = frozenset("%#/:<>?@[\\]^|")
_PATH_SAFE = "/%:@!$&'()*+,;=-._~"


# ---------------------------------------------------------------------------- the agent preference


def set_agent_animated_avatar(hub: Hub, agent_id: str, enabled: bool, character: str | None) -> dict:
    """Set or clear the agent's animated avatar; the updated ``AgentRecord``.

    ``enabled = False`` returns the agent to its static avatar. A change writes a settings
    audit row (``agent.<id>.animated_avatar``, action
    ``set_animated_avatar:<old>-><new>,character:<c>``); setting the same values again writes
    nothing.
    """
    cleaned = None
    if character is not None:
        trimmed = trim(character)
        if len(trimmed) > MAX_CHARACTER_CHARS:
            raise invalid("character name exceeds maximum length of 64 characters")
        cleaned = trimmed or None
    current = next((a for a in agents.list_agents(hub) if a["id"] == agent_id), None)
    if current is None:
        raise not_found(agent_id)
    if current["animated_avatar"] == enabled and current["vtuber_character"] == cleaned:
        return current
    hub.conn.execute("UPDATE agents SET animated_avatar = ?, vtuber_character = ? WHERE id = ?",
                     (1 if enabled else 0, cleaned, agent_id))
    action = (f"set_animated_avatar:{_bool(current['animated_avatar'])}->{_bool(enabled)},"
              f"character:{cleaned if cleaned is not None else '<none>'}")
    record_settings_audit_event(hub, f"agent.{agent_id}.animated_avatar", agent_id, action)
    return agents.get_agent(hub, agent_id)


def _bool(value: bool) -> str:
    return "true" if value else "false"


# ---------------------------------------------------------------------------- the bridge URL


@dataclass(frozen=True)
class Endpoint:
    """A checked bridge base URL: the text Rust answers with, and where to connect."""

    text: str  # trimmed, trailing '/' removed; Rust appends "/health" etc. to this text
    scheme: str  # "http" or "https"
    host: str  # what to connect to: "localhost" or a dotted IPv4 address
    port: int

    def target(self, suffix: str) -> str:
        """The request target (path and query) of ``<text><suffix>``."""
        _, _, rest = _split_url(_drop_tabs(self.text + suffix))
        path, sep, query = rest.partition("#")[0].partition("?")
        target = quote(path, safe=_PATH_SAFE) or "/"
        return target + ("?" + quote(query, safe=_PATH_SAFE + "?") if sep else "")


def _drop_tabs(url: str) -> str:
    """The url crate removes ASCII tab and newline anywhere in the input."""
    return url.replace("\t", "").replace("\n", "").replace("\r", "")


def _split_url(url: str) -> tuple[str, str, str]:
    """(scheme, authority, the rest from the first '/', '?' or '#') of a special URL."""
    colon = url.find(":")
    scheme = url[:colon] if colon > 0 else ""
    if not scheme or not (scheme[0].isascii() and scheme[0].isalpha()) or not set(scheme) <= _SCHEME_CHARS:
        raise JobError(PARSE_ERROR)
    rest = url[colon + 1:].lstrip("/\\").replace("\\", "/")
    end = next((i for i, c in enumerate(rest) if c in "/?#"), len(rest))
    return scheme.lower(), rest[:end], rest[end:]


def _ipv4_part(part: str) -> int:
    """One WHATWG IPv4 number: ``0x`` hex, a leading ``0`` octal, else decimal."""
    if part[:2] in ("0x", "0X"):
        digits, base = part[2:], 16
        if digits and not all(c in "0123456789abcdefABCDEF" for c in digits):
            raise ValueError(part)
        return int(digits, 16) if digits else 0
    if len(part) > 1 and part.startswith("0"):
        digits, base = part[1:], 8
        if not all(c in "01234567" for c in digits):
            raise ValueError(part)
        return int(digits, base)
    if not part.isdigit():
        raise ValueError(part)
    return int(part)


def _ipv4(host: str) -> int | None:
    """The address when ``host`` ends in a number (so the url crate reads it as IPv4), else None.
    A malformed IPv4 host raises ``ValueError``."""
    parts = host.split(".")
    if parts[-1] == "" and len(parts) > 1:
        parts.pop()
    last = parts[-1]
    if not (last.isdigit() or (last[:2] in ("0x", "0X") and all(c in "0123456789abcdefABCDEF" for c in last[2:]))):
        return None
    if len(parts) > 4 or any(not p for p in parts):
        raise ValueError(host)
    numbers = [_ipv4_part(p) for p in parts]
    if any(n > 255 for n in numbers[:-1]) or numbers[-1] >= 256 ** (5 - len(numbers)):
        raise ValueError(host)
    address = numbers[-1]
    for index, n in enumerate(numbers[:-1]):
        address += n << (8 * (3 - index))
    return address


def sanitize_endpoint(raw: str | None) -> Endpoint:
    """``sanitize_endpoint``: the default when blank; else an http(s) URL on a loopback host.
    Refuses with ``JobError(..., 400)`` and Rust's texts."""
    url = trim(raw if raw is not None else DEFAULT_VTUBER_URL)
    if not url:
        url = DEFAULT_VTUBER_URL
    if any(ord(c) < 0x20 and c not in "\t\n\r" for c in url):
        raise JobError(PARSE_ERROR)
    scheme, authority, _ = _split_url(_drop_tabs(url))
    if scheme not in ("http", "https"):
        raise JobError(SCHEME_ERROR)
    if "@" in authority:
        raise JobError(PARSE_ERROR)
    host, port = _split_port(authority, scheme)
    return Endpoint(url.rstrip("/"), scheme, _loopback_host(host), port)


def _split_port(authority: str, scheme: str) -> tuple[str, int]:
    default = 443 if scheme == "https" else 80
    if authority.startswith("["):
        close = authority.find("]")
        if close < 0:
            raise JobError(PARSE_ERROR)
        host, after = authority[: close + 1], authority[close + 1:]
        if after and not after.startswith(":"):
            raise JobError(PARSE_ERROR)
        port_text = after[1:] if after else ""
    else:
        host, _, port_text = authority.partition(":")
    if port_text:
        if not port_text.isascii() or not port_text.isdigit() or int(port_text) > 0xFFFF:
            raise JobError(PARSE_ERROR)
        return host, int(port_text)
    return host, default


def _loopback_host(host: str) -> str:
    """The host to connect to, when it is ``localhost`` or a 127.0.0.0/8 address."""
    if not host:
        raise JobError(PARSE_ERROR)
    if host.startswith("["):
        try:
            ipaddress.IPv6Address(host[1:-1])
        except ValueError:
            raise JobError(PARSE_ERROR) from None
        raise JobError(LOOPBACK_ERROR)
    if not host.isascii() or any(c in _FORBIDDEN_HOST or ord(c) <= 0x20 or ord(c) == 0x7F for c in host):
        raise JobError(PARSE_ERROR if any(c in _FORBIDDEN_HOST - {"%"} for c in host) else LOOPBACK_ERROR)
    lowered = host.lower()
    try:
        address = _ipv4(lowered)
    except ValueError:
        raise JobError(PARSE_ERROR) from None
    if address is None:
        if lowered == "localhost":
            return "localhost"
        raise JobError(LOOPBACK_ERROR)
    if address >> 24 != 127:
        raise JobError(LOOPBACK_ERROR)
    return str(ipaddress.IPv4Address(address))


# ---------------------------------------------------------------------------- bridge calls


def _call(endpoint: Endpoint, method: str, suffix: str, timeout: float, body: bytes | None = None) -> int | None:
    """One request; the status, or None when there was no answer within ``timeout``."""
    deadline = time.monotonic() + timeout
    if endpoint.scheme == "https":
        connection: http.client.HTTPConnection = http.client.HTTPSConnection(
            endpoint.host, endpoint.port, timeout=timeout, context=ssl.create_default_context())
    else:
        connection = http.client.HTTPConnection(endpoint.host, endpoint.port, timeout=timeout)
    headers = {"Accept": "*/*"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        connection.request(method, endpoint.target(suffix), body=body, headers=headers)
        if connection.sock is not None:
            connection.sock.settimeout(max(0.01, deadline - time.monotonic()))
        response = connection.getresponse()
        response.read()
        return response.status
    except (OSError, http.client.HTTPException, ValueError, socket.timeout):
        return None
    finally:
        connection.close()


def test_vtuber_bridge(base_url: str | None) -> dict:
    """``hub_test_vtuber_bridge``: is the local Open-LLM-VTuber reachable? Never automatic."""
    endpoint = sanitize_endpoint(base_url)
    for suffix in PROBE_PATHS:
        status = _call(endpoint, "GET", suffix, PROBE_TIMEOUT)
        if status is not None and (200 <= status < 300 or status == 404):
            return {"available": True, "endpoint": endpoint.text,
                    "message": f"Connected to Open-LLM-VTuber at {endpoint.text}"}
    return {"available": False, "endpoint": endpoint.text,
            "message": f"Could not reach Open-LLM-VTuber at {endpoint.text} (server offline)"}


def forward_vtuber_speech(agent_id: str, text: str, character: str | None, base_url: str | None) -> dict:
    """``hub_forward_vtuber_speech``: post finished assistant text to the bridge's direct speak
    endpoint (skipping its own LLM loop). Fails closed: ``forwarded: false`` and a reason."""
    endpoint = sanitize_endpoint(base_url)
    payload = to_compact({"text": text, "character": character, "agent_id": agent_id}).encode("utf-8")
    for suffix in SPEAK_PATHS:
        status = _call(endpoint, "POST", suffix, FORWARD_TIMEOUT, payload)
        if status is not None and 200 <= status < 300:
            return {"forwarded": True, "error": None}
    return {"forwarded": False,
            "error": f"Open-LLM-VTuber at {endpoint.text} unreachable; static avatar active"}
