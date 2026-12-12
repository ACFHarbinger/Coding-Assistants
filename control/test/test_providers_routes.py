"""The providers and system routes through a real server on 127.0.0.1, port 0.

``deps_factory`` / ``sources_factory`` are replaced with offline fakes: no network call, no
process and no real home or ``/proc`` file is touched.
"""

from __future__ import annotations

import json
from unittest import mock

from src.agents import routes, system
from src.agents.providers.deps import Deps, HttpResponse, Ran
from src.agents.routes import providers as providers_family
from src.agents.routes import system as system_family
from src.agents.store import audit, open_hub
from src.server import accounts
from support import ServerCase


def _no_proc_run(argv, **_kwargs):  # noqa: ANN001, ANN202
    raise FileNotFoundError(2, "No such file or directory")


class ProvidersRoutesTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.user_home = self.home / "user"
        self.user_home.mkdir()
        self.requests = []

        def transport(request):  # noqa: ANN001, ANN202
            self.requests.append(request)
            if request.url.startswith("https://api.deepseek.com/"):
                return HttpResponse(200, json.dumps({"is_available": True, "balance_infos": [
                    {"currency": "USD", "total_balance": "12.50"}]}).encode())
            return HttpResponse(503, b"")

        deps = Deps.offline(self.user_home, env={"DEEPSEEK_API_KEY": "sk-test"}, transport=transport,
                            data_root=lambda: self.home)
        for target, value in ((providers_family, lambda: deps),):
            patcher = mock.patch.object(target, "deps_factory", value)
            patcher.start()
            self.addCleanup(patcher.stop)
        proc = self.home / "proc"
        (proc / "1").mkdir(parents=True)
        (proc / "stat").write_text("cpu  10 0 10 80 0 0 0 0 0 0\ncpu0 10 0 10 80 0 0 0 0 0 0\n")
        (proc / "meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n")
        (proc / "1" / "stat").write_text("1 (init) S 0 1 1 0 -1 0 0 0 0 0 5 5 0 0 20 0 1 0 1 100 7 0\n")
        patcher = mock.patch.object(system_family, "sources_factory", lambda: system.Sources(
            proc=proc, sys=self.home / "sys", run=_no_proc_run, managed=lambda: [(1, "kimi", "/w")]))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.start()

    def test_rows_and_roles(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in providers_family.ROUTES + system_family.ROUTES], [
            ("GET", "/ca/providers/quotas", routes.OVERSEER),
            ("POST", "/ca/providers/quotas/refresh", routes.OVERSEER),
            ("GET", "/ca/providers/health", routes.ANY),
            ("POST", "/ca/providers/health/refresh", routes.ANY),
            ("GET", "/ca/system/snapshot", routes.OVERSEER),
        ])
        self.assertTrue(set(providers_family.ROUTES + system_family.ROUTES) <= set(routes.all_routes()))

    def test_quotas_list_every_provider_in_order(self) -> None:
        status, _, body = self.call("GET", "/ca/providers/quotas")
        self.assertEqual(status, 200)
        self.assertEqual([q["agent_id"] for q in body],
                         ["claude", "grok", "chat", "cursor", "gemini", "opencode", "deepseek", "muse",
                          "mistral", "qwen", "kimi", "hermes", "llamacpp", "ollama"])
        deepseek = body[6]
        self.assertEqual((deepseek["status"], deepseek["balance"]), ("ok", "Balance $12.50 USD"))
        self.assertEqual(body[2]["detail"], "codex unavailable: No such file or directory (os error 2)")
        self.assertTrue(all(r.url.startswith("https://") for r in self.requests))

    def test_refresh_records_a_snapshot_and_rejects_a_bad_body(self) -> None:
        status, _, body = self.call("POST", "/ca/providers/quotas/refresh", {"agent_id": "deepseek"})
        self.assertEqual((status, body["agent_id"], body["balance_info"]["total"]), (200, "deepseek", 12.5))
        with open_hub() as hub:
            rows = [e for e in audit.list_audit_events(hub.conn) if e["operation"] == "quota.snapshot"]
        self.assertEqual([json.loads(r["process_json"]) for r in rows],
                         [{"kind": "quota.snapshot", "provider": "deepseek", "balance": 12.5}])
        status, _, body = self.call("POST", "/ca/providers/quotas/refresh", {"agent_id": "x"})
        self.assertEqual((status, body["provider"], body["detail"]), (200, "unknown", "Unknown provider agent id"))
        self.assertEqual(self.call("POST", "/ca/providers/quotas/refresh", {"agent": "x"})[0], 400)
        self.assertEqual(self.call("POST", "/ca/providers/quotas/refresh", [1])[0], 400)

    def test_health_routes(self) -> None:
        status, _, body = self.call("GET", "/ca/providers/health")
        self.assertEqual((status, len(body)), (200, 17))
        status, _, body = self.call("POST", "/ca/providers/health/refresh", {"agent_id": "deepseek"})
        self.assertEqual((status, body["authenticated"], body["installed"]), (200, True, False))
        self.assertIn("dsh is not installed", body["detail"])
        self.assertNotIn("sk-test", json.dumps(body))

    def test_system_snapshot_route(self) -> None:
        status, _, body = self.call("GET", "/ca/system/snapshot")
        self.assertEqual(status, 200)
        self.assertEqual(body["memory"], {"total_bytes": 1024000, "used_bytes": 768000, "available_bytes": 256000})
        self.assertEqual(body["processes"][0]["harness"], "kimi")
        self.assertFalse(body["gpu"]["available"])

    def test_partner_may_read_health_but_not_quotas_or_system(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.assertEqual(self.call("GET", "/ca/providers/health", token=partner)[0], 200)
        self.assertEqual(self.call("POST", "/ca/providers/health/refresh", {"agent_id": "qwen"},
                                   token=partner)[0], 200)
        self.assertEqual(self.call("GET", "/ca/providers/quotas", token=partner)[0], 403)
        self.assertEqual(self.call("POST", "/ca/providers/quotas/refresh", {"agent_id": "claude"},
                                   token=partner)[0], 403)
        self.assertEqual(self.call("GET", "/ca/system/snapshot", token=partner)[0], 403)


if __name__ == "__main__":
    import unittest

    unittest.main()
