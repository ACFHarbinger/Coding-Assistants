"""Replays ``fixtures/golden/store_memory`` for the messaging lane (P6 part 1), byte for byte.

The recorder for this area (``crates/hub/src/golden_rec/store_memory.rs``) has no script file:
its script is the ``rec_*`` functions. ``Rec`` below ports the recorder (seed, ``$symbol``
resolution, ``${p8:...}`` prefixes, normalisation order) and ``SCRIPTS`` transcribes the
``rec_*`` bodies of the 22 commands this lane owns. Every call goes through the route
functions, with the Tauri camelCase inputs mapped to the routes' snake_case bodies.

Seed and setup steps that belong to other lanes (memories, links, roles, the wake policy,
``settings.toml``) are written here with plain SQL or files.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import uuid
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.store import channels, messages, open_hub, sessions, team, workspaces
from src.agents.store.memories import get_memory
from src.agents.store.clock import now_rfc3339
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from src.shared.request import Request

AREA = "store_memory"


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def invoke(method: str, path: str, *, args: tuple = (), query: dict | None = None, body: dict | None = None):
    q = {k: [v] for k, v in (query or {}).items() if v is not None}
    try:
        return route(method, path).call(Request(args=args, query=q, json=body))
    except JobError as err:
        raise g.CommandError(str(err)) from err


def _flat(args: dict, renames: dict[str, str]) -> dict:
    return {renames.get(k, k): v for k, v in args.items()}


# Tauri command -> how its fixture input reaches the route.
DISPATCH: dict[str, Callable[[dict], object]] = {
    "hub_send_message": lambda i: invoke("POST", "/ca/messages", body=dict(i["args"])),
    "hub_send_tagged_message": lambda i: invoke(
        "POST", "/ca/messages/tagged",
        body=_flat(i["args"], {"isTask": "is_task", "isWake": "is_wake", "sessionId": "session_id"}),
    ),
    "hub_send_session_message": lambda i: invoke(
        "POST", "/ca/sessions/messages", body=_flat(i["args"], {"sessionId": "session_id"})
    ),
    "hub_list_tagged_send_outcomes": lambda i: invoke("GET", "/ca/messages/tagged", query={"subject": i["subject"]}),
    "hub_poll_messages": lambda i: invoke(
        "POST", "/ca/messages/poll", body={"to": i["to"], "mark_acked": i.get("markAcked")}
    ),
    "hub_list_messages": lambda i: invoke("GET", "/ca/messages", query={"to": i.get("to"), "status": i.get("status")}),
    "hub_mark_read": lambda i: invoke("POST", "/ca/messages/read", body={"agent": i["agent"], "scope": i["scope"]}),
    "hub_list_read_markers": lambda i: invoke("GET", "/ca/messages/read", query={"scope": i["scope"]}),
    "hub_list_channels": lambda i: invoke("GET", "/ca/channels"),
    "hub_create_channel": lambda i: invoke("POST", "/ca/channels", body={"name": i["name"], "topic": i.get("topic")}),
    "hub_delete_channel": lambda i: invoke("DELETE", "/ca/channels", query={"id": i["id"]}),
    "hub_list_channel_messages": lambda i: invoke(
        "GET", "/ca/channels/messages",
        query={"channel": i["channel"], "limit": None if i.get("limit") is None else str(i["limit"])},
    ),
    "hub_list_message_memories": lambda i: invoke("GET", "/ca/messages/{id}/memories", args=(i["messageId"],)),
    "hub_list_team_members": lambda i: invoke("GET", "/ca/team"),
    "hub_set_team_member": lambda i: invoke("PATCH", "/ca/team", body={"id": i["id"], "enrolled": i["enrolled"]}),
    "hub_create_work_session": lambda i: invoke(
        "POST", "/ca/sessions",
        body={"name": i["name"], "member_ids": i.get("memberIds"), "workspace_id": i.get("workspaceId")},
    ),
    "hub_list_work_sessions": lambda i: invoke("GET", "/ca/sessions"),
    "hub_add_work_session_member": lambda i: invoke(
        "POST", "/ca/sessions/members", body={"session_id": i["sessionId"], "agent_id": i["agentId"]}
    ),
    "hub_set_message_status": lambda i: invoke(
        "PATCH", "/ca/messages/{id}/status", args=(i["id"],), body={"status": i["status"]}
    ),
    "hub_update_message": lambda i: invoke("PATCH", "/ca/messages/{id}", args=(i["id"],), body={"body": i["body"]}),
    "hub_delete_message": lambda i: invoke("DELETE", "/ca/messages/{id}", args=(i["id"],)),
    "hub_tagged_send_counts": lambda i: invoke("GET", "/ca/messages/counts"),
}

# ---------------------------------------------------------------------------- the recorder


def _ts_end(s: str, i: int) -> int | None:
    """``ts_end`` in store_memory.rs: the end of an RFC 3339 time that starts at ``i``."""
    pattern = "dddd-dd-ddTdd:dd:dd"
    if i + len(pattern) > len(s):
        return None
    for k, p in enumerate(pattern):
        c = s[i + k]
        if not (c in "0123456789" if p == "d" else c == p):
            return None
    j = i + len(pattern)
    if j < len(s) and s[j] == ".":
        j += 1
        while j < len(s) and s[j] in "0123456789":
            j += 1
    if j < len(s) and s[j] == "Z":
        return j + 1
    digits = "0123456789"
    if (
        j + 6 <= len(s)
        and s[j] in "+-"
        and s[j + 1] in digits
        and s[j + 2] in digits
        and s[j + 3] == ":"
        and s[j + 4] in digits
        and s[j + 5] in digits
    ):
        return j + 6
    return None


class Rec:
    """Port of ``golden_rec::store_memory::Rec`` over the Python routes."""

    def __init__(self, command: str) -> None:
        self.command = command
        self._tmp = tempfile.TemporaryDirectory(prefix="ca-golden-")
        self.root = Path(self._tmp.name)
        self._env = mock.patch.dict(os.environ, {"CA_HOME": str(self.root)})
        self._env.start()
        self.norm = g.Normalizer.new()
        self.norm.add_path(str(self.root), "<hub>")
        canonical = self.root.resolve()
        if canonical != self.root:
            self.norm.add_path(str(canonical), "<hub>")
        self.syms: dict[str, str] = {}
        self.hashes: dict[str, str] = {}
        self.prefixes: list[tuple[str, str]] = []
        self.pending_setup: list[object] = []
        self.cases: list[dict] = []
        self.seed = self.clean(self._seed())

    def close(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    # -- the seed ---------------------------------------------------------------------

    def _seed(self) -> dict:
        with open_hub(self.root) as hub:
            for agent in ("claude", "grok", "gemini"):
                team.set_team_member(hub, agent, True)
            ws_dir = self.root / "ws-alpha"
            ws_dir.mkdir(parents=True, exist_ok=True)
            workspace = workspaces.save_workspace(hub, None, "Alpha", str(ws_dir), None)
            memories = (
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
            )
            ids = []
            for name, tier, scope, agent, ws, title, body, tags in memories:
                memory_id, now = str(uuid.uuid4()), now_rfc3339()
                hub.conn.execute(  # write_memory (lane P5); no vector
                    "INSERT INTO memories(id, scope, workspace_path, tier, agent_id, title, body, tags_json,"
                    " created_at, updated_at, stale, source_event_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL)",
                    (memory_id, scope, ws, tier, agent, title, body, to_compact(tags), now, now),
                )
                ids.append(memory_id)
                self.syms[f"m.{name}"] = memory_id
            hub.conn.execute("UPDATE memories SET stale = 1, updated_at = ? WHERE id = ?", (now_rfc3339(), ids[5]))
            link1 = self._link(hub, ids[2], ids[3], "supports", "gemini")
            link2 = self._link(hub, ids[3], ids[4], None, "human")
            dm = messages.send_message(
                hub, "human", "claude", "message", f"Please review [Memory #{ids[0]}] before standup.",
                "channel:general",
            )
            team_rows = messages.send_message_to_team(
                hub, "human", "message", "Standup moved to 10:00.", "channel:general:standup"
            )
            post = messages.send_message(hub, "grok", "human", "message", "Build is green on main.", "channel:general")
            handoff = messages.send_message(
                hub, "grok", "claude", "handoff", "Handing off the checkout retry work.", None, "/work/alpha", "task-7"
            )
            channel = channels.create_channel(hub, "Design Review", "UI reviews")
            session = sessions.create_work_session(hub, "Release sync", ["claude", "grok"], None)
            memory_records = [get_memory(hub, i) for i in ids]
        self.syms.update({
            "ws.alpha": workspace["id"], "link.gd": link1["id"], "link.de": link2["id"], "msg.dm": dm["id"],
            "msg.post": post["id"], "msg.handoff": handoff["id"], "session": session["id"],
        })
        for i, row in enumerate(team_rows):
            self.syms[f"msg.team.{i}"] = row["id"]
        return {
            "team_members": ["claude", "grok", "gemini"],
            "workspace": workspace,
            "memories": memory_records,
            "memory_symbols": ["alpha", "beta", "gamma", "delta", "eps", "zeta (marked stale)"],
            "links": [link1, link2],
            "messages": {"dm": dm, "team": team_rows, "post": post, "handoff": handoff},
            "channel": channel,
            "work_session": session,
        }

    @staticmethod
    def _link(hub, from_id: str, to_id: str, relation: str | None, by: str) -> dict:
        link = {"id": str(uuid.uuid4()), "from_memory_id": from_id, "to_memory_id": to_id,
                "relation": relation, "created_by": by, "created_at": now_rfc3339()}
        hub.conn.execute(  # link_memories (lane P5)
            "INSERT INTO memory_links(id, from_memory_id, to_memory_id, relation, created_by, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            tuple(link.values()),
        )
        return link

    # -- symbols and normalisation ----------------------------------------------------

    def sym(self, name: str) -> str:
        return self.syms[name]

    def bind(self, name: str, result: object) -> None:
        if isinstance(result, str):
            self.syms[name] = result
        elif isinstance(result, list):
            for i, item in enumerate(result):
                self.bind(f"{name}.{i}", item)
        elif isinstance(result, dict):
            self.syms[name] = result["id"]
        else:
            raise ValueError(f"cannot bind {result!r}")

    def resolve(self, value: object) -> object:
        if isinstance(value, str):
            if value.startswith("$") and not value.startswith("${"):
                return self.sym(value[1:])
            out, rest = [], value
            while (start := rest.find("${")) != -1:
                out.append(rest[:start])
                end = rest.index("}", start)
                out.append(self.interpolate(rest[start + 2:end]))
                rest = rest[end + 1:]
            out.append(rest)
            return "".join(out)
        if isinstance(value, list):
            return [self.resolve(v) for v in value]
        if isinstance(value, dict):
            return {k: self.resolve(v) for k, v in value.items()}
        return value

    def interpolate(self, name: str) -> str:
        if name.startswith("p8:"):
            memory_id = self.sym(name[3:])
            prefix = memory_id[:8]
            label = self.norm.normalize_str(memory_id)
            if not any(p == prefix for p, _ in self.prefixes):
                self.prefixes.append((prefix, f"<prefix8:{label}>"))
            return prefix
        return self.sym(name)

    def clean(self, value: object) -> object:
        return self._post(self.norm.normalize(self._prep(value)))

    def _prep(self, value: object) -> object:
        if isinstance(value, str):
            return self._mask_embedded_ts(value)
        if isinstance(value, list):
            return [self._prep(v) for v in value]
        if isinstance(value, dict):
            out = {}
            for key in sorted(value):
                item = value[key]
                if key.endswith("_hash") and isinstance(item, str):
                    out[key] = self.hashes.setdefault(item, f"<hash:{len(self.hashes) + 1}>")
                else:
                    out[key] = self._prep(item)
            return out
        return value

    def _mask_embedded_ts(self, s: str) -> str:
        out, i, last = [], 0, 0
        while i < len(s):
            end = _ts_end(s, i)
            if end is not None and g.is_rfc3339(s[i:end]):
                out.append(s[last:i])
                out.append(self.norm.normalize_str(s[i:end]))
                i = last = end
                continue
            i += 1
        out.append(s[last:])
        return "".join(out)

    def _post(self, value: object) -> object:
        if isinstance(value, str):
            for prefix, label in self.prefixes:
                value = value.replace(prefix, label)
            return value
        if isinstance(value, list):
            return [self._post(v) for v in value]
        if isinstance(value, dict):
            return {k: self._post(v) for k, v in value.items()}
        return value

    # -- cases ------------------------------------------------------------------------

    def call(self, command: str, i: dict) -> object:
        if command == "hub_set_wake_policy":  # lane P6 part 2: set_wake_policy
            policy = i["policy"]
            text = json.dumps(
                {"default_requires_human_gate": policy["default_requires_human_gate"],
                 "allow_auto_wake": policy["allow_auto_wake"]},
                separators=(",", ":"),
            )
            with open_hub(self.root) as hub:
                hub.conn.execute(
                    "INSERT INTO meta(key, value) VALUES ('wake_policy', ?)"
                    " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (text,),
                )
            return policy
        return DISPATCH[command](i)

    def setup(self, op: dict) -> None:
        resolved = self.resolve(op)
        kind = resolved["op"]
        if kind == "command":
            result = self.call(resolved["command"], resolved["input"])
        elif kind == "store.upsert_role":  # lane P7
            a = resolved["args"]
            now = now_rfc3339()
            with open_hub(self.root) as hub:
                hub.conn.execute(
                    "INSERT INTO roles(id, display_name, is_builtin, daily_ungated_quota, max_broadcast_recipients,"
                    " can_archive_messages, can_update_agent_roles, can_allocate_tasks, responsibilities_json,"
                    " created_at, updated_at) VALUES (?, ?, 0, ?, ?, 0, 0, 0, '[]', ?, ?)",
                    (a["id"], a["display_name"], a["daily_ungated_quota"], a["max_broadcast_recipients"], now, now),
                )
            result = a["id"]
        elif kind == "store.assign_agent_role":  # lane P7
            a = resolved["args"]
            with open_hub(self.root) as hub:
                hub.conn.execute(
                    "INSERT OR IGNORE INTO agent_role_assignments(agent_id, role_id, assigned_at) VALUES (?, ?, ?)",
                    (a["agent_id"], a["role_id"], now_rfc3339()),
                )
            result = None
        elif kind == "settings.set_orchestration":  # lane P10 writes settings.toml
            a = resolved["args"]
            value = "true" if a["value"] else "false"
            text = f"schema_version = 1\n\n[storage]\nbackup_retention = 10\n\n[orchestration]\n{a['key']} = {value}\n"
            (self.root / "settings.toml").write_text(text, encoding="utf-8")
            result = None
        else:
            raise ValueError(f"unknown setup op {kind}")
        if "bind" in op:
            self.bind(op["bind"], result)
        recorded = dict(resolved)
        recorded.pop("bind", None)
        self.pending_setup.append(recorded)

    def case(self, input_: dict) -> None:
        resolved = self.resolve(input_)
        try:
            output = self.call(self.command, resolved)
        except g.CommandError as err:
            output = {"error": str(err)}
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

    # -- effect readers -----------------------------------------------------------------

    def messages_with_subject(self, subject: str) -> list[dict]:
        with open_hub(self.root) as hub:
            return [m for m in messages.list_messages(hub) if m["subject"] == subject]

    def message(self, symbol: str) -> dict | None:
        with open_hub(self.root) as hub:
            return messages.get_message(hub, self.sym(symbol))

    def wakes(self, target: str) -> list[dict]:
        """``list_wakes(Some(target), false)`` (lane P6 part 2)."""
        fields = ("id", "target_agent", "message_id", "reason", "status", "requires_human_gate", "created_at")
        with open_hub(self.root) as hub:
            rows = hub.conn.execute(
                f"SELECT {', '.join(fields)} FROM wake_requests WHERE 1=1 AND target_agent = ?"
                " ORDER BY created_at DESC LIMIT 100",
                (target,),
            ).fetchall()
        return [{**dict(zip(fields, r)), "requires_human_gate": r[5] != 0} for r in rows]

    def team_ids(self) -> list[str]:
        with open_hub(self.root) as hub:
            return [a["id"] for a in team.list_team_members(hub)]

    def session_count(self) -> int:
        with open_hub(self.root) as hub:
            return len(sessions.list_work_sessions(hub))


# ---------------------------------------------------------------------------- the scripts


def cmd(command: str, input_: dict, bind: str | None = None) -> dict:
    op = {"op": "command", "command": command, "input": input_}
    if bind is not None:
        op["bind"] = bind
    return op


def tagged(sender: str, to: list[str], is_task: bool, is_wake: bool, body: str) -> dict:
    return {"args": {
        "from": sender, "to": to, "isTask": is_task, "isWake": is_wake,
        "subject": None, "workspace": None, "task": None, "sessionId": None, "body": body,
    }}


def rec_hub_send_message(r: Rec) -> None:
    def send(sender, to, kind, subject, body):
        return {"args": {"from": sender, "to": to, "kind": kind, "subject": subject,
                         "workspace": None, "task": None, "body": body}}

    r.case(send("human", "claude", None, "channel:general", "Lunch at noon."))
    r.case(send("claude", "kimi", "handoff", None, "Over to you."))
    r.note("unknown agents are upserted on send")
    r.case(send("human", "team", None, None, "Team-wide note."))
    with open_hub(r.root) as hub:
        team_subject = next(m["subject"] for m in messages.list_messages(hub) if m["body"] == "Team-wide note.")
    r.effects({"fan_out": r.messages_with_subject(team_subject)})
    r.note("to=team fans out to every enrolled member except the sender and returns the first row")
    r.case(send("human", "claude", "wake", None, "wake up"))
    r.case(send("human", "claude", "shout", None, "x"))
    r.case(send("human", "claude", None, None, "  "))


def rec_hub_send_tagged_message(r: Rec) -> None:
    r.case(tagged("human", ["claude"], True, False, "ship the release"))
    r.note("a goal (isTask) body is rewritten to start with `/goal [GOAL]`")
    r.case(tagged("human", ["kimi"], True, False, "not on the team"))
    r.case(tagged("human", ["kimi"], False, True, "[WAKE] join us"))
    r.effects({"kimi_wakes": r.wakes("kimi"), "team": r.team_ids()})
    r.case({"args": {
        "from": "human", "to": ["gemini", "claude", "claude", "system", "human"],
        "isTask": True, "isWake": True, "subject": "tagged:release-1",
        "workspace": "/work/alpha", "task": "task-9", "sessionId": "$session", "body": "review the notes",
    }})
    r.note("duplicates, system and the sender are dropped before the per-recipient checks")
    r.case(tagged("human", ["claude"], False, False, "neither"))
    r.case(tagged("human", ["claude"], True, False, "   "))
    r.case(tagged("human", ["system", "human"], False, True, "nobody"))
    r.case({"args": {
        "from": "human", "to": ["claude"], "isTask": True, "isWake": False, "subject": None,
        "workspace": None, "task": None, "sessionId": "missing-session", "body": "x",
    }})
    r.setup({"op": "store.upsert_role", "args": {
        "id": "capped", "display_name": "Capped", "daily_ungated_quota": 0, "max_broadcast_recipients": None,
    }})
    r.setup({"op": "store.assign_agent_role", "args": {"agent_id": "grok", "role_id": "capped"}})
    r.case(tagged("grok", ["claude", "gemini"], False, True, "over quota"))
    r.note("role gate: the send is queued for approval and nothing is delivered")
    r.setup({"op": "settings.set_orchestration", "args": {"key": "auto_enrollment_allowed", "value": False}})
    r.case(tagged("human", ["qwen"], False, True, "please join"))
    r.setup(cmd("hub_set_wake_policy", {"policy": {"default_requires_human_gate": False, "allow_auto_wake": False}}))
    r.case(tagged("human", ["claude"], False, True, "wake denied"))
    r.note("the message is still sent; the denied wake is recorded as wake_denied_policy")


def rec_hub_send_session_message(r: Rec) -> None:
    def send(session, to, subject, body):
        return {"args": {"from": "claude", "sessionId": session, "to": to, "subject": subject,
                         "workspace": None, "task": None, "body": body}}

    r.case(send("$session", ["grok", "claude", "system"], None, "Notes are ready."))
    r.case(send("$session", ["grok"], "channel:session:release", "Second post."))
    r.case(send("$session", ["grok"], "channel:session:release", "Third post."))
    r.note("a reused subject gets a fresh `:<uuid>` suffix")
    r.case(send("$session", ["gemini"], None, "x"))
    r.case(send("$session", ["claude"], None, "x"))
    r.case(send("missing-session", ["grok"], None, "x"))
    r.case(send("$session", ["grok"], None, " "))


def rec_hub_list_tagged_send_outcomes(r: Rec) -> None:
    r.setup(cmd("hub_send_tagged_message", {"args": {
        "from": "human", "to": ["claude", "kimi"], "isTask": True, "isWake": False,
        "subject": "tagged:release-2", "workspace": None, "task": None, "sessionId": None,
        "body": "cut the branch",
    }}))
    r.case({"subject": "tagged:release-2"})
    r.case({"subject": "tagged:unknown"})


def rec_hub_poll_messages(r: Rec) -> None:
    r.case({"to": "claude", "markAcked": False})
    r.case({"to": "claude", "markAcked": None})
    r.case({"to": "claude", "markAcked": None})
    r.case({"to": "nobody", "markAcked": True})


def rec_hub_list_messages(r: Rec) -> None:
    r.case({"to": None, "status": None})
    r.case({"to": "claude", "status": None})
    r.setup(cmd("hub_set_message_status", {"id": "$msg.post", "status": "done"}))
    r.case({"to": None, "status": "done"})
    r.case({"to": None, "status": "bogus"})


def rec_hub_mark_read(r: Rec) -> None:
    r.case({"agent": "claude", "scope": "channel:general"})
    r.case({"agent": "claude", "scope": "channel:general"})
    r.case({"agent": "", "scope": "channel:general"})
    r.case({"agent": "claude", "scope": "  "})


def rec_hub_list_read_markers(r: Rec) -> None:
    r.case({"scope": "channel:general"})
    r.setup(cmd("hub_mark_read", {"agent": "grok", "scope": "channel:general"}))
    r.setup(cmd("hub_mark_read", {"agent": "claude", "scope": "channel:general"}))
    r.setup(cmd("hub_mark_read", {"agent": "claude", "scope": "dm-grok"}))
    r.case({"scope": "channel:general"})
    r.case({"scope": "dm-grok"})


def rec_hub_list_channels(r: Rec) -> None:
    r.case({})
    r.setup(cmd("hub_delete_channel", {"id": "design-review"}))
    r.case({})


def rec_hub_create_channel(r: Rec) -> None:
    r.case({"name": "Ops Room", "topic": "  Incidents  "})
    r.case({"name": "#release_train--v2", "topic": None})
    r.case({"name": "general", "topic": None})
    r.case({"name": "design review", "topic": None})
    r.case({"name": "dm-alerts", "topic": None})
    r.case({"name": "session-x", "topic": None})
    r.case({"name": "!!!", "topic": None})
    r.case({"name": "a" * 41, "topic": None})
    r.setup(cmd("hub_delete_channel", {"id": "design-review"}))
    r.case({"name": "Design-Review", "topic": "   "})
    r.note("re-creating a deleted channel revives the row with a new created_at")


def rec_hub_delete_channel(r: Rec) -> None:
    r.case({"id": "#Design Review"})
    r.case({"id": "design-review"})
    r.case({"id": "general"})
    r.case({"id": ""})


def rec_hub_list_channel_messages(r: Rec) -> None:
    r.case({"channel": "general", "limit": None})
    r.case({"channel": " channel:general ", "limit": 2})
    r.case({"channel": "general", "limit": 0})
    r.note("limit is clamped to 1..=200")
    r.case({"channel": "gen", "limit": None})
    r.case({"channel": "  ", "limit": None})


def rec_hub_list_message_memories(r: Rec) -> None:
    r.case({"messageId": "$msg.dm"})
    r.setup(cmd("hub_send_message", {"args": {
        "from": "human", "to": "grok", "kind": None, "subject": None, "workspace": None, "task": None,
        "body": "See [Memory #${p8:m.beta}], [Memory #deadbeef] and [Memory #${p8:m.beta}].",
    }}, bind="msg.ref"))
    r.case({"messageId": "$msg.ref"})
    r.note("8-char prefixes resolve when unique; unknown references are dropped; repeats count once")
    r.case({"messageId": "$msg.post"})
    r.case({"messageId": "missing"})


def rec_hub_list_team_members(r: Rec) -> None:
    r.case({})
    r.setup(cmd("hub_set_team_member", {"id": "claude", "enrolled": False}))
    r.case({})


def rec_hub_set_team_member(r: Rec) -> None:
    r.case({"id": "kimi", "enrolled": True})
    r.case({"id": "claude", "enrolled": False})
    r.case({"id": "nobody", "enrolled": True})


def rec_hub_create_work_session(r: Rec) -> None:
    def q(name, members, ws):
        return {"name": name, "memberIds": members, "workspaceId": ws}

    r.case(q("  Bug bash  ", ["gemini", "claude"], None))
    r.case(q("Whole team", None, None))
    r.note("memberIds null copies the current team roster")
    r.case(q("Scoped", [], "$ws.alpha"))
    r.case(q("   ", None, None))
    r.case(q("n" * 121, None, None))
    r.case(q("Ghost", ["nobody"], None))
    r.case(q("Blank member", [" "], None))
    r.case(q("Nowhere", None, "missing-workspace"))
    r.effects(r.session_count())
    r.note("effects: session count; failed creates leave no row")


def rec_hub_list_work_sessions(r: Rec) -> None:
    r.case({})
    r.setup(cmd("hub_create_work_session", {"name": "Scoped", "memberIds": ["gemini"], "workspaceId": "$ws.alpha"}))
    r.case({})
    r.note("newest first")


def rec_hub_add_work_session_member(r: Rec) -> None:
    r.case({"sessionId": "$session", "agentId": "gemini"})
    r.case({"sessionId": "$session", "agentId": "gemini"})
    r.case({"sessionId": "missing", "agentId": "gemini"})
    r.case({"sessionId": "$session", "agentId": "nobody"})


def rec_hub_set_message_status(r: Rec) -> None:
    r.case({"id": "$msg.dm", "status": "acked"})
    r.case({"id": "$msg.dm", "status": "pending"})
    r.note("acked_at is kept when the status goes back to pending")
    r.case({"id": "$msg.post", "status": "done"})
    r.case({"id": "$msg.post", "status": "cancelled"})
    r.case({"id": "$msg.post", "status": "read"})
    r.case({"id": "missing", "status": "done"})


def rec_hub_update_message(r: Rec) -> None:
    r.case({"id": "$msg.team.1", "body": "Standup moved to 10:30."})
    r.note("a subject with two or more colons groups every copy of the broadcast")
    r.case({"id": "$msg.dm", "body": "Please review it today."})
    r.note("legacy grouping: same sender, body, subject and created_at second")
    r.case({"id": "$msg.post", "body": "edited"})
    r.case({"id": "missing", "body": "edited"})
    r.case({"id": "$msg.dm", "body": "  "})


def rec_hub_delete_message(r: Rec) -> None:
    r.case({"id": "$msg.team.2"})
    r.effects(r.messages_with_subject("channel:general:standup"))
    r.case({"id": "$msg.dm"})
    r.effects(r.message("msg.dm"))
    r.case({"id": "$msg.post"})
    r.case({"id": "missing"})


def rec_hub_tagged_send_counts(r: Rec) -> None:
    r.case({})
    r.setup(cmd("hub_send_tagged_message", tagged("human", ["claude"], True, False, "goal one")))
    r.setup(cmd("hub_send_tagged_message", tagged("human", ["grok"], False, True, "wake one")))
    r.setup(cmd("hub_send_tagged_message", tagged("human", ["gemini"], True, True, "goal and wake")))
    r.setup(cmd("hub_send_tagged_message", tagged("human", ["kimi"], True, False, "refused")))
    r.case({})
    r.note("a send that is both a goal and a wake counts once in tasks; refusals are not counted")


SCRIPTS: dict[str, Callable[[Rec], None]] = {
    "hub_send_message": rec_hub_send_message,
    "hub_send_tagged_message": rec_hub_send_tagged_message,
    "hub_send_session_message": rec_hub_send_session_message,
    "hub_list_tagged_send_outcomes": rec_hub_list_tagged_send_outcomes,
    "hub_poll_messages": rec_hub_poll_messages,
    "hub_list_messages": rec_hub_list_messages,
    "hub_mark_read": rec_hub_mark_read,
    "hub_list_read_markers": rec_hub_list_read_markers,
    "hub_list_channels": rec_hub_list_channels,
    "hub_create_channel": rec_hub_create_channel,
    "hub_delete_channel": rec_hub_delete_channel,
    "hub_list_channel_messages": rec_hub_list_channel_messages,
    "hub_list_message_memories": rec_hub_list_message_memories,
    "hub_list_team_members": rec_hub_list_team_members,
    "hub_set_team_member": rec_hub_set_team_member,
    "hub_create_work_session": rec_hub_create_work_session,
    "hub_list_work_sessions": rec_hub_list_work_sessions,
    "hub_add_work_session_member": rec_hub_add_work_session_member,
    "hub_set_message_status": rec_hub_set_message_status,
    "hub_update_message": rec_hub_update_message,
    "hub_delete_message": rec_hub_delete_message,
    "hub_tagged_send_counts": rec_hub_tagged_send_counts,
}


class MessagingReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)

    def record(self, command: str) -> Rec:
        rec = Rec(command)
        self.addCleanup(rec.close)
        return rec

    def test_seed_matches_the_manifest(self) -> None:
        rec = self.record("_seed")
        stored = g.load_fixture(AREA, "_seed.json")
        self.assertEqual(g.to_fixture_text(rec.seed), g.to_fixture_text(stored["manifest"]))

    def test_every_command_matches_its_fixture_byte_for_byte(self) -> None:
        self.assertEqual(set(SCRIPTS), set(DISPATCH))
        for command, script in SCRIPTS.items():
            with self.subTest(command=command):
                rec = self.record(command)
                script(rec)
                self.assertEqual(g.to_fixture_text(rec.cases), g.fixture_text(AREA, f"{command}.json"))
        # Rust's messaging commands published no event.
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
