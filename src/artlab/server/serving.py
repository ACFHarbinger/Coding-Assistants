"""HTTP server class, serve() and the CLI entry point.

Part of :mod:`src.artlab.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import threading
from http.server import ThreadingHTTPServer

from src.config import allowed as config_allowed
from src.pipeline.catalog_bridge import CatalogBridge
from src.pipeline.supervisor import Supervisor


class DashboardHTTPServer(ThreadingHTTPServer):
    def __init__(self, address, *, supervisor=None, cpu_job_cap=2, catalog_bridge=None):
        super().__init__(address, ArtLabHandler)
        try:
            self.allowed_origins = config_allowed("allowed_origins")
            self.allowed_hosts = config_allowed("allowed_hosts")
            self.supervisor = supervisor or Supervisor(cpu_job_cap=cpu_job_cap)
            host, port = self.server_address[:2]
            self.supervisor.control_url = f"http://{host}:{port}"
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
    if host not in _LOOPBACK:
        raise SystemExit("art dashboard binds to loopback only")
    if session_kind not in {"loopback", "ssh-forwarded"}:
        raise ValueError("invalid session kind")
    server = DashboardHTTPServer((host, port), supervisor=supervisor, cpu_job_cap=cpu_job_cap,
                            catalog_bridge=catalog_bridge)
    server.session_kind = session_kind
    thread = threading.Thread(target=server.serve_forever, name="artlab", daemon=True)
    thread.start()
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve the Rogue Play art dashboard on loopback.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--cpu-job-cap", type=int, default=2)
    parser.add_argument("--session-kind", choices=("loopback", "ssh-forwarded"),
                        default="loopback", help="operator-declared transport; not inferred from headers")
    args = parser.parse_args(argv)
    if args.host not in _LOOPBACK:
        raise SystemExit("art dashboard binds to loopback only")
    server = DashboardHTTPServer((args.host, args.port), cpu_job_cap=args.cpu_job_cap)
    server.session_kind = args.session_kind
    bound_host, bound_port = server.server_address[:2]
    print(f"art dashboard http://{bound_host}:{bound_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("art dashboard stopped", flush=True)
    finally:
        server.server_close()


# Sibling imports come last so the modules can import each other in any order.
from .handler import ArtLabHandler
from .security import _LOOPBACK
