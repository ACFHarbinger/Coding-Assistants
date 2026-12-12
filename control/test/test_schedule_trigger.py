"""The schedule trigger (ports ``crates/hub/src/schedule_trigger/tests.rs``).

Every lifecycle test uses a fake ``systemctl`` and a temp unit directory; ``RealRunner.run`` is
patched to fail the test, so the real ``systemctl`` and ``~/.config`` are never touched.
``RealRunnerTest`` runs only ``cat`` and ``ls``, as ``runner.rs`` does.
"""

from __future__ import annotations

import gc
import os
import tempfile
import time
import unittest
import warnings
from pathlib import Path
from unittest import mock

from src.agents import schedule_trigger as trigger
from src.agents.routes import schedule as schedule_routes
from src.shared.errors import JobError
from src.shared.request import Request


class FakeRunner:
    def __init__(self, available: bool = True, fail_enable: bool = False, fail_disable: bool = False) -> None:
        self.available = available
        self.enabled = False
        self.active = False
        self.fail_enable = fail_enable
        self.fail_disable = fail_disable
        self.calls: list[str] = []

    def run(self, program: str, args: list[str]) -> trigger.CommandOutput:
        self.calls.append(f"{program} {' '.join(args)}")
        ok = lambda out="": trigger.CommandOutput(True, out, "")  # noqa: E731
        fail = lambda err: trigger.CommandOutput(False, "", err)  # noqa: E731
        if program != "systemctl" or args[:1] != ["--user"]:
            return fail("unexpected program")
        verb = args[1] if len(args) > 1 else ""
        if verb == "show-environment":
            return ok() if self.available else fail("Failed to connect to bus: No such file or directory")
        if verb == "is-enabled":
            return ok("enabled") if self.enabled else fail("disabled")
        if verb == "is-active":
            return ok("active") if self.active else fail("inactive")
        if verb == "daemon-reload":
            return ok()
        if verb == "enable":
            if self.fail_enable:
                return fail("Access denied")
            self.enabled = self.active = True
            return ok()
        if verb == "disable":
            if self.fail_disable:
                return fail("cannot stop timer")
            self.enabled = self.active = False
            return ok()
        return fail("unexpected systemctl invocation")


class TriggerCase(unittest.TestCase):
    def setUp(self) -> None:
        refuse = mock.patch.object(trigger.RealRunner, "run", side_effect=AssertionError("real systemctl"))
        refuse.start()
        self.addCleanup(refuse.stop)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.home = Path(tempfile.mkdtemp(prefix="ca-trigger-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.home, ignore_errors=True))
        os.environ["XDG_CONFIG_HOME"] = str(self.home / "xdg")
        ca_bin = self.home / "ca"
        ca_bin.write_text("#!/bin/sh\n")
        ca_bin.chmod(0o755)
        self.unit_dir = self.home / "systemd/user"
        self.config = trigger.TriggerConfig(str(ca_bin), str(self.home / "hub home"), str(self.home / "work space"), 5)


class RenderTest(unittest.TestCase):
    def test_service_unit_quotes_paths_and_pins_home_and_workspace(self) -> None:
        unit = trigger.render_service(trigger.TriggerConfig("/opt/My Apps/ca", "/home/u/CA%$Home", "/tmp/work space", 5))
        self.assertIn('ExecStart="/opt/My Apps/ca" --home "/home/u/CA%%$$Home" schedule tick', unit)
        self.assertIn('Environment="CA_HOME=/home/u/CA%%$Home"', unit)
        self.assertIn('WorkingDirectory="/tmp/work space"', unit)
        self.assertIn("Type=oneshot", unit)
        self.assertNotIn("sh -c", unit)

    def test_service_unit_escapes_quotes_and_backslashes(self) -> None:
        unit = trigger.render_service(trigger.TriggerConfig('/opt/a"b\\c/ca', "/tmp/h", "/tmp/w", 5))
        self.assertIn('ExecStart="/opt/a\\"b\\\\c/ca"', unit)

    def test_timer_unit_uses_the_requested_cadence_and_service(self) -> None:
        unit = trigger.render_timer(15)
        for line in ("OnUnitActiveSec=15min", "OnBootSec=1min", "Unit=ca-schedule.service", "WantedBy=timers.target"):
            self.assertIn(line, unit)

    def test_unit_dir_honors_xdg_config_home(self) -> None:
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "/tmp/xdg-test"}):
            self.assertEqual(trigger.systemd_user_unit_dir(), Path("/tmp/xdg-test/systemd/user"))

    def test_unit_dir_without_home_is_an_error(self) -> None:
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "", "HOME": ""}):
            with self.assertRaisesRegex(trigger.TriggerError, "HOME is not set"):
                trigger.systemd_user_unit_dir()


class RealRunnerTest(unittest.TestCase):
    """``runner.rs`` tests: harmless programs only (``cat``, ``ls``), never ``systemctl``."""

    def test_large_output_is_drained_without_stalling(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-runner-") as tmp:
            large = Path(tmp) / "large.txt"
            large.write_bytes(b"x" * 200_000)
            started = time.monotonic()
            output = trigger.RealRunner().run("cat", [str(large)])
        self.assertTrue(output.success)
        self.assertLess(time.monotonic() - started, 5)
        self.assertTrue(output.stdout)
        self.assertLessEqual(len(output.stdout.encode()), trigger.CAPTURE_BYTES)

    def test_nonzero_exit_keeps_stderr(self) -> None:
        output = trigger.RealRunner().run("ls", ["/definitely-missing-ca-test-path"])
        self.assertFalse(output.success)
        self.assertTrue(output.stderr)

    def test_pipes_are_closed_after_each_run(self) -> None:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            trigger.RealRunner().run("ls", ["/definitely-missing-ca-test-path"])
            trigger.RealRunner().run("cat", ["/dev/null"])
            gc.collect()
        self.assertEqual([str(w.message) for w in caught if issubclass(w.category, ResourceWarning)], [])

    def test_a_missing_program_is_a_spawn_error(self) -> None:
        with self.assertRaisesRegex(trigger.TriggerError, "^failed to spawn `/definitely-missing-ca-program`: "):
            trigger.RealRunner().run("/definitely-missing-ca-program", [])


class ResolveBinaryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="ca-bin-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.dir, ignore_errors=True))

    def test_accepts_an_absolute_executable(self) -> None:
        binary = self.dir / "ca"
        binary.write_text("")
        binary.chmod(0o755)
        self.assertEqual(trigger.resolve_ca_binary(str(binary)), str(binary))

    def test_rejects_a_relative_path(self) -> None:
        with self.assertRaisesRegex(trigger.TriggerError, "must be absolute"):
            trigger.resolve_ca_binary("bin/ca")

    def test_rejects_a_non_executable_file(self) -> None:
        binary = self.dir / "ca"
        binary.write_text("")
        binary.chmod(0o644)
        with self.assertRaisesRegex(trigger.TriggerError, "not an executable"):
            trigger.resolve_ca_binary(str(binary))

    def test_falls_back_to_ca_on_path(self) -> None:
        binary = self.dir / "ca"
        binary.write_text("")
        binary.chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": str(self.dir)}):
            self.assertEqual(trigger.resolve_ca_binary(None), str(binary))
        with mock.patch.dict(os.environ, {"PATH": str(self.dir / "missing")}):
            with self.assertRaisesRegex(trigger.TriggerError, "could not find the `ca` CLI"):
                trigger.resolve_ca_binary("  ")


class LifecycleTest(TriggerCase):
    def test_install_rejects_unit_directive_injection_in_paths(self) -> None:
        runner = FakeRunner()
        config = trigger.TriggerConfig(self.config.ca_bin, self.config.ca_home, "/tmp/work\nExecStart=/tmp/x", 5)
        with self.assertRaises(trigger.TriggerError):
            trigger.install_at(self.unit_dir, config, runner)
        self.assertFalse(self.unit_dir.exists())
        self.assertEqual(runner.calls, [])

    def test_install_rejects_non_utf8_paths_before_writing(self) -> None:
        # The CLI gets a non-UTF-8 argv path as lone surrogates (surrogateescape); Rust's
        # Path::to_str refuses it first, ahead of the control-character check.
        runner = FakeRunner()
        config = trigger.TriggerConfig(self.config.ca_bin, self.config.ca_home, "/tmp/a\udcff\n", 5)
        with self.assertRaises(trigger.TriggerError) as caught:
            trigger.install_at(self.unit_dir, config, runner)
        self.assertEqual(str(caught.exception), "trigger paths must be valid UTF-8")
        self.assertFalse(self.unit_dir.exists())
        self.assertEqual(runner.calls, [])

    def test_install_writes_both_units_and_enables_the_timer(self) -> None:
        runner = FakeRunner()
        status = trigger.install_at(self.unit_dir, self.config, runner)
        self.assertTrue(status["installed"] and status["enabled"] and status["active"] and status["available"])
        service = (self.unit_dir / trigger.SERVICE_NAME).read_text()
        self.assertIn("schedule tick", service)
        exec_line = next(line for line in service.splitlines() if line.startswith("ExecStart="))
        self.assertEqual(status["exec_start"], exec_line[len("ExecStart="):])
        self.assertIn("OnUnitActiveSec=5min", (self.unit_dir / trigger.TIMER_NAME).read_text())
        self.assertEqual((self.unit_dir / trigger.SERVICE_NAME).stat().st_mode & 0o777, 0o644)
        reload = runner.calls.index("systemctl --user daemon-reload")
        enable = runner.calls.index("systemctl --user enable --now ca-schedule.timer")
        self.assertLess(reload, enable)

    def test_repeated_install_is_idempotent(self) -> None:
        runner = FakeRunner()
        trigger.install_at(self.unit_dir, self.config, runner)
        first = (self.unit_dir / trigger.SERVICE_NAME).read_text()
        status = trigger.install_at(self.unit_dir, self.config, runner)
        self.assertEqual((self.unit_dir / trigger.SERVICE_NAME).read_text(), first)
        self.assertTrue(status["installed"])
        self.assertEqual(len(list(self.unit_dir.iterdir())), 2)

    def test_install_fails_with_actionable_diagnostics_without_a_user_manager(self) -> None:
        with self.assertRaises(trigger.TriggerError) as raised:
            trigger.install_at(self.unit_dir, self.config, FakeRunner(available=False))
        self.assertIn("systemd user manager is unavailable", str(raised.exception))
        self.assertIn("loginctl enable-linger", str(raised.exception))
        self.assertFalse((self.unit_dir / trigger.SERVICE_NAME).exists())

    def test_install_rejects_invalid_input_before_contacting_systemd(self) -> None:
        runner = FakeRunner()
        config = trigger.TriggerConfig(self.config.ca_bin, self.config.ca_home, self.config.workspace, 0)
        with self.assertRaisesRegex(trigger.TriggerError, "at least 1"):
            trigger.install_at(self.unit_dir, config, runner)
        self.assertEqual(runner.calls, [])

    def test_install_reports_a_failed_enable_but_keeps_recoverable_units(self) -> None:
        with self.assertRaises(trigger.TriggerError) as raised:
            trigger.install_at(self.unit_dir, self.config, FakeRunner(fail_enable=True))
        self.assertIn("enabling the timer failed", str(raised.exception))
        self.assertIn("Retry the install", str(raised.exception))
        self.assertTrue((self.unit_dir / trigger.SERVICE_NAME).exists())
        self.assertTrue((self.unit_dir / trigger.TIMER_NAME).exists())

    def test_failed_disable_retains_units_and_reports_failure(self) -> None:
        trigger.install_at(self.unit_dir, self.config, FakeRunner())
        with self.assertRaisesRegex(trigger.TriggerError, "unit files retained"):
            trigger.remove_at(self.unit_dir, FakeRunner(fail_disable=True))
        self.assertTrue((self.unit_dir / trigger.SERVICE_NAME).exists())
        self.assertTrue((self.unit_dir / trigger.TIMER_NAME).exists())

    def test_remove_disables_and_deletes_both_units(self) -> None:
        runner = FakeRunner()
        trigger.install_at(self.unit_dir, self.config, runner)
        status = trigger.remove_at(self.unit_dir, runner)
        self.assertFalse(status["installed"] or status["enabled"] or status["active"])
        self.assertFalse((self.unit_dir / trigger.SERVICE_NAME).exists())
        self.assertFalse((self.unit_dir / trigger.TIMER_NAME).exists())
        self.assertIn("systemctl --user disable --now ca-schedule.timer", runner.calls)

    def test_remove_is_safe_when_nothing_is_installed(self) -> None:
        status = trigger.remove_at(self.unit_dir, FakeRunner())
        self.assertFalse(status["installed"])
        self.assertFalse((self.unit_dir / trigger.SERVICE_NAME).exists())

    def test_status_reports_installed_enabled_and_active_state(self) -> None:
        runner = FakeRunner()
        self.unit_dir.mkdir(parents=True)
        (self.unit_dir / trigger.SERVICE_NAME).write_text(trigger.render_service(self.config))
        (self.unit_dir / trigger.TIMER_NAME).write_text(trigger.render_timer(5))
        runner.enabled = runner.active = True
        status = trigger.status_at(self.unit_dir, runner)
        self.assertTrue(status["available"] and status["installed"] and status["enabled"] and status["active"])
        self.assertIn("schedule tick", status["exec_start"])

    def test_status_is_honest_when_the_user_manager_is_missing(self) -> None:
        status = trigger.status_at(self.unit_dir, FakeRunner(available=False))
        self.assertFalse(status["available"] or status["installed"])
        self.assertIn("systemd user manager is unavailable", status["detail"])

    def test_status_only_probes_enablement_for_present_units(self) -> None:
        runner = FakeRunner()
        trigger.status_at(self.unit_dir, runner)
        self.assertFalse(any("is-enabled" in call for call in runner.calls))

    def test_status_keys_follow_the_rust_struct(self) -> None:
        status = trigger.status_at(self.unit_dir, FakeRunner())
        self.assertEqual(list(status), ["available", "installed", "enabled", "active", "service_path", "timer_path",
                                        "exec_start", "detail"])


class TriggerRouteTest(TriggerCase):
    """The routes use the module runner and ``$XDG_CONFIG_HOME`` (a temp dir here)."""

    def setUp(self) -> None:
        super().setUp()
        self.runner = FakeRunner()
        patch = mock.patch.object(trigger, "RUNNER", self.runner)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ["CA_HOME"] = str(self.home / "data")

    def call(self, fn, body=None):
        return fn(Request(args=(), query={}, json=body))

    def test_install_then_status_then_remove(self) -> None:
        status = self.call(schedule_routes.settings_schedule_trigger_install,
                           {"ca_bin": self.config.ca_bin, "interval_minutes": 10, "workspace": f"  {self.home}  "})
        unit_dir = self.home / "xdg/systemd/user"
        self.assertEqual(status["service_path"], str(unit_dir / trigger.SERVICE_NAME))
        self.assertTrue(status["enabled"])
        service = (unit_dir / trigger.SERVICE_NAME).read_text()
        self.assertIn(f'WorkingDirectory="{self.home}"', service)
        self.assertIn(f'--home "{self.home / "data"}"', service)
        self.assertTrue(self.call(schedule_routes.settings_schedule_trigger_status)["installed"])
        self.assertFalse(self.call(schedule_routes.settings_schedule_trigger_remove)["installed"])

    def test_install_refusals(self) -> None:
        with self.assertRaisesRegex(JobError, "Select an absolute workspace"):
            self.call(schedule_routes.settings_schedule_trigger_install,
                      {"ca_bin": self.config.ca_bin, "interval_minutes": 5, "workspace": "  "})
        with self.assertRaisesRegex(JobError, "interval_minutes must be"):
            self.call(schedule_routes.settings_schedule_trigger_install,
                      {"ca_bin": self.config.ca_bin, "interval_minutes": "5", "workspace": str(self.home)})
        with self.assertRaisesRegex(JobError, "workspace must be an absolute path"):
            self.call(schedule_routes.settings_schedule_trigger_install,
                      {"ca_bin": self.config.ca_bin, "interval_minutes": 5, "workspace": "rel"})
        self.assertFalse((self.home / "xdg").exists())


if __name__ == "__main__":
    unittest.main()
