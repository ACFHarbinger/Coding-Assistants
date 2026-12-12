"""Guard test: every world_map.json key must reach /lore/index (#294 part 1).

Round 11b lost region `buildings` in the index while every fixture-based test
passed — the live Atlas showed no buildings. This guard checks the LIVE index
(``build_index`` on the real repo), not a fixture, and the mutation test
simulates the exact regression by stripping `buildings` from the built index.
"""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from src.dashboard.lore import lint as lore_lint
from src.dashboard.lore.index import WORLD_MAP_REL, build_index

from rp_host import HOST, needs_host

REPO = HOST


def _world_map() -> dict:
    return json.loads((REPO / WORLD_MAP_REL).read_text(encoding="utf-8"))


@needs_host("game/data/world_map/world_map.json")
class LiveIndexCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world_map = _world_map()
        cls.index = build_index(REPO)  # the live index, not a fixture

    def test_every_world_map_key_reaches_the_live_index(self):
        findings = lore_lint.check_index_coverage(self.world_map, self.index)
        self.assertEqual(findings, [], f"index dropped world_map keys: {findings}")

    def test_all_buildings_reach_the_live_index(self):
        n_wm = sum(len(r.get("buildings") or []) for r in self.world_map["continent"]["regions"])
        n_idx = sum(len(r.get("buildings") or []) for r in self.index["regions"])
        self.assertGreater(n_wm, 0)
        self.assertEqual(n_wm, n_idx)

    def test_lint_rule_has_no_coverage_failures_on_live_repo(self):
        report = lore_lint.lint(REPO)
        cov = [f for f in report["failures"] if f["rule"] == "index-coverage"]
        self.assertEqual(cov, [], cov)
        self.assertTrue(report["ok"])


@needs_host("game/data/world_map/world_map.json")
class MutationTests(unittest.TestCase):
    """Simulate the #284 regression: strip keys from the built index."""

    @classmethod
    def setUpClass(cls):
        cls.world_map = _world_map()
        cls.index = build_index(REPO)

    def test_stripping_buildings_pass_through_fails_the_guard(self):
        mutated = copy.deepcopy(self.index)
        for r in mutated["regions"]:
            r.pop("buildings", None)
        findings = lore_lint.check_index_coverage(self.world_map, mutated)
        self.assertTrue(findings)
        self.assertTrue(any("buildings" in f["message"] or f.get("key") == "buildings"
                            or "missing from index" in f["message"]
                            for f in findings), findings)
        self.assertTrue(all(f["rule"] == "index-coverage" for f in findings))

    def test_stripping_a_building_key_fails_the_guard(self):
        mutated = copy.deepcopy(self.index)
        for r in mutated["regions"]:
            for b in r.get("buildings") or []:
                b.pop("world_uv", None)
                break
            else:
                continue
            break
        findings = lore_lint.check_index_coverage(self.world_map, mutated)
        self.assertTrue(any(f.get("key") == "world_uv" for f in findings), findings)

    def test_stripping_a_region_key_not_on_skip_list_fails(self):
        mutated = copy.deepcopy(self.index)
        for r in mutated["regions"]:
            r.pop("description", None)
            break
        findings = lore_lint.check_index_coverage(self.world_map, mutated)
        self.assertTrue(any(f.get("key") == "description" for f in findings), findings)

    def test_skip_list_entries_do_not_fail(self):
        # unlock_rules (region) and id (link) are deliberately dropped; the
        # live check above already proves they produce no findings
        self.assertIn("unlock_rules", lore_lint.REGION_KEY_SKIP)
        self.assertIn("id", lore_lint.LINK_KEY_SKIP)
        findings = lore_lint.check_index_coverage(self.world_map, self.index)
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
