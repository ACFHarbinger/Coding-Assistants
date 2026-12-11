"""Replays lane P6's ``fixtures/golden/store_memory/<command>.json`` files.

A port of the parts of ``crates/hub/src/golden_rec/store_memory.rs`` that lane P6's commands
use: ``Rec`` (seed, symbols, ``clean``), the dispatcher for the wake, journal, audit,
export and retention commands, and the effect readers. ``golden_support`` (lane P4) covers
``store_work``; this file is the ``store_memory`` counterpart. It is not a test module.

The seed writes its rows with SQL here (memories, links, messages, the channel and the work
session belong to other lanes), then checks that its manifest normalises to
``_seed.json`` exactly, so every later ``<uuid:N>`` / ``<ts:N>`` means the same record.

``hub_send_tagged_message`` (the messaging lane) only appears as setup for the audit cases;
``tagged_wake_send`` stands in for it with the two rows those cases read: a gated wake for
the recipient and the ``tagged.send`` audit row.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.settings.model import CURRENT_SETTINGS_SCHEMA
from src.agents.store import agents as store_agents
from src.agents.store import audit, open_hub, wakes, workspaces
from src.agents.store.clock import is_rfc3339, now_rfc3339
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from src.shared.request import Request

AREA = "store_memory"


# ---------------------------------------------------------------------------- dispatch


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def _call(method: str, path: str, *, args: tuple = (), query: dict | None = None, body: dict | None = None):
    q = {k: [v] for k, v in (query or {}).items() if v is not None}
    return route(method, path).call(Request(args=args, query=q, json=body))


def _bool_query(value: object) -> str | None:
    return None if value is None else ("true" if value else "false")


def tagged_wake_send(sender: str, to: list[str], body_text: str) -> None:
    """Stand-in for ``send_tagged_message_gated(from, to, false, true, body, ...)``."""
    with open_hub() as hub:
        subject = f"tagged:{uuid.uuid4()}"
        for target in to:
            message_id = str(uuid.uuid4())
            hub.conn.execute(
                "INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind, status,"
                " subject, body, created_at, acked_at) VALUES (?, ?, ?, NULL, NULL, 'wake', 'pending', ?, ?, ?, NULL)",
                (message_id, sender, target, subject, body_text, now_rfc3339()),
            )
            wakes.request_wake(hub, target, f"tagged send: {subject}", message_id, False)
        root = str(hub.data_dir)
        process = to_compact({
            "agent": sender, "attribution": "registered", "from_agent": sender,
            "kind": "tagged.send", "recipient_count": len(to), "subject": subject,
        })
        audit.record_audit_event(hub, root, root, "tagged.send", process)


def dispatch(command: str, i: dict) -> object:
    """Run one Tauri command through its route; ``{"error": text}`` for an ``Err``."""
    try:
        if command == "hub_request_wake":
            return _call("POST", "/ca/wakes", body={
                "target": i["target"], "reason": i.get("reason"),
                "message_id": i.get("messageId"), "human_gate": i.get("humanGate")})
        if command == "hub_request_team_wakes":
            return _call("POST", "/ca/wakes/team", body={
                "from": i["from"], "reason": i.get("reason"),
                "message_id": i.get("messageId"), "human_gate": i.get("humanGate")})
        if command == "hub_list_wakes":
            return _call("GET", "/ca/wakes", query={
                "target": i.get("target"), "pending_only": _bool_query(i.get("pendingOnly"))})
        if command == "hub_resolve_wake":
            return _call("POST", "/ca/wakes/{id}/resolve", args=(i["id"],), body={"status": i["status"]})
        if command == "hub_get_wake_policy":
            return _call("GET", "/ca/wakes/policy")
        if command == "hub_set_wake_policy":
            return _call("PUT", "/ca/wakes/policy", body={"policy": i["policy"]})
        if command == "hub_append_journal":
            return _call("POST", "/ca/journal", body={"agent": i["agent"], "entry": i["entry"]})
        if command == "hub_list_audit_events":
            return _call("GET", "/ca/audit", query={"pending_only": _bool_query(i.get("pendingOnly"))})
        if command == "hub_approve_audit":
            return _call("POST", "/ca/audit/{id}/approve", args=(i["id"],))
        if command == "hub_quarantine_audit":
            return _call("POST", "/ca/audit/{id}/quarantine", args=(i["id"],))
        if command == "hub_export_markdown":
            return _call("POST", "/ca/export/markdown")
        if command == "hub_export_markdown_git":
            return _call("POST", "/ca/export/markdown-git", body={"message": i.get("message")})
        if command == "hub_data_dir":
            return _call("GET", "/ca/export/data-dir")
        if command == "hub_purge_stale_memories":
            return _call("POST", "/ca/memory/purge-stale")
        if command == "hub_age_out_short_term":
            return _call("POST", "/ca/memory/age-out", body={"hours": i.get("hours")})
        if command == "hub_send_tagged_message":
            a = i["args"]
            assert a["isWake"] and not a["isTask"], "the stand-in only covers wake sends"
            tagged_wake_send(a["from"], a["to"], a["body"])
            return None
    except JobError as err:
        return {"error": str(err)}
    raise LookupError(f"no dispatcher entry for {command}")


# ---------------------------------------------------------------------------- normalisation


def _ts_end(b: bytes, i: int) -> int | None:
    """``ts_end`` in store_memory.rs: end of an RFC 3339-looking run at ``i``."""
    pattern = b"dddd-dd-ddTdd:dd:dd"
    if i + len(pattern) > len(b):
        return None
    for k, p in enumerate(pattern):
        c = b[i + k]
        if not (0x30 <= c <= 0x39 if p == ord("d") else c == p):
            return None
    j = i + len(pattern)
    if j < len(b) and b[j] == ord("."):
        j += 1
        while j < len(b) and 0x30 <= b[j] <= 0x39:
            j += 1
    if j < len(b) and b[j] == ord("Z"):
        return j + 1
    if (
        j + 6 <= len(b) and b[j] in b"+-" and 0x30 <= b[j + 1] <= 0x39 and 0x30 <= b[j + 2] <= 0x39
        and b[j + 3] == ord(":") and 0x30 <= b[j + 4] <= 0x39 and 0x30 <= b[j + 5] <= 0x39
    ):
        return j + 6
    return None


class Rec:
    """``Rec`` in store_memory.rs: one fresh, seeded hub per fixture file."""

    def __init__(self, command: str) -> None:
        self.command = command
        # The system temp dir: outside any Git work tree, which hub_export_markdown_git needs.
        self._tmp = tempfile.TemporaryDirectory(prefix="ca-p6-golden-")
        self.root = Path(self._tmp.name)
        self._env = mock.patch.dict(os.environ, {"CA_HOME": str(self.root)})
        self._env.start()
        self.syms: dict[str, str] = {}
        self.norm = g.Normalizer.new()
        self.norm.add_path(str(self.root), "<hub>")
        canonical = os.path.realpath(self.root)
        if canonical != str(self.root):
            self.norm.add_path(canonical, "<hub>")
        self.hashes: dict[str, str] = {}
        self.pending_setup: list[dict] = []
        self.cases: list[dict] = []
        self.seed = self.clean(self._seed())

    def close(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    # -- seed

    def _seed(self) -> dict:
        with open_hub() as hub:
            conn = hub.conn
            for agent in ("claude", "grok", "gemini"):
                conn.execute("UPDATE agents SET team_member = 1 WHERE id = ?", (agent,))
            ws_dir = self.root / "ws-alpha"
            ws_dir.mkdir()
            workspace = workspaces.save_workspace(hub, None, "Alpha", str(ws_dir), None)
            specs = [
                ("alpha", "short_term", "global", "claude", None, "Checkout retry policy",
                 "Retry the checkout payment call three times with exponential backoff before failing.",
                 ["checkout", "payments"]),
                ("beta", "short_term", "global", "grok", None, "Checkout retry follow-up",
                 "Checkout payment retries need backoff and an idempotency key.", ["checkout", "retries"]),
                ("gamma", "episodic", "workspace", "gemini", "/work/alpha", "Release notes cadence",
                 "Release notes are drafted from merged pull requests every Friday.", ["release"]),
                ("delta", "semantic", "global", None, None, None,
                 "The hub database lives in the data directory as hub.db.", ["hub"]),
                ("eps", "short_term", "workspace", "claude", "/work/beta", "Flaky sync test",
                 "The sync merge test is flaky under parallel load.", ["tests"]),
                ("zeta", "short_term", "global", "grok", None, "Old scratch note",
                 "Scratch note superseded by the release plan.", ["scratch"]),
            ]
            ids = []
            for name, tier, scope, agent, ws, title, body, tags in specs:
                memory_id, now = str(uuid.uuid4()), now_rfc3339()
                conn.execute(
                    "INSERT INTO memories(id, scope, workspace_path, tier, agent_id, title, body, tags_json,"
                    " created_at, updated_at, stale, source_event_id, tool)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, NULL)",
                    (memory_id, scope, ws, tier, agent, title, body, to_compact(tags), now, now),
                )
                ids.append(memory_id)
                self.syms[f"m.{name}"] = memory_id
            conn.execute("UPDATE memories SET stale = 1, updated_at = ? WHERE id = ?", (now_rfc3339(), ids[5]))

            def link(src: str, dst: str, relation: str | None, by: str) -> dict:
                rec = {"id": str(uuid.uuid4()), "from_memory_id": src, "to_memory_id": dst,
                       "relation": relation, "created_by": by, "created_at": now_rfc3339()}
                conn.execute("INSERT INTO memory_links(id, from_memory_id, to_memory_id, relation, created_by,"
                             " created_at) VALUES (:id, :from_memory_id, :to_memory_id, :relation, :created_by,"
                             " :created_at)", rec)
                return rec

            link1 = link(ids[2], ids[3], "supports", "gemini")
            link2 = link(ids[3], ids[4], None, "human")

            def send(sender: str, to: str, kind: str, body: str, subject: str | None,
                     ws: str | None, task: str | None) -> dict:
                rec = {"id": str(uuid.uuid4()), "from_agent": sender, "to_agent": to, "workspace_path": ws,
                       "task_id": task, "kind": kind, "status": "pending", "subject": subject, "body": body,
                       "created_at": now_rfc3339(), "acked_at": None}
                conn.execute("INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind,"
                             " status, subject, body, created_at, acked_at) VALUES (:id, :from_agent, :to_agent,"
                             " :workspace_path, :task_id, :kind, :status, :subject, :body, :created_at,"
                             " :acked_at)", rec)
                return rec

            dm = send("human", "claude", "message", f"Please review [Memory #{ids[0]}] before standup.",
                      "channel:general", None, None)
            team = [send("human", member, "message", "Standup moved to 10:00.", "channel:general:standup",
                         None, None) for member in ("claude", "gemini", "grok")]
            post = send("grok", "human", "message", "Build is green on main.", "channel:general", None, None)
            handoff = send("grok", "claude", "handoff", "Handing off the checkout retry work.", None,
                           "/work/alpha", "task-7")
            channel = {"id": "design-review", "name": "#design-review", "topic": "UI reviews",
                       "builtin": False, "created_at": now_rfc3339()}
            conn.execute("INSERT INTO chat_channels(id, name, topic, builtin, created_at, deleted_at)"
                         " VALUES (:id, :name, :topic, 0, :created_at, NULL)", channel)
            session = {"id": str(uuid.uuid4()), "name": "Release sync", "created_at": now_rfc3339(),
                       "member_ids": ["claude", "grok"], "workspace_id": None}
            conn.execute("INSERT INTO work_sessions(id, name, created_at) VALUES (?, ?, ?)",
                         (session["id"], session["name"], session["created_at"]))
            for member in session["member_ids"]:
                conn.execute("INSERT INTO work_session_members(session_id, agent_id, created_at)"
                             " VALUES (?, ?, ?)", (session["id"], member, session["created_at"]))
            memories = [self._memory(hub, memory_id) for memory_id in ids]
        self.syms["msg.dm"] = dm["id"]
        for n, message in enumerate(team):
            self.syms[f"msg.team.{n}"] = message["id"]
        self.syms.update({"msg.post": post["id"], "msg.handoff": handoff["id"], "session": session["id"],
                          "ws.alpha": workspace["id"], "link.gd": link1["id"], "link.de": link2["id"]})
        return {
            "team_members": ["claude", "grok", "gemini"],
            "workspace": workspace,
            "memories": memories,
            "memory_symbols": ["alpha", "beta", "gamma", "delta", "eps", "zeta (marked stale)"],
            "links": [link1, link2],
            "messages": {"dm": dm, "team": team, "post": post, "handoff": handoff},
            "channel": channel,
            "work_session": session,
        }

    @staticmethod
    def _memory(hub, memory_id: str) -> dict:
        return next(m for m in all_memories(hub) if m["id"] == memory_id)

    # -- symbols and normalisation

    def sym(self, name: str) -> str:
        return self.syms[name]

    def bind(self, name: str, result: object) -> None:
        if isinstance(result, str):
            self.syms[name] = result
        elif isinstance(result, list):
            for n, item in enumerate(result):
                self.bind(f"{name}.{n}", item)
        elif isinstance(result, dict):
            self.syms[name] = result["id"]
        else:
            raise ValueError(f"cannot bind {result!r}")

    def resolve(self, value: object) -> object:
        if isinstance(value, str):
            if value.startswith("$") and not value.startswith("${"):
                return self.sym(value[1:])
            return value
        if isinstance(value, list):
            return [self.resolve(v) for v in value]
        if isinstance(value, dict):
            return {k: self.resolve(v) for k, v in value.items()}
        return value

    def clean(self, value: object) -> object:
        return self.norm.normalize(self._prep(value))

    def _prep(self, value: object) -> object:
        if isinstance(value, str):
            return self._mask(value)
        if isinstance(value, list):
            return [self._prep(v) for v in value]
        if isinstance(value, dict):
            out = {}
            for key in sorted(value):  # serde_json::Map is a BTreeMap
                item = value[key]
                if isinstance(item, str) and key.endswith("_hash"):
                    out[key] = self.hashes.setdefault(item, f"<hash:{len(self.hashes) + 1}>")
                else:
                    out[key] = self._prep(item)
            return out
        return value

    def _mask(self, s: str) -> str:
        b = s.encode("utf-8")
        out = bytearray()
        i = last = 0
        while i < len(b):
            end = _ts_end(b, i)
            if end is not None and is_rfc3339(b[i:end].decode("ascii")):
                out += b[last:i] + self.norm.normalize_str(b[i:end].decode("ascii")).encode("utf-8")
                i = last = end
                continue
            i += 1
        out += b[last:]
        return out.decode("utf-8")

    # -- cases

    def setup(self, op: dict) -> None:
        resolved = self.resolve(op)
        kind = resolved["op"]
        if kind == "command":
            result = dispatch(resolved["command"], resolved["input"])
            if isinstance(result, dict) and "error" in result:
                raise AssertionError(f"setup {op} failed: {result['error']}")
        elif kind == "settings.set_orchestration":
            args = resolved["args"]
            value = "true" if args["value"] else "false"
            # The keys SettingsStore::save writes that a read needs; the rest default.
            (self.root / "settings.toml").write_text(
                f"schema_version = {CURRENT_SETTINGS_SCHEMA}\n\n[storage]\nbackup_retention = 5\n\n"
                f"[orchestration]\n{args['key']} = {value}\n",
                encoding="utf-8",
            )
            result = None
        elif kind == "sql.set_meta":
            args = resolved["args"]
            with open_hub() as hub:
                hub.conn.execute("INSERT INTO meta(key, value) VALUES (?, ?)"
                                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                                 (args["key"], args["value"]))
            result = None
        else:
            raise ValueError(f"unknown setup op {kind}")
        if "bind" in op:
            self.bind(op["bind"], result)
        recorded = {k: v for k, v in resolved.items() if k != "bind"}
        self.pending_setup.append(recorded)

    def case(self, raw_input: dict) -> None:
        resolved = self.resolve(raw_input)
        output = dispatch(self.command, resolved)
        case: dict[str, object] = {}
        if self.pending_setup:
            case["setup"] = self.clean(self.pending_setup)
            self.pending_setup = []
        case["input"] = self.clean(resolved)
        case["output"] = self.clean(output)
        self.cases.append(case)

    def effects(self, value: object) -> None:
        self.cases[-1]["effects"] = self.clean(value)

    def note(self, text: str) -> None:
        self.cases[-1]["note"] = text

    def text(self) -> str:
        assert not self.pending_setup, "setup without a case"
        return g.to_fixture_text(self.cases)

    # -- effect readers

    def wake_file(self, wake_id: str) -> object:
        try:
            return json.loads(wakes.wake_file(self.root, wake_id).read_text(encoding="utf-8"))
        except OSError:
            return None


def all_memories(hub) -> list[dict]:
    """``list_memories(None, None, None, true)``: every memory, newest first, at most 200."""
    cols = ("id, scope, workspace_path, tier, agent_id, title, body, tags_json, created_at, updated_at,"
            " stale, source_event_id, tool")
    names = [c.strip() for c in cols.split(",")]
    rows = hub.conn.execute(f"SELECT {cols} FROM memories ORDER BY created_at DESC LIMIT 200").fetchall()
    out = []
    for row in rows:
        record = dict(zip(names, row))
        record["stale"] = record["stale"] != 0
        out.append(record)
    return out


def cmd(command: str, value: dict, bind: str | None = None) -> dict:
    op = {"op": "command", "command": command, "input": value}
    if bind is not None:
        op["bind"] = bind
    return op


def tagged(sender: str, to: list[str], is_task: bool, is_wake: bool, body: str) -> dict:
    return {"args": {"from": sender, "to": to, "isTask": is_task, "isWake": is_wake, "subject": None,
                     "workspace": None, "task": None, "sessionId": None, "body": body}}


def list_agents_record(agent_id: str) -> dict | None:
    with open_hub() as hub:
        return next((a for a in store_agents.list_agents(hub) if a["id"] == agent_id), None)
