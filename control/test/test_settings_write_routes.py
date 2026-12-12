"""The settings write, standing-policy and harness-model routes, called through their rows.

Behaviour follows ``src-tauri/src/commands/settings/{settings,standing_policy,harness_models}.rs``:
each write saves ``settings.toml`` and adds settings audit rows; a refusal writes nothing. No
settings command publishes an event. The two Tauri tests in ``src-tauri/src/commands/tests/mod.rs``
that cover these commands are ported under their own names.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from src.agents import routes
from src.agents.routes import settings as family
from src.agents.settings import SettingsStore, harness_models
from src.agents.store.audit import SETTINGS_AUDIT_ROOT
from src.shared.errors import JobError
from src.shared.request import Request

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "keyring_settings"
WS = "/work/alpha"

EXPECTED_ROWS = [
    ("PATCH", "/ca/settings"),
    ("POST", "/ca/settings/reset-field"),
    ("PUT", "/ca/settings/default-workspace"),
    ("PUT", "/ca/settings/default-session"),
    ("POST", "/ca/settings/profiles"),
    ("POST", "/ca/settings/profiles/rename"),
    ("DELETE", "/ca/settings/profiles"),
    ("PUT", "/ca/settings/workspace-default-profile"),
    ("DELETE", "/ca/settings/workspace-default-profile"),
    ("PUT", "/ca/settings/harnesses"),
    ("PATCH", "/ca/settings/orchestration"),
    ("PUT", "/ca/settings/retention-days"),
    ("GET", "/ca/settings/standing-policy"),
    ("PUT", "/ca/settings/standing-policy/confirm-wakes"),
    ("PUT", "/ca/settings/standing-policy/allow-auto-wake"),
    ("GET", "/ca/settings/agent-budgets"),
    ("PUT", "/ca/settings/agent-budgets"),
    ("GET", "/ca/settings/harness-models/options"),
    ("GET", "/ca/settings/harness-models"),
    ("PUT", "/ca/settings/harness-models/model"),
    ("PUT", "/ca/settings/harness-models/effort"),
    ("PUT", "/ca/settings/harness-models/workspace-model"),
    ("DELETE", "/ca/settings/harness-models/workspace-model"),
    ("PUT", "/ca/settings/harness-models/workspace-effort"),
    ("DELETE", "/ca/settings/harness-models/workspace-effort"),
    ("GET", "/ca/settings/network"),  # P14-SERVER-FINISH: CA control's own [network] hosts
    # The TUI's routes (wave L); test_settings_tui_routes.py covers them.
    ("PATCH", "/ca/settings/tui"),
    ("GET", "/ca/settings/backups"),
    ("POST", "/ca/settings/backups/restore"),
    ("POST", "/ca/settings/quarantine"),
]


def call(method: str, path: str, body: dict | None = None, **query: str) -> object:
    row = next(r for r in family.ROUTES if r.method == method and r.path == path)
    result = row.call(Request(args=(), query={k: [v] for k, v in query.items()}, json=body))
    json.dumps(result)  # every answer is JSON-able
    return result


class WriteRoutesCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-settings-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"CA_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch(
            "src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0
        )
        publish.start()
        self.addCleanup(publish.stop)
        self.addCleanup(lambda: self.assertEqual(self.published, []))
        # No route test may run a real harness CLI; the probes are faked where a test needs them.
        spawn = mock.patch(
            "subprocess.Popen", side_effect=AssertionError("a settings test tried to run a process")
        )
        spawn.start()
        self.addCleanup(spawn.stop)

    @property
    def path(self) -> Path:
        return self.home / "settings.toml"

    def store(self) -> SettingsStore:
        return SettingsStore.open(self.path)

    def audit(self) -> list[tuple[str, str, str]]:
        """``(field, scope, action)`` of every settings audit row, oldest first."""
        db = self.home / "hub.db"
        if not db.exists():
            return []
        conn = sqlite3.connect(db)
        try:
            rows = conn.execute(
                "SELECT path, operation, process_json, status FROM audit_events"
                " WHERE root_path = ? ORDER BY rowid",
                (SETTINGS_AUDIT_ROOT,),
            ).fetchall()
        finally:
            conn.close()
        out = []
        for field, action, process, status in rows:
            self.assertEqual(status, "approved")
            self.assertEqual(json.loads(process)["field"], field)
            out.append((field, json.loads(process)["scope"], action))
        return out

    def refused(self, status: int, method: str, path: str, body: dict | None = None, **query: str) -> str:
        with self.assertRaises(JobError) as caught:
            call(method, path, body, **query)
        self.assertEqual(caught.exception.status, status, str(caught.exception))
        return str(caught.exception)


class RowsTest(WriteRoutesCase):
    def test_write_rows_follow_the_read_rows_and_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path) for r in family.ROUTES[4:]], EXPECTED_ROWS)
        self.assertEqual({r.role for r in family.ROUTES}, {routes.OVERSEER})
        listed = [(r.method, r.path) for r in routes.all_routes()]
        self.assertEqual(len(listed), len(set(listed)))


class GeneralTest(WriteRoutesCase):
    def test_update_without_a_change_neither_saves_nor_audits(self) -> None:
        out = call("PATCH", "/ca/settings", {"workspace": None, "patch": {}})
        self.assertEqual(out, self.store().effective(None).to_json())
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_update_backup_retention_global_and_workspace(self) -> None:
        out = call("PATCH", "/ca/settings", {"patch": {"backup_retention": 6}})
        self.assertEqual(out["backup_retention"], 6)
        out = call("PATCH", "/ca/settings", {"workspace": WS, "patch": {"backup_retention": 2}})
        self.assertEqual((out["backup_retention"], out["backup_retention_status"]), (2, "override"))
        store = self.store()
        self.assertEqual(store.snapshot.backup_retention, 6)
        self.assertEqual(store.workspaces[WS].backup_retention, 2)
        self.assertEqual(
            self.audit(),
            [("storage.backup_retention", "global", "update"), ("storage.backup_retention", WS, "update")],
        )

    def test_update_refusals(self) -> None:
        self.assertEqual(
            self.refused(400, "PATCH", "/ca/settings", {"patch": {"backup_retention": 21}}),
            "invalid settings: storage.backup_retention 21 is outside 1..=20",
        )
        self.assertIn("patch.backup_retention must be an integer", self.refused(400, "PATCH", "/ca/settings", {"patch": {"backup_retention": -1}}))
        self.assertIn("patch must be an object", self.refused(400, "PATCH", "/ca/settings", {}))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_reset_field_always_saves_and_audits(self) -> None:
        call("PATCH", "/ca/settings", {"workspace": WS, "patch": {"backup_retention": 2}})
        out = call("POST", "/ca/settings/reset-field", {"workspace": WS, "field": "backup_retention"})
        self.assertEqual(out["backup_retention_status"], "inherited")
        self.assertNotIn(WS, self.store().workspaces)
        # Resetting a field of a workspace with no override still saves and audits.
        call("POST", "/ca/settings/reset-field", {"workspace": "/elsewhere", "field": "scorecard_visibility"})
        self.assertEqual(
            self.audit()[1:],
            [("storage.backup_retention", WS, "reset"), ("orchestration.scorecard_visibility", "/elsewhere", "reset")],
        )
        self.assertIn("field must be one of", self.refused(400, "POST", "/ca/settings/reset-field", {"workspace": WS, "field": "nope"}))

    def test_default_workspace_and_session(self) -> None:
        out = call("PUT", "/ca/settings/default-workspace", {"workspace": WS})
        self.assertEqual(out["default_workspace"], WS)
        call("PUT", "/ca/settings/default-session", {"session": "s-global"})
        out = call("PUT", "/ca/settings/default-session", {"workspace": WS, "session": "s-alpha"})
        self.assertEqual(out["default_session"], "s-alpha")
        call("PUT", "/ca/settings/default-workspace", {"workspace": None})
        store = self.store()
        self.assertIsNone(store.snapshot.default_workspace)
        self.assertEqual(store.snapshot.default_session, "s-global")
        self.assertEqual(
            self.audit(),
            [
                ("general.default_workspace", "global", "update"),
                ("general.default_session", "global", "update"),
                ("general.default_session", WS, "update"),
                ("general.default_workspace", "global", "update"),
            ],
        )

    def test_retention_days(self) -> None:
        call("PUT", "/ca/settings/retention-days", {"days": 30})
        out = call("PUT", "/ca/settings/retention-days", {"workspace": WS, "days": 7})
        self.assertEqual((out["orchestration"]["retention_days"], out["orchestration"]["retention_days_status"]), (7, "override"))
        self.assertEqual(
            self.refused(400, "PUT", "/ca/settings/retention-days", {"workspace": WS, "days": None}),
            "a workspace override needs a concrete retention day count; use settings_reset_field to clear it",
        )
        out = call("PUT", "/ca/settings/retention-days", {"days": None})
        self.assertIsNone(self.store().snapshot.orchestration.retention_days)
        self.assertEqual(
            self.audit(),
            [("orchestration.retention_days", s, "update") for s in ("global", WS, "global")],
        )


class OrchestrationTest(WriteRoutesCase):
    def test_one_audit_row_per_field_in_struct_order(self) -> None:
        patch = {
            "scorecard_visibility": "all_agents",
            "memory_recall_limit": 9,
            "confirm_broadcast": False,
            "a2a_enabled": True,
        }
        out = call("PATCH", "/ca/settings/orchestration", {"workspace": WS, "patch": patch})
        self.assertEqual((out["orchestration"]["memory_recall_limit"], out["orchestration"]["memory_recall_limit_status"]), (9, "override"))
        store = self.store()
        # Global-only fields write the global value even for a workspace call.
        self.assertTrue(store.snapshot.orchestration.a2a_enabled)
        self.assertEqual(store.snapshot.orchestration.scorecard_visibility, "all_agents")
        self.assertEqual(store.snapshot.orchestration.memory_recall_limit, 5)
        self.assertEqual(
            self.audit(),
            [
                ("orchestration.confirm_broadcast", WS, "update"),
                ("orchestration.memory_recall_limit", WS, "update"),
                ("orchestration.a2a_enabled", WS, "update"),
                ("orchestration.scorecard_visibility", WS, "update"),
            ],
        )

    def test_empty_patch_and_refusals_write_nothing(self) -> None:
        call("PATCH", "/ca/settings/orchestration", {"patch": {}})
        self.assertFalse(self.path.exists())
        # u8 range is a body refusal; the store's 1..=20 bound is the store's text.
        self.assertIn("patch.memory_recall_limit must be an integer from 0 to 255", self.refused(400, "PATCH", "/ca/settings/orchestration", {"patch": {"memory_recall_limit": 256}}))
        self.assertEqual(
            self.refused(400, "PATCH", "/ca/settings/orchestration", {"patch": {"confirm_broadcast": False, "memory_recall_limit": 21}}),
            "invalid settings: orchestration.memory_recall_limit must be within 1..=20",
        )
        self.assertIn("patch.sandbox_strictness must be one of", self.refused(400, "PATCH", "/ca/settings/orchestration", {"patch": {"sandbox_strictness": "loose"}}))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])


class ProfilesTest(WriteRoutesCase):
    """Profile routes; behaviour follows ``settings.rs`` and ``store/workspace.rs``."""

    def test_settings_profile_and_harness_commands_are_redacted_and_durable(self) -> None:
        """``settings_profile_and_harness_commands_are_redacted_and_durable`` (commands/tests/mod.rs)."""
        listed = call("POST", "/ca/settings/profiles", {"profile": {
            "name": "work", "provider": "grok", "model": "grok-4", "base_url": "https://api.x.ai",
            "secret": {"kind": "env_var", "name": "XAI_API_KEY"},
        }})
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["secret_badge"], "Env Var $XAI_API_KEY")
        encoded = json.dumps(listed[0])
        self.assertNotIn("sk-", encoded.lower())
        self.assertNotIn("Bearer", encoded)

        renamed = call("POST", "/ca/settings/profiles/rename", {"from": "work", "to": "office"})
        self.assertEqual(renamed[0]["name"], "office")

        effective = call("PUT", "/ca/settings/workspace-default-profile", {"workspace": "/abs/repo", "harness": "grok", "profile": "office"})
        grok = next(entry for entry in effective["harnesses"] if entry["harness"] == "grok")
        self.assertEqual(grok["default_profile"], "office")
        self.assertEqual(grok["default_profile_badge"], "Env Var $XAI_API_KEY")

        harness = call("PUT", "/ca/settings/harnesses", {"settings": {
            "harness": "grok", "executable": "/usr/bin/grok", "workdir": "/abs/ws",
            "capture_polling": False, "inject_permission": True, "default_model": None, "default_effort": None,
        }})
        self.assertEqual(harness["executable"], "/usr/bin/grok")
        self.assertFalse(harness["capture_polling"])
        listed_harnesses = family.harnesses(Request(args=(), query={"workspace": ["/abs/repo"]}))
        self.assertTrue(any(entry["harness"] == "grok" for entry in listed_harnesses))

        call("DELETE", "/ca/settings/workspace-default-profile", workspace="/abs/repo", harness="grok")
        call("DELETE", "/ca/settings/profiles", name="office")
        self.assertEqual(family.profiles(Request(args=(), query={})), [])

        self.refused(400, "POST", "/ca/settings/profiles", {"profile": {
            "name": "bad", "provider": "grok", "model": "sk-secret", "base_url": None,
            "secret": {"kind": "provider_login"},
        }})
        self.refused(400, "PUT", "/ca/settings/harnesses", {"settings": {
            "harness": "grok", "executable": "grok && rm -rf /", "workdir": None,
            "capture_polling": True, "inject_permission": True, "default_model": None, "default_effort": None,
        }})

    def profile(self, name: str, provider: str = "claude", secret: dict | None = None) -> dict:
        return {
            "name": name,
            "provider": provider,
            "model": None,
            "base_url": None,
            "secret": secret or {"kind": "keychain", "id": f"ca.profile.{name}"},
        }

    def test_upsert_rename_remove_and_workspace_default(self) -> None:
        listed = call("POST", "/ca/settings/profiles", {"profile": self.profile("work")})
        self.assertEqual([p["name"] for p in listed], ["work"])
        call("POST", "/ca/settings/profiles", {"profile": self.profile("env", "grok", {"kind": "env_var", "name": "XAI_API_KEY"})})
        out = call("PUT", "/ca/settings/workspace-default-profile", {"workspace": WS, "harness": "claude", "profile": "work"})
        self.assertEqual(self.store().workspaces[WS].default_profiles, {"claude": "work"})
        listed = call("POST", "/ca/settings/profiles/rename", {"from": "work", "to": "office"})
        self.assertEqual([p["name"] for p in listed], ["env", "office"])
        self.assertEqual(self.store().workspaces[WS].default_profiles, {"claude": "office"})
        out = call("DELETE", "/ca/settings/workspace-default-profile", workspace=WS, harness="claude")
        self.assertNotIn(WS, self.store().workspaces)
        self.assertEqual(out["workspace"], WS)
        listed = call("DELETE", "/ca/settings/profiles", name="env")
        self.assertEqual([p["name"] for p in listed], ["office"])
        raw = self.path.read_text(encoding="utf-8")
        # A rename keeps the secret reference: the keychain entry is not moved.
        self.assertIn('name = "office"', raw)
        self.assertIn('secret_ref = "ca.profile.work"', raw)
        self.assertEqual(
            self.audit(),
            [
                ("profile", "global", "upsert:work"),
                ("profile", "global", "upsert:env"),
                ("workspace.default_profile.claude", WS, "update"),
                ("profile", "global", "rename:work->office"),
                ("workspace.default_profile.claude", WS, "reset"),
                ("profile", "global", "remove:env"),
            ],
        )

    def test_refusals(self) -> None:
        call("POST", "/ca/settings/profiles", {"profile": self.profile("work")})
        call("POST", "/ca/settings/profiles", {"profile": self.profile("other")})
        self.assertEqual(self.refused(409, "POST", "/ca/settings/profiles/rename", {"from": "work", "to": "other"}), "profile other already exists")
        self.assertEqual(self.refused(400, "DELETE", "/ca/settings/profiles", name="nope"), "invalid settings: unknown profile nope")
        self.assertEqual(
            self.refused(400, "PUT", "/ca/settings/workspace-default-profile", {"workspace": WS, "harness": "grok", "profile": "work"}),
            "invalid settings: profile work is for provider claude, not grok",
        )
        self.assertIn("profile.secret.kind must be one of", self.refused(400, "POST", "/ca/settings/profiles", {"profile": self.profile("x", secret={"kind": "plain"})}))
        self.assertIn("name is required", self.refused(400, "DELETE", "/ca/settings/profiles"))
        self.assertEqual(len(self.audit()), 2)


class HarnessTest(WriteRoutesCase):
    def harness(self, **changes: object) -> dict:
        record = {
            "harness": "claude",
            "executable": "/opt/synthetic/bin/claude",
            "workdir": None,
            "capture_polling": False,
            "inject_permission": True,
            "default_model": None,
            "default_effort": None,
        }
        record.update(changes)
        return record

    def test_update_harness_keeps_model_and_effort_a_caller_leaves_out(self) -> None:
        call("PUT", "/ca/settings/harness-models/model", {"harness": "claude", "model": " m-1 "})
        call("PUT", "/ca/settings/harness-models/effort", {"harness": "claude", "effort": "high"})
        out = call("PUT", "/ca/settings/harnesses", {"settings": self.harness()})
        self.assertEqual((out["default_model"], out["default_effort"]), ("m-1", "high"))
        self.assertEqual(out["executable"], "/opt/synthetic/bin/claude")
        self.assertEqual(
            self.refused(400, "PUT", "/ca/settings/harnesses", {"settings": self.harness(workdir="relative")}),
            "invalid settings: workdir must be an absolute path",
        )
        self.assertEqual(
            self.audit(),
            [
                ("harness.claude.model", "global", "update"),
                ("harness.claude.effort", "global", "update"),
                ("harness.claude", "global", "update"),
            ],
        )

    def test_workspace_model_and_effort(self) -> None:
        out = call("PUT", "/ca/settings/harness-models/workspace-model", {"workspace": WS, "harness": "grok", "model": "g-ws"})
        self.assertEqual((out["selected_model"], out["selected_model_status"]), ("g-ws", "override"))
        out = call("PUT", "/ca/settings/harness-models/workspace-effort", {"workspace": WS, "harness": "grok", "effort": "low"})
        self.assertEqual(out["selected_effort"], "low")
        call("DELETE", "/ca/settings/harness-models/workspace-model", workspace=WS, harness="grok")
        out = call("DELETE", "/ca/settings/harness-models/workspace-effort", workspace=WS, harness="grok")
        self.assertEqual(out["selected_effort_status"], "inherited")
        self.assertNotIn(WS, self.store().workspaces)
        self.assertEqual(
            self.refused(400, "PUT", "/ca/settings/harness-models/workspace-model", {"workspace": WS, "harness": "grok", "model": " "}),
            "invalid settings: model must not be empty",
        )
        self.assertEqual(
            self.audit(),
            [
                ("harness.grok.model", WS, "override"),
                ("harness.grok.effort", WS, "override"),
                ("harness.grok.model", WS, "reset"),
                ("harness.grok.effort", WS, "reset"),
            ],
        )

    def test_model_options_route_uses_the_catalog(self) -> None:
        harness_models.clear_cache()
        self.addCleanup(harness_models.clear_cache)
        with mock.patch.object(harness_models, "run_probe", return_value=None) as probe:
            out = call("GET", "/ca/settings/harness-models/options", harness="vibe")
            self.assertEqual(out["models"], harness_models.fallback_models("vibe"))
            self.assertEqual(out["effort_options"], [])
            probe.assert_not_called()  # vibe has no CLI probe
        self.assertIn("harness is required", self.refused(400, "GET", "/ca/settings/harness-models/options"))


    def test_all_options_route_and_refresh(self) -> None:
        harness_models.clear_cache()
        self.addCleanup(harness_models.clear_cache)
        answers = {"grok": b"grok-a\n"}
        with mock.patch.object(harness_models, "run_probe", side_effect=lambda argv, _timeout: answers.get(argv[0])) as probe:
            out = call("GET", "/ca/settings/harness-models")
            self.assertEqual(list(out), ["chat", "claude", "deepseek", "gemini", "grok", "opencode", "vibe"])
            self.assertEqual(out["grok"]["models"][0], "grok-a")
            self.assertEqual(out["vibe"]["models"], harness_models.fallback_models("vibe"))
            probes = probe.call_count
            self.assertGreater(probes, 0)
            answers["grok"] = b"grok-b\n"
            self.assertEqual(call("GET", "/ca/settings/harness-models")["grok"]["models"][0], "grok-a")
            self.assertEqual(
                call("GET", "/ca/settings/harness-models/options", harness="grok")["models"][0], "grok-a"
            )
            self.assertEqual(probe.call_count, probes)  # cached
            out = call("GET", "/ca/settings/harness-models", refresh="true")
            self.assertEqual(out["grok"]["models"][0], "grok-b")
            self.assertEqual(probe.call_count, 2 * probes)
            answers["grok"] = b"grok-c\n"
            out = call("GET", "/ca/settings/harness-models/options", harness="grok", refresh="true")
            self.assertEqual(out["models"][0], "grok-c")
            self.assertEqual(call("GET", "/ca/settings/harness-models", refresh="false")["grok"]["models"][0], "grok-c")
        for path, query in (("/ca/settings/harness-models", {}), ("/ca/settings/harness-models/options", {"harness": "grok"})):
            self.assertEqual(self.refused(400, "GET", path, refresh="yes", **query), "refresh must be true or false")


class ConcurrentWritesTest(WriteRoutesCase):
    """The server runs requests on threads; Tauri ran these sync commands one at a time.

    Before ``persist.SAVE_LOCK`` and per-save temp files, two writes at once lost one change,
    or deleted or tore ``settings.toml``.
    """

    def together(self, *calls: tuple) -> None:
        gate = threading.Barrier(len(calls))
        failures: list[BaseException] = []

        def run(method: str, path: str, body: dict) -> None:
            gate.wait()
            try:
                call(method, path, body)
            except BaseException as err:  # noqa: BLE001 - reported below
                failures.append(err)

        threads = [threading.Thread(target=run, args=c) for c in calls]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(failures, [])

    def leftovers(self) -> list[str]:
        return sorted(p.name for p in self.home.iterdir() if p.name.endswith(".tmp"))

    def test_two_different_writes_at_once_keep_both_changes(self) -> None:
        for round_ in range(25):
            home = self.home / f"round-{round_}"
            home.mkdir()
            with mock.patch.dict(os.environ, {"CA_HOME": str(home)}):
                self.together(
                    ("PATCH", "/ca/settings/orchestration", {"patch": {"confirm_broadcast": False}}),
                    ("PUT", "/ca/settings/default-session", {"session": "s1"}),
                )
                store = SettingsStore.open(home / "settings.toml")
            self.assertEqual(store.load.status, "loaded", round_)
            self.assertFalse(store.snapshot.orchestration.confirm_broadcast, round_)
            self.assertEqual(store.snapshot.default_session, "s1", round_)
            self.assertEqual(sorted(p.name for p in home.iterdir() if p.name.endswith(".tmp")), [])

    def test_the_two_wake_flags_at_once_keep_both(self) -> None:
        """Each flag route rewrites the whole wake policy; without the lock the second read
        sees the policy before the first write, and one flag is lost."""
        from src.agents.store import wakes

        real_get, real_set = wakes.get_wake_policy, wakes.set_wake_policy
        reads = []
        second_read = threading.Event()

        def get(hub):
            found = real_get(hub)
            reads.append(dict(found))
            if len(reads) == 2:
                second_read.set()
            return found

        def put(hub, policy):
            second_read.wait(0.5)  # times out when the lock keeps the other route out
            return real_set(hub, policy)

        before = call("GET", "/ca/settings/standing-policy")
        self.assertEqual((before["confirm_wakes"], before["allow_auto_wake"]), (True, True))
        with mock.patch.object(wakes, "get_wake_policy", get), mock.patch.object(wakes, "set_wake_policy", put):
            self.together(
                ("PUT", "/ca/settings/standing-policy/confirm-wakes", {"value": False}),
                ("PUT", "/ca/settings/standing-policy/allow-auto-wake", {"value": False}),
            )
        after = call("GET", "/ca/settings/standing-policy")
        self.assertEqual((after["confirm_wakes"], after["allow_auto_wake"]), (False, False))

    def test_many_writers_lose_nothing(self) -> None:
        harnesses = ("grok", "chat", "claude", "gemini", "opencode", "deepseek", "vibe", "qwen")
        for turn in range(4):
            self.together(
                *(
                    ("PUT", "/ca/settings/harness-models/workspace-model", {"workspace": WS, "harness": h, "model": f"{h}-{turn}"})
                    for h in harnesses
                )
            )
        store = self.store()
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(store.workspaces[WS].default_models, {h: f"{h}-3" for h in harnesses})
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(len(self.audit()), 4 * len(harnesses))


class SaveRefusalTest(WriteRoutesCase):
    def test_an_unusable_file_is_never_overwritten(self) -> None:
        self.path.write_text("this is not toml [[[", encoding="utf-8")
        text = self.refused(409, "PATCH", "/ca/settings", {"patch": {"backup_retention": 4}})
        self.assertTrue(text.startswith(f"refusing to overwrite unusable settings at {self.path}: "), text)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "this is not toml [[[")
        self.assertEqual(self.audit(), [])

    def test_a_comment_kept_through_a_route_write(self) -> None:
        shutil.copyfile(FIXTURES / "settings-comments-input.toml", self.path)
        call("PATCH", "/ca/settings", {"patch": {"backup_retention": 4}})
        self.assertEqual(
            self.path.read_bytes(), (FIXTURES / "settings-comments-after-save.toml").read_bytes()
        )


class StandingPolicyRoutesTest(WriteRoutesCase):
    def test_standing_policy_exposes_and_updates_both_wake_policy_fields(self) -> None:
        """``standing_policy_exposes_and_updates_both_wake_policy_fields`` (commands/tests/mod.rs)."""
        defaults = call("GET", "/ca/settings/standing-policy")
        self.assertTrue(defaults["confirm_wakes"])
        self.assertTrue(defaults["allow_auto_wake"])
        after_gate = call("PUT", "/ca/settings/standing-policy/confirm-wakes", {"value": False})
        self.assertFalse(after_gate["confirm_wakes"])
        self.assertTrue(after_gate["allow_auto_wake"], "unrelated field must be untouched")
        after_auto = call("PUT", "/ca/settings/standing-policy/allow-auto-wake", {"value": False})
        self.assertFalse(after_auto["allow_auto_wake"])
        self.assertFalse(after_auto["confirm_wakes"], "the previous confirm_wakes change must survive this call")
        reread = call("GET", "/ca/settings/standing-policy")
        self.assertFalse(reread["confirm_wakes"])
        self.assertFalse(reread["allow_auto_wake"])

    def test_both_wake_fields_and_budgets(self) -> None:
        out = call("GET", "/ca/settings/standing-policy")
        self.assertEqual((out["confirm_wakes"], out["allow_auto_wake"]), (True, True))
        out = call("PUT", "/ca/settings/standing-policy/confirm-wakes", {"value": False})
        self.assertEqual((out["confirm_wakes"], out["allow_auto_wake"]), (False, True))
        out = call("PUT", "/ca/settings/standing-policy/allow-auto-wake", {"value": False})
        self.assertEqual((out["confirm_wakes"], out["allow_auto_wake"]), (False, False))
        self.assertIn("value must be a boolean", self.refused(400, "PUT", "/ca/settings/standing-policy/confirm-wakes", {"value": "yes"}))
        call("PUT", "/ca/settings/agent-budgets", {"agent_id": "zeta", "limit_units": 3})
        call("PUT", "/ca/settings/agent-budgets", {"agent_id": "alpha", "limit_units": 1.5})
        self.assertEqual([b["agent_id"] for b in call("GET", "/ca/settings/agent-budgets")], ["alpha", "zeta"])
        self.assertEqual(
            self.refused(400, "PUT", "/ca/settings/agent-budgets", {"agent_id": "x", "limit_units": 0}),
            "invalid argument: limit_units must be > 0",
        )
        self.assertFalse(self.path.exists())  # none of this is in settings.toml
        self.assertEqual(
            self.audit(),
            [
                ("orchestration.confirm_wakes", "global", "update"),
                ("orchestration.allow_auto_wake", "global", "update"),
                ("orchestration.agent_budget", "zeta", "update"),
                ("orchestration.agent_budget", "alpha", "update"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
