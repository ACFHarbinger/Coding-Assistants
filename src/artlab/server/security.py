"""Static files, host and same-origin checks for the art lab server.

Part of :mod:`src.artlab.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import math
import re
from pathlib import Path
from urllib.parse import urlparse

_STUDIO = Path(__file__).parent.with_name("studio.html")
_HOST_HEADER = re.compile(r"(127\.0\.0\.1|localhost|\[::1\])(?::(\d{1,5}))?\Z")
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_JOB_PATH = re.compile(r"^/jobs/([a-f0-9]{32})(?:/(image|edit|undo|decision|comfy))?$")
_PIPELINE_PATH = re.compile(
    r"^/jobs/pipeline(?:/([a-f0-9]{32})(/(?:cancel|heartbeat))?)?$"
)
_JSON_LIMIT = 65_536
_ANNOTATIONS_LIMIT = 1_048_576  # MAX_ITEMS=2000 fits easily inside 1 MiB
_IMAGE_LIMIT = 32 * 1024 * 1024
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _sanitize_json(value):
    """Replace non-finite floats (NaN/Inf) with None so responses are strict RFC 8259 JSON."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json(v) for v in value]
    return value


def _static(path: str) -> tuple[bytes, str] | None:
    # The retired web dashboard (dashboard/dist) used to be served here; the
    # native Qt dashboard (dashboard/) talks to this API directly, so only the bundled
    # studio page is served. (#236)
    if path in ("/", "/studio"):
        return _STUDIO.read_bytes(), "text/html; charset=utf-8"
    if path == "/benchlab" or path.startswith("/benchlab/"):  # Bench Lab web panel (static, no data)
        from src.dashboard.bench import static as bench_static
        return bench_static.static(path)
    return None


_PREVIEW_FILE = re.compile(r"/extract/preview/([a-f0-9]{32})\.(mp4|ogv)")


def _host_allowed(server, host: str) -> bool:
    """DNS-rebinding defence: a loopback server answers only to a loopback name on its own port.

    A page that rebinds its own name to 127.0.0.1 still sends that name in Host. An
    ``ssh-forwarded`` session is reached through a local port the server cannot know, so only
    the name is checked there. A server bound to a non-loopback address is not checked.
    """
    bound_host, bound_port = server.server_address[:2]
    if bound_host not in _LOOPBACK or host in getattr(server, "allowed_hosts", ()):
        return True
    match = _HOST_HEADER.fullmatch(host)
    if match is None:
        return False
    if getattr(server, "session_kind", "loopback") == "ssh-forwarded":
        return True
    return int(match.group(2) or 80) == bound_port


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
