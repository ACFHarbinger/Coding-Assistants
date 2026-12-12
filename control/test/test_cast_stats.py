"""Tests for the character statistics suite. Fixture characters are made up.

Run every one with `just validation::character-stats-test`. Where jsonschema is not installed
(the `just ci control` venv) the tests that validate cards are skipped.
"""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from src.dashboard.cast import compute, explore, relations, report, summary
from src.dashboard.cast.__main__ import main
from src.dashboard.cast.build import build, load_config
from src.dashboard.cast.parser import TBD, InvalidCards, Record, load_cast, select
from src.dashboard.cast.schema import load_schema
from rp_host import HOST as REPO, needs_host  # the card schema is the host's

HERE = Path(__file__).resolve().parent

SCHEMA = REPO / "docs/design/characters/_card.schema.json"
VALID = HERE / "fixtures/cast/valid"
INVALID = HERE / "fixtures/cast/invalid"
needs_jsonschema = unittest.skipUnless(
    importlib.util.find_spec("jsonschema"),
    "jsonschema is not installed here; `just validation::character-stats-test` runs this")


def raw_enum(path):
    """Read an enum straight from the schema file, so no test repeats a value list."""
    root = json.loads(SCHEMA.read_text(encoding="utf-8"))
    node = root["$defs"]["stats"]["properties"][path]
    while "$ref" in node:
        node = root["$defs"][node["$ref"].split("/")[-1]]
    return [v for v in node["enum"] if v is not None]


class SchemaTests(unittest.TestCase):
    @needs_host("docs/design/characters/_card.schema.json")
    def test_fields_and_values_come_from_the_schema(self):
        info = load_schema(SCHEMA)
        self.assertEqual(list(info.values("stats.hair_colour")), raw_enum("hair_colour"))
        self.assertEqual(info.get("stats.features").kind, "multi")
        self.assertEqual(info.get("personality.traits").kind, "tags")
        self.assertIsNotNone(info.get("category"))
        self.assertEqual((info.age_min, info.age_max), (18, 60))

    @needs_host("docs/design/characters/_card.schema.json")
    def test_an_age_bound_set_only_for_some_cards_is_still_read(self):
        root = json.loads(SCHEMA.read_text(encoding="utf-8"))
        root["properties"]["age"] = {"type": ["integer", "null"]}
        root["allOf"] = [{"if": {}, "then": {"properties": {"age": {"minimum": 21, "maximum": 40}}}},
                         {"if": {}, "then": {"properties": {"age": {"maximum": 72}}},
                          "else": {"properties": {"age": {"minimum": 19}}}},
                         {"if": {}, "then": {"required": ["squad"]}}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schema.json"
            path.write_text(json.dumps(root), encoding="utf-8")
            info = load_schema(path)
            self.assertEqual((info.age_min, info.age_max), (19, 72))
            root["properties"]["age"].update(minimum=0, maximum=50)
            path.write_text(json.dumps(root), encoding="utf-8")
            info = load_schema(path)
            self.assertEqual((info.age_min, info.age_max), (0, 50))
            root["properties"]["age"], root["allOf"] = {"type": ["integer", "null"]}, []
            path.write_text(json.dumps(root), encoding="utf-8")
            info = load_schema(path)
            self.assertEqual((info.age_min, info.age_max), (None, None))

    @needs_host("docs/design/characters/_card.schema.json")
    def test_ignored_fields_are_dropped(self):
        self.assertIsNone(load_schema(SCHEMA, ["open"]).get("open"))

    @needs_jsonschema
    @needs_host("docs/design/characters/_card.schema.json")
    def test_a_new_enum_value_is_picked_up_without_code_changes(self):
        root = json.loads(SCHEMA.read_text(encoding="utf-8"))
        root["$defs"]["hairColour"]["enum"].insert(0, "fixture-shade")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schema.json"
            path.write_text(json.dumps(root), encoding="utf-8")
            result = build(VALID, path)
        self.assertIn("fixture-shade", result["views"]["all/base"]["coverage"]["stats.hair_colour"]["gaps"])


@needs_jsonschema
@needs_host("docs/design/characters/_card.schema.json")
class ParserTests(unittest.TestCase):
    def setUp(self):
        self.records = load_cast(VALID, SCHEMA)

    def test_one_record_per_card_plus_forms(self):
        self.assertEqual([r.id for r in select(self.records)], ["alder", "birch", "cedar", "dune", "ember"])
        self.assertEqual([r.id for r in self.records if r.is_form], ["alder/storm", "ember/second"])

    def test_form_is_an_overlay_on_the_base(self):
        form = next(r for r in self.records if r.id == "alder/storm")
        self.assertEqual(form.value("stats.eye_colour"), "red")
        self.assertEqual(form.value("stats.hair_colour"), "black")
        self.assertEqual(next(r for r in self.records if r.id == "alder").value("stats.eye_colour"), "brown")

    def test_null_and_absent_are_different_states(self):
        cedar = next(r for r in self.records if r.id == "cedar")
        self.assertEqual(cedar.state("stats.hair_colour"), ("tbd", None))
        self.assertEqual(cedar.state("abilities.element"), ("unset", None))

    def test_invalid_cards_are_refused_with_the_reasons(self):
        with self.assertRaises(InvalidCards) as ctx:
            load_cast(INVALID, SCHEMA)
        self.assertTrue(any("personality" in p for p in ctx.exception.problems))
        self.assertTrue(any("age" in p for p in ctx.exception.problems))


@needs_jsonschema
@needs_host("docs/design/characters/_card.schema.json")
class ComputeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = build(VALID, SCHEMA)
        cls.view = cls.result["views"]["all/base"]

    def test_views_cover_every_category_and_forms_setting(self):
        self.assertEqual(set(self.result["views"]), {f"{c}/{f}" for c in ("all", "playable", "staff", "boss") for f in ("base", "forms")})
        self.assertEqual(self.result["views"]["all/forms"]["n"], 7)
        self.assertEqual(self.result["views"]["staff/base"]["n"], 2)

    def test_counts_keep_tbd_as_a_bucket_and_split_by_category(self):
        hair = self.view["counts"]["stats.hair_colour"]
        black = next(v for v in hair["values"] if v["value"] == "black")
        self.assertEqual((black["count"], black["by_category"]), (2, {"playable": 2}))
        self.assertEqual((hair["tbd"]["value"], hair["tbd"]["count"], hair["tbd"]["ids"]), (TBD, 1, ["cedar"]))
        self.assertEqual(hair["decided"], 4)
        self.assertEqual(sum(v["count"] for v in hair["values"]) + hair["tbd"]["count"], 5)

    def test_forms_change_the_counts_only_when_included(self):
        eyes = self.result["views"]["all/forms"]["counts"]["stats.eye_colour"]
        self.assertEqual(next(v for v in eyes["values"] if v["value"] == "red")["count"], 1)
        self.assertEqual(next(v for v in self.view["counts"]["stats.eye_colour"]["values"] if v["value"] == "red")["count"], 0)

    def test_age_bands_stats_and_apparent_age(self):
        age = self.view["age"]
        self.assertEqual(age["bands"][0]["label"], "18–19")
        self.assertEqual(age["bands"][-1]["hi"], 60)
        self.assertEqual(age["estimated_ids"], ["cedar"])
        self.assertEqual(next(b for b in age["bands"] if b["lo"] == 45)["count"], 2)  # 45, and "40s" read as 45
        self.assertEqual(age["by_category"]["playable"], {"n": 2, "mean": 27.5, "median": 27.5, "min": 24, "max": 31})
        self.assertIn("35–39", age["empty_bands"])

    def test_gaps_and_crowding(self):
        cov = self.view["coverage"]["stats.hair_colour"]
        self.assertNotIn("black", cov["gaps"])
        self.assertIn(raw_enum("hair_colour")[-1], cov["gaps"])
        self.assertEqual([c["value"] for c in cov["crowded"]], ["black"])
        self.assertNotIn("status", self.view["coverage"])

    def test_gap_ignore_values_are_not_gaps(self):
        ignore = set(load_config()["coverage"]["gap_ignore_values"])
        for cov in self.view["coverage"].values():
            self.assertFalse(ignore & set(cov["gaps"]))

    def test_entropy(self):
        self.assertEqual(compute.entropy([5, 0, 0], 3), 0)
        self.assertEqual(compute.entropy([2, 2, 2], 3), 1.0)
        self.assertIsNone(compute.entropy([0, 0], 2))
        scores = [d["score"] for d in self.view["diversity"] if d["score"] is not None]
        self.assertEqual(scores, sorted(scores))

    def test_lookalikes_flag_the_twins_who_share_a_place(self):
        look = self.view["lookalikes"]
        top = look["closest"][0]
        self.assertEqual((top["a"], top["b"]), ("alder", "birch"))
        self.assertGreater(top["score"], 0.8)
        self.assertTrue(top["flagged"])
        self.assertEqual(top["contexts"], ["same wing", "same location", "same squad", "paired"])
        self.assertEqual(look["flagged"], [top])
        i, j = look["ids"].index("alder"), look["ids"].index("cedar")
        self.assertIsNone(look["matrix"][i][j])  # too many TBD fields to score
        self.assertGreater(look["skipped"], 0)

    def test_forms_of_one_character_are_not_compared_with_each_other(self):
        pairs = self.result["views"]["all/forms"]["lookalikes"]["pairs"]
        self.assertFalse(any({p["a"], p["b"]} == {"alder", "alder/storm"} for p in pairs))

    def test_palette_clash_by_place(self):
        clashes = self.view["palettes"]["clashes"]
        self.assertEqual(len(clashes), 1)
        self.assertEqual((clashes[0]["a"], clashes[0]["b"], clashes[0]["shared_named"]), ("alder", "birch", ["jet black"]))
        self.assertEqual(sorted(clashes[0]["where"]), ["location: North Hall", "wing: command"])

    def test_romance_graph(self):
        rom = self.view["romance"]
        self.assertEqual([(e["a"], e["b"], e["gate"], e["mirrored"]) for e in rom["edges"]], [("alder", "birch", "First Light", True)])
        self.assertEqual(rom["unpaired"], ["cedar", "dune", "ember"])

    def test_one_sided_pairs_are_reported(self):
        def rec(cid, pairs):
            return Record(cid, cid, cid, cid, "npc", {"romance": {"pairs": pairs}}, cid + ".md")
        rom = relations.romance([rec("a", [{"with": "b", "gate": "G"}, {"with": "ghost", "gate": None}]), rec("b", [])])
        self.assertEqual(rom["one_sided"], [{"from": "a", "to": "b", "gate": "G"}])
        self.assertEqual(rom["missing_targets"], [{"from": "a", "to": "ghost", "gate": None}])

    def test_tbd_report_ranks_what_blocks_most(self):
        tbd = self.view["tbd"]
        self.assertEqual(tbd["characters"][0]["id"], "cedar")
        self.assertIn("stats.hair_colour", tbd["characters"][0]["null"])
        self.assertNotIn("alias", tbd["characters"][0]["null"])
        scores = [f["score"] for f in tbd["fields"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(tbd["total"], sum(c["count"] for c in tbd["characters"]))

    def test_open_entries_count_as_undecided(self):
        schema = load_schema(SCHEMA)
        rec = Record("x", "x", "x", "x", "npc", {"age": 30, "open": ["stats.build"], "stats": {"build": "slim"}}, "x.md")
        out = compute.tbd_report([rec], schema, {}, {})
        self.assertEqual(out["characters"][0]["open_with_value"], ["stats.build"])

    def test_design_next_suggests_unused_values_and_never_crowded_ones(self):
        cfg = load_config()
        cfg["design_next"]["top"] = 99
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            path.write_text(json.dumps(cfg), encoding="utf-8")  # JSON is valid YAML
            nxt = build(VALID, SCHEMA, path)["views"]["all/base"]["design_next"]
        gains = [t["gain"] for t in nxt["take"]]
        self.assertEqual(gains, sorted(gains, reverse=True))
        hair = next(t for t in nxt["take"] if t["path"] == "stats.hair_colour")
        self.assertTrue(hair["unused"])
        self.assertNotIn("black", hair["values"])
        self.assertIn({"path": "stats.hair_colour", "value": "black", "count": 2, "share": 0.5, "why": "share"}, nxt["avoid"])
        self.assertIn("35–39", nxt["empty_age_bands"])

    def test_cast_map_clusters_associations_rarity(self):
        v = self.view
        self.assertEqual(sorted(p["id"] for p in v["map"]["points"]), sorted(v["lookalikes"]["ids"]))
        self.assertEqual(sorted(v["clusters"]["order"]), sorted(v["lookalikes"]["ids"]))
        self.assertEqual(v["clusters"]["groups"], [["alder", "birch"]])
        self.assertEqual(len(v["clusters"]["merges"]), 4)
        self.assertTrue(all(0 <= a["v"] <= 1 for a in v["associations"]))
        self.assertEqual(len(v["rarity"]), 5)

    def test_map_puts_similar_characters_closer(self):
        m = [[None, 0.9, 0.1], [0.9, None, 0.1], [0.1, 0.1, None]]
        pts = {p["id"]: (p["x"], p["y"]) for p in explore.cast_map(m, ["a", "b", "c"])["points"]}

        def dist(p, q):
            return ((pts[p][0] - pts[q][0]) ** 2 + (pts[p][1] - pts[q][1]) ** 2) ** 0.5

        self.assertLess(dist("a", "b"), dist("a", "c"))


@needs_jsonschema
@needs_host("docs/design/characters/_card.schema.json")
class OutputTests(unittest.TestCase):
    def test_summary_has_every_part(self):
        text = summary.render(build(VALID, SCHEMA), "all/base")
        for heading in ("## Age", "## Top gaps", "## Top crowding", "## Closest look-alikes", "## TBD", "## What to design next"):
            self.assertIn(heading, text)
        self.assertIn("Fixture Alder / Fixture Birch", text)
        self.assertEqual(summary.age_ranges(["18–19", "40–44", "45–49"]), ["18–19", "40–49"])

    def test_html_is_self_contained(self):
        html = report.render(build(VALID, SCHEMA))
        self.assertNotIn("/*DATA*/", html)
        self.assertNotIn("/*JS*/", html)
        self.assertNotIn("https://", html)
        self.assertEqual(html.count("http://"), 1)  # the SVG namespace string, which is never fetched
        self.assertNotIn("<script src", html)
        self.assertNotIn("<link", html)

    def test_cli_writes_json_and_html(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = main(["--cards", str(VALID), "--schema", str(SCHEMA), "--out", tmp])
            data = json.loads((Path(tmp) / "character_stats.json").read_text(encoding="utf-8"))
            self.assertTrue((Path(tmp) / "character_stats.html").exists())
        self.assertEqual(code, 0)
        self.assertIn("# Character statistics (all/base)", out.getvalue())
        self.assertEqual(data["meta"]["cards"], 5)

    def test_cli_refuses_invalid_cards(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            code = main(["--cards", str(INVALID), "--schema", str(SCHEMA), "--out", tmp])
            self.assertFalse((Path(tmp) / "character_stats.json").exists())
        self.assertEqual(code, 2)
        self.assertIn("Refusing to compute", err.getvalue())


if __name__ == "__main__":
    unittest.main()
