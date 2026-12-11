"""Host and same-origin checks for the CA control server.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import ipaddress
import math
import re
from urllib.parse import urlparse

<<<<<<< CA
_HOST_HEADER = re.compile(r"(\[[0-9A-Fa-f:.]+\]|[^:\[\]/@\s]+)(?::(\d{1,5}))?\Z")
=======
_STUDIO = Path(__file__).with_name("studio.html")
_HOST_PORT = re.compile(r"(\[[0-9a-f:.]+\]|[^:\[\]/@\s]+)(?::(\d{1,5}))?\Z")
_LOOPBACK_NAMES = {"127.0.0.1", "localhost", "[::1]"}
>>>>>>> RP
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


def _host_parts(value: str) -> tuple[str, int | None] | None:
    """Name and port of a Host value or an ``allowed_hosts`` entry; None when malformed.

    IPv6 names come back in brackets and compressed (``[fe80::1]``); a bare IPv6 address
    (an ``allowed_hosts`` entry such as ``fe80::1``) has no port."""
    value = value.strip().lower()
    if value.count(":") > 1 and not value.startswith("["):
        value = f"[{value}]"
    match = _HOST_PORT.fullmatch(value)
    if match is None:
        return None
    name, port = match.group(1), match.group(2)
    if name.startswith("["):
        try:
            name = f"[{ipaddress.IPv6Address(name[1:-1]).compressed}]"
        except ValueError:
            return None
    return name, int(port) if port else None


def _own_address(bound_host: str) -> str | None:
    """The one address a server is bound to, as a Host name; None for a wildcard bind.

    A hostname bind lands on an IP (127.0.1.1 for some machine names), and that literal is
    what job workers are handed."""
    try:
        address = ipaddress.ip_address(bound_host.split("%", 1)[0])
    except ValueError:
        return None
    if address.is_unspecified:
        return None
    return f"[{address.compressed}]" if address.version == 6 else address.compressed


def _host_allowed(server, host: str) -> bool:
<<<<<<< CA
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
=======
    """DNS-rebinding defence, on every bind (Cross, 2026-12-11: keep the Host check).

    A page that rebinds its own name to this server still sends that name in Host, so only
    these names are served:

    - a loopback name (127.0.0.1, localhost, [::1]) on the listening port. An ``ssh-forwarded``
      session is reached through a local port the server cannot know, so any port is accepted;
    - an ``allowed_hosts`` entry: ``name:port`` must match exactly, a bare name or IP matches on
      the listening port. Empty by default, so a 0.0.0.0 bind answers only loopback names;
    - the IP of a bind to one specific address, on the listening port. A rebinding page
      sends its own name, never this literal, and job workers are handed this address.
    """
    bound_host, bound_port = server.server_address[:2]
    parts = _host_parts(host)
    if parts is None:
        return False
    name, given_port = parts
    port = 80 if given_port is None else given_port
    for entry in getattr(server, "allowed_hosts", ()):
        listed = _host_parts(entry)
        if listed is not None and listed[0] == name and port == (bound_port if listed[1] is None
                                                                 else listed[1]):
            return True
    if name in _LOOPBACK_NAMES:
        forwarded = (getattr(server, "ssh_forwarded", False)
                     or getattr(server, "session_kind", "loopback") == "ssh-forwarded")
        return forwarded or port == bound_port
    return port == bound_port and name == _own_address(bound_host)
>>>>>>> RP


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
