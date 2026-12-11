"""The workspace and models routes over HTTP: roles, queries, bodies and refusals."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from src.agents import routes
from src.agents.routes import models as models_routes
from src.agents.routes import workspace as workspace_routes
from src.server import accounts
from support import ServerCase

# /ca/models runs opencode, ollama and vibe: a route that runs a process is OVERSEER (plan section 5).
OVERSEER_ONLY = {"/ca/workspace/resource", "/ca/workspace/file", "/ca/workspace/bootstrap", "/ca/models"}


class RouteTableTest(unittest.TestCase):
    def test_roles_follow_the_lane_brief(self) -> None:
        rows = workspace_routes.ROUTES + models_routes.ROUTES
        self.assertEqual(len(rows), 8)
        for row in rows:
            with self.subTest(path=row.path):
                expected = routes.OVERSEER if row.path in OVERSEER_ONLY else routes.ANY
                self.assertEqual(row.role, expected)
                self.assertNotIn("{", row.path)


class WorkspaceOverHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-ws-http-")
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        (self.ws / ".agent/prompts").mkdir(parents=True)
        (self.ws / ".agent/prompts/p.md").write_text("prompt text")
        (self.ws / ".agent/mcp.json").write_text("{}")
        home = mock.patch.dict(os.environ, {"HOME": str(self.ws)})
        home.start()
        self.addCleanup(home.stop)
        self.source = mock.patch.object(workspace_routes, "PROCESS_SOURCE", lambda: [(9, "claude -p hi")])
        self.source.start()
        self.addCleanup(self.source.stop)
        self.run_cli = mock.patch.object(models_routes, "RUN", lambda argv: (_ for _ in ()).throw(FileNotFoundError(2, "x")))
        self.run_cli.start()
        self.addCleanup(self.run_cli.stop)
        self.secret = mock.patch.object(models_routes, "SECRET", {"OPENAI_API_KEY": "sk"}.get)
        self.secret.start()
        self.addCleanup(self.secret.stop)

    def q(self, route: str, **params: str) -> str:
        return route + "?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in params.items())

    def test_partner_reads_lists_but_not_files(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        ws = str(self.ws)
        reads = {
            self.q("/ca/workspace/resources", work_dir=ws): {"prompts": [".agent/prompts/p.md"], "rules": [],
                                                             "workflows": [], "skills": []},
            self.q("/ca/workspace/config-files", work_dir="~"): [".agent/mcp.json"],
            "/ca/workspace/processes": [{"pid": 9, "agent": "Claude", "provider": "anthropic",
                                         "model": "external-process", "command": "claude -p hi"}],
        }
        for path, expected in reads.items():
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path, token=partner)[::2], (200, expected))
        status, _, payload = self.call("GET", self.q("/ca/workspace/validate", path="~"), token=partner)
        self.assertEqual((status, payload["valid"], payload["is_bootstrapped"], payload["path"]), (200, True, True, ws))
        refused = [("GET", self.q("/ca/workspace/resource", work_dir=ws, path=".agent/prompts/p.md"), None),
                   ("GET", self.q("/ca/workspace/file", path=f"{ws}/.agent/prompts/p.md"), None),
                   ("POST", "/ca/workspace/bootstrap", {"work_dir": f"{ws}/new", "create_dir": True}),
                   ("GET", "/ca/models", None)]
        for method, path, body in refused:
            with self.subTest(path=path):
                self.assertEqual(self.call(method, path, body, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))
        self.assertFalse((self.ws / "new").exists())

    def test_overseer_reads_files_and_bootstraps(self) -> None:
        self.start()  # no accounts: the caller is the local overseer
        ws = str(self.ws)
        self.assertEqual(self.call("GET", "/ca/models")[::2], (200, {"openai": ["gpt-4o", "gpt-4o-mini"]}))
        self.assertEqual(self.call("GET", self.q("/ca/workspace/resource", work_dir=ws, path=".agent/prompts/p.md"))[::2],
                         (200, "prompt text"))
        self.assertEqual(self.call("GET", self.q("/ca/workspace/file", path="~/.agent/prompts/p.md"))[::2],
                         (200, "prompt text"))
        self.assertEqual(self.call("GET", self.q("/ca/workspace/file", path=f"{ws}/missing"))[::2],
                         (404, {"error": "No such file or directory (os error 2)"}))
        self.assertEqual(self.call("GET", self.q("/ca/workspace/resource", work_dir=ws, path="x.md"))[::2],
                         (400, {"error": "Invalid path: must be within .agent directory"}))
        self.assertEqual(self.call("POST", "/ca/workspace/bootstrap", {"work_dir": "~/new", "create_dir": True})[::2],
                         (200, None))
        self.assertTrue((self.ws / "new/.agent/AGENTS.md").is_file())
        status, _, payload = self.call("POST", "/ca/workspace/bootstrap", {"work_dir": "~/new"})
        self.assertEqual((status, payload), (409, {"error": "Workspace is already bootstrapped (.agent directory exists)"}))
        status, _, payload = self.call("POST", "/ca/workspace/bootstrap", {"work_dir": ws, "create_dir": "yes"})
        self.assertEqual((status, payload), (400, {"error": "create_dir must be a boolean or null"}))
        status, _, payload = self.call("GET", "/ca/workspace/config-files")
        self.assertEqual((status, payload), (400, {"error": "Workspace path cannot be empty"}))
        status, _, payload = self.call("GET", "/ca/workspace/validate")
        self.assertEqual((status, payload["error"]), (200, "Workspace path cannot be empty"))


if __name__ == "__main__":
    unittest.main()
