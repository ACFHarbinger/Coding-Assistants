"""Run Aseprite in batch mode once per tool call (Rust ``CliAsepriteLink``).

    aseprite -b --script dispatch.lua --script-param op=<tool> --script-param <k>=<v> ...

Aseprite has no bundled JSON parser, so arguments go in flat as scalars, in
key order; the script prints one ``{"ok":..., "result"|"error":...}`` line.
"""

from __future__ import annotations

import subprocess
from typing import Any

from mcp_bridge import serde_text
from mcp_bridge.app_link import LinkError, parse_response

from constants import RUN_TIMEOUT_SECS


def scalar(value: Any) -> str:
    """One ``--script-param`` value: strings as-is, null empty, the rest as JSON."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return serde_text.dumps(value)


def command(binary: str, script: str, op: str, args: Any) -> list[str]:
    cmd = [binary, "-b", "--script", script, "--script-param", f"op={op}"]
    if isinstance(args, dict):
        for key, value in sorted(args.items()):
            cmd += ["--script-param", f"{key}={scalar(value)}"]
    return cmd


class CliAsepriteLink:
    def __init__(self, binary: str, script: str) -> None:
        self.binary = binary
        self.script = script

    def request(self, op: str, args: Any) -> Any:
        cmd = command(self.binary, self.script, op, args)
        if any("\0" in part for part in cmd):
            # std::process::Command refuses an argument with a NUL byte.
            raise LinkError(self._not_run("nul byte found in provided data"))
        try:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=RUN_TIMEOUT_SECS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise LinkError(
                f"Aseprite did not finish within {RUN_TIMEOUT_SECS}s: {self.binary}"
            ) from None
        except OSError as exc:
            raise LinkError(self._not_run(serde_text.io_error(exc))) from None
        stdout = proc.stdout.decode("utf-8", errors="replace")
        for line in reversed(serde_text.rust_lines(stdout)):
            if serde_text.trim_start(line).startswith("{"):
                return parse_response(line)
        stderr = proc.stderr.decode("utf-8", errors="replace")
        raise LinkError(
            f"Aseprite produced no JSON result line. stderr: {serde_text.trim(stderr)}"
        )

    def _not_run(self, reason: str) -> str:
        return (
            f"could not run {self.binary}: {reason}. "
            "Is Aseprite installed and on PATH (or pass --aseprite <path>)?"
        )
