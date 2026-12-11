"""The generic GPU fixture hides the machine's pool, budget and ComfyUI URL."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from common.gpu_env import CLEARED_ENV, GpuEnvTestCase, apply_gpu_env


class GpuEnvFixtureTests(GpuEnvTestCase):
    def test_cleared_env_vars_are_absent(self) -> None:
        for name in CLEARED_ENV:
            self.assertNotIn(name, os.environ)

    def test_hot_and_runs_are_under_the_temp_tree(self) -> None:
        self.assertTrue(str(self.gpu_env.hot).startswith(str(self.gpu_env.root)))
        self.assertTrue(Path(os.environ["ROGUE_PLAY_HOT"]).samefile(self.gpu_env.hot))
        self.assertTrue(Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]).samefile(self.gpu_env.runs))
        self.assertEqual(self.gpu_env.main_runs, self.gpu_env.runs)


class GpuEnvRestoreTests(unittest.TestCase):
    def test_the_cleared_variables_come_back_after_the_test(self) -> None:
        with mock.patch.dict(os.environ, {"COMFYUI_URL": "http://example.invalid"}):
            class Inner(GpuEnvTestCase):
                def runTest(self) -> None:
                    assert "COMFYUI_URL" not in os.environ

            result = unittest.TestResult()
            Inner().run(result)
            self.assertTrue(result.wasSuccessful(), result.failures + result.errors)
            self.assertEqual(os.environ["COMFYUI_URL"], "http://example.invalid")

    def test_apply_gpu_env_works_with_a_pytest_style_monkeypatch(self) -> None:
        class Monkey:
            def __init__(self) -> None:
                self.env = mock.patch.dict(os.environ)
                self.env.start()

            def setenv(self, name: str, value: str) -> None:
                os.environ[name] = value

            def delenv(self, name: str, raising: bool = True) -> None:
                os.environ.pop(name, None)

        monkey = Monkey()
        self.addCleanup(monkey.env.stop)
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            os.environ["ROGUE_PLAY_GPU_POOL"] = "x"
            env = apply_gpu_env(monkey, Path(tmp))
            self.assertNotIn("ROGUE_PLAY_GPU_POOL", os.environ)
            self.assertTrue(env.hot.is_dir() and env.runs.is_dir())


if __name__ == "__main__":
    unittest.main()
