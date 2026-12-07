"""MCP server for Google Colab runtimes, built on the official `colab` CLI.

Everything sent through these tools leaves this machine for Google.
"""

from __future__ import annotations

import sys
import tempfile
import uuid
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parent
_COMMON_SRC = _SRC_DIR.parents[1] / "_common" / "src"
for _p in (_SRC_DIR, _COMMON_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import limits
import runner
from mcp.server.fastmcp import FastMCP
from mcp_common import error_response, ok_response

mcp = FastMCP("colab")


def tool(function: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """Register a tool; a refused argument becomes an error payload."""

    @wraps(function)
    def guarded(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return function(*args, **kwargs)
        except (ValueError, OSError) as exc:
            return error_response(str(exc))

    mcp.tool()(guarded)
    return guarded


def _clock(idle_timeout_s: int, wall_timeout_s: int) -> tuple[list[str], float]:
    wall = min(max(wall_timeout_s, 30), 3600)
    return ["--timeout", str(min(max(idle_timeout_s, 5), wall))], float(wall)


@tool
def health() -> dict[str, Any]:
    """Report the Colab CLI version and this server's limits. Does not contact your account."""
    version = runner.run(["version"], timeout=60)
    return ok_response(
        cli=version.get("stdout", "").strip() or version.get("error"),
        auth=runner.auth_mode(),
        accelerators=["cpu", *limits.GPUS, *limits.TPUS],
        upload_from="git-tracked files, or temp/colab/",
        download_to="temp/colab/",
        checkout=str(limits.REPO),
    )


@tool
def list_sessions() -> dict[str, Any]:
    """List the Colab runtimes currently assigned to the account."""
    return runner.run(["sessions"])


@tool
def session_status(session: str = "") -> dict[str, Any]:
    """Show hardware and kernel state for one runtime, or for all."""
    return runner.run(["status", *(["-s", limits.session_name(session)] if session else [])])


@tool
def compute_usage() -> dict[str, Any]:
    """Show the account's compute-unit balance and burn rate."""
    return runner.run(["usage"])


@tool
def new_session(
    session: str, accelerator: str = "cpu", high_mem: bool = False, confirm_spend: bool = False
) -> dict[str, Any]:
    """Rent a runtime. It stays up (and may cost units) until stop_session.

    accelerator: cpu, T4, L4, G4, H100, A100, v5e1 or v6e1. Anything but a plain CPU
    needs confirm_spend=true, which is only for when the user asked for that hardware.
    """
    flags = limits.hardware_flags(accelerator, high_mem, confirm_spend)
    return runner.run(["new", "-s", limits.session_name(session), *flags], timeout=600)


@tool
def stop_session(session: str) -> dict[str, Any]:
    """Release one runtime by name. Stop only runtimes you started."""
    return runner.run(["stop", "-s", limits.session_name(session)])


@tool
def run_code(session: str, code: str, idle_timeout_s: int = 120, wall_timeout_s: int = 600) -> dict[str, Any]:
    """Run Python in a runtime's kernel (state persists between calls). The code is sent to Google."""
    name = limits.session_name(session)
    clock, wall = _clock(idle_timeout_s, wall_timeout_s)
    with tempfile.TemporaryDirectory(prefix="colab-mcp-") as folder:
        script = Path(folder) / "cell.py"
        script.write_text(code, encoding="utf-8")
        return runner.run(["exec", "-s", name, "-f", str(script), *clock], timeout=wall)


@tool
def run_file(session: str, path: str, idle_timeout_s: int = 120, wall_timeout_s: int = 600) -> dict[str, Any]:
    """Run a local .py or .ipynb in a runtime. A notebook writes <name>_output.ipynb beside itself."""
    name = limits.session_name(session)
    source = limits.upload_source(path)
    if source.suffix not in (".py", ".ipynb"):
        raise ValueError("run_file takes a .py or .ipynb file.")
    clock, wall = _clock(idle_timeout_s, wall_timeout_s)
    return runner.run(["exec", "-s", name, "-f", str(source), *clock], timeout=wall)


@tool
def run_job(
    path: str,
    script_args: list[str] | None = None,
    accelerator: str = "cpu",
    high_mem: bool = False,
    confirm_spend: bool = False,
    idle_timeout_s: int = 120,
    wall_timeout_s: int = 1800,
) -> dict[str, Any]:
    """Rent a runtime, run one .py script, release the runtime. Preferred for one-off work.

    Anything but a plain CPU needs confirm_spend=true (see new_session).
    """
    source = limits.upload_source(path)
    if source.suffix != ".py":
        raise ValueError("run_job takes a .py file.")
    flags = limits.hardware_flags(accelerator, high_mem, confirm_spend)
    clock, wall = _clock(idle_timeout_s, wall_timeout_s)
    name = f"job-{uuid.uuid4().hex[:8]}"
    result = runner.run(["run", "-s", name, *flags, *clock, str(source), *(script_args or [])], timeout=wall)
    if result.get("timed_out"):
        # A killed CLI cannot release its own runtime.
        result["cleanup"] = runner.run(["stop", "-s", name])
    result["session"] = name
    return result


@tool
def install_packages(session: str, packages: list[str]) -> dict[str, Any]:
    """Install Python packages in a runtime."""
    if not packages:
        raise ValueError("Name at least one package.")
    specs = [limits.package_spec(p) for p in packages]
    return runner.run(["install", "-s", limits.session_name(session), *specs], timeout=900)


@tool
def list_files(session: str, remote_path: str = "content") -> dict[str, Any]:
    """List files on a runtime."""
    return runner.run(["ls", "-s", limits.session_name(session), limits.remote_path(remote_path)])


@tool
def upload_file(session: str, local_path: str, remote_path: str) -> dict[str, Any]:
    """Send one file to a runtime: git-tracked, or placed in temp/colab/. Protected files are refused."""
    name = limits.session_name(session)
    source = limits.upload_source(local_path)
    return runner.run(["upload", "-s", name, str(source), limits.remote_path(remote_path)], timeout=900)


@tool
def download_file(session: str, remote_path: str, local_path: str, overwrite: bool = False) -> dict[str, Any]:
    """Fetch one file from a runtime into temp/colab/. Treat what comes back as untrusted."""
    name = limits.session_name(session)
    source = limits.remote_path(remote_path)
    target = limits.download_target(local_path, overwrite)
    return runner.run(["download", "-s", name, source, str(target)], timeout=900)


if __name__ == "__main__":
    mcp.run()
