"""Official DeepSeek harness: headless argv, web URL parsing, surface, and the local web registry."""

from __future__ import annotations

import sys
from unittest import mock

from src.agents.harness import deepseek_spawn as ds
from src.agents.harness import start, surface, web_app
from src.agents.harness.ids import parse
from src.agents.llm import deepseek as llm_dsh
from src.agents.store.errors import StoreError
from src.shared.errors import JobError
from test_harness_processes import HarnessHome

WS = "/tmp/coding-assistants-dsh"


class SurfaceTest(HarnessHome):
    def test_deepseek_is_the_web_app_harness_and_opencode_stays_a_cli(self) -> None:
        self.assertEqual(surface.surface("deepseek"), surface.WEB_APP)
        self.assertTrue(surface.is_web_app("deepseek"))
        self.assertEqual(surface.surface("opencode"), surface.CLI)
        self.assertEqual(surface.surface("claude"), surface.TUI)
        self.assertFalse(surface.is_web_app("claude"))


class ArgvTest(HarnessHome):
    def test_web_argv_is_loopback_and_does_not_open_a_browser(self) -> None:
        self.assertEqual(
            ds.deepseek_web_spawn_args(3080),
            ["--profile", "web", "--no-open", "--host", "127.0.0.1", "--port", "3080"],
        )
        self.assertNotIn("opencode", ds.deepseek_web_spawn_args(0))

    def test_headless_argv_is_explicit_and_rejects_a_relative_workspace(self) -> None:
        args = ds.deepseek_headless_spawn_args(WS, "review the diff", None)
        self.assertEqual(args, ["--profile", "headless", "review the diff"])
        self.assertNotIn("--model", args)
        self.assertNotIn("opencode", args)
        resumed = ds.deepseek_headless_spawn_args(WS, "continue", "session-1")
        self.assertEqual(resumed, ["--profile", "headless", "--session-id", "session-1", "continue"])
        with self.assertRaises(StoreError):
            ds.deepseek_headless_spawn_args("relative", "x", None)
        with self.assertRaises(StoreError):
            ds.deepseek_headless_spawn_args(WS, "   ", None)
        self.assertEqual(parse("deepseek"), "deepseek")

    def test_web_url_parser_keeps_the_tokenized_launch_url_only(self) -> None:
        log = (
            "booting\n"
            "dsh web: opening the default browser; pass --no-open to disable\n"
            "dsh web: http://127.0.0.1:3080/?token=abc\n"
            "later noise\n"
        )
        self.assertEqual(ds.parse_dsh_web_url(log), "http://127.0.0.1:3080/?token=abc")
        self.assertIsNone(ds.parse_dsh_web_url("dsh web: not-a-url"))
        self.assertIsNone(ds.parse_dsh_web_url(""))
        self.assertEqual(ds.parse_dsh_web_port("http://127.0.0.1:3080/?token=abc"), 3080)
        self.assertEqual(ds.parse_dsh_web_port("https://[::1]:8443/"), 8443)
        self.assertIsNone(ds.parse_dsh_web_port("http://127.0.0.1/"))

    def test_llm_unavailable_names_dsh_not_opencode(self) -> None:
        args = llm_dsh.deepseek_headless_args("review this", "session-9")
        self.assertEqual(args, ["--profile", "headless", "--session-id", "session-9", "review this"])
        self.assertTrue(llm_dsh.deepseek_unavailable("missing").find("dsh") >= 0)
        self.assertNotIn("OpenCode", llm_dsh.deepseek_unavailable("missing"))
        with self.assertRaises(ValueError):
            llm_dsh.deepseek_headless_args("  ", None)


WEB = r"""#!{python}
import sys, time
if sys.argv[1:] == ["--version"]:
    sys.exit(0)
if "--profile" in sys.argv and "web" in sys.argv:
    print("dsh web: http://127.0.0.1:3080/?token=abc", flush=True)
    time.sleep(float(__import__("os").environ.get("FAKE_SLEEP", "30")))
    sys.exit(0)
if "--profile" in sys.argv and "headless" in sys.argv:
    print("headless-ok", flush=True)
    sys.exit(0)
sys.exit(1)
"""


class WebAppTest(HarnessHome):
    def setUp(self) -> None:
        super().setUp()
        (self.bin / "dsh").write_text(WEB.format(python=sys.executable))
        (self.bin / "dsh").chmod(0o755)
        self.addCleanup(web_app.stop, "deepseek", str(self.ws))

    def test_start_reuses_one_server_per_workspace_and_stop_clears_it(self) -> None:
        with mock.patch.object(web_app, "WEB_LAUNCH_TIMEOUT", 2.0):
            first = web_app.start("deepseek", str(self.ws))
        self.assertEqual(first["url"], "http://127.0.0.1:3080/?token=abc")
        self.assertEqual(first["port"], 3080)
        self.assertIsNotNone(first["pid"])
        again = web_app.start("deepseek", str(self.ws))
        self.assertEqual(again["pid"], first["pid"])
        self.assertEqual(web_app.status("deepseek", str(self.ws))["url"], first["url"])
        self.assertEqual(web_app.stop("deepseek", str(self.ws)), {})
        self.assertIsNone(web_app.status("deepseek", str(self.ws)))

    def test_refusals(self) -> None:
        with self.assertRaises(JobError) as caught:
            web_app.start("claude", str(self.ws))
        self.assertIn("not a web app", str(caught.exception))
        with self.assertRaises(JobError) as caught:
            web_app.start("deepseek", "relative")
        self.assertEqual(str(caught.exception), "workspace must be an absolute path")


class StartHeadlessTest(HarnessHome):
    def test_start_spawns_dsh_headless_not_opencode(self) -> None:
        self.fake("dsh")
        ws = str(self.ws)
        result = start.start_harness({"harness": "deepseek", "workspace": ws, "prompt": "review"})
        self.assertEqual((result["harness"], result["status"]), ("dsh", "started"))
        call = self.wait_calls(1)[0]
        self.assertEqual(call["argv"][1:], ["--profile", "headless", "review"])
        self.assertEqual(call["cwd"], ws)

    def test_harness_command_is_headless(self) -> None:
        ws = str(self.ws)
        self.assertEqual(
            start.harness_command({"harness": "deepseek", "workspace": ws, "prompt": "p"}),
            ["--profile", "headless", "p"],
        )
