"""Attach an Orchestrate role to an OpenAI-compatible HTTP service that is already running
(``src-tauri/src/client/endpoint_link.rs`` and ``endpoint_health.rs``, P8 / U9, #88).

"Connected" means the role sends chat completions to the saved address; it does not mean a
probe succeeded (that is ``check_endpoint_health``). Nothing here starts, owns or signals a
process, so ``owns_process`` is always false. The link state lives in the role's config
(``endpoint`` and ``endpoint_state``), not here.

``attached_endpoint`` is the LLM client's seam (``llm.set_attached_endpoint``); ``install``
puts it there. It is a ``src.agents.lifecycle`` start hook, so a role with a saved connected
endpoint works as soon as control serves; the endpoint routes and the port 5555 listener
call it too.

The health probe is ``GET {base}/models`` with a 3 s limit and at most two redirects. A key
saved for the address goes as ``Authorization: Bearer``. As in reqwest 0.13, a redirect to
another scheme, host or port (the scheme's default when none is written) drops it for that hop
and every later one. Its message never holds the address, a reply body or a credential.
A redirect is handled in tower-http 0.6's order: a ``Location`` that does not resolve hands
back the 3xx status, a third redirect is ``REDIRECT_HEALTH``, and a scheme other than http(s)
is reqwest's builder error (unreachable).

``Location`` resolves as tower-http's ``resolve_uri`` does: its bytes must be UTF-8, then
``Url::join`` (url 2.5.9) strips C0 controls and spaces at the ends and tabs and newlines
inside, reads ``\\`` as ``/`` in an http(s) path, removes dot segments, drops a default port
and percent-encodes what WHATWG encodes in the path and query (non-ASCII, spaces, quotes,
``<>`` and so on); ``http::Uri`` drops the fragment. A non-ASCII host is converted with
Python's IDNA 2003 codec rather than UTS 46, so exotic names can differ. Nothing in a reply
can make the probe raise: an address the client cannot use is "could not reach".
"""

from __future__ import annotations

import http.client
import re
import socket
import time
from urllib.parse import quote, unquote, urljoin, urlsplit

from src.agents import lifecycle
from src.agents.secret.endpoint import http_api_key
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR, validate_openai_compatible_endpoint
from src.agents.store.text import trim
from src.shared.errors import JobError

CONNECTED = "connected"
DISCONNECTED = "disconnected"
ENDPOINT_STATES = (CONNECTED, DISCONNECTED)
DISCONNECTED_ENDPOINT = "OpenAI-compatible endpoint is disconnected. Connect it before running this role."
HEALTH_TIMEOUT = 3.0
MAX_REDIRECTS = 2
_REDIRECTS = (301, 302, 303, 307, 308)
# WHATWG special schemes but ``file``: ``Url::join`` refuses one of these with an empty host.
_HOST_REQUIRED = ("http", "https", "ws", "wss", "ftp")
_AUTHORITY = re.compile(r"(?:[A-Za-z][A-Za-z0-9+.-]*:)?//")
_PATH_SAFE = "/%:@!$&'()*+,;=-._~"

REACHABLE = "reachable"
AUTHENTICATION_REQUIRED = "authentication_required"
UNEXPECTED = "unexpected"
UNREACHABLE = "unreachable"
NOT_PROBED = "not_probed"


# ---------------------------------------------------------------------------- the link


def link(endpoint: str, state: str) -> dict:
    """``EndpointLink`` in field order."""
    return {"endpoint": endpoint, "state": state, "owns_process": False}


def connect_endpoint(raw: str) -> dict:
    """A local or remote base URL; ``JobError(ENDPOINT_URL_ERROR, 400)`` when it is not one."""
    return link(validate_openai_compatible_endpoint(raw), CONNECTED)


def disconnect_endpoint(endpoint: str) -> dict:
    """Keep the draft address and mark the role disconnected."""
    return link(trim(endpoint), DISCONNECTED)


def attached_endpoint(endpoint: str | None, state: str) -> str | None:
    """Where a role with ``endpoint`` sends its calls: the trimmed address, or None without
    one. A disconnected or invalid address raises ``JobError`` (400) before any spawn."""
    if endpoint is None or not trim(endpoint):
        return None
    endpoint = trim(endpoint)
    if state == DISCONNECTED:
        raise JobError(DISCONNECTED_ENDPOINT)
    try:
        validate_openai_compatible_endpoint(endpoint)
    except JobError:
        raise JobError(ENDPOINT_URL_ERROR) from None
    return endpoint


def install() -> object:
    """Wire ``attached_endpoint`` into the LLM client; returns the seam it replaced."""
    from src.agents.llm import llm

    return llm.set_attached_endpoint(attached_endpoint)


lifecycle.on_start(install)


# ---------------------------------------------------------------------------- health


def health(kind: str, status: int | None, message: str) -> dict:
    """``EndpointHealth`` in field order."""
    return {"kind": kind, "status": status, "message": message}


def not_probed(message: str) -> dict:
    return health(NOT_PROBED, None, message)


def unreachable(detail: str) -> dict:
    return health(UNREACHABLE, None, f"Unreachable. {detail}.")


def classify_status(status: int) -> dict:
    if 200 <= status < 300:
        return health(REACHABLE, status, "Reachable.")
    if status in (401, 403):
        return health(AUTHENTICATION_REQUIRED, status, "Reachable. Authentication required.")
    return health(UNEXPECTED, status, f"Reachable, but the server returned HTTP {status}.")


def classify_transport_detail(timed_out: bool, chain: str) -> dict:
    """A static phrase for a transport failure; ``chain`` is searched, never copied."""
    if timed_out:
        return unreachable("timed out")
    lower = chain.lower()
    if "connection refused" in lower or "actively refused" in lower:
        return unreachable("connection refused")
    if any(word in lower for word in ("dns", "lookup address", "name or service not known", "no such host",
                                      "nodename nor servname")):
        return unreachable("DNS lookup failed")
    return unreachable("could not reach the endpoint")


REDIRECT_HEALTH = health(UNEXPECTED, None, "Reachable, but the server returned an HTTP redirect.")


def models_url(base: str) -> str | None:
    """``{base}/models`` without query, fragment or user info; None when ``base`` is no URL."""
    try:
        parts = urlsplit(trim(base))
        host = parts.hostname
        port = parts.port
    except ValueError:
        return None
    if not parts.scheme or host is None:
        return None
    host = _ascii_host(host)
    if host is None:
        return None
    scheme = parts.scheme.lower()
    shown = f"[{host}]" if ":" in host else host
    if port is not None and not (scheme == "http" and port == 80 or scheme == "https" and port == 443):
        shown += f":{port}"
    path = quote(parts.path, safe=_PATH_SAFE).rstrip("/")
    return f"{scheme}://{shown}{path}/models"


class _Timeout(Exception):
    pass


def _hop_key(parts) -> tuple[str, str | None, int | None]:
    """``(scheme, host_str, port_or_known_default)``, what reqwest compares across a redirect."""
    scheme = parts.scheme.lower()
    port = parts.port
    if port is None:
        port = {"http": 80, "https": 443}.get(scheme)
    return scheme, parts.hostname, port


# url 2.5.9 parser.rs encode sets (CONTROLS is 0x00-0x1F and 0x7F; non-ASCII is always encoded).
_PATH_ENCODE = frozenset(' "#<>?^`{}')
_SPECIAL_QUERY_ENCODE = frozenset(' "#<>\'')
_USERINFO_ENCODE = _PATH_ENCODE | frozenset("/:;=@[\\]|")
# idna's AsciiDenyList::URL, plus C0 controls, space and DEL: a host holding one does not parse.
_HOST_DENIED = frozenset("%#/:<>?@[\\]^|")
_URI_MAX_LEN = 65534  # http 1.5.0 uri::path MAX_LEN: a longer path and query is InvalidUri
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443, "ftp": 21}
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
_C0_OR_SPACE = "".join(chr(code) for code in range(0x21))
_TAB_OR_NEWLINE = {ord("\t"): None, ord("\n"): None, ord("\r"): None}


def _encode(text: str, unsafe: frozenset[str]) -> str:
    """``utf8_percent_encode``: keep printable ASCII outside ``unsafe``; escape the rest."""
    out = []
    for ch in text:
        if 0x20 < ord(ch) < 0x7F and ch not in unsafe:
            out.append(ch)
        else:
            out.extend(f"%{byte:02X}" for byte in ch.encode("utf-8"))
    return "".join(out)


def _ascii_host(host: str) -> str | None:
    """A host as ``Url`` serialises it: percent-decoded, lowercased, IDNA for non-ASCII; None
    when ``Host::parse`` would refuse it. An IPv6 literal (from inside brackets) is kept."""
    if ":" in host:
        return host
    try:
        host = unquote(host, errors="strict")
        if not host.isascii():
            host = host.encode("idna").decode("ascii")
    except (UnicodeError, ValueError):
        return None
    host = host.lower()
    if not host or any(c in _HOST_DENIED or ord(c) <= 0x20 or ord(c) == 0x7F for c in host):
        return None
    return host


def _is_dot(segment: str) -> bool:
    return segment.lower() in (".", "%2e")


def _is_dot_dot(segment: str) -> bool:
    return segment.lower() in ("..", ".%2e", "%2e.", "%2e%2e")


def _remove_dot_segments(path: str) -> str:
    """WHATWG path state for a special URL: ``.`` and ``..`` segments (``%2e`` counts as a dot)."""
    out: list[str] = []
    segments = path.split("/")[1:] if path.startswith("/") else path.split("/")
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
    return "/" + "/".join(out)


def _location_text(raw: str) -> str | None:
    """``str::from_utf8`` of the header bytes (http.client decoded them as Latin-1)."""
    try:
        return raw.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return None


def _preprocess(location: str) -> str:
    """WHATWG's basic URL parser start: trim C0 controls and spaces, drop tabs and newlines,
    and read ``\\`` as ``/`` before the query when the reference is http(s) or relative."""
    location = location.strip(_C0_OR_SPACE).translate(_TAB_OR_NEWLINE)
    scheme = _SCHEME.match(location)
    if scheme is None or scheme.group(0)[:-1].lower() in _HOST_REQUIRED:
        cut = min((i for i in (location.find("?"), location.find("#")) if i >= 0), default=len(location))
        location = location[:cut].replace("\\", "/") + location[cut:]
    return location


def _serialise(following: str, location: str) -> str | None:
    """An http(s) URL as ``Url`` serialises it, without the fragment ``http::Uri`` drops. An
    empty query (``?``) is kept, as ``Url`` keeps it (urljoin drops it on Python 3.12)."""
    parts = urlsplit(following)
    scheme = parts.scheme.lower()
    host = _ascii_host(parts.hostname or "")
    if host is None:
        return None
    shown = f"[{host}]" if ":" in host else host
    port = parts.port
    if port is not None and port != _DEFAULT_PORTS.get(scheme):
        shown += f":{port}"
    userinfo = ""
    if parts.username is not None or parts.password is not None:
        userinfo = _encode(parts.username or "", _USERINFO_ENCODE)
        if parts.password:
            userinfo += ":" + _encode(parts.password, _USERINFO_ENCODE)
        userinfo += "@"
    path = _encode(_remove_dot_segments(parts.path or "/"), _PATH_ENCODE)
    has_query = "?" in following.split("#", 1)[0] or "?" in location.split("#", 1)[0]
    query = "?" + _encode(parts.query, _SPECIAL_QUERY_ENCODE) if has_query else ""
    if len(path) + len(query) > _URI_MAX_LEN:
        return None
    return f"{scheme}://{userinfo}{shown}{path}{query}"


def _resolve(base: str, location: str) -> str | None:
    """tower-http ``resolve_uri``: ``location`` against ``base``, or None when the header is not
    UTF-8 or ``Url::join`` would fail (a bad port, an http(s)/ws/ftp URL without a host, a
    host that does not parse). An http(s) answer is serialised as ``Url`` does."""
    text = _location_text(location)
    if text is None:
        return None
    location = _preprocess(text)
    try:
        written = urlsplit(location)
        following = urljoin(base, location)
        parts = urlsplit(following)
        parts.port  # a bad port raises here
    except ValueError:
        return None
    # urljoin reads "http://" or "//" as "keep the base host"; Url::join refuses the empty host.
    authority = _AUTHORITY.match(location) is not None
    if authority and not written.hostname and (written.scheme or urlsplit(base).scheme).lower() in _HOST_REQUIRED:
        return None
    if parts.scheme.lower() in _HOST_REQUIRED and not parts.hostname:
        return None
    if parts.scheme.lower() in ("http", "https"):
        return _serialise(following, location)
    return following


def _get_status(url: str, bearer: str | None, deadline: float) -> int:
    """GET ``url``, following up to two redirects. reqwest's ``remove_sensitive_headers``: a hop
    to another scheme, host or port drops the bearer, and it stays dropped."""
    previous = None
    for hop in range(MAX_REDIRECTS + 1):
        parts = urlsplit(url)
        key = _hop_key(parts)
        if previous is not None and key != previous:
            bearer = None
        previous = key
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _Timeout()
        kind = http.client.HTTPSConnection if parts.scheme.lower() == "https" else http.client.HTTPConnection
        connection = kind(parts.hostname, parts.port, timeout=remaining)
        headers = {}
        if bearer is not None:
            headers["Authorization"] = f"Bearer {bearer}"
        target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        try:
            connection.request("GET", target, headers=headers)
            response = connection.getresponse()
            status = response.status
            location = response.getheader("Location")
        finally:
            connection.close()
        if status not in _REDIRECTS or location is None:
            return status
        following = _resolve(url, location)
        if following is None:
            return status  # tower-http hands back a redirect whose Location it cannot resolve
        if hop == MAX_REDIRECTS:
            raise _Redirect()  # Policy::limited(2): TooManyRedirects, a redirect error
        if urlsplit(following).scheme.lower() not in ("http", "https"):
            raise _BadScheme(following)
        url = following
    raise _Redirect()


class _Redirect(Exception):
    pass


class _BadScheme(Exception):
    """reqwest ``error::url_bad_scheme``: a ``Kind::Builder`` error, so not ``is_redirect()``."""

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.url = url


def check_endpoint_health(endpoint: str, state: str, timeout: float = HEALTH_TIMEOUT) -> dict:
    """Probe a connected endpoint. A disconnected, blank or non-http(s) address is answered
    without opening a socket."""
    if state == DISCONNECTED:
        return not_probed("Disconnected. Reachability was not checked.")
    try:
        endpoint = validate_openai_compatible_endpoint(endpoint)
    except JobError:
        return not_probed(ENDPOINT_URL_ERROR)
    url = models_url(endpoint)
    if url is None:
        return not_probed(ENDPOINT_URL_ERROR)
    key = http_api_key(False, endpoint)
    exposed = key.expose() if key is not None else None
    bearer = trim(exposed) if exposed is not None and trim(exposed) else None
    try:
        return classify_status(_get_status(url, bearer, time.monotonic() + timeout))
    except _Redirect:
        return REDIRECT_HEALTH
    except _BadScheme as err:
        # reqwest's chain: "builder error for url (<next>)" then "URL scheme is not allowed".
        return classify_transport_detail(False, f"builder error for url ({err.url}) URL scheme is not allowed")
    except (_Timeout, TimeoutError):
        return classify_transport_detail(True, "")
    except socket.gaierror as err:
        return classify_transport_detail(False, f"dns error: {err}")
    except ConnectionRefusedError:
        return classify_transport_detail(False, "connection refused")
    except (OSError, http.client.HTTPException) as err:
        return classify_transport_detail(False, str(err))
    except (UnicodeError, ValueError):
        # An address the client cannot put on the wire (InvalidURL is an HTTPException above).
        return classify_transport_detail(False, "")
