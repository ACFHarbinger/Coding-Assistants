"""HTTP server class, serve() and the serve entry point.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
<<<<<<< CA
import socket
=======
import ipaddress
import socket
import sys
>>>>>>> RP
import threading
import time
from collections.abc import Iterable
from http.server import ThreadingHTTPServer

<<<<<<< CA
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
=======
from src.config import allowed as config_allowed
from src.supervise.catalog_bridge import CatalogBridge
from src.supervise.supervisor import Supervisor


def bind_host(host: str) -> str:
    """``host`` as the socket layer takes it: spaces and URL brackets dropped (``[::1]`` -> ``::1``)."""
    host = host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    return host


def is_loopback(host: str) -> bool:
    """127.0.0.1, localhost or ::1 (brackets and case ignored)."""
    return bind_host(host).lower() in _LOOPBACK


def client_url_host(host: str) -> str:
    """The host a client on this machine dials for a server bound to ``host``, URL-ready.

    The wildcard binds (0.0.0.0, :: in any spelling) are dialled on loopback; IPv6 gets brackets."""
    host = bind_host(host)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and address.is_unspecified:
        host = "127.0.0.1" if address.version == 4 else "::1"
    return f"[{host}]" if ":" in host else host


def worker_control_url(host: str, port: int) -> str:
    """ROGUE_PLAY_CONTROL_URL for job workers of a server bound to ``host``.

    A wildcard bind (0.0.0.0, ::) also listens on loopback, so workers get http://127.0.0.1:<port>
    (or [::1]) and their per-job bearer token never crosses the LAN. Only a bind to one specific
    address hands out that address."""
    return f"http://{client_url_host(host)}:{port}"


SESSION_KINDS = ("loopback", "ssh-forwarded", "network")


def session_kind_for(host: str, declared: str | None = None) -> str:
    """The ``session.kind`` that /health and /overview report for a bind to ``host``.

    A non-loopback bind is a ``network`` session whatever was declared, and a declared
    ``loopback`` there is refused (ValueError), as is ``network`` on a loopback bind. Undeclared,
    a loopback bind is ``loopback``."""
    if declared is not None and declared not in SESSION_KINDS:
        raise ValueError(f"invalid session kind {declared!r}")
    if is_loopback(host):
        if declared == "network":
            raise ValueError(f"--session-kind network needs a non-loopback --host; {host} is loopback.")
        return declared or "loopback"
    if declared == "loopback":
        raise ValueError(f"--session-kind loopback does not match --host {host}: other machines can "
                         "reach this server. Leave --session-kind out (the session is then 'network') "
                         "or bind 127.0.0.1.")
    return "network"


def bind_warnings(host: str, *, accounts_ready: bool) -> list[str]:
    """Startup warning lines for a non-loopback bind; empty on loopback.

    Loopback (127.0.0.1) is the default. Another host is allowed when the overseer
    chooses it, but the server is then reachable from other machines over plain HTTP."""
    if is_loopback(host):
        return []
    lines = [(f"WARNING: art dashboard bound to {host}, not loopback: other machines can reach it "
              "and bearer tokens travel over plain HTTP (no TLS). Requests must name a loopback host, "
              "the bound LAN address or an allowed_hosts entry (control/config/default.yaml) in Host.")]
    if not accounts_ready:
        lines.append("WARNING: no accounts store yet, so every caller acts as the local overseer. "
                     "Bootstrap an overseer (python3 -m controllers accounts <name>) first.")
    return lines


class DashboardHTTPServer(ThreadingHTTPServer):
    def __init__(self, address, *, supervisor=None, cpu_job_cap=2, catalog_bridge=None):
        address = (bind_host(address[0]), *address[1:])
        if ":" in address[0]:
            self.address_family = socket.AF_INET6
        super().__init__(address, ArtLabHandler)
        # Truthful by default when built directly; serve() and main() apply the declared kind.
        self.session_kind = session_kind_for(address[0])
        self.ssh_forwarded = False
        try:
            self.allowed_origins = config_allowed("allowed_origins")
            self.allowed_hosts = config_allowed("allowed_hosts")
            self.supervisor = supervisor or Supervisor(cpu_job_cap=cpu_job_cap)
            host, port = self.server_address[:2]
            self.supervisor.control_url = worker_control_url(host, port)
            self.catalog_bridge = catalog_bridge or CatalogBridge(database=self.supervisor.store.path)
            self.supervisor.start()
        except BaseException:
            super().server_close()
            raise
>>>>>>> RP

    def server_close(self) -> None:
        super().server_close()
        self._stop_hooks()


def check_start(host: str) -> None:
    """Refuse a non-loopback host while no account exists: every caller would be the overseer."""
    if not is_loopback(host) and not accounts_initialized():
        raise SystemExit(
            f"refusing to serve on {host}: no account exists yet, so every caller would act as "
            f"the overseer. Bootstrap one first: {BOOTSTRAP_HINT}")


<<<<<<< CA
def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, **options) -> ControlHTTPServer:
    """Start a server in a daemon thread and return it (tests use port 0)."""
    check_start(host)
    server = ControlHTTPServer((host, port), **options)
    server.start_hooks()
    thread = threading.Thread(target=server.serve_forever, name="ca-control", daemon=True)
=======
def serve(host: str = "127.0.0.1", port: int = 8877, *,
          session_kind: str | None = None, supervisor=None, cpu_job_cap: int = 2,
          catalog_bridge=None) -> ThreadingHTTPServer:
    kind = session_kind_for(host, session_kind)  # refuses a contradicting kind before binding
    _print_bind_warnings(host)
    server = DashboardHTTPServer((host, port), supervisor=supervisor, cpu_job_cap=cpu_job_cap,
                            catalog_bridge=catalog_bridge)
    server.session_kind = kind
    server.ssh_forwarded = session_kind == "ssh-forwarded"
    thread = threading.Thread(target=server.serve_forever, name="artlab", daemon=True)
>>>>>>> RP
    thread.start()
    return server


<<<<<<< CA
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
=======
def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Serve the Rogue Play art dashboard (default host 127.0.0.1, loopback).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--cpu-job-cap", type=int, default=2)
    parser.add_argument("--session-kind", choices=SESSION_KINDS, default=None,
                        help="operator-declared transport, never inferred from headers. Default: "
                             "loopback, or network when --host is not loopback")
    args = parser.parse_args(argv)
    try:
        kind = session_kind_for(args.host, args.session_kind)
    except ValueError as exc:
        parser.error(str(exc))
    _print_bind_warnings(args.host)
    server = DashboardHTTPServer((args.host, args.port), cpu_job_cap=args.cpu_job_cap)
    server.session_kind = kind
    server.ssh_forwarded = args.session_kind == "ssh-forwarded"
    bound_host, bound_port = server.server_address[:2]
    shown = f"[{bound_host}]" if ":" in bound_host else bound_host
    print(f"art dashboard http://{shown}:{bound_port}/", flush=True)
>>>>>>> RP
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


def _print_bind_warnings(host: str) -> None:
    for line in bind_warnings(host, accounts_ready=accounts_initialized()):
        print(line, file=sys.stderr, flush=True)


# Sibling imports come last so the modules can import each other in any order.
<<<<<<< CA
from .handler import ControlHandler
from .security import is_loopback
=======
from .accounts import accounts_initialized
from .handler import ArtLabHandler
from .security import _LOOPBACK
>>>>>>> RP
