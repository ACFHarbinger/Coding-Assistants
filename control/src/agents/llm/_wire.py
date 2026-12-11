"""One HTTP request for the LLM clients, standard library only (not a Rust module).

``Exchange`` sends one request on its own connection and reads the reply, with what reqwest
gave the Rust code:

* **A total deadline.** ``timeout`` covers connect, send, headers and the whole body, as
  ``reqwest::ClientBuilder::timeout`` does. A watcher thread shuts the socket down when it
  passes, so a hung host cannot hold the caller.
* **A cancel flag.** A token that is set before the call opens no socket; one set while the
  call is in flight shuts the socket down (Rust drops the request future, which closes it).
* **reqwest's error text.** ``WireError`` displays as reqwest's ``Error`` does:
  ``error sending request for url (<url>)`` before a reply arrives, ``error decoding response
  body`` while reading one.

A token is anything with ``is_set()`` (``threading.Event``) or a callable that returns a bool;
``None`` is never cancelled. ``SseReader`` splits a ``text/event-stream`` body into events as
``eventsource-stream`` 0.2.3 does.
"""

from __future__ import annotations

import http.client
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
    ``is_timeout``; ``cancelled`` means the token stopped it."""

    def __init__(self, kind: str, url: str, *, connect: bool = False, timeout: bool = False,
                 cancelled: bool = False) -> None:
        # No cause text is kept: an http.client error can quote a header value (the key).
        self.kind = kind
        self.url = url
        self.connect = connect
        self.timeout = timeout
        self.cancelled = cancelled
        super().__init__(self.display())

    def display(self) -> str:
        """reqwest's ``Display`` for this error."""
        if self.kind == "body":
            return "error decoding response body"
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
        while not self._done.wait(POLL):
            if is_cancelled(self._token):
                self._reason = "cancelled"
            elif time.monotonic() >= self._deadline:
                self._reason = "timeout"
            else:
                continue
            self._abort()
            return

    def _abort(self) -> None:
        sock = self._sock
        if sock is None and self._conn is not None:
            sock = self._conn.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _remaining(self) -> float:
        return max(0.001, self._deadline - time.monotonic())

    def _fail(self, kind: str, exc: BaseException | None, *, connect: bool = False) -> WireError:
        if self._reason == "cancelled" or (self._reason is None and is_cancelled(self._token)):
            return WireError(kind, self.url, cancelled=True)
        timed_out = self._reason == "timeout" or isinstance(exc, (TimeoutError, socket.timeout))
        return WireError(kind, self.url, connect=connect, timeout=timed_out)

    # ------------------------------------------------------------------ request

    def _send(self, method: str, headers: dict[str, str], body: bytes | None, timeout: float) -> None:
        target = self._target
        if target.scheme == "https":
            conn: http.client.HTTPConnection = http.client.HTTPSConnection(
                target.host, target.port, timeout=self._remaining(),
                context=ssl.create_default_context())
        else:
            conn = http.client.HTTPConnection(target.host, target.port, timeout=self._remaining())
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
        """The whole body."""
        assert self._response is not None
        try:
            data = self._response.read()
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise self._fail("body", exc) from None
        if self._reason is not None:
            raise self._fail("body", None)
        return data

    def chunks(self) -> Iterator[bytes]:
        """The body as it arrives."""
        assert self._response is not None
        while True:
            try:
                data = self._response.read1(READ_CHUNK)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                raise self._fail("body", exc) from None
            if self._reason is not None:
                raise self._fail("body", None)
            if not data:
                return
            yield data


# ---------------------------------------------------------------------------- SSE


@dataclass
class SseEvent:
    event: str = "message"
    data: str = ""
    id: str = ""


class SseUtf8Error(Exception):
    """The stream was not UTF-8 (``EventStreamError::Utf8``)."""


class SseReader:
    """``eventsource_stream::EventStream``: feed bytes, take complete events.

    Lines end in CRLF, CR or LF. ``field: value`` lines (one space after the colon dropped),
    ``:comment`` lines, and a blank line that dispatches the event when its data is non-empty.
    A leading BOM is dropped. An event with no closing blank line is never dispatched.
    """

    def __init__(self) -> None:
        self._raw = b""
        self._started = False
        self._event = SseEvent(data="", event="")
        self._last_id = ""

    def feed(self, data: bytes) -> list[SseEvent]:
        self._raw += data
        out: list[SseEvent] = []
        while True:
            line, rest = self._take_line(self._raw)
            if line is None:
                return out
            self._raw = rest
            try:
                text = line.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise SseUtf8Error(str(exc)) from None
            if not self._started:
                self._started = True
                if text.startswith("﻿"):
                    text = text[1:]
            event = self._add(text)
            if event is not None:
                out.append(event)

    @staticmethod
    def _take_line(raw: bytes) -> tuple[bytes | None, bytes]:
        for index, byte in enumerate(raw):
            if byte == 0x0A:
                return raw[:index], raw[index + 1:]
            if byte == 0x0D:
                if index + 1 >= len(raw):
                    return None, raw  # a CR at the end may be the first half of CRLF
                end = index + 2 if raw[index + 1] == 0x0A else index + 1
                return raw[:index], raw[end:]
        return None, raw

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
