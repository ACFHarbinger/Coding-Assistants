"""Tests for the lore lint + sync report (#262, Mistral Cross half of lane A).

Runs under both unittest and pytest. Mutation tests copy the real lore
docs into a tmp repo and break them one way at a time, asserting the lint
fails loudly (index-build failure) — the roadmap's "parser must fail
loudly, never serve stale data" requirement, checked at the lint level.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.dashboard.lore import lint as lore_lint
from src.dashboard.lore import portraits as lore_portraits
from src.dashboard.lore import sync as lore_sync
from src.dashboard.lore.index import LORE_BIBLE_REL, WORLD_MAP_REL, LoreIndexError, build_index

from rp_host import HOST, needs_host

REPO = HOST

COPY_PATHS = (
    "docs/design/bibles/lore_bible.md",
    "game/data/world_map/world_map.json",
    "docs/design/characters",
    "game/art/concepts/world-map/base-map-locked.png",
    "game/data/assets/manifest.json",
    "game/art/concepts/manifest.json",
    "control/config/retired-name-allowlist.txt",  # #321 leak allowlist
)


def copy_portraits(tmp: Path) -> None:
    """The index resolves portraits since U1 (#273); tmp repos need them."""
    for entry in lore_portraits.PORTRAITS.values():
        src = REPO / entry["path"]
        dst = tmp / entry["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def make_tmp_repo() -> Path:
    """Copy the lore-relevant slice of the real repo into a tmp dir."""
    tmp = Path(tempfile.mkdtemp(prefix="rp_lore_lint_"))
    for rel in COPY_PATHS:
        src = REPO / rel
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    copy_portraits(tmp)
    return tmp


class LiveRepoTests(unittest.TestCase):
    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_repo_lint_is_ok(self):
        report = lore_lint.lint(REPO)
        self.assertEqual(report["failures"], [], f"live repo must lint clean: {report['failures']}")
        self.assertTrue(report["ok"])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_repo_reports_gaps_and_warnings_without_failing(self):
        report = lore_lint.lint(REPO)
        rules = {g["rule"] for g in report["gaps"]}
        self.assertIn("squad2-bible-gap", rules)  # open gaps, not failures
        warn_rules = {w["rule"] for w in report["warnings"]}
        self.assertIn("box-only-path", warn_rules)
        self.assertTrue(report["ok"])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_repo_portrait_gaps_are_exactly_the_known_set(self):
        # U1 (#273) + U1b (#287): gaps are reported, never failures; the
        # anonymous mysteries stay unportrayed by design.
        report = lore_lint.lint(REPO)
        portrait_gaps = {g["character"] for g in report["gaps"] if g["rule"] == "portrait-gap"}
        self.assertEqual(portrait_gaps, {
            "client", "childhood_friend", "louise", "maelis", "kestra", "victoria",
        })
        self.assertTrue(report["ok"])
        tier_warnings = [w for w in report["warnings"] if w["rule"] == "portrait-tier-null"]
        # every mapped portrait has a tier row (game/art/concepts/manifest.json, 2026-11-28)
        self.assertEqual(tier_warnings, [])
        self.assertEqual(report["counts"]["portrait_gaps"], 6)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_plate_hash_matches_on_live_repo(self):
        self.assertEqual(lore_lint._check_plate(REPO), [])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_sync_report_shape(self):
        report = lore_sync.build_sync_report(REPO)
        self.assertTrue(report["report_only"])
        wings = report["annex_wings"]["engine"]
        self.assertTrue(wings)
        self.assertIn("missing_in_docs", report["annex_wings"])
        self.assertIn("unknown_in_lore_index", report["residents"])
        # engine resident ids should all resolve in the lore index once the
        # Circlet Guard officers and the Annex Bailiff id are indexed
        self.assertTrue(report["residents"]["known_in_lore_index"])
        self.assertEqual(report["residents"]["unknown_in_lore_index"], [])
        # #322: the engine's "bailiff" resolves through the index alias.
        self.assertEqual(report["residents"]["resolved_by_alias"].get("bailiff"),
                         "cord_bound_bailiff")
        self.assertEqual(report["annex_wings"]["missing_in_docs"], [])
        self.assertIsNone(report["residents"]["index_error"])


class MutationTests(unittest.TestCase):
    """Each test breaks the tmp repo one way; lint must fail loudly."""

    def setUp(self):
        self.tmp = make_tmp_repo()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _bible(self) -> Path:
        return self.tmp / LORE_BIBLE_REL

    def _world_map(self) -> Path:
        return self.tmp / WORLD_MAP_REL

    def _mutate_bible(self, old: str, new: str) -> None:
        p = self._bible()
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")

    def _assert_index_build_fails(self):
        report = lore_lint.lint(self.tmp)
        self.assertFalse(report["ok"])
        rules = [f["rule"] for f in report["failures"]]
        self.assertIn("index-build", rules)
        with self.assertRaises(LoreIndexError):
            build_index(self.tmp)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_broken_mermaid_fence_fails_loudly(self):
        self._mutate_bible("```mermaid", "```mermai")
        self._assert_index_build_fails()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_renamed_section_header_fails_loudly(self):
        self._mutate_bible("## 7. Relationship map", "## 7. Relationships")
        self._assert_index_build_fails()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_unknown_pin_character_fails_loudly(self):
        p = self._world_map()
        data = json.loads(p.read_text(encoding="utf-8"))
        data["continent"]["regions"][0]["characters"][0]["id"] = "nobody"
        p.write_text(json.dumps(data), encoding="utf-8")
        self._assert_index_build_fails()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_removed_brief_h1_fails_loudly(self):
        brief = self.tmp / "docs/design/characters/playable" / "charlotte.md"
        text = brief.read_text(encoding="utf-8")
        first = next(l for l in text.splitlines() if l.startswith("# "))
        brief.write_text(text.replace(first, "no title line anymore", 1), encoding="utf-8")
        self._assert_index_build_fails()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_plate_hash_tamper_fails(self):
        p = self._world_map()
        data = json.loads(p.read_text(encoding="utf-8"))
        data["continent"]["plate_sha256"] = "0" * 64
        p.write_text(json.dumps(data), encoding="utf-8")
        report = lore_lint.lint(self.tmp)
        self.assertFalse(report["ok"])
        self.assertIn("plate-hash", [f["rule"] for f in report["failures"]])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_missing_plate_asset_fails(self):
        (self.tmp / "game/art/concepts/world-map/base-map-locked.png").unlink()
        report = lore_lint.lint(self.tmp)
        self.assertFalse(report["ok"])
        self.assertIn("plate-missing", [f["rule"] for f in report["failures"]])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_clean_tmp_repo_lints_ok(self):
        report = lore_lint.lint(self.tmp)
        self.assertTrue(report["ok"], report["failures"])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_missing_mapped_portrait_file_fails_loudly(self):
        # U1 (#273): mapping rot (mapped file deleted) is a loud failure
        victim = self.tmp / lore_portraits.PORTRAITS["charlotte"]["path"]
        victim.unlink()
        report = lore_lint.lint(self.tmp)
        self.assertFalse(report["ok"])
        rules = [f["rule"] for f in report["failures"]]
        self.assertTrue(any(r in ("index-build", "portrait-map") for r in rules), rules)


class RuleUnitTests(unittest.TestCase):
    """Rule functions directly on synthetic index dicts."""

    def test_missing_brief_failure_for_core_kinds_only(self):
        index = {"characters": [
            {"id": "a", "kind": "playable", "brief": None},
            {"id": "b", "kind": "boss", "brief": {"file": "x"}},
            {"id": "c", "kind": "figure", "brief": None},
            {"id": "d", "kind": "anonymous", "brief": None},
        ]}
        failures, gaps = lore_lint._check_briefs(index)
        self.assertEqual([f["character"] for f in failures], ["a"])
        self.assertEqual({g["character"] for g in gaps}, {"c", "d"})

    def test_squad2_gap_only_when_lore_null(self):
        index = {"characters": [
            {"id": "a", "squad": 2, "lore": None, "squad_source": {"file": "f"}},
            {"id": "b", "squad": 2, "lore": {"file": "g"}, "squad_source": None},
            {"id": "c", "squad": 1, "lore": None, "squad_source": None},
        ]}
        gaps = lore_lint._check_squad2_gaps(index)
        self.assertEqual([g["character"] for g in gaps], ["a"])

    def test_untyped_pin_roles(self):
        index = {"regions": [
            {"id": "r1", "characters": [{"id": "a", "role": None}, {"id": "b", "role": "origin"}]},
        ]}
        gaps = lore_lint._check_untyped_pin_roles(index)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["region"], "r1")


class RetiredNameLeakTests(unittest.TestCase):
    """#321 retired-name leak rule on synthetic docs + stub index."""

    INDEX = {"retired_names": [
        {"name": "Quicksilver Mirror", "former_of": "aster"},
        {"name": "Starlit Weaver-Duelist", "former_of": "charlotte"},
    ]}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs/design/bibles").mkdir(parents=True)
        (self.root / "docs/design/characters").mkdir(parents=True)
        (self.root / "control/config").mkdir(parents=True)
        # lore_bible with a §1 canon-rules section (allowed to mention them)
        (self.root / "docs/design/bibles/lore_bible.md").write_text(
            "# Lore Bible\n\n## 1. Canon rules\n\n"
            "5. Retired fiction stays retired: the Quicksilver Mirror.\n\n"
            "## 2. World\n\n- Boss 2 was the Quicksilver Mirror once (not allowlisted).\n",
            encoding="utf-8")

    def check(self):
        return lore_lint._check_retired_name_leaks(self.root, self.INDEX)

    def test_hit_outside_s1_fails_and_s1_is_exempt(self):
        findings = self.check()
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "retired-name-leak")
        self.assertEqual(findings[0]["file"], "docs/design/bibles/lore_bible.md")
        self.assertEqual(findings[0]["line"], 9)  # §1 line 5 is exempt
        self.assertEqual(findings[0]["name"], "Quicksilver Mirror")

    def test_other_design_doc_hit(self):
        (self.root / "docs/design/characters/bosses").mkdir(parents=True, exist_ok=True)
        (self.root / "docs/design/characters/bosses/aster-kensington.md").write_text(
            "# Boss 2\n\nShe was the Quicksilver Mirror (draft).\n", encoding="utf-8")
        findings = self.check()
        self.assertEqual({(f["file"], f["line"]) for f in findings},
                         {("docs/design/bibles/lore_bible.md", 9),
                          ("docs/design/characters/bosses/aster-kensington.md", 3)})

    def test_allowlist_with_quote_substring(self):
        (self.root / "control/config/retired-name-allowlist.txt").write_text(
            "# comment\n"
            "docs/design/bibles/lore_bible.md\tQuicksilver Mirror\tnot allowlisted\n"
            "docs/design/characters/bosses/aster-kensington.md\tQuicksilver Mirror\twas the\n",
            encoding="utf-8")
        (self.root / "docs/design/characters/bosses").mkdir(parents=True, exist_ok=True)
        (self.root / "docs/design/characters/bosses/aster-kensington.md").write_text(
            "# Boss 2\n\nShe was the Quicksilver Mirror (draft).\n", encoding="utf-8")
        findings = self.check()
        # §1-exempt line stays exempt; both outside-§1 hits allowlisted by
        # their quote substrings.
        self.assertEqual(findings, [])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_repo_has_zero_unallowlisted_leaks(self):
        # The live allowlist covers today's deliberate mentions; the live lint
        # must stay green (rule fires only on NEW leaks).
        from src.dashboard.lore.index import build_index
        index = build_index(REPO)
        findings = lore_lint._check_retired_name_leaks(REPO, index)
        self.assertEqual(findings, [])


class CliTests(unittest.TestCase):
    @needs_host("docs/design/bibles/lore_bible.md")
    def test_cli_exit_codes(self):
        self.assertEqual(lore_lint.main(["--repo", str(REPO)]), 0)
        tmp = make_tmp_repo()
        self.addCleanup(shutil.rmtree, tmp, True)
        p = tmp / WORLD_MAP_REL
        data = json.loads(p.read_text(encoding="utf-8"))
        data["continent"]["plate_sha256"] = "0" * 64
        p.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(lore_lint.main(["--repo", str(tmp), "--json"]), 1)

    def test_sync_cli_always_zero(self):
        self.assertEqual(lore_sync.main(["--repo", str(REPO)]), 0)


if __name__ == "__main__":
    unittest.main()
