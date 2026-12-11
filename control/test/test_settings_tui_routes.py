"""The five routes the Rust TUI waited for (wave L, lane tui-routes).

``PATCH /ca/settings/tui``, ``POST /ca/settings/danger/reset-workspace``, ``GET /ca/settings/backups``,
``POST /ca/settings/backups/restore`` and ``POST /ca/settings/quarantine``. Rust has no command for
them: the TUI called ``hub::SettingsStore`` itself, so the oracles are that store's Rust tests
(``crates/hub/src/settings/tests``, commit fd1d01ee) and the TUI's old ``danger_ops.rs`` and
``settings_ops.rs`` (254dd9e8^), named where a test ports one.
"""

from __future__ import annotations

import json
import os
import re
import time
import unittest
from pathlib import Path

from src.agents import routes
from unittest import mock

from src.agents.settings import SettingsStore, harness_ids
from src.shared.errors import JobError
from src.shared.request import Request
from test_settings_write_routes import WS, WriteRoutesCase, call

RESET = ("POST", "/ca/settings/danger/reset-workspace")
BACKUP_NAME = re.compile(r"^settings-\d{8}T\d{9}Z\.toml$")


def patch_tui(body: dict) -> object:
    """A PATCH, then a pause: backup names have millisecond resolution, so saves must not share one."""
    out = call("PATCH", "/ca/settings/tui", body)
    time.sleep(0.003)
    return out


def danger(body: dict | None) -> object:
    row = next(r for r in routes.all_routes() if (r.method, r.path) == RESET)
    result = row.call(Request(args=(), query={}, json=body))
    json.dumps(result)
    return result


class TuiCase(WriteRoutesCase):
    def seed(self) -> None:
        """A saved file with overrides for ``WS`` of every kind, and one for another workspace."""
        store = self.store()
        store.set_workspace_backup_retention(WS, 3)
        store.set_workspace_default_session(WS, "sess")
        store.set_workspace_confirm_broadcast(WS, False)
        store.set_workspace_retention_days(WS, 9)
        store.set_workspace_memory_recall_limit(WS, 4)
        store.set_workspace_sandbox_strictness(WS, "strict")
        store.set_workspace_export_enabled(WS, False)
        store.set_workspace_default_model(WS, "claude", "opus")
        store.set_workspace_default_effort(WS, "claude", "high")
        store.set_workspace_default_model(WS, "gemini", "pro")
        store.set_workspace_confirm_broadcast("/work/beta", False)
        store.save()

    def backups(self) -> list[str]:
        return [p.name for p in self.store().list_backups()]


class TuiPatchTest(TuiCase):
    def test_patch_changes_the_given_keys_and_answers_effective(self) -> None:
        out = call("PATCH", "/ca/settings/tui", {"prefix_chord": "  Ctrl+A ", "high_contrast": False})
        self.assertEqual(out["tui"], {"prefix_chord": "ctrl+a", "unicode_fallback": False,
                                      "bell_notification": True, "high_contrast": False})
        self.assertEqual(out, self.store().effective(None).to_json())
        # GET effective reflects it.
        self.assertEqual(call("GET", "/ca/settings/effective")["tui"]["prefix_chord"], "ctrl+a")
        self.assertEqual(self.audit(), [("tui.prefix_chord", "global", "ctrl+a"),
                                        ("tui.high_contrast", "global", "false")])

    def test_each_toggle_is_one_audit_row_in_struct_order(self) -> None:
        # settings_ops.rs toggle_unicode / toggle_bell / toggle_high_contrast / cycle_prefix.
        call("PATCH", "/ca/settings/tui", {"bell_notification": False, "unicode_fallback": True})
        self.assertEqual(self.audit(), [("tui.unicode_fallback", "global", "true"),
                                        ("tui.bell_notification", "global", "false")])
        tui = self.store().snapshot.tui
        self.assertEqual((tui.unicode_fallback, tui.bell_notification), (True, False))

    def test_an_empty_patch_or_nulls_change_nothing(self) -> None:
        before = call("PATCH", "/ca/settings/tui", {})
        out = call("PATCH", "/ca/settings/tui", {"prefix_chord": None, "high_contrast": None})
        self.assertEqual(out, before)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_a_save_keeps_a_backup_of_the_file_that_loaded(self) -> None:
        patch_tui({"high_contrast": False})
        self.assertEqual(self.backups(), [])  # nothing to back up the first time
        call("PATCH", "/ca/settings/tui", {"high_contrast": True})
        self.assertEqual(len(self.backups()), 1)

    def test_bad_bodies_are_refused_and_nothing_is_saved(self) -> None:
        cases = [
            ({"prefix_chord": 5}, "prefix_chord must be a string or null"),
            ({"unicode_fallback": "yes"}, "unicode_fallback must be a boolean or null"),
            ({"bell_notification": 1}, "bell_notification must be a boolean or null"),
            ({"high_contrast": []}, "high_contrast must be a boolean or null"),
            ({"theme": "dracula"}, "unknown field `theme`, expected one of `prefix_chord`, `unicode_fallback`, "
                                   "`bell_notification`, `high_contrast`"),
            ({"high_contrast": False, "workspace": WS}, "unknown field `workspace`"),
            # set_tui_prefix_chord: blank after trimming.
            ({"high_contrast": False, "prefix_chord": "  "}, "invalid settings: prefix_chord must not be empty"),
        ]
        for body, text in cases:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "PATCH", "/ca/settings/tui", body).startswith(text))
        self.refused(400, "PATCH", "/ca/settings/tui", [])  # not an object
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_an_unusable_file_is_never_overwritten(self) -> None:
        self.path.write_text("not = [valid")
        text = self.refused(409, "PATCH", "/ca/settings/tui", {"high_contrast": False})
        self.assertIn("refusing to overwrite unusable settings", text)
        self.assertEqual(self.path.read_text(), "not = [valid")
        self.assertEqual(self.audit(), [])


class ResetWorkspaceTest(TuiCase):
    def test_reset_clears_every_override_in_one_save_backup_and_audit_row(self) -> None:
        # danger_ops.rs ResetWorkspaceOverrides: every field, then the per-harness maps, one save.
        self.seed()
        self.assertEqual(self.backups(), [])
        claude = self.store().effective_harness(WS, "claude")
        self.assertEqual((claude.selected_model, claude.selected_effort), ("opus", "high"))
        out = danger({"workspace": WS})
        self.assertEqual(out, self.store().effective(WS).to_json())
        store = self.store()
        self.assertNotIn(WS, store.workspaces)
        self.assertIn("/work/beta", store.workspaces)  # another workspace is untouched
        eff = call("GET", "/ca/settings/effective", workspace=WS)
        self.assertEqual((eff["backup_retention_status"], eff["default_session_status"]), ("inherited", "inherited"))
        claude = self.store().effective_harness(WS, "claude")
        self.assertEqual((claude.selected_model_status, claude.selected_effort_status), ("inherited", "inherited"))
        self.assertEqual(self.audit(), [("workspace-overrides", WS, "reset")])
        self.assertEqual(len(self.backups()), 1)

    def test_a_workspace_with_a_profile_pick_is_cleared_too(self) -> None:
        self.seed()
        call("POST", "/ca/settings/profiles", {"profile": {
            "name": "work", "provider": "claude", "model": None, "base_url": None,
            "secret": {"kind": "env_var", "name": "WORK_KEY"}}})
        call("PUT", "/ca/settings/workspace-default-profile", {"workspace": WS, "harness": "claude", "profile": "work"})
        self.assertEqual(self.store().workspaces[WS].default_profiles, {"claude": "work"})
        danger({"workspace": WS})
        self.assertNotIn(WS, self.store().workspaces)
        self.assertEqual(self.audit()[-1], ("workspace-overrides", WS, "reset"))
        self.assertEqual([n for n in self.store().profiles], ["work"])  # the profile itself stays

    def test_kimi_mode_is_kept_as_the_tui_reset_never_touched_it(self) -> None:
        self.seed()
        store = self.store()
        store.set_workspace_kimi_mode(WS, "swarm")
        store.save()
        with mock.patch.object(harness_ids, "kimi_executable", return_value="/opt/kimi/bin/kimi"):
            danger({"workspace": WS})  # its answer lists kimi, whose executable is probed
        over = self.store().workspaces[WS]
        self.assertEqual(over.kimi_mode, "swarm")
        self.assertTrue(over.orchestration.is_empty())
        self.assertEqual(over.default_models, {})

    def test_an_unknown_workspace_still_saves_and_audits_once(self) -> None:
        # The TUI ignored the per-field results (``let _``), saved and audited regardless.
        danger({"workspace": "/nowhere"})
        self.assertEqual(self.audit(), [("workspace-overrides", "/nowhere", "reset")])
        self.assertTrue(self.path.exists())

    def test_bad_bodies_write_nothing(self) -> None:
        for body, status, text in [
            ({}, 400, "workspace must be a string"),
            ({"workspace": 3}, 400, "workspace must be a string"),
            ({"workspace": "  "}, 400, "invalid settings: workspace path must not be empty"),
        ]:
            with self.subTest(body=body):
                with self.assertRaises(JobError) as caught:
                    danger(body)
                self.assertEqual((caught.exception.status, str(caught.exception)), (status, text))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_an_unusable_file_is_never_overwritten(self) -> None:
        self.path.write_text("[[workspace")
        with self.assertRaises(JobError) as caught:
            danger({"workspace": WS})
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(self.path.read_text(), "[[workspace")
        self.assertEqual(self.audit(), [])


class BackupsTest(TuiCase):
    def make_backups(self, count: int) -> list[str]:
        """Each save backs up the file before it; ``count`` saves leave ``count - 1`` backups."""
        store = self.store()
        store.set_backup_retention(20)
        store.save()
        for i in range(count):
            patch_tui({"high_contrast": i % 2 == 0})
        return self.backups()

    def test_the_list_is_file_names_newest_first(self) -> None:
        # persistence.rs list_backups: sorted, reversed; settings-*.toml only.
        self.assertEqual(call("GET", "/ca/settings/backups"), [])
        names = self.make_backups(3)
        self.assertEqual(len(names), 3)
        self.assertEqual(names, sorted(names, reverse=True))
        folder = self.home / "settings-backups"
        (folder / "notes.txt").write_text("x")
        (folder / "settings-x.bak").write_text("x")
        listed = call("GET", "/ca/settings/backups")
        self.assertEqual(listed, names)
        for name in listed:
            self.assertRegex(name, BACKUP_NAME)
            self.assertNotIn("/", name)

    def test_restore_puts_the_backup_in_place_backs_up_the_current_and_audits(self) -> None:
        self.make_backups(2)
        oldest = self.backups()[-1]
        before = (self.home / "settings-backups" / oldest).read_text()
        count = len(self.backups())
        current = self.path.read_text()
        out = call("POST", "/ca/settings/backups/restore", {"name": oldest})
        self.assertEqual(out, oldest)
        self.assertEqual(self.path.read_text(), before)
        names = self.backups()
        self.assertEqual(len(names), count + 1)  # the file it replaced is a backup now
        newest = (self.home / "settings-backups" / names[0]).read_text()
        self.assertEqual(newest, current)
        self.assertEqual(self.audit()[-1], ("settings.file", "global", f"restore:{oldest}"))
        self.assertEqual(self.store().load.status, "loaded")

    def test_restore_changes_what_effective_reports(self) -> None:
        patch_tui({"prefix_chord": "ctrl+x"})
        patch_tui({"prefix_chord": "ctrl+g"})
        names = self.backups()
        self.assertEqual(len(names), 1)  # the file as it was before the second save
        call("POST", "/ca/settings/backups/restore", {"name": names[0]})
        self.assertEqual(call("GET", "/ca/settings/effective")["tui"]["prefix_chord"], "ctrl+x")

    def test_restore_over_an_unusable_file(self) -> None:
        # recovery_ops.rs restore_selected: the recovery modal's path.
        self.make_backups(2)
        good = self.backups()[0]
        self.path.write_text("garbage = [")
        self.assertEqual(self.store().load.status, "invalid")
        count = len(self.backups())
        call("POST", "/ca/settings/backups/restore", {"name": good})
        self.assertEqual(self.store().load.status, "loaded")
        self.assertEqual(len(self.backups()), count)  # a broken file is not kept as a backup

    def test_path_parts_and_other_names_are_refused(self) -> None:
        self.make_backups(2)
        folder = self.home / "settings-backups"
        outside = self.home / "settings-outside.toml"
        outside.write_text("schema_version = 1\n")
        current = self.path.read_text()
        for name in [
            "../settings-outside.toml", "settings-../settings-outside.toml", "/etc/passwd",
            str(folder / self.backups()[0]), "..", ".", "", "sub/settings-1.toml", "sub\\settings-1.toml",
            "settings-1.toml/", "settings.toml", "notes.txt", "settings-\0.toml", "settings-x.toml.bak",
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.refused(400, "POST", "/ca/settings/backups/restore", {"name": name}),
                                 "invalid settings: backup name must be a plain settings-*.toml file name")
        self.assertEqual(self.path.read_text(), current)
        self.assertFalse(any(row[0] == "settings.file" for row in self.audit()))

    @unittest.skipIf(os.name == "nt", "needs symlinks")
    def test_a_link_out_of_the_folder_is_refused(self) -> None:
        # persistence.rs restore_backup: the canonical path must stay inside settings-backups.
        self.make_backups(2)
        outside = self.home / "elsewhere.toml"
        outside.write_text("schema_version = 1\n")
        (self.home / "settings-backups" / "settings-20990101T000000000Z.toml").symlink_to(outside)
        text = self.refused(400, "POST", "/ca/settings/backups/restore",
                            {"name": "settings-20990101T000000000Z.toml"})
        self.assertEqual(text, "invalid settings: backup path must be inside the settings-backups directory")

    def test_a_missing_backup_is_a_404_without_a_path(self) -> None:
        text = self.refused(404, "POST", "/ca/settings/backups/restore", {"name": "settings-20200101T000000000Z.toml"})
        self.assertEqual(text, "not found: backup settings-20200101T000000000Z.toml")
        self.assertNotIn(str(self.home), text)

    def test_a_backup_that_does_not_parse_is_refused_and_the_file_is_kept(self) -> None:
        self.make_backups(2)
        bad = self.home / "settings-backups" / "settings-20990101T000000000Z.toml"
        bad.write_text("schema_version = [")
        current = self.path.read_text()
        text = self.refused(400, "POST", "/ca/settings/backups/restore", {"name": bad.name})
        self.assertTrue(text.startswith("invalid settings: "), text)
        self.assertEqual(self.path.read_text(), current)
        bad.write_text("schema_version = 99\n")  # parses, but is not a schema this build reads
        self.refused(400, "POST", "/ca/settings/backups/restore", {"name": bad.name})
        self.assertEqual(self.path.read_text(), current)
        self.assertFalse(any(row[0] == "settings.file" for row in self.audit()))

    def test_body_checks(self) -> None:
        self.assertEqual(self.refused(400, "POST", "/ca/settings/backups/restore", {}), "name must be a string")
        self.assertEqual(self.refused(400, "POST", "/ca/settings/backups/restore", {"name": ["a"]}),
                         "name must be a string")


class QuarantineTest(TuiCase):
    def test_quarantine_moves_the_file_aside_and_writes_defaults(self) -> None:
        # golden_rec keyring_settings: ``settings.toml.invalid.<YYYYMMDDTHHMMSSZ>``, bytes preserved.
        broken = "this is = = not toml\n"
        self.path.write_text(broken)
        self.assertEqual(call("GET", "/ca/settings/load-status")["status"], "invalid")
        name = call("POST", "/ca/settings/quarantine")
        self.assertRegex(name, r"^settings\.toml\.invalid\.\d{8}T\d{6}Z$")
        self.assertEqual((self.home / name).read_text(), broken)
        self.assertEqual(call("GET", "/ca/settings/load-status"), {"status": "loaded"})
        self.assertEqual(self.store().effective(None).to_json(), SettingsStore.open(self.home / "none").effective(None).to_json())
        self.assertEqual(self.audit(), [("settings.file", "global", f"quarantine:{name}")])
        self.assertEqual(self.backups(), [])  # the broken file is not a "last good" backup

    def test_unreadable_files_are_quarantined_too(self) -> None:
        self.path.write_bytes(b"\xff\xfe\x00 not utf-8")
        self.assertEqual(call("GET", "/ca/settings/load-status")["status"], "unreadable")
        name = call("POST", "/ca/settings/quarantine")
        self.assertEqual((self.home / name).read_bytes(), b"\xff\xfe\x00 not utf-8")
        self.assertEqual(call("GET", "/ca/settings/load-status"), {"status": "loaded"})

    def test_a_file_that_loaded_or_is_missing_is_a_conflict(self) -> None:
        # golden_rec quarantineOnLoadedFileError.
        for prepare in (lambda: None, lambda: call("PATCH", "/ca/settings/tui", {"high_contrast": False})):
            prepare()
            text = self.refused(409, "POST", "/ca/settings/quarantine")
            self.assertEqual(text, "quarantine is only for unusable settings files")
        self.assertEqual(self.audit(), [("tui.high_contrast", "global", "false")])
        self.assertEqual(sorted(p.name for p in self.home.iterdir() if p.name.startswith("settings.toml.")), [])

    def test_restore_after_quarantine_brings_a_backup_back(self) -> None:
        patch_tui({"prefix_chord": "ctrl+x"})
        patch_tui({"prefix_chord": "ctrl+g"})
        self.path.write_text("[[[")
        call("POST", "/ca/settings/quarantine")
        names = self.backups()
        call("POST", "/ca/settings/backups/restore", {"name": names[0]})
        self.assertEqual(call("GET", "/ca/settings/effective")["tui"]["prefix_chord"], "ctrl+x")


class RowsTest(TuiCase):
    def test_all_five_are_overseer_rows_and_listed_once(self) -> None:
        wanted = {("PATCH", "/ca/settings/tui"), ("GET", "/ca/settings/backups"),
                  ("POST", "/ca/settings/backups/restore"), ("POST", "/ca/settings/quarantine"), RESET}
        rows = [r for r in routes.all_routes() if (r.method, r.path) in wanted]
        self.assertEqual(len(rows), 5)
        self.assertEqual({r.role for r in rows}, {routes.OVERSEER})


if __name__ == "__main__":
    unittest.main()
