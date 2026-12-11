"""The one outbound HTTP call the remote clients make (ureq 3 in Rust), with ``urllib``.

``fetch`` returns ``(status, body)`` for every HTTP answer, 3xx, 4xx and 5xx included, and
raises ``TransportError`` when there is no answer. Redirects are not followed: urllib would
copy the ``Authorization: Bot <token>`` header to wherever a 3xx points (ureq follows, but
drops auth headers). Neither bot API redirects, so a 3xx is just a failed call here. Error texts follow ureq's ``Display``
(``io: Connection refused (os error 111)``, ``timeout: global``, ``host not found``) and never
hold the URL, which carries the Telegram bot token.
"""

from __future__ import annotations

import http.client
import socket
import urllib.error
import urllib.request

from src.agents.store.journal import io_error

USER_AGENT = "ureq/3.4.2"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201, PLR0913
        return None  # urllib then raises HTTPError, answered below as the 3xx status


_OPENER = urllib.request.build_opener(_NoRedirect)


class RemoteError(Exception):
    """A remote client call failed (Rust's ``Result<_, String>``); ``str()`` is the text."""


class TransportError(Exception):
    """No HTTP answer: connect, TLS, timeout or read failure."""


def _reason_text(reason: object) -> str:
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return "timeout: global"
    if isinstance(reason, socket.gaierror):
        return "host not found"
    if isinstance(reason, OSError):
        return "io: " + io_error(reason).message
    return str(reason)


def fetch(method: str, url: str, timeout: float, headers: dict[str, str] | None = None,
          body: bytes | None = None) -> tuple[int, bytes]:
    sent = {"User-Agent": USER_AGENT, **(headers or {})}
    request = urllib.request.Request(url, data=body, headers=sent, method=method)
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as err:
        try:
            data = err.read()
        except OSError:
            data = b""
        finally:
            err.close()
        return err.code, data
    except urllib.error.URLError as err:
        raise TransportError(_reason_text(err.reason)) from None
    except OSError as err:  # a read timeout or reset after the headers
        raise TransportError(_reason_text(err)) from None
    except http.client.HTTPException as err:
        raise TransportError(f"protocol: {type(err).__name__}") from None
    except ValueError:  # urllib's text would quote the URL
        raise TransportError("invalid url") from None
