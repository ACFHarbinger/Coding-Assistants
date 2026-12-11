"""Nested sub-workflows (``store/tasks/sub_workflow.rs``).

A step with ``sub_task_id`` runs that child task instead of a handoff and a wake. While the
child is not done, the parent's ``open_agents`` holds the marker ``\\x1fsub:<child id>`` (the
unit separator keeps it from ever being a roster id). When the child finishes the parent
moves on; when it fails or is cancelled the parent fails.
"""

from __future__ import annotations

import threading

from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.tasks_steps import TERMINAL, parse_status, sub_task_ref, try_status, workflow_stages

SUB_WAIT_PREFIX = "\x1fsub:"
SUB_DISPATCH_TOKEN = "\x1fsub-workflow"
MAX_SUB_LINKS = 8

_depth = threading.local()


def _tasks():
    from src.agents.store import tasks

    return tasks


def _is_sub_wait(agent: str) -> bool:
    return agent.startswith(SUB_WAIT_PREFIX)


def current_sub_ids(task: dict) -> list[str]:
    stages = workflow_stages(task["steps"])
    index = max(task["step_index"], 0)
    if index >= len(stages):
        return []
    ids: list[str] = []
    for i in stages[index]:
        child = sub_task_ref(task["steps"][i])
        if child is not None and child not in ids:
            ids.append(child)
    return ids


def begin_sub_workflow(hub: Hub, parent_id: str, child_id: str) -> str:
    """Check the wait graph, start a pending child once, and return the no-message token."""
    try:
        _walk_sub_links(hub, parent_id, [])
    except StoreError as err:
        if err.kind != "invalid":
            raise
        _fail_parent(hub, parent_id)
        raise
    child = _tasks().get_task(hub, child_id)
    if child is None:
        raise invalid(f"sub-task {child_id} does not exist")
    if parse_status(child["status"]) == "pending":
        _tasks().advance_task(hub, child_id, "parent", None)
    child = _tasks().must_get_task(hub, child_id)
    if parse_status(child["status"]) in ("failed", "cancelled"):
        _fail_parent(hub, parent_id)
        raise invalid(f"sub-task {child_id} {child['status']}; parent {parent_id} failed")
    return SUB_DISPATCH_TOKEN


def adjusted_sub_wait_sets(
    hub: Hub, task_id: str, status: str, stage_index: int, open_agents: list[str], pending_agents: list[str]
) -> tuple[list[str], list[str]]:
    """Keep a child that is not done visible to ``advance_task`` through its marker."""
    open_agents = list(open_agents)
    pending_agents = list(pending_agents)
    if try_status(status) in TERMINAL:
        return open_agents, pending_agents
    task = _tasks().get_task(hub, task_id)
    if task is None:
        return open_agents, pending_agents
    stages = workflow_stages(task["steps"])
    if not 0 <= stage_index < len(stages):
        return open_agents, pending_agents
    idxs = stages[stage_index]
    sub_steps = [
        (task["steps"][i]["agent"], sub_task_ref(task["steps"][i]))
        for i in idxs
        if sub_task_ref(task["steps"][i]) is not None
    ]
    for agent, child_id in sub_steps:
        still_needed = any(
            task["steps"][i]["agent"] == agent and sub_task_ref(task["steps"][i]) is None for i in idxs
        )
        if not still_needed:
            open_agents = [a for a in open_agents if a != agent]
            pending_agents = [a for a in pending_agents if a != agent]
        marker = f"{SUB_WAIT_PREFIX}{child_id}"
        open_agents = [a for a in open_agents if a != marker]
        pending_agents = [a for a in pending_agents if a != marker]
        child = _tasks().get_task(hub, child_id)
        if child is None or parse_status(child["status"]) != "done":
            open_agents.append(marker)
    return open_agents, pending_agents


def reconcile_sub_workflow_wait(hub: Hub, parent_id: str) -> None:
    """Before ``advance_task`` checks open agents: a done child clears its marker."""
    parent = _tasks().get_task(hub, parent_id)
    if parent is None:
        return
    status = try_status(parent["status"])
    if status is None or status == "pending" or status in TERMINAL:
        return
    child_ids = current_sub_ids(parent)
    if not child_ids:
        return
    for child_id in child_ids:
        child = _tasks().get_task(hub, child_id)
        if child is None:
            _fail_parent(hub, parent_id)
            raise invalid(f"sub-task {child_id} does not exist; parent {parent_id} failed")
        child_status = parse_status(child["status"])
        if child_status in ("failed", "cancelled"):
            _fail_parent(hub, parent_id)
            raise invalid(f"sub-task {child_id} {child['status']}; parent {parent_id} failed")
        if child_status != "done":
            raise invalid(f"waiting on sub-task {child_id}")
    _strip_sub_markers(hub, parent)


def reconcile_after_terminal(hub: Hub, task_id: str) -> None:
    """Parents blocked on ``task_id`` move forward, or fail with it."""
    depth = getattr(_depth, "value", 0)
    if depth >= MAX_SUB_LINKS:
        raise invalid("sub-workflow reconcile depth exceeds 8")
    _depth.value = depth + 1
    try:
        task = _tasks().get_task(hub, task_id)
        if task is None:
            return
        status = try_status(task["status"])
        if status not in TERMINAL:
            return
        for parent_id in _parents_waiting_on(hub, task_id):
            if status == "done":
                _release_parent(hub, parent_id)
            else:
                _fail_parent(hub, parent_id)
    finally:
        _depth.value = depth


def _walk_sub_links(hub: Hub, task_id: str, visiting: list[str]) -> None:
    if task_id in visiting:
        path = f"{' -> '.join(visiting)} -> {task_id}"
        raise invalid(f"sub-workflow cycle: {path}")
    if len(visiting) > MAX_SUB_LINKS:
        raise invalid("sub-workflow depth exceeds 8")
    task = _tasks().get_task(hub, task_id)
    if task is None:
        raise invalid(f"sub-task {task_id} does not exist")
    visiting.append(task_id)
    for step in task["steps"]:
        child = sub_task_ref(step)
        if child is not None:
            _walk_sub_links(hub, child, visiting)
    visiting.pop()


def _parents_waiting_on(hub: Hub, child_id: str) -> list[str]:
    ids = [
        r[0]
        for r in hub.conn.execute(
            "SELECT id FROM tasks WHERE status IN ('running', 'input_required', 'auth_required')"
        ).fetchall()
    ]
    parents = []
    for task_id in ids:
        if task_id == child_id:
            continue
        task = _tasks().get_task(hub, task_id)
        if task is not None and child_id in current_sub_ids(task):
            parents.append(task_id)
    return parents


def _release_parent(hub: Hub, parent_id: str) -> None:
    parent = _tasks().get_task(hub, parent_id)
    if parent is None:
        return
    status = try_status(parent["status"])
    if status is None or status in TERMINAL or status == "pending":
        return
    for child_id in current_sub_ids(parent):
        child = _tasks().get_task(hub, child_id)
        if child is None:
            _fail_parent(hub, parent_id)
            return
        child_status = parse_status(child["status"])
        if child_status in ("failed", "cancelled"):
            _fail_parent(hub, parent_id)
            return
        if child_status != "done":
            return
    if status in ("input_required", "auth_required"):
        return
    blockers = sum(1 for a in parent["open_agents"] if not _is_sub_wait(a)) + sum(
        1 for a in parent["pending_agents"] if not _is_sub_wait(a)
    )
    if blockers > 0:
        return
    _tasks().advance_task(hub, parent_id, "parent", None)


def _strip_sub_markers(hub: Hub, parent: dict) -> None:
    open_agents = [a for a in parent["open_agents"] if not _is_sub_wait(a)]
    pending_agents = [a for a in parent["pending_agents"] if not _is_sub_wait(a)]
    if open_agents == parent["open_agents"] and pending_agents == parent["pending_agents"]:
        return
    _tasks().persist_task_runtime(
        hub, parent["id"], parent["status"], parent["step_index"], parent["last_message_id"],
        parent["output_watermark_id"], parent["attempts"], open_agents, pending_agents,
    )


def _fail_parent(hub: Hub, parent_id: str) -> None:
    parent = _tasks().get_task(hub, parent_id)
    if parent is None or try_status(parent["status"]) in TERMINAL:
        return
    _tasks().persist_task_runtime(
        hub, parent_id, "failed", parent["step_index"], parent["last_message_id"],
        parent["output_watermark_id"], parent["attempts"], [], [],
    )

