"""Guardrail screening for workflow dispatch (``crates/hub/src/guardrails``, ``store/guardrails.rs``).

Input rules screen a handoff body before it is sent; output rules screen a stage's replies and
the hand-back note before the workflow acts on them. A trip writes one ``guardrail.tripped``
audit row (never the content) and refuses the request with ``invalid argument``.

Rule CRUD (``add_guardrail`` and friends) is not a P7 command; this module only reads
``guardrail_rules``. Screening has no network, model or shell: the four built-in predicates.
"""

from __future__ import annotations

import json
import unicodedata

from src.agents.store.audit import record_audit_event
from src.agents.store.clock import Rfc3339Error, parse_rfc3339
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

INPUT, OUTPUT = "input", "output"
BLOCKING, PARALLEL = "blocking", "parallel"
DETAIL_LIMIT = 240
_SELECT = "SELECT id, name, workspace_path, stage, mode, spec_json, enabled, created_at FROM guardrail_rules"

# (prefix, minimum total length) of credential-shaped tokens.
SECRET_PREFIXES = (
    ("sk-", 20), ("sk_live_", 20), ("sk_test_", 20), ("ghp_", 30), ("gho_", 30), ("ghu_", 30),
    ("ghs_", 30), ("github_pat_", 40), ("xoxb-", 20), ("xoxp-", 20), ("xapp-", 20), ("AKIA", 20),
    ("ASIA", 20), ("AIza", 35), ("glpat-", 20), ("npm_", 36),
)
# char::is_whitespace plus the punctuation secret_shape splits tokens on.
_WHITE_SPACE = "\t\n\x0b\x0c\r \x85\xa0 " + "".join(chr(c) for c in range(0x2000, 0x200B)) + "    　"
_TOKEN_BREAKS = frozenset(_WHITE_SPACE + "\"'`,;()[]{}<>=:")
_ASCII_WORD = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")


class SpecError(ValueError):
    """A ``spec_json`` serde would not read as a ``GuardrailSpec``."""


# ---------------------------------------------------------------------------- text helpers


def rust_debug_str(text: str) -> str:
    """``format!("{:?}", s)`` for a ``&str`` (control and format characters as ``\\u{..}``)."""
    out = ['"']
    for ch in text:
        if ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\0":
            out.append("\\0")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"):
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def bounded(text: str) -> str:
    return text if len(text) <= DETAIL_LIMIT else text[:DETAIL_LIMIT] + "…"


def _ascii_lower(text: str) -> str:
    return text.encode("utf-8").lower().decode("utf-8")


def _normalized_workspace(workspace: str | None) -> str | None:
    return None if workspace is None else (trim(workspace) or None)


# ---------------------------------------------------------------------------- specs


def _phrases(value: dict) -> tuple[list[str], bool]:
    phrases = value.get("phrases")
    if not isinstance(phrases, list) or not all(isinstance(p, str) for p in phrases):
        raise SpecError("phrases must be a list of strings")
    flag = value.get("case_insensitive", False)
    if not isinstance(flag, bool):
        raise SpecError("case_insensitive must be a bool")
    return phrases, flag


def parse_spec(text: str) -> dict:
    """``serde_json::from_str::<GuardrailSpec>`` (internally tagged by ``kind``)."""
    try:
        value = json.loads(text)
    except ValueError as err:
        raise SpecError(str(err)) from err
    if not isinstance(value, dict) or not isinstance(value.get("kind"), str):
        raise SpecError("missing field `kind`")
    kind = value["kind"]
    if kind in ("deny_phrases", "require_phrases"):
        phrases, flag = _phrases(value)
        return {"kind": kind, "phrases": phrases, "case_insensitive": flag}
    if kind == "max_chars":
        limit = value.get("max")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit < 2**64:
            raise SpecError("max must be an unsigned integer")
        return {"kind": kind, "max": limit}
    if kind == "no_secrets":
        return {"kind": kind}
    raise SpecError(f"unknown variant `{kind}`")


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
        for prefix, min_len in SECRET_PREFIXES:
            if (
                token.startswith(prefix)
                and len(token.encode("utf-8")) >= min_len
                and all(ch in _ASCII_WORD for ch in token[len(prefix):])
            ):
                return f"token with prefix {rust_debug_str(prefix)} ({len(token.encode('utf-8'))} chars)"
    return None


def check(spec: dict, content: str) -> tuple[bool, str]:
    """One built-in guardrail: ``(tripwire_triggered, detail)``. The detail never quotes content."""
    kind = spec["kind"]
    if kind == "deny_phrases":
        present, _ = _phrases_present(content, spec["phrases"], spec["case_insensitive"])
        if not present:
            return False, "no denied phrase present"
        return True, bounded("denied phrase present: " + ", ".join(rust_debug_str(p) for p in present))
    if kind == "require_phrases":
        _, missing = _phrases_present(content, spec["phrases"], spec["case_insensitive"])
        if not missing:
            return False, "every required phrase present"
        return True, bounded("required phrase missing: " + ", ".join(rust_debug_str(p) for p in missing))
    if kind == "max_chars":
        length = len(content)
        if length <= spec["max"]:
            return False, bounded(f"{length} chars <= {spec['max']}")
        return True, bounded(f"{length} chars exceeds the {spec['max']}-char limit")
    shape = secret_shape(content)
    if shape is None:
        return False, "no credential shape found"
    return True, bounded(f"credential-shaped {shape}")


# ---------------------------------------------------------------------------- rules


def _rule(row: tuple) -> dict:
    """``map_rule``: unknown stage reads as input, unknown mode as blocking; bad spec is an error."""
    try:
        spec = parse_spec(row[5])
    except SpecError as err:
        raise StoreError("sqlite", f"Conversion error from type Text at index: 5, {err}") from err
    stage = _ascii_lower(trim(row[3])) if isinstance(row[3], str) else ""
    mode = _ascii_lower(trim(row[4])) if isinstance(row[4], str) else ""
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


def effective_guardrails(hub: Hub, stage: str, workspace: str | None) -> list[dict]:
    """Enabled rules of one stage for ``workspace``; an unscoped subject gets only hub-wide rules."""
    workspace = _normalized_workspace(workspace)
    return [
        r for r in list_guardrails(hub, workspace)
        if r["enabled"] and r["stage"] == stage and (workspace is not None or r["workspace"] is None)
    ]


def run_rules(rules: list[dict], content: str) -> dict:
    """``run_rules``: blocking rules in order (first trip stops), then every parallel rule."""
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
        except Exception:  # Rust ignores this write's result (`let _ =`)
            pass
    return verdict


def enforce_guardrails(hub: Hub, stage: str, workspace: str | None, subject_kind: str, subject_id: str, content: str) -> None:
    verdict = screen_content(hub, stage, workspace, subject_kind, subject_id, content)
    if verdict["trips"]:
        raise invalid(trip_message(stage, verdict["trips"][0]))


# ---------------------------------------------------------------------------- workflow stages


def _instant(text: str | None) -> int | None:
    if text is None:
        return None
    try:
        return parse_rfc3339(text)
    except Rfc3339Error:
        return None


def replies_since(hub: Hub, task_id: str, agents: list[str], since: str | None) -> list[str]:
    """Bodies of replies on ``task_id`` from ``agents``, created strictly after ``since``."""
    cutoff = _instant(since)
    rows = hub.conn.execute(
        "SELECT from_agent, body, created_at FROM messages WHERE task_id = ? ORDER BY created_at ASC", (task_id,)
    ).fetchall()
    out = []
    for from_agent, body, created_at in rows:
        if from_agent not in agents:
            continue
        if cutoff is not None:
            created = _instant(created_at)
            if created is None or created <= cutoff:
                continue
        out.append(body)
    return out


def enforce_stage_output_guardrails(hub: Hub, task: dict, agents: list[str], note: str | None) -> None:
    """The finishing agents' replies after the screening watermark, plus the hand-back note."""
    workspace = task["workspace_path"]
    if not effective_guardrails(hub, OUTPUT, workspace):
        return
    since = None
    anchor = task["output_watermark_id"] if task["output_watermark_id"] is not None else task["last_message_id"]
    if anchor is not None:
        row = hub.conn.execute("SELECT created_at FROM messages WHERE id = ?", (anchor,)).fetchone()
        since = None if row is None else row[0]
    contents = replies_since(hub, task["id"], agents, since)
    if note is not None and trim(note):
        contents.append(trim(note))
    for content in contents:
        enforce_guardrails(hub, OUTPUT, workspace, "task", task["id"], content)
