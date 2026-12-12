"""Slice stamps on audit rows (``store/policies/slice_stamp.rs``, Team Scorecard T1).

A stamp is a dict with the ``SliceStamp`` fields: ``task_id``, ``work_session_id``, ``agent``
(blank values are None) and ``attribution``. ``apply`` writes it into a ``process_json``
object; ``session_id`` is written as an alias of ``work_session_id``. Reading a stamp back
(``SliceStamp::from_json_str``) is ``store.scorecard.slice_stamp``.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.store.audit import record_audit_event
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

ATTRIBUTIONS = ("registered", "observed", "external", "inferred")


def parse_attribution(raw: str | None) -> str:
    """``Attribution::parse``: anything unknown or blank is ``unknown``."""
    value = trim(raw) if raw is not None else ""
    return value if value in ATTRIBUTIONS else "unknown"


def _empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    return trim(value) or None


def registered(task_id: str | None, work_session_id: str | None, agent: str | None) -> dict:
    """``SliceStamp::registered``."""
    return {
        "task_id": _empty_to_none(task_id),
        "work_session_id": _empty_to_none(work_session_id),
        "agent": _empty_to_none(agent),
        "attribution": "registered",
    }


def unknown() -> dict:
    """``SliceStamp::default()``: no identity, attribution ``unknown``."""
    return {"task_id": None, "work_session_id": None, "agent": None, "attribution": "unknown"}


def apply(stamp: dict, process: dict) -> dict:
    """``SliceStamp::apply`` on a copy of ``process``."""
    out = dict(process)
    if stamp.get("task_id"):
        out["task_id"] = stamp["task_id"]
    if stamp.get("work_session_id"):
        out["work_session_id"] = stamp["work_session_id"]
        out["session_id"] = stamp["work_session_id"]
    if stamp.get("agent"):
        out["agent"] = stamp["agent"]
    out["attribution"] = stamp.get("attribution", "unknown")
    return out


def record_stamped_audit(hub: Hub, root: Path | str, operation: str, process: dict, stamp: dict) -> dict:
    """``HubStore::record_stamped_audit``: one audit row whose ``process_json`` carries ``stamp``."""
    return record_audit_event(hub, str(root), str(root), operation, to_compact(apply(stamp, process)))


def record_tagged_send_audit(
    hub: Hub,
    from_agent: str,
    subject: str,
    workspace_path: str | None,
    task_id: str | None,
    session_id: str | None,
    recipient_count: int,
) -> dict:
    """One ``tagged.send`` row per send, stamped ``registered`` with its task, session and agent."""
    stamp = registered(task_id, session_id, from_agent)
    root = workspace_path if workspace_path is not None else str(hub.data_dir)
    process = {"kind": "tagged.send", "subject": subject, "from_agent": from_agent, "recipient_count": recipient_count}
    return record_stamped_audit(hub, root, "tagged.send", process, stamp)
