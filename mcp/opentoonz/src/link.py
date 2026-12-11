"""How the bridge reaches OpenToonz (Rust ``OpenToonzLink``).

It does not: OpenToonz has no scripting API and no plugin IPC. ``scene_info``
reads a ``.tnz`` file, and ``render`` runs the OpenToonz binary with the
caller's argv and reports what came back.
"""

from __future__ import annotations

import errno
import os
import subprocess
from typing import Any

from mcp_bridge import serde_text
from mcp_bridge.app_link import LinkError

from constants import RUN_TIMEOUT_SECS
from tnz import parse_tnz
from tools import RENDER_DISABLED, SCENE_INFO_NEEDS_PATH

# std's text for invalid UTF-8 from ``fs::read_to_string``.
_NOT_UTF8 = "stream did not contain valid UTF-8"
# std::process::Command refuses an argument with a NUL byte.
_NUL_ARGUMENT = "nul byte found in provided data"


def _read_scene(path: str) -> str:
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except (OSError, ValueError) as exc:
        raise LinkError(f"could not read {path}: {serde_text.io_error(exc)}") from None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LinkError(f"could not read {path}: {_NOT_UTF8}") from None


def _string_items(value: Any) -> list[str]:
    """``Value::as_array`` then ``as_str`` per item; other items are dropped."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


class OpenToonzLink:
    def __init__(self, binary: str, allow_render: bool) -> None:
        self.binary = binary
        self.allow_render = allow_render

    def request(self, op: str, args: Any) -> Any:
        if op == "scene_info":
            path = serde_text.as_str(serde_text.get(args, "path"))
            if path is None:
                raise LinkError(SCENE_INFO_NEEDS_PATH)
            return parse_tnz(_read_scene(path), path)
        if op == "render":
            if not self.allow_render:
                raise LinkError(RENDER_DISABLED)
            return self._render(_string_items(serde_text.get(args, "args")))
        raise LinkError(f"unknown op {op}")

    def _render(self, extra: list[str]) -> dict[str, Any]:
        cmd = [self.binary, *extra]
        if any("\0" in part for part in cmd):
            raise LinkError(self._not_run(_NUL_ARGUMENT))
        if not self.binary:
            # execvp("") is ENOENT; Python would search PATH and report EACCES.
            raise LinkError(self._not_run(f"{os.strerror(errno.ENOENT)} (os error {errno.ENOENT})"))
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
                f"OpenToonz did not finish within {RUN_TIMEOUT_SECS}s: {self.binary}"
            ) from None
        except OSError as exc:
            raise LinkError(self._not_run(serde_text.io_error(exc))) from None
        return {
            "exit_ok": proc.returncode == 0,
            # A child killed by a signal has no exit code (Python reports it negative).
            "exit_code": proc.returncode if proc.returncode >= 0 else None,
            "stdout": serde_text.trim(proc.stdout.decode("utf-8", errors="replace")),
            "stderr": serde_text.trim(proc.stderr.decode("utf-8", errors="replace")),
        }

    def _not_run(self, reason: str) -> str:
        return f"could not run {self.binary}: {reason}"
