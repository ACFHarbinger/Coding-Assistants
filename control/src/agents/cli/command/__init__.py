"""``command/mod.rs``: open the hub and run one subcommand.

``preflight`` never opens the hub (it is read-only). Every other command opens ``<home>/hub.db``
first, creating it as ``HubStore::open`` does; ``tui`` then hands the terminal to the TUI binary.
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
from typing import Iterator

from src.agents import paths
from src.agents.cli import clap
from src.agents.cli.dirs import create_dir_all
from src.agents.cli.errors import os_error_text
from src.agents.cli.main import Io
from src.agents.cli.output import print_pretty, println
from src.agents.store import open_hub
from src.agents.store.errors import StoreError

_default_hub_home: Path | None = None
_UNSET = object()
_caller_ca_home: object = _UNSET  # CA_HOME before ``run`` pointed it at the hub; None if unset


def default_hub_home() -> Path:
    """``hub::default_hub_home()``: the data root from ``CA_HOME`` as the process had it, never ``--home``.

    ``run`` points ``CA_HOME`` at the resolved home while a command runs; this is the value from before.
    """
    return _default_hub_home if _default_hub_home is not None else paths.data_root()


@contextlib.contextmanager
def caller_ca_home() -> Iterator[None]:
    """Run a block with ``CA_HOME`` as the caller had it, not ``--home``.

    For readers that Rust roots at ``default_hub_home()`` rather than the store, e.g. the file
    secret backend (``secret/file_backend.rs``) behind the Telegram and Discord token.
    """
    if _caller_ca_home is _UNSET:
        yield
        return
    during = os.environ.get("CA_HOME")
    _set_ca_home(_caller_ca_home)
    try:
        yield
    finally:
        _set_ca_home(during)


def _set_ca_home(value: object) -> None:
    if value is None:
        os.environ.pop("CA_HOME", None)
    else:
        os.environ["CA_HOME"] = str(value)


def ca_home_value(home: Path) -> str:
    """The ``CA_HOME`` spelling that names ``home`` for readers of ``paths.data_root()``.

    ``data_root()`` strips the value (Rust's ``default_hub_home`` trims too), but ``--home``
    is used as typed, so a home with outer whitespace (`` x ``, a blank one) is spelled
    ``./ x /``: same directory, nothing to strip. Rust keeps those readers under the store's
    own directory.
    """
    raw = os.fspath(home)
    if raw == raw.strip():
        return raw
    return ("" if raw.startswith("/") else "./") + raw + "/"


def _create_home(home: Path) -> None:
    """``HubStore::open``'s first step, ``fs::create_dir_all(&data_dir)?``, on the text as given."""
    try:
        create_dir_all(os.fsencode(os.fspath(home)))
    except OSError as exc:
        raise StoreError("io", os_error_text(exc)) from exc


def run(matches: clap.Matches, home: Path, io: Io) -> None:
    global _default_hub_home, _caller_ca_home
    name, sub = matches.subcommand
    if name == "preflight":
        from src.agents.cli import preflight

        preflight.run(home, sub.get("workspace"), sub.get("session"), bool(sub.get("json")), io)
        return
    if name == "tui":
        from src.agents.cli.command import tui_command

        _create_home(home)
        with open_hub(home):  # HubStore::open(&home)? runs before the Tui arm in Rust
            pass
        # Always the resolved home: with neither --home nor CA_HOME the Python fallback
        # ($ROGUE_PLAY_DATA/ca) differs from the TUI's own default, so name it.
        tui_command.run(os.fspath(home), sub, io)
        return
    # Workers, settings and the sync drive read the data root from CA_HOME, as Rust's do from
    # the store's own directory; point them at this hub.
    # This is process-global: ``main`` is a one-shot CLI entry, not for the server's threads.
    previous = os.environ.get("CA_HOME")
    _default_hub_home = paths.data_root()
    _caller_ca_home = previous
    os.environ["CA_HOME"] = ca_home_value(home)
    try:
        _create_home(home)
        with open_hub(home) as hub, contextlib.ExitStack() as cleanup:
            if name == "task" or (name == "msg" and sub.subcommand and sub.subcommand[1].get("dispatch")):
                from src.agents import seam_wiring

                cleanup.callback(seam_wiring.uninstall)
                seam_wiring.install()
            # HubStore keeps the PathBuf it was opened with; open_hub normalises (./h/ -> h),
            # and Rust stores and prints data_dir as given (audit root_path, journal paths).
            hub.data_dir = home
            _dispatch(name, sub, hub, home, io)
    finally:
        _default_hub_home = None
        _caller_ca_home = _UNSET
        _set_ca_home(previous)


def _dispatch(name: str, sub: clap.Matches, hub, home: Path, io: Io) -> None:
    if name == "init":
        println(io.stdout, f"initialized hub at {home}")  # store.data_dir(): the home as given
    elif name == "agents":
        from src.agents.store.agents import list_agents

        print_pretty(io.stdout, list_agents(hub))
    elif name == "export-markdown":
        from src.agents.cli.command import core

        core.export_markdown(hub, sub, io)
    else:
        module = _MODULES[name]
        module_name, func = module
        mod = __import__(f"src.agents.cli.{module_name}", fromlist=[func])
        getattr(mod, func)(hub, home, sub.subcommand or (name, sub), io)


_MODULES = {
    "memory": ("command.memory", "run"),
    "msg": ("command.msg", "run"),
    "review": ("command.review", "run"),
    "wake": ("command.core", "wake"),
    "journal": ("command.core", "journal"),
    "task": ("command.core", "task"),
    "budget": ("command.core", "budget"),
    "audit": ("command.core", "audit"),
    "agent": ("agent", "run"),
    "inbox": ("inbox", "run"),
    "harness": ("command.harness", "run"),
    "shutdown": ("command.shutdown", "run"),
    "telegram": ("command.telegram", "run"),
    "discord": ("command.discord", "run"),
    "sync": ("command.sync", "run"),
    "tool": ("command.tool", "run"),
    "schedule": ("command.schedule", "run"),
    "guardrail": ("command.guardrail", "run"),
}
