"""Install the real function behind each seam while control serves (lane WIRE-SEAMS).

The port lanes were built against seams: injectable functions that default to ``JobError`` 501
``not ported yet: <name>`` while tests pass fakes. Their owners are ported now, so a serving control
must use them. ``install`` is a ``src.agents.lifecycle`` start hook (``routes/run.py`` imports this
module, and the server imports every route family before it builds its table); ``uninstall`` is the
stop hook.

Rules, so a test can still patch any seam:

* a seam is replaced only while it is still its own stub (never over a fake), and restored on stop
  only if it is still what this module installed;
* nothing outside a serving control changes, so the tests that pin the 501 defaults still see them.

What is wired here, by seam home:

| Seam | Real function |
| --- | --- |
| ``harness/bridges.py`` ``latest_*_session_id``, ``vibe_logs_root``, ``kill_managed_agy_process`` | ``harness/session_discovery.py`` |
| ``harness/bridges.py`` ``deliver_{vibe,qwen,muse,hermes,kimi,claude}_task`` | ``harness/deliver_managed.py`` |
| ``harness/bridges.py`` ``start_{hermes,kimi}_managed_harness`` | ``harness/start_managed.py`` |
| ``harness/bridges.py`` ``start_{cursor,gemini}_managed_harness``, ``deliver_cursor_task`` | ``harness/stream_workers.py`` |
| ``harness/bridges.py`` ``deliver_grok_task`` | ``harness/grok_deliver.py`` |
| ``harness/capture/seams.py`` registrations, disk-id helpers, process list | ``store/harness_sessions.py``, ``harness/{spawn,qwen_spawn,vibe_spawn}.py``, ``workspace/processes.py`` |
| ``agent/memory_recall.RECALL`` | ``memory_recall.search_memories_for_workspace_recall`` |
| ``store/schedule_gate.OS_TOOL_SUBMIT`` | ``schedule_gate.os_tool_submit`` (``os_tool.submit``) |
| ``store/tasks_branch`` gate evaluator | ``schedule_gate.evaluate_gate_subject`` |
| ``memory/consolidation`` summarizer | ``agent/llm_seam.summarizer`` (the LLM client) |
| ``routes/schedule.QUOTA_PROBE`` | ``providers/quotas.probe_agent_quota`` |

Already wired by their own modules and only checked by ``test/seam_audit.py``: the LLM client
(``agent/llm_seam.PortedClient`` imports ``src.agents.llm``), ``mcp_config/seams.py`` (imports its
owners when called) and ``llm.llm._attached_endpoint`` (``endpoint_link`` start hook).
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from src.agents import lifecycle

_lock = threading.Lock()
# (owner, attribute, installed, replaced stub); (dict, key, installed, None) for the capture table.
_attrs: list[tuple[object, str, object, object]] = []
_items: list[tuple[dict, str, object]] = []
_depth = 0  # servers up: the hooks are process-wide, so the last one to stop restores the stubs


def _install_attr(owner: object, attr: str, ours: object, is_stub: Callable[[object], bool]) -> None:
    current = getattr(owner, attr)
    if is_stub(current):
        setattr(owner, attr, ours)
        _attrs.append((owner, attr, ours, current))


def _install_item(table: dict, key: str, ours: object) -> None:
    if key not in table:
        table[key] = ours
        _items.append((table, key, ours))


def live_quota_probe(agent_id: str) -> dict:
    """The schedule poller's probe: one provider's quota by agent id. A failing probe is an
    ``unavailable`` row (no pause), as in Rust, where the probe returns a value."""
    from src.agents.providers.deps import Deps
    from src.agents.providers.model import unavailable_quota
    from src.agents.providers.quotas import probe_agent_quota

    deps = Deps.live()
    try:
        return probe_agent_quota(deps, agent_id)
    except Exception as err:  # noqa: BLE001 — a probe never stops the tick
        return unavailable_quota(agent_id, "unknown", agent_id, f"quota probe failed: {err}", deps.now())


def _bridges() -> None:
    from src.agents.harness import (
        bridges, deliver_managed, grok_deliver, session_discovery, start_managed, stream_workers,
    )

    for name in session_discovery.NAMES:
        _install_attr(bridges, name, getattr(session_discovery, name), lambda cur: cur in bridges._STUBS)  # noqa: SLF001
    for module in (deliver_managed, start_managed, stream_workers, grok_deliver):
        for name in module.NAMES:
            _install_attr(bridges, name, getattr(module, name), lambda cur: cur in bridges._STUBS)  # noqa: SLF001


def _capture() -> None:
    from src.agents.harness import qwen_spawn, spawn, vibe_spawn
    from src.agents.harness.capture import seams
    from src.agents.store import harness_sessions
    from src.agents.workspace import processes

    for name, owner in (
        ("register_harness_session", harness_sessions.register_harness_session),
        ("register_managed_harness_session", harness_sessions.register_managed_harness_session),
        ("muse_disk_session_id", spawn.muse_disk_session_id),
        ("qwen_disk_session_id", qwen_spawn.qwen_disk_session_id),
        ("vibe_disk_session_id", vibe_spawn.vibe_disk_session_id),
        ("list_process_lines", processes.proc_process_lines),
    ):
        _install_item(seams.WIRED, name, owner)


def _agents() -> None:
    from src.agents.agent import llm_seam, memory_recall
    from src.agents.memory import consolidation
    from src.agents.routes import schedule
    from src.agents.store import schedule_gate, schedule_tick, tasks_branch

    _install_attr(memory_recall, "RECALL", memory_recall.search_memories_for_workspace_recall,
                  lambda cur: cur is memory_recall.unported_recall)
    _install_attr(schedule_gate, "OS_TOOL_SUBMIT", schedule_gate.os_tool_submit, lambda cur: cur is None)
    _install_attr(tasks_branch, "_gate_evaluator", schedule_gate.evaluate_gate_subject, lambda cur: cur is None)
    _install_attr(consolidation, "_summarizer", llm_seam.summarizer, lambda cur: cur is consolidation._no_client)  # noqa: SLF001
    _install_attr(schedule, "QUOTA_PROBE", live_quota_probe, lambda cur: cur is schedule_tick.unported_quota_probe)


def install() -> None:
    """Wire every seam still on its stub. Safe to call twice; each call pairs with one ``uninstall``."""
    global _depth
    with _lock:
        _depth += 1
        _bridges()
        _capture()
        _agents()


def uninstall() -> None:
    """Put each stub back, unless something else has replaced what ``install`` put there. With
    two servers in one process the stubs come back when the last one stops."""
    global _depth
    with _lock:
        _depth = max(_depth - 1, 0)
        if _depth:
            return
        while _attrs:
            owner, attr, ours, stub = _attrs.pop()
            if getattr(owner, attr) is ours:
                setattr(owner, attr, stub)
        while _items:
            table, key, ours = _items.pop()
            if table.get(key) is ours:
                del table[key]


lifecycle.on_start(install)
lifecycle.on_stop(uninstall)
