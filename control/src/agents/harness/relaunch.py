"""Interactive relaunch (``crates/hub/src/bridge/relaunch/{mod,process}.rs`` and the embedded half
of ``src-tauri/src/harness/commands/relaunch.rs``).

Both paths kill an existing pid if asked, find the latest on-disk session to resume (bounded by
``DISCOVERY_TIMEOUT``) and build the harness's interactive argv. The terminal path then opens a
terminal emulator running it; the embedded path starts nothing and returns what the C++ PTY needs
to start it (program, args, cwd, rows, cols).
"""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from src.agents import serde_json
from src.agents.harness import bridges, ids, processes, surface
from src.agents.harness.managed import _fail
from src.agents.providers.values import io_error_text
from src.agents.store.errors import StoreError
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

DISCOVERY_TIMEOUT = 3.0
KILL_FLUSH = 0.3
TERMINAL_CANDIDATES = ("x-terminal-emulator", "konsole", "gnome-terminal", "xterm")
CHANNEL_SERVER_KEY = "coding-assistants-channel"
HOLD_OPEN_SCRIPT = '''
"$0" "$@"
status=$?
echo
echo "[$0 exited $status] Press Enter to close this terminal."
read -r _ignored
exit "$status"
'''
PTY_ROWS, PTY_COLS = 24, 80

_RESUME_FLAG = {"grok": "--resume", "claude": "--resume", "chat": "resume", "gemini": "--conversation",
                "muse": "resume", "cursor": "--resume", "vibe": "--resume", "qwen": "--resume",
                "kimi": "--session", "hermes": "--resume"}


def interactive_resume_args(harness: str, session_id: str | None) -> list[str]:
    """The interactive argv resuming ``session_id``, or a fresh session when it is None."""
    if harness in ("opencode", "deepseek"):
        return []
    args = ["--leader"] if harness == "grok" else []
    if session_id is not None:
        args += [_RESUME_FLAG[harness], session_id]
    if harness == "qwen":
        args.append("--chat-recording")
    return args


def apply_grok_embedded_scroll_flags(args: list[str]) -> None:
    """``--no-alt-screen --minimal`` keep Grok's TUI in the primary buffer of an in-app PTY."""
    for flag in ("--no-alt-screen", "--minimal"):
        if flag not in args:
            args.append(flag)


def latest_session_id(harness: str, workspace: str) -> str | None:
    """The newest on-disk session for ``harness`` in ``workspace`` (provider bridges)."""
    if harness == "claude":
        session = bridges.fold("active_claude_session", None, workspace)  # list_active_claude_sessions().ok()?
        return None if session is None else session["session_id"]
    if harness in bridges.LATEST_SESSION:
        return bridges.call(bridges.LATEST_SESSION[harness], workspace)  # type: ignore[return-value]
    return None


def discovery_bridge(harness: str) -> str | None:
    """The bridge function ``latest_session_id`` calls for ``harness``, if any."""
    return "active_claude_session" if harness == "claude" else bridges.LATEST_SESSION.get(harness)


def discover_session_id_bounded(harness: str, workspace: str, timeout: float | None = None,
                                lookup=None) -> tuple[str | None, bool]:
    """``(session id, timed out)``. A lookup still running after ``timeout`` is left behind; a
    lookup that raised re-raises here (an unported bridge stays a 501)."""
    lookup = lookup or latest_session_id
    box: dict = {}

    def run() -> None:
        try:
            box["value"] = lookup(harness, workspace)
        except BaseException as err:  # noqa: BLE001
            box["error"] = err

    worker = threading.Thread(target=run, name=f"discover-{harness}", daemon=True)
    worker.start()
    worker.join(DISCOVERY_TIMEOUT if timeout is None else timeout)
    if worker.is_alive():
        return None, True
    if "error" in box:
        raise box["error"]
    return box.get("value"), False


def workspace_has_channel_mcp(workspace: str) -> bool:
    """``<workspace>/.mcp.json`` has ``mcpServers["coding-assistants-channel"]``."""
    try:
        value = serde_json.loads((Path(workspace) / ".mcp.json").read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    servers = value.get("mcpServers") if isinstance(value, dict) else None
    return isinstance(servers, dict) and CHANNEL_SERVER_KEY in servers


def resolve_interactive_relaunch(harness_id: str, workspace: str, existing_pid: int | None) -> dict:
    """``ResolvedRelaunch``: ``{harness, killed_pid, resumed_session_id, program, args,
    discovery_timed_out}``. Spawns nothing."""
    try:
        harness = ids.parse(harness_id)
    except StoreError as err:
        raise _fail(err) from None
    if surface.is_web_app(harness):
        raise JobError(f"{harness} is a web-app harness, not a PTY")
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    if (name := discovery_bridge(harness)) is not None:
        bridges.require(name)  # an unported discovery refuses before the kill
    killed_pid = existing_pid if existing_pid is not None and processes.kill_pid(existing_pid) else None
    if killed_pid is not None:
        time.sleep(KILL_FLUSH)
    resumed, timed_out = discover_session_id_bounded(harness, workspace)
    args = interactive_resume_args(harness, resumed)
    if harness == "claude" and resumed is not None and workspace_has_channel_mcp(workspace):
        args += ["--dangerously-load-development-channels", f"server:{CHANNEL_SERVER_KEY}"]
    return {"harness": harness, "killed_pid": killed_pid, "resumed_session_id": resumed,
            "program": ids.spawn_program(harness), "args": args, "discovery_timed_out": timed_out}


def hold_open_after_exit(program: str, args: list[str]) -> tuple[str, list[str]]:
    """``sh -c SCRIPT program args…``: the window stays open after the CLI exits and the script
    exits with the CLI's status. The program and args are positionals, never interpolated."""
    return "sh", ["-c", HOLD_OPEN_SCRIPT, program, *args]


def terminal_exec_prefix(terminal: str) -> list[str]:
    return ["--"] if terminal == "gnome-terminal" else ["-e"]


def relaunch_harness_in_terminal(harness_id: str, workspace: str, existing_pid: int | None) -> dict:
    """``RelaunchOutcome``: ``{harness, killed_pid, resumed_session_id, detail}``. Tries each
    terminal emulator in turn; the first that starts is reaped like any child of control but
    left open when control stops."""
    resolved = resolve_interactive_relaunch(harness_id, workspace, existing_pid)
    program = resolved["program"]
    wrapped, wrapped_args = hold_open_after_exit(program, resolved["args"])
    errors = []
    for terminal in TERMINAL_CANDIDATES:
        try:
            # Its own session, so a Ctrl-C or hangup sent to control's process group does not
            # close the window either, and no pipe of control's: the dashboard reads control's
            # output through a pipe that closes when control stops, and a window still writing
            # to it would then die of SIGPIPE.
            popen = subprocess.Popen([terminal, *terminal_exec_prefix(terminal), wrapped, *wrapped_args],
                                     cwd=workspace, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as err:
            errors.append(f"{terminal}: {io_error_text(err)}")
            continue
        processes.track(popen, "terminal", keep=True)  # the window outlives control
        resumed = resolved["resumed_session_id"]
        if resumed is not None:
            detail = f"Relaunched {program} in a new terminal, resuming session {resumed}"
        else:
            detail = f"Launched a fresh {program} session in a new terminal (no prior session found to resume)"
        if resolved["discovery_timed_out"]:
            detail += " Session discovery timed out, so this is a fresh session, not a resume."
        return {"harness": resolved["harness"], "killed_pid": resolved["killed_pid"],
                "resumed_session_id": resumed, "detail": detail}
    raise JobError(f"could not find a terminal emulator to launch (tried {', '.join(TERMINAL_CANDIDATES)}): "
                   + "; ".join(errors))


def validate_instance_key(key: str) -> str | None:
    """1-64 bytes of ASCII letters, digits, ``-`` or ``_``; the refusal text, or None."""
    if not key:
        return "instance_key must not be empty"
    if len(key.encode("utf-8")) > 64:
        return "instance_key must not exceed 64 characters"
    if not all((c.isascii() and c.isalnum()) or c in "-_" for c in key):
        return "instance_key must contain only ASCII alphanumeric, hyphen, or underscore characters"
    return None


def relaunch_harness_embedded(harness: str, workspace: str, existing_pid: int | None, instance_key: str | None,
                              cwd: str | None) -> dict:
    """``EmbeddedRelaunchOutcome`` (camelCase) plus the PTY launch the dashboard performs:
    ``program``, ``args``, ``cwd``, ``rows``, ``cols``. Starts no process."""
    if cwd is not None and not is_absolute(cwd):
        raise JobError("cwd must be an absolute path")
    if instance_key is not None:
        if (problem := validate_instance_key(instance_key)) is not None:
            raise JobError(f"invalid instance_key: {problem}")
        if not is_absolute(workspace):
            raise JobError("workspace must be an absolute path")
        try:
            parsed = ids.parse(harness)
        except StoreError as err:
            raise _fail(err) from None
        if surface.is_web_app(parsed):
            raise JobError(f"{parsed} is a web-app harness, not a PTY")
        session_id = f"harness-terminal:{harness}:{workspace}:{instance_key}"
        resolved = {"harness": parsed, "killed_pid": None, "resumed_session_id": None,
                    "program": ids.spawn_program(parsed), "args": interactive_resume_args(parsed, None),
                    "discovery_timed_out": False}
    else:
        session_id = f"harness-terminal:{harness}:{workspace}"
        resolved = resolve_interactive_relaunch(harness, workspace, existing_pid)
    args = list(resolved["args"])
    if resolved["harness"] == "grok":
        apply_grok_embedded_scroll_flags(args)
    program, resumed = resolved["program"], resolved["resumed_session_id"]
    if resumed is not None:
        detail = f"Resumed {program} in-app, session {resumed}"
    elif instance_key is not None:
        detail = f"Started a fresh {program} instance session in-app"
    else:
        detail = f"Started a fresh {program} session in-app (no prior session found to resume)"
    if resolved["discovery_timed_out"]:
        detail += " Session discovery timed out, so this is a fresh session, not a resume."
    return {"harness": resolved["harness"], "killedPid": resolved["killed_pid"], "resumedSessionId": resumed,
            "sessionId": session_id, "detail": detail, "program": program, "args": args,
            "cwd": cwd if cwd is not None else workspace, "rows": PTY_ROWS, "cols": PTY_COLS}
