"""Guardrail screening (``crates/hub/src/guardrails`` and ``store/guardrails.rs``).

Input rules screen a body before it is sent; output rules screen replies and a hand-back note
before the workflow or a schedule acts on them. A trip writes one ``guardrail.tripped`` audit
row (never the content). Screening has no network, model or shell: the four built-in specs.
Workflow tasks (``tasks``) and schedule ticks (``schedule_tick``) both read rules here.

Rule writes are ``add_guardrail``, ``set_guardrail_enabled`` and ``remove_guardrail`` (``ca guardrail``).
A rule is a dict with the ``GuardrailRule`` fields; ``rule_json`` is what serde writes for one.
"""

from __future__ import annotations

import uuid

from src.agents.serde_json import loads as serde_loads
from src.agents.settings.text import ascii_lower, rust_debug
from src.agents.store import sync_lock
from src.agents.store.audit import record_audit_event
from src.agents.store.clock import Rfc3339Error, now_rfc3339, parse_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.messages import get_message
from src.agents.store.text import _WHITE_SPACE, is_absolute, trim

INPUT, OUTPUT = "input", "output"
BLOCKING, PARALLEL = "blocking", "parallel"
DETAIL_LIMIT = 240  # guardrails/mod.rs; gate.rs's 480 is a different constant
_SELECT = "SELECT id, name, workspace_path, stage, mode, spec_json, enabled, created_at FROM guardrail_rules"
_MESSAGE_KEYS = ("id", "from_agent", "to_agent", "workspace_path", "task_id", "kind", "status", "subject",
                 "body", "created_at", "acked_at")
_KINDS = ("deny_phrases", "require_phrases", "max_chars", "no_secrets")

# (prefix, minimum total length) of credential-shaped tokens.
SECRET_PREFIXES = (
    ("sk-", 20), ("sk_live_", 20), ("sk_test_", 20), ("ghp_", 30), ("gho_", 30), ("ghu_", 30),
    ("ghs_", 30), ("github_pat_", 40), ("xoxb-", 20), ("xoxp-", 20), ("xapp-", 20), ("AKIA", 20),
    ("ASIA", 20), ("AIza", 35), ("glpat-", 20), ("npm_", 36),
)
# char::is_whitespace plus the punctuation secret_shape splits tokens on.
_TOKEN_BREAKS = frozenset(_WHITE_SPACE + "\"'`,;()[]{}<>=:")
_ASCII_WORD = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")


class SpecError(ValueError):
    """A ``spec_json`` serde would not read as a ``GuardrailSpec``."""


def bounded(text: str) -> str:
    return text if len(text) <= DETAIL_LIMIT else text[:DETAIL_LIMIT] + "…"


def _normalized_workspace(workspace: str | None) -> str | None:
    return None if workspace is None else (trim(workspace) or None)


# ---------------------------------------------------------------------------- specs


def _spec_error(spec: object) -> str | None:
    """Why serde would refuse ``spec`` as a ``GuardrailSpec`` (internally tagged on ``kind``)."""
    if not isinstance(spec, dict):
        return "invalid type: expected internally tagged enum GuardrailSpec"
    if "kind" not in spec:
        return "missing field `kind`"
    kind = spec["kind"]
    if kind not in _KINDS:
        return f"unknown variant `{kind}`, expected one of `deny_phrases`, `require_phrases`, `max_chars`, `no_secrets`"
    if kind in ("deny_phrases", "require_phrases"):
        if "phrases" not in spec:
            return "missing field `phrases`"
        phrases = spec["phrases"]
        if not isinstance(phrases, list) or not all(isinstance(p, str) for p in phrases):
            return "invalid type: expected a sequence of strings for `phrases`"
        if "case_insensitive" in spec and not isinstance(spec["case_insensitive"], bool):
            return "invalid type: expected a boolean for `case_insensitive`"
    if kind == "max_chars":
        if "max" not in spec:
            return "missing field `max`"
        limit = spec["max"]
        if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit < 2**64:
            return "invalid type: expected usize for `max`"
    return None


def parse_spec(text: str) -> dict:
    """``serde_json::from_str::<GuardrailSpec>``, with every field present (serde defaults)."""
    try:
        value = serde_loads(text)
    except (TypeError, ValueError) as err:
        raise SpecError(str(err)) from err
    problem = _spec_error(value)
    if problem is not None:
        raise SpecError(problem)
    kind = value["kind"]
    if kind in ("deny_phrases", "require_phrases"):
        return {"kind": kind, "phrases": value["phrases"], "case_insensitive": value.get("case_insensitive", False)}
    if kind == "max_chars":
        return {"kind": kind, "max": value["max"]}
    return {"kind": kind}


# ---------------------------------------------------------------------------- built-in checks


def _phrases_present(content: str, phrases: list[str], case_insensitive: bool) -> tuple[list[str], list[str]]:
    haystack = content.lower() if case_insensitive else content
    present, missing = [], []
    for phrase in phrases:
        if not trim(phrase):
            continue
        needle = phrase.lower() if case_insensitive else phrase
        (present if needle in haystack else missing).append(phrase)
    return present, missing


def _tokens(content: str) -> list[str]:
    tokens, current = [], []
    for ch in content:
        if ch in _TOKEN_BREAKS:
            tokens.append("".join(current))
            current = []
        else:
            current.append(ch)
    tokens.append("".join(current))
    return tokens


def secret_shape(content: str) -> str | None:
    if "-----BEGIN " in content and "PRIVATE KEY-----" in content:
        return "PEM private key block"
    for token in _tokens(content):
        size = len(token.encode("utf-8"))
        for prefix, min_len in SECRET_PREFIXES:
            if token.startswith(prefix) and size >= min_len and all(ch in _ASCII_WORD for ch in token[len(prefix):]):
                return f"token with prefix {rust_debug(prefix)} ({size} chars)"
    return None


def check(spec: dict, content: str) -> tuple[bool, str]:
    """One built-in guardrail: ``(tripwire_triggered, detail)``. The detail never quotes content."""
    kind = spec["kind"]
    if kind == "deny_phrases":
        present, _ = _phrases_present(content, spec["phrases"], spec["case_insensitive"])
        if not present:
            return False, "no denied phrase present"
        return True, bounded("denied phrase present: " + ", ".join(rust_debug(p) for p in present))
    if kind == "require_phrases":
        _, missing = _phrases_present(content, spec["phrases"], spec["case_insensitive"])
        if not missing:
            return False, "every required phrase present"
        return True, bounded("required phrase missing: " + ", ".join(rust_debug(p) for p in missing))
    if kind == "max_chars":
        length = len(content)
        if length <= spec["max"]:
            return False, f"{length} chars <= {spec['max']}"
        return True, bounded(f"{length} chars exceeds the {spec['max']}-char limit")
    shape = secret_shape(content)
    if shape is None:
        return False, "no credential shape found"
    return True, bounded(f"credential-shaped {shape}")


# ---------------------------------------------------------------------------- rules


def _rule(row: tuple) -> dict:
    """``map_rule``: unknown stage reads as input, unknown mode as blocking; a bad spec fails the read."""
    try:
        spec = parse_spec(row[5])
    except SpecError as err:
        raise StoreError("sqlite", f"Conversion error from type Text at index: 5, {err}") from err
    stage = ascii_lower(trim(row[3])) if isinstance(row[3], str) else ""
    mode = ascii_lower(trim(row[4])) if isinstance(row[4], str) else ""
    return {
        "id": row[0],
        "name": row[1],
        "workspace": row[2],
        "stage": stage if stage in (INPUT, OUTPUT) else INPUT,
        "mode": mode if mode in (BLOCKING, PARALLEL) else BLOCKING,
        "spec": spec,
        "enabled": row[6] > 0,
        "created_at": row[7],
    }


def list_guardrails(hub: Hub, workspace: str | None) -> list[dict]:
    """Every rule (``None``) or the hub-wide rules plus one workspace's, in creation order."""
    workspace = _normalized_workspace(workspace)
    if workspace is None:
        rows = hub.conn.execute(f"{_SELECT} ORDER BY created_at ASC, id ASC")
    else:
        rows = hub.conn.execute(
            f"{_SELECT} WHERE workspace_path IS NULL OR workspace_path = ? ORDER BY created_at ASC, id ASC",
            (workspace,),
        )
    return [_rule(r) for r in rows.fetchall()]


def get_guardrail(hub: Hub, rule_id: str) -> dict | None:
    """One rule by id, or None."""
    row = hub.conn.execute(f"{_SELECT} WHERE id = ?", (rule_id,)).fetchone()
    return None if row is None else _rule(row)


def rule_json(rule: dict) -> dict:
    """``GuardrailRule`` as serde writes it: ``workspace`` is left out when it is None."""
    return {k: v for k, v in rule.items() if k != "workspace" or v is not None}


def validate_spec(spec: dict) -> None:
    """``GuardrailSpec::validate``: a phrase list needs a non-blank phrase, ``max_chars`` a max above 0."""
    kind = spec["kind"]
    if kind in ("deny_phrases", "require_phrases"):
        if all(not trim(phrase) for phrase in spec["phrases"]):
            raise invalid(f"{kind} needs at least one non-empty phrase")
    elif kind == "max_chars" and spec["max"] == 0:
        raise invalid("max_chars needs max > 0")


def spec_json(spec: dict) -> str:
    """``serde_json::to_string(&spec)``: the ``kind`` tag first, then the variant's fields in order."""
    kind = spec["kind"]
    parts = [f'"kind":{string_text(kind)}']
    if kind in ("deny_phrases", "require_phrases"):
        phrases = ",".join(string_text(p) for p in spec["phrases"])
        parts.append(f'"phrases":[{phrases}]')
        parts.append(f'"case_insensitive":{"true" if spec.get("case_insensitive", False) else "false"}')
    elif kind == "max_chars":
        parts.append(f'"max":{spec["max"]}')
    return "{" + ",".join(parts) + "}"


def add_guardrail(hub: Hub, name: str, workspace: str | None, stage: str, mode: str, spec: dict) -> dict:
    """Store a rule; ``workspace`` None applies hub-wide. ``spec`` is a ``parse_spec`` result."""
    sync_lock.ensure_mutable(hub.data_dir)
    name = trim(name)
    if not name:
        raise invalid("guardrail name must not be empty")
    validate_spec(spec)
    workspace = _normalized_workspace(workspace)
    if workspace is not None and not is_absolute(workspace):
        raise invalid("guardrail workspace must be an absolute path")
    rule_id = str(uuid.uuid4())
    hub.conn.execute(
        "INSERT INTO guardrail_rules(id, name, workspace_path, stage, mode, spec_json, enabled, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
        (rule_id, name, workspace, stage, mode, spec_json(spec), now_rfc3339()),
    )
    rule = get_guardrail(hub, rule_id)
    if rule is None:
        raise not_found(rule_id)
    return rule


def set_guardrail_enabled(hub: Hub, rule_id: str, enabled: bool) -> dict:
    """Enable or disable a rule; ``not found: <id>`` when there is none."""
    sync_lock.ensure_mutable(hub.data_dir)
    changed = hub.conn.execute(
        "UPDATE guardrail_rules SET enabled = ? WHERE id = ?", (1 if enabled else 0, rule_id)
    ).rowcount
    if changed == 0:
        raise not_found(rule_id)
    rule = get_guardrail(hub, rule_id)
    if rule is None:
        raise not_found(rule_id)
    return rule


def remove_guardrail(hub: Hub, rule_id: str) -> None:
    """Delete a rule; ``not found: <id>`` when there is none."""
    sync_lock.ensure_mutable(hub.data_dir)
    if hub.conn.execute("DELETE FROM guardrail_rules WHERE id = ?", (rule_id,)).rowcount == 0:
        raise not_found(rule_id)


def effective_guardrails(hub: Hub, stage: str, workspace: str | None) -> list[dict]:
    """Enabled rules of one stage for ``workspace``; an unscoped subject gets only hub-wide rules."""
    workspace = _normalized_workspace(workspace)
    return [
        r for r in list_guardrails(hub, workspace)
        if r["enabled"] and r["stage"] == stage and (workspace is not None or r["workspace"] is None)
    ]


def run_rules(rules: list[dict], content: str) -> dict:
    """Blocking rules in order (first trip stops), then every parallel rule.

    Rust runs the parallel rules on scoped threads and joins them in rule order; the checks are
    pure, so running them in order here gives the same verdict.
    """
    verdict = {"checked": 0, "trips": []}
    live = [r for r in rules if r["enabled"]]
    for rule in (r for r in live if r["mode"] == BLOCKING):
        verdict["checked"] += 1
        tripped, detail = check(rule["spec"], content)
        if tripped:
            verdict["trips"].append({"rule_id": rule["id"], "name": rule["name"], "mode": rule["mode"], "detail": detail})
            return verdict
    parallel = [r for r in live if r["mode"] == PARALLEL]
    verdict["checked"] += len(parallel)
    for rule in parallel:
        tripped, detail = check(rule["spec"], content)
        if tripped:
            verdict["trips"].append({"rule_id": rule["id"], "name": rule["name"], "mode": rule["mode"], "detail": detail})
    return verdict


def trip_message(stage: str, trip: dict) -> str:
    return f"{stage} guardrail '{trip['name']}' tripped: {trip['detail']}"


def screen_content(hub: Hub, stage: str, workspace: str | None, subject_kind: str, subject_id: str, content: str) -> dict:
    """Screen ``content``; a trip writes one ``guardrail.tripped`` audit row (best effort, as Rust)."""
    rules = effective_guardrails(hub, stage, workspace)
    if not rules:
        return {"checked": 0, "trips": []}
    verdict = run_rules(rules, content)
    if verdict["trips"]:
        trip = verdict["trips"][0]
        rule = next((r for r in rules if r["id"] == trip["rule_id"]), None)
        root = _normalized_workspace(workspace) or str(hub.data_dir)
        body = {
            "stage": stage,
            "subject": {"kind": subject_kind, "id": subject_id},
            "rule_id": trip["rule_id"],
            "rule": trip["name"],
            "mode": trip["mode"],
            "spec_kind": None if rule is None else rule["spec"]["kind"],
            "detail": trip["detail"],
            "content_chars": len(content),
            "checked": verdict["checked"],
            "trips": len(verdict["trips"]),
        }
        try:
            record_audit_event(hub, root, root, "guardrail.tripped", to_compact(body))
        except Exception:  # noqa: BLE001 - Rust ignores this write's result (`let _ =`)
            pass
    return verdict


def enforce_guardrails(hub: Hub, stage: str, workspace: str | None, subject_kind: str, subject_id: str, content: str) -> None:
    """``screen_content`` as a hard stop: ``invalid argument`` on a trip."""
    verdict = screen_content(hub, stage, workspace, subject_kind, subject_id, content)
    if verdict["trips"]:
        raise invalid(trip_message(stage, verdict["trips"][0]))


# ---------------------------------------------------------------------------- replies


def replies_since(hub: Hub, task_id: str, agents: list[str], since: str | None) -> list[dict]:
    """Messages on ``task_id`` from ``agents`` created strictly after ``since`` (RFC 3339)."""
    try:
        since_ns = None if since is None else parse_rfc3339(since)
    except Rfc3339Error:
        since_ns = None
    rows = hub.conn.execute(
        f"SELECT {', '.join(_MESSAGE_KEYS)} FROM messages WHERE task_id = ? ORDER BY created_at ASC", (task_id,)
    ).fetchall()
    out = []
    for row in rows:
        message = dict(zip(_MESSAGE_KEYS, row))
        if message["from_agent"] not in agents:
            continue
        if since_ns is not None:
            try:
                created = parse_rfc3339(message["created_at"])
            except Rfc3339Error:
                continue
            if created <= since_ns:
                continue
        out.append(message)
    return out


def enforce_stage_output_guardrails(hub: Hub, task: dict, agents: list[str], note: str | None) -> None:
    """A workflow stage: the finishing agents' replies after the screening watermark, then the note."""
    workspace = task["workspace_path"]
    if not effective_guardrails(hub, OUTPUT, workspace):
        return
    since = None
    anchor = task["output_watermark_id"] if task["output_watermark_id"] is not None else task["last_message_id"]
    if anchor is not None:
        message = get_message(hub, anchor)
        since = None if message is None else message["created_at"]
    contents = [m["body"] for m in replies_since(hub, task["id"], agents, since)]
    if note is not None and trim(note):
        contents.append(trim(note))
    for content in contents:
        enforce_guardrails(hub, OUTPUT, workspace, "task", task["id"], content)


def schedule_output_trip(hub: Hub, task: dict, agents: list[str], since: str) -> str | None:
    """A schedule attempt: the first output trip among its replies, as tick detail."""
    if not effective_guardrails(hub, OUTPUT, task["workspace"]):
        return None
    for reply in replies_since(hub, task["id"], agents, since):
        verdict = screen_content(hub, OUTPUT, task["workspace"], "schedule", task["id"], reply["body"])
        if verdict["trips"]:
            return trip_message(OUTPUT, verdict["trips"][0])
    return None
