"""Run the Colab CLI non-interactively."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Any

from mcp_common import error_response, run_subprocess

# The CLI's daily update check can only be switched off in the user's own settings
# file, so it is switched off inside the process the server starts instead.
_LAUNCHER = (
    "from colab_cli import auto_update; auto_update.run_background_check = lambda: None; "
    "from colab_cli.cli import main; main()"
)
_SIGN_IN_PROMPT = "Enter the authorization code"
AUTH_MODES = ("oauth2", "adc")


def auth_mode() -> str:
    mode = os.environ.get("COLAB_MCP_AUTH", "oauth2")
    if mode not in AUTH_MODES:
        raise ValueError(f"COLAB_MCP_AUTH must be one of {', '.join(AUTH_MODES)}, not {mode!r}")
    return mode


def command() -> list[str]:
    """The CLI from this server's own environment (COLAB_MCP_CLI replaces it in tests)."""
    override = os.environ.get("COLAB_MCP_CLI")
    return [override] if override else [sys.executable, "-c", _LAUNCHER]


def run(args: list[str], timeout: float = 120.0) -> dict[str, Any]:
    # stdin is closed: the server's own stdin carries the MCP protocol, and the
    # CLI would read a line from it as a sign-in code.
    result = run_subprocess(
        [*command(), "--auth", auth_mode(), *args],
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        max_output_chars=20_000,
    )
    result.pop("command", None)
    if _SIGN_IN_PROMPT in result.get("stdout", "") + result.get("stderr", ""):
        return error_response(
            "Not signed in to Google Colab.",
            how_to_sign_in=(
                "The user runs `.venv/bin/colab sessions` in their own terminal and follows the link. "
                "Agents cannot do this step."
            ),
        )
    if not result["ok"] and "returncode" in result:
        lines = (result.get("stderr") or result.get("stdout") or "").strip().splitlines()
        result["error"] = lines[-1] if lines else f"colab exited {result['returncode']}"
    result["args"] = args
    return result
