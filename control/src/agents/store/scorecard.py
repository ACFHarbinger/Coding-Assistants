"""Team scorecard (``store/scorecard/``): agent, harness and provider rows, read from the audit chain.

Every figure carries its provenance (``measured``, ``estimated`` or ``unknown``); nothing
is ever folded into one score. The owner (no caller, a blank caller or ``human``) also gets
the review digest, the advisory probes and the reviewer signature. Other callers see only
what ``orchestration.scorecard_visibility`` allows.

The one write is best effort: a probe disagreement is recorded once as a
``scorecard.disagreement`` audit row. The quota probe is the only one that can disagree.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from functools import cmp_to_key

from src.agents.store import sync_lock
from src.agents.store.audit import insert_audit_event
from src.agents.store.clock import Rfc3339Error, now_ns, now_rfc3339, parse_rfc3339
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks_borrowed import _borrowed_list_pending_gate_approvals
from src.agents.store.text import trim

OWNER_ONLY, AGENTS_OWN_CARD, ALL_AGENTS = "owner_only", "agents_own_card", "all_agents"
KNOWN_HARNESSES = (
    "claude", "cursor", "gemini", "grok", "opencode", "deepseek", "vibe", "muse", "qwen", "kimi", "hermes", "chat",
)
DIGEST_WINDOW_DAYS = 7
DISAGREEMENT_OP = "scorecard.disagreement"
REVIEW_FINDING_OP = "review.finding"
REVIEW_FINDING_CORRECTED_OP = "review.finding_corrected"
CURRENCY_EPSILON = 0.005
DIVERGENCE_FACTOR = 2.0
U64_MAX = 2**64 - 1
_NS = 1_000_000_000


# ---------------------------------------------------------------------------- serde_json Value helpers


def _reject_constant(name: str) -> None:
    raise ValueError(f"not JSON: {name}")


def loads(raw: str) -> object:
    """``serde_json::from_str::<Value>``; unreadable text is the ``_FAIL`` marker."""
    try:
        return json.loads(raw, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return _FAIL


_FAIL = object()


def get(value: object, key: str) -> object:
    """``Value::get``: a key of an object, else None."""
    return value.get(key) if isinstance(value, dict) else None


def as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def as_u64(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= U64_MAX:
        return value
    return None


def as_f64(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return float(value)
    except OverflowError:
        return None


def first_str(value: object, *keys: str) -> str | None:
    """``get(a).or_else(get(b))...and_then(as_str)``: the first key present decides."""
    if not isinstance(value, dict):
        return None
    for key in keys:
        if key in value:
            return as_str(value[key])
    return None


def _or(value: str | None, default: str) -> str:
    """``unwrap_or``: only a missing value takes the default; an empty string stays."""
    return default if value is None else value


def string_field(value: object, key: str) -> str | None:
    text = as_str(get(value, key))
    return (trim(text) or None) if text is not None else None


def slice_stamp(process_raw: str) -> dict:
    """``SliceStamp::from_json_str``: task, session and agent, trimmed, blank as None."""
    value = loads(process_raw)
    if value is _FAIL:
        value = None
    return {
        "task_id": string_field(value, "task_id"),
        "work_session_id": string_field(value, "work_session_id") or string_field(value, "session_id"),
        "agent": string_field(value, "agent"),
    }


def _ts_ns(text: str) -> int | None:
    try:
        return parse_rfc3339(text)
    except Rfc3339Error:
        return None


# ---------------------------------------------------------------------------- figures


def figure(value: float | None, provenance: str, unit: str, coverage: dict | None = None) -> dict:
    return {"value": value, "provenance": provenance, "unit": unit, "coverage": coverage}


def measured(value: float, unit: str) -> dict:
    return figure(float(value), "measured", unit)


def unknown(unit: str) -> dict:
    return figure(None, "unknown", unit)


def is_security_class_op(op: str) -> bool:
    return (
        op.startswith(("os_tool.", "vault.", "secret.", "oversight.", "mcp.invoke", "guardrail."))
        or op in ("tcp.auth_rejected", "budget.stopped")
    )


def is_open_security_event(status: str, op: str) -> bool:
    if status in ("approved", "resolved"):
        return False
    if op in ("os_tool.denied", "tcp.auth_rejected", "budget.stopped"):
        return True
    if op == "os_tool.proposed":
        return status in ("pending", "quarantined")
    return status == "quarantined"


class Usage:
    """``UsageAccumulator``: token and cost totals over ``provider.usage`` rows."""

    def __init__(self) -> None:
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.has_tokens = False
        self.cost = 0.0
        self.has_cost = False
        self.request_count = 0
        self.token_measurements = 0
        self.cost_measurements = 0

    def observe(self, row: object) -> None:
        prompt = as_u64(get(row, "prompt_tokens"))
        completion = as_u64(get(row, "completion_tokens"))
        self.prompt_tokens = min(self.prompt_tokens + (prompt or 0), U64_MAX)
        self.completion_tokens = min(self.completion_tokens + (completion or 0), U64_MAX)
        self.has_tokens |= prompt is not None or completion is not None
        self.token_measurements += int(prompt is not None and completion is not None)
        cost = as_f64(get(row, "cost"))
        if cost is not None and math.isfinite(cost) and cost >= 0.0:
            self.cost += cost
            self.has_cost = True
            self.cost_measurements += 1
        self.request_count += 1

    def _figure(self, present: bool, value: float, unit: str, count: int) -> dict:
        out = measured(value, unit) if present else unknown(unit)
        out["coverage"] = {"measured_requests": count, "total_requests": self.request_count}
        return out

    def tokens_figure(self) -> dict:
        total = float(self.prompt_tokens) + float(self.completion_tokens)
        return self._figure(self.has_tokens, total, "tokens", self.token_measurements)

    def cost_figure(self) -> dict:
        return self._figure(self.has_cost, self.cost, "currency", self.cost_measurements)


# ---------------------------------------------------------------------------- probes


def _probe(probe: str, subject: str, state: str, reason: str | None, ids: list[str], agents: list[str]) -> dict:
    return {
        "probe": probe,
        "subject": subject,
        "state": state,
        "reason": reason,
        "source_event_ids": ids,
        "linked_agents": agents,
    }


_RANK = {"disagreement": 2, "unknown": 1, "ok": 0}


def merge_candidates(probes: list[dict]) -> list[dict]:
    """One row per (probe, subject): the strongest state, the first reason, the union of ids."""
    merged: dict[tuple[str, str], dict] = {}
    for probe in probes:
        key = (probe["probe"], probe["subject"])
        entry = merged.setdefault(key, _probe(probe["probe"], probe["subject"], probe["state"], None, [], []))
        if _RANK[probe["state"]] > _RANK[entry["state"]]:
            entry["state"] = probe["state"]
        if entry["reason"] is None and probe["reason"] is not None:
            entry["reason"] = probe["reason"]
        for event_id in probe["source_event_ids"]:
            if event_id not in entry["source_event_ids"]:
                entry["source_event_ids"].append(event_id)
        for agent in probe["linked_agents"]:
            if agent not in entry["linked_agents"]:
                entry["linked_agents"].append(agent)
    return list(merged.values())


def _rows(hub: Hub, sql: str, args: tuple = ()) -> list[tuple]:
    return hub.conn.execute(sql, args).fetchall()


def probe_quota_vs_cost(hub: Hub) -> list[dict]:
    """Measured per-request cost against balance movement between ``quota.snapshot`` rows."""
    snapshots: dict[str, list[tuple[str, float, str]]] = {}
    for event_id, observed_at, raw in _rows(
        hub, "SELECT id, observed_at, process_json FROM audit_events WHERE operation = 'quota.snapshot' ORDER BY rowid ASC"
    ):
        value = loads(raw)
        if value is _FAIL:
            continue
        provider = _or(as_str(get(value, "provider")), "unknown")
        balance = as_f64(get(value, "balance"))
        if balance is not None:
            snapshots.setdefault(provider, []).append((observed_at, balance, event_id))
    usage: list[tuple[str, float, str, str]] = []
    for event_id, observed_at, raw in _rows(
        hub, "SELECT id, observed_at, process_json FROM audit_events WHERE operation = 'provider.usage' ORDER BY rowid ASC"
    ):
        value = loads(raw)
        if value is _FAIL:
            continue
        provider = _or(as_str(get(value, "provider")), "unknown")
        cost = as_f64(get(value, "cost"))
        if cost is not None and math.isfinite(cost) and cost >= 0.0:
            usage.append((provider, cost, observed_at, event_id))
    probe = "quota_vs_cost"
    if not snapshots:
        reason = "no quota.snapshot rows yet — snapshots record on explicit quota refresh"
        return [_probe(probe, "global", "unknown", reason, [], [])]
    out = []
    for provider in sorted(snapshots):
        points = snapshots[provider]
        all_ids = [p[2] for p in points]
        if len(points) < 2:
            out.append(_probe(probe, provider, "unknown", "need at least two balance snapshots to form a window", all_ids, []))
            continue
        evaluated = 0
        evidence: list[str] = []
        disagreements: list[tuple[str, list[str]]] = []
        for (prev_t, prev_b, prev_id), (curr_t, curr_b, curr_id) in zip(points, points[1:]):
            delta = prev_b - curr_b
            if delta < 0.0:
                continue  # a top-up makes the window incomparable
            evaluated += 1
            total, ids = 0.0, []
            for p, cost, t, event_id in usage:
                if p == provider and prev_t < t <= curr_t:
                    ids.append(event_id)
                    total += cost
            evidence += [prev_id, curr_id]
            bigger, smaller = max(total, delta), min(total, delta)
            reason = None
            if bigger <= CURRENCY_EPSILON:
                reason = None
            elif smaller <= CURRENCY_EPSILON:
                if total > delta:
                    reason = f"measured usage spend {total:.4f} in window with no balance movement"
                else:
                    reason = (
                        f"balance decreased {delta:.4f} with no measured usage rows in window"
                        " (out-of-band account use is a possible benign cause)"
                    )
            elif bigger > smaller * DIVERGENCE_FACTOR:
                reason = (
                    f"measured usage spend {total:.4f} and balance decrease {delta:.4f} diverge by more than"
                    " 2x within the declared coverage model"
                )
            if reason is not None:
                disagreements.append((reason, [prev_id, curr_id, *ids]))
        if evaluated == 0:
            reason = "no comparable windows — every interval contained a top-up"
            out.append(_probe(probe, provider, "unknown", reason, all_ids, []))
        elif disagreements:
            reason, sources = disagreements[0]
            extra = evaluated - 1
            if extra > 0:
                reason = f"{reason} ({extra} more window(s) evaluated)"
            out.append(_probe(probe, provider, "disagreement", reason, sources, []))
        else:
            out.append(_probe(probe, provider, "ok", None, evidence, []))
    return out


def _is_claim_op(op: str) -> bool:
    return op == "provider.usage" or op.startswith(("os_tool.", "budget.", "mcp."))


def _time_lte(evidence: str, action: str) -> bool:
    """Evidence counts only when it is not after the action; a bad timestamp proves nothing."""
    left, right = _ts_ns(evidence), _ts_ns(action)
    return left is not None and right is not None and left <= right


def _assignment_evidence(hub: Hub, namespace: str, slice_id: str) -> dict[str, str]:
    """Earliest time-valid authorization per agent: task handoffs (and their wakes), or session joins."""
    evidence: dict[str, str] = {}

    def absorb(agent: str, at: str) -> None:
        agent = trim(agent)
        if not agent:
            return
        existing = evidence.get(agent)
        if existing is None:
            evidence[agent] = at
        elif _time_lte(at, existing) and at != existing:
            evidence[agent] = at

    if namespace == "task":
        for agent, at in _rows(
            hub,
            "SELECT to_agent, created_at FROM messages WHERE task_id = ? AND kind = 'handoff'"
            " AND to_agent IS NOT NULL AND to_agent != ''",
            (slice_id,),
        ):
            absorb(agent, at)
        for agent, at, handoff_at in _rows(
            hub,
            "SELECT w.target_agent, w.created_at, m.created_at FROM wake_requests w"
            " JOIN messages m ON m.id = w.message_id WHERE m.task_id = ? AND m.kind = 'handoff'"
            " AND m.to_agent = w.target_agent AND w.target_agent IS NOT NULL AND w.target_agent != ''",
            (slice_id,),
        ):
            if _time_lte(handoff_at, at):
                absorb(agent, at)
    else:
        for agent, at in _rows(
            hub,
            "SELECT agent_id, MIN(created_at) FROM work_session_members WHERE session_id = ? AND agent_id != ''"
            " GROUP BY agent_id",
            (slice_id,),
        ):
            absorb(agent, at)
    return evidence


def probe_claimant_consistency(hub: Hub) -> list[dict]:
    """Action claims on a task or session against authority that existed when the work happened."""
    by_slice: dict[tuple[str, str], dict[str, list[tuple[str, str]]]] = {}
    for event_id, operation, observed_at, raw in _rows(
        hub, "SELECT id, operation, observed_at, process_json FROM audit_events ORDER BY rowid ASC"
    ):
        if not _is_claim_op(operation):
            continue
        value = loads(raw)
        if value is _FAIL:
            continue
        agent = first_str(value, "actor_agent", "agent")
        agent = trim(agent) if agent is not None else ""
        if not agent:
            continue
        task = as_str(get(value, "task_id"))
        if task:
            key = ("task", task)
        else:
            session = first_str(value, "work_session_id", "session_id")
            if not session:
                continue
            key = ("session", session)
        by_slice.setdefault(key, {}).setdefault(agent, []).append((event_id, observed_at))
    out = []
    for namespace, slice_id in sorted(by_slice):
        agents = by_slice[(namespace, slice_id)]
        names = sorted(agents)
        ids = [event_id for name in names for event_id, _ in agents[name]]
        evidence = _assignment_evidence(hub, namespace, slice_id)
        unproven = [
            name
            for name in names
            if not (name in evidence and all(_time_lte(evidence[name], at) for _, at in agents[name]))
        ]
        subject = f"{namespace}:{slice_id}"
        if not unproven:
            out.append(_probe("claimant_consistency", subject, "ok", None, ids, names))
        else:
            reason = (
                f"no time-valid authorization for {', '.join(unproven)} at the action — current assignment and"
                " ordinary messages are not historical authority; actor plurality is not an ownership verdict"
            )
            out.append(_probe("claimant_consistency", subject, "unknown", reason, ids, unproven))
    return out


def compute_probe_candidates(hub: Hub) -> list[dict]:
    out = probe_quota_vs_cost(hub)
    out.append(_probe(
        "network_vs_provider_log", "global", "unknown",
        "awaiting the T6 (#346) local-only sample store and an agreed local read contract; sockets without"
        " billed calls (MCP, git, DNS) are often legitimate, so endpoint/time/source coverage must be defined"
        " before this probe enables",
        [], [],
    ))
    out += probe_claimant_consistency(hub)
    out.append(_probe(
        "git_scope_vs_touch_set", "global", "unknown",
        "no git-diff source in the Hub yet; the recorded touch-set half (os_tool.ran cmdline) awaits a git collector",
        [], [],
    ))
    return merge_candidates(out)


def persist_probe_disagreements(hub: Hub, probes: list[dict]) -> None:
    """Write one ``scorecard.disagreement`` row per new (probe, subject); never fails the read."""
    fresh = merge_candidates([p for p in probes if p["state"] == "disagreement"])
    if not fresh:
        return
    try:
        sync_lock.ensure_mutable(hub.data_dir)
    except Exception:
        return
    conn = hub.conn
    try:
        conn.execute("BEGIN IMMEDIATE")
    except Exception:
        return
    try:
        existing: set[tuple[str, str]] = set()
        for (raw,) in _rows(
            hub, "SELECT process_json FROM audit_events WHERE operation = ? AND status != 'approved'", (DISAGREEMENT_OP,)
        ):
            value = loads(raw)
            if value is not _FAIL:
                existing.add((as_str(get(value, "probe")) or "", as_str(get(value, "subject")) or ""))
        root = str(hub.data_dir)
        for probe in fresh:
            key = (probe["probe"], probe["subject"])
            if key in existing:
                continue
            existing.add(key)
            process = {
                "kind": "scorecard.probe",
                "probe": probe["probe"],
                "subject": probe["subject"],
                "reason": probe["reason"],
                "source_event_ids": probe["source_event_ids"],
                "agents": probe["linked_agents"],
            }
            try:
                insert_audit_event(conn, root, root, DISAGREEMENT_OP, to_compact(process), None)
            except Exception:
                pass  # one bad insert must not poison the rest
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")


def unresolved_disagreement_counts(hub: Hub) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for (raw,) in _rows(
        hub, "SELECT process_json FROM audit_events WHERE operation = ? AND status != 'approved'", (DISAGREEMENT_OP,)
    ):
        agents = get(loads(raw), "agents")
        if isinstance(agents, list):
            for agent in agents:
                if isinstance(agent, str):
                    counts[agent] += 1
    return counts


# ---------------------------------------------------------------------------- reviewer signature


def _has_oversight_column(hub: Hub) -> bool:
    try:
        hub.conn.execute("SELECT oversight_role FROM agents LIMIT 1")
    except Exception:
        return False
    return True


def reviewer_signature(hub: Hub) -> list[dict]:
    """Per reviewer: findings recorded and corrected, each figure on its own, never a score."""
    reviewers: list[tuple[str, str]] = []
    if _has_oversight_column(hub):
        reviewers += _rows(hub, "SELECT id, display_name FROM agents WHERE oversight_role = 'reviewer' ORDER BY id")
    recorded: dict[str, int] = defaultdict(int)
    tasks: dict[str, set[str]] = defaultdict(set)
    task_findings: dict[str, int] = defaultdict(int)
    finding_owner: dict[str, str] = {}
    for event_id, raw in _rows(
        hub, "SELECT id, process_json FROM audit_events WHERE operation = ? ORDER BY rowid ASC", (REVIEW_FINDING_OP,)
    ):
        value = loads(raw)
        if value is _FAIL:
            continue
        reviewer = _or(first_str(value, "reviewer", "agent"), "unattributed")
        recorded[reviewer] += 1
        finding_owner[event_id] = reviewer
        task = as_str(get(value, "task_id"))
        if task:
            task_findings[reviewer] += 1
            tasks[reviewer].add(task)
    corrected: dict[str, set[str]] = defaultdict(set)
    for (raw,) in _rows(
        hub, "SELECT process_json FROM audit_events WHERE operation = ? ORDER BY rowid ASC", (REVIEW_FINDING_CORRECTED_OP,)
    ):
        value = loads(raw)
        if value is _FAIL:
            continue
        finding_id = as_str(get(value, "finding_id")) or ""
        if finding_id in finding_owner:
            corrected[finding_owner[finding_id]].add(finding_id)
    # Rust appends these in HashMap order; sorted here so the output is stable.
    known = {r[0] for r in reviewers}
    reviewers += [(r, r) for r in sorted(recorded) if r not in known]

    def count(value: int, unit: str) -> dict:
        return measured(value, unit) if value > 0 else unknown(unit)

    out = []
    for reviewer_id, name in reviewers:
        rec = recorded.get(reviewer_id, 0)
        corr = len(corrected.get(reviewer_id, ()))
        task_set = tasks.get(reviewer_id, set())
        out.append({
            "reviewer_id": reviewer_id,
            "display_name": name,
            "findings_recorded": count(rec, "findings"),
            "findings_corrected_by_owner": count(corr, "findings"),
            "findings_per_task": (
                measured(task_findings.get(reviewer_id, 0) / len(task_set), "findings/task")
                if task_set
                else unknown("findings/task")
            ),
            "owner_override_reversal_rate": (
                measured(corr / rec, "corrected/recorded") if rec > 0 else unknown("corrected/recorded")
            ),
            "zero_evidence_approvals": unknown("approvals"),
            "review_dwell": unknown("seconds"),
        })
    return out


# ---------------------------------------------------------------------------- owner digest


def _resolution_counts() -> dict:
    return {"desktop": 0, "telegram": 0, "discord": 0, "tcp": 0, "total": 0}


def _record_via(counts: dict, via: str) -> None:
    channel = trim(via)
    counts[channel if channel in ("telegram", "discord", "tcp") else "desktop"] += 1
    counts["total"] += 1


def _age_seconds(created_at: str, now: int) -> int | None:
    """Whole seconds since ``created_at``, truncated toward zero; None when unparseable."""
    at = _ts_ns(created_at)
    if at is None:
        return None
    diff = now - at
    return diff // _NS if diff >= 0 else -((-diff) // _NS)


def _os_tool_subject(process: object) -> str:
    subject = string_field(process, "exe") or "os_tool"
    cmdline = get(process, "cmdline")
    if isinstance(cmdline, list):
        for arg in [a for a in cmdline if isinstance(a, str)][1:]:
            subject += " " + arg
    return subject[:80]


def get_owner_digest(hub: Hub, now: int, window_days: int = DIGEST_WINDOW_DAYS) -> dict:
    """Pending human decisions, review volume in the window and open findings, by work session."""
    cutoff = now - window_days * 86_400 * _NS

    def in_window(timestamp: str) -> bool:
        at = _ts_ns(timestamp)
        return at is not None and at >= cutoff

    sessions = {r[0]: (r[1], r[2]) for r in _rows(hub, "SELECT id, name, workspace_id FROM work_sessions")}
    groups: dict[str | None, dict] = {}

    def group(key: str | None) -> dict:
        if key not in groups:
            name, workspace = sessions.get(key, (None, None)) if key is not None else (None, None)
            groups[key] = {
                "name": name, "workspace_id": workspace, "pending": [], "findings": 0,
                "resolved": _resolution_counts(), "oldest": None,
            }
        return groups[key]

    def push(key: str | None, decision: dict) -> None:
        acc = group(key)
        if acc["oldest"] is None or decision["created_at"] < acc["oldest"]:
            acc["oldest"] = decision["created_at"]
        acc["pending"].append(decision)

    def decision(item_id, kind, subject, agent, created_at, task_id, issue=None) -> dict:
        return {
            "id": item_id, "kind": kind, "subject": subject, "agent": agent, "created_at": created_at,
            "age_seconds": _age_seconds(created_at, now), "task_id": task_id, "github_issue": issue,
        }

    for approval in _borrowed_list_pending_gate_approvals(hub, "pending"):
        if "human" in approval["to_agents"]:
            push(approval["session_id"], decision(
                approval["id"], "gate_approval", approval["subject"], approval["from_agent"],
                approval["created_at"], approval["task_id"],
            ))
    for wake_id, target, reason, created_at in _rows(
        hub,
        "SELECT id, target_agent, reason, created_at FROM wake_requests WHERE status = 'pending'"
        " AND requires_human_gate = 1 ORDER BY created_at ASC",
    ):
        push(None, decision(wake_id, "wake", reason if reason is not None else "wake", target, created_at, None))

    summary = {"pending_count": 0, "oldest_pending_at": None, "unresolved_findings": 0, "resolved_window": _resolution_counts()}
    for event_id, operation, observed_at, raw, status in _rows(
        hub, "SELECT id, operation, observed_at, process_json, status FROM audit_events ORDER BY rowid ASC"
    ):
        process = loads(raw)
        if process is _FAIL:
            process = None
        stamp = slice_stamp(raw)
        if operation == "os_tool.proposed" and status == "pending":
            push(stamp["work_session_id"], decision(
                event_id, "os_tool", _os_tool_subject(process), stamp["agent"], observed_at, stamp["task_id"],
                string_field(process, "github_issue"),
            ))
            continue
        if operation == "wake.resolved":
            if in_window(observed_at):
                via = string_field(process, "via") or "desktop"
                _record_via(summary["resolved_window"], via)
                _record_via(group(None)["resolved"], via)
            continue
        if operation == "os_tool.ran" and as_str(get(process, "proposed_id")) is not None and in_window(observed_at):
            _record_via(summary["resolved_window"], "desktop")
            _record_via(group(stamp["work_session_id"])["resolved"], "desktop")
            continue
        if is_security_class_op(operation) and is_open_security_event(status, operation):
            group(stamp["work_session_id"])["findings"] += 1

    for approval in _borrowed_list_pending_gate_approvals(hub, None):
        if approval["status"] == "pending" or "human" not in approval["to_agents"]:
            continue
        if approval["resolved_at"] is not None and in_window(approval["resolved_at"]):
            _record_via(summary["resolved_window"], "desktop")
            _record_via(group(approval["session_id"])["resolved"], "desktop")

    out = []
    # BTreeMap<Option<String>, _> order: the ungrouped bucket (None) first, then by id.
    for key in sorted(groups, key=lambda k: (k is not None, k or "")):
        acc = groups[key]
        acc["pending"].sort(key=lambda d: d["created_at"])
        oldest = acc["oldest"]
        if oldest is not None and not (summary["oldest_pending_at"] is not None and summary["oldest_pending_at"] < oldest):
            summary["oldest_pending_at"] = oldest
        summary["pending_count"] += len(acc["pending"])
        summary["unresolved_findings"] += acc["findings"]
        out.append({
            "work_session_id": key,
            "work_session_name": acc["name"],
            "workspace_id": acc["workspace_id"],
            "pending": acc["pending"],
            "unresolved_findings": acc["findings"],
            "resolved_window": acc["resolved"],
        })

    def group_order(g: dict) -> tuple:
        first = g["pending"][0]["created_at"] if g["pending"] else None
        if first is not None:
            return (0, first, False, "")
        return (1, "", g["work_session_id"] is not None, g["work_session_id"] or "")

    out.sort(key=group_order)
    return {"groups": out, "summary": summary, "window_days": window_days}


# ---------------------------------------------------------------------------- scorecard


def is_owner(caller: str | None) -> bool:
    return caller is None or not trim(caller) or caller == "human"


def _empty_view() -> dict:
    return {
        "agents": [], "harnesses": [], "providers": [], "digest": None, "aggregation_version": 1,
        "generated_at": now_rfc3339(), "probes": [], "reviewers": [],
    }


def _agent_order(a: dict, b: dict) -> int:
    """Open security rows, then the oldest pending human decision, then measured cost, then id."""
    if len(a["open_security_events"]) != len(b["open_security_events"]):
        return len(b["open_security_events"]) - len(a["open_security_events"])
    ta, tb = a["oldest_pending_human_decision"], b["oldest_pending_human_decision"]
    if ta is not None and tb is not None and ta != tb:
        return -1 if ta < tb else 1
    if (ta is None) != (tb is None):
        return -1 if ta is not None else 1
    ca, cb = a["measured_cost_units"], b["measured_cost_units"]
    if ca is not None and cb is not None and abs(ca - cb) > sys.float_info.epsilon:
        return -1 if cb < ca else (1 if cb > ca else 0)
    if (ca is None) != (cb is None):
        return -1 if ca is not None else 1
    return -1 if a["agent_id"] < b["agent_id"] else (1 if a["agent_id"] > b["agent_id"] else 0)


def _agent_row(
    agent_id: str, name: str, oversight: str | None, events: list, pending: str | None, budget: tuple | None,
    usage: Usage, badges: int,
) -> dict:
    limit, spent, paused = (budget[0], budget[1], budget[2]) if budget is not None else (None, None, False)
    if usage.has_cost:
        cost, provenance, measured_units, estimated_units = usage.cost_figure(), "measured", usage.cost, None
    elif spent is not None:
        cost, provenance, measured_units, estimated_units = figure(spent, "estimated", "units"), "estimated", None, spent
    else:
        cost, provenance, measured_units, estimated_units = usage.cost_figure(), "unknown", None, None
    return {
        "agent_id": agent_id,
        "display_name": name,
        "oversight_role": oversight,
        "open_security_events": events,
        "oldest_pending_human_decision": pending,
        "tokens": usage.tokens_figure(),
        "cost": cost,
        "measured_cost_units": measured_units,
        "estimated_cost_units": estimated_units,
        "budget_spent": spent,
        "budget_limit": limit,
        "budget_paused": paused,
        "provenance": provenance,
        "task_count": unknown("tasks"),
        "unresolved_disagreements": badges,
    }


def get_scorecard(hub: Hub, caller: str | None, visibility: str) -> dict:
    """``HubStore::get_scorecard``: the view ``caller`` may see under ``visibility``."""
    owner = is_owner(caller)
    if not owner and visibility == OWNER_ONLY:
        return _empty_view()
    digest = get_owner_digest(hub, now_ns()) if owner else None
    probes = compute_probe_candidates(hub)
    persist_probe_disagreements(hub, probes)
    badges = unresolved_disagreement_counts(hub)

    role_column = "oversight_role" if _has_oversight_column(hub) else "role"
    agents_map: dict[str, tuple[str, str | None]] = {
        r[0]: (r[1], r[2]) for r in _rows(hub, f"SELECT id, display_name, {role_column} FROM agents ORDER BY id")
    }
    budgets = {
        r[0]: (float(r[1]), float(r[2]), r[3] != 0)
        for r in _rows(hub, "SELECT agent_id, limit_units, spent_units, paused FROM agent_budgets")
    }
    oldest_decisions: dict[str, str] = {}
    for from_a, to_json, created in _rows(
        hub,
        "SELECT from_agent, to_agents_json, created_at FROM pending_gate_approvals WHERE status = 'pending'"
        " ORDER BY created_at ASC",
    ):
        targets = loads(to_json)
        if isinstance(targets, list) and "human" in targets:
            if from_a not in oldest_decisions or created < oldest_decisions[from_a]:
                oldest_decisions[from_a] = created

    security: dict[str, list[dict]] = defaultdict(list)
    agent_usage: dict[str, Usage] = defaultdict(Usage)
    provider_usage: dict[tuple[str, str | None], Usage] = defaultdict(Usage)
    for event_id, operation, observed_at, raw, status in _rows(
        hub, "SELECT id, operation, observed_at, process_json, status FROM audit_events ORDER BY rowid ASC"
    ):
        meta = loads(raw)
        if meta is _FAIL:
            meta = None
        actor = first_str(meta, "actor_agent", "agent", "actor")
        if operation == "provider.usage":
            provider = _or(as_str(get(meta, "provider")), "unknown")
            provider_usage[(provider, as_str(get(meta, "via_gateway")))].observe(meta)
            agent_usage[actor if actor is not None else "unattributed"].observe(meta)
        if is_security_class_op(operation) and is_open_security_event(status, operation):
            security[actor if actor is not None else "unattributed"].append({
                "id": event_id,
                "operation": operation,
                "observed_at": observed_at,
                "status": status,
                "task_id": as_str(get(meta, "task_id")),
                "work_session_id": first_str(meta, "work_session_id", "session_id"),
                "provenance": "measured",
            })
        if actor is not None and actor not in agents_map:
            agents_map[actor] = (actor, None)

    rows = []
    for agent_id in sorted(agents_map):
        name, oversight = agents_map[agent_id]
        rows.append(_agent_row(
            agent_id, name, oversight, security.pop(agent_id, []), oldest_decisions.pop(agent_id, None),
            budgets.pop(agent_id, None), agent_usage.pop(agent_id, None) or Usage(), badges.get(agent_id, 0),
        ))
    stray_events = security.pop("unattributed", [])
    stray_usage = agent_usage.pop("unattributed", None) or Usage()
    if stray_events or stray_usage.request_count > 0:
        row = _agent_row(
            "unattributed", "Unattributed Operations", None, stray_events, None, None, stray_usage,
            badges.get("unattributed", 0),
        )
        rows.append(row)
    rows.sort(key=cmp_to_key(_agent_order))

    harnesses = []
    workspaces: list[str] = []
    for harness, workspace, session_id, mode, state in _rows(
        hub,
        "SELECT harness, workspace, disk_session_id, mode, state FROM harness_session_registrations"
        " ORDER BY harness, workspace",
    ):
        if workspace not in workspaces:
            workspaces.append(workspace)
        harnesses.append({
            "harness": harness,
            "workspace": workspace,
            "coverage": "managed" if mode == "managed" else "observed",
            "linked_agent_id": None,  # writer_owner is a lease token, not a roster agent
            "disk_session_id": session_id,
            "state": state,
            "session_count": measured(1.0, "sessions"),
        })
    for workspace in workspaces or ["default"]:
        for known in KNOWN_HARNESSES:
            if not any(h["harness"] == known and h["workspace"] == workspace for h in harnesses):
                harnesses.append({
                    "harness": known,
                    "workspace": workspace,
                    "coverage": "unregistered",
                    "linked_agent_id": None,
                    "disk_session_id": None,
                    "state": None,
                    "session_count": unknown("sessions"),
                })

    providers = []
    for provider, via in sorted(provider_usage, key=lambda k: (k[0], k[1] is not None, k[1] or "")):
        usage = provider_usage[(provider, via)]
        providers.append({
            "provider": provider,
            "via_gateway": via,
            "tokens": usage.tokens_figure(),
            "cost": usage.cost_figure(),
            "request_count": measured(float(usage.request_count), "requests"),
        })

    if not owner and visibility == AGENTS_OWN_CARD:
        rows = [r for r in rows if r["agent_id"] == caller]
        harnesses = [h for h in harnesses if h["linked_agent_id"] == caller]
        providers = []

    return {
        "agents": rows,
        "harnesses": harnesses,
        "providers": providers,
        "digest": digest,
        "aggregation_version": 1,
        "generated_at": now_rfc3339(),
        "probes": probes if owner else [],
        "reviewers": reviewer_signature(hub) if owner else [],
    }
