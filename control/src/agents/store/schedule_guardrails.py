"""Borrowed: the read side of guardrails that a schedule tick screens with.

A port of ``crates/hub/src/guardrails`` (``run_rules`` and the four built-in specs) and of
``store/guardrails.rs`` (``effective_guardrails``, ``screen_content``, ``replies_since``,
``schedule_output_trip``). No lane owns guardrails yet; when one does, it takes this over.
Adding, enabling and removing rules is not ported here.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from src.agents.store import audit
from src.agents.store.clock import Rfc3339Error, parse_rfc3339
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

DETAIL_LIMIT = 240  # guardrails/mod.rs; gate.rs's 480 is a different constant
_SELECT = "SELECT id, name, workspace_path, stage, mode, spec_json, enabled, created_at FROM guardrail_rules"
_SECRET_PREFIXES = (
    ("sk-", 20), ("sk_live_", 20), ("sk_test_", 20), ("ghp_", 30), ("gho_", 30), ("ghu_", 30),
    ("ghs_", 30), ("github_pat_", 40), ("xoxb-", 20), ("xoxp-", 20), ("xapp-", 20), ("AKIA", 20),
    ("ASIA", 20), ("AIza", 35), ("glpat-", 20), ("npm_", 36),
)
_TOKEN_BREAKS = set("\"'`,;()[]{}<>=:")
_KINDS = ("deny_phrases", "require_phrases", "max_chars", "no_secrets")


def bounded(text: str) -> str:
    return text if len(text) <= DETAIL_LIMIT else text[:DETAIL_LIMIT] + "…"


def _normalized_workspace(workspace: str | None) -> str | None:
    return trim(workspace) or None if workspace is not None else None


def _spec_error(spec: object) -> str | None:
    """Why serde would refuse ``spec`` as a ``GuardrailSpec`` (internally tagged on ``kind``)."""
    if not isinstance(spec, dict):
        return "invalid type: expected internally tagged enum GuardrailSpec"
    kind = spec.get("kind")
    if "kind" not in spec:
        return "missing field `kind`"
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
        if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= 2**64 - 1:
            return "invalid type: expected usize for `max`"
    return None


def _spec(raw: object) -> dict:
    """``GuardrailSpec`` from ``spec_json``; a bad one fails the read, as rusqlite's conversion does."""
    try:
        spec = json.loads(raw)
    except (TypeError, ValueError) as error:
        spec, problem = None, str(error)
    else:
        problem = _spec_error(spec)
    if problem is not None:
        raise StoreError("sqlite", f"Conversion error from type Text at index: 5, {problem}")
    return spec


def _ascii_lower(text: str) -> str:
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in text)


def _rule(row: tuple) -> dict:
    stage = _ascii_lower(trim(row[3]))
    mode = _ascii_lower(trim(row[4]))
    return {
        "id": row[0],
        "name": row[1],
        "workspace": row[2],
        "stage": stage if stage in ("input", "output") else "input",
        "mode": mode if mode in ("blocking", "parallel") else "blocking",
        "spec": _spec(row[5]),
        "enabled": row[6] > 0,
        "created_at": row[7],
    }


def list_guardrails(hub: Hub, workspace: str | None) -> list[dict]:
    workspace = _normalized_workspace(workspace)
    if workspace is None:
        rows = hub.conn.execute(f"{_SELECT} ORDER BY created_at ASC, id ASC").fetchall()
    else:
        rows = hub.conn.execute(
            f"{_SELECT} WHERE workspace_path IS NULL OR workspace_path = ? ORDER BY created_at ASC, id ASC",
            (workspace,),
        ).fetchall()
    return [_rule(row) for row in rows]


def effective_guardrails(hub: Hub, stage: str, workspace: str | None) -> list[dict]:
    """Enabled rules for ``stage`` that apply to ``workspace`` (hub-wide ones always do)."""
    workspace = _normalized_workspace(workspace)
    return [
        rule for rule in list_guardrails(hub, workspace)
        if rule["enabled"] and rule["stage"] == stage and (workspace is not None or rule["workspace"] is None)
    ]


def _phrases(content: str, phrases: list, case_insensitive: bool) -> tuple[list[str], list[str]]:
    haystack = content.lower() if case_insensitive else content
    present, missing = [], []
    for phrase in phrases:
        if not isinstance(phrase, str) or not trim(phrase):
            continue
        needle = phrase.lower() if case_insensitive else phrase
        (present if needle in haystack else missing).append(phrase)
    return present, missing


def _debug_list(items: list[str]) -> str:
    from src.agents.settings.text import rust_debug

    return ", ".join(rust_debug(item) for item in items)


def secret_shape(content: str) -> str | None:
    if "-----BEGIN " in content and "PRIVATE KEY-----" in content:
        return "PEM private key block"
    token, tokens = [], []
    for ch in content:
        if ch.isspace() or ch in _TOKEN_BREAKS:
            tokens.append("".join(token))
            token = []
        else:
            token.append(ch)
    tokens.append("".join(token))
    for item in tokens:
        size = len(item.encode("utf-8"))
        for prefix, min_len in _SECRET_PREFIXES:
            rest = item[len(prefix):]
            if item.startswith(prefix) and size >= min_len and all(
                c.isascii() and (c.isalnum() or c in "-_") for c in rest
            ):
                return f'token with prefix "{prefix}" ({size} chars)'
    return None


def check(spec: dict, content: str) -> tuple[bool, str]:
    """``(tripped, detail)`` for one built-in spec."""
    kind = spec.get("kind")
    if kind == "deny_phrases":
        present, _ = _phrases(content, spec.get("phrases", []), bool(spec.get("case_insensitive")))
        if not present:
            return False, "no denied phrase present"
        return True, bounded(bounded(f"denied phrase present: {_debug_list(present)}"))
    if kind == "require_phrases":
        _, missing = _phrases(content, spec.get("phrases", []), bool(spec.get("case_insensitive")))
        if not missing:
            return False, "every required phrase present"
        return True, bounded(bounded(f"required phrase missing: {_debug_list(missing)}"))
    if kind == "max_chars":
        size, limit = len(content), spec.get("max", 0)
        if size <= limit:
            return False, f"{size} chars <= {limit}"
        return True, bounded(f"{size} chars exceeds the {limit}-char limit")
    if kind == "no_secrets":
        shape = secret_shape(content)
        return (False, "no credential shape found") if shape is None else (True, bounded(f"credential-shaped {shape}"))
    return True, "unknown guardrail spec; failing closed"


def run_rules(rules: list[dict], content: str) -> dict:
    """Blocking rules in order (first trip stops), then parallel rules together."""
    verdict: dict = {"checked": 0, "trips": []}
    live = [rule for rule in rules if rule["enabled"]]
    for rule in (r for r in live if r["mode"] == "blocking"):
        verdict["checked"] += 1
        tripped, detail = check(rule["spec"], content)
        if tripped:
            verdict["trips"].append({"rule_id": rule["id"], "name": rule["name"], "mode": rule["mode"], "detail": detail})
            return verdict
    parallel = [r for r in live if r["mode"] == "parallel"]
    if not parallel:
        return verdict
    verdict["checked"] += len(parallel)
    with ThreadPoolExecutor(max_workers=len(parallel)) as pool:
        results = list(pool.map(lambda rule: check(rule["spec"], content), parallel))
    for rule, (tripped, detail) in zip(parallel, results):
        if tripped:
            verdict["trips"].append({"rule_id": rule["id"], "name": rule["name"], "mode": rule["mode"], "detail": detail})
    return verdict


def trip_message(stage: str, trip: dict) -> str:
    return f"{stage} guardrail '{trip['name']}' tripped: {trip['detail']}"


def screen_content(hub: Hub, stage: str, workspace: str | None, subject_kind: str, subject_id: str,
                   content: str) -> dict:
    """Screen ``content`` and audit a trip (never the content itself)."""
    rules = effective_guardrails(hub, stage, workspace)
    if not rules:
        return {"checked": 0, "trips": []}
    verdict = run_rules(rules, content)
    if verdict["trips"]:
        trip = verdict["trips"][0]
        rule = next((r for r in rules if r["id"] == trip["rule_id"]), None)
        root = _normalized_workspace(workspace) or str(hub.data_dir)
        try:
            audit.record_audit_event(hub, root, root, "guardrail.tripped", to_compact({
                "stage": stage,
                "subject": {"kind": subject_kind, "id": subject_id},
                "rule_id": trip["rule_id"],
                "rule": trip["name"],
                "mode": trip["mode"],
                "spec_kind": None if rule is None else rule["spec"].get("kind"),
                "detail": trip["detail"],
                "content_chars": len(content),
                "checked": verdict["checked"],
                "trips": len(verdict["trips"]),
            }))
        except Exception:  # noqa: BLE001 - `let _ =`
            pass
    return verdict


def replies_since(hub: Hub, task_id: str, agents: list[str], since: str | None) -> list[dict]:
    """Messages on ``task_id`` from ``agents`` created strictly after ``since``."""
    try:
        since_ns = None if since is None else parse_rfc3339(since)
    except Rfc3339Error:
        since_ns = None
    rows = hub.conn.execute(
        "SELECT id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, created_at, "
        "acked_at FROM messages WHERE task_id = ? ORDER BY created_at ASC",
        (task_id,),
    ).fetchall()
    keys = ("id", "from_agent", "to_agent", "workspace_path", "task_id", "kind", "status", "subject", "body",
            "created_at", "acked_at")
    out = []
    for row in rows:
        message = dict(zip(keys, row))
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


def schedule_output_trip(hub: Hub, task: dict, agents: list[str], since: str) -> str | None:
    """The first output-guardrail trip among this attempt's replies, as tick detail."""
    if not effective_guardrails(hub, "output", task["workspace"]):
        return None
    for reply in replies_since(hub, task["id"], agents, since):
        verdict = screen_content(hub, "output", task["workspace"], "schedule", task["id"], reply["body"])
        if verdict["trips"]:
            return trip_message("output", verdict["trips"][0])
    return None
