"""Lane P6 against the golden fixtures, byte for byte.

* ``store_memory/<command>.json`` for the wake, journal, audit, export and retention
  commands: each file is rebuilt by ``journal_replay.Rec`` (a port of the Rust recorder) on a
  fresh seeded hub, through the routes, and compared with the fixture text.
* ``store_work``: the attachment steps of the ``agents`` family and the wake-policy steps of
  the ``policy`` and ``workflow`` families, through ``golden_support.StoreWorkReplay``.
* ``audit``: ``tampered.json`` through ``verify_audit_chain``, and the two ``shape.json`` rows
  this lane writes (a Danger purge and a wake resolution).
"""

from __future__ import annotations

import copy
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
import journal_replay as jr
import test_store_replay
from src.agents.store import audit, open_hub, purge, wakes
from src.agents.store.errors import StoreError
from src.shared.errors import JobError
from src.shared.request import Request

# ---------------------------------------------------------------------------- store_memory scripts
# Each function is the Rust ``rec_<command>`` body (golden_rec/store_memory.rs). Notes are
# copied from the fixture by ``_with_notes``; everything else is produced here.


def rec_hub_request_team_wakes(r: jr.Rec) -> None:
    def q(sender: str, gate: object) -> dict:
        return {"from": sender, "reason": "standup", "messageId": "$msg.team.0", "humanGate": gate}
    r.case(q("human", None))
    r.case(q("human", None))
    r.case(q("claude", True))
    r.setup(jr.cmd("hub_set_wake_policy",
                   {"policy": {"default_requires_human_gate": False, "allow_auto_wake": False}}))
    r.case({"from": "human", "reason": "fresh", "messageId": None, "humanGate": False})


def rec_hub_request_wake(r: jr.Rec) -> None:
    r.case({"target": "claude", "reason": "review", "messageId": "$msg.dm", "humanGate": None})
    with open_hub() as hub:
        first = wakes.list_wakes(hub, "claude", False)[0]["id"]
    r.effects({"wake_file": r.wake_file(first)})
    r.case({"target": "claude", "reason": "review", "messageId": "$msg.dm", "humanGate": None})
    r.case({"target": "newbie", "reason": None, "messageId": None, "humanGate": True})
    r.effects(jr.list_agents_record("newbie"))
    r.setup(jr.cmd("hub_set_wake_policy",
                   {"policy": {"default_requires_human_gate": False, "allow_auto_wake": True}}))
    r.case({"target": "grok", "reason": "auto", "messageId": None, "humanGate": False})
    r.setup(jr.cmd("hub_set_wake_policy",
                   {"policy": {"default_requires_human_gate": False, "allow_auto_wake": False}}))
    r.case({"target": "grok", "reason": "auto again", "messageId": None, "humanGate": False})
    r.case({"target": "grok", "reason": "gated", "messageId": None, "humanGate": True})


def rec_hub_list_wakes(r: jr.Rec) -> None:
    r.case({"target": None, "pendingOnly": None})
    r.setup(jr.cmd("hub_request_wake",
                   {"target": "claude", "reason": "one", "messageId": None, "humanGate": None}, "wake.c"))
    r.setup(jr.cmd("hub_request_wake", {"target": "grok", "reason": "two", "messageId": None, "humanGate": None}))
    r.setup(jr.cmd("hub_resolve_wake", {"id": "$wake.c", "status": "delivered"}))
    r.case({"target": None, "pendingOnly": None})
    r.case({"target": "claude", "pendingOnly": False})
    r.case({"target": None, "pendingOnly": True})


def rec_hub_export_markdown(r: jr.Rec) -> None:
    r.case({})
    r.effects({"shared_memory.md": (r.root / "markdown" / "shared_memory.md").read_text(encoding="utf-8")})
    r.setup({"op": "settings.set_orchestration", "args": {"key": "export_enabled", "value": False}})
    r.case({})


def rec_hub_export_markdown_git(r: jr.Rec) -> None:
    r.case({"message": None})
    r.case({"message": "docs: refresh export"})
    r.setup({"op": "settings.set_orchestration", "args": {"key": "export_enabled", "value": False}})
    r.case({"message": None})


def rec_hub_append_journal(r: jr.Rec) -> None:
    r.case({"agent": "claude", "entry": "Finished the retry review."})
    r.case({"agent": "claude", "entry": "Second entry."})
    r.effects({"journal.md": (r.root / "journals" / "claude" / "journal.md").read_text(encoding="utf-8")})
    r.case({"agent": "claude", "entry": "  "})


def rec_hub_data_dir(r: jr.Rec) -> None:
    r.case({})


def rec_hub_purge_stale_memories(r: jr.Rec) -> None:
    r.case({})
    r.case({})


def rec_hub_age_out_short_term(r: jr.Rec) -> None:
    r.case({"hours": None})
    r.case({"hours": -1})
    r.case({"hours": 0})
    with open_hub() as hub:
        r.effects({"memories": jr.all_memories(hub)})


def rec_hub_resolve_wake(r: jr.Rec) -> None:
    r.setup(jr.cmd("hub_request_wake",
                   {"target": "claude", "reason": "review", "messageId": None, "humanGate": None}, "wake"))
    r.case({"id": "$wake", "status": "delivered"})
    wake_id = r.sym("wake")
    with open_hub() as hub:
        effects = {"wakes": wakes.list_wakes(hub, None, False), "audit": audit.list_audit_events(hub.conn)}
    effects["wake_file"] = r.wake_file(wake_id)
    r.effects(effects)
    r.case({"id": "$wake", "status": "delivered"})
    r.case({"id": "$wake", "status": "pending"})
    r.case({"id": "$wake", "status": "cancelled"})
    with open_hub() as hub:
        r.effects({"audit_rows": len(audit.list_audit_events(hub.conn))})
    r.case({"id": "$wake", "status": "snoozed"})
    r.case({"id": "missing", "status": "delivered"})


def _audit_seed(r: jr.Rec) -> None:
    r.setup(jr.cmd("hub_send_tagged_message", jr.tagged("human", ["claude"], False, True, "wake for audit")))
    r.setup(jr.cmd("hub_list_wakes", {"target": "claude", "pendingOnly": True}, "wakes"))
    r.setup(jr.cmd("hub_resolve_wake", {"id": "$wakes.0", "status": "delivered"}))
    r.setup(jr.cmd("hub_list_audit_events", {"pendingOnly": None}, "audit"))


def rec_hub_list_audit_events(r: jr.Rec) -> None:
    r.case({"pendingOnly": None})
    _audit_seed(r)
    r.case({"pendingOnly": None})
    r.setup(jr.cmd("hub_approve_audit", {"id": "$audit.0"}))
    r.case({"pendingOnly": True})
    r.case({"pendingOnly": False})


def rec_audit_status(r: jr.Rec) -> None:
    _audit_seed(r)
    r.case({"id": "$audit.1"})
    with open_hub() as hub:
        r.effects(audit.list_audit_events(hub.conn))
    r.case({"id": "$audit.1"})
    r.case({"id": "missing"})


def rec_hub_get_wake_policy(r: jr.Rec) -> None:
    r.case({})
    r.setup(jr.cmd("hub_set_wake_policy",
                   {"policy": {"default_requires_human_gate": False, "allow_auto_wake": True}}))
    r.case({})
    r.setup({"op": "sql.set_meta", "args": {"key": "wake_policy", "value": "{not json"}})
    r.case({})


def rec_hub_set_wake_policy(r: jr.Rec) -> None:
    r.case({"policy": {"default_requires_human_gate": False, "allow_auto_wake": False}})
    with open_hub() as hub:
        r.effects(wakes.get_wake_policy(hub))
    r.case({"policy": {"default_requires_human_gate": True, "allow_auto_wake": True}})


SCRIPTS = {
    "hub_request_team_wakes": rec_hub_request_team_wakes,
    "hub_request_wake": rec_hub_request_wake,
    "hub_list_wakes": rec_hub_list_wakes,
    "hub_export_markdown": rec_hub_export_markdown,
    "hub_export_markdown_git": rec_hub_export_markdown_git,
    "hub_append_journal": rec_hub_append_journal,
    "hub_data_dir": rec_hub_data_dir,
    "hub_purge_stale_memories": rec_hub_purge_stale_memories,
    "hub_age_out_short_term": rec_hub_age_out_short_term,
    "hub_resolve_wake": rec_hub_resolve_wake,
    "hub_list_audit_events": rec_hub_list_audit_events,
    "hub_approve_audit": rec_audit_status,
    "hub_quarantine_audit": rec_audit_status,
    "hub_get_wake_policy": rec_hub_get_wake_policy,
    "hub_set_wake_policy": rec_hub_set_wake_policy,
}


def _with_notes(cases: list[dict], recorded: list[dict]) -> list[dict]:
    """Copy each recorded case's ``note`` into the replayed case at the same index."""
    out = []
    for mine, theirs in zip(cases, recorded):
        mine = dict(mine)
        if "note" in theirs:
            mine["note"] = theirs["note"]
        out.append(mine)
    return out + cases[len(recorded):]


class _QuietEvents(unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.published: list[tuple[str, object]] = []
        patcher = mock.patch("src.agents.events.publish",
                             side_effect=lambda t, p: self.published.append((t, p)) or 0)
        patcher.start()
        self.addCleanup(patcher.stop)


class StoreMemoryFixtureTest(_QuietEvents):
    def test_seed_manifest_matches(self) -> None:
        rec = jr.Rec("_seed")
        self.addCleanup(rec.close)
        self.assertEqual(g.to_fixture_text(rec.seed), g.to_fixture_text(g.load_fixture(jr.AREA, "_seed.json")["manifest"]))

    def test_every_lane_command_matches_byte_for_byte(self) -> None:
        for command, script in SCRIPTS.items():
            with self.subTest(command=command):
                rec = jr.Rec(command)
                try:
                    script(rec)
                    recorded = g.load_fixture(jr.AREA, f"{command}.json")
                    rec.cases = _with_notes(rec.cases, recorded)
                    self.assertEqual(rec.text(), g.fixture_text(jr.AREA, f"{command}.json"), command)
                finally:
                    rec.close()
        # None of these commands emitted a Tauri event.
        self.assertEqual(self.published, [])


# ---------------------------------------------------------------------------- store_work

MINE = {
    "hub_save_attachment", "hub_get_attachment", "hub_save_attachment_to_path",
    "hub_get_wake_policy", "hub_set_wake_policy",
}


def store_work_dispatch(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd not in MINE:
        return test_store_replay.dispatch(cx, cmd, payload)
    if cmd == "hub_save_attachment":
        a = payload["args"]
        body = {"filename": a["filename"], "mime": a["mime"], "data_base64": a["dataBase64"]}
        out = jr.route("POST", "/ca/attachments"), (), body
    elif cmd == "hub_get_attachment":
        out = jr.route("GET", "/ca/attachments/{id}"), (payload["id"],), None
    elif cmd == "hub_save_attachment_to_path":
        a = payload["args"]
        out = jr.route("POST", "/ca/attachments/{id}/save-to-path"), (a["id"],), {"target_path": a["targetPath"]}
    elif cmd == "hub_get_wake_policy":
        out = jr.route("GET", "/ca/wakes/policy"), (), None
    else:
        out = jr.route("PUT", "/ca/wakes/policy"), (), {"policy": payload["policy"]}
    row, args, body = out
    try:
        return row.call(Request(args=args, query={}, json=body))
    except JobError as err:
        raise g.CommandError(str(err)) from err


class StoreWorkFixtureTest(_QuietEvents):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _set_home(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def _replay(self, family: str, steps: int | None = None) -> g.ReplayResult:
        replay = g.StoreWorkReplay(store_work_dispatch)
        if steps is not None:
            # Later steps need other lanes' setup steps; stop before them.
            replay.script = copy.deepcopy(replay.script)
            for fam in replay.script["families"]:
                if fam["name"] == family:
                    fam["steps"] = fam["steps"][:steps]
        return replay.run(family, prepare=self._set_home)

    def _compare(self, result: g.ReplayResult, commands: set[str]) -> int:
        compared = 0
        skipped = {step for step, _ in result.skipped}
        for cmd in commands:
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in result.replayed.get(cmd, [])}
            for case in stored["cases"]:
                if case["family"] != result.family or case["step"] in skipped:
                    continue
                key = (case["family"], case["step"])
                self.assertIn(key, mine, f"{cmd} {key} not replayed")
                self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                compared += 1
        return compared

    def test_agents_family_attachment_steps(self) -> None:
        result = self._replay("agents")
        self.assertEqual([step for step, _ in result.skipped], [11, 12, 13, 14, 15])
        self.assertEqual(
            self._compare(result, {"hub_save_attachment", "hub_get_attachment", "hub_save_attachment_to_path"}), 7
        )
        # Steps 11-15 are avatar commands (another lane); 13 reads the avatar's attachment.
        self.assertEqual(
            [cmd for _, cmd in result.skipped].count("hub_get_attachment"), 1
        )

    def test_policy_and_workflow_wake_policy_steps(self) -> None:
        self.assertEqual(self._compare(self._replay("policy", 3), {"hub_get_wake_policy", "hub_set_wake_policy"}), 3)
        self.assertEqual(self._compare(self._replay("workflow", 1), {"hub_set_wake_policy"}), 1)


# ---------------------------------------------------------------------------- audit


def _rebuilt_chain_db(rows: list[dict], folder: Path) -> sqlite3.Connection:
    with open_hub(folder):
        pass
    conn = sqlite3.connect(folder / "hub.db", isolation_level=None)
    for row in rows:
        conn.execute(
            "INSERT INTO audit_events(id, root_path, path, operation, observed_at, process_json, content_hash,"
            " previous_hash, event_hash, status) VALUES (:id, :root_path, :path, :operation, :observed_at,"
            " :process_json, :content_hash, :previous_hash, :event_hash, :status)",
            row,
        )
    return conn


class AuditFixtureTest(unittest.TestCase):
    def test_tampered_chains_give_rusts_verdicts(self) -> None:
        fixture = g.load_fixture("audit", "tampered.json")
        self.assertTrue(fixture["cases"])
        for case in fixture["cases"]:
            with self.subTest(case=case["name"]), tempfile.TemporaryDirectory(prefix="ca-p6-audit-") as tmp:
                conn = _rebuilt_chain_db(case["rows"], Path(tmp))
                try:
                    try:
                        verdict: dict = {"ok": audit.verify_audit_chain(conn)}
                    except StoreError as err:
                        verdict = {"err": str(err)}
                finally:
                    conn.close()
                self.assertEqual(verdict, case["verify_audit_chain"], case["name"])

    def test_purge_and_wake_rows_have_rusts_shape(self) -> None:
        shape = g.load_fixture("audit", "shape.json")["events"]
        purge_row = next(e for e in shape if e["operation"] == "purge:0")
        wake_row = next(e for e in shape if e["operation"] == "wake.resolved")
        with tempfile.TemporaryDirectory(prefix="ca-p6-audit-") as tmp:
            data = Path(tmp) / "hub"
            with open_hub(data) as hub:
                self.assertEqual(purge.purge_messages_in_workspace_with_audit(hub, "/srv/golden-workspace"), 0)
                wake = wakes.request_wake(hub, "grok", "slice", None, True)
                wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED, "telegram")
                rows = audit.list_audit_events(hub.conn)
                self.assertEqual(audit.verify_audit_chain(hub.conn), 2)
            for mine, theirs in zip(rows, (purge_row, wake_row)):
                for key in ("root_path", "path", "operation", "content_hash", "status"):
                    self.assertEqual(mine[key].replace(str(data), "<data_dir>") if isinstance(mine[key], str)
                                     else mine[key], theirs[key], key)
                self.assertEqual(
                    mine["process_json"].replace(wake["id"], "<wake>"),
                    theirs["process_json"].replace(
                        _between(theirs["process_json"], '"wake_id":"', '"'), "<wake>"),
                )


def _between(text: str, start: str, end: str) -> str:
    if start not in text:
        return "\0never"
    rest = text.split(start, 1)[1]
    return rest.split(end, 1)[0]



if __name__ == "__main__":
    unittest.main()
