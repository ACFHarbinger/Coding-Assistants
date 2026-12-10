"""Host and same-origin checks for the CA control server.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import ipaddress
import math
import re
from urllib.parse import urlparse

_HOST_HEADER = re.compile(r"(\[[0-9A-Fa-f:.]+\]|[^:\[\]/@\s]+)(?::(\d{1,5}))?\Z")
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_JSON_LIMIT = 65_536
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_WILDCARD = {"0.0.0.0", "::", ""}


def _sanitize_json(value):
    """Replace non-finite floats (NaN/Inf) with None so responses are strict RFC 8259 JSON."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json(v) for v in value]
    return value


def _ip(name: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(name.strip("[]"))
    except ValueError:
        return None


def is_loopback(host: str) -> bool:
    """True for a loopback name or address (``localhost``, ``127.0.0.0/8``, ``::1``)."""
    if host.lower() in _LOOPBACK:
        return True
    address = _ip(host)
    return address is not None and address.is_loopback


def _host_allowed(server, host: str) -> bool:
    """DNS-rebinding defence: answer only to a name the server was asked to serve, on its own port.

    Accepted names: the loopback names, the configured ``--host`` and ``--allow-host`` names.
    A server on a wildcard address (``0.0.0.0``, ``::``) cannot know its own names, so it also
    accepts any IP address: a rebinding page reaches it by a domain name, never by an address.
    """
    allowed = getattr(server, "allowed_hosts", ())
    if host in allowed:  # an exact Host value the operator listed, port included
        return True
    match = _HOST_HEADER.fullmatch(host)
    if match is None or int(match.group(2) or 80) != server.server_address[1]:
        return False
    name = match.group(1).strip("[]")
    configured = getattr(server, "configured_host", "127.0.0.1").strip("[]").lower()
    if name in _LOOPBACK or name == configured or name in allowed:
        return True
    return configured in _WILDCARD and _ip(name) is not None


def _same_origin_write(server, headers, host: str) -> bool:
    """False for a state-changing request that a page on another origin made the browser send.

    A browser names the page in Origin on every cross-origin write (Referer and Sec-Fetch-Site
    are the fallbacks), and a text/plain POST needs no preflight. The desktop app, the CLI and
    the job workers send none of the three.
    """
    source = headers.get("Origin", "").strip().lower()
    if not source and headers.get("Referer"):
        referer = urlparse(headers.get("Referer", "").strip().lower())
        source = f"{referer.scheme}://{referer.netloc}"
    if source:
        own = {f"http://{host}"} if host else {f"http://{name}:{server.server_address[1]}"
                                                for name in ("127.0.0.1", "localhost", "[::1]")}
        return source in own or source in getattr(server, "allowed_origins", ())
    return headers.get("Sec-Fetch-Site", "same-origin").strip().lower() in {"same-origin", "none"}
