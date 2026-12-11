"""HTTP server class, serve() and the CLI entry point.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import ipaddress
import socket
import sys
import threading
from http.server import ThreadingHTTPServer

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


def bind_warnings(host: str, *, accounts_ready: bool) -> list[str]:
    """Startup warning lines for a non-loopback bind; empty on loopback.

    Loopback (127.0.0.1) is the default. Another host is allowed when the overseer
    chooses it, but the server is then reachable from other machines over plain HTTP."""
    if is_loopback(host):
        return []
    lines = [f"WARNING: art dashboard bound to {host}, not loopback: other machines can reach it "
             "and bearer tokens travel over plain HTTP (no TLS)."]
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
        try:
            self.allowed_origins = config_allowed("allowed_origins")
            self.allowed_hosts = config_allowed("allowed_hosts")
            self.supervisor = supervisor or Supervisor(cpu_job_cap=cpu_job_cap)
            host, port = self.server_address[:2]
            self.supervisor.control_url = f"http://{client_url_host(host)}:{port}"
            self.catalog_bridge = catalog_bridge or CatalogBridge(database=self.supervisor.store.path)
            self.supervisor.start()
        except BaseException:
            super().server_close()
            raise

    def server_close(self) -> None:
        # Safe when __init__ failed before these existed (e.g. the port was already in use).
        if getattr(self, "catalog_bridge", None) is not None:
            self.catalog_bridge.close()
        if getattr(self, "supervisor", None) is not None:
            self.supervisor.close()
        super().server_close()


def serve(host: str = "127.0.0.1", port: int = 8877, *,
          session_kind: str = "loopback", supervisor=None, cpu_job_cap: int = 2,
          catalog_bridge=None) -> ThreadingHTTPServer:
    if session_kind not in {"loopback", "ssh-forwarded"}:
        raise ValueError("invalid session kind")
    _print_bind_warnings(host)
    server = DashboardHTTPServer((host, port), supervisor=supervisor, cpu_job_cap=cpu_job_cap,
                            catalog_bridge=catalog_bridge)
    server.session_kind = session_kind
    thread = threading.Thread(target=server.serve_forever, name="artlab", daemon=True)
    thread.start()
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Serve the Rogue Play art dashboard (default host 127.0.0.1, loopback).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--cpu-job-cap", type=int, default=2)
    parser.add_argument("--session-kind", choices=("loopback", "ssh-forwarded"),
                        default="loopback", help="operator-declared transport; not inferred from headers")
    args = parser.parse_args(argv)
    _print_bind_warnings(args.host)
    server = DashboardHTTPServer((args.host, args.port), cpu_job_cap=args.cpu_job_cap)
    server.session_kind = args.session_kind
    bound_host, bound_port = server.server_address[:2]
    shown = f"[{bound_host}]" if ":" in bound_host else bound_host
    print(f"art dashboard http://{shown}:{bound_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("art dashboard stopped", flush=True)
    finally:
        server.server_close()


def _print_bind_warnings(host: str) -> None:
    for line in bind_warnings(host, accounts_ready=accounts_initialized()):
        print(line, file=sys.stderr, flush=True)


# Sibling imports come last so the modules can import each other in any order.
from .handler import ArtLabHandler
from .accounts import accounts_initialized
from .security import _LOOPBACK
