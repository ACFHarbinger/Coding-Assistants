"""One HTTP request for the LLM clients, standard library only (not a Rust module).

``Exchange`` sends one request on its own connection and reads the reply, with what reqwest
gave the Rust code:

* **A total deadline.** ``timeout`` covers name lookup, connect, send, headers and the whole
  body, as ``reqwest::ClientBuilder::timeout`` does. The connect is non-blocking and polled, and
  a watcher thread shuts the socket down when the deadline passes, so a hung or blackholed host
  cannot hold the caller past it.
* **A cancel flag.** A token that is set before the call opens no socket; one set while the
  call is in flight (name lookup, connect, TLS handshake, or waiting for the reply) stops it within
  a poll and closes the socket (Rust drops the request future, which closes it).
* **reqwest's error text.** ``WireError`` displays as reqwest's ``Error`` does:
  ``error sending request for url (<url>)`` before a reply arrives, ``error decoding response
  body for url (<url>)`` while ``read`` takes the whole body (reqwest 0.13 ``do_bytes`` adds the
  URL), and ``error decoding response body`` with no URL while ``chunks`` streams it
  (``bytes_stream`` adds none).

A token is anything with ``is_set()`` (``threading.Event``) or a callable that returns a bool;
``None`` is never cancelled. ``SseReader`` splits a ``text/event-stream`` body into events as
``eventsource-stream`` 0.2.3 does. ``response_text`` decodes a body as reqwest's
``Response::text`` does (BOM sniffing, then the ``Content-Type`` charset, lossy).

Not like reqwest: a redirect is not followed (the 3xx is the reply) and ``HTTP(S)_PROXY`` is
not used.
"""

from __future__ import annotations

import errno
import http.client
import ipaddress
import os
import re
import selectors
import socket
import ssl
import threading
import time
import urllib.parse
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

POLL = 0.02  # seconds between the watcher's looks at the token and the clock
READ_CHUNK = 8192


def is_cancelled(token: object) -> bool:
    """True when ``token`` is set (``threading.Event``, a callable, or ``None`` for never)."""
    if token is None:
        return False
    is_set = getattr(token, "is_set", None)
    if callable(is_set):
        return bool(is_set())
    if callable(token):
        return bool(token())
    raise TypeError("a cancel token needs is_set() or must be callable")


def sleep_unless_cancelled(seconds: float, token: object) -> bool:
    """Sleep ``seconds``; return False early when the token is set."""
    deadline = time.monotonic() + max(0.0, seconds)
    while True:
        if is_cancelled(token):
            return False
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return True
        time.sleep(min(POLL, remaining))


class WireError(Exception):
    """A request that got no usable reply. ``kind``: ``builder``, ``request`` (no status yet) or
    ``body`` (reading the reply). ``connect`` and ``timeout`` are reqwest's ``is_connect`` and
    ``is_timeout``; ``cancelled`` means the token stopped it. ``with_url`` is False for a body
    error met while streaming, which reqwest displays without the URL."""

    def __init__(self, kind: str, url: str, *, connect: bool = False, timeout: bool = False,
                 cancelled: bool = False, with_url: bool = True) -> None:
        # No cause text is kept: an http.client error can quote a header value (the key).
        self.kind = kind
        self.url = url
        self.connect = connect
        self.timeout = timeout
        self.cancelled = cancelled
        self.with_url = with_url
        super().__init__(self.display())

    def display(self) -> str:
        """reqwest's ``Display`` for this error."""
        if self.kind == "body":
            text = "error decoding response body"
            return f"{text} for url ({self.url})" if self.with_url else text
        if self.kind == "builder":
            return f"builder error for url ({self.url})" if self.url else "builder error"
        return f"error sending request for url ({self.url})"

    def __str__(self) -> str:
        return self.display()


@dataclass(frozen=True)
class Target:
    scheme: str
    host: str
    port: int | None
    path: str


def parse_target(url: str) -> Target:
    """Split an ``http``/``https`` URL; anything else is a builder error."""
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        raise WireError("builder", url) from None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise WireError("builder", url)
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return Target(parts.scheme, parts.hostname, port, path)


class _Handshake:
    """The ``ssl.SSLContext`` given to ``HTTPSConnection``: it wraps the socket without the
    handshake, makes the TLS socket the one the watcher shuts down, then shakes hands, so the
    token and the deadline also stop a server that never answers the ClientHello."""

    def __init__(self, exchange: Exchange, context: ssl.SSLContext) -> None:
        self._exchange = exchange
        self._context = context

    def __getattr__(self, name: str) -> object:
        # Python 3.11's HTTPSConnection reads ``verify_mode`` and ``check_hostname`` off the
        # context it is given; those come from the real one.
        return getattr(self._context, name)

    def wrap_socket(self, sock: socket.socket, server_hostname: str | None = None) -> ssl.SSLSocket:
        tls = self._context.wrap_socket(sock, server_hostname=server_hostname,
                                        do_handshake_on_connect=False)
        self._exchange._sock = tls
        try:
            self._exchange._check_stop()
            tls.do_handshake()
        except BaseException:
            tls.close()
            raise
        return tls


class Exchange:
    """One request and its reply. Use as a context manager; ``close`` is idempotent."""

    def __init__(self, url: str, method: str, headers: Mapping[str, str], body: bytes | None,
                 timeout: float, token: object = None) -> None:
        self.url = url
        self._target = parse_target(url)
        self._deadline = time.monotonic() + max(0.0, timeout)
        self._token = token
        self._reason: str | None = None  # "cancelled" or "timeout", set by the watcher
        self._done = threading.Event()
        self._conn: http.client.HTTPConnection | None = None
        # Kept apart from the connection: http.client drops ``conn.sock`` once a close-delimited
        # reply starts, while the reply still reads from this socket.
        self._sock: socket.socket | None = None
        self._response: http.client.HTTPResponse | None = None
        if is_cancelled(token):
            raise WireError("request", url, cancelled=True)
        self._watcher = threading.Thread(target=self._watch, name="llm-http-watch", daemon=True)
        self._watcher.start()
        try:
            self._send(method, dict(headers), body, timeout)
        except BaseException:
            self.close()
            raise

    # ------------------------------------------------------------------ lifecycle

    def __enter__(self) -> Exchange:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._done.set()
        if self._response is not None:
            try:
                self._response.close()
            except OSError:
                pass
        if self._conn is not None:
            self._conn.close()

    def _watch(self) -> None:
        # Once stopped, keep shutting down whatever socket is current: a socket opened after the
        # first abort (a TLS handshake, the next address) must not outlive the stop either.
        while not self._done.wait(POLL):
            if self._reason is None:
                if is_cancelled(self._token):
                    self._reason = "cancelled"
                elif time.monotonic() >= self._deadline:
                    self._reason = "timeout"
                else:
                    continue
            self._abort()

    def _abort(self) -> None:
        sock = self._sock
        if sock is None and self._conn is not None:
            sock = self._conn.sock
        if sock is not None:
            try:
                # socket.socket's own shutdown: SSLSocket.shutdown would also drop its SSL object
                # under a handshake or read running on the caller's thread.
                socket.socket.shutdown(sock, socket.SHUT_RDWR)
            except OSError:
                pass

    def _remaining(self) -> float:
        return max(0.001, self._deadline - time.monotonic())

    def _check_stop(self) -> None:
        """Raise once the token is set or the deadline has passed (``_fail`` tells them apart)."""
        if self._reason == "cancelled" or is_cancelled(self._token):
            raise OSError(errno.ECANCELED, "cancelled")
        if self._reason == "timeout" or time.monotonic() >= self._deadline:
            raise TimeoutError("timed out")

    @staticmethod
    def _getaddrinfo(host: str, port: int) -> list:
        """``socket.getaddrinfo``; a name it cannot even encode (an empty or overlong label
        raises ``UnicodeError``) fails as a lookup does, so it is a connect error."""
        try:
            return socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
        except OSError:
            raise
        except ValueError:
            raise OSError(errno.EINVAL, "name lookup failed") from None

    def _resolve(self, host: str, port: int) -> list:
        """``getaddrinfo``; a name (not an IP literal) is looked up on a helper thread so the
        token and the deadline still apply while the resolver blocks."""
        try:
            ipaddress.ip_address(host.partition("%")[0])
        except ValueError:
            pass
        else:
            return self._getaddrinfo(host, port)
        done = threading.Event()
        box: dict[str, object] = {}

        def lookup() -> None:
            try:
                box["infos"] = self._getaddrinfo(host, port)
            except BaseException as exc:  # noqa: BLE001 - handed to the caller's thread
                box["error"] = exc
            finally:
                done.set()

        threading.Thread(target=lookup, name="llm-http-resolve", daemon=True).start()
        while not done.wait(POLL):
            self._check_stop()
        if "error" in box:
            raise box["error"]  # type: ignore[misc]
        return box["infos"]  # type: ignore[return-value]

    def _open_socket(self, address: tuple[str, int], _timeout: object = None,
                     _source: object = None) -> socket.socket:
        """``http.client``'s ``_create_connection``: like ``socket.create_connection`` but the
        connect is non-blocking and polled, so the token and the deadline stop it."""
        host, port = address
        last: OSError | None = None
        for family, socktype, proto, _canon, sockaddr in self._resolve(host, port):
            self._check_stop()
            sock = socket.socket(family, socktype, proto)
            self._sock = sock
            try:
                self._connect_one(sock, sockaddr)
            except TimeoutError:
                self._sock = None
                sock.close()
                raise
            except OSError as exc:
                self._sock = None
                sock.close()
                self._check_stop()
                last = exc
                continue
            sock.settimeout(self._remaining())
            return sock
        raise last or OSError("getaddrinfo returned no addresses")

    def _connect_one(self, sock: socket.socket, sockaddr: tuple) -> None:
        sock.setblocking(False)
        err = sock.connect_ex(sockaddr)
        if err in (errno.EINPROGRESS, errno.EALREADY, errno.EWOULDBLOCK, errno.EINTR):
            with selectors.DefaultSelector() as selector:
                selector.register(sock, selectors.EVENT_WRITE)
                while True:
                    self._check_stop()
                    if selector.select(min(POLL, self._remaining())):
                        err = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                        break
        if err:
            raise OSError(err, os.strerror(err))

    def _fail(self, kind: str, exc: BaseException | None, *, connect: bool = False,
              with_url: bool = True) -> WireError:
        if self._reason == "cancelled" or (self._reason is None and is_cancelled(self._token)):
            return WireError(kind, self.url, cancelled=True, with_url=with_url)
        timed_out = self._reason == "timeout" or isinstance(exc, (TimeoutError, socket.timeout))
        return WireError(kind, self.url, connect=connect, timeout=timed_out, with_url=with_url)

    # ------------------------------------------------------------------ request

    def _send(self, method: str, headers: dict[str, str], body: bytes | None, timeout: float) -> None:
        target = self._target
        # Always an explicit port: with none, http.client reads the last ``:`` group of an IPv6
        # host (``::1``) as one. The Host header still leaves a default port out.
        try:
            if target.scheme == "https":
                conn: http.client.HTTPConnection = http.client.HTTPSConnection(
                    target.host, target.port or http.client.HTTPS_PORT, timeout=self._remaining(),
                    context=_Handshake(self, ssl.create_default_context()))  # type: ignore[arg-type]
            else:
                conn = http.client.HTTPConnection(
                    target.host, target.port or http.client.HTTP_PORT, timeout=self._remaining())
        except (ValueError, http.client.HTTPException):
            raise WireError("builder", self.url) from None
        conn._create_connection = self._open_socket  # type: ignore[attr-defined]
        self._conn = conn
        try:
            conn.connect()
        except (OSError, http.client.HTTPException) as exc:
            raise self._fail("request", exc, connect=True) from None
        self._sock = conn.sock
        if self._reason is not None or is_cancelled(self._token):
            self._abort()
            raise self._fail("request", None)
        try:
            conn.request(method, target.path, body=body, headers=headers)
        except ValueError:  # a header value http.client refuses (a line break in a key)
            raise WireError("builder", self.url) from None
        except (OSError, http.client.HTTPException) as exc:
            raise self._fail("request", exc) from None
        try:
            self._response = conn.getresponse()
        except (OSError, http.client.HTTPException) as exc:
            raise self._fail("request", exc) from None
        if self._reason is not None:
            raise self._fail("request", None)

    # ------------------------------------------------------------------ reply

    @property
    def status(self) -> int:
        assert self._response is not None
        return self._response.status

    def header(self, name: str) -> str | None:
        assert self._response is not None
        return self._response.getheader(name)

    def read(self) -> bytes:
        """The whole body (``Response::bytes``/``text``: a failure names the URL)."""
        assert self._response is not None
        try:
            data = self._response.read()
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise self._fail("body", exc) from None
        if self._reason is not None:
            raise self._fail("body", None)
        return data

    def chunks(self) -> Iterator[bytes]:
        """The body as it arrives (``Response::bytes_stream``: a failure has no URL)."""
        assert self._response is not None
        while True:
            try:
                data = self._response.read1(READ_CHUNK)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                raise self._fail("body", exc, with_url=False) from None
            if self._reason is not None:
                raise self._fail("body", None, with_url=False)
            if not data:
                return
            yield data


# ---------------------------------------------------------------------------- body text

_UTF8_LABELS = {"unicode-1-1-utf-8", "unicode11utf8", "unicode20utf8", "utf-8", "utf8",
                "x-unicode20utf8"}
_UTF16LE_LABELS = {"csunicode", "iso-10646-ucs-2", "ucs-2", "unicode", "unicodefeff", "utf-16",
                   "utf-16le"}
_UTF16BE_LABELS = {"unicodefffe", "utf-16be"}
_WINDOWS_1252_LABELS = {"ansi_x3.4-1968", "ascii", "cp1252", "cp819", "csisolatin1", "ibm819",
                        "iso-8859-1", "iso-ir-100", "iso8859-1", "iso88591", "iso_8859-1",
                        "iso_8859-1:1987", "l1", "latin1", "us-ascii", "windows-1252", "x-cp1252"}
# WHATWG windows-1252: cp1252, with the five bytes Python leaves undefined mapped to U+0081...
_WINDOWS_1252 = {i: bytes([i]).decode("cp1252", errors="replace") for i in range(0x80, 0xA0)}
_WINDOWS_1252.update({i: chr(i) for i in (0x81, 0x8D, 0x8F, 0x90, 0x9D)})
# Other WHATWG encodings by their canonical name only, to the nearest Python codec.
_OTHER_ENCODINGS = {
    "ibm866": "cp866", "iso-8859-2": "iso8859_2", "iso-8859-3": "iso8859_3",
    "iso-8859-4": "iso8859_4", "iso-8859-5": "iso8859_5", "iso-8859-6": "iso8859_6",
    "iso-8859-7": "iso8859_7", "iso-8859-8": "iso8859_8", "iso-8859-8-i": "iso8859_8",
    "iso-8859-10": "iso8859_10", "iso-8859-13": "iso8859_13", "iso-8859-14": "iso8859_14",
    "iso-8859-15": "iso8859_15", "iso-8859-16": "iso8859_16", "koi8-r": "koi8_r",
    "koi8-u": "koi8_u", "macintosh": "mac_roman", "windows-874": "cp874",
    "windows-1250": "cp1250", "windows-1251": "cp1251", "windows-1253": "cp1253",
    "windows-1254": "cp1254", "windows-1255": "cp1255", "windows-1256": "cp1256",
    "windows-1257": "cp1257", "windows-1258": "cp1258", "x-mac-cyrillic": "mac_cyrillic",
    "gbk": "gbk", "gb18030": "gb18030", "big5": "big5hkscs", "euc-jp": "euc_jp",
    "iso-2022-jp": "iso2022_jp", "shift_jis": "cp932", "euc-kr": "cp949",
}


def _charset(content_type: str | None) -> str | None:
    """The ``charset`` parameter of a ``Content-Type`` value, as the ``mime`` crate reads it."""
    if not content_type:
        return None
    media, *params = content_type.split(";")
    if "/" not in media:
        return None
    for param in params:
        name, eq, value = param.strip().partition("=")
        if eq and name.strip().lower() == "charset":
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] == '"':
                value = value[1:-1]
            return value
    return None


def response_text(raw: bytes, content_type: str | None) -> str:
    """reqwest ``Response::text`` (the ``charset`` feature, on by default): a BOM picks the
    encoding and is dropped; else the ``Content-Type`` charset, else UTF-8; bad bytes become
    U+FFFD. All WHATWG labels of UTF-8, UTF-16 and windows-1252 are known; the other WHATWG
    encodings only by their canonical name. Any other label is UTF-8, as ``encoding_rs`` does
    for a label it does not know (so ``hex`` or ``utf-7`` from a server never picks a codec)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    label = (_charset(content_type) or "utf-8").strip(" \t\n\f\r").lower()
    if label in _UTF8_LABELS:
        return raw.decode("utf-8", errors="replace")
    if label in _UTF16LE_LABELS:
        return raw.decode("utf-16-le", errors="replace")
    if label in _UTF16BE_LABELS:
        return raw.decode("utf-16-be", errors="replace")
    if label in _WINDOWS_1252_LABELS:
        return raw.decode("latin-1").translate(_WINDOWS_1252)
    codec = _OTHER_ENCODINGS.get(label)
    if codec is not None:
        try:
            return raw.decode(codec, errors="replace")
        except (LookupError, ValueError):
            pass
    return raw.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------- SSE


@dataclass
class SseEvent:
    event: str = "message"
    data: str = ""
    id: str = ""


class SseUtf8Error(Exception):
    """The stream was not UTF-8 (``EventStreamError::Utf8``); the text is ``FromUtf8Error``'s."""


def utf8_error_text(exc: UnicodeDecodeError) -> str:
    """Rust's ``Utf8Error`` display for Python's decode error on the same bytes."""
    if exc.reason == "unexpected end of data":
        return f"incomplete utf-8 byte sequence from index {exc.start}"
    return f"invalid utf-8 sequence of {exc.end - exc.start} bytes from index {exc.start}"


_LINE_END = re.compile(r"[\r\n]")


class SseReader:
    """``eventsource_stream::EventStream``: feed bytes, take complete events, then ``finish``.

    Bytes are decoded per read as ``Utf8Stream`` does: the valid UTF-8 prefix goes on, the rest
    waits for more bytes. A bad byte therefore holds back everything after it, and only
    ``finish`` (the end of the body) reports it, so the events before it are still delivered.
    A leading BOM is dropped from the first non-empty text. Lines end in CRLF, CR or LF;
    ``field: value`` lines (one space after the colon dropped), ``:comment`` lines, and a blank
    line that dispatches the event when its data is non-empty. An event with no closing blank
    line is never dispatched.
    """

    def __init__(self) -> None:
        self._pending = b""  # bytes not yet valid UTF-8
        self._text = ""
        self._started = False
        self._event = SseEvent(data="", event="")

    def feed(self, data: bytes) -> list[SseEvent]:
        self._pending += data
        try:
            text = self._pending.decode("utf-8")
            self._pending = b""
        except UnicodeDecodeError as exc:
            text = self._pending[:exc.start].decode("utf-8")
            self._pending = self._pending[exc.start:]
        if not text:
            return []
        if not self._started:
            self._started = True
            if text.startswith("\ufeff"):
                text = text[1:]
        self._text += text
        out: list[SseEvent] = []
        while True:
            line = self._take_line()
            if line is None:
                return out
            event = self._add(line)
            if event is not None:
                out.append(event)

    def finish(self) -> None:
        """The body ended: raise ``SseUtf8Error`` when bytes that are not UTF-8 are left over."""
        if not self._pending:
            return
        rest, self._pending = self._pending, b""
        try:
            rest.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SseUtf8Error(utf8_error_text(exc)) from None

    def _take_line(self) -> str | None:
        match = _LINE_END.search(self._text)
        if match is None:
            return None
        index = match.start()
        if self._text[index] == "\r":
            if index + 1 >= len(self._text):
                return None  # a CR at the end may be the first half of CRLF
            end = index + 2 if self._text[index + 1] == "\n" else index + 1
        else:
            end = index + 1
        line, self._text = self._text[:index], self._text[end:]
        return line

    def _add(self, text: str) -> SseEvent | None:
        if text == "":
            return self._dispatch()
        if text.startswith(":"):
            return None
        name, colon, value = text.partition(":")
        if colon and value.startswith(" "):
            value = value[1:]
        if name == "event":
            self._event.event = value
        elif name == "data":
            self._event.data += value + "\n"
        elif name == "id":
            if "\x00" not in value:
                self._event.id = value
        return None

    def _dispatch(self) -> SseEvent | None:
        event, self._event = self._event, SseEvent(data="", event="", id=self._event.id)
        if not event.data:
            return None
        if event.data.endswith("\n"):
            event.data = event.data[:-1]
        if not event.event:
            event.event = "message"
        return event
