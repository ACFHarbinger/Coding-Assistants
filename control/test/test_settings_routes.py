"""The settings family's read routes, called directly through their rows."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import routes
from src.agents.routes import settings as family
from src.agents.settings import SettingsStore
from src.shared.request import Request

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "keyring_settings"


def _call(path: str, **query: str) -> object:
    row = next(r for r in family.ROUTES if r.path == path)
    result = row.call(Request(args=(), query={k: [v] for k, v in query.items()}))
    json.dumps(result)  # every answer is JSON-able
    return result


class SettingsRoutesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        env = mock.patch.dict(os.environ, {"CA_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self._tmp.cleanup)

    def use_fixture(self, name: str) -> SettingsStore:
        shutil.copyfile(FIXTURES / name, self.home / "settings.toml")
        return SettingsStore.open(self.home / "settings.toml")

    def test_rows(self) -> None:
        # The four read rows come first; lane P10's write rows follow (tested in
        # test_settings_write_routes.py). Every settings row is OVERSEER.
        self.assertEqual(
            [(r.method, r.path, r.role) for r in family.ROUTES[:4]],
            [
                ("GET", "/ca/settings/effective", routes.OVERSEER),
                ("GET", "/ca/settings/load-status", routes.OVERSEER),
                ("GET", "/ca/settings/profiles", routes.OVERSEER),
                ("GET", "/ca/settings/harnesses", routes.OVERSEER),
            ],
        )
        self.assertEqual({r.role for r in family.ROUTES}, {routes.OVERSEER})
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))

    def test_effective_global_and_workspace(self) -> None:
        store = self.use_fixture("settings-effective-source.toml")
        self.assertEqual(_call("/ca/settings/effective"), store.effective(None).to_json())
        alpha = _call("/ca/settings/effective", workspace="/work/alpha")
        self.assertEqual(alpha, store.effective("/work/alpha").to_json())
        self.assertEqual((alpha["workspace"], alpha["backup_retention"]), ("/work/alpha", 2))

    def test_profiles_and_harnesses(self) -> None:
        self.use_fixture("settings-effective-source.toml")
        self.assertEqual([p["name"] for p in _call("/ca/settings/profiles")], ["grok-env", "work"])
        self.assertEqual([h["harness"] for h in _call("/ca/settings/harnesses")], ["claude"])
        rows = _call("/ca/settings/harnesses", workspace="/work/alpha")
        self.assertEqual([h["harness"] for h in rows], ["claude", "grok"])
        self.assertEqual(rows[1]["selected_model_status"], "override")

    def test_missing_file(self) -> None:
        self.assertEqual(_call("/ca/settings/load-status"), {"status": "missing"})
        self.assertEqual(_call("/ca/settings/profiles"), [])
        self.assertEqual(_call("/ca/settings/harnesses"), [])
        self.assertEqual(_call("/ca/settings/effective")["backup_retention"], 3)
        self.assertFalse((self.home / "settings.toml").exists())

    def test_broken_file_reports_without_the_path(self) -> None:
        (self.home / "settings.toml").write_text(
            "schema_version = 2\n[storage]\nbackup_retention = 3\n"
        )
        status = _call("/ca/settings/load-status")
        self.assertEqual(
            status,
            {
                "status": "invalid",
                "reason": "invalid settings: unsupported schema_version 2 (expected 1)",
            },
        )
        self.assertEqual(
            _call("/ca/settings/effective"),
            SettingsStore.open(self.home / "none").effective().to_json(),
        )

        (self.home / "settings.toml").unlink()
        (self.home / "settings.toml").mkdir()
        status = _call("/ca/settings/load-status")
        self.assertEqual(status["status"], "unreadable")
        self.assertNotIn(str(self.home), json.dumps(status))

    def test_each_read_sees_the_current_file(self) -> None:
        self.assertEqual(_call("/ca/settings/load-status"), {"status": "missing"})
        self.use_fixture("settings-default.toml")
        self.assertEqual(_call("/ca/settings/load-status"), {"status": "loaded"})


if __name__ == "__main__":
    unittest.main()
