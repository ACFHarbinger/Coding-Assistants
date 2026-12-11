"""``command/mod.rs``: open the hub and run one subcommand.

``preflight`` never opens the hub (it is read-only). Every other command opens ``<home>/hub.db``
first, creating it as ``HubStore::open`` does; ``tui`` then hands the terminal to the TUI binary.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.agents import paths
from src.agents.cli import clap
from src.agents.cli.main import Io
from src.agents.cli.output import print_pretty, println
from src.agents.store import open_hub

_default_hub_home: Path | None = None


def default_hub_home() -> Path:
    """``hub::default_hub_home()``: the data root from ``CA_HOME`` as the process had it, never ``--home``.

    ``run`` points ``CA_HOME`` at the resolved home while a command runs; this is the value from before.
    """
    return _default_hub_home if _default_hub_home is not None else paths.data_root()


def run(matches: clap.Matches, home: Path, io: Io) -> None:
    global _default_hub_home
    name, sub = matches.subcommand
    if name == "preflight":
        from src.agents.cli import preflight

        preflight.run(home, sub.get("workspace"), sub.get("session"), bool(sub.get("json")), io)
        return
    if name == "tui":
        from src.agents.cli.command import tui_command

        with open_hub(home):  # HubStore::open(&home)? runs before the Tui arm in Rust
            pass
        tui_command.run(matches.get("home"), sub, io)
        return
    # Workers, settings and the sync drive read the data root from CA_HOME, as Rust's do from
    # the store's own directory; point them at this hub.
    previous = os.environ.get("CA_HOME")
    _default_hub_home = paths.data_root()
    os.environ["CA_HOME"] = str(home)
    try:
        with open_hub(home) as hub:
            _dispatch(name, sub, hub, home, io)
    finally:
        _default_hub_home = None
        if previous is None:
            os.environ.pop("CA_HOME", None)
        else:
            os.environ["CA_HOME"] = previous


def _dispatch(name: str, sub: clap.Matches, hub, home: Path, io: Io) -> None:
    if name == "init":
        println(io.stdout, f"initialized hub at {hub.data_dir}")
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
