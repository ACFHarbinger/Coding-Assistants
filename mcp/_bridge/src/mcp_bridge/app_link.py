"""The client half of the app-side transport (Rust ``mcp_core::app_link``).

The application's plugin (``plugins/<tool>/``) opens a localhost line-JSON
TCP server; the bridge connects once per ``tools/call``::

    bridge --connect-- {"args":{...},"op":<tool>}\\n -->  plugin
    bridge <---------- {"ok":bool,"result"|"error":...}\\n
"""

from __future__ import annotations

import socket
from typing import Any, Protocol

from . import serde_text

CONNECT_TIMEOUT = 3.0
IO_TIMEOUT = 30.0
# Linux reports a timed-out SO_RCVTIMEO/SO_SNDTIMEO as EAGAIN.
_EAGAIN_TEXT = "Resource temporarily unavailable (os error 11)"


class LinkError(Exception):
    """A human-readable link failure, surfaced as a tool error."""


class AppLink(Protocol):
    def request(self, op: str, args: Any) -> Any:
        """Return the plugin's ``result`` payload or raise ``LinkError``."""


def parse_response(line: str) -> Any:
    """Interpret one ``{"ok": bool, ...}`` response line."""
    line = serde_text.trim(line)
    if not line:
        raise LinkError("empty response from the plugin")
    try:
        value = serde_text.loads(line)
    except ValueError as exc:
        raise LinkError(f"plugin sent invalid JSON: {exc}") from None
    ok = serde_text.get(value, "ok")
    if ok is True:
        return value.get("result")
    if ok is False:
        error = serde_text.as_str(value.get("error"))
        raise LinkError(error if error is not None else "unspecified plugin error")
    raise LinkError("plugin response missing the `ok` field")


def result_to_text(value: Any) -> str:
    """Strings pass through; everything else is pretty JSON."""
    if isinstance(value, str):
        return value
    return serde_text.dumps_pretty(value)


def _timeout_text(exc: BaseException) -> str:
    if isinstance(exc, TimeoutError) and not getattr(exc, "errno", None):
        return _EAGAIN_TEXT
    return serde_text.io_error(exc)


class TcpAppLink:
    """A fresh TCP connection to ``127.0.0.1:<port>`` per call."""

    def __init__(self, port: int, app_label: str) -> None:
        self.port = port
        self.app_label = app_label

    def request(self, op: str, args: Any) -> Any:
        addr = f"127.0.0.1:{self.port}"
        try:
            sock = socket.create_connection(("127.0.0.1", self.port), timeout=CONNECT_TIMEOUT)
        except OSError as exc:
            reason = (
                "connection timed out"
                if isinstance(exc, TimeoutError) and not exc.errno
                else serde_text.io_error(exc)
            )
            raise LinkError(
                f"could not reach the {self.app_label} plugin on {addr}: {reason}. "
                f"Is {self.app_label} running with the Coding-Assistants plugin enabled?"
            ) from None
        with sock:
            sock.settimeout(IO_TIMEOUT)
            payload = serde_text.dumps({"op": op, "args": args}) + "\n"
            try:
                sock.sendall(payload.encode("utf-8"))
            except OSError as exc:
                raise LinkError(f"write to plugin failed: {_timeout_text(exc)}") from None
            return parse_response(self._read_line(sock))

    @staticmethod
    def _read_line(sock: socket.socket) -> str:
        """``BufRead::read_line``: up to and including ``\\n``, or EOF."""
        chunks: list[bytes] = []
        while True:
            try:
                chunk = sock.recv(65536)
            except OSError as exc:
                raise LinkError(f"read from plugin failed: {_timeout_text(exc)}") from None
            if not chunk:
                break
            newline = chunk.find(b"\n")
            if newline >= 0:
                chunks.append(chunk[: newline + 1])
                break
            chunks.append(chunk)
        try:
            return b"".join(chunks).decode("utf-8")
        except UnicodeDecodeError:
            raise LinkError(
                "read from plugin failed: stream did not contain valid UTF-8"
            ) from None
