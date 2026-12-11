"""OS-level tool execution: policy, an audited spawn and the approval of proposals
(``crates/hub/src/os_tool/mod.rs``, ``platform.md`` P5 / #333).

Every request is decided by ``policy.decide`` and written to the audit chain:

* ``deny``: an ``os_tool.denied`` row, set ``quarantined``; nothing runs.
* ``needs_approval``: an ``os_tool.proposed`` row, left ``pending``; nothing runs.
* ``allow``: the tool runs (``exec.run``), then an ``os_tool.ran`` row, set ``approved``.

``approve`` runs a pending proposal after a human said yes: it re-checks the request under the
permissive rules (a hard-denied program is quarantined, never run), runs it, writes an
``os_tool.ran`` row that names the proposal (``proposed_id``) and marks both rows approved.

The row's ``process_json`` is serde_json's compact text of ``{kind, cmdline, exe, cwd, decision,
exit_code, timed_out, duration_ms, stdout_preview, stderr_preview, proposed_id}``, plus caller
metadata under keys not already taken, plus the slice stamp (``store/slice_stamp.py``).

``submit`` with ``metadata`` is ``submit_with_metadata``, the call the schedule gate makes
(``store/schedule_gate.OS_TOOL_SUBMIT``); wiring that hook belongs to the schedule lane.
"""

from __future__ import annotations

from src.agents.os_tool import exec as os_exec
from src.agents.os_tool.policy import ALLOW, DENY, decide, program_basename
from src.agents.serde_json import loads
from src.agents.settings import SettingsStore
from src.agents.store import StoreError, audit, slice_stamp
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.scorecard import slice_stamp as stamp_from_process
from src.shared.errors import JobError

DEFAULT_TIMEOUT = os_exec.DEFAULT_TIMEOUT


def effective_strictness(workspace: str | None) -> str:
    """``orchestration.sandbox_strictness`` for ``workspace`` (global value, else default)."""
    return SettingsStore.open().effective(workspace).orchestration.sandbox_strictness


def process_json(request: dict, decision: str, output: dict | None, proposed_id: str | None,
                 stamp: dict, metadata: dict | None) -> str:
    value = {
        "kind": "os_tool",
        "cmdline": [request["program"], *request["args"]],
        "exe": program_basename(request["program"]),
        "cwd": request["cwd"],
        "decision": decision,
        "exit_code": output["exit_code"] if output else None,
        "timed_out": output["timed_out"] if output else False,
        "duration_ms": output["duration_ms"] if output else None,
        "stdout_preview": output["stdout"] if output else "",
        "stderr_preview": output["stderr"] if output else "",
        "proposed_id": proposed_id,
    }
    if isinstance(metadata, dict):
        for key, item in metadata.items():
            value.setdefault(key, item)
    return to_compact(slice_stamp.apply(stamp, value))


def _record(hub: Hub, request: dict, operation: str, decision: str, output: dict | None,
            proposed_id: str | None, stamp: dict, metadata: dict | None) -> dict:
    root = request.get("workspace") or request["cwd"]
    try:
        return audit.record_audit_event(hub, root, request["cwd"], operation,
                                        process_json(request, decision, output, proposed_id, stamp, metadata))
    except StoreError as err:
        raise err.job_error() from err


def _set_status(hub: Hub, audit_id: str, status: str) -> None:
    try:
        audit.set_audit_status(hub.conn, audit_id, status)
    except StoreError:
        pass  # Rust ignores this result too


def _outcome(status: str, event: dict, decision: str, reason: str | None, output: dict | None) -> dict:
    """``OsToolResult``: ``reason`` and ``exit_code`` are left out when absent."""
    out: dict = {"status": status, "audit_id": event["id"], "decision": decision}
    if reason is not None:
        out["reason"] = reason
    if output is not None and output["exit_code"] is not None:
        out["exit_code"] = output["exit_code"]
    out["stdout"] = output["stdout"] if output else ""
    out["stderr"] = output["stderr"] if output else ""
    out["timed_out"] = output["timed_out"] if output else False
    return out


def submit(hub: Hub, request: dict, strictness: str, timeout: float = DEFAULT_TIMEOUT,
           stamp: dict | None = None, metadata: dict | None = None) -> dict:
    """Decide, maybe run, always audit. ``stamp`` defaults to ``SliceStamp::default()``."""
    stamp = stamp if stamp is not None else slice_stamp.unknown()
    decision, reason = decide(request, strictness)
    if decision == DENY:
        event = _record(hub, request, "os_tool.denied", "deny", None, None, stamp, metadata)
        _set_status(hub, event["id"], "quarantined")
        return _outcome("denied", event, "deny", reason, None)
    if decision != ALLOW:
        event = _record(hub, request, "os_tool.proposed", "needs_approval", None, None, stamp, metadata)
        return _outcome("needs_approval", event, "needs_approval", reason, None)
    output = os_exec.run(request, timeout)
    event = _record(hub, request, "os_tool.ran", "allow", output, None, stamp, metadata)
    _set_status(hub, event["id"], "approved")
    return _outcome("ran", event, "allow", None, output)


def _request_from_audit(event: dict) -> dict:
    try:
        value = loads(event["process_json"])
    except ValueError as err:
        raise JobError(f"proposed os_tool audit is not JSON: {err}", 500) from err
    if not isinstance(value, dict) or value.get("kind") != "os_tool":
        raise JobError("audit event is not an os_tool proposal")
    cmdline = value.get("cmdline")
    if not isinstance(cmdline, list):
        raise JobError("os_tool proposal missing cmdline")
    parts = [item for item in cmdline if isinstance(item, str)]
    if not parts:
        raise JobError("os_tool proposal has an empty cmdline")
    cwd = value.get("cwd")
    return {
        "program": parts[0],
        "args": parts[1:],
        "cwd": cwd if isinstance(cwd, str) else event["path"],
        "workspace": event["root_path"] or None,
    }


def _stamp_of(process: object, raw: str) -> dict:
    """``SliceStamp::from_json_str``: identity from the proposal, attribution parsed."""
    attribution = process.get("attribution") if isinstance(process, dict) else None
    return {**stamp_from_process(raw),
            "attribution": slice_stamp.parse_attribution(attribution if isinstance(attribution, str) else None)}


def approve(hub: Hub, audit_id: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Run a pending proposal after human approval."""
    try:
        event = audit.get_audit_event(hub.conn, audit_id)
    except StoreError as err:
        raise err.job_error() from err
    if event["operation"] != "os_tool.proposed":
        raise JobError("audit event is not a pending os_tool proposal", 409)
    if event["status"] != "pending":
        raise JobError(f"os_tool proposal is already {event['status']}", 409)
    request = _request_from_audit(event)
    if decide(request, "permissive")[0] == DENY:
        _set_status(hub, audit_id, "quarantined")
        raise JobError("os_tool proposal is hard-denied and cannot be approved", 409)
    output = os_exec.run(request, timeout)
    try:
        proposal = loads(event["process_json"])
    except ValueError:
        proposal = None
    stamp = _stamp_of(proposal, event["process_json"])
    metadata = None
    if isinstance(proposal, dict) and "schedule_gate" in proposal:
        metadata = {"schedule_gate": proposal["schedule_gate"]}
    ran = _record(hub, request, "os_tool.ran", "approved", output, audit_id, stamp, metadata)
    _set_status(hub, audit_id, "approved")
    _set_status(hub, ran["id"], "approved")
    return _outcome("ran", ran, "approved", None, output)
