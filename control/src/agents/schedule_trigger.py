"""The Linux systemd user trigger for headless schedule ticks (``crates/hub/src/schedule_trigger``).

It installs one fixed user-scoped pair, ``ca-schedule.service`` and ``ca-schedule.timer``,
whose only job is ``ca --home <home> schedule tick`` with explicit argv. Never a system unit,
never a general action scheduler. Every function that touches systemd takes a unit directory
and a ``CommandRunner``; ``status``/``install``/``remove`` use the real ones, and tests pass
a fake runner and a temp directory so the real ``systemctl`` and ``~/.config`` are never used.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from src.agents import paths

SERVICE_NAME = "ca-schedule.service"
TIMER_NAME = "ca-schedule.timer"
SYSTEMCTL_TIMEOUT = 15.0
CAPTURE_GRACE = 2.0
CAPTURE_BYTES = 16 * 1024
DIAGNOSTIC_CHARS = 300


class TriggerError(Exception):
    """A refused install or remove; ``str()`` is the Rust ``Err(String)``."""


@dataclass(frozen=True)
class CommandOutput:
    success: bool
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(self, program: str, args: list[str]) -> CommandOutput:
        """Run ``program`` with ``args`` (no shell). Raises ``TriggerError`` if it cannot."""


@dataclass(frozen=True)
class TriggerConfig:
    ca_bin: str
    ca_home: str
    workspace: str
    interval_minutes: int


def _drain(pipe, sink: list[bytes]) -> None:
    captured = bytearray()
    while chunk := pipe.read(8192):
        if len(captured) < CAPTURE_BYTES:
            captured.extend(chunk[: CAPTURE_BYTES - len(captured)])
    sink.append(bytes(captured))


def _close_pipes(child: subprocess.Popen, readers: list[threading.Thread]) -> None:
    """Join the readers for the grace period, then close each pipe whose reader finished.

    A reader still blocked (a grandchild kept the pipe open) keeps its pipe; closing it
    under the read would race. The daemon thread ends when the grandchild lets go.
    """
    for reader, pipe in zip(readers, (child.stdout, child.stderr)):
        reader.join(CAPTURE_GRACE)
        if not reader.is_alive():
            pipe.close()


class RealRunner:
    """Explicit argv, bounded capture, a 15 s timeout."""

    def run(self, program: str, args: list[str]) -> CommandOutput:
        try:
            child = subprocess.Popen([program, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE)
        except OSError as error:
            raise TriggerError(f"failed to spawn `{program}`: {error.strerror} (os error {error.errno})") from None
        out: list[bytes] = []
        err: list[bytes] = []
        readers = [threading.Thread(target=_drain, args=(child.stdout, out), daemon=True),
                   threading.Thread(target=_drain, args=(child.stderr, err), daemon=True)]
        for reader in readers:
            reader.start()
        try:
            code = child.wait(SYSTEMCTL_TIMEOUT)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
            _close_pipes(child, readers)
            raise TriggerError(f"`{program}` did not finish within {int(SYSTEMCTL_TIMEOUT)}s") from None
        _close_pipes(child, readers)
        decode = lambda sink: sink[0].decode("utf-8", errors="replace") if sink else ""  # noqa: E731
        return CommandOutput(code == 0, decode(out), decode(err))


# The runner ``status``, ``install`` and ``remove`` use. Tests replace it.
RUNNER: CommandRunner = RealRunner()


# ---------------------------------------------------------------------------- units.rs


def systemd_user_unit_dir() -> Path:
    """``$XDG_CONFIG_HOME/systemd/user`` when set, else ``~/.config/systemd/user``."""
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    if xdg:
        return Path(xdg) / "systemd/user"
    home = os.environ.get("HOME", "")
    if not home:
        raise TriggerError("HOME is not set, so ~/.config/systemd/user cannot be located")
    return Path(home) / ".config/systemd/user"


def _is_executable(path: Path) -> bool:
    try:
        return path.is_file() and os.stat(path).st_mode & 0o111 != 0
    except OSError:
        return False


def resolve_ca_binary(explicit: str | None) -> str:
    """An explicit absolute executable wins; otherwise ``ca`` on ``PATH``. Never relative."""
    raw = (explicit or "").strip()
    if raw:
        if not raw.startswith("/"):
            raise TriggerError(f"ca binary path must be absolute: `{raw}`")
        if not _is_executable(Path(raw)):
            raise TriggerError(f"`{raw}` is not an executable file")
        return raw
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(directory or ".") / "ca"
        if _is_executable(candidate):
            return str(candidate)
    raise TriggerError("could not find the `ca` CLI on PATH; install it or pass an absolute ca_bin path")


def _quote_exec_arg(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$")
    return f'"{escaped}"'


def _quote_path(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return f'"{escaped}"'


def render_service(config: TriggerConfig) -> str:
    """``ca-schedule.service``: explicit argv that pins ``--home`` and ``CA_HOME``."""
    return (
        "[Unit]\n"
        "Description=Coding Assistants scheduled task tick\n"
        "After=default.target\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        f"Environment={_quote_path(f'CA_HOME={config.ca_home}')}\n"
        f"WorkingDirectory={_quote_path(config.workspace)}\n"
        f"ExecStart={_quote_exec_arg(config.ca_bin)} --home {_quote_exec_arg(config.ca_home)} schedule tick\n"
    )


def render_timer(interval_minutes: int) -> str:
    return (
        "[Unit]\n"
        "Description=Coding Assistants scheduled task tick timer\n"
        "\n"
        "[Timer]\n"
        "OnBootSec=1min\n"
        f"OnUnitActiveSec={interval_minutes}min\n"
        "AccuracySec=1min\n"
        f"Unit={SERVICE_NAME}\n"
        "\n"
        "[Install]\n"
        "WantedBy=timers.target\n"
    )


# ---------------------------------------------------------------------------- lifecycle.rs


def _bounded(output: CommandOutput) -> str:
    raw = output.stdout.strip() if not output.stderr.strip() else output.stderr.strip()
    single = " ".join(raw.split())
    return single if len(single) <= DIAGNOSTIC_CHARS else single[:DIAGNOSTIC_CHARS] + "…"


def _probe(runner: CommandRunner) -> tuple[bool, str | None]:
    if not sys.platform.startswith("linux"):
        return False, "The systemd trigger is Linux-only; this build targets another OS."
    try:
        output = runner.run("systemctl", ["--user", "show-environment"])
    except TriggerError as error:
        return False, (f"systemd user manager is unavailable: {error}. "
                       "This feature needs a Linux systemd user session.")
    if output.success:
        return True, None
    return False, (f"systemd user manager is unavailable (systemctl --user failed: {_bounded(output)}). "
                   "Start a user session or enable lingering for this account (`loginctl enable-linger`).")


def _run_checked(runner: CommandRunner, parts: list[str]) -> None:
    output = runner.run(parts[0], parts[1:])
    if not output.success:
        raise TriggerError(_bounded(output))


def _succeeds(runner: CommandRunner, args: list[str]) -> bool:
    try:
        return runner.run("systemctl", args).success
    except TriggerError:
        return False


def _read_exec_start(service_path: Path) -> str | None:
    try:
        contents = service_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    for line in contents.split("\n"):  # str::lines
        line = line[:-1] if line.endswith("\r") else line
        if line.startswith("ExecStart="):
            return line[len("ExecStart="):]
    return None


def status_at(unit_dir: Path, runner: CommandRunner) -> dict:
    """``TriggerStatus``: a snapshot that changes nothing."""
    service_path = Path(unit_dir) / SERVICE_NAME
    timer_path = Path(unit_dir) / TIMER_NAME
    installed = service_path.is_file() and timer_path.is_file()
    available, detail = _probe(runner)
    enabled = available and installed and _succeeds(runner, ["--user", "is-enabled", TIMER_NAME])
    active = available and installed and _succeeds(runner, ["--user", "is-active", TIMER_NAME])
    return {
        "available": available,
        "installed": installed,
        "enabled": enabled,
        "active": active,
        "service_path": str(service_path),
        "timer_path": str(timer_path),
        "exec_start": _read_exec_start(service_path),
        "detail": detail,
    }


def _validate(config: TriggerConfig) -> None:
    for value in (config.ca_bin, config.ca_home, config.workspace):
        # Path::to_str: a non-UTF-8 argv/env path reaches Python as lone surrogates.
        if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise TriggerError("trigger paths must be valid UTF-8")
        if any(ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F for c in value):
            raise TriggerError("trigger paths must not contain control characters")
    if config.interval_minutes == 0:
        raise TriggerError("interval_minutes must be at least 1")
    for label, value in (("ca_bin", config.ca_bin), ("ca_home", config.ca_home), ("workspace", config.workspace)):
        if not value.startswith("/"):
            raise TriggerError(f"{label} must be an absolute path")
    if not Path(config.ca_bin).is_file():
        raise TriggerError(f"ca binary `{config.ca_bin}` does not exist")


def _write_atomic(path: Path, contents: str) -> None:
    parent = path.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise TriggerError(f"could not create systemd user unit directory `{parent}`: {_os(error)}") from None
    temporary = parent / f".{path.name}.tmp-{os.getpid()}"
    try:
        temporary.write_text(contents, encoding="utf-8")
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise TriggerError(f"could not write `{temporary}`: {_os(error)}") from None
    except BaseException:
        temporary.unlink(missing_ok=True)  # never leave a stray temp unit behind
        raise
    try:
        os.chmod(temporary, 0o644)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise TriggerError(f"could not set permissions on `{temporary}`: {_os(error)}") from None
    try:
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise TriggerError(f"could not replace `{path}`: {_os(error)}") from None


def _os(error: OSError) -> str:
    return f"{error.strerror} (os error {error.errno})"


def install_at(unit_dir: Path, config: TriggerConfig, runner: CommandRunner) -> dict:
    """Write both units, reload, enable the timer. Idempotent; units stay if enabling fails."""
    _validate(config)
    available, detail = _probe(runner)
    if not available:
        raise TriggerError(detail or "systemd user manager is unavailable")
    unit_dir = Path(unit_dir)
    _write_atomic(unit_dir / SERVICE_NAME, render_service(config))
    _write_atomic(unit_dir / TIMER_NAME, render_timer(config.interval_minutes))
    for step, parts in (("daemon-reload", ["systemctl", "--user", "daemon-reload"]),
                        ("enabling the timer", ["systemctl", "--user", "enable", "--now", TIMER_NAME])):
        try:
            _run_checked(runner, parts)
        except TriggerError as error:
            raise TriggerError(f"unit files were written under `{unit_dir}` but {step} failed: {error}. "
                               "Retry the install or remove the trigger from Settings.") from None
    return status_at(unit_dir, runner)


def remove_at(unit_dir: Path, runner: CommandRunner) -> dict:
    """Disable and delete both units. Safe when nothing is installed or systemd is gone."""
    service_path = Path(unit_dir) / SERVICE_NAME
    timer_path = Path(unit_dir) / TIMER_NAME
    if service_path.exists() or timer_path.exists():
        available, _ = _probe(runner)
        if available:
            try:
                _run_checked(runner, ["systemctl", "--user", "disable", "--now", TIMER_NAME])
            except TriggerError as error:
                raise TriggerError(f"could not stop timer; unit files retained: {error}") from None
        for path in (timer_path, service_path):
            if path.exists():
                try:
                    path.unlink()
                except OSError as error:
                    raise TriggerError(f"could not remove `{path}`: {_os(error)}") from None
        if available:
            _run_checked(runner, ["systemctl", "--user", "daemon-reload"])
    return status_at(unit_dir, runner)


def _unavailable_status(detail: str) -> dict:
    return {"available": False, "installed": False, "enabled": False, "active": False,
            "service_path": "", "timer_path": "", "exec_start": None, "detail": detail}


def status() -> dict:
    try:
        unit_dir = systemd_user_unit_dir()
    except TriggerError as error:
        return _unavailable_status(str(error))
    return status_at(unit_dir, RUNNER)


def install(ca_bin: str | None, interval_minutes: int, workspace: str) -> dict:
    """``settings_schedule_trigger_install``: the hub home is this server's data root."""
    workspace = workspace.strip()
    if not workspace:
        raise TriggerError("Select an absolute workspace before installing the trigger")
    config = TriggerConfig(resolve_ca_binary(ca_bin), str(paths.data_root()), workspace, interval_minutes)
    return install_at(systemd_user_unit_dir(), config, RUNNER)


def remove() -> dict:
    return remove_at(systemd_user_unit_dir(), RUNNER)
