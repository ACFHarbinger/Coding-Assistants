"""HTTP server class, serve() and the serve entry point.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import socket
import threading
import time
from collections.abc import Iterable
from http.server import ThreadingHTTPServer

from src.agents import lifecycle
from src.agents import routes as contract
from src.agents.routes import Route
from src.server import routes
from src.server.accounts import accounts_initialized

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8878
BOOTSTRAP_HINT = "cd control && PYTHONPATH=. python3 -m src.main accounts bootstrap <name>"


class ControlHTTPServer(ThreadingHTTPServer):
    daemon_threads = True  # a held /ca/events poll never keeps the process alive

    def __init__(self, address, *, rows: Iterable[Route] | None = None,
                 params: dict[str, str] | None = None,
                 allowed_hosts: Iterable[str] = (), allowed_origins: Iterable[str] = ()):
        host = address[0]
        if ":" in host:
            self.address_family = socket.AF_INET6
        # Built before the bind, so a broken table never holds the port.
        self.table = (routes.table() if rows is None and params is None else
                      routes.RouteTable(contract.all_routes() if rows is None else rows,
                                        contract.all_params() if params is None else params))
        self.configured_host = host.strip("[]").lower()
        self.session_kind = "loopback" if is_loopback(host) else "network"
        self.allowed_hosts = frozenset(name.strip().lower() for name in allowed_hosts)
        self.allowed_origins = frozenset(origin.strip().lower() for origin in allowed_origins)
        self.started = time.monotonic()
        self._hooks_lock = threading.Lock()
        self._hooks_started = False
        super().__init__(address, ControlHandler)

    def start_hooks(self) -> None:
        """Run the families' start hooks (``src.agents.lifecycle``) once; the matching stop
        hooks then run when this server shuts down or closes."""
        with self._hooks_lock:
            if self._hooks_started:
                return
            self._hooks_started = True
        lifecycle.run_starts()

    def _stop_hooks(self) -> None:
        with self._hooks_lock:
            started, self._hooks_started = self._hooks_started, False
        if started:
            lifecycle.run_stops()

    def shutdown(self) -> None:
        super().shutdown()
        self._stop_hooks()

    def server_close(self) -> None:
        super().server_close()
        self._stop_hooks()


def check_start(host: str) -> None:
    """Refuse a non-loopback host while no account exists: every caller would be the overseer."""
    if not is_loopback(host) and not accounts_initialized():
        raise SystemExit(
            f"refusing to serve on {host}: no account exists yet, so every caller would act as "
            f"the overseer. Bootstrap one first: {BOOTSTRAP_HINT}")


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, **options) -> ControlHTTPServer:
    """Start a server in a daemon thread and return it (tests use port 0)."""
    check_start(host)
    server = ControlHTTPServer((host, port), **options)
    server.start_hooks()
    thread = threading.Thread(target=server.serve_forever, name="ca-control", daemon=True)
    thread.start()
    return server


def configured_host() -> str:
    """``network.control_host`` from ``settings.toml`` (plan D5); ``DEFAULT_HOST`` when unset."""
    from src.agents.settings import SettingsStore

    return SettingsStore.open().snapshot.host("control_host")


def add_serve_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default=None,
                        help="address to bind (default: network.control_host in settings.toml, "
                             "else 127.0.0.1; a non-loopback one needs an account first)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                        help="another Host name to answer to (repeatable)")


def run(args: argparse.Namespace) -> int:
    host = args.host if args.host is not None else configured_host()
    check_start(host)
    server = ControlHTTPServer((host, args.port), allowed_hosts=args.allow_host)
    server.start_hooks()
    bound_host, bound_port = server.server_address[:2]
    shown = f"[{bound_host}]" if ":" in bound_host else bound_host
    print(f"ca control http://{shown}:{bound_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("ca control stopped", flush=True)
    finally:
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve CA control.")
    add_serve_arguments(parser)
    run(parser.parse_args(argv))


# Sibling imports come last so the modules can import each other in any order.
from .handler import ControlHandler
from .security import is_loopback
