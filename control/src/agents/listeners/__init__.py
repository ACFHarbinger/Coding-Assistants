"""The listeners control owns: port 5555 for the Android app, and the A2A wire
(the ``start_tcp_server`` / ``stop_tcp_server`` / ``start_a2a_server`` / ``stop_a2a_server`` /
``get_server_ip`` commands of ``src-tauri/src/lib.rs``).

At most one of each runs. Both stop when control shuts down or the process exits
(``stop_all`` is a ``src.agents.lifecycle`` stop hook). Binding follows plan D5: port 5555
binds ``0.0.0.0`` as before; the A2A listener binds ``network.a2a_host`` from
``settings.toml`` (loopback by default) unless the caller names another address.

| Module | Rust |
| --- | --- |
| ``wire`` | ``tcp_server.rs`` ``ClientRequest`` / ``ServerResponse`` serde |
| ``tcp_auth`` | ``tcp_auth.rs`` |
| ``tcp_server`` | ``tcp_server.rs`` |
| ``sockets`` | the one ``bind`` both listeners use |
"""

from __future__ import annotations

import ipaddress
import threading

from src.agents import lifecycle
from src.agents.a2a import server as a2a_server
from src.agents.listeners import tcp_server
from src.shared.errors import JobError

A2A_DISABLED = "A2A listener is disabled (orchestration.a2a_enabled)"
BIND_NOT_IP = "bind must be an IP address"

_lock = threading.Lock()
_tcp: tcp_server.TcpServer | None = None
_a2a: a2a_server.A2aServer | None = None


def bind_address() -> tuple[str, int]:
    """Where ``start_tcp_server`` binds by default. Tests replace this."""
    return tcp_server.DEFAULT_BIND, tcp_server.DEFAULT_PORT


def start_tcp_server(bind: str | None = None) -> str:
    """Bind port 5555 and serve; returns ``<local ip>:<port>``. ``bind`` (an IP address)
    narrows the default ``0.0.0.0``. A second start binds again, as Rust did (on the fixed
    port that fails while the first still runs)."""
    global _tcp
    from src.agents import endpoint_link

    host, port = bind_address()
    if bind is not None:
        _check_ip(bind)
        host = bind
    endpoint_link.install()  # tasks started from the phone honour attached endpoints
    server = tcp_server.TcpServer(host, port)
    address = server.start()
    with _lock:
        previous, _tcp = _tcp, server
    if previous is not None:
        previous.stop()
    return address


def stop_tcp_server() -> None:
    global _tcp
    with _lock:
        server, _tcp = _tcp, None
    if server is not None:
        server.stop()


def a2a_enabled() -> bool:
    from src.agents.settings import SettingsStore

    return SettingsStore.open().snapshot.orchestration.a2a_enabled


def a2a_host() -> str:
    """``network.a2a_host`` from ``settings.toml``; loopback when unset (plan D5)."""
    from src.agents.settings import SettingsStore

    return SettingsStore.open().snapshot.host("a2a_host")


def start_a2a_server(bind: str | None = None, port: int | None = None) -> str:
    """Start the A2A listener when the owner enabled it; returns its address. Idempotent.
    ``bind`` (an IP address) wins over the saved ``network.a2a_host``."""
    global _a2a
    with _lock:
        if _a2a is not None:
            return _a2a.address
        if not a2a_enabled():
            raise JobError(A2A_DISABLED, 409)
        host = a2a_host() if bind is None else _check_ip(bind)
        _a2a = a2a_server.A2aServer.start(host, a2a_server.DEFAULT_A2A_PORT if port is None else port)
        return _a2a.address


def _check_ip(text: str) -> str:
    """Rust's ``str::parse::<IpAddr>``: a plain v4 or v6 address, no zone or brackets."""
    try:
        if "%" in text:
            raise ValueError
        ipaddress.ip_address(text)
    except ValueError:
        raise JobError(BIND_NOT_IP) from None
    return text


def stop_a2a_server() -> None:
    global _a2a
    with _lock:
        server, _a2a = _a2a, None
    if server is not None:
        server.stop()


def get_server_ip() -> str:
    """The LAN address the phone should dial (a UDP connect sends nothing)."""
    try:
        return tcp_server.local_ip()
    except OSError as err:
        from src.agents.providers.values import io_error_text

        raise JobError(io_error_text(err), 500) from None


def status() -> dict:
    """What runs now, for ``GET /ca/listeners``."""
    with _lock:
        tcp, a2a = _tcp, _a2a
    return {
        "tcp": {
            "running": tcp is not None,
            "address": tcp.address if tcp is not None else None,
            "bind": f"{tcp.bound[0]}:{tcp.bound[1]}" if tcp is not None and tcp.bound else None,
            "connections": tcp.connection_count() if tcp is not None else 0,
            "running_tasks": tcp.running_tasks() if tcp is not None else [],
        },
        "a2a": {
            "running": a2a is not None,
            "address": a2a.address if a2a is not None else None,
        },
    }


def stop_all() -> None:
    stop_tcp_server()
    stop_a2a_server()


lifecycle.on_stop(stop_all)
