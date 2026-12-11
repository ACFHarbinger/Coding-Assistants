"""Lane P6 store behaviour the golden fixtures do not reach: wake edges, the wake policy's
serde errors, journals, retention, the Danger purges, exports with Git, and attachments."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents.store import StoreError, audit, open_hub
from src.agents.store import attachments as att
from src.agents.store import exports, journal, purge, wakes
from src.agents.store.clock import now_rfc3339


def _lock(data_dir: Path) -> None:
    lock = data_dir / "sync" / "lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": os.getpid(), "started_at": now_rfc3339(), "action": "push"}))


class WakeTest(g.TempCaHome, unittest.TestCase):
    def test_wake_file_tracks_a_pending_wake_and_goes_on_resolution(self) -> None:
        with open_hub() as hub:
            wake = wakes.request_wake(hub, "claude", "look", None, False)
            path = wakes.wake_file(hub.data_dir, wake["id"])
            text = path.read_text(encoding="utf-8")
            self.assertFalse(text.endswith("\n"))
            self.assertEqual(json.loads(text)["status"], "pending")
            self.assertEqual(list(json.loads(text)), sorted(json.loads(text)))  # serde_json sorts
            wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED)
            self.assertFalse(path.exists())
            # Back to pending rewrites nothing (the file is gone) and adds no audit row.
            wakes.set_wake_status(hub, wake["id"], wakes.PENDING)
            wakes.set_wake_status(hub, wake["id"], wakes.CANCELLED)
            self.assertEqual(len(audit.list_audit_events(hub.conn)), 1)

    def test_ungated_resolution_writes_no_audit_row(self) -> None:
        with open_hub() as hub:
            wakes.set_wake_policy(hub, {"default_requires_human_gate": False, "allow_auto_wake": True})
            wake = wakes.request_wake(hub, "grok", None, None, False)
            self.assertFalse(wake["requires_human_gate"])
            wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED)
            self.assertEqual(audit.list_audit_events(hub.conn), [])

    def test_channels(self) -> None:
        with open_hub() as hub:
            wake = wakes.request_wake(hub, "grok", None, None, True)
            with self.assertRaisesRegex(StoreError, "unknown wake resolution channel: sms"):
                wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED, " sms ")
            wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED, " discord ")
            process = json.loads(audit.list_audit_events(hub.conn)[0]["process_json"])
            self.assertEqual(process["via"], "discord")

    def test_unwritable_wake_file_gives_rust_io_text(self) -> None:
        with open_hub() as hub:
            shutil.rmtree(hub.data_dir / "wake", ignore_errors=True)
            with self.assertRaises(StoreError) as caught:
                wakes.request_wake(hub, "claude", "r", None, True)
            data_dir = str(hub.data_dir)
        # HubError::Io from fs::write: the io::Error text, and no path for an ANY caller.
        self.assertEqual(str(caught.exception), "io: No such file or directory (os error 2)")
        self.assertNotIn(data_dir, str(caught.exception))

    def test_budget_paused_agent_is_refused(self) -> None:
        with open_hub() as hub:
            hub.conn.execute("INSERT INTO agent_budgets(agent_id, limit_units, spent_units, paused, updated_at)"
                             " VALUES ('grok', 2.5, 3.0, 1, ?)", (now_rfc3339(),))
            with self.assertRaises(StoreError) as caught:
                wakes.request_wake(hub, "grok", None, None, True)
        self.assertEqual(str(caught.exception), "invalid argument: grok is budget-paused (3/2.5 units spent);"
                         " resume_agent() required before new wakes are allowed")

    def test_sync_lock_refuses_requests_and_resolutions(self) -> None:
        with open_hub() as hub:
            wake = wakes.request_wake(hub, "grok", None, None, True)
            _lock(hub.data_dir)
            for call in (lambda: wakes.request_wake(hub, "claude", None, None, True),
                         lambda: wakes.set_wake_status(hub, wake["id"], wakes.DELIVERED),
                         lambda: journal.append_private_journal(hub, "claude", "x")):
                with self.assertRaisesRegex(StoreError, "hub is locked for cloud sync"):
                    call()

    def test_policy_is_stored_in_struct_order(self) -> None:
        with open_hub() as hub:
            wakes.set_wake_policy(hub, {"allow_auto_wake": False, "default_requires_human_gate": True})
            stored = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()[0]
        self.assertEqual(stored, '{"default_requires_human_gate":true,"allow_auto_wake":false}')

    def test_policy_serde_errors(self) -> None:
        cases = {
            "{not json": "key must be a string at line 1 column 2",
            "": "EOF while parsing a value at line 1 column 0",
            "null": "invalid type: null, expected struct WakePolicy at line 1 column 4",
            # Derive errors are placed after end_map/end_seq consumed the bracket (serde_json
            # tests/test.rs: '{}' -> "missing field `inner` at line 1 column 2").
            '{"allow_auto_wake":true}': "missing field `default_requires_human_gate` at line 1 column 24",
            "{}": "missing field `default_requires_human_gate` at line 1 column 2",
            '{ "allow_auto_wake":true }': "missing field `default_requires_human_gate` at line 1 column 26",
            # end_map skips the whitespace after a duplicate key, then fails on the colon.
            '{"allow_auto_wake":true,"allow_auto_wake" :false}': "duplicate field `allow_auto_wake` at line 1 column 42",
            '{"allow_auto_wake":1}': "invalid type: integer `1`, expected a boolean at line 1 column 20",
            '{"x":1,}': "trailing comma at line 1 column 8",
            "[true]": "invalid length 1, expected struct WakePolicy with 2 elements at line 1 column 6",
            "[]": "invalid length 0, expected struct WakePolicy with 2 elements at line 1 column 2",
            '{"default_requires_human_gate":true,"allow_auto_wake":false} x': "trailing characters at line 1 column 62",
        }
        for text, message in cases.items():
            with self.subTest(text=text), self.assertRaises(wakes.SerdeError) as caught:
                wakes.parse_wake_policy(text)
            self.assertEqual(str(caught.exception), message)
        self.assertEqual(wakes.parse_wake_policy(' [false, true] '),
                         {"default_requires_human_gate": False, "allow_auto_wake": True})
        self.assertEqual(wakes.parse_wake_policy('{"x":[1,{"y":null}],"allow_auto_wake":true,'
                                                 '"default_requires_human_gate":false}'),
                         {"default_requires_human_gate": False, "allow_auto_wake": True})

    def test_resolution_hands_waiting_tasks_to_the_tasks_store(self) -> None:
        calls = []
        fake = types.ModuleType("src.agents.store.tasks")
        fake.apply_wake_resolution_to_task = lambda hub, message_id, status: calls.append((message_id, status))
        with open_hub() as hub, mock.patch.dict(sys.modules, {"src.agents.store.tasks": fake}):
            hub.conn.execute("INSERT INTO messages(id, from_agent, to_agent, kind, status, body, created_at, task_id)"
                             " VALUES ('m1', 'human', 'grok', 'handoff', 'pending', 'b', ?, 't1')", (now_rfc3339(),))
            hub.conn.execute("INSERT INTO messages(id, from_agent, to_agent, kind, status, body, created_at)"
                             " VALUES ('m2', 'human', 'grok', 'message', 'pending', 'b', ?)", (now_rfc3339(),))
            for message_id in ("m1", "m2"):
                wake = wakes.request_wake(hub, "grok", None, message_id, True)
                wakes.set_wake_status(hub, wake["id"], wakes.CANCELLED)
        self.assertEqual(calls, [("m1", "cancelled")])  # m2 has no task

    def test_a_broken_tasks_module_is_not_hidden(self) -> None:
        broken = ModuleNotFoundError("No module named 'missing_dependency'", name="missing_dependency")
        with open_hub() as hub, mock.patch.object(wakes.importlib, "import_module", side_effect=broken):
            hub.conn.execute("INSERT INTO messages(id, from_agent, to_agent, kind, status, body, created_at, task_id)"
                             " VALUES ('m1', 'human', 'grok', 'handoff', 'pending', 'b', ?, 't1')", (now_rfc3339(),))
            wake = wakes.request_wake(hub, "grok", None, "m1", True)
            with self.assertRaises(ModuleNotFoundError):
                wakes.set_wake_status(hub, wake["id"], wakes.CANCELLED)


class JournalTest(g.TempCaHome, unittest.TestCase):
    def test_nested_ids_and_traversal(self) -> None:
        with open_hub() as hub:
            path = journal.append_private_journal(hub, "cross/claude", "hello ✓")
            self.assertEqual(path, hub.data_dir / "journals" / "cross" / "claude" / "journal.md")
            self.assertRegex(path.read_text(encoding="utf-8"), r"^\n## \d{4}-.*\+00:00\n\nhello ✓\n$")
            for bad in ("../escape", "/etc", "a//b", ".", "", "a/../../b"):
                with self.subTest(agent=bad), self.assertRaises(StoreError):
                    journal.append_private_journal(hub, bad, "x")
        self.assertFalse((self.tmp / "escape").exists())


class RetentionTest(g.TempCaHome, unittest.TestCase):
    def _memory(self, hub, memory_id: str, tier: str, created_at: str, workspace: str | None = None,
                stale: int = 0) -> None:
        hub.conn.execute("INSERT INTO memories(id, scope, workspace_path, tier, body, created_at, updated_at, stale)"
                         " VALUES (?, 'global', ?, ?, 'b', ?, ?, ?)",
                         (memory_id, workspace, tier, created_at, created_at, stale))

    def test_age_out_and_purge(self) -> None:
        with open_hub() as hub:
            self._memory(hub, "old", "short_term", "2020-01-01T00:00:00+00:00")
            self._memory(hub, "new", "short_term", now_rfc3339())
            self._memory(hub, "old-semantic", "semantic", "2020-01-01T00:00:00+00:00")
            self.assertEqual(purge.mark_short_term_stale_older_than(hub, 72), 1)
            self.assertEqual(purge.mark_short_term_stale_older_than(hub, 2_000_000_000), 0)
            # Rust panics once now - hours falls before chrono's MIN_UTC (-262143-01-01).
            self.assertEqual(purge.mark_short_term_stale_older_than(hub, 2_200_000_000), 0)
            for hours in (2_400_000_000, 2**62):
                with self.assertRaisesRegex(StoreError, "max_age_hours is out of range"):
                    purge.mark_short_term_stale_older_than(hub, hours)
            self.assertEqual(purge.purge_stale_memories(hub), 1)
            ids = [r[0] for r in hub.conn.execute("SELECT id FROM memories ORDER BY id")]
        self.assertEqual(ids, ["new", "old-semantic"])

    def test_workspace_purges_are_audited_and_follow_symlinks(self) -> None:
        real = self.tmp / "real-ws"
        real.mkdir()
        link = self.tmp / "link-ws"
        link.symlink_to(real)
        with open_hub() as hub:
            for n, ws in enumerate((str(link), str(real), "/elsewhere")):
                hub.conn.execute("INSERT INTO messages(id, from_agent, to_agent, workspace_path, kind, status, body,"
                                 " created_at) VALUES (?, 'a', 'b', ?, 'message', 'done', 'x', ?)",
                                 (f"m{n}", ws, now_rfc3339()))
                self._memory(hub, f"k{n}", "episodic", now_rfc3339(), ws)
            self.assertEqual(purge.purge_workspace_data_with_audit(hub, str(link)), (2, 2))
            self.assertEqual(purge.purge_messages_in_workspace_with_audit(hub, "/elsewhere"), 1)
            self.assertEqual(purge.purge_memories_in_workspace_with_audit(hub, "/nowhere"), 0)
            rows = audit.list_settings_audit_events(hub.conn)
            self.assertEqual(audit.verify_audit_chain(hub.conn), 3)
        self.assertEqual([(r["path"], r["operation"], r["status"]) for r in rows], [
            ("workspace-data", "purge:messages=2,memories=2", "approved"),
            ("transcript", "purge:1", "approved"),
            ("memory", "purge:0", "approved"),
        ])
        self.assertEqual(json.loads(rows[0]["process_json"]), {"field": "workspace-data", "scope": str(link)})

    def test_a_failed_audit_rolls_the_purge_back(self) -> None:
        with open_hub() as hub:
            self._memory(hub, "k", "episodic", now_rfc3339(), "/ws")
            with mock.patch.object(purge, "insert_audit_event", side_effect=StoreError("sqlite", "boom")):
                with self.assertRaises(StoreError):
                    purge.purge_memories_in_workspace_with_audit(hub, "/ws")
            self.assertEqual(hub.conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 1)
            self.assertFalse(hub.conn.in_transaction)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ExportGitTest(g.TempCaHome, unittest.TestCase):
    def _git(self, *args: str) -> str:
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["git", "-C", str(self.ca_home), *args], check=True, capture_output=True,
                              text=True, env=env).stdout

    def test_commits_inside_a_work_tree(self) -> None:
        self.ca_home.mkdir(parents=True)
        self._git("init", "-q")
        self._git("config", "user.name", "Test")
        self._git("config", "user.email", "test@example.invalid")
        self._git("config", "commit.gpgsign", "false")
        env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        with open_hub() as hub, mock.patch.dict(os.environ, env):
            first = exports.export_markdown_git(hub, None, "docs: first export")
            self.assertEqual((first["committed"], first["detail"]), (True, "committed"))
            self.assertEqual(first["path"], str(hub.data_dir / "markdown" / "shared_memory.md"))
            self.assertIn("_No handoff messages._", Path(first["path"]).read_text(encoding="utf-8"))
            # The export's timestamp changes every run, so a second run commits again.
            second = exports.export_markdown_git(hub)
            self.assertTrue(second["committed"])
        log = self._git("log", "--format=%s")
        self.assertEqual(log.splitlines(), [exports.DEFAULT_COMMIT_MESSAGE, "docs: first export"])

    def test_outside_a_work_tree_and_without_git(self) -> None:
        with open_hub() as hub:
            with mock.patch.object(exports, "_git", side_effect=FileNotFoundError(2, "No such file or directory")):
                outcome = exports.export_markdown_git(hub)
        self.assertEqual(outcome["detail"], "not inside a Git work tree; commit skipped")


class AttachmentTest(g.TempCaHome, unittest.TestCase):
    def test_round_trip_and_names(self) -> None:
        with open_hub() as hub:
            record = att.save_attachment(hub, "dir\\sub/résumé (1).png", "  image/png ", b"\x00\x01")
            self.assertEqual(record["filename"], "r_sum_ _1_.png")
            self.assertEqual(record["mime"], "image/png")
            self.assertEqual(att.read_attachment(hub, record["id"]), (record, b"\x00\x01"))
            self.assertIsNone(att.read_attachment(hub, "nope"))
            self.assertEqual(att.save_attachment(hub, " / ", "", b"x")["filename"], "attachment")
            with self.assertRaisesRegex(StoreError, "attachment exceeds the 20 MiB limit"):
                att.save_attachment(hub, "big", "", b"\0" * (att.MAX_ATTACHMENT_BYTES + 1))

    def test_base64_matches_the_rust_engine(self) -> None:
        self.assertEqual(att.decode_base64("aGk="), b"hi")
        self.assertEqual(att.decode_base64(""), b"")
        errors = {
            "aGk": "Invalid padding",
            "a===": "Invalid symbol 61, offset 1.",
            "aG=k": "Invalid symbol 61, offset 2.",
            "aGk=aGk=": "Invalid symbol 61, offset 3.",
            "a": "Invalid input length: 1",
            "aGl=": "Invalid last symbol 0x6c ('l') at offset 2, decoded as 0b00100101.",
            "aG k": "Invalid symbol 32, offset 2.",
            "aGk=\n": "Invalid symbol 10, offset 4.",
            "aGk*": "Invalid symbol 42, offset 3.",
        }
        for text, message in errors.items():
            with self.subTest(text=text), self.assertRaises(att.Base64Error) as caught:
                att.decode_base64(text)
            self.assertEqual(str(caught.exception), message)


if __name__ == "__main__":
    unittest.main()
