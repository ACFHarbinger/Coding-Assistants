"""Running and cleaning a sandbox, and the CLI.

Part of :mod:`src.dashboard.sandbox` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, BinaryIO


def find_dashboard_binary() -> Path:
    root = repo_root() / "dashboard" / "build"
    for rel in ("debug/rogue_play_dashboard", "release/rogue_play_dashboard"):
        cand = root / rel
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    raise FileNotFoundError(
        "native dashboard binary not found under dashboard/build/{debug,release}/rogue_play_dashboard; "
        "run 'just dashboard-build' first"
    )


def clean_sandbox(sandbox_root: Path | None = None) -> Path:
    target = validate_sandbox_root(sandbox_root or default_sandbox_root())
    pid_file = target / "dashboard" / "control_server.pid"
    if pid_file.is_file():
        try:
            pid = int(pid_file.read_text(encoding="utf-8").splitlines()[0].strip())
            if pid > 1:
                os.kill(pid, signal.SIGTERM)
                time.sleep(0.2)
        except (OSError, ValueError, IndexError):
            pass
    if target.exists():
        shutil.rmtree(target)
    return target


def _validate_port(port: int | None) -> None:
    if port == 8877:
        raise ValueError("Refusing to run sandbox on the live control port 8877; omit --port or pick a spare port.")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Sandbox port must be in 1..65535.")


def _wait_for_bind(
    server: subprocess.Popen, log: BinaryIO, base_url: str, timeout_s: float = 12.0
) -> None:
    """Wait for this child to report a successful bind before sending any HTTP request."""
    banner = f"art dashboard {base_url}/".encode()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        status = server.poll()
        # Read without moving the file position used by the child's stdout.
        output = os.pread(log.fileno(), 65536, 0)
        if status is not None:
            detail = output.decode(errors="replace").strip()
            raise RuntimeError(f"sandbox control server exited before binding (code {status}): {detail}")
        if banner in output.splitlines():
            return
        time.sleep(0.05)
    raise RuntimeError(f"sandbox control server did not confirm binding to {base_url}")


def run_sandbox(
    *,
    sandbox_root: Path | None = None,
    port: int | None = None,
    reseed: bool = False,
    seed_only: bool = False,
    extra_dashboard_args: list[str] | None = None,
) -> dict[str, Any]:
    _validate_port(port)
    root = validate_sandbox_root(sandbox_root or default_sandbox_root())
    if reseed and root.exists():
        clean_sandbox(root)
    root.mkdir(parents=True, exist_ok=True)
    packs_dir = root / "packs"
    if not (packs_dir / "sandbox-demo" / "public").is_dir():
        seed_blind_pack(packs_dir, "sandbox-demo")

    chosen_port = port if port is not None else find_spare_port()
    base_url = f"http://127.0.0.1:{chosen_port}"

    env = dict(os.environ)
    ctrl_pp = str(repo_root() / "control")
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{ctrl_pp}:{existing_pp}" if existing_pp else ctrl_pp
    env["ROGUE_PLAY_DATA"] = str(root)
    env.pop("ROGUE_PLAY_HOT", None)  # the sandbox's own <root>/hot, not the caller's
    env["ROGUE_PLAY_PACKS"] = str(packs_dir)
    env["ROGUE_PLAY_PIPELINE_PYTHON"] = detect_pipeline_python()
    env["ROGUE_PLAY_CONTROL_URL"] = base_url

    with tempfile.TemporaryFile() as log:
        server = subprocess.Popen(
            [sys.executable, "-m", "src.main", "serve", "--host", "127.0.0.1", "--port", str(chosen_port)],
            cwd=str(repo_root()),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_bind(server, log, base_url)
            wait_for_health(base_url)
            manifest_path = root / _SEED_MANIFEST
            if manifest_path.is_file() and not reseed:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            else:
                manifest = seed_sandbox_via_api(base_url, root)

            summary = {
                "sandbox_root": str(root),
                "control_url": base_url,
                "packs_dir": str(packs_dir),
                "manifest": manifest,
            }
            print(f"Sandbox data root : {root}")
            print(f"Sandbox API URL   : {base_url}")
            print(
                "Seeded            : "
                f"1 blind pack ({len(manifest['blind_pack']['pairs'])} pairs), "
                f"{len(manifest['jobs'])} review jobs, "
                f"1 curation set ({len(manifest['curation_set']['images'])} images), "
                f"{len(manifest['drafts'])} drafts, "
                f"{len(manifest['economy_entries'])} ledger entries, "
                f"1 stitch run ({Path(manifest['stitch_run']['output_path']).name}), "
                f"{len(manifest['tasks'])} tasks"
            )
            if not seed_only:
                binary = find_dashboard_binary()
                cmd = [str(binary), "--no-autostart", *(extra_dashboard_args or [])]
                print(f"Launching         : {' '.join(cmd)}")
                subprocess.run(cmd, cwd=str(repo_root()), env=env, check=False)
            return summary
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=2.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.dashboard.sandbox",
        description="Seed and launch the native dashboard against a throwaway sandbox data root.",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    run_p = sub.add_parser("run", help="Seed (if needed) and launch the dashboard against the sandbox")
    run_p.add_argument("--root", type=Path, default=None, help="Override sandbox root (must be named sandbox*)")
    run_p.add_argument("--port", type=int, default=None, help="Explicit spare loopback port (never 8877)")
    run_p.add_argument("--reseed", action="store_true", help="Wipe and reseed the sandbox before launch")
    run_p.add_argument("--seed-only", action="store_true", help="Seed the sandbox and exit without launching UI")
    run_p.add_argument("dashboard_args", nargs="*", help="Extra arguments forwarded to rogue_play_dashboard")

    clean_p = sub.add_parser("clean", help="Remove the throwaway sandbox directory")
    clean_p.add_argument("--root", type=Path, default=None, help="Override sandbox root (must be named sandbox*)")

    args = parser.parse_args(argv)
    if args.action == "clean":
        removed = clean_sandbox(args.root)
        print(f"Cleaned sandbox directory: {removed}")
        return 0

    try:
        _validate_port(args.port)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2

    dashboard_args = list(args.dashboard_args)
    if dashboard_args and dashboard_args[0] == "--":
        dashboard_args = dashboard_args[1:]
    run_sandbox(
        sandbox_root=args.root,
        port=args.port,
        reseed=args.reseed,
        seed_only=args.seed_only,
        extra_dashboard_args=dashboard_args,
    )
    return 0


# Sibling imports come last so the modules can import each other in any order.
from .fixtures import _SEED_MANIFEST, default_sandbox_root, repo_root, validate_sandbox_root
from .seeding import (
    detect_pipeline_python,
    find_spare_port,
    seed_blind_pack,
    seed_sandbox_via_api,
    wait_for_health,
)
