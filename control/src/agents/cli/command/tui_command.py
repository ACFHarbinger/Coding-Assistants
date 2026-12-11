"""``ca tui`` (``command/tui_command.rs``): run the Rust TUI, which stays Rust (plan Q4).

Rust links ``crates/tui`` and calls ``tui::run`` in-process. Python runs a TUI binary instead:
``$CA_TUI_BIN`` when set, else ``ca-tui`` on ``PATH``, with the same options as flags. The binary
replaces this process (``exec``), so the terminal belongs to it. ``crates/tui`` builds that
binary (``cargo build -p tui --bin ca-tui``, lane R2).
The hub is opened first (``command.run``), as Rust does before the Tui arm.
"""

from __future__ import annotations

import os
import shutil

from src.agents.cli.errors import CliError

TUI_ENV = "CA_TUI_BIN"
TUI_NAME = "ca-tui"


def tui_argv(home: str | None, m) -> list[str]:
    """Flags for ``ca-tui``. Values go as ``--flag=value``: the binary refuses a separate value that
    starts with ``-`` (clap's rule, kept in ``crates/tui/src/options.rs``), and ``--session=-abc`` is
    accepted by both sides."""
    argv: list[str] = []
    if home is not None:
        argv.append(f"--home={home}")
    if m.get("workspace") is not None:
        argv.append(f"--workspace={m.get('workspace')}")
    if m.get("session") is not None:
        argv.append(f"--session={m.get('session')}")
    if m.get("set_as_default_workspace_settings"):
        argv.append("--set-as-default-workspace-settings")
    if m.get("set_as_default_session_settings"):
        argv.append("--set-as-default-session-settings")
    return argv


def find_binary(env) -> str:
    explicit = env.get(TUI_ENV, "").strip()
    if explicit:
        return explicit
    found = shutil.which(TUI_NAME, path=env.get("PATH"))
    if found is None:
        raise CliError(f"the Rust TUI binary was not found: set {TUI_ENV} or put {TUI_NAME} on PATH")
    return found


def run(home, m, io, execv=None) -> None:
    execv = execv or os.execv
    binary = find_binary(io.env)
    io.stdout.flush()
    io.stderr.flush()
    try:
        execv(binary, [binary, *tui_argv(home, m)])
    except OSError as err:
        raise CliError(f"failed to start {binary}: {err.strerror or err}") from None
