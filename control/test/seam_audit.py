"""Measure which seams a running control has wired (lane WIRE-SEAMS).

The port lanes were built against seams: injectable functions whose default says
``not ported yet: <name>`` (``JobError`` 501), with tests passing fakes. Nothing else checked that
a running control has them wired. ``audit()`` starts control with ``serve('127.0.0.1', 0)`` inside
a temp ``CA_HOME`` / ``HOME`` (nothing leaves the machine) and reports, for every seam in the
inventory, whether the function in use is the stub or a real one.

Nothing is called that could do work: a probe reads the seam (identity against its stub, the
owner module resolving, a signature binding), it never runs ``deliver_*`` or ``start_*``.

The inventory has four kinds of seam, found by ``git grep "not ported yet\\|not_ported" control/src``:

* registry stubs: ``harness/bridges.py`` (``require`` also catches adapters whose owner is gone);
* module globals a start hook can set: ``RECALL``, ``OS_TOOL_SUBMIT``, the gate evaluator, the
  attached endpoint, the quota probe, the consolidation summarizer;
* lazy owners: ``mcp_config/seams.py``, the LLM client;
* refusals with no injection point: the Codex merge, remote peer dispatch, episodic consolidation.
"""

from __future__ import annotations

import contextlib
import importlib
import os
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from unittest import mock


@dataclass(frozen=True)
class Seam:
    name: str
    home: str  # the module that owns the stub
    probe: Callable[[], bool]  # True when a real implementation is in use


@dataclass(frozen=True)
class Reading:
    name: str
    home: str
    wired: bool


def _bridges():  # noqa: ANN202
    from src.agents.harness import bridges

    return bridges


def _bridge_stub(name: str) -> Callable[[], bool]:
    def probe() -> bool:
        bridges = _bridges()
        return getattr(bridges, name) not in bridges._STUBS  # noqa: SLF001

    return probe


def _bridge_adapter(name: str) -> Callable[[], bool]:
    def probe() -> bool:
        bridges = _bridges()
        try:
            bridges.require(name)
        except bridges.NotPorted:
            return False
        return True

    return probe


def _capture_seam(field: str, production: Callable[[], object]) -> Callable[[], bool]:
    def probe() -> bool:
        return not getattr(getattr(production().seams, field), "not_ported", False)

    return probe


def _route_capture_context() -> object:
    from src.agents.routes import capture

    return capture.capture_context()


def _channel_capture() -> object:
    return _bridges().channel("audit").capture


def _llm_client() -> bool:
    from src.agents.agent import llm_seam
    from src.shared.errors import JobError

    if not isinstance(llm_seam.client(), llm_seam.PortedClient):
        return False
    try:
        llm_seam.check_wired()
    except JobError:
        return False
    return True


def _global_is_not(module: str, attr: str, stub: str | None, stub_module: str | None = None) -> Callable[[], bool]:
    """True when ``module.attr`` is no longer the stub: another object, or (``stub`` None) not None.
    The stub is ``stub`` in ``stub_module`` (default ``module``)."""

    def probe() -> bool:
        current = getattr(importlib.import_module(module), attr)
        if stub is None:
            return current is not None
        return current is not getattr(importlib.import_module(stub_module or module), stub)

    return probe


def _mcp_owner(attr: str) -> Callable[[], bool]:
    """The lazy default resolves its owner function; an installed replacement is wired too."""

    def probe() -> bool:
        from src.agents.mcp_config import seams

        current = getattr(seams, attr)
        if not getattr(current, "__name__", "").startswith("default_"):
            return True
        target = {"_servers_dir": (seams.CHANNEL_WORKSPACES, "servers_dir"),
                  "_workspace_server_name": (seams.CHANNEL_WORKSPACES, "workspace_server_name"),
                  "_list_process_lines": (seams.PROCESSES, "proc_process_lines")}[attr]
        try:
            return getattr(importlib.import_module(target[0]), target[1], None) is not None
        except ModuleNotFoundError:
            return False

    return probe


def _never() -> bool:
    return False


def _codex_merge() -> bool:
    from src.agents import mcp_config
    from src.shared.errors import JobError

    try:
        mcp_config.render_replacing("codex", [], [], "# existing\n")
    except JobError as err:
        return err.status != 501
    return True


def _episodic_consolidate() -> bool:
    from src.agents.episodic import seams
    from src.shared.errors import JobError

    try:
        seams.consolidate()
    except JobError as err:
        return err.status != 501
    return True


# Bridges that are plain stubs today (``bridges._STUBS``); the test checks this list is complete.
BRIDGE_STUBS = (
    "kill_managed_agy_process",
    "latest_codex_thread_id", "latest_muse_session_id", "latest_cursor_session_id", "latest_vibe_session_id",
    "latest_qwen_session_id", "latest_kimi_session_id", "latest_hermes_session_id",
    "latest_vibe_session_id_from", "vibe_logs_root",
    "deliver_grok_task", "deliver_muse_task", "deliver_gemini_task", "deliver_claude_task", "deliver_codex_task",
    "deliver_cursor_task", "deliver_vibe_task", "deliver_qwen_task", "deliver_kimi_task", "deliver_hermes_task",
    "start_cursor_managed_harness", "start_gemini_managed_harness", "start_kimi_managed_harness",
    "start_hermes_managed_harness",
)
# Bridges that adapt another lane's module (``bridges._ADAPTERS``).
BRIDGE_ADAPTERS = (
    "active_claude_session", "is_channel_session_live", "channel_bridge_pids", "launch_claude_channel_session",
    "grok_leader_status", "active_grok_session_for", "latest_grok_session_id",
)
CAPTURE_FIELDS = (
    "register_harness_session", "register_managed_harness_session", "muse_disk_session_id",
    "qwen_disk_session_id", "vibe_disk_session_id", "list_process_lines",
)

INVENTORY: tuple[Seam, ...] = (
    *(Seam(f"bridges.{name}", "harness/bridges.py", _bridge_stub(name)) for name in BRIDGE_STUBS),
    *(Seam(f"bridges.{name}", "harness/bridges.py", _bridge_adapter(name)) for name in BRIDGE_ADAPTERS),
    *(Seam(f"capture.Seams.{field}", "harness/capture/seams.py", _capture_seam(field, _route_capture_context))
      for field in CAPTURE_FIELDS),
    *(Seam(f"bridges.channel().capture.Seams.{field}", "harness/bridges.py", _capture_seam(field, _channel_capture))
      for field in CAPTURE_FIELDS),
    Seam("llm_seam.PortedClient (chat_completion, is_direct_http_provider)", "agent/llm_seam.py", _llm_client),
    Seam("memory_recall.RECALL", "agent/memory_recall.py",
         _global_is_not("src.agents.agent.memory_recall", "RECALL", "unported_recall")),
    Seam("mcp_config.seams.servers_dir", "mcp_config/seams.py", _mcp_owner("_servers_dir")),
    Seam("mcp_config.seams.workspace_server_name", "mcp_config/seams.py", _mcp_owner("_workspace_server_name")),
    Seam("mcp_config.seams.list_process_lines", "mcp_config/seams.py", _mcp_owner("_list_process_lines")),
    Seam("mcp_config.render (merge into an existing Codex config.toml)", "mcp_config/__init__.py", _codex_merge),
    Seam("tasks.remote_peer_dispatch", "store/tasks.py", _never),
    Seam("tasks_branch gate evaluator", "store/tasks_branch.py",
         _global_is_not("src.agents.store.tasks_branch", "_gate_evaluator", None)),
    Seam("schedule_gate.OS_TOOL_SUBMIT", "store/schedule_gate.py",
         _global_is_not("src.agents.store.schedule_gate", "OS_TOOL_SUBMIT", None)),
    Seam("llm.llm._attached_endpoint", "llm/llm.py",
         _global_is_not("src.agents.llm.llm", "_attached_endpoint", "_attached_endpoint_not_ported")),
    Seam("routes.schedule.QUOTA_PROBE", "routes/schedule.py (store/schedule_tick.py)",
         _global_is_not("src.agents.routes.schedule", "QUOTA_PROBE", "unported_quota_probe",
                        "src.agents.store.schedule_tick")),
    Seam("memory.consolidation summarizer", "memory/consolidation.py",
         _global_is_not("src.agents.memory.consolidation", "_summarizer", "_no_client")),
    Seam("episodic.seams.consolidate", "episodic/seams.py (not edited by this lane)", _episodic_consolidate),
)


@contextlib.contextmanager
def running_control() -> Iterator[object]:
    """A control serving on 127.0.0.1 port 0 over a temp ``CA_HOME`` and ``HOME``."""
    from src.server.serving import serve

    with tempfile.TemporaryDirectory(prefix="ca-seam-audit-") as tmp:
        env = {"CA_HOME": os.path.join(tmp, "ca"), "HOME": os.path.join(tmp, "home"),
               "XDG_DATA_HOME": os.path.join(tmp, "xdg-data"), "XDG_CONFIG_HOME": os.path.join(tmp, "xdg-config")}
        for path in env.values():
            os.makedirs(path)
        with mock.patch.dict(os.environ, env):
            server = serve("127.0.0.1", 0)
            try:
                yield server
            finally:
                server.shutdown()
                server.server_close()


def read(seams: tuple[Seam, ...] = INVENTORY) -> list[Reading]:
    """Each seam's reading right now, in the current process."""
    return [Reading(seam.name, seam.home, bool(seam.probe())) for seam in seams]


def audit() -> list[Reading]:
    """Start control, read every seam while it serves, stop it."""
    with running_control():
        return read()


def main() -> None:
    for reading in audit():
        print(f"{'wired' if reading.wired else 'STUB '}  {reading.name}  ({reading.home})")


if __name__ == "__main__":
    main()
