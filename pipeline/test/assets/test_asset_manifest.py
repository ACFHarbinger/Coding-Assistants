"""asset_manifest.py: per-directory manifest aggregation into the central file (#123, T90)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.registry import asset_manifest  # noqa: E402


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


class AssetManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.game = Path(self._tmp.name) / "game"
        self.central = self.game / "data" / "assets" / "manifest.json"
        _write(
            self.central,
            {
                "schema_version": 1,
                "assets": [
                    {
                        "id": "card.sample.art",
                        "path": "res://assets/placeholders/sample_card.svg",
                        "kind": "card_art",
                        "status": "placeholder",
                        "tier": "T1",
                    },
                ],
            },
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_no_per_directory_manifests_renders_central_unchanged(self) -> None:
        per_dir = asset_manifest.collect_per_directory(self.game, self.central)
        self.assertEqual(per_dir, {})
        rendered = asset_manifest.render_central(self.central, per_dir)
        self.assertEqual(rendered, json.loads(self.central.read_text(encoding="utf-8")))

    def test_per_directory_wins_and_central_only_entries_are_preserved(self) -> None:
        _write(
            self.game / "art" / "concepts" / "cards" / "manifest.json",
            {
                "schema_version": 2,
                "assets": [
                    {
                        "id": "clip.measured-cut",
                        "kind": "clip",
                        "status": "draft",
                        "path": "res://art/clips/x.ogv",
                    },
                    {
                        "id": "card.sample.art",
                        "kind": "card_art",
                        "status": "locked",
                        "path": "res://assets/cards/sample.png",
                        "sha256": "a" * 64,
                    },
                ],
            },
        )
        per_dir = asset_manifest.collect_per_directory(self.game, self.central)
        self.assertEqual(set(per_dir), {"clip.measured-cut", "card.sample.art"})
        rendered = asset_manifest.render_central(self.central, per_dir)
        by_id = {e["id"]: e for e in rendered["assets"]}
        # per-directory entry overrides the placeholder; root fields preserved
        self.assertEqual(by_id["card.sample.art"]["status"], "locked")
        self.assertEqual(rendered["schema_version"], 1)
        self.assertEqual(by_id["clip.measured-cut"]["kind"], "clip")
        self.assertEqual(len(rendered["assets"]), 2)

    def test_central_path_is_never_a_per_directory_source(self) -> None:
        found = asset_manifest.per_directory_manifests(self.game, self.central)
        self.assertNotIn(self.central, found)

    def test_duplicate_source_ids_fail_before_aggregation(self) -> None:
        for directory in ("a", "b"):
            _write(self.game / directory / "manifest.json", {"assets": [{"id": "clip.same"}]})
        with self.assertRaisesRegex(ValueError, "duplicate id 'clip.same'"):
            asset_manifest.collect_per_directory(self.game, self.central)

    def test_real_repo_central_is_up_to_date(self) -> None:
        per_dir = asset_manifest.collect_per_directory(
            asset_manifest.GAME_DIR, asset_manifest.CENTRAL_PATH
        )
        rendered = asset_manifest.render_central(asset_manifest.CENTRAL_PATH, per_dir)
        current = json.loads(asset_manifest.CENTRAL_PATH.read_text(encoding="utf-8"))
        self.assertEqual(current, rendered)


if __name__ == "__main__":
    unittest.main()
