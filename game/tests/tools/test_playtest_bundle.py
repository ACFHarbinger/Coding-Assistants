"""Offline tests for the playtest zip. No Godot process and no network.

RP_USER_DIR points at a temp fixture. The real Godot user directory is not read.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile

GAME = Path(__file__).resolve().parents[2]
REPO = GAME.parent
SCRIPT = GAME / "tools" / "playtest" / "playtest_bundle.py"


def load_bundle():
    spec = importlib.util.spec_from_file_location("playtest_bundle", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bundle = load_bundle()


def quote_cfg(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class PlaytestBundleTests(unittest.TestCase):
    def run_bundle(self, user_dir: Path, godot_bin: Path | None = None, home: Path | None = None):
        with tempfile.TemporaryDirectory() as work:
            work_dir = Path(work)
            env = os.environ.copy()
            env["RP_USER_DIR"] = str(user_dir)
            env["RP_GODOT_BIN"] = str(godot_bin or (work_dir / "missing-godot"))
            if home is not None:
                env["HOME"] = str(home)
                env["USERPROFILE"] = str(home)
            env["USER"] = "playtester-user"
            env["USERNAME"] = "playtester-user"
            result = subprocess.run(
                [sys.executable, str(SCRIPT)],
                cwd=work_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            zip_path = work_dir / "playtest-bundle.zip"
            names: list[str] = []
            payload = b""
            members: dict[str, bytes] = {}
            if zip_path.is_file():
                with zipfile.ZipFile(zip_path) as archive:
                    names = archive.namelist()
                    for info in archive.infolist():
                        data = archive.read(info)
                        members[info.filename] = data
                        payload += data
            return result, names, members, payload

    def test_bundle_strips_settings_and_packs_log_telemetry_and_build_info(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            home.mkdir()
            user = home / ".local" / "share" / "godot" / "app_userdata" / "Rogue Play"
            (user / "logs").mkdir(parents=True)
            (user / "telemetry").mkdir()
            log = b"engine ready\n"
            (user / "logs" / "godot.log").write_bytes(log)
            jsonl = b'{"event":"run_start"}\n'
            (user / "telemetry" / "abc123.jsonl").write_bytes(jsonl)
            (user / "telemetry" / "crash_note.txt").write_text("not jsonl\n", encoding="utf-8")
            (user / "extra.txt").write_text("do not pack\n", encoding="utf-8")
            inside = str(user / "logs" / "godot.log")
            home_value = str(home / "secret-notes")
            settings = (
                "[telemetry]\n"
                "\n"
                "enabled=true\n"
                'hostname="playtest-box"\n'
                "\n"
                "[paths]\n"
                "\n"
                f"inside={quote_cfg(inside)}\n"
                f"notes={quote_cfg(home_value)}\n"
                'outside="/tmp/definitely-outside-playtest"\n'
                "kept=1\n"
                "name=Ada\n"
            )
            (user / "settings.cfg").write_text(settings, encoding="utf-8")
            result, names, members, _payload = self.run_bundle(user, home=home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.strip().endswith("playtest-bundle.zip"))
            self.assertEqual(Path(result.stdout.strip()).name, "playtest-bundle.zip")
            self.assertNotIn(platform.node(), Path(result.stdout.strip()).name)
            self.assertEqual(
                set(names),
                {
                    "logs/godot.log",
                    "telemetry/abc123.jsonl",
                    "settings.cfg",
                    "build_info.json",
                },
            )
            self.assertEqual(members["logs/godot.log"], log)
            self.assertEqual(members["telemetry/abc123.jsonl"], jsonl)
            text = members["settings.cfg"].decode("utf-8")
            self.assertIn("enabled=true", text.replace(" ", ""))
            self.assertNotIn("hostname", text.casefold())
            self.assertNotIn("playtest-box", text)
            self.assertNotIn(str(home), text)
            self.assertNotIn("secret-notes", text)
            self.assertNotIn("/tmp/definitely-outside-playtest", text)
            self.assertNotIn("Ada", text)
            self.assertIn("user://logs/godot.log", text)
            self.assertIn("kept=1", text)
            info = json.loads(members["build_info.json"])
            self.assertEqual(set(info), {"commit", "godot_version", "os"})
            self.assertEqual(info["godot_version"], "unknown")
            expected_os = (
                f"{platform.uname().system} {platform.uname().release} "
                f"{platform.uname().machine}"
            )
            self.assertEqual(info["os"], expected_os)
            self.assertNotIn(platform.node(), info["os"])
            self.assertNotIn("playtester-user", members["build_info.json"].decode("utf-8"))
            self.assertNotIn(str(home), members["build_info.json"].decode("utf-8"))
            commit = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=REPO,
                text=True,
            ).strip()
            self.assertEqual(info["commit"], commit)

    def test_missing_telemetry_directory_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            (user / "logs").mkdir(parents=True)
            (user / "logs" / "godot.log").write_text("log\n", encoding="utf-8")
            (user / "settings.cfg").write_text(
                "[telemetry]\nenabled=true\n",
                encoding="utf-8",
            )
            result, names, members, _payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(any(name.startswith("telemetry/") for name in names))
            self.assertNotIn("telemetry", names)
            self.assertEqual(
                set(names),
                {"logs/godot.log", "settings.cfg", "build_info.json"},
            )
            self.assertIn("enabled=true", members["settings.cfg"].decode("utf-8"))

    def test_outside_file_and_symlink_are_not_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside"
            outside.mkdir()
            planted = outside / "planted.jsonl"
            planted.write_text("PLANTED-SECRET\n", encoding="utf-8")
            (outside / "godot.log").write_text("SECRET-LOG\n", encoding="utf-8")
            (outside / "hidden.jsonl").write_text("SECRET-JSONL\n", encoding="utf-8")
            user = root / "user"
            (user / "telemetry").mkdir(parents=True)
            (user / "telemetry" / "good.jsonl").write_text('{"ok":true}\n', encoding="utf-8")
            (user / "telemetry" / "leak.jsonl").symlink_to(planted)
            (user / "telemetry" / "sub").symlink_to(outside, target_is_directory=True)
            (user / "logs").symlink_to(outside, target_is_directory=True)
            (user / "extra.txt").write_text("leave me\n", encoding="utf-8")
            (user / "settings.cfg").write_text(
                "[telemetry]\nenabled=true\n",
                encoding="utf-8",
            )
            result, names, _members, payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                set(names),
                {"telemetry/good.jsonl", "settings.cfg", "build_info.json"},
            )
            self.assertNotIn("logs/godot.log", names)
            self.assertNotIn("telemetry/leak.jsonl", names)
            self.assertNotIn("telemetry/sub/hidden.jsonl", names)
            self.assertNotIn("planted.jsonl", names)
            self.assertTrue(all(not name.startswith("/") and ".." not in name for name in names))
            self.assertNotIn(b"PLANTED-SECRET", payload)
            self.assertNotIn(b"SECRET-LOG", payload)
            self.assertNotIn(b"SECRET-JSONL", payload)
            self.assertNotIn(str(outside).encode(), payload)

    def test_inside_symlink_is_packed(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            (user / "telemetry").mkdir(parents=True)
            body = b'{"event":"run_start"}\n'
            (user / "telemetry" / "real.jsonl").write_bytes(body)
            (user / "telemetry" / "alias.jsonl").symlink_to("real.jsonl")
            (user / "settings.cfg").write_text("[telemetry]\nenabled=false\n", encoding="utf-8")
            result, names, members, _payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("telemetry/alias.jsonl", names)
            self.assertEqual(members["telemetry/alias.jsonl"], body)
            self.assertIn("enabled=false", members["settings.cfg"].decode("utf-8"))

    def test_missing_user_dir_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            result, names, _members, _payload = self.run_bundle(missing)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(names, [])
            self.assertIn("user directory does not exist", result.stderr)
            self.assertNotIn(str(missing), result.stderr)

    def test_godot_version_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user = root / "user"
            user.mkdir()
            (user / "settings.cfg").write_text("[telemetry]\nenabled=true\n", encoding="utf-8")
            fake = root / "fake-godot"
            fake.write_text("#!/bin/sh\necho 4.7.2.stable.official.test\n", encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            result, _names, members, _payload = self.run_bundle(user, godot_bin=fake)
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["godot_version"], "4.7.2.stable.official.test")

            failing = root / "failing-godot"
            failing.write_text("#!/bin/sh\necho 4.7.2.stable >&2\nexit 1\n", encoding="utf-8")
            failing.chmod(failing.stat().st_mode | stat.S_IXUSR)
            result, _names, members, _payload = self.run_bundle(user, godot_bin=failing)
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["godot_version"], "unknown")

            leaky = root / "leaky-godot"
            leaky.write_text("#!/bin/sh\necho \"$HOME/Godot\"\n", encoding="utf-8")
            leaky.chmod(leaky.stat().st_mode | stat.S_IXUSR)
            home = root / "home"
            home.mkdir()
            result, _names, members, _payload = self.run_bundle(
                user, godot_bin=leaky, home=home
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["godot_version"], "unknown")
            self.assertNotIn(str(home), members["build_info.json"].decode("utf-8"))

    def test_user_data_dir_paths(self):
        linux = bundle.user_data_dir(
            {"HOME": "/home/tester", "XDG_DATA_HOME": ""},
            "Linux",
        )
        self.assertEqual(
            linux,
            Path("/home/tester/.local/share/godot/app_userdata/Rogue Play"),
        )
        xdg = bundle.user_data_dir(
            {"HOME": "/home/tester", "XDG_DATA_HOME": "/var/xdg"},
            "Linux",
        )
        self.assertEqual(
            xdg,
            Path("/var/xdg/godot/app_userdata/Rogue Play"),
        )
        mac = bundle.user_data_dir({"HOME": "/Users/tester"}, "Darwin")
        self.assertEqual(
            mac,
            Path("/Users/tester/Library/Application Support/Godot/app_userdata/Rogue Play"),
        )
        windows = bundle.user_data_dir(
            {"APPDATA": "C:/Users/tester/AppData/Roaming", "HOME": "/tmp"},
            "Windows",
        )
        self.assertEqual(
            windows,
            Path("C:/Users/tester/AppData/Roaming")
            / "Godot"
            / "app_userdata"
            / "Rogue Play",
        )
        override = bundle.user_data_dir(
            {"RP_USER_DIR": "/tmp/fixture", "HOME": "/home/tester"},
            "Linux",
        )
        self.assertEqual(override, Path("/tmp/fixture"))

    def test_enabled_flag_survives_a_home_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            user = home / "Rogue Play"
            user.mkdir()
            text = (
                "[audio]\n"
                f"enabled={quote_cfg(str(home / 'volume'))}\n"
                "[telemetry]\n"
                "enabled=true\n"
                "device_id=abc\n"
            )
            stripped = bundle.strip_settings(text, user)
            self.assertIn("enabled=true", stripped.replace(" ", ""))
            self.assertNotIn(str(home), stripped)
            self.assertNotIn("device_id", stripped)
            self.assertNotIn("volume", stripped)
            self.assertNotIn("[audio]", stripped)
