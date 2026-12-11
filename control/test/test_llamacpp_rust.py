"""llama.cpp launch (``src/agents/llamacpp.py``, ``routes/llamacpp.py``).

The plan checks are ported from the ``#[cfg(test)]`` module of ``src-tauri/src/llamacpp.rs``.
The job tests run a fake ``llama-server`` from a temp ``PATH``; no real server starts.
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents import llamacpp
from src.agents.llamacpp import (
    LLAMA_SERVER_BIN,
    LLAMA_SERVER_MISSING,
    LlamaError,
    plan_llama_server_launch,
    resolve_llama_server_on_path,
)
from src.agents.routes import OVERSEER
from src.agents.routes import llamacpp as family
from src.server import accounts
from support import ServerCase, TempHome
from test_orchestrator_support import wait_for


def regular_model(directory: Path, name: str) -> Path:
    model = directory / name
    model.touch()
    return model


def write_exec(path: Path, text: str = "#!/bin/sh\nexit 0\n") -> None:
    path.write_text(text)
    path.chmod(0o755)


class PlanRustTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def err(self, *args) -> str:
        with self.assertRaises(LlamaError) as caught:
            plan_llama_server_launch(*args)
        return str(caught.exception)

    def test_plan_accepts_regular_file_and_port_8080(self) -> None:
        # llamacpp.rs: plan_accepts_regular_file_and_port_8080
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        model = regular_model(self.dir, "model.gguf")
        plan = plan_llama_server_launch(str(model), 8080, other.name)
        self.assertEqual(plan.args, ["--host", "127.0.0.1", "--port", "8080", "-m", str(model)])
        self.assertEqual(plan.base_url, "http://127.0.0.1:8080")
        self.assertEqual(plan.cwd, Path(other.name))
        self.assertEqual(model.stat().st_size, 0)

    def test_cwd_uses_model_parent_when_workspace_is_not_a_directory(self) -> None:
        # llamacpp.rs: cwd_uses_model_parent_when_workspace_is_not_a_directory
        model = str(regular_model(self.dir, "model.gguf"))
        self.assertEqual(plan_llama_server_launch(model, 8080, "relative").cwd, self.dir)
        self.assertEqual(plan_llama_server_launch(model, 8080, str(self.dir / "no-such-workspace")).cwd, self.dir)
        self.assertEqual(plan_llama_server_launch(model, 8080, model).cwd, self.dir)

    def test_plan_rejects_relative_path(self) -> None:
        # llamacpp.rs: plan_rejects_relative_path
        for raw in ("model.gguf", "rel/model.gguf", "./model.gguf"):
            self.assertIn("absolute", self.err(raw, 8080, str(self.dir)))

    def test_plan_rejects_parent_dir_components(self) -> None:
        # llamacpp.rs: plan_rejects_parent_dir_components
        model = regular_model(self.dir, "model.gguf")
        dotted = f"{self.dir}/../{self.dir.name}/model.gguf"
        self.assertTrue(Path(dotted).exists())
        self.assertIn("..", self.err(dotted, 8080, str(self.dir)))
        self.assertEqual(model.stat().st_size, 0)

    def test_plan_rejects_symlink(self) -> None:
        # llamacpp.rs: plan_rejects_symlink
        model = regular_model(self.dir, "model.gguf")
        os.symlink(model, self.dir / "link.gguf")
        self.assertIn("symlink", self.err(str(self.dir / "link.gguf"), 8080, str(self.dir)).lower())

    def test_plan_rejects_missing_file_and_directory(self) -> None:
        # llamacpp.rs: plan_rejects_missing_file_and_directory
        self.assertIn("not found", self.err(str(self.dir / "missing.gguf"), 8080, str(self.dir)).lower())
        self.assertIn("regular file", self.err(str(self.dir), 8080, str(self.dir)).lower())

    def test_plan_rejects_port_0_and_70000(self) -> None:
        # llamacpp.rs: plan_rejects_port_0_and_70000
        model = str(regular_model(self.dir, "model.gguf"))
        for port in (0, 70_000, -1, 65536):
            self.assertIn("65535", self.err(model, port, str(self.dir)))
        plan_llama_server_launch(model, 1, str(self.dir))
        plan_llama_server_launch(model, 65535, str(self.dir))

    def test_plan_rejects_nul(self) -> None:
        # llamacpp.rs: plan_rejects_nul
        self.assertIn("nul", self.err("/tmp/model\0.gguf", 8080, "/tmp").lower())

    def test_resolve_llama_server_ignores_other_binaries(self) -> None:
        # llamacpp.rs: resolve_llama_server_ignores_other_binaries
        for name in ("llama-cli", "llama-run", "llama"):
            write_exec(self.dir / name)
        server = self.dir / LLAMA_SERVER_BIN
        server.write_text("not-executable\n")
        with self.assertRaises(LlamaError) as caught:
            resolve_llama_server_on_path("relative-dir")
        self.assertEqual(str(caught.exception), LLAMA_SERVER_MISSING)
        server.chmod(0o644)
        with self.assertRaises(LlamaError):
            resolve_llama_server_on_path(str(self.dir))
        write_exec(server)
        self.assertEqual(resolve_llama_server_on_path(str(self.dir)), server)

    def test_exact_messages(self) -> None:
        self.assertEqual(self.err("", 8080, "/"), "A model file path is required.")
        self.assertEqual(self.err(" 　", 8080, "/"), "A model file path is required.")
        self.assertEqual(self.err("rel", 8080, "/"), "Model path must be absolute and must not contain '..'.")
        model = str(regular_model(self.dir, "m.gguf"))
        self.assertEqual(self.err(model, 0, "/"), "Port must be an integer from 1 to 65535.")
        fifo = self.dir / "fifo"
        os.mkfifo(fifo)
        self.assertEqual(self.err(str(fifo), 8080, "/"), "Model path must be a regular file.")


class JobCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(llamacpp.stop_all)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.out = self.home / "argv.txt"
        write_exec(self.bin / LLAMA_SERVER_BIN,
                   f'#!/bin/sh\necho "started $$ $*" >> "{self.out}"\necho "listening"\nexec sleep 30\n')
        patcher = mock.patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin:/bin"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.models = self.home / "models"
        self.models.mkdir()
        self.model = str(regular_model(self.models, "m.gguf"))

    def launch(self, session: str = "pane-1", port: int = 8080, **over) -> dict:
        args = {"session_id": session, "model_path": self.model, "port": port, "workspace": str(self.home),
                "program": "llama-server", "args": ["--host", "127.0.0.1", "--port", str(port), "-m", self.model]}
        args.update(over)
        return llamacpp.launch_llamacpp_server(**args)


class JobTest(JobCase):
    def test_launch_runs_the_path_binary_with_the_planned_argv(self) -> None:
        self.assertEqual(self.launch(), {"sessionId": "pane-1", "baseUrl": "http://127.0.0.1:8080"})
        self.assertTrue(wait_for(lambda: self.out.exists() and "started" in self.out.read_text()))
        self.assertTrue(self.out.read_text().strip().endswith(f"--host 127.0.0.1 --port 8080 -m {self.model}"))
        jobs = llamacpp.list_jobs()
        self.assertEqual([(j["sessionId"], j["running"], j["exitCode"]) for j in jobs], [("pane-1", True, None)])
        log = Path(jobs[0]["log"])
        self.assertEqual(log, self.home / "control" / "llamacpp" / "pane-1.log")
        self.assertTrue(wait_for(lambda: "listening" in log.read_text()))
        stopped = llamacpp.stop_job("pane-1")
        self.assertFalse(stopped["running"])
        self.assertEqual(llamacpp.list_jobs(), [])
        self.assertIsNone(llamacpp.stop_job("pane-1"))

    def test_same_session_replaces_the_running_job(self) -> None:
        self.launch()
        first = llamacpp.list_jobs()[0]["pid"]
        self.launch(port=8081, model_path=self.model)
        jobs = llamacpp.list_jobs()
        self.assertEqual(len(jobs), 1)
        self.assertNotEqual(jobs[0]["pid"], first)
        self.assertEqual(jobs[0]["baseUrl"], "http://127.0.0.1:8081")
        self.assertTrue(wait_for(lambda: not Path(f"/proc/{first}").exists()
                                 or "zombie" in Path(f"/proc/{first}/status").read_text().lower()))

    def test_ids_that_clean_to_one_name_keep_separate_logs(self) -> None:
        names = {sid: llamacpp._log_name(sid) for sid in ("a_b", "a/b", "a b", "", ".", "..", "x" * 130)}
        self.assertEqual(names["a_b"], "a_b.log")
        self.assertEqual(len(set(names.values())), len(names))
        self.assertTrue(all("/" not in name and name not in (".log", "..log") for name in names.values()))
        self.launch("a_b")
        self.launch("a/b", port=8082, args=["--host", "127.0.0.1", "--port", "8082", "-m", self.model])
        logs = {job["sessionId"]: job["log"] for job in llamacpp.list_jobs()}
        self.assertNotEqual(logs["a_b"], logs["a/b"])
        self.assertEqual(Path(logs["a/b"]).parent, self.home / "control" / "llamacpp")

    def test_concurrent_launches_of_one_id_leave_one_tracked_child(self) -> None:
        """Two launches of one id at once: the second waits, then stops the first's child."""
        real_track = llamacpp.processes.track
        popens = []
        gate = threading.Event()

        def slow_track(popen, label):
            popens.append(popen)
            if len(popens) == 1:
                gate.set()
                time.sleep(0.3)  # the other launch runs now, unless launches are serialised
            return real_track(popen, label)

        with mock.patch.object(llamacpp.processes, "track", side_effect=slow_track):
            first = threading.Thread(target=self.launch)
            first.start()
            self.assertTrue(gate.wait(5))
            self.launch(port=8081, args=["--host", "127.0.0.1", "--port", "8081", "-m", self.model])
            first.join(5)
        jobs = llamacpp.list_jobs()
        self.assertEqual(len(popens), 2)
        self.assertEqual([(j["sessionId"], j["pid"], j["baseUrl"]) for j in jobs],
                         [("pane-1", popens[1].pid, "http://127.0.0.1:8081")])
        self.assertTrue(wait_for(lambda: popens[0].poll() is not None))

    def test_refusals(self) -> None:
        cases = (
            ({"session_id": ""}, "terminal session id is invalid"),
            ({"session_id": "a\0b"}, "terminal session id is invalid"),
            ({"program": "llama-cli"}, "llama.cpp launch only runs llama-server with the validated arguments."),
            ({"args": ["--host", "0.0.0.0", "--port", "8080", "-m", "x"]},
             "llama.cpp launch only runs llama-server with the validated arguments."),
            ({"port": 0}, "Port must be an integer from 1 to 65535."),
        )
        for over, text in cases:
            with self.subTest(text=text):
                with self.assertRaises(LlamaError) as caught:
                    self.launch(**over)
                self.assertEqual(str(caught.exception), text)
        with mock.patch.dict(os.environ, {"PATH": "/nonexistent-dir"}):
            with self.assertRaises(LlamaError) as caught:
                self.launch()
        self.assertEqual(str(caught.exception), LLAMA_SERVER_MISSING)
        self.assertEqual(llamacpp.list_jobs(), [])

    def test_stop_all(self) -> None:
        self.launch("a")
        self.launch("b", port=8082, args=["--host", "127.0.0.1", "--port", "8082", "-m", self.model])
        self.assertEqual(len(llamacpp.list_jobs()), 2)
        llamacpp.stop_all()
        self.assertEqual(llamacpp.list_jobs(), [])


class RouteTest(ServerCase, JobCase):
    def test_rows_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in family.ROUTES],
                         [("POST", "/ca/llamacpp/launch", OVERSEER), ("GET", "/ca/llamacpp/jobs", OVERSEER),
                          ("POST", "/ca/llamacpp/stop", OVERSEER)])

    def body(self, **over) -> dict:
        body = {"session_id": "p", "model_path": self.model, "port": 8080, "workspace": str(self.home),
                "program": "llama-server", "args": ["--host", "127.0.0.1", "--port", "8080", "-m", self.model],
                "rows": 24, "cols": 80}
        body.update(over)
        return body

    def test_launch_list_stop_over_http(self) -> None:
        self.start()
        status, _, payload = self.call("POST", "/ca/llamacpp/launch", self.body())
        self.assertEqual((status, payload), (200, {"sessionId": "p", "baseUrl": "http://127.0.0.1:8080"}))
        status, _, jobs = self.call("GET", "/ca/llamacpp/jobs")
        self.assertEqual((status, [j["sessionId"] for j in jobs]), (200, ["p"]))
        status, _, stopped = self.call("POST", "/ca/llamacpp/stop", {"session_id": "p"})
        self.assertEqual((status, stopped["running"]), (200, False))
        self.assertEqual(self.call("POST", "/ca/llamacpp/stop", {"session_id": "p"})[2], {"error": "no llama.cpp job p"})

    def test_bad_bodies(self) -> None:
        self.start()
        port_text = "port must be an integer from -9223372036854775808 to 9223372036854775807"
        for over, text in (({"port": "8080"}, port_text), ({"port": 8080.0}, port_text),
                           ({"args": "x"}, "args must be an array of strings"),
                           ({"model_path": None}, "model_path must be a string"),
                           ({"port": 99999}, "Port must be an integer from 1 to 65535.")):
            with self.subTest(text=text):
                status, _, payload = self.call("POST", "/ca/llamacpp/launch", self.body(**over))
                self.assertEqual((status, payload), (400, {"error": text}))

    def test_partner_is_refused(self) -> None:
        accounts.save_account("boss", "overseer")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for method, path, body in (("POST", "/ca/llamacpp/launch", self.body()), ("GET", "/ca/llamacpp/jobs", None),
                                   ("POST", "/ca/llamacpp/stop", {"session_id": "p"})):
            self.assertEqual(self.call(method, path, body, token=partner)[0], 403)
        self.assertEqual(llamacpp.list_jobs(), [])


if __name__ == "__main__":
    unittest.main()
