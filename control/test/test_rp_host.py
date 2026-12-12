"""``rp_host``: the declarations that make Rogue Play's tests skip when it is not the host.

The helper is what turns "zero failures standalone" into a fact, so its own rules are tested: a
foreign host skips with a reason that names what is missing, an optional package that is absent
skips naming the package, a real import error inside a present package is not hidden, and putting
a Rogue Play host on ``sys.path`` never writes bytecode into it.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import rp_host


def _skip_reason(decorator) -> str | None:
    """The skip reason a decorator gives a test, ``None`` when it leaves the test alone."""

    @decorator
    def probe() -> None:
        pass

    return getattr(probe, "__unittest_skip_why__", None)


class _Host(unittest.TestCase):
    """A temp host repository, patched in as ``rp_host.HOST``."""

    def host(self, *entries: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        for entry in entries:
            target = root / entry
            if entry.endswith("/"):
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
        patch = mock.patch.object(rp_host, "HOST", root)
        patch.start()
        self.addCleanup(patch.stop)
        return root


class HostChecks(_Host):
    def test_a_host_without_pipeline_is_not_rogue_play(self) -> None:
        root = self.host("docs/")
        self.assertFalse(rp_host.is_rogue_play_host())
        reason = rp_host.missing()
        self.assertIsNotNone(reason)
        self.assertIn("pipeline/", reason)
        self.assertIn(str(root), reason)
        self.assertIn("ROGUE_PLAY_HOST_ROOT", reason)

    def test_the_reason_names_every_path_the_test_asked_for(self) -> None:
        self.host("docs/")
        reason = rp_host.missing("harness/src/a.py", "game/b.json")
        self.assertIn("harness/src/a.py", reason)
        self.assertIn("game/b.json", reason)

    def test_a_rogue_play_host_missing_one_file_names_that_file(self) -> None:
        self.host("pipeline/", "game/present.json")
        self.assertTrue(rp_host.is_rogue_play_host())
        self.assertIsNone(rp_host.missing("game/present.json"))
        reason = rp_host.missing("game/present.json", "game/gone.json")
        self.assertIn("game/gone.json", reason)
        self.assertNotIn("present.json", reason)

    def test_needs_host_skips_a_foreign_host_and_leaves_a_rogue_play_host_alone(self) -> None:
        self.host("docs/")
        self.assertIn("pipeline/", _skip_reason(rp_host.needs_host()))
        self.host("pipeline/", "game/x.json")
        self.assertIsNone(_skip_reason(rp_host.needs_host()))
        self.assertIsNone(_skip_reason(rp_host.needs_host("game/x.json")))
        self.assertIn("game/missing.json", _skip_reason(rp_host.needs_host("game/missing.json")))

    def test_needs_host_skips_a_whole_test_case(self) -> None:
        self.host("docs/")

        @rp_host.needs_host("pipeline/src/x.py")
        class Skipped(unittest.TestCase):
            def test_it(self) -> None:
                self.fail("must not run")

        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(Skipped).run(result)
        self.assertEqual((result.testsRun, len(result.skipped), result.failures, result.errors),
                         (1, 1, [], []))
        self.assertIn("pipeline/src/x.py", result.skipped[0][1])

    def test_require_host_raises_a_skip_for_a_module(self) -> None:
        self.host("docs/")
        with self.assertRaisesRegex(unittest.SkipTest, "pipeline/"):
            rp_host.require_host("git/private/check.py")
        self.host("pipeline/", "git/private/check.py")
        rp_host.require_host("git/private/check.py")  # no raise


class OptionalPackages(unittest.TestCase):
    NAME = "rp_host_no_such_package"

    def test_a_missing_package_skips_and_names_it(self) -> None:
        with self.assertRaises(unittest.SkipTest) as caught:
            rp_host.package(self.NAME, pip="No-Such-Dist")
        self.assertIn("No-Such-Dist", str(caught.exception))
        self.assertIn(self.NAME, str(caught.exception))
        self.assertIn("No-Such-Dist", _skip_reason(rp_host.needs_package(self.NAME, pip="No-Such-Dist")))

    def test_the_pip_name_defaults_to_the_import_name(self) -> None:
        self.assertIn(self.NAME, _skip_reason(rp_host.needs_package(self.NAME)))

    def test_a_present_package_is_imported_and_not_skipped(self) -> None:
        self.assertIs(rp_host.package("json"), sys.modules["json"])
        self.assertIsNone(_skip_reason(rp_host.needs_package("json")))

    def test_a_missing_submodule_of_a_present_package_is_not_called_a_missing_package(self) -> None:
        sub = "json.rp_host_no_such_submodule"
        with self.assertRaises(unittest.SkipTest) as caught:
            rp_host.package(sub, pip="Some-Json")
        self.assertNotIn("not installed", str(caught.exception))
        self.assertIn("Some-Json has no module " + sub, str(caught.exception))
        reason = _skip_reason(rp_host.needs_package(sub, pip="Some-Json"))
        self.assertNotIn("not installed", reason)
        self.assertIn(sub, reason)
        self.assertIn("not installed", _skip_reason(rp_host.needs_package("rp_host_no_such_package.sub")))

    def test_a_failure_inside_a_present_package_is_not_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "rp_host_broken_pkg"
            package.mkdir()
            (package / "__init__.py").write_text("import rp_host_missing_dependency\n", encoding="utf-8")
            with mock.patch.object(sys, "path", [tmp, *sys.path]):
                self.addCleanup(sys.modules.pop, "rp_host_broken_pkg", None)
                with self.assertRaises(ImportError) as caught:
                    rp_host.package("rp_host_broken_pkg")
        self.assertNotIsInstance(caught.exception, unittest.SkipTest)
        self.assertEqual(caught.exception.name, "rp_host_missing_dependency")


class HostOnPath(_Host):
    def setUp(self) -> None:
        patch = mock.patch.object(sys, "path", list(sys.path))
        patch.start()
        self.addCleanup(patch.stop)
        bytecode = mock.patch.object(sys, "dont_write_bytecode", sys.dont_write_bytecode)
        bytecode.start()
        self.addCleanup(bytecode.stop)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("PYTHONDONTWRITEBYTECODE", None)

    def test_a_foreign_host_stays_off_the_path(self) -> None:
        root = self.host("docs/")
        rp_host.add_host_to_path()
        self.assertNotIn(str(root), sys.path)

    def test_a_rogue_play_host_is_appended_once_and_without_bytecode(self) -> None:
        root = self.host("pipeline/")
        before = list(sys.path)
        sys.dont_write_bytecode = False
        rp_host.add_host_to_path()
        rp_host.add_host_to_path()
        self.assertEqual(sys.path, [*before, str(root)])  # last, so this repository's modules win
        self.assertTrue(sys.dont_write_bytecode)
        self.assertEqual(os.environ.get("PYTHONDONTWRITEBYTECODE"), "1")


class BusIsolation(unittest.TestCase):
    def test_gpu_claims_stay_off_the_real_bus_unless_a_test_names_its_own(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ROGUE_PLAY_BUS_LOG", None)
            os.environ.pop("ROGUE_PLAY_BUS_GPU_CLAIMS", None)
            rp_host.isolate_bus()
            self.assertEqual(os.environ["ROGUE_PLAY_BUS_GPU_CLAIMS"], "0")
        with mock.patch.dict(os.environ, {"ROGUE_PLAY_BUS_LOG": "/x/bus.md"}, clear=False):
            os.environ.pop("ROGUE_PLAY_BUS_GPU_CLAIMS", None)
            rp_host.isolate_bus()
            self.assertNotIn("ROGUE_PLAY_BUS_GPU_CLAIMS", os.environ)


if __name__ == "__main__":
    unittest.main()
