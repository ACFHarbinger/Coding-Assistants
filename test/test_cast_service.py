"""Tests for health, composition, design and the JSON service, over a temporary repo of fixture cards."""
import hashlib
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.cast import design, service
from src.dashboard.cast.build import load_config
from src.dashboard.cast.parser import load_cast, select
from src.dashboard.cast.schema import load_schema
from src.dashboard.cast.validate_cards import check as validate

HERE = Path(__file__).resolve().parent
SCHEMA = HERE.parents[1] / "docs/design/characters/_card.schema.json"
FIXTURES = HERE / "fixtures/cast"
ART = "game/art/concepts/fixture/alder.png"
needs_jsonschema = unittest.skipUnless(
    importlib.util.find_spec("jsonschema"),
    "jsonschema is not installed here; `just validation::character-stats-test` runs this")
# name -> (text in alder.md, its replacement): typos and wrong types an author can make
MALFORMED = {
    "unclosed quote": ('role: "fixture role"', 'role: "fixture role'),
    "tab indent": ('  build: "slim"', '\tbuild: "slim"'),
    "impossible date": ("voice: []", "voice: []\nx-date: 2026-13-45"),
    "id is a list": ("id: alder", "id: [alder]"),
    "forms is text": ("forms:\n  - id: storm", "forms: nope\nx-forms:\n  - id: storm"),
    "form is text": ("forms:\n  - id: storm", "forms:\n  - nope\n  - id: storm"),
    "form id is a list": ("  - id: storm", "  - id: [storm]"),
    "art is text": ("art:\n  status", "art: nope\nx-art:\n  status"),
    "locks is text": ("  locks:\n", "  locks: nope\n  x-locks:\n"),
    "lock is text": ("  locks:\n", "  locks:\n    - nope\n"),
    "romance is text": ("romance:\n", "romance: nope\nx-romance:\n"),
    "pair is text": ("pairs: [{", "pairs: [nope, {"),
    "pair target is a list": ("with: birch", "with: [birch]"),
    "key is not text": ("voice: []", "voice: []\non: 1"),
    "date where text belongs": ('role: "fixture role"', "role: 2026-01-02"),
    # YAML that JSON cannot carry; x- keys let it past the schema
    "value holds itself": ("voice: []", "voice: []\nx-loop: &a [*a]"),
    "aliases expand without end": ("voice: []", "voice: []\nx-a: &a [1, 1, 1, 1, 1, 1, 1, 1, 1]\n" + "\n".join(
        f"x-{c}: &{c} [{', '.join(['*' + p] * 9)}]" for p, c in zip("abcdefg", "bcdefgh"))),
    "half a surrogate pair": ("voice: []", 'voice: []\nx-s: "\\ud800"'),
    "surrogate in a checked field": ("category: ", 'category: "\\ud800" #'),
    "not a number": ("stats:\n", "stats:\n  head_heights: .nan\n"),
    "number too long to print": ("voice: []", "voice: []\nx-n: 0x" + "f" * 5000),
}


@needs_jsonschema
class FixtureRepo(unittest.TestCase):
    """A repo with the fixture cards, their briefs, one locked image and two wings."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.cards = self.repo / "docs/design/characters"
        shutil.copytree(FIXTURES / "valid", self.cards)
        shutil.copy(SCHEMA, self.cards / "_card.schema.json")
        for name in ("fixture_a_brief.md", "fixture_b_brief.md"):
            (self.cards / name).write_text("brief\n")
        image = self.repo / ART
        image.parent.mkdir(parents=True)
        image.write_bytes(b"pixels")
        alder = self.cards / "alder.md"
        digest = hashlib.sha256(b"pixels").hexdigest()
        alder.write_text(alder.read_text().replace(
            "\n---\n\n# Fixture Alder",
            f'\nart:\n  status: in-progress\n  concept_dir: game/art/concepts/fixture\n'
            f'  expressions: [neutral]\n  locks:\n    - {{path: {ART}, sha256: "{digest}"}}\n---\n\n# Fixture Alder'))
        self.set_wings({"command": ["alder"], "armoury": ["dune", "stranger"]})

    def set_wings(self, residents):
        path = self.repo / "game/data/hub/annex_wings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"wings": [{"id": w, "name": w.title(),
                                               "levels": [{"level": 1, "residents_added": who}]}
                                              for w, who in residents.items()]}))

    def ask(self, op, **extra):
        return service.handle({"op": op, **extra}, self.repo)

    def data(self, op, **extra):
        answer = self.ask(op, **extra)
        self.assertTrue(answer["ok"], answer)
        return answer["data"]

    def edit_alder(self, old, new):
        card = self.cards / "alder.md"
        text = card.read_text()
        self.assertIn(old, text)
        card.write_text(text.replace(old, new, 1))

    def codes(self):
        return {(i["id"], i["code"]) for i in self.data("health")["issues"]}


class HealthTests(FixtureRepo):
    def test_a_sound_repo_has_no_issues(self):
        health = self.data("health")
        self.assertEqual(health["issues"], [])
        self.assertEqual((health["locks"], health["locks_ok"]), (1, 1))
        alder = next(a for a in health["art"] if a["id"] == "alder")
        self.assertNotIn("neutral", alder["expressions_missing"])
        self.assertIn("teasing", alder["expressions_missing"])

    def test_changed_then_missing_locked_art_is_an_error(self):
        (self.repo / ART).write_bytes(b"repainted")
        self.assertIn(("alder", "lock_changed"), self.codes())
        (self.repo / ART).unlink()
        self.assertIn(("alder", "lock_missing"), self.codes())
        self.assertEqual(self.data("health")["errors"], 1)

    def test_a_lock_may_not_leave_the_concept_folder(self):
        alder = self.cards / "alder.md"
        alder.write_text(alder.read_text().replace(ART, "game/art/concepts/../../../secret.png"))
        self.assertIn(("alder", "lock_outside"), self.codes())

    def test_moved_brief_and_disagreeing_wing_are_warnings(self):
        (self.cards / "fixture_a_brief.md").unlink()
        self.set_wings({"command": [], "armoury": ["alder"]})
        codes = self.codes()
        self.assertIn(("alder", "brief_missing"), codes)
        self.assertIn(("alder", "wing_disagrees"), codes)


class CompositionTests(FixtureRepo):
    def test_squads_list_what_nobody_covers_and_wings_list_residents_without_cards(self):
        data = self.data("composition")
        squad = data["squads"][0]
        role = next(f for f in squad["fields"] if f["path"] == "abilities.combat_role")
        self.assertIn("alder", role["held"]["striker"])
        self.assertNotIn("striker", role["missing"])
        self.assertNotIn("non-combat", role["missing"])
        armoury = next(w for w in data["wings"] if w["id"] == "armoury")
        self.assertEqual(armoury["residents_without_card"], ["stranger"])


class DesignTests(FixtureRepo):
    def cast(self):
        cfg = load_config()
        schema = load_schema(self.cards / "_card.schema.json", cfg["ignore_fields"])
        records = select(load_cast(self.cards, self.cards / "_card.schema.json"))
        return design.Cast(records, schema, cfg)

    def test_a_copy_of_a_character_is_its_nearest_neighbour(self):
        cast = self.cast()
        alder = next(r for r in cast.records if r.id == "alder")
        traits = {f.path: alder.value(f.path) for f in cast.schema.fields
                  if f.path.startswith("stats.") and f.kind != "tags" and alder.value(f.path) is not None}
        found = self.data("whatif", traits=traits)["neighbours"][0]
        self.assertEqual((found["id"], found["score"] > 0.8), ("alder", True))

    def test_suggestions_keep_what_is_fixed_and_are_repeatable(self):
        fixed = {"stats.hair_colour": "silver"}
        first = self.data("suggest", fixed=fixed, count=3, seed=4)["suggestions"]
        self.assertEqual(first, self.data("suggest", fixed=fixed, count=3, seed=4)["suggestions"])
        self.assertEqual(len(first), 3)
        for sheet in first:
            self.assertEqual(sheet["traits"]["stats.hair_colour"], "silver")

    def test_suggested_apparent_ages_start_at_the_configured_floor(self):
        cast = self.cast()
        allowed = list(cast.schema.values("apparent_age"))
        floor = allowed.index(cast.cfg["suggest"]["min_apparent_age"])
        for seed in range(5):
            for sheet in design.suggest(cast, count=4, seed=seed):
                self.assertGreaterEqual(allowed.index(sheet["traits"]["apparent_age"]), floor)

    def test_age_bands_below_the_floor_are_not_proposed(self):
        view = self.data("view")["view"]
        self.assertIn("18–19", view["age"]["empty_bands"])
        self.assertNotIn("18–19", view["design_next"]["empty_age_bands"])

    def test_the_stub_of_a_suggestion_is_a_valid_card(self):
        schema = self.cards / "_card.schema.json"
        for category in ("playable", "staff"):
            traits = self.data("suggest", seed=2, count=1)["suggestions"][0]["traits"]
            markdown = self.data("stub", traits=traits, category=category)["markdown"]
            target = self.repo / "drafts" / f"{category}.md"
            target.parent.mkdir(exist_ok=True)
            target.write_text(markdown)
            self.assertEqual(validate(str(schema), [str(target)])[1], [])


class ServiceTests(FixtureRepo):
    def test_every_answer_is_json_and_versioned(self):
        for op in ("meta", "view", "health", "composition"):
            answer = self.ask(op)
            self.assertEqual((answer["ok"], answer["contract"]), (True, 1), op)
            json.dumps(answer)

    def test_a_profile_has_neighbours_art_and_forms(self):
        profile = self.data("profile", id="alder")
        self.assertEqual(profile["art"]["locks"][0]["state"], "ok")
        self.assertEqual([f["id"] for f in profile["forms"]], ["alder/storm"])
        self.assertTrue(profile["neighbours"])
        self.assertTrue(self.data("profile", id="alder/storm")["neighbours"])

    def test_bad_requests_say_what_is_wrong(self):
        for request in ({"op": "nope"}, {"op": "profile", "id": "nobody"}, {"op": "view", "category": "ghost"},
                        {"op": "whatif", "traits": {"stats.build": "enormous"}},
                        {"op": "whatif", "traits": {"personality.traits": ["x"]}},
                        {"op": "suggest", "count": "many"}, {"op": "stub", "category": "ghost"}):
            answer = service.handle(request, self.repo)
            self.assertEqual((answer["ok"], answer["error"]), (False, "bad_request"), request)

    def test_an_invalid_card_is_reported_not_computed(self):
        shutil.copy(FIXTURES / "invalid/flint.md", self.cards / "flint.md")
        answer = self.ask("view")
        self.assertEqual((answer["ok"], answer["error"]), (False, "invalid_cards"))
        self.assertTrue(answer["problems"])

    def test_a_malformed_card_is_invalid_cards_naming_the_file(self):
        original = (self.cards / "alder.md").read_text()
        for name, (old, new) in MALFORMED.items():
            with self.subTest(name):
                (self.cards / "alder.md").write_text(original)
                self.edit_alder(old, new)
                answer = self.ask("view")
                self.assertEqual(answer.get("error"), "invalid_cards", answer)
                self.assertTrue(any(p.startswith("alder.md: ") for p in answer["problems"]),
                                answer["problems"])
                json.dumps(answer, ensure_ascii=False, allow_nan=False).encode("utf-8")

    def test_a_card_whose_file_name_is_not_utf8_is_invalid_cards(self):
        (self.cards / "ember.md").rename(self.cards / os.fsdecode(b"emb\xffr.md"))
        answer = self.ask("view")
        self.assertEqual(answer.get("error"), "invalid_cards", answer)
        self.assertTrue(any(p.startswith("emb\\udcffr.md: ") for p in answer["problems"]), answer["problems"])
        json.dumps(answer, ensure_ascii=False).encode("utf-8")

    def test_a_yaml_error_gives_the_line_in_the_card(self):
        self.edit_alder('role: "fixture role"', 'role: ]')
        line = (self.cards / "alder.md").read_text().splitlines().index("role: ]") + 1
        self.assertIn(f"alder.md: cannot be loaded: line {line}, column 7", self.ask("meta")["problems"][0])

    def test_a_failed_html_write_leaves_the_old_file_whole(self):
        path = Path(self.data("html")["path"])
        before = path.read_bytes()

        def half(target, text, **_):
            target.write_bytes(text[:100].encode())
            raise OSError("disk full")

        with patch.object(Path, "write_text", half), self.assertRaises(OSError):
            self.ask("html")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual([p.name for p in path.parent.iterdir()], [path.name])

    def test_html_is_written_under_temp(self):
        path = Path(self.data("html")["path"])
        self.assertTrue(path.is_relative_to(self.repo / "temp"))
        self.assertIn("<html", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
