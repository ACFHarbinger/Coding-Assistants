"""HTTP server class, serve() and the serve entry point.

Part of :mod:`src.server` (split from one module; the package re-exports every name).

One server class (``ControlHTTPServer``, also named ``DashboardHTTPServer`` as in Rogue Play)
serves CA's ``/ca/`` routes and Rogue Play's routes. Rogue Play's pipeline ``supervisor`` and
``catalog_bridge`` are made on first use, so a server that never gets a Rogue Play pipeline
request starts neither (a CA server on a checkout without Rogue Play's ``pipeline/`` never
does). ``run`` starts them at once when this checkout is hosted by Rogue Play.
"""

from __future__ import annotations

import argparse
import ipaddress
import socket
import sys
import threading
import time
from collections.abc import Iterable
from http.server import ThreadingHTTPServer

from src.agents import lifecycle
from src.agents import routes as contract
from src.agents.routes import Route
from src.config import allowed as config_allowed
from src.server import routes
from src.server.accounts import accounts_initialized

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8878
BOOTSTRAP_HINT = "cd control && PYTHONPATH=. python3 -m src.main accounts bootstrap <name>"
SESSION_KINDS = ("loopback", "ssh-forwarded", "network")


def bind_host(host: str) -> str:
    """``host`` as the socket layer takes it: spaces and URL brackets dropped (``[::1]`` -> ``::1``)."""
    host = host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    return host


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
    lines = [(f"WARNING: control bound to {host}, not loopback: other machines can reach it "
              "and bearer tokens travel over plain HTTP (no TLS). Requests must name a loopback host, "
              "the bound LAN address or an allowed_hosts entry (control/config/default.yaml, or "
              "--allow-host) in Host.")]
    if not accounts_ready:
        lines.append("WARNING: no accounts store yet, so every caller acts as the local overseer. "
                     "Bootstrap an overseer (python3 -m src.main accounts bootstrap <name>) first.")
    return lines


class ControlHTTPServer(ThreadingHTTPServer):
    daemon_threads = True  # a held /ca/events poll never keeps the process alive

    def __init__(self, address, *, rows: Iterable[Route] | None = None,
                 params: dict[str, str] | None = None,
                 allowed_hosts: Iterable[str] = (), allowed_origins: Iterable[str] = (),
                 supervisor=None, cpu_job_cap: int = 2, catalog_bridge=None):
        address = (bind_host(address[0]), *address[1:])
        host = address[0]
        if ":" in host:
            self.address_family = socket.AF_INET6
        # Built before the bind, so a broken table never holds the port.
        self.table = (routes.table() if rows is None and params is None else
                      routes.RouteTable(contract.all_routes() if rows is None else rows,
                                        contract.all_params() if params is None else params))
        self.configured_host = host.strip("[]").lower()
        # Truthful by default when built directly; serve() and run() apply the declared kind.
        self.session_kind = session_kind_for(host)
        self.ssh_forwarded = False
        self.allowed_hosts = frozenset(
            {name.strip().lower() for name in allowed_hosts} | config_allowed("allowed_hosts"))
        self.allowed_origins = frozenset(
            {origin.strip().lower() for origin in allowed_origins} | config_allowed("allowed_origins"))
        self.started = time.monotonic()
        self._hooks_lock = threading.Lock()
        self._hooks_started = False
        self._cpu_job_cap = cpu_job_cap
        self._rp_lock = threading.RLock()
        self._supervisor = supervisor
        self._catalog_bridge = catalog_bridge
        super().__init__(address, ControlHandler)
        if supervisor is not None:  # one the caller made is started now, as Rogue Play's server did
            try:
                self._wire_supervisor(supervisor)
            except BaseException:
                super().server_close()
                raise

    # -- Rogue Play's pipeline services, made on first use --------------------------------

    def _wire_supervisor(self, supervisor) -> None:
        host, port = self.server_address[:2]
        supervisor.control_url = worker_control_url(host, port)
        supervisor.start()

    @property
    def supervisor(self):
        with self._rp_lock:
            if self._supervisor is None:
                from src.supervise.supervisor import Supervisor

                made = Supervisor(cpu_job_cap=self._cpu_job_cap)
                self._wire_supervisor(made)
                self._supervisor = made
            return self._supervisor

    @property
    def catalog_bridge(self):
        with self._rp_lock:
            if self._catalog_bridge is None:
                from src.supervise.catalog_bridge import CatalogBridge

                self._catalog_bridge = CatalogBridge(database=self.supervisor.store.path)
            return self._catalog_bridge

    def start_rp_services(self) -> None:
        """Start Rogue Play's pipeline supervisor now, when this checkout is hosted by Rogue Play."""
        if routes.host_is_rogue_play():
            self.supervisor  # noqa: B018 - the property starts it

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
        # Safe when __init__ failed before these existed (e.g. the port was already in use).
        if getattr(self, "_catalog_bridge", None) is not None:
            self._catalog_bridge.close()
        if getattr(self, "_supervisor", None) is not None:
            self._supervisor.close()
        super().server_close()
        self._stop_hooks()


DashboardHTTPServer = ControlHTTPServer  # Rogue Play's name for it


def check_start(host: str) -> None:
    """Refuse a non-loopback host while no account exists: every caller would be the overseer."""
    if not is_loopback(host) and not accounts_initialized():
        raise SystemExit(
            f"refusing to serve on {host}: no account exists yet, so every caller would act as "
            f"the overseer. Bootstrap one first: {BOOTSTRAP_HINT}")


def _print_bind_warnings(host: str) -> None:
    for line in bind_warnings(host, accounts_ready=accounts_initialized()):
        print(line, file=sys.stderr, flush=True)


def _start(server) -> None:
    """Start what a server class offers; a stand-in without these simply skips them."""
    for name in ("start_hooks", "start_rp_services"):
        method = getattr(server, name, None)
        if method is not None:
            method()


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, *, session_kind: str | None = None,
          **options) -> ControlHTTPServer:
    """Start a server in a daemon thread and return it (tests use port 0).

    ``options`` are the server class's: ``rows``, ``params``, ``allowed_hosts``,
    ``allowed_origins``, ``supervisor``, ``cpu_job_cap``, ``catalog_bridge``."""
    kind = session_kind_for(host, session_kind)  # refuses a contradicting kind before binding
    check_start(host)
    _print_bind_warnings(host)
    server = DashboardHTTPServer((host, port), **options)
    server.session_kind = kind
    server.ssh_forwarded = session_kind == "ssh-forwarded"
    hooks = getattr(server, "start_hooks", None)  # a stand-in class has none
    if hooks is not None:
        hooks()
    thread = threading.Thread(target=server.serve_forever, name="ca-control", daemon=True)
    thread.start()
    return server


def configured_host() -> str:
    """The saved bind address: ``network.control_host`` from ``settings.toml`` (plan D5), else
    ``host`` in ``control/config/default.yaml``, else ``DEFAULT_HOST``."""
    from src.agents.settings import SettingsStore
    from src.config import host as config_host

    saved = SettingsStore.open().snapshot.host("control_host")
    return saved if saved != DEFAULT_HOST else config_host()


def add_serve_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default=None,
                        help="address to bind (default: network.control_host in settings.toml, "
                             "else host in control/config/default.yaml, else 127.0.0.1; a "
                             "non-loopback one needs an account first)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                        help="another Host name to answer to (repeatable)")
    parser.add_argument("--cpu-job-cap", type=int, default=2,
                        help="Rogue Play pipeline jobs that may run on the CPU at once")
    parser.add_argument("--session-kind", choices=SESSION_KINDS, default=None,
                        help="operator-declared transport, never inferred from headers. Default: "
                             "loopback, or network when --host is not loopback")


def run(args: argparse.Namespace, server_class=None) -> int:
    """Serve until interrupted. ``server_class`` defaults to ``ControlHTTPServer``."""
    host = args.host if args.host is not None else configured_host()
    declared = getattr(args, "session_kind", None)
    try:
        kind = session_kind_for(host, declared)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    check_start(host)
    _print_bind_warnings(host)
    options = {"allowed_hosts": getattr(args, "allow_host", [])}
    if getattr(args, "cpu_job_cap", 2) != 2:
        options["cpu_job_cap"] = args.cpu_job_cap
    try:
        server = (server_class or ControlHTTPServer)((host, args.port), **options)
    except OSError as exc:  # a busy port, an address this machine does not have
        shown_host = f"[{host}]" if ":" in host else host
        print(f"error: cannot serve on {shown_host}:{args.port}: {exc.strerror or exc}. "
              "Another server may hold the port (use --port), or the address is not this "
              "machine's (use --host).", file=sys.stderr)
        raise SystemExit(1) from exc
    server.session_kind = kind
    server.ssh_forwarded = declared == "ssh-forwarded"
    _start(server)
    bound_host, bound_port = server.server_address[:2]
    shown = f"[{bound_host}]" if ":" in bound_host else bound_host
    print(f"ca control http://{shown}:{bound_port}/", flush=True)
    # Rogue Play's banner, on the line after CA's: its sandbox runner waits for it.
    print(f"art dashboard http://{shown}:{bound_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("ca control stopped", flush=True)
    finally:
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Serve control: CA's /ca/ routes and Rogue Play's routes (default 127.0.0.1:8878).")
    add_serve_arguments(parser)
    args = parser.parse_args(argv)
    try:
        session_kind_for(args.host if args.host is not None else configured_host(), args.session_kind)
    except ValueError as exc:
        parser.error(str(exc))
    run(args, server_class=lambda *a, **k: DashboardHTTPServer(*a, **k))


# Sibling imports come last so the modules can import each other in any order.
from .handler import ControlHandler
from .security import is_loopback
