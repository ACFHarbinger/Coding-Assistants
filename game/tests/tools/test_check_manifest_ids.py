"""Manifest ids the UI already requests (#63)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


check = module("check_manifest_ids", "tools/assets/check_manifest_ids.py")


def manifest_text(asset_ids):
    payload = {"assets": [{"id": asset_id} for asset_id in asset_ids]}
    return json.dumps(payload) + "\n"


def write_fixture(root, asset_ids, card_ids):
    root = Path(root)
    manifest_path = root / "manifest.json"
    cards_dir = root / "cards"
    manifest_path.write_text(manifest_text(asset_ids), encoding="utf-8")
    for name in ("p_a", "p_b"):
        (cards_dir / name).mkdir(parents=True)
    for card_id in card_ids:
        folder = "p_a" if card_id != "weave_strike" else "p_b"
        path = cards_dir / folder / f"{card_id}.json"
        path.write_text(json.dumps({"id": card_id}) + "\n", encoding="utf-8")
    return manifest_path, cards_dir


def complete_ids(card_ids, portraits="both"):
    asset_ids = [f"card.{card_id}.art" for card_id in card_ids]
    for enemy_id in check.DEFAULT_ENEMY_IDS:
        asset_ids.append(f"enemy.{enemy_id}.sprite")
        if portraits == "both":
            asset_ids.append(f"enemy.{enemy_id}.character")
            asset_ids.append(f"enemy.{enemy_id}.art")
        elif portraits == "art":
            asset_ids.append(f"enemy.{enemy_id}.art")
        elif portraits == "none":
            pass
        else:
            raise AssertionError(portraits)
    asset_ids.extend(check.BACKGROUND_IDS)
    return asset_ids


class CheckManifestIdsTests(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_complete_set_exits_zero(self):
        card_ids = ["strike", "weave_strike"]
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path, cards_dir = write_fixture(
                tmp, complete_ids(card_ids), card_ids
            )
            code, out, err = self.run_main(
                ["--manifest", str(manifest_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(err, "")

    def test_missing_card_art_exits_nonzero(self):
        card_ids = ["strike"]
        asset_ids = [
            asset_id
            for asset_id in complete_ids(card_ids)
            if asset_id != "card.strike.art"
        ]
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path, cards_dir = write_fixture(tmp, asset_ids, card_ids)
            code, _out, err = self.run_main(
                ["--manifest", str(manifest_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(err, "manifest: missing card.strike.art\n")

    def test_enemy_sprite_without_portrait_exits_nonzero(self):
        card_ids = ["strike"]
        asset_ids = []
        for asset_id in complete_ids(card_ids):
            if asset_id in (
                "enemy.e1_sparring_partner.character",
                "enemy.e1_sparring_partner.art",
            ):
                continue
            asset_ids.append(asset_id)
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path, cards_dir = write_fixture(tmp, asset_ids, card_ids)
            code, _out, err = self.run_main(
                ["--manifest", str(manifest_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.splitlines(),
                [
                    "manifest: missing enemy.e1_sparring_partner.character",
                    "manifest: missing enemy.e1_sparring_partner.art",
                ],
            )

    def test_enemy_sprite_and_art_only_exits_zero(self):
        card_ids = ["strike"]
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path, cards_dir = write_fixture(
                tmp, complete_ids(card_ids, portraits="art"), card_ids
            )
            code, out, err = self.run_main(
                ["--manifest", str(manifest_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(err, "")

    def test_missing_main_menu_background_exits_nonzero(self):
        card_ids = ["strike"]
        asset_ids = [
            asset_id
            for asset_id in complete_ids(card_ids)
            if asset_id != "background.main_menu.art"
        ]
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path, cards_dir = write_fixture(tmp, asset_ids, card_ids)
            code, _out, err = self.run_main(
                ["--manifest", str(manifest_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(err, "manifest: missing background.main_menu.art\n")

    def test_real_manifest_and_cards_exit_zero(self):
        code, out, err = self.run_main([])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        self.assertEqual(
            check.DEFAULT_MANIFEST,
            GAME.parent / "game" / "data" / "assets" / "manifest.json",
        )
        self.assertEqual(check.DEFAULT_CARDS, GAME.parent / "game" / "data" / "cards")
        self.assertEqual(
            check.DEFAULT_ENEMY_IDS,
            (
                "e1_sparring_partner",
                "e2_street_duelist",
                "e3_twin_blades",
                "elite_rival_adept",
            ),
        )
