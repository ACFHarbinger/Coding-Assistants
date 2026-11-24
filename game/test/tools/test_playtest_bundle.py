"""Offline tests for the playtest zip. No Godot process and no network.

RP_USER_DIR points at a temp fixture. The real Godot user directory is not read.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
import tempfile
import unittest
import zipfile

GAME = Path(__file__).resolve().parents[2]
SCRIPT = GAME / "tools" / "playtest" / "playtest_bundle.py"
INFO_KEYS = {
    "source",
    "commit",
    "godot_version",
    "os",
    "built_at",
    "configuration",
    "telemetry_included",
    "telemetry_note",
}


def load_bundle():
    spec = importlib.util.spec_from_file_location("playtest_bundle", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bundle = load_bundle()


def quote_cfg(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class PlaytestBundleTests(unittest.TestCase):
    def run_bundle(
        self,
        user_dir: Path,
        godot_bin: Path | None = None,
        home: Path | None = None,
        extra_env: dict[str, str] | None = None,
    ):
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
            if extra_env:
                env.update(extra_env)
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
            self.assertEqual(set(info), INFO_KEYS)
            self.assertEqual(info["source"], "collected from a development checkout")
            self.assertEqual(info["commit"], "unknown")
            self.assertEqual(info["godot_version"], "unknown")
            self.assertEqual(info["os"], "unknown")
            self.assertEqual(info["built_at"], "unknown")
            self.assertEqual(info["configuration"], "unknown")
            self.assertIs(info["telemetry_included"], True)
            self.assertEqual(info["telemetry_note"], "included because the opt-in is on")
            self.assertNotIn(platform.node(), str(info["os"]))
            self.assertNotIn("playtester-user", members["build_info.json"].decode("utf-8"))
            self.assertNotIn(str(home), members["build_info.json"].decode("utf-8"))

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
            (outside / "stamp.json").write_text(
                '{"commit":"OUTSIDECOMMIT","commit_full":"OUTSIDEFULL","godot":"9.9.9"}\n',
                encoding="utf-8",
            )
            user = root / "user"
            (user / "telemetry").mkdir(parents=True)
            (user / "telemetry" / "good.jsonl").write_text('{"ok":true}\n', encoding="utf-8")
            (user / "telemetry" / "leak.jsonl").symlink_to(planted)
            (user / "telemetry" / "sub").symlink_to(outside, target_is_directory=True)
            (user / "logs").symlink_to(outside, target_is_directory=True)
            (user / "build_stamp.json").symlink_to(outside / "stamp.json")
            (user / "extra.txt").write_text("leave me\n", encoding="utf-8")
            (user / "settings.cfg").write_text(
                "[telemetry]\nenabled=true\n",
                encoding="utf-8",
            )
            result, names, members, payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                set(names),
                {"telemetry/good.jsonl", "settings.cfg", "build_info.json"},
            )
            self.assertNotIn("logs/godot.log", names)
            self.assertNotIn("telemetry/leak.jsonl", names)
            self.assertNotIn("telemetry/sub/hidden.jsonl", names)
            self.assertNotIn("planted.jsonl", names)
            self.assertNotIn("build_stamp.json", names)
            self.assertTrue(all(not name.startswith("/") and ".." not in name for name in names))
            self.assertNotIn(b"PLANTED-SECRET", payload)
            self.assertNotIn(b"SECRET-LOG", payload)
            self.assertNotIn(b"SECRET-JSONL", payload)
            self.assertNotIn(b"OUTSIDECOMMIT", payload)
            self.assertNotIn(b"OUTSIDEFULL", payload)
            self.assertNotIn(str(outside).encode(), payload)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["source"], "collected from a development checkout")
            self.assertEqual(info["commit"], "unknown")

    def test_inside_symlink_is_packed(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            (user / "telemetry").mkdir(parents=True)
            body = b'{"event":"run_start"}\n'
            (user / "telemetry" / "real.jsonl").write_bytes(body)
            (user / "telemetry" / "alias.jsonl").symlink_to("real.jsonl")
            (user / "settings.cfg").write_text("[telemetry]\nenabled=true\n", encoding="utf-8")
            result, names, members, _payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("telemetry/alias.jsonl", names)
            self.assertEqual(members["telemetry/alias.jsonl"], body)
            self.assertIn("enabled=true", members["settings.cfg"].decode("utf-8"))

    def test_missing_user_dir_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            result, names, _members, _payload = self.run_bundle(missing)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(names, [])
            self.assertIn("user directory does not exist", result.stderr)
            self.assertNotIn(str(missing), result.stderr)

    def _decoy_tools(self, root: Path) -> tuple[Path, dict[str, str], Path, Path]:
        bindir = root / "bin"
        bindir.mkdir()
        git_marker = root / "git-ran"
        godot_marker = root / "godot-ran"
        git = bindir / "git"
        git.write_text(
            "#!/bin/sh\n"
            f"touch {shlex.quote(str(git_marker))}\n"
            "echo deadbeefdeadbeefdeadbeefdeadbeefdeadbeef\n",
            encoding="utf-8",
        )
        git.chmod(0o755)
        godot = root / "fake-godot"
        godot.write_text(
            "#!/bin/sh\n"
            f"touch {shlex.quote(str(godot_marker))}\n"
            "echo 9.9.9.stable.local\n",
            encoding="utf-8",
        )
        godot.chmod(0o755)
        extra = {"PATH": str(bindir) + os.pathsep + os.environ.get("PATH", "")}
        return godot, extra, git_marker, godot_marker

    def test_stamp_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user = root / "user"
            user.mkdir()
            (user / "settings.cfg").write_text("[telemetry]\nenabled=false\n", encoding="utf-8")
            godot, extra, git_marker, godot_marker = self._decoy_tools(root)
            result, _names, members, payload = self.run_bundle(
                user, godot_bin=godot, extra_env=extra
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(git_marker.exists())
            self.assertFalse(godot_marker.exists())
            self.assertNotIn(b"deadbeef", payload)
            self.assertNotIn(b"9.9.9.stable.local", payload)
            info = json.loads(members["build_info.json"])
            self.assertEqual(set(info), INFO_KEYS)
            self.assertEqual(info["source"], "collected from a development checkout")
            self.assertEqual(info["commit"], "unknown")
            self.assertEqual(info["godot_version"], "unknown")
            self.assertEqual(info["os"], "unknown")
            self.assertEqual(info["built_at"], "unknown")
            self.assertEqual(info["configuration"], "unknown")
            blank = {
                "commit": "   ",
                "commit_full": "",
                "godot": "4.7.2.should-not-copy",
                "os": "Linux",
                "built_at": "2026-11-06T00:00:00Z",
                "configuration": "debug",
            }
            (user / "build_stamp.json").write_text(json.dumps(blank) + "\n", encoding="utf-8")
            result, _names, members, payload = self.run_bundle(
                user, godot_bin=godot, extra_env=extra
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(b"should-not-copy", payload)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["source"], "collected from a development checkout")
            self.assertEqual(info["commit"], "unknown")
            self.assertEqual(info["godot_version"], "unknown")

    def test_stamp_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            home.mkdir()
            user = home / "user"
            user.mkdir()
            (user / "settings.cfg").write_text("[telemetry]\nenabled=true\n", encoding="utf-8")
            full = "c0ffee1c0ffee1c0ffee1c0ffee1c0ffee1c0ffee1"
            short = "c0ffee1"
            stamp = {
                "version": "0.1.0-playtest",
                "commit": short,
                "commit_full": full,
                "godot": "4.7.2.stable.official.test",
                "os": "Linux 9.9.9 test",
                "built_at": "2026-11-06T03:04:05Z",
                "configuration": "release",
            }
            (user / "build_stamp.json").write_text(json.dumps(stamp) + "\n", encoding="utf-8")
            godot, extra, git_marker, godot_marker = self._decoy_tools(root)
            result, names, members, payload = self.run_bundle(
                user, godot_bin=godot, home=home, extra_env=extra
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(git_marker.exists())
            self.assertFalse(godot_marker.exists())
            self.assertNotIn("build_stamp.json", names)
            self.assertNotIn(b"deadbeef", payload)
            self.assertNotIn(b"9.9.9.stable.local", payload)
            self.assertNotIn(str(home).encode(), payload)
            info = json.loads(members["build_info.json"])
            self.assertEqual(set(info), INFO_KEYS)
            self.assertEqual(info["source"], "runtime stamp")
            self.assertEqual(info["commit"], full)
            self.assertNotEqual(info["commit"], short)
            self.assertEqual(info["godot_version"], "4.7.2.stable.official.test")
            self.assertEqual(info["os"], "Linux 9.9.9 test")
            self.assertEqual(info["built_at"], "2026-11-06T03:04:05Z")
            self.assertEqual(info["configuration"], "release")
            self.assertIs(info["telemetry_included"], True)
            short_only = dict(stamp)
            del short_only["commit_full"]
            (user / "build_stamp.json").write_text(
                json.dumps(short_only) + "\n", encoding="utf-8"
            )
            result, _names, members, _payload = self.run_bundle(
                user, godot_bin=godot, home=home, extra_env=extra
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["source"], "runtime stamp")
            self.assertEqual(info["commit"], short)
            leaked = dict(short_only)
            leaked["os"] = str(home / "secret-notes")
            leaked["godot"] = str(home / "Godot")
            (user / "build_stamp.json").write_text(json.dumps(leaked) + "\n", encoding="utf-8")
            result, _names, members, payload = self.run_bundle(
                user, godot_bin=godot, home=home, extra_env=extra
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads(members["build_info.json"])
            self.assertEqual(info["commit"], short)
            self.assertEqual(info["os"], "unknown")
            self.assertEqual(info["godot_version"], "unknown")
            self.assertNotIn(str(home), payload.decode("utf-8"))

    def test_opt_out_omits_jsonl_on_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            (user / "telemetry").mkdir(parents=True)
            body = b'{"event":"run_start"}\n'
            (user / "telemetry" / "kept.jsonl").write_bytes(body)
            (user / "settings.cfg").write_text("[telemetry]\nenabled=false\n", encoding="utf-8")
            result, names, members, payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("telemetry/kept.jsonl", names)
            self.assertFalse(any(name.endswith(".jsonl") for name in names))
            self.assertNotIn(body, payload)
            self.assertIn("enabled=false", members["settings.cfg"].decode("utf-8"))
            info = json.loads(members["build_info.json"])
            self.assertIs(info["telemetry_included"], False)
            self.assertEqual(info["telemetry_note"], "excluded because the opt-in is off")

    def test_opt_in_includes_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            (user / "telemetry").mkdir(parents=True)
            body = b'{"event":"run_start"}\n'
            (user / "telemetry" / "kept.jsonl").write_bytes(body)
            (user / "settings.cfg").write_text("[telemetry]\nenabled=true\n", encoding="utf-8")
            result, names, members, payload = self.run_bundle(user)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("telemetry/kept.jsonl", names)
            self.assertEqual(members["telemetry/kept.jsonl"], body)
            self.assertIn(body, payload)
            info = json.loads(members["build_info.json"])
            self.assertIs(info["telemetry_included"], True)
            self.assertEqual(info["telemetry_note"], "included because the opt-in is on")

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
