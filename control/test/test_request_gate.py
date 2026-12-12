"""The request gate: cross-site writes and foreign Host headers are refused on every route.

Before accounts are bootstrapped an unauthenticated loopback request acts as the overseer,
and the JSON reader accepts any Content-Type, so a page in the overseer's browser could
send a preflight-free text/plain POST to any write route. These tests send the requests a
browser would send for such a page (and for a DNS-rebinding page) and the requests each
real client sends. Everything runs against a server on a free port with a tmp data root.
"""

from __future__ import annotations

import http.client
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.dashboard.overseer import tasks
from src.server import _host_allowed, serve, session_kind_for
from src.server.accounts import accounts_initialized, bootstrap_overseer

from common.paths import repo_root  # isort: skip  (``src`` puts the repo root on sys.path)

EVIL = "https://evil.example"
REFUSED = "cross-site request refused"
BAD_HOST = "host not allowed"
ID = "0" * 32
TASK = {"title": "t", "description": "d", "by": "tester"}

# One or more of each class of write route: (method, path, body).
WRITES = [
    ("POST", "/tasks", TASK),
    ("POST", "/tasks/read", {}),
    ("PATCH", f"/tasks/{ID}", {"status": "done"}),
    ("PUT", f"/tasks/{ID}/answers", {}),
    ("POST", "/accounts", {"name": "evil", "role": "overseer"}),
    ("PUT", "/accounts", {"name": "evil", "role": "overseer"}),
    ("PUT", "/settings/cloud", {"cloud": {"wandb": True}}),
    ("POST", "/settings/x", {}),
    ("POST", "/filters/x", {}),
    ("POST", "/sources/x", {}),
    ("PUT", "/worktree", {}),
    ("POST", "/jobs", {"workflow": "x", "prompt": "p", "seed": 1}),
    ("POST", f"/jobs/{ID}/image", {}),
    ("POST", f"/jobs/{ID}/edit", {}),
    ("POST", f"/jobs/{ID}/undo", {}),
    ("POST", f"/jobs/{ID}/decision", {"decision": "keep"}),
    ("POST", f"/jobs/{ID}/comfy", {}),
    ("POST", f"/jobs/{ID}/rating", {}),
    ("POST", "/jobs/pipeline", {"kind": "crawl"}),
    ("POST", f"/jobs/pipeline/{ID}/cancel", {}),
    ("POST", f"/jobs/pipeline/{ID}/heartbeat", {}),
    ("POST", "/pipeline/query/preview", {}),
    ("POST", "/catalog/datasets", {}),
    ("POST", "/catalog/search", {}),
    ("POST", "/sets", {"name": "evil"}),
    ("POST", "/sets/evil/image", {}),
    ("POST", "/sets/evil/promote", {}),
    ("POST", "/media/verdict", {}),
    ("POST", "/media/seen", {}),
    ("POST", "/media/seen/dir", {}),
    ("POST", "/media/meta", {}),
    ("POST", "/media/meta/sync", {}),
    ("POST", "/blind/pack/review", {}),
    ("POST", "/blind/pack/reveal", {}),
    ("POST", "/ledger", {}),
    ("POST", "/ledger/hash", {}),
    ("POST", "/training", {}),
    ("POST", "/stats/ingest", {}),
    ("POST", "/economy/entries", {}),
    ("POST", "/studio/boards", {}),
    ("POST", f"/studio/boards/{ID}/accept", {}),
    ("POST", "/drafts", {}),
    ("POST", f"/drafts/{ID}/accept", {}),
    ("POST", "/extract/probe", {}),
    ("POST", "/extract/snapshot", {}),
    ("POST", "/extract/export", {}),
    ("POST", "/extract/preview", {}),
    ("POST", "/extract/still", {}),
    ("POST", "/extract/delete", {}),
    ("POST", "/extract/export-job", {}),
    ("POST", "/stitch/adjustments", {}),
    ("POST", "/stitch/rerun", {}),
    ("POST", "/research/journals/j/rows", {}),
    ("POST", "/research/journals/j/sessions", {}),
    ("POST", "/research/runs", {}),
    ("POST", "/research/runs/sweep", {}),
    ("POST", f"/research/runs/jobs/{ID}/cancel", {}),
    ("PUT", "/research/runs/r/t1", {}),
    ("POST", "/research/runs/t1-batch", {"shot": "shotA", "seed": 101}),
    ("POST", "/research/runs/t1-batch/undo", {"batch_id": "0" * 8 + "-0000-0000-0000-" + "0" * 12}),
    ("POST", "/blind4/sheet", {}),
    ("POST", "/blind4/pick", {}),
    ("POST", "/blind4/queue", {}),
    ("POST", "/no/such/route", {}),
]


class GateBase(unittest.TestCase):
    session_kind = "loopback"
    config = ""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.tmp / "data"),
                                      "CA_HOME": str(self.tmp / "ca"),
                                      "ROGUE_PLAY_HOT": str(self.tmp / "hot"),
                                      "ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "runs"),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.tmp / "ref")})
        env.start()
        self.addCleanup(env.stop)
        conf = self.tmp / "default.yaml"
        conf.write_text(self.config, encoding="utf-8")
        cfg = patch("src.config.config_path", return_value=conf)
        cfg.start()
        self.addCleanup(cfg.stop)
        self.server = serve(port=0, session_kind=self.session_kind)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_port
        self.own = f"http://127.0.0.1:{self.port}"

    def send(self, method: str, path: str, body: dict | bytes | None = None, *, host: str | None = "",
             content_type: str = "text/plain;charset=UTF-8", **headers: str):
        """One raw request. ``host=""`` sends the usual Host, ``host=None`` sends none (HTTP/1.0)."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(conn.close)
        if host is None:
            conn._http_vsn, conn._http_vsn_str = 10, "HTTP/1.0"
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        if host is not None:
            conn.putheader("Host", host or f"127.0.0.1:{self.port}")
        data = body if isinstance(body, bytes) else (None if body is None else json.dumps(body).encode())
        if data is not None:
            conn.putheader("Content-Type", content_type)
            conn.putheader("Content-Length", str(len(data)))
        for name, value in headers.items():
            conn.putheader(name.replace("_", "-"), value)
        conn.endheaders(data)
        response = conn.getresponse()
        raw = response.read()
        try:
            parsed = json.loads(raw) if raw else {}
        except ValueError:
            parsed = {"raw": raw}
        return response.status, parsed, response.headers

    def refused(self, method: str, path: str, body=None, **kw) -> None:
        status, parsed, _ = self.send(method, path, body, **kw)
        self.assertEqual((status, parsed.get("error")), (403, REFUSED), f"{method} {path} {kw}")

    def not_refused(self, method: str, path: str, body=None, **kw):
        status, parsed, headers = self.send(method, path, body, **kw)
        error = parsed.get("error") if isinstance(parsed, dict) else None
        self.assertNotIn(error, (REFUSED, BAD_HOST), f"{method} {path} {kw}")
        return status, parsed, headers


class OuterCaHomeTests(GateBase):
    """A CA_HOME already set in the developer's environment is never the test's account store."""

    def setUp(self) -> None:
        outer = tempfile.TemporaryDirectory()
        self.addCleanup(outer.cleanup)
        self.outer = Path(outer.name)
        env = patch.dict(os.environ, {"CA_HOME": outer.name})
        env.start()
        self.addCleanup(env.stop)
        super().setUp()

    def test_accounts_stay_out_of_the_outer_ca_home(self) -> None:
        self.assertFalse(accounts_initialized())
        bootstrap_overseer("o")
        self.assertTrue(accounts_initialized())
        self.assertEqual(list(self.outer.iterdir()), [])
        self.assertTrue((self.tmp / "ca" / "control" / "accounts.json").is_file())


class CrossSiteWriteTests(GateBase):
    def test_a_web_page_cannot_reach_any_write_route(self):
        for method, path, body in WRITES:
            with self.subTest(route=f"{method} {path}"):
                self.refused(method, path, body, Origin=EVIL)
        self.assertEqual(tasks.list_tasks()["tasks"], [])
        self.assertFalse(accounts_initialized())
        self.assertEqual(self.server.supervisor.store.list(), [])
        self.assertFalse((self.tmp / "data" / "settings" / "cloud.json").exists())

    def test_every_shape_of_foreign_origin_is_refused(self):
        other_port = self.port + 1 if self.port < 65535 else self.port - 1
        for origin in (EVIL, f"http://evil.example:{self.port}", "null", f"https://127.0.0.1:{self.port}",
                       f"http://127.0.0.1:{other_port}", f"http://localhost:{other_port}",
                       "http://127.0.0.1:5177", f"http://127.0.0.1.evil.example:{self.port}",
                       f"http://localhost:{self.port}"):  # not the origin the request was sent to
            with self.subTest(origin=origin):
                self.refused("POST", "/tasks", TASK, Origin=origin)
                self.refused("POST", "/tasks", TASK, Origin=origin, content_type="application/json")
        self.assertEqual(tasks.list_tasks()["tasks"], [])

    def test_referer_stands_in_when_origin_is_absent(self):
        self.refused("POST", "/tasks", TASK, Referer=EVIL + "/page?x=1")
        self.refused("POST", "/tasks", TASK, Referer="not a url")
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, Referer=self.own + "/studio")[0], 201)
        # Origin wins when both are sent.
        self.refused("POST", "/tasks", TASK, Origin=EVIL, Referer=self.own + "/studio")

    def test_fetch_metadata_stands_in_when_both_are_absent(self):
        self.refused("POST", "/tasks", TASK, Sec_Fetch_Site="cross-site")
        self.refused("POST", "/tasks", TASK, Sec_Fetch_Site="same-site")  # another port on loopback
        for site in ("same-origin", "none"):
            self.assertEqual(self.not_refused("POST", "/tasks", TASK, Sec_Fetch_Site=site)[0], 201)

    def test_a_cross_site_write_is_refused_with_a_valid_token_too(self):
        token = bootstrap_overseer("overseer")
        self.refused("POST", "/tasks", TASK, Origin=EVIL, Authorization="Bearer " + token)
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, Authorization="Bearer " + token)[0], 201)

    def test_reads_from_another_origin_get_no_cors_grant(self):
        for path in ("/health", "/tasks", "/jobs", "/studio"):
            with self.subTest(path=path):
                status, _, headers = self.not_refused("GET", path, Origin=EVIL)
                self.assertEqual(status, 200)
                self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
        for origin in (EVIL, "http://127.0.0.1:5177", "http://localhost:5177", self.own):
            status, _, headers = self.send("OPTIONS", "/tasks", Origin=origin,
                                           Access_Control_Request_Method="POST")
            self.assertEqual(status, 204)
            self.assertIsNone(headers.get("Access-Control-Allow-Origin"), origin)


class LegitimateClientTests(GateBase):
    def test_the_desktop_app_and_cli_shapes(self):
        # Qt's QNetworkAccessManager, urllib and curl: Host is the URL's host:port, no Origin.
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"LocalHost:{self.port}",
                     f"[::1]:{self.port}"):
            with self.subTest(host=host):
                self.assertEqual(self.not_refused("GET", "/health", host=host)[0], 200)
                status, created, _ = self.not_refused("POST", "/tasks", TASK, host=host,
                                                      content_type="application/json")
                self.assertEqual(status, 201)
                status, _, _ = self.not_refused("PATCH", f"/tasks/{created['id']}", {"status": "in_progress"},
                                                host=host, content_type="application/json")
                self.assertEqual(status, 200)
        self.assertEqual(self.not_refused("PUT", "/settings/cloud", {"cloud": {"wandb": False}},
                                          content_type="application/json")[0], 200)
        self.assertEqual(self.not_refused("POST", f"/jobs/{ID}/image", b"\x89PNG", content_type="image/png",
                                          X_Image_Name="a.png")[0], 400)  # reached the job store

    def test_an_http_1_0_client_without_a_host_header(self):
        self.assertEqual(self.not_refused("GET", "/health", host=None)[0], 200)
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, host=None)[0], 201)

    def test_the_servers_own_studio_page(self):
        # fetch() from http://<host>:<port>/studio: Origin is the origin the page was loaded from.
        for name in ("127.0.0.1", "localhost"):
            host = f"{name}:{self.port}"
            with self.subTest(host=host):
                self.assertEqual(self.not_refused("GET", "/studio", host=host, Sec_Fetch_Site="none")[0], 200)
                self.assertEqual(self.not_refused("GET", "/jobs", host=host, Referer=f"http://{host}/studio",
                                                  Sec_Fetch_Site="same-origin")[0], 200)
                status, _, _ = self.not_refused(
                    "POST", "/jobs", {"workflow": "nope", "prompt": "p", "seed": 1}, host=host,
                    content_type="application/json", Origin=f"http://{host}",
                    Referer=f"http://{host}/studio", Sec_Fetch_Site="same-origin")
                self.assertEqual(status, 400)  # reached create_job, which rejects the workflow name

    def test_a_job_worker_heartbeat(self):
        status, parsed, _ = self.not_refused("POST", f"/jobs/pipeline/{ID}/heartbeat", {},
                                             content_type="application/json", Authorization="Bearer nope")
        self.assertEqual((status, parsed["error"]), (401, "invalid job token"))

    def test_a_link_from_another_site_can_still_open_a_page(self):
        status, _, _ = self.not_refused("GET", "/studio", Referer=EVIL + "/", Sec_Fetch_Site="cross-site")
        self.assertEqual(status, 200)


class HostHeaderTests(GateBase):
    def bad_host(self, method: str, path: str, host: str, body=None) -> None:
        status, parsed, _ = self.send(method, path, body, host=host)
        self.assertEqual((status, parsed.get("error")), (403, BAD_HOST), f"{method} {path} {host}")

    def test_a_rebound_name_is_refused_for_reads_and_writes(self):
        other_port = self.port + 1 if self.port < 65535 else self.port - 1
        for host in (f"evil.example:{self.port}", "evil.example", f"127.0.0.1.evil.example:{self.port}",
                     f"localhost.evil.example:{self.port}", f"127.0.0.1:{other_port}", "127.0.0.1", "localhost",
                     f"192.168.1.10:{self.port}", f"0.0.0.0:{self.port}", f"localhost.:{self.port}",
                     f"127.0.0.1:{self.port}:1", f"user@127.0.0.1:{self.port}"):
            with self.subTest(host=host):
                for path in ("/health", "/studio", "/tasks", "/jobs", "/fs/roots", "/accounts"):
                    self.bad_host("GET", path, host)
                self.assertEqual(self.send("HEAD", "/media/file", host=host)[0], 403)  # no body on HEAD
                self.bad_host("POST", "/tasks", host, TASK)
                self.bad_host("OPTIONS", "/tasks", host)
        self.assertEqual(tasks.list_tasks()["tasks"], [])

    def test_a_rebound_page_with_a_matching_origin_is_still_refused(self):
        host = f"evil.example:{self.port}"
        status, parsed, _ = self.send("POST", "/tasks", TASK, host=host, Origin=f"http://{host}")
        self.assertEqual((status, parsed.get("error")), (403, BAD_HOST))
        self.assertEqual(tasks.list_tasks()["tasks"], [])


class SshForwardedTests(GateBase):
    session_kind = "ssh-forwarded"

    def test_a_forwarded_port_differs_from_the_listening_port(self):
        host = "localhost:9000" if self.port != 9000 else "localhost:9001"
        self.assertEqual(self.not_refused("GET", "/health", host=host)[0], 200)
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, host=host)[0], 201)
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, host=host, Origin=f"http://{host}")[0], 201)
        # Still a loopback name only, and still the same origin only.
        self.assertEqual(self.send("GET", "/health", host="evil.example:9000")[0], 403)
        self.refused("POST", "/tasks", TASK, host=host, Origin=EVIL)
        self.refused("POST", "/tasks", TASK, host=host, Origin=f"http://127.0.0.1:{self.port}")


class AllowListTests(GateBase):
    config = ("allowed_origins: http://localhost:5177, moz-extension://ABC-123\n"
              "allowed_hosts: desk.example:8443\n")

    def test_listed_origins_may_write_and_get_cors(self):
        for origin in ("http://localhost:5177", "moz-extension://abc-123"):
            with self.subTest(origin=origin):
                status, _, headers = self.not_refused("POST", "/tasks", TASK, Origin=origin,
                                                      Sec_Fetch_Site="cross-site")
                self.assertEqual(status, 201)
                self.assertEqual(headers.get("Access-Control-Allow-Origin"), origin)
                self.assertEqual(headers.get("Vary"), "Origin")
                status, _, headers = self.send("OPTIONS", "/tasks", Origin=origin)
                self.assertEqual(status, 204)
                self.assertEqual(headers.get("Access-Control-Allow-Origin"), origin)
                self.assertIn("authorization", headers["Access-Control-Allow-Headers"])
        self.refused("POST", "/tasks", TASK, Origin="http://127.0.0.1:5177")  # not the listed spelling
        self.refused("POST", "/tasks", TASK, Origin=EVIL)
        self.assertNotEqual(self.send("GET", "/health", Origin=EVIL)[2].get("Access-Control-Allow-Origin"), EVIL)

    def test_listed_hosts_are_served(self):
        self.assertEqual(self.not_refused("GET", "/health", host="desk.example:8443")[0], 200)
        self.assertEqual(self.not_refused("POST", "/tasks", TASK, host="Desk.Example:8443",
                                          Origin="http://desk.example:8443")[0], 201)
        self.assertEqual(self.send("GET", "/health", host="desk.example:8444")[0], 403)
        self.assertEqual(self.send("GET", "/health", host="evil.example:8443")[0], 403)


class NetworkBindTests(GateBase):
    """A server configured for 0.0.0.0 keeps the Host check (Cross, 2026-12-11).

    The socket stays on loopback: only ``server_address`` says 0.0.0.0, so no test opens a
    LAN-reachable port."""

    config = "allowed_hosts: 192.168.1.20, Desk.Lan, fe80::1, studio.example:8443\n"

    def setUp(self) -> None:
        super().setUp()
        bound = patch.object(self.server, "server_address", ("0.0.0.0", self.port))
        bound.start()
        self.addCleanup(bound.stop)
        self.server.session_kind = session_kind_for("0.0.0.0")
        configured = patch.object(self.server, "configured_host", "0.0.0.0", create=True)
        configured.start()
        self.addCleanup(configured.stop)

    def test_a_rebinding_host_is_refused(self):
        for host in (f"evil.example:{self.port}", "evil.example", f"127.0.0.1.evil.example:{self.port}",
                     f"192.168.1.21:{self.port}", f"desk.lan.evil.example:{self.port}"):
            with self.subTest(host=host):
                # /health is the one route CA's clients probe by address: an unlisted IP literal
                # is served there (CA's wildcard rule) and refused on every Rogue Play route.
                health = 200 if host == f"192.168.1.21:{self.port}" else 403
                self.assertEqual(self.not_refused("GET", "/health", host=host)[0] if health == 200
                                 else self.send("GET", "/health", host=host)[0], health)
                status, parsed, _ = self.send("POST", "/tasks", TASK, host=host)
                self.assertEqual((status, parsed.get("error")), (403, BAD_HOST))
                self.assertEqual(self.send("GET", "/tasks", host=host)[:2], (403, {"error": BAD_HOST}))
        self.assertEqual(tasks.list_tasks()["tasks"], [])

    def test_health_serves_an_ip_literal_on_a_wildcard_bind_but_never_a_name(self):
        self.assertEqual(self.not_refused("GET", "/health", host=f"203.0.113.9:{self.port}")[0], 200)
        self.assertEqual(self.not_refused("GET", "/health", host=f"[2001:db8::9]:{self.port}")[0], 200)
        self.assertEqual(self.send("GET", "/health", host=f"203.0.113.9:{self.port + 1}")[0], 403)
        self.assertEqual(self.send("GET", "/health", host=f"rebind.example:{self.port}")[0], 403)

    def test_loopback_names_are_always_served(self):
        for name in ("127.0.0.1", "localhost", "[::1]", "LOCALHOST"):
            with self.subTest(name=name):
                self.assertEqual(self.not_refused("GET", "/health", host=f"{name}:{self.port}")[0], 200)

    def test_listed_lan_names_are_served_on_the_listening_port(self):
        for name in ("192.168.1.20", "desk.lan", "DESK.LAN", "[fe80::1]", "[FE80:0:0::1]"):
            with self.subTest(name=name):
                host = f"{name}:{self.port}"
                self.assertEqual(self.not_refused("GET", "/health", host=host)[0], 200)
                self.assertEqual(self.not_refused("POST", "/tasks", TASK, host=host,
                                                  Origin=f"http://{host.lower()}")[0], 201)
        other = self.port + 1 if self.port < 65535 else self.port - 1
        self.assertEqual(self.send("GET", "/health", host=f"192.168.1.20:{other}")[0], 403)
        self.assertEqual(self.send("GET", "/tasks", host="192.168.1.20")[0], 403)  # port 80
        # CA's rule also serves a listed value exactly as listed: /health takes the union.
        self.assertEqual(self.not_refused("GET", "/health", host="192.168.1.20")[0], 200)
        # An entry with a port matches that port exactly (a reverse proxy in front).
        self.assertEqual(self.not_refused("GET", "/health", host="studio.example:8443")[0], 200)
        self.assertEqual(self.send("GET", "/health", host=f"studio.example:{self.port}")[0], 403)

    def test_health_reports_a_network_session(self):
        status, parsed, _ = self.not_refused("GET", "/health", host=f"127.0.0.1:{self.port}")
        self.assertEqual((status, parsed["session"]["kind"]), (200, "network"))

    @unittest.skipUnless(repo_root().joinpath("pipeline", "data", "generation", "models-ledger.csv").exists(),
                         "/overview reads the host repository's model ledger (Rogue Play's)")
    def test_overview_reports_a_network_session(self):
        status, parsed, _ = self.not_refused("GET", "/overview", host=f"127.0.0.1:{self.port}")
        self.assertEqual((status, parsed["session"]["kind"]), (200, "network"))


def _bound(host: str, port: int = 8877, allowed: tuple[str, ...] = (), kind: str = "network"):
    return SimpleNamespace(server_address=(host, port), allowed_hosts=frozenset(allowed),
                           session_kind=kind)


class HostCheckOnEveryBindTests(unittest.TestCase):
    """_host_allowed without a socket: the check holds on loopback, wildcard and LAN binds."""

    def test_wildcard_binds_with_no_list_answer_only_loopback_names(self):
        for bound in ("0.0.0.0", "::"):
            server = _bound(bound)
            with self.subTest(bound=bound):
                for host in ("127.0.0.1:8877", "localhost:8877", "[::1]:8877"):
                    self.assertTrue(_host_allowed(server, host), host)
                for host in ("evil.example:8877", "desk.lan:8877", "192.168.1.20:8877",
                             "localhost:8878", "0.0.0.0:8877", "[::]:8877", "anything", ""):
                    self.assertFalse(_host_allowed(server, host), host)

    def test_a_bind_to_one_lan_address_serves_that_address(self):
        # Job workers are handed that address, and a rebinding page never sends the literal.
        server = _bound("192.168.1.20")
        self.assertTrue(_host_allowed(server, "192.168.1.20:8877"))
        self.assertTrue(_host_allowed(server, "localhost:8877"))
        self.assertFalse(_host_allowed(server, "192.168.1.20:8878"))
        self.assertFalse(_host_allowed(server, "192.168.1.21:8877"))
        self.assertFalse(_host_allowed(server, "evil.example:8877"))
        server = _bound("fe80::1")
        self.assertTrue(_host_allowed(server, "[fe80::1]:8877"))
        self.assertFalse(_host_allowed(server, "[fe80::2]:8877"))
        # A machine name that resolves to another loopback IP still serves its own workers.
        self.assertTrue(_host_allowed(_bound("127.0.1.1"), "127.0.1.1:8877"))
        self.assertFalse(_host_allowed(_bound("127.0.1.1"), "127.0.1.1:8878"))

    def test_ssh_forwarded_keeps_any_port_for_loopback_names_on_a_network_bind(self):
        server = _bound("0.0.0.0")
        server.ssh_forwarded = True
        self.assertTrue(_host_allowed(server, "localhost:9000"))
        self.assertFalse(_host_allowed(server, "evil.example:9000"))
        self.assertFalse(_host_allowed(server, "evil.example:8877"))
        self.assertFalse(_host_allowed(_bound("0.0.0.0"), "localhost:9000"))

    def test_loopback_bind_still_checks_names_and_port(self):
        server = _bound("127.0.0.1", kind="loopback")
        self.assertTrue(_host_allowed(server, "localhost:8877"))
        self.assertFalse(_host_allowed(server, "localhost:8878"))
        self.assertFalse(_host_allowed(server, "desk.lan:8877"))
        self.assertTrue(_host_allowed(_bound("127.0.0.1", allowed=("desk.lan",), kind="loopback"),
                                      "desk.lan:8877"))

    def test_malformed_hosts_are_refused(self):
        server = _bound("0.0.0.0", allowed=("desk.lan",))
        for host in ("desk.lan:8877:1", "[desk.lan]:8877", "[::1", "user@desk.lan:8877",
                     "desk.lan:port", "desk.lan/x:8877", "[gg::1]:8877"):
            self.assertFalse(_host_allowed(server, host), host)


if __name__ == "__main__":
    unittest.main()
