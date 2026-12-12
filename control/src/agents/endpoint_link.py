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

``Location`` resolves as tower-http's ``resolve_uri`` does (``src.agents.url_join``): its
bytes must be UTF-8, then ``Url::join`` (url 2.5.9) and ``http::Uri::try_from`` (http 1.5.0),
which refuses a URL over 65534 bytes counting the fragment it then drops. A non-ASCII host
goes through Python's IDNA 2003 nameprep rather than UTS 46, so exotic names can differ.
Nothing in a reply or an address can make the probe raise: an address that is not UTF-8 text
is "not probed", and one the client cannot use is "could not reach".
"""

from __future__ import annotations

import http.client
import socket
import time
from urllib.parse import urljoin, urlsplit

from src.agents import lifecycle, url_join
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
    """``{base}/models`` without query, fragment or user info; None when ``base`` is not an
    http(s) (or other special) URL."""
    url = url_join.parse(trim(base))
    if url is None:
        return None
    path = url.path.rstrip("/") + "/models"
    return url_join.Url(url.scheme, "", url.host, url.port, path, None, None).text()


class _Timeout(Exception):
    pass


def _hop_key(parts) -> tuple[str, str | None, int | None]:
    """``(scheme, host_str, port_or_known_default)``, what reqwest compares across a redirect."""
    scheme = parts.scheme.lower()
    port = parts.port
    if port is None:
        port = {"http": 80, "https": 443}.get(scheme)
    return scheme, parts.hostname, port


def _location_text(raw: str) -> str | None:
    """``str::from_utf8`` of the header bytes (http.client decoded them as Latin-1)."""
    try:
        return raw.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return None


def _resolve(base: str, location: str) -> str | None:
    """tower-http ``resolve_uri``: None when the header is not UTF-8, ``Url::join`` fails or
    ``http::Uri`` refuses the answer (too long, a host character it does not allow). A special
    URL comes back as ``Url`` writes it, without the fragment; another scheme is left as
    ``urljoin`` resolves it, for the scheme check."""
    text = _location_text(location)
    if text is None:
        return None
    if url_join.other_scheme(text):
        try:
            return urljoin(base, text)
        except ValueError:
            return None
    parsed = url_join.parse(base)
    joined = url_join.join(parsed, text) if parsed is not None else None
    return url_join.to_uri(joined) if joined is not None else None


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
        endpoint.encode("utf-8")  # a lone surrogate: not text a Rust &str could hold
        endpoint = validate_openai_compatible_endpoint(endpoint)
    except (JobError, UnicodeError):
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
