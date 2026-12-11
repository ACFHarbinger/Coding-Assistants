"""Wake requests and the wake policy (``store/messages/wakes.rs``, ``agents/team.rs``,
``policies/mod.rs``).

A wake is an edge-triggered signal to one agent: a ``wake_requests`` row plus a side-channel
file ``<data dir>/wake/<id>.json`` that file watchers can see while it is pending. The policy
lives in ``meta.wake_policy`` as serde JSON text.

Not ported here (lane P7 owns tasks): the task half of ``apply_wake_resolution_to_task``.
``set_wake_status`` calls ``src.agents.store.tasks.apply_wake_resolution_to_task`` when that
module exists; until then a resolution never changes a task.
"""

from __future__ import annotations

import importlib
import json
import math
import uuid
from decimal import Decimal
from pathlib import Path

from src.agents.store import sync_lock
from src.agents.store.agents import list_agents, upsert_agent
from src.agents.store.audit import insert_audit_event
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import string_text, to_compact, to_fixture_text
from src.agents.store.text import trim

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
    except _SerdeError as err:
        raise invalid(f"wake_policy JSON corrupt: {err}") from err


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


def f64_display(value: float) -> str:
    """Rust's ``Display`` for ``f64``: shortest digits, never an exponent, ``5`` not ``5.0``."""
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    text = repr(value)
    if "e" in text or "E" in text:
        text = format(Decimal(text), "f")
    if text.endswith(".0"):
        text = text[:-2]
    return text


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
        raise StoreError("io", str(exc)) from exc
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


# ---------------------------------------------------------------------------- serde_json errors
# ``serde_json::from_str::<WakePolicy>`` on the stored text, for the error get_wake_policy
# reports. A port of serde_json 1.0's parser errors ("key must be a string at line 1
# column 2") and of serde's derive errors for a two-bool struct.


class _SerdeError(Exception):
    def __init__(self, message: str, line: int = 0, column: int = 0) -> None:
        text = f"{message} at line {line} column {column}" if line else message
        super().__init__(text)


class _Reader:
    """serde_json ``StrRead`` positions: ``error`` points at the last byte read,
    ``peek_error`` at the next one."""

    def __init__(self, text: str) -> None:
        self.b = text.encode("utf-8")
        self.i = 0

    def _position(self, index: int) -> tuple[int, int]:
        head = self.b[:index]
        line = head.count(b"\n") + 1
        start = head.rfind(b"\n") + 1
        return line, index - start

    def error(self, message: str) -> _SerdeError:
        return _SerdeError(message, *self._position(self.i))

    def peek_error(self, message: str) -> _SerdeError:
        return _SerdeError(message, *self._position(min(self.i + 1, len(self.b))))

    def peek(self) -> int | None:
        return self.b[self.i] if self.i < len(self.b) else None

    def next(self) -> int | None:
        c = self.peek()
        if c is not None:
            self.i += 1
        return c

    def whitespace(self) -> int | None:
        while self.peek() in (0x20, 0x0A, 0x09, 0x0D):
            self.i += 1
        return self.peek()

    def ident(self, rest: bytes) -> None:
        for expected in rest:
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if c != expected:
                raise self.error("expected ident")

    def string(self) -> str:
        """After the opening quote."""
        out = bytearray()
        while True:
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a string")
            if c == 0x22:
                return out.decode("utf-8", errors="replace")
            if c < 0x20:
                raise self.error("control character (\\u0000-\\u001F) found while parsing a string")
            if c != 0x5C:
                out.append(c)
                continue
            e = self.next()
            if e is None:
                raise self.error("EOF while parsing a string")
            simple = {0x22: b'"', 0x5C: b"\\", 0x2F: b"/", 0x62: b"\b", 0x66: b"\f",
                      0x6E: b"\n", 0x72: b"\r", 0x74: b"\t"}
            if e in simple:
                out += simple[e]
            elif e == 0x75:
                out += chr(self._hex4()).encode("utf-8", errors="surrogatepass")
            else:
                raise self.error("invalid escape")

    def _hex4(self) -> int:
        value = 0
        for _ in range(4):
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a string")
            digit = bytes([c]).decode("latin-1")
            if digit not in "0123456789abcdefABCDEF":
                raise self.error("invalid escape")
            value = value * 16 + int(digit, 16)
        return value

    def number(self) -> tuple[str, object]:
        """A JSON number from the current byte: ("integer", int) or ("float", float)."""
        start = self.i
        if self.peek() == 0x2D:
            self.i += 1
        c = self.next()
        if c is None:
            raise self.error("EOF while parsing a value")
        if not 0x30 <= c <= 0x39:
            raise self.error("invalid number")
        if c != 0x30:
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        is_float = False
        if self.peek() == 0x2E:
            is_float = True
            self.i += 1
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if not 0x30 <= c <= 0x39:
                raise self.error("invalid number")
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        if self.peek() in (0x65, 0x45):
            is_float = True
            self.i += 1
            if self.peek() in (0x2B, 0x2D):
                self.i += 1
            c = self.next()
            if c is None:
                raise self.error("EOF while parsing a value")
            if not 0x30 <= c <= 0x39:
                raise self.error("invalid number")
            while (p := self.peek()) is not None and 0x30 <= p <= 0x39:
                self.i += 1
        text = self.b[start:self.i].decode("ascii")
        if not is_float and -(2**63) <= int(text) < 2**64:
            return "integer", int(text)
        return "float", float(text)

    def next_key(self, first: bool) -> str | None:
        """``MapAccess::next_key_seed``: the next key, or None at ``}`` (not consumed)."""
        c = self.whitespace()
        if c == 0x7D:
            return None
        if c == 0x2C and not first:
            self.i += 1
            c = self.whitespace()
        elif c is None:
            raise self.peek_error("EOF while parsing an object")
        elif not first:
            raise self.peek_error("expected `,` or `}`")
        if c == 0x22:
            self.i += 1
            return self.string()
        if c == 0x7D:
            raise self.peek_error("trailing comma")
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        raise self.peek_error("key must be a string")

    def colon(self) -> None:
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing an object")
        if c != 0x3A:
            raise self.peek_error("expected `:`")
        self.i += 1

    def next_element(self, first: bool) -> bool:
        """``SeqAccess::next_element_seed`` up to the element: False at ``]`` (not consumed)."""
        c = self.whitespace()
        if c == 0x5D:
            return False
        if c == 0x2C and not first:
            self.i += 1
            c = self.whitespace()
        elif c is None:
            raise self.peek_error("EOF while parsing a list")
        elif not first:
            raise self.peek_error("expected `,` or `]`")
        if c == 0x5D:
            raise self.peek_error("trailing comma")
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        return True

    def end_seq(self) -> None:
        c = self.whitespace()
        if c == 0x5D:
            self.i += 1
            return
        if c == 0x2C:
            self.i += 1
            raise self.peek_error("trailing comma" if self.whitespace() == 0x5D else "trailing characters")
        raise self.peek_error("EOF while parsing a list" if c is None else "trailing characters")

    def skip_value(self) -> None:
        """Parse and drop one value (``ignore_value``)."""
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        if c in (0x6E, 0x74, 0x66):
            self.i += 1
            self.ident({0x6E: b"ull", 0x74: b"rue", 0x66: b"alse"}[c])
        elif c == 0x2D or 0x30 <= c <= 0x39:
            self.number()
        elif c == 0x22:
            self.i += 1
            self.string()
        elif c == 0x5B:
            self.i += 1
            first = True
            while self.next_element(first):
                first = False
                self.skip_value()
            self.i += 1
        elif c == 0x7B:
            self.i += 1
            first = True
            while self.next_key(first) is not None:
                first = False
                self.colon()
                self.skip_value()
            self.i += 1
        else:
            raise self.peek_error("expected value")

    def unexpected(self) -> str:
        """``peek_invalid_type``: read the value and name it as serde's ``Unexpected``."""
        c = self.peek()
        if c == 0x6E:
            self.i += 1
            self.ident(b"ull")
            return "null"
        if c in (0x74, 0x66):
            self.i += 1
            self.ident(b"rue" if c == 0x74 else b"alse")
            return f"boolean `{'true' if c == 0x74 else 'false'}`"
        if c == 0x2D or (c is not None and 0x30 <= c <= 0x39):
            kind, value = self.number()
            if kind == "integer":
                return f"integer `{value}`"
            text = f64_display(value)
            return f"floating point `{text if any(ch in text for ch in '.inNa') else text + '.0'}`"
        if c == 0x22:
            self.i += 1
            return f"string {string_text(self.string())}"
        if c == 0x5B:
            return "sequence"
        if c == 0x7B:
            return "map"
        raise self.peek_error("expected value")

    def boolean(self) -> bool:
        c = self.whitespace()
        if c is None:
            raise self.peek_error("EOF while parsing a value")
        if c == 0x74:
            self.i += 1
            self.ident(b"rue")
            return True
        if c == 0x66:
            self.i += 1
            self.ident(b"alse")
            return False
        found = self.unexpected()
        raise self.error(f"invalid type: {found}, expected a boolean")


def parse_wake_policy(text: str) -> dict:
    """``serde_json::from_str::<WakePolicy>``; raises ``_SerdeError`` with serde's text."""
    r = _Reader(text)
    c = r.whitespace()
    if c is None:
        raise r.peek_error("EOF while parsing a value")
    expected = "struct WakePolicy"
    found: dict[str, bool] = {}
    if c == 0x7B:
        r.i += 1
        first = True
        while (key := r.next_key(first)) is not None:
            first = False
            if key in POLICY_FIELDS:
                if key in found:
                    raise r.error(f"duplicate field `{key}`")
                r.colon()
                found[key] = r.boolean()
            else:
                r.colon()
                r.skip_value()
        for name in POLICY_FIELDS:
            if name not in found:
                raise r.error(f"missing field `{name}`")
        r.i += 1  # end_map: the closing brace
    elif c == 0x5B:
        r.i += 1
        for index, name in enumerate(POLICY_FIELDS):
            if not r.next_element(index == 0):
                raise r.error(f"invalid length {index}, expected {expected} with 2 elements")
            found[name] = r.boolean()
        r.end_seq()
    else:
        found_text = r.unexpected()
        raise r.error(f"invalid type: {found_text}, expected {expected}")
    if r.whitespace() is not None:
        raise r.peek_error("trailing characters")
    return {name: found[name] for name in POLICY_FIELDS}
