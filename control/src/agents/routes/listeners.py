"""Listeners family: port 5555 for the Android app, the A2A wire, and the server's LAN address.

| Tauri command | Route |
| --- | --- |
| (none: what runs now) | ``GET /ca/listeners`` |
| ``start_tcp_server()`` | ``POST /ca/listeners/tcp/start`` ``{bind?}`` |
| ``stop_tcp_server()`` | ``POST /ca/listeners/tcp/stop`` |
| ``start_a2a_server(bind?, port?)`` | ``POST /ca/listeners/a2a/start`` ``{bind?, port?}`` |
| ``stop_a2a_server()`` | ``POST /ca/listeners/a2a/stop`` |
| ``get_server_ip()`` | ``GET /ca/listeners/ip`` |

Start and stop are OVERSEER: they open or close a port. The two reads are ANY. Port 5555
binds ``0.0.0.0`` unless ``bind`` names an address; the A2A listener binds ``bind``, else
``network.a2a_host`` from ``settings.toml`` (``127.0.0.1`` unless set through
``PATCH /ca/settings``), and refuses (409) while ``orchestration.a2a_enabled`` is off.
"""

from __future__ import annotations

from src.agents import listeners
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.shared.errors import JobError
from src.shared.request import Request


def _port(data: dict) -> int | None:
    value = data.get("port")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 65535:
        raise JobError("port must be an integer from 0 to 65535 or null")
    return value


def listeners_status(_request: Request) -> dict:
    return listeners.status()


def start_tcp_server(request: Request) -> str:
    return listeners.start_tcp_server(b.opt_text(b.body(request), "bind"))


def stop_tcp_server(_request: Request) -> None:
    listeners.stop_tcp_server()


def start_a2a_server(request: Request) -> str:
    data = b.body(request)
    return listeners.start_a2a_server(b.opt_text(data, "bind"), _port(data))


def stop_a2a_server(_request: Request) -> None:
    listeners.stop_a2a_server()


def get_server_ip(_request: Request) -> str:
    return listeners.get_server_ip()


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/listeners", ANY, listeners_status),
    Route("POST", "/ca/listeners/tcp/start", OVERSEER, start_tcp_server),
    Route("POST", "/ca/listeners/tcp/stop", OVERSEER, stop_tcp_server),
    Route("POST", "/ca/listeners/a2a/start", OVERSEER, start_a2a_server),
    Route("POST", "/ca/listeners/a2a/stop", OVERSEER, stop_a2a_server),
    Route("GET", "/ca/listeners/ip", ANY, get_server_ip),
)
