"""Wake requests and the wake policy (``store/messages/wakes.rs``, ``agents/team.rs``,
``policies/mod.rs``).

A wake is an edge-triggered signal to one agent: a ``wake_requests`` row plus a side-channel
file ``<data dir>/wake/<id>.json`` that file watchers can see while it is pending. The policy
lives in ``meta.wake_policy`` as serde JSON text; ``wakes_serde`` reproduces serde's error
text when that text is corrupt.

Not ported here (lane P7 owns tasks): the task half of ``apply_wake_resolution_to_task``.
``set_wake_status`` calls ``src.agents.store.tasks.apply_wake_resolution_to_task`` when that
module exists; until then a resolution never changes a task.
"""

from __future__ import annotations

import importlib
import json
import uuid
from pathlib import Path

from src.agents.store import sync_lock
from src.agents.store.agents import list_agents, upsert_agent
from src.agents.store.audit import insert_audit_event
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.journal import io_error
from src.agents.store.jsontext import string_text, to_compact, to_fixture_text
from src.agents.store.text import trim
from src.agents.store.wakes_serde import SerdeError, f64_display, parse_bool_struct

PENDING, DELIVERED, CANCELLED = "pending", "delivered", "cancelled"
STATUSES = (PENDING, DELIVERED, CANCELLED)
CHANNELS = ("desktop", "telegram", "discord", "tcp")
POLICY_FIELDS = ("default_requires_human_gate", "allow_auto_wake")
DEFAULT_POLICY = {"default_requires_human_gate": True, "allow_auto_wake": True}

_COLUMNS = "id, target_agent, message_id, reason, status, requires_human_gate, created_at"


def _record(row: tuple) -> dict:
    """``WakeRecord`` in struct field order."""
    return {
        "id": row[0],
        "target_agent": row[1],
        "message_id": row[2],
        "reason": row[3],
        "status": row[4],
        "requires_human_gate": row[5] != 0,
        "created_at": row[6],
    }


def wake_file(data_dir: Path, wake_id: str) -> Path:
    return Path(data_dir) / "wake" / f"{wake_id}.json"


# ---------------------------------------------------------------------------- policy


def get_wake_policy(hub: Hub) -> dict:
    """``get_wake_policy``: the stored policy, or the default when none is stored."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()
    if row is None:
        return dict(DEFAULT_POLICY)
    try:
        return parse_wake_policy(row[0])
    except SerdeError as err:
        raise invalid(f"wake_policy JSON corrupt: {err}") from err


def parse_wake_policy(text: str) -> dict:
    """``serde_json::from_str::<WakePolicy>``; raises ``SerdeError`` with serde's text."""
    return parse_bool_struct(text, "WakePolicy", POLICY_FIELDS)


def policy_json(policy: dict) -> str:
    """``serde_json::to_string(&WakePolicy)``: struct field order, compact."""
    return "{" + ",".join(f"{string_text(k)}:{to_compact(policy[k])}" for k in POLICY_FIELDS) + "}"


def set_wake_policy(hub: Hub, policy: dict) -> dict:
    """Store ``policy`` (both fields required, booleans) and return it."""
    clean = {key: policy[key] for key in POLICY_FIELDS}
    hub.conn.execute(
        "INSERT INTO meta(key, value) VALUES ('wake_policy', ?)"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (policy_json(clean),),
    )
    return clean


# ---------------------------------------------------------------------------- requests


def _borrowed_get_budget(hub: Hub, agent_id: str) -> dict | None:
    """``get_budget`` (lane P7 owns budgets): the agent's budget row, or None."""
    row = hub.conn.execute(
        "SELECT agent_id, limit_units, spent_units, paused, updated_at FROM agent_budgets WHERE agent_id = ?",
        (agent_id,),
    ).fetchone()
    if row is None:
        return None
    return {"agent_id": row[0], "limit_units": float(row[1]), "spent_units": float(row[2]),
            "paused": row[3] != 0, "updated_at": row[4]}


def _borrowed_list_team_members(hub: Hub) -> list[dict]:
    """``list_team_members`` (the messaging lane owns the team): enrolled agents by id."""
    return [agent for agent in list_agents(hub) if agent["team_member"]]


def request_wake(
    hub: Hub,
    target_agent: str,
    reason: str | None,
    message_id: str | None,
    requires_human_gate: bool,
) -> dict:
    """``request_wake``: a pending wake for ``target_agent``, or the matching pending one."""
    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, target_agent, target_agent)
    budget = _borrowed_get_budget(hub, target_agent)
    if budget is not None and budget["paused"]:
        raise invalid(
            f"{target_agent} is budget-paused ({f64_display(budget['spent_units'])}/"
            f"{f64_display(budget['limit_units'])} units spent); "
            "resume_agent() required before new wakes are allowed"
        )
    policy = get_wake_policy(hub)
    if policy["default_requires_human_gate"]:
        requires_human_gate = True
    if not requires_human_gate and not policy["allow_auto_wake"]:
        raise invalid("wake policy forbids auto-wake without human gate")

    # A pending wake is edge-triggered: the same request again returns the same row.
    row = hub.conn.execute(
        f"SELECT {_COLUMNS} FROM wake_requests WHERE target_agent = ? AND status = 'pending'"
        " AND message_id IS ? AND reason IS ? ORDER BY created_at DESC LIMIT 1",
        (target_agent, message_id, reason),
    ).fetchone()
    if row is not None:
        return _record(row)

    wake_id = str(uuid.uuid4())
    now = now_rfc3339()
    hub.conn.execute(
        f"INSERT INTO wake_requests({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (wake_id, target_agent, message_id, reason, PENDING, 1 if requires_human_gate else 0, now),
    )
    payload = {
        "id": wake_id,
        "target_agent": target_agent,
        "message_id": message_id,
        "reason": reason,
        "requires_human_gate": requires_human_gate,
        "created_at": now,
        "status": PENDING,
    }
    try:
        # serde_json::to_string_pretty of a json! value: sorted keys, no trailing newline.
        wake_file(hub.data_dir, wake_id).write_text(to_fixture_text(payload)[:-1], encoding="utf-8")
    except OSError as exc:
        raise io_error(exc) from exc
    return _record((wake_id, target_agent, message_id, reason, PENDING, 1 if requires_human_gate else 0, now))


def request_team_wakes(
    hub: Hub,
    from_agent: str,
    reason: str | None,
    message_id: str | None,
    requires_human_gate: bool,
) -> list[dict]:
    """Wake every enrolled teammate except the sender and ``system``, in id order."""
    return [
        request_wake(hub, member["id"], reason, message_id, requires_human_gate)
        for member in _borrowed_list_team_members(hub)
        if member["id"] not in (from_agent, "system")
    ]


def list_wakes(hub: Hub, target_agent: str | None, pending_only: bool) -> list[dict]:
    """Newest first, at most 100."""
    sql = f"SELECT {_COLUMNS} FROM wake_requests WHERE 1=1"
    params: list[str] = []
    if target_agent is not None:
        sql += " AND target_agent = ?"
        params.append(target_agent)
    if pending_only:
        sql += " AND status = 'pending'"
    sql += " ORDER BY created_at DESC LIMIT 100"
    return [_record(row) for row in hub.conn.execute(sql, params).fetchall()]


# ---------------------------------------------------------------------------- resolution


def set_wake_status(hub: Hub, wake_id: str, status: str, via: str = "desktop") -> None:
    """``set_wake_status_via``: change a wake's status, recording the human decision once.

    Only a pending -> terminal change of a human-gated wake writes a ``wake.resolved`` audit
    row, and never a second one for the same wake. The status update and the audit row
    commit together; the side-channel file is reconciled after the commit.
    """
    via = trim(via)
    if via not in CHANNELS:
        raise invalid(f"unknown wake resolution channel: {via}")
    if status not in STATUSES:
        raise ValueError(f"unknown wake status {status!r}")
    sync_lock.ensure_mutable(hub.data_dir)
    conn = hub.conn
    row = conn.execute(
        "SELECT status, requires_human_gate, message_id FROM wake_requests WHERE id = ?", (wake_id,)
    ).fetchone()
    if row is None:
        raise not_found(wake_id)
    previous, human_gate, message_id = row
    if previous == status:
        return  # an idempotent retry: nothing changed, no second audit row

    is_resolution = previous == PENDING and status != PENDING
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("UPDATE wake_requests SET status = ? WHERE id = ?", (status, wake_id))
        if is_resolution and human_gate != 0:
            already = conn.execute(
                "SELECT EXISTS(SELECT 1 FROM audit_events WHERE operation = 'wake.resolved'"
                " AND process_json LIKE '%\"wake_id\":\"' || ? || '\"%')",
                (wake_id,),
            ).fetchone()[0]
            if not already:
                target = conn.execute(
                    "SELECT target_agent FROM wake_requests WHERE id = ?", (wake_id,)
                ).fetchone()[0]
                root = str(hub.data_dir)
                process = to_compact({
                    "kind": "wake.resolved",
                    "wake_id": wake_id,
                    "target_agent": target,
                    "status": status,
                    "via": via,
                    "actor_agent": "human",
                })
                insert_audit_event(conn, root, root, "wake.resolved", process, None)
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")

    path = wake_file(hub.data_dir, wake_id)
    if path.exists():
        _reconcile_file(path, status)
    if is_resolution:
        _apply_wake_resolution_to_task(hub, message_id, status)


def _reconcile_file(path: Path, status: str) -> None:
    """Best effort, as Rust: rewrite the file's status, then remove it unless pending."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            value["status"] = status
            path.write_text(to_fixture_text(value)[:-1], encoding="utf-8")
    except (OSError, ValueError):
        pass
    if status != PENDING:
        try:
            path.unlink()
        except OSError:
            pass


def _apply_wake_resolution_to_task(hub: Hub, message_id: str | None, status: str) -> None:
    """The task half of a resolution, delegated to lane P7's ``store.tasks`` when present.

    The early returns are Rust's: no message, no task on it, or the task is not waiting.
    """
    message_id = trim(message_id) if message_id is not None else ""
    if not message_id or status == PENDING:
        return
    row = hub.conn.execute("SELECT task_id FROM messages WHERE id = ?", (message_id,)).fetchone()
    if row is None or not row[0]:
        return
    try:
        tasks = importlib.import_module("src.agents.store.tasks")
    except ModuleNotFoundError as err:
        if err.name != "src.agents.store.tasks":
            raise  # the tasks module exists but is broken: say so
        return
    apply = getattr(tasks, "apply_wake_resolution_to_task", None)
    if apply is not None:
        apply(hub, message_id, status)
