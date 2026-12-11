"""Activity view and task timeline (``store/activity/``), read only.

``get_activity_view`` rolls tasks, work sessions and the remaining audit rows up into one
item each, newest first. ``get_task_timeline`` lists one task's creation, steps, messages,
wakes and matching audit rows in timestamp order. Timestamps compare as strings, as in Rust.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import PurePosixPath

from src.agents.store.audit import list_audit_events
from src.agents.store.clock import Rfc3339Error, now_rfc3339, parse_rfc3339
from src.agents.store.errors import not_found
from src.agents.store.hub import Hub
from src.agents.store.tasks import get_task, list_tasks
from src.agents.store.tasks_borrowed import _borrowed_list_work_sessions
from src.agents.store.tasks_steps import TERMINAL, INTERRUPTED, try_status, workflow_stages
from src.agents.store.text import eq_ignore_ascii_case, trim

ACTIVE = frozenset({"pending", "running", "input_required", "auth_required"})
_META_TEXT = ("exe", "attribution", "agent", "task_id", "session_id", "work_session_id")


# ---------------------------------------------------------------------------- helpers


def rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``, and drop a ``\\r`` that ends a line before it."""
    if not text:
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        parts.pop()
        return [p[:-1] if p.endswith("\r") else p for p in parts]
    return [p[:-1] if p.endswith("\r") else p for p in parts[:-1]] + parts[-1:]


# char::is_whitespace (Unicode White_Space). Python's str.split() also splits on \x1c-\x1f.
_RUST_WHITESPACE = frozenset(
    "\t\n\x0b\x0c\r \x85\xa0\u1680\u2028\u2029\u202f\u205f\u3000"
    + "".join(chr(c) for c in range(0x2000, 0x200B))
)


def _split_whitespace(text: str) -> list[str]:
    """``str::split_whitespace``."""
    parts, current = [], []
    for ch in text:
        if ch in _RUST_WHITESPACE:
            if current:
                parts.append("".join(current))
                current = []
        else:
            current.append(ch)
    if current:
        parts.append("".join(current))
    return parts


def parse_process_meta(process_json: str) -> dict:
    """``ProcessJsonMeta``: every field None unless the JSON is an object of the right types."""
    empty = {key: None for key in ("cmdline", *_META_TEXT)}
    try:
        value = json.loads(process_json)
    except ValueError:
        return empty
    if not isinstance(value, dict):
        return empty
    for key in _META_TEXT:
        if value.get(key) is not None and not isinstance(value[key], str):
            return empty
    return {"cmdline": value.get("cmdline"), **{key: value.get(key) for key in _META_TEXT}}


def _slice_session_id(meta: dict) -> str | None:
    return meta["work_session_id"] or meta["session_id"] or None


def parse_cmdline(value: object) -> list[str]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    if isinstance(value, str):
        return _split_whitespace(value)
    return []


def extract_commands_from_text(text: str, out: list[dict], timestamp: str) -> None:
    """``$ cmd`` lines, and ``> cargo|git|npm ...`` lines, as capture commands (deduped by text)."""
    for line in rust_lines(text):
        stripped = trim(line)
        command = None
        if stripped.startswith("$ "):
            command = trim(stripped[2:])
        elif stripped.startswith("> "):
            inner = trim(stripped[2:])
            if inner.startswith(("cargo ", "git ", "npm ")):
                command = inner
        if command and not any(existing["raw"] == command for existing in out):
            out.append({
                "cmdline": _split_whitespace(command),
                "raw": command,
                "exe": None,
                "observed_at": timestamp,
                "attribution": None,
                "source": "capture",
            })


def workspace_paths_overlap(left: str, right: str) -> bool:
    """Either path is the other or its child, component by component."""

    def normalized(path: str) -> str:
        return path if path == "/" else path.rstrip("/\\")

    def same_or_child(path: str, root: str) -> bool:
        return path == root or root == "/" or (path.startswith(root) and path[len(root):][:1] in ("/", "\\"))

    left, right = normalized(left), normalized(right)
    return same_or_child(left, right) or same_or_child(right, left)


def _file_touch(audit: dict) -> dict:
    return {
        "path": audit["path"],
        "operation": audit["operation"],
        "observed_at": audit["observed_at"],
        "content_hash": audit["content_hash"],
        "status": audit["status"],
    }


def _audit_command(audit: dict, meta: dict) -> dict | None:
    cmdline = parse_cmdline(meta["cmdline"]) if meta["cmdline"] is not None else []
    if not cmdline and meta["exe"] is None:
        return None
    return {
        "cmdline": cmdline,
        "raw": " ".join(cmdline) if cmdline else (meta["exe"] or ""),
        "exe": meta["exe"],
        "observed_at": audit["observed_at"],
        "attribution": meta["agent"] if meta["agent"] is not None else meta["attribution"],
        "source": "audit",
    }


def _item(
    item_id: str, kind: str, title: str, status: str, workspace: str | None, started: str, updated: str,
    agents: list[str], commands: list[dict], files: list[dict], messages: int, captures: int,
) -> dict:
    return {
        "id": item_id,
        "kind": kind,
        "title": title,
        "status": status,
        "workspace_path": workspace,
        "started_at": started,
        "updated_at": updated,
        "agents": agents,
        "commands": commands,
        "files": files,
        "message_count": messages,
        "capture_count": captures,
    }


# ---------------------------------------------------------------------------- activity view


def _task_items(hub: Hub, flt: dict, audits: list[dict], matches, matched: set[str]) -> list[dict]:
    items = []
    for task in list_tasks(hub):
        since, until, ws = flt.get("since"), flt.get("until"), flt.get("workspace_path")
        if since is not None and task["updated_at"] < since and task["created_at"] < since:
            continue
        if until is not None and task["created_at"] > until:
            continue
        if ws is not None and not (task["workspace_path"] is not None and workspace_paths_overlap(task["workspace_path"], ws)):
            continue
        agents = {s["agent"] for s in task["steps"] if trim(s["agent"])}
        agents.update(task["open_agents"])
        agents.update(task["pending_agents"])
        count = 0
        commands: list[dict] = []
        for from_a, to_a, body in hub.conn.execute(
            "SELECT from_agent, to_agent, body FROM messages WHERE task_id = ?", (task["id"],)
        ).fetchall():
            count += 1
            if trim(from_a) and from_a != "human":
                agents.add(from_a)
            if trim(to_a) and to_a != "team" and not to_a.startswith("session:"):
                agents.add(to_a)
            extract_commands_from_text(body, commands, task["created_at"])
        for (target,) in hub.conn.execute(
            "SELECT target_agent FROM wake_requests WHERE reason LIKE ?", (f"%task {task['id']}%",)
        ).fetchall():
            agents.add(target)
        names = sorted(agents)
        if not matches(names):
            continue
        files = []
        active = task["status"] in ACTIVE
        for audit in audits:
            meta = parse_process_meta(audit["process_json"])
            explicit = meta["task_id"] == task["id"]
            ws_match = task["workspace_path"] is not None and workspace_paths_overlap(task["workspace_path"], audit["root_path"])
            time_match = audit["observed_at"] >= task["created_at"] and (active or audit["observed_at"] <= task["updated_at"])
            if explicit or (ws_match and time_match):
                matched.add(audit["id"])
                files.append(_file_touch(audit))
                command = _audit_command(audit, meta)
                if command is not None:
                    commands.append(command)
        items.append(_item(
            task["id"], "task", task["title"], task["status"], task["workspace_path"], task["created_at"],
            task["updated_at"], names, commands, files, count, 0,
        ))
    return items


def _session_items(hub: Hub, flt: dict, audits: list[dict], matches, matched: set[str]) -> list[dict]:
    items = []
    for session in _borrowed_list_work_sessions(hub):
        since, until, ws = flt.get("since"), flt.get("until"), flt.get("workspace_path")
        if since is not None and session["created_at"] < since:
            continue
        if until is not None and session["created_at"] > until:
            continue
        agents = set(session["member_ids"])
        captures = 0
        commands: list[dict] = []
        latest = session["created_at"]
        for _id, _harness, agent_id, body, created_at in hub.conn.execute(
            "SELECT id, harness, agent_id, body, created_at FROM harness_captures WHERE session_id = ?",
            (session["id"],),
        ).fetchall():
            captures += 1
            if trim(agent_id):
                agents.add(agent_id)
            if created_at > latest:
                latest = created_at
            extract_commands_from_text(body, commands, created_at)
        count = 0
        for from_a, _to_a, body, created_at in hub.conn.execute(
            "SELECT from_agent, to_agent, body, created_at FROM messages WHERE to_agent = ? OR subject LIKE ?",
            (f"session:{session['id']}", f"channel:session:{session['id']}%"),
        ).fetchall():
            count += 1
            if trim(from_a) and from_a != "human":
                agents.add(from_a)
            if created_at > latest:
                latest = created_at
            extract_commands_from_text(body, commands, created_at)
        names = sorted(agents)
        if not matches(names):
            continue
        session_ws = None
        if session["workspace_id"] is not None:
            row = hub.conn.execute("SELECT path FROM workspaces WHERE id = ?", (session["workspace_id"],)).fetchone()
            session_ws = None if row is None else row[0]
        if ws is not None and not (session_ws is not None and workspace_paths_overlap(session_ws, ws)):
            continue
        files = []
        for audit in audits:
            meta = parse_process_meta(audit["process_json"])
            explicit = _slice_session_id(meta) == session["id"]
            ws_match = session_ws is not None and workspace_paths_overlap(session_ws, audit["root_path"])
            if explicit or (ws_match and audit["observed_at"] >= session["created_at"]):
                matched.add(audit["id"])
                files.append(_file_touch(audit))
                command = _audit_command(audit, meta)
                if command is not None:
                    commands.append(command)
        items.append(_item(
            session["id"], "work_session", session["name"], "active", session_ws, session["created_at"], latest,
            names, commands, files, count, captures,
        ))
    return items


def _workspace_items(flt: dict, audits: list[dict], matches, matched: set[str]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for audit in audits:
        if audit["id"] not in matched and audit["root_path"] != "settings":
            groups.setdefault(audit["root_path"], []).append(audit)
    items = []
    for root, events in groups.items():
        if flt.get("workspace_path") is not None and not workspace_paths_overlap(root, flt["workspace_path"]):
            continue
        files, commands, agents = [], [], set()
        first, last = now_rfc3339(), ""
        for audit in events:
            first = min(first, audit["observed_at"])
            last = max(last, audit["observed_at"])
            meta = parse_process_meta(audit["process_json"])
            if meta["agent"] is not None:
                agents.add(meta["agent"])
            files.append(_file_touch(audit))
            command = _audit_command(audit, meta)
            if command is not None:
                commands.append(command)
        names = sorted(agents)
        if not matches(names):
            continue
        name = PurePosixPath(root).name
        if name in ("", ".."):
            name = root
        items.append(_item(
            f"workspace:{root}", "workspace", f"Direct Workspace Activity ({name})", "observed", root, first, last,
            names, commands, files, 0, 0,
        ))
    return items


def get_activity_view(hub: Hub, flt: dict) -> list[dict]:
    """Tasks, work sessions and unmatched audit roots as activity items, newest first.

    ``flt`` holds ``agent``, ``since``, ``until``, ``kind`` (``all``, ``task``,
    ``work_session`` or ``workspace``), ``workspace_path`` and ``limit``; each may be None.
    """
    audits = list_audit_events(hub.conn)
    agent = trim(flt["agent"]) if flt.get("agent") is not None else ""

    def matches(names: list[str]) -> bool:
        return not agent or any(eq_ignore_ascii_case(name, agent) for name in names)

    kind = trim(flt["kind"]) if flt.get("kind") is not None else "all"
    matched: set[str] = set()
    items: list[dict] = []
    if kind in ("all", "task"):
        items.extend(_task_items(hub, flt, audits, matches, matched))
    if kind in ("all", "work_session"):
        items.extend(_session_items(hub, flt, audits, matches, matched))
    if kind in ("all", "workspace"):
        items.extend(_workspace_items(flt, audits, matches, matched))
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    limit = flt.get("limit")
    return items[:limit] if limit is not None else items


# ---------------------------------------------------------------------------- task timeline


def _task_status_event(status: str) -> str:
    parsed = try_status(status)
    if parsed == "pending":
        return "pending"
    if parsed == "done":
        return "completed"
    if parsed in ("failed", "cancelled"):
        return "failed"
    if parsed in INTERRUPTED:
        return "paused"
    return "in_progress"


def _workflow_step_status(task: dict, stages: list[list[int]], step_idx: int, agent: str) -> str:
    stage = next((i for i, group in enumerate(stages) if step_idx in group), step_idx)
    if stage < task["step_index"]:
        return "completed"
    if stage > task["step_index"]:
        return "pending"
    if task["open_agents"] or task["pending_agents"]:
        if agent in task["open_agents"]:
            return _task_status_event(task["status"])
        if agent in task["pending_agents"]:
            parsed = try_status(task["status"])
            if parsed == "done":
                return "completed"
            if parsed in ("failed", "cancelled"):
                return "failed"
            return "pending"
        return "completed"
    return _task_status_event(task["status"])


def _wake_event_status(status: str) -> str:
    if status in ("delivered", "completed", "resolved"):
        return "completed"
    if status in ("cancelled", "failed", "rejected"):
        return "failed"
    return "paused" if status == "pending" else "in_progress"


def _ts_seconds(text: str) -> int | None:
    try:
        return parse_rfc3339(text) // 1_000_000_000
    except Rfc3339Error:
        pass
    try:
        naive = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return int(naive.replace(tzinfo=timezone.utc).timestamp())


def _event(
    event_id: str, task_id: str, timestamp: str, event_type: str, actor: str, target: str | None, summary: str,
    detail: str | None, status: str, step_index: int | None, metadata: dict,
) -> dict:
    return {
        "id": event_id,
        "task_id": task_id,
        "timestamp": timestamp,
        "event_type": event_type,
        "actor": actor,
        "target": target,
        "summary": summary,
        "detail": detail,
        "status": status,
        "step_index": step_index,
        "metadata": metadata,
    }


def _audit_event_kind(audit: dict, meta: dict) -> tuple[str, str, str]:
    op, status = audit["operation"], audit["status"]
    if op.startswith("os_tool."):
        cmdline = meta["cmdline"]
        command = (
            " ".join(s for s in cmdline if isinstance(s, str)) if isinstance(cmdline, list) else audit["path"]
        )
        state = "failed" if status in ("denied", "quarantined") else "paused" if status == "pending" else "completed"
        return "tool", state, f"Tool execution: {command}"
    if op.startswith("file."):
        return "file", "completed", f"File {op}: {audit['path']}"
    if op.startswith("provider."):
        return "provider_call", "completed", f"Model inference: {audit['path']}"
    if op.startswith(("guardrail.", "gate.")):
        return "gate", "failed" if status == "denied" else "completed", f"Gate: {op}"
    state = "paused" if "paused" in op else "failed" if "failed" in op else "completed"
    return "transition", state, f"Transition: {op}"


def get_task_timeline(hub: Hub, task_id: str) -> dict:
    """One task's events in timestamp order, with who was involved and how it ended."""
    task = get_task(hub, task_id)
    if task is None:
        raise not_found(f"task not found: {task_id}")
    events: list[dict] = []
    failure_reason: str | None = None
    creator = task["steps"][0]["agent"] if task["steps"] else "orchestrator"
    involved = {creator}
    events.append(_event(
        f"evt-create-{task['id']}", task["id"], task["created_at"], "task_created", creator, None,
        f"Task created: {task['title']}", task["workspace_path"], "completed", 0,
        {"max_parallel": task["max_parallel"], "require_human_approval": task["require_human_approval"]},
    ))
    stages = workflow_stages(task["steps"])
    for idx, step in enumerate(task["steps"]):
        involved.add(step["agent"])
        detail = f"Instruction: {step['instruction']}"
        if step["parallel_group"] is not None:
            detail += f" [parallel group: {step['parallel_group']}]"
        if step["peer"] is not None:
            detail += f" [peer: {step['peer']}]"
        events.append(_event(
            f"evt-step-{task['id']}-{idx}", task["id"], task["created_at"] if idx == 0 else task["updated_at"],
            "workflow_step", step["agent"], None,
            f"Step {idx + 1}: {step['role'] if step['role'] is not None else step['agent']}", detail,
            _workflow_step_status(task, stages, idx, step["agent"]), idx,
            {
                "role": step["role"],
                "max_retries": step["max_retries"],
                "branch": step.get("branch"),
                "handoff_metadata": step["handoff_metadata"],
            },
        ))
    for m_id, from_a, to_a, body, created_at, kind, status, subject in hub.conn.execute(
        "SELECT id, from_agent, to_agent, body, created_at, kind, status, subject"
        " FROM messages WHERE task_id = ? ORDER BY created_at ASC",
        (task["id"],),
    ).fetchall():
        if from_a and from_a != "human":
            involved.add(from_a)
        if to_a and to_a != "team" and not to_a.startswith("session:"):
            involved.add(to_a)
        if kind == "handoff":
            event_type, state = "handoff", "failed" if status == "failed" else "completed"
            summary = f"Handoff: {from_a} -> {to_a}"
        elif to_a == "human" or kind == "ask_user":
            event_type, state = "gate", "completed" if status == "delivered" else "paused"
            summary = f"Human Gate: input requested by {from_a}"
        else:
            lines = rust_lines(body)
            event_type, state = "message", "completed"
            summary = f"{from_a} -> {to_a}: {trim(lines[0]) if lines else ''}"
        events.append(_event(
            f"evt-msg-{m_id}", task["id"], created_at, event_type, from_a, to_a, summary, body, state, None,
            {"kind": kind, "status": status, "subject": subject},
        ))
    for w_id, target, reason, status, gate, created_at in hub.conn.execute(
        "SELECT id, target_agent, reason, status, requires_human_gate, created_at FROM wake_requests"
        " WHERE reason LIKE ? OR message_id IN (SELECT id FROM messages WHERE task_id = ?) ORDER BY created_at ASC",
        (f"%task {task['id']}%", task["id"]),
    ).fetchall():
        involved.add(target)
        reason_text = reason if reason is not None else "task execution"
        events.append(_event(
            f"evt-wake-{w_id}", task["id"], created_at, "wake", "hub", target, f"Wake requested for {target}",
            f"Reason: {reason_text}{' [Requires human gate]' if gate == 1 else ''}", _wake_event_status(status), None,
            {"reason": reason_text, "status": status, "requires_human_gate": gate == 1},
        ))
    for audit in list_audit_events(hub.conn):
        meta = parse_process_meta(audit["process_json"])
        if meta["task_id"] != task["id"] and task["id"] not in audit["process_json"]:
            continue
        actor = "system"
        if meta["agent"] is not None:
            actor = meta["agent"]
        elif meta["attribution"] is not None:
            actor = meta["attribution"]
        involved.add(actor)
        event_type, state, summary = _audit_event_kind(audit, meta)
        if state == "failed" and failure_reason is None:
            failure_reason = summary
        events.append(_event(
            f"evt-audit-{audit['id']}", task["id"], audit["observed_at"], event_type, actor, None, summary,
            f"Operation: {audit['operation']} | Path: {audit['path']}", state, None,
            {"operation": audit["operation"], "status": audit["status"], "event_hash": audit["event_hash"]},
        ))
    events.sort(key=lambda event: event["timestamp"])
    start, end = _ts_seconds(task["created_at"]), _ts_seconds(task["updated_at"])
    duration = float(end - start) if start is not None and end is not None and end >= start else None
    parsed = try_status(task["status"])
    if task["status"] == "failed" and failure_reason is None:
        failure_reason = "Task terminated in failed status"
    return {
        "task": task,
        "events": events,
        "involved_agents": sorted(involved),
        "duration_seconds": duration,
        "status": task["status"],
        "failure_reason": failure_reason,
        "is_paused": parsed not in TERMINAL and parsed in INTERRUPTED,
    }
