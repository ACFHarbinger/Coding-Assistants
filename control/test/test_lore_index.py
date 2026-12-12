"""The /lore/index contract: entities, graph, loud failures, fixture parity."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from rp_host import HOST as REPO_ROOT, needs_host
from src.dashboard.lore import index as lore_index
from src.dashboard.lore.index import (
    LORE_BIBLE_REL,
    SQUAD2_DOC_REL,
    WORLD_MAP_REL,
    LoreIndexError,
    build_index,
    dumps,
)
from src.server import serve
from src.server.accounts import bootstrap_overseer

FIXTURE_REL = "control/test/fixtures/lore_index_v0.json"

EXPECTED_CHARACTER_IDS = [
    "charlotte", "scarlett", "sabine", "seraphine",
    "aurora", "tsubaki", "melisande", "yuzuki",
    "thalassa", "aster", "circlet_guard",
    "louise", "maelis", "kestra", "victoria",
    "vaelen", "nyxara",
    "rose", "verity", "michiko", "izumi", "tsuki",
    "cord_bound_bailiff", "client", "childhood_friend",
]
EXPECTED_REGION_IDS = [
    "feline_homeland", "human_homeland", "eastern_empire",
    "eastern_island_offshoot", "sovereign_sanctum",
    "species_meeting_ground", "twins_homeland",
    "iron_conservatory", "quicksilver_gallery", "annex",
    "serpent_highland_clans", "serpent_river_clans", "fungal_hive",
    "feathered_saurians", "reef_tide_folk", "volcanic_scar", "southern_land",
    "the_wall", "elf_remnant", "bog_folk", "asia_remnant_ruins",
]


def _strip_lines(value):
    if isinstance(value, dict):
        return {k: (None if k == "line" else _strip_lines(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_strip_lines(item) for item in value]
    return value


@needs_host("docs/design/bibles/lore_bible.md")
class LoreIndexShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = REPO_ROOT
        cls.index = build_index(cls.repo)

    def test_version_and_plate(self) -> None:
        self.assertEqual(self.index["index_version"], 0)
        plate = self.index["plate"]
        world_map = json.loads((self.repo / WORLD_MAP_REL).read_text(encoding="utf-8"))
        continent = world_map["continent"]
        self.assertEqual(plate["path"], continent["plate_path"])
        self.assertEqual(plate["size"], continent["plate_size"])
        self.assertEqual(plate["sha256"], continent["plate_sha256"])

    def test_roster(self) -> None:
        ids = [c["id"] for c in self.index["characters"]]
        self.assertEqual(ids, EXPECTED_CHARACTER_IDS)
        by_id = {c["id"]: c for c in self.index["characters"]}
        self.assertEqual(by_id["charlotte"]["kind"], "playable")
        self.assertEqual(by_id["charlotte"]["squad"], 1)
        self.assertEqual(by_id["thalassa"]["kind"], "boss")
        self.assertEqual(by_id["rose"]["kind"], "elite")
        self.assertEqual(by_id["izumi"]["kind"], "figure")
        self.assertEqual(by_id["client"]["kind"], "anonymous")
        self.assertEqual(by_id["client"]["confidence"], "open")
        self.assertEqual(by_id["childhood_friend"]["confidence"], "open")

    def test_every_character_has_brief_or_lore_source(self) -> None:
        for char in self.index["characters"]:
            self.assertTrue(char["aliases"], char["id"])
            self.assertTrue(char["brief"] or char["lore"],
                            f"{char['id']}: no source at all")
            for ref in (char["brief"], char["lore"], char["squad_source"]):
                if ref is None:
                    continue
                self.assertTrue(ref["file"].endswith(".md"))
                self.assertTrue(ref["anchor"].startswith("#"))
                self.assertTrue(ref["quote"])
                self.assertIsInstance(ref["line"], int)

    def test_bible_quotes_exist_at_computed_lines(self) -> None:
        lines = (self.repo / LORE_BIBLE_REL).read_text(encoding="utf-8").splitlines()
        for char in self.index["characters"]:
            for ref in (char["lore"],):
                if ref is None:
                    continue
                self.assertIn(ref["quote"], lines[ref["line"] - 1],
                              f"{char['id']}: quote not on computed line")

    def test_squad2_has_no_bible_section_but_has_squad_source(self) -> None:
        by_id = {c["id"]: c for c in self.index["characters"]}
        for cid in ("aurora", "tsubaki", "melisande", "yuzuki"):
            self.assertIsNone(by_id[cid]["lore"], cid)
            self.assertIsNotNone(by_id[cid]["squad_source"], cid)
            self.assertEqual(by_id[cid]["squad_source"]["file"], SQUAD2_DOC_REL)

    def test_regions_pass_through_with_split_confidence(self) -> None:
        ids = [r["id"] for r in self.index["regions"]]
        self.assertEqual(ids, EXPECTED_REGION_IDS)
        for region in self.index["regions"]:
            self.assertIn(region["placement_confidence"], ("overseer", "inferred"))
            self.assertIn(region["coord_confidence"], ("overseer_reviewed", "drafted"))
            self.assertEqual(len(region["world_uv"]), 2)
            for link in region["characters"]:
                self.assertIn(link["id"], EXPECTED_CHARACTER_IDS)

    def test_factions_are_inferred_with_known_members(self) -> None:
        factions = {f["id"]: f for f in self.index["factions"]}
        self.assertEqual(sorted(factions),
                         ["charlottes_squad", "conservatory_faction", "flesh_smiths"])
        for faction in factions.values():
            self.assertEqual(faction["confidence"], "inferred")
            for member in faction["members"]:
                self.assertIn(member, EXPECTED_CHARACTER_IDS)
        self.assertNotIn("circlet_guard", factions["conservatory_faction"]["members"])

    def test_alias_table_has_no_collisions(self) -> None:
        seen: dict[str, str] = {}
        for char in self.index["characters"]:
            for alias in char["aliases"]:
                key = alias.lower()
                self.assertNotIn(key, seen, f"alias {alias!r} maps to both "
                                 f"{seen.get(key)!r} and {char['id']!r}")
                seen[key] = char["id"]

    def test_graph_covers_section7(self) -> None:
        graph = self.index["graph"]
        self.assertEqual(graph["source_anchor"], "#7-relationship-map")
        self.assertEqual(len(graph["edges"]), 33)
        nodes = {n["mermaid_id"]: n for n in graph["nodes"]}
        self.assertIn("Conservatory", nodes)
        self.assertEqual(nodes["Conservatory"]["id"], "conservatory_faction")
        self.assertEqual(nodes["Sanctum"]["id"], "sovereign_sanctum")
        self.assertEqual(nodes["Client"]["id"], "client")
        self.assertEqual(nodes["Friend"]["id"], "childhood_friend")
        known = set(EXPECTED_CHARACTER_IDS) | set(EXPECTED_REGION_IDS) | {
            "charlottes_squad", "conservatory_faction", "flesh_smiths"}
        for edge in graph["edges"]:
            self.assertIn(edge["from"], known)
            self.assertIn(edge["to"], known)
            self.assertIn(edge["style"], lore_index.EDGE_STYLES)
            self.assertTrue(edge["label"], f"{edge['id']}: unlabeled edge")
            self.assertIsInstance(edge["source"]["line"], int)
        keys = [e["key"] for e in graph["edges"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_subgraphs(self) -> None:
        subgraphs = {s["id"]: s for s in self.index["graph"]["subgraphs"]}
        self.assertEqual(sorted(subgraphs), ["bosses", "elites", "playable", "squad2"])
        self.assertEqual(subgraphs["playable"]["members"],
                         ["Charlotte", "Scarlett", "Sabine", "Seraphine"])
        self.assertEqual(subgraphs["squad2"]["members"],
                         ["Aurora", "Tsubaki", "Melisande", "Yuzuki"])

    def test_character_links_collected_from_world_map(self) -> None:
        by_id = {c["id"]: c for c in self.index["characters"]}
        sabine_links = by_id["sabine"]["links"]
        self.assertEqual(len(sabine_links), 1)
        self.assertEqual(sabine_links[0]["region_id"], "feline_homeland")
        self.assertEqual(sabine_links[0]["role"], "origin")
        thalassa_regions = {link["region_id"] for link in by_id["thalassa"]["links"]}
        self.assertEqual(thalassa_regions, {"iron_conservatory"})

    def test_retired_names_cite_canon_rule_5(self) -> None:
        # #305: retired fiction is listed with its slot and §1 source, and is
        # never a live alias.
        rows = {r["name"]: r for r in self.index["retired_names"]}
        self.assertEqual(sorted(rows), ["Lady Séraphine", "Quicksilver Mirror",
                                        "Starlit Weaver-Duelist", "Séraphine"])
        self.assertEqual(rows["Starlit Weaver-Duelist"]["former_of"], "charlotte")
        self.assertEqual(rows["Lady Séraphine"]["former_of"], "aster")
        aliases = {a.lower() for c in self.index["characters"] for a in c["aliases"]}
        for name, row in rows.items():
            self.assertNotIn(name.lower(), aliases)
            self.assertEqual(row["source"]["anchor"], "#1-canon-rules")
            self.assertIsInstance(row["source"]["line"], int)

    def test_deterministic_output(self) -> None:
        self.assertEqual(dumps(build_index(self.repo)), dumps(self.index))

    def test_served_shape_is_fixture_plus_lines(self) -> None:
        fixture_shape = build_index(self.repo, include_lines=False)
        self.assertEqual(_strip_lines(self.index), fixture_shape)
        for char in fixture_shape["characters"]:
            for ref in (char["brief"], char["lore"], char["squad_source"]):
                if ref is not None:
                    self.assertIsNone(ref["line"])


class CommittedFixtureTests(unittest.TestCase):
    @needs_host("docs/design/bibles/lore_bible.md")
    def test_committed_fixture_matches_build(self) -> None:
        path = REPO_ROOT / FIXTURE_REL
        self.assertTrue(path.is_file(), f"fixture missing: {FIXTURE_REL}")
        committed = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(committed, build_index(REPO_ROOT, include_lines=False))

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_committed_fixture_is_cleanly_formatted(self) -> None:
        path = REPO_ROOT / FIXTURE_REL
        self.assertEqual(path.read_text(encoding="utf-8"),
                         dumps(build_index(REPO_ROOT, include_lines=False)))


class LoudFailureTests(unittest.TestCase):
    """Mutation tests: a broken doc must fail the build, never serve stale."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        src = REPO_ROOT
        for rel in (WORLD_MAP_REL, LORE_BIBLE_REL, SQUAD2_DOC_REL):
            dst = self.repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, dst)
        shutil.copytree(src / "docs/design/characters",
                        self.repo / "docs/design/characters",
                        dirs_exist_ok=True)

    @needs_host("game/data/world_map/world_map.json")
    def test_duplicate_display_name_fails(self) -> None:
        # #322: the cast sheet showed the Cord-Bound Bailiff twice.
        from unittest import mock
        from src.dashboard.lore import index as lore_index
        from src.dashboard.lore import portraits as lore_portraits
        dup = ("bailiff_twin", "Cord-Bound Bailiff", "figure", None, None, None, None, "doc")
        portraits = dict(lore_portraits.PORTRAITS)
        portraits["bailiff_twin"] = portraits["cord_bound_bailiff"]
        with mock.patch.object(lore_index.parse, "_CHARACTERS", lore_index._CHARACTERS + (dup,)), \
                mock.patch.object(lore_portraits, "PORTRAITS", portraits):
            with self.assertRaisesRegex(LoreIndexError, "duplicate display name"):
                lore_index.build_index(REPO_ROOT)

    @needs_host("game/data/world_map/world_map.json")
    def test_bailiff_is_one_entity_with_alias(self) -> None:
        from src.dashboard.lore import index as lore_index
        index = lore_index.build_index(REPO_ROOT)
        rows = [c for c in index["characters"] if c["name"] == "Cord-Bound Bailiff"]
        self.assertEqual([c["id"] for c in rows], ["cord_bound_bailiff"])
        self.assertIn("Bailiff", rows[0]["aliases"])
        self.assertEqual(rows[0]["lore"]["anchor"], "#64-other-named-figures")

    def _mutate(self, rel: str, old: str, new: str) -> None:
        path = self.repo / rel
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def _break_fence_close(self, text: str) -> str:
        lines = text.splitlines(keepends=True)
        start = next(i for i, line in enumerate(lines) if line.strip() == "```mermaid")
        close = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "```")
        lines[close] = lines[close].replace("```", "x", 1)
        return "".join(lines)

    @needs_host("game/data/world_map/world_map.json")
    def test_broken_mermaid_fence_fails(self) -> None:
        path = self.repo / LORE_BIBLE_REL
        path.write_text(self._break_fence_close(path.read_text(encoding="utf-8")),
                        encoding="utf-8")
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_renamed_relationship_section_fails(self) -> None:
        self._mutate(LORE_BIBLE_REL, "## 7. Relationship map", "## 7. Renamed map")
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_unknown_character_on_pin_fails(self) -> None:
        self._mutate(WORLD_MAP_REL, '"id": "sabine"', '"id": "sabine_who"')
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_missing_brief_fails(self) -> None:
        (self.repo / "docs/design/characters/playable/charlotte.md").unlink()
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_removed_quote_fails(self) -> None:
        self._mutate(LORE_BIBLE_REL, "Rose Halo's former star student",
                     "a rewritten identity line")
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_removed_retired_rule_fails(self) -> None:
        self._mutate(LORE_BIBLE_REL, "Boss 2's Lady Séraphine / Quicksilver Mirror",
                     "Boss 2's old names")
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_unresolvable_graph_node_fails(self) -> None:
        self._mutate(LORE_BIBLE_REL, 'Client["Scarlett\'s client',
                     'Stranger["Some unknown person')
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)

    @needs_host("game/data/world_map/world_map.json")
    def test_removed_plate_sha_fails(self) -> None:
        path = self.repo / WORLD_MAP_REL
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["continent"]["plate_sha256"]
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(LoreIndexError):
            build_index(self.repo)


class EndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def _get(self, path: str) -> tuple[int, dict]:
        request = urllib.request.Request(self.base + path, method="GET")
        request.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode())
            finally:
                exc.close()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_lore_index_serves_computed_lines(self) -> None:
        status, body = self._get("/lore/index")
        self.assertEqual(status, 200)
        self.assertEqual(body["index_version"], 0)
        charlotte = next(c for c in body["characters"] if c["id"] == "charlotte")
        self.assertIsInstance(charlotte["lore"]["line"], int)
        self.assertEqual(len(body["graph"]["edges"]), 33)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_fixture_shape_still_matches(self) -> None:
        status, body = self._get("/lore/index")
        self.assertEqual(status, 200)
        fixture = json.loads((REPO_ROOT / FIXTURE_REL).read_text(encoding="utf-8"))
        self.assertEqual(_strip_lines(body), fixture)


if __name__ == "__main__":
    unittest.main()
