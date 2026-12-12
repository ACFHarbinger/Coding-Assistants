"""The /cast/* routes: statuses, interpreter choice, roles, and what /cast/art will serve.

Most of these need neither PyYAML nor jsonschema: the service is replaced by a stand-in.
The last class runs the real one over the fixture repo.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.dashboard.cast import routes, service
from src.dashboard.lore import portraits
from src.server import routes as table
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account

import test_cast_service as fixture
from rp_host import needs_host

GETS = ("/cast/meta", "/cast/view?category=all&forms=1", "/cast/profile?id=alder%2Fstorm",
        "/cast/health", "/cast/composition")
POSTS = ("/cast/whatif", "/cast/suggest", "/cast/stub", "/cast/html")
LOCK = "game/art/concepts/fixture/one.jpg"


def _temp(case: unittest.TestCase) -> Path:
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    return Path(tmp.name).resolve()


def _patch(case: unittest.TestCase, patcher):
    value = patcher.start()
    case.addCleanup(patcher.stop)
    return value


def _write_manifests(repo: Path, tiers: dict[str, str] | None = None) -> None:
    rows = [{"id": f"row.{n}", "path": portraits._res_path(rel), "tier": tier}
            for n, (rel, tier) in enumerate((tiers or {}).items())]
    for rel, assets in ((portraits.MANIFEST_REL, rows), (portraits.CONCEPTS_MANIFEST_REL, [])):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(json.dumps({"assets": assets}), encoding="utf-8")


class RunTests(unittest.TestCase):
    def run_with(self, stdout: str, code: int = 0, *, sleep: float = 0, timeout: float = 30):
        script = _temp(self) / "service.py"
        script.write_text(f"import sys, time\ntime.sleep({sleep})\nsys.stdout.write({stdout!r})\n"
                          f"sys.exit({code})\n", encoding="utf-8")
        with patch("sys.stderr"):
            return routes.run({"op": "meta"}, command=[sys.executable, str(script)],
                              timeout=timeout)

    def test_the_status_follows_the_envelope_which_is_passed_on_unchanged(self):
        for status, answer in (
                (200, {"ok": True, "contract": 1, "op": "meta", "data": {"label": "18–19"}}),
                (400, service.failure("bad_request", "no")),
                (422, service.failure("invalid_cards", "1 problem(s)", problems=["x: y"])),
                (503, service.failure("missing_dependency", "jsonschema is not installed")),
                (500, service.failure("something_else", "no"))):
            with self.subTest(status=status):
                self.assertEqual(self.run_with(json.dumps(answer, ensure_ascii=False)),
                                 (status, answer))

    def test_an_unknown_character_is_404_with_the_services_own_body(self):
        answer = service.failure("bad_request", "no character with id 'x'")
        self.assertEqual(self.run_with(json.dumps(answer), service.UNKNOWN_CHARACTER_EXIT),
                         (404, answer))

    def test_a_crash_garbage_or_a_hang_is_a_500_envelope(self):
        for status, answer in (self.run_with("", 1), self.run_with("not json"),
                               self.run_with('{"ok": true}', 1),
                               self.run_with("", sleep=5, timeout=0.2)):
            self.assertEqual((status, answer["ok"], answer["contract"]), (500, False, 1))

    def test_an_interpreter_without_the_dependencies_answers_503(self):
        # -S leaves site-packages off the path, as an interpreter without them would.
        status, answer = routes.run({"op": "view"},
                                    command=[sys.executable, "-S", "-m", routes.MODULE])
        self.assertEqual((status, answer["error"]), (503, "missing_dependency"), answer)

    def test_input_the_service_cannot_answer_is_a_bad_request(self):
        # Written as text: the deep one would not survive json.dumps in this process.
        for text in ('{"op": "whatif", "traits": {"\\ud800": 1}}',
                     '{"op": "suggest", "fixed": {"x": "\\udfff"}}',
                     '{"op": "whatif", "traits": ' + "[" * 30000 + "]" * 30000 + "}",
                     '{"op": "whatif", "traits": {"x": ' + "[" * 40 + "]" * 40 + "}}",
                     '{"op": "suggest", "seed": ' + "9" * 5000 + "}"):
            proc = subprocess.run([sys.executable, "-m", routes.MODULE], input=text, cwd=routes.CONTROL,
                                  capture_output=True, encoding="utf-8", timeout=60, check=False)
            self.assertEqual(proc.returncode, 0, (text[:60], proc.stderr[-300:]))
            self.assertEqual(json.loads(proc.stdout)["error"], "bad_request", text[:60])

    def test_the_repo_venv_is_used_when_it_exists(self):
        repo = _temp(self)
        _patch(self, patch.object(routes, "repo_root", return_value=repo))
        self.assertEqual(routes.python_command()[0], sys.executable)
        (repo / ".venv/bin").mkdir(parents=True)
        (repo / ".venv/bin/python").write_text("")
        self.assertEqual(routes.python_command()[0], str(repo / ".venv/bin/python"))


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.repo = _temp(self)
        (self.repo / LOCK).parent.mkdir(parents=True)
        (self.repo / LOCK).write_bytes(b"pixels")
        _write_manifests(self.repo)
        self.locks = [{"path": LOCK}]
        self.card_t2 = False
        _patch(self, patch.object(routes, "repo_root", return_value=self.repo))
        _patch(self, patch.object(routes, "run", side_effect=lambda request: (
            200, {"ok": True, "data": {"locks": [{"t2": self.card_t2, **lock} for lock in self.locks]}})))

    def get(self, **query):
        query = {"id": "one", "index": "0", **query}
        return routes.art({k: [v] for k, v in query.items() if v is not None})

    def refused(self, status=404, **query):
        found, body, ctype = self.get(**query)
        self.assertEqual((found, body["ok"], body["contract"]), (status, False, 1), body)
        self.assertIn("application/json", ctype)

    def test_a_locked_file_is_served(self):
        self.assertEqual(self.get(), (200, b"pixels", "image/jpeg"))

    def test_index_must_name_a_lock(self):
        self.refused(index="1")
        for index in (None, "-1", "one", "1.0"):
            self.refused(400, index=index)
        self.refused(400, id=None)

    def test_only_images_that_resolve_inside_the_concept_folder(self):
        outside = self.repo / "secret.jpg"
        outside.write_bytes(b"secret")
        link = (self.repo / LOCK).with_name("link.jpg")
        link.symlink_to(outside)
        (self.repo / LOCK).with_name("notes.txt").write_text("x")
        for path in ("game/art/concepts/../../../secret.jpg", "secret.jpg", str(outside),
                     "game/art/concepts/fixture/link.jpg", "game/art/concepts/fixture/gone.jpg",
                     "game/art/concepts/fixture/notes.txt"):
            with self.subTest(path=path):
                self.locks = [{"path": path}]
                self.refused()

    def test_t2_is_never_served(self):
        _write_manifests(self.repo, {LOCK: "T2"})
        self.refused()
        self.refused(safe="1")
        # reached through a link that is not registered itself
        (self.repo / LOCK).with_name("alias.jpg").symlink_to(self.repo / LOCK)
        self.locks = [{"path": "game/art/concepts/fixture/alias.jpg"}]
        self.refused()
        # registered under a link's name, locked under the file's own
        alias = "game/art/concepts/fixture/alias.jpg"
        _write_manifests(self.repo, {alias: "T2"})
        self.locks = [{"path": LOCK}]
        self.refused()
        self.refused(safe="1")
        _write_manifests(self.repo)
        self.card_t2 = True
        self.refused()
        self.refused(safe="1")

    def test_safe_masks_everything_not_registered_as_t0(self):
        mask = (200, portraits.mask_png(), "image/png")
        self.assertEqual(self.get(safe="1"), mask)  # untracked: no tier is guessed
        _write_manifests(self.repo, {LOCK: "T1"})
        self.assertEqual(self.get(safe="1"), mask)
        self.assertEqual(self.get(), (200, b"pixels", "image/jpeg"))
        _write_manifests(self.repo, {LOCK: "T0"})
        self.assertEqual(self.get(safe="1"), (200, b"pixels", "image/jpeg"))

    def test_unreadable_tiers_serve_nothing(self):
        (self.repo / portraits.MANIFEST_REL).unlink()
        self.refused(500)


def _call(base: str, path: str, token: str = "", body: bytes | None = None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    request = urllib.request.Request(base + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, response.headers["Content-Type"], response.read()
    except urllib.error.HTTPError as err:
        with err:  # an unclosed HTTPError is only closed by the garbage collector, at a random later test
            return err.code, err.headers["Content-Type"], err.read()


def _server(case: unittest.TestCase) -> str:
    folders = {"ROGUE_PLAY_DATA": str(_temp(case)), "ROGUE_PLAY_HOT": str(_temp(case))}
    _patch(case, patch.dict(os.environ, folders))
    server = serve(port=0)
    case.addCleanup(server.server_close)
    case.addCleanup(server.shutdown)
    return f"http://127.0.0.1:{server.server_address[1]}"


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.base = _server(self)
        self.asked: list[dict] = []

        def run(request):
            self.asked.append(request)
            return 200, {"ok": True, "contract": 1, "op": request["op"], "data": {}}

        _patch(self, patch.object(routes, "run", side_effect=run))

    def test_every_route_passes_its_own_parameters_to_its_op(self):
        for path in GETS:
            self.assertEqual(_call(self.base, path)[0], 200, path)
        body = {"op": "html", "traits": {}, "fixed": {}, "count": 2, "seed": 3, "category": "all",
                "forms": 0, "extra": 1}
        for path in POSTS:
            self.assertEqual(_call(self.base, path, body=json.dumps(body).encode())[0], 200, path)
        self.assertEqual(self.asked, [
            {"op": "meta"}, {"op": "view", "category": "all", "forms": True},
            {"op": "profile", "id": "alder/storm"}, {"op": "health"}, {"op": "composition"},
            {"op": "whatif", "traits": {}, "category": "all", "forms": False},
            {"op": "suggest", "fixed": {}, "count": 2, "seed": 3, "category": "all",
             "forms": False},
            {"op": "stub", "traits": {}, "category": "all"}, {"op": "html"}])

    def test_bad_parameters_and_unknown_routes_get_the_envelope(self):
        for status, path, body in ((400, "/cast/view?forms=2", None), (400, "/cast/profile", None),
                                   (400, "/cast/suggest", b'{"forms": "yes"}'),
                                   (404, "/cast/nothing", None), (404, "/cast/whatif", None),
                                   (404, "/cast/meta", b"{}"), (404, "/cast/", None),
                                   (404, "/cast/", b"{}")):
            found, _, raw = _call(self.base, path, body=body)
            answer = json.loads(raw)
            self.assertEqual((found, answer["ok"], answer["contract"]), (status, False, 1), path)
        self.assertEqual(self.asked, [])

    def test_a_body_python_cannot_parse_is_400_not_500(self):
        for body in (b"{", b'{"seed": ' + b"9" * 5000 + b"}"):
            self.assertEqual(_call(self.base, "/cast/suggest", body=body)[0], 400, body[:20])
        self.assertEqual(self.asked, [])

    @needs_host()
    def test_roles_are_those_of_the_atlas_lore_routes(self):
        """Any account may call them; once accounts exist, a token is needed."""
        for path in GETS:
            self.assertFalse(table.overseer_route("GET", path.partition("?")[0]), path)
        for path in POSTS:
            self.assertFalse(table.overseer_route("POST", path), path)
        overseer = bootstrap_overseer("owner")
        partner = save_account("helper", "partner")["token"]
        for path, body in [(p, None) for p in GETS] + [(p, b"{}") for p in POSTS]:
            self.assertEqual(_call(self.base, path, body=body)[0], 401, path)
            self.assertEqual(_call(self.base, path, partner, body)[0], 200, path)
            self.assertEqual(_call(self.base, path, overseer, body)[0], 200, path)
        for path, status in (("/lore/decisions", 401), ("/cast/art?id=x&index=0", 401)):
            self.assertEqual(_call(self.base, path)[0], status, path)
        self.assertEqual(_call(self.base, "/lore/decisions", partner)[0], 200)


@fixture.needs_jsonschema
class LiveRouteTests(fixture.FixtureRepo):
    """A real server and the real service subprocess over the fixture repo."""

    def setUp(self):
        super().setUp()
        _write_manifests(self.repo)
        _patch(self, patch.object(routes, "repo_root", return_value=self.repo))
        self.base = _server(self)

    def json(self, status: int, path: str, body: dict | None = None) -> dict:
        found, _, raw = _call(self.base, path,
                              body=None if body is None else json.dumps(body).encode())
        self.assertEqual(found, status, (path, raw[:400]))
        return json.loads(raw)

    def test_every_route_answers(self):
        for path in GETS:
            self.assertTrue(self.json(200, path)["ok"], path)
        for path, body in (("/cast/whatif", {"traits": {"stats.build": "slim"}}),
                           ("/cast/suggest", {"fixed": {}, "count": 1, "seed": 1}),
                           ("/cast/stub", {"traits": {}, "category": "playable"}),
                           ("/cast/html", {})):
            self.assertTrue(self.json(200, path, body)["ok"], path)
        self.assertTrue((self.repo / service.HTML_REL).is_file())
        self.assertEqual(_call(self.base, "/cast/art?id=alder&index=0"),
                         (200, "image/png", b"pixels"))

    def lock_for(self, name: str, form: str | None = None, tier: str | None = None) -> None:
        """Give alder a second lock on a made-up file; tier is the card's art.tier."""
        path = f"game/art/concepts/fixture/{name}.png"
        (self.repo / path).write_bytes(name.encode())
        self.edit_alder("  locks:\n", (f"  tier: {tier}\n" if tier else "") +
                        f"  locks:\n    - {{path: {path}" + (f", form: {form}" if form else "") + "}\n")

    def art(self, query: str) -> tuple[int, bytes]:
        found, _, raw = _call(self.base, "/cast/art?" + query)
        return found, raw

    def test_a_lock_for_a_t2_form_is_never_served(self):
        self.lock_for("stormy", form="storm", tier="T1")
        self.assertEqual(self.art("id=alder&index=0"), (200, b"stormy"))
        self.edit_alder("    kind: state\n", "    kind: state\n    tier: T2\n")
        for cid in ("alder", "alder%2Fstorm"):
            for safe in ("", "&safe=1"):
                self.json(404, f"/cast/art?id={cid}&index=0{safe}")
            # the base look beside it is not T2
            self.assertEqual(self.art(f"id={cid}&index=1"), (200, b"pixels"))

    def test_a_t2_file_stays_t2_under_every_lock_that_names_it(self):
        self.edit_alder("    kind: state\n", "    kind: state\n    tier: T2\n")
        self.lock_for("shared", form="storm")
        self.lock_for("shared")  # the same file again, as a base lock
        birch = self.cards / "birch.md"
        head, mark, tail = birch.read_text().rpartition("\n---\n")
        birch.write_text(head + "\nart:\n  locks:\n    - {path: game/art/concepts/fixture/shared.png}" + mark + tail)
        for query in ("id=alder&index=0", "id=alder&index=1", "id=birch&index=0"):
            self.assertEqual(self.art(query)[0], 404, query)

    def test_a_t2_card_serves_no_lock(self):
        self.lock_for("any", tier="T2")
        for index in (0, 1):
            self.json(404, f"/cast/art?id=alder&index={index}")

    def test_a_malformed_card_is_422_on_every_reading_route(self):
        original = (self.cards / "alder.md").read_text()
        for name in ("unclosed quote", "forms is text"):
            (self.cards / "alder.md").write_text(original)
            self.edit_alder(*fixture.MALFORMED[name])
            for path in ("/cast/meta", "/cast/view", "/cast/health", "/cast/art?id=alder&index=0"):
                with self.subTest(name=name, path=path):
                    answer = self.json(422, path)
                    self.assertTrue(any(p.startswith("alder.md: ") for p in answer["problems"]), answer)

    def test_yaml_types_under_an_extension_key_reach_the_profile_as_text(self):
        self.edit_alder("voice: []", "voice: []\nx-updated: 2026-01-02\n"
                        "x-history:\n  2026-01-02: first draft\n  ? !!binary aGk=\n  : !!set {b, a}\n  7: seven")
        for cid in ("alder", "alder%2Fstorm"):
            card = self.json(200, f"/cast/profile?id={cid}")["data"]["card"]
            self.assertEqual(card["x-updated"], "2026-01-02")
            self.assertEqual(card["x-history"], {"2026-01-02": "first draft", "b'hi'": ["a", "b"], "7": "seven"})

    def test_a_card_json_cannot_carry_is_422_not_a_failed_service(self):
        original = (self.cards / "alder.md").read_text()
        for name in ("value holds itself", "half a surrogate pair", "not a number"):
            (self.cards / "alder.md").write_text(original)
            self.edit_alder(*fixture.MALFORMED[name])
            for path, body in (("/cast/profile?id=alder", None), ("/cast/view?forms=1", None),
                               ("/cast/html", b"{}")):
                with self.subTest(name=name, path=path):
                    status, _, raw = _call(self.base, path, body=body)
                    self.assertEqual(status, 422, raw)
                    self.assertTrue(any(p.startswith("alder.md: ") for p in json.loads(raw)["problems"]), raw)

    def test_unanswerable_input_is_400_over_http(self):
        for path, body in (("/cast/whatif", b'{"traits": {"\\ud800": 1}}'),
                           ("/cast/suggest", b'{"fixed": {"\\ud800": 1}}'),
                           ("/cast/whatif", b'{"traits": ' + b"[" * 30000 + b"]" * 30000 + b"}"),
                           ("/cast/suggest", b'{"seed": ' + b"9" * 5000 + b"}")):
            self.assertEqual(_call(self.base, path, body=body)[0], 400, (path, body[:30]))

    def test_failures(self):
        self.assertEqual(self.json(404, "/cast/profile?id=nobody")["error"], "bad_request")
        self.json(404, "/cast/art?id=nobody&index=0")
        self.json(404, "/cast/art?id=alder&index=1")
        self.json(400, "/cast/view?category=ghost")
        (self.cards / "flint.md").write_bytes((fixture.FIXTURES / "invalid/flint.md").read_bytes())
        for path in ("/cast/view", "/cast/art?id=alder&index=0"):
            self.assertTrue(self.json(422, path)["problems"], path)


if __name__ == "__main__":
    unittest.main()
