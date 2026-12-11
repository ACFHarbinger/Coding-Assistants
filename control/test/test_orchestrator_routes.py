"""``/ca/run`` over HTTP (``routes/run.py``) and the LLM seam (``agent/llm_seam.py``)."""

from __future__ import annotations

import importlib.util
import shutil
import threading
import unittest
from pathlib import Path
from unittest import mock

from src.agents import background
from src.agents.agent import commands, llm_seam, memory_recall, periodic_consolidation
from src.agents.routes import OVERSEER
from src.agents.routes import run as family
from src.server import accounts
from support import ServerCase, TempHome
from test_orchestrator_support import ScriptedClient, config_json, published, wait_for


class RunRoutesCase(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.ws = self.home / "ws"
        self.ws.mkdir()
        for target, value in ((memory_recall, ("RECALL", lambda hub, q, limit, ws: [])),
                              (background.Poller, ("start", lambda self: None))):
            patcher = mock.patch.object(target, *value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(background.stop)
        periodic_consolidation.reset()
        self.client = ScriptedClient()
        llm_seam.set_client(self.client)
        self.addCleanup(llm_seam.set_client, None)

    def body(self, *roles: str, **extra) -> dict:
        return {"config": config_json(str(self.ws), *roles), "task": "Build it", **extra}


class StdlibOnlyTest(unittest.TestCase):
    """This lane's server code imports only the standard library and ``src``."""

    def test_imports(self) -> None:
        import ast
        import sys
        from pathlib import Path

        src = Path(__file__).resolve().parents[1] / "src" / "agents"
        files = [*sorted((src / "agent").glob("*.py")), src / "file_tools.py", src / "llamacpp.py",
                 src / "background.py", src / "routes" / "run.py", src / "routes" / "llamacpp.py"]
        self.assertGreaterEqual(len(files), 18)
        for path in files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    top = name.split(".")[0]
                    with self.subTest(file=path.name, module=name):
                        self.assertTrue(top in ("src", "__future__") or top in sys.stdlib_module_names)


class RowsTest(unittest.TestCase):
    def test_three_overseer_rows(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in family.ROUTES],
                         [("POST", "/ca/run", OVERSEER), ("POST", "/ca/run/cancel", OVERSEER),
                          ("POST", "/ca/run/input", OVERSEER)])


class RunRoutesTest(RunRoutesCase):
    def test_run_returns_the_outcome(self) -> None:
        self.start()
        self.client.replies.extend(["done", "summary"])
        status, _, payload = self.call("POST", "/ca/run", self.body("Dev", task_id="r-1"))
        self.assertEqual((status, payload), (200, {"task_id": "r-1", "result": "## Dev Output\ndone\n\n"}))
        self.assertEqual([(e["status"]) for e in published("task-lifecycle")], ["started", "finished"])

    def test_failed_task_is_a_400_after_its_event(self) -> None:
        self.start()
        self.client.replies.append(RuntimeError("provider down"))
        status, _, payload = self.call("POST", "/ca/run", self.body("Dev", task_id="r-2"))
        self.assertEqual((status, payload), (400, {"error": "provider down"}))
        self.assertEqual(published("task-lifecycle")[-1]["detail"], "provider down")

    def test_input_and_cancel_while_a_run_is_held(self) -> None:
        self.start()
        self.client.replies.extend(["[[ASK_USER]] which?", "used it", "s"])
        out: dict = {}
        thread = threading.Thread(target=lambda: out.update(
            reply=self.call("POST", "/ca/run", self.body("Dev", task_id="held"), timeout=20)))
        thread.start()
        self.assertTrue(wait_for(lambda: any(e.get("event_type") == "question" for e in published("agent-event"))))
        status, _, payload = self.call("POST", "/ca/run/input", {"task_id": "held", "input": "a.txt"})
        self.assertEqual((status, payload), (200, None))
        thread.join(10)
        self.assertEqual(out["reply"][2], {"task_id": "held", "result": "## Dev Output\nused it\n\n"})
        status, _, payload = self.call("POST", "/ca/run/input", {"task_id": "held", "input": "late"})
        self.assertEqual((status, payload),
                         (404, {"error": "No active task 'held' waiting for input (it may have finished)"}))
        self.assertEqual(self.call("POST", "/ca/run/cancel", {"task_id": "held"})[:1], (200,))

    def test_cancel_a_held_run(self) -> None:
        self.start()
        started, release = threading.Event(), threading.Event()

        def slow(call):
            started.set()
            release.wait(5)
            return "x"

        self.client.replies.append(slow)
        out: dict = {}
        thread = threading.Thread(target=lambda: out.update(
            reply=self.call("POST", "/ca/run", self.body("Planner", "Dev", task_id="c"), timeout=20)))
        thread.start()
        self.assertTrue(started.wait(5))
        self.assertEqual(self.call("POST", "/ca/run/cancel", {"task_id": "c"})[0], 200)
        release.set()
        thread.join(10)
        self.assertEqual(out["reply"][0], 400)
        self.assertEqual(out["reply"][2], {"error": "Task cancelled"})
        self.assertEqual([e["status"] for e in published("task-lifecycle")], ["started", "cancelled", "failed"])

    def test_cancel_wakes_a_run_held_on_ask_user(self) -> None:
        # Not in Rust (B2-FIX-CONTROL 2): the held POST /ca/run returns at once as cancelled.
        self.start()
        self.client.replies.extend(["[[ASK_USER]] which?", "never", "s"])
        out: dict = {}
        thread = threading.Thread(target=lambda: out.update(
            reply=self.call("POST", "/ca/run", self.body("Dev", task_id="wake"), timeout=20)))
        thread.start()
        self.assertTrue(wait_for(lambda: any(e.get("event_type") == "question" for e in published("agent-event"))))
        self.assertEqual(self.call("POST", "/ca/run/cancel", {"task_id": "wake"})[0], 200)
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual((out["reply"][0], out["reply"][2]), (400, {"error": "Task cancelled"}))
        self.assertEqual([e["status"] for e in published("task-lifecycle")], ["started", "cancelled", "failed"])
        status, _, payload = self.call("POST", "/ca/run/input", {"task_id": "wake", "input": "late"})
        self.assertEqual(status, 404)

    def test_bad_bodies(self) -> None:
        self.start()
        cases = (
            ({"task": "t"}, "config must be an object"),
            ({**self.body("Dev"), "task": 5}, "task must be a string"),
            ({**self.body("Dev"), "task_id": 5}, "task_id must be a string or null"),
            ({**self.body("Dev"), "task_id": "a/b"}, "task_id must match [A-Za-z0-9_-]+"),
            ({"config": {**config_json(str(self.ws), "Dev"), "roles": {}}, "task": "t"}, "config.roles must be an array"),
        )
        for body, text in cases:
            with self.subTest(text=text):
                self.assertEqual(self.call("POST", "/ca/run", body)[1:][1], {"error": text})
        self.assertEqual(self.call("POST", "/ca/run/cancel", {})[2], {"error": "task_id must be a string"})
        self.assertEqual(self.call("POST", "/ca/run/input", {"task_id": "x"})[2], {"error": "input must be a string"})
        self.assertEqual(self.client.calls, [])

    def test_conflicts_are_409(self) -> None:
        self.start()
        started, release = threading.Event(), threading.Event()

        def slow(call):
            started.set()
            release.wait(5)
            return "x"

        self.client.replies.extend([slow, "s"])
        thread = threading.Thread(target=lambda: self.call("POST", "/ca/run", self.body("Dev", task_id="dup"),
                                                           timeout=20))
        thread.start()
        self.assertTrue(started.wait(5))
        status, _, payload = self.call("POST", "/ca/run", self.body("Dev", task_id="dup"))
        self.assertEqual((status, payload), (409, {"error": "task_id 'dup' is already active"}))
        release.set()
        thread.join(10)

    def test_unported_llm_client_is_501(self) -> None:
        """Before lane P11 part 1 merges the run fails as 501, not as a 400 task error."""
        llm_seam.set_client(None)
        self.start()
        with mock.patch.object(llm_seam.importlib.util, "find_spec", return_value=None):
            status, _, payload = self.call("POST", "/ca/run", self.body("Dev", task_id="np"))
        self.assertEqual((status, payload), (501, {"error": "not ported yet: chat_completion"}))
        self.assertEqual([(e["task_id"], e["status"]) for e in published("task-lifecycle")],
                         [("np", "started"), ("np", "failed")])

    def test_partner_gets_403_and_nothing_runs(self) -> None:
        accounts.save_account("boss", "overseer")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for path, body in (("/ca/run", self.body("Dev")), ("/ca/run/cancel", {"task_id": "x"}),
                           ("/ca/run/input", {"task_id": "x", "input": "y"})):
            self.assertEqual(self.call("POST", path, body, token=partner)[0], 403)
        self.assertEqual(self.client.calls, [])
        self.assertFalse(background.running())


class SeamTest(TempHome):
    def test_default_client_without_part_one_is_501(self) -> None:
        with mock.patch.object(llm_seam.importlib.util, "find_spec", return_value=None):
            with self.assertRaises(llm_seam.JobError) as caught:
                llm_seam.client().chat_completion({}, "p", None, "s", None, None)
            self.assertEqual((str(caught.exception), caught.exception.status), ("not ported yet: chat_completion", 501))
            with self.assertRaises(llm_seam.JobError) as caught:
                llm_seam.client().is_direct_http_provider("openai", None)
            self.assertEqual(str(caught.exception), "not ported yet: is_direct_http_provider")

    def test_set_client_and_summarizer(self) -> None:
        fake = ScriptedClient(["summary"])
        llm_seam.set_client(fake)
        self.addCleanup(llm_seam.set_client, None)
        self.assertIs(llm_seam.client(), fake)
        self.assertEqual(llm_seam.summarizer({"provider": "p"}, "prompt", "/ws"), "summary")
        self.assertEqual((fake.calls[0]["source"], fake.calls[0]["work_dir"], fake.calls[0]["mcp"]),
                         ("Memory consolidation", "/ws", None))
        llm_seam.set_client(None)
        self.assertIsInstance(llm_seam.client(), llm_seam.PortedClient)

    def test_ported_client_maps_arguments_by_name(self) -> None:
        seen = {}

        class LLMClient:
            def chat_completion(self, config, prompt, work_dir=None, source="", mcp_config_path=None, token=None,
                                on_delta=None):
                seen.update(config=config, prompt=prompt, work_dir=work_dir, source=source,
                            mcp=mcp_config_path, token=token, on_delta=on_delta)
                return "ok"

        class ModelConfig:
            @staticmethod
            def from_json(value):
                return ("model", value["provider"])

        fake_llm = mock.Mock(LLMClient=LLMClient, ModelConfig=ModelConfig)
        token = threading.Event()
        with mock.patch.object(llm_seam, "_module", return_value=fake_llm):
            self.assertEqual(llm_seam.PortedClient().chat_completion({"provider": "openai"}, "hi", "/w", "Dev",
                                                                     "/m.json", token), "ok")
        self.assertEqual(seen, {"config": ("model", "openai"), "prompt": "hi", "work_dir": "/w", "source": "Dev",
                                "mcp": "/m.json", "token": token, "on_delta": None})

    def test_unknown_required_argument_is_501(self) -> None:
        class LLMClient:
            def chat_completion(self, config, prompt, sink):
                return "never"

        with mock.patch.object(llm_seam, "_module", return_value=mock.Mock(LLMClient=LLMClient, ModelConfig=None)):
            with self.assertRaises(llm_seam.JobError) as caught:
                llm_seam.PortedClient().chat_completion({}, "p", None, "s", None, None)
        self.assertEqual(str(caught.exception), "not ported yet: chat_completion argument sink")

    def test_part_one_signature_with_a_required_bus(self) -> None:
        """Part 1 keeps Rust's ``bus`` (``client/llm.rs`` ``chat_completion``), required and
        positional; the seam passes ``None``, which part 1 reads as the control event stream."""
        seen = {}

        class LLMClient:
            def chat_completion(self, config, prompt, work_dir, bus, source, mcp_config_path, token):
                seen.update(config=config, prompt=prompt, work_dir=work_dir, bus=bus, source=source,
                            mcp=mcp_config_path, token=token)
                return "ok"

        class ModelConfig:
            @classmethod
            def from_json(cls, value):
                return ("model", value["provider"])

        token = threading.Event()
        with mock.patch.object(llm_seam, "_module",
                               return_value=mock.Mock(LLMClient=LLMClient, ModelConfig=ModelConfig)):
            self.assertEqual(llm_seam.PortedClient().chat_completion({"provider": "ollama"}, "hi", "/w", "Dev",
                                                                     None, token), "ok")
        self.assertEqual(seen, {"config": ("model", "ollama"), "prompt": "hi", "work_dir": "/w", "bus": None,
                                "source": "Dev", "mcp": None, "token": token})

    @unittest.skipUnless(importlib.util.find_spec("src.agents.llm") is not None,
                         "src.agents.llm (lane P11 part 1) is not merged yet")
    def test_real_part_one_names_exist(self) -> None:
        """Once part 1 merges, the names the seam imports must exist with usable signatures."""
        import inspect

        from src.agents.llm import http as llm_http
        from src.agents.llm import llm as llm_module

        self.assertTrue(callable(llm_http.is_direct_http_provider))
        self.assertIsInstance(llm_http.is_direct_http_provider("openai", None), bool)
        self.assertFalse(llm_http.is_direct_http_provider("opencode", None))
        self.assertTrue(llm_http.is_direct_http_provider("opencode", "http://127.0.0.1:1"))
        params = inspect.signature(llm_module.LLMClient().chat_completion).parameters
        known = {"config", "prompt", "work_dir", "bus", "source", "mcp_config_path", "token"}
        unknown_required = [name for name, p in params.items()
                            if name not in known and p.default is p.empty
                            and p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)]
        self.assertEqual(unknown_required, [])
        self.assertTrue({"config", "prompt"} <= set(params))

    @unittest.skipUnless(importlib.util.find_spec("src.agents.llm") is not None,
                         "src.agents.llm (lane P11 part 1) is not merged yet")
    def test_real_part_one_call_through_the_seam(self) -> None:
        """A real call through part 1, offline: ``ollama`` with no endpoint runs ``ollama run
        <model> <prompt>`` (``client/llm.rs``), here a fake on a temp PATH. The role config is the
        one ``parse_agent_config`` gives the orchestrator."""
        import os
        import stat
        import tempfile

        from src.agents.agent.types import parse_agent_config

        bin_dir = Path(tempfile.mkdtemp(prefix="ca-fake-ollama-"))
        self.addCleanup(shutil.rmtree, bin_dir, True)
        fake = bin_dir / "ollama"
        fake.write_text('#!/bin/sh\nprintf "reply from %s\\n" "$2"\n')
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        role = parse_agent_config(config_json(str(self.home), "Dev", provider="ollama")).roles[0]
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}):
            reply = llm_seam.PortedClient().chat_completion(role.config, "hi", str(self.home), "Dev", None,
                                                            threading.Event())
        self.assertEqual(reply, "reply from gpt-4o-mini\n")
        streamed = [e for e in published("agent-event") if e.get("event_type") == "stream"]
        self.assertEqual([(e["source"], e["content"]) for e in streamed], [("Dev", "reply from gpt-4o-mini\n")])


class BodyLimitTest(unittest.TestCase):
    def test_run_body_may_carry_a_large_mcp_config(self) -> None:
        self.assertEqual(family.BODY_LIMITS, {("POST", "/ca/run"): 4 * 1024 * 1024})


class CommandsDirectTest(TempHome):
    def test_run_agent_task_is_callable_without_http(self) -> None:
        """Lane P14 (TCP StartTask) calls ``commands.run_agent_task`` directly."""
        from src.agents.agent.types import parse_agent_config

        ws = self.home / "ws"
        ws.mkdir()
        with mock.patch.object(memory_recall, "RECALL", lambda hub, q, limit, w: []):
            outcome = commands.run_agent_task(parse_agent_config(config_json(str(ws), "Dev")), "t",
                                              client=ScriptedClient(["x", "s"]))
        self.assertEqual(outcome["result"], "## Dev Output\nx\n\n")


if __name__ == "__main__":
    unittest.main()
