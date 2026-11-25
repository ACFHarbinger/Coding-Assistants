"""icon_check.py: the ui.* manifest registration gate (T151/T174/T194/T204)."""

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.icons import icon_check  # noqa: E402

CLEAN_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
    '<circle cx="64" cy="64" r="40" fill="#F4ECE0" stroke="#1E1824" stroke-width="4"/>'
    "</svg>\n"
)


def _png(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x06\x00\x00\x00"
        + b"\x00" * 16
    )


def _entry(short: str, **overrides: object) -> dict:
    entry: dict = {
        "id": f"ui.icon.{short}",
        "kind": "ui_icon",
        "status": "draft",
        "tier": "T2",
        "path": f"res://art/ui/icons/{short}.svg",
        "origin": "human",
        "author": "kimi (hand-authored SVG, Inkscape CLI export)",
    }
    entry.update(overrides)
    return entry


class IconCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.game = self.root / "game"
        icons = self.game / "art/ui/icons"
        (icons / "png").mkdir(parents=True)
        self.manifest = self.game / "data/assets/manifest.json"
        self.manifest.parent.mkdir(parents=True)
        icon_check.GAME_DIR = self.game

    def tearDown(self) -> None:
        icon_check.GAME_DIR = icon_check.REPO_ROOT / "game"
        self._tmp.cleanup()

    def _write_manifest(self, *entries: dict) -> None:
        self.manifest.write_text(
            json.dumps({"schema_version": 1, "assets": list(entries)}), encoding="utf-8"
        )

    def _write_icon(
        self, short: str, svg: str = CLEAN_SVG, png_size: tuple[int, int] = (128, 128)
    ) -> None:
        (self.game / "art/ui/icons" / f"{short}.svg").write_text(svg, encoding="utf-8")
        (self.game / "art/ui/icons/png" / f"{short}_128.png").write_bytes(_png(*png_size))

    def test_clean_icon_passes(self) -> None:
        self._write_icon("cost")
        self._write_manifest(_entry("cost"))
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])
        self.assertEqual(count, 1)

    def test_missing_files_fail(self) -> None:
        self._write_manifest(_entry("cost"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertTrue(any("SVG not found" in p for p in problems), problems)

    def test_wrong_png_size_fails(self) -> None:
        self._write_icon("cost", png_size=(64, 64))
        self._write_manifest(_entry("cost"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertTrue(any("64x64" in p for p in problems), problems)

    def test_bad_row_fields_fail(self) -> None:
        self._write_icon("cost")
        self._write_manifest(
            _entry("cost", kind="card_art", status="wip", tier="P2", path="res://x.svg")
        )
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertTrue(any("kind" in p for p in problems), problems)
        self.assertTrue(any("status" in p for p in problems), problems)
        self.assertTrue(any("tier" in p for p in problems), problems)
        self.assertTrue(any("path" in p for p in problems), problems)

    def test_svg_hygiene(self) -> None:
        cases = [
            ("<svg><script>alert(1)</script></svg>", "script"),
            ('<svg onload="x()"/>', "event-handler"),
            ('<svg><a href="https://evil.example/x"/></svg>', "external href"),
            ('<svg><rect fill="url(http://evil.example/f)"/></svg>', "external url"),
            ("<svg><text>x</text></svg>", "text element"),
            ("<svg><foreignObject/></svg>", "foreignObject"),
        ]
        for svg, label in cases:
            problems = icon_check.svg_problems(svg)
            self.assertTrue(problems, label)
        self.assertEqual(icon_check.svg_problems(CLEAN_SVG), [])
        # xmlns is a namespace declaration, not an external reference
        self.assertEqual(icon_check.svg_problems('<svg xmlns="http://www.w3.org/2000/svg"/>'), [])

    def test_draft_row_without_png_passes_but_locked_fails(self) -> None:
        # T163: draft = SVG registered (PNG export gate is for locked rows,
        # which the owner promotes once the exports are tracked)
        self._write_manifest(_entry("cost"))  # svg written below
        (self.game / "art/ui/icons/cost.svg").write_text(CLEAN_SVG, encoding="utf-8")
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])
        self.assertEqual(count, 1)
        self._write_manifest(_entry("cost", status="locked"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertTrue(any("PNG export" in p for p in problems), problems)

    def test_png_dir_canonical_since_t161(self) -> None:
        png_dir = self.game / "art/ui/icons/png"
        png_dir.mkdir(exist_ok=True)
        (png_dir / "cost_128.png").write_bytes(_png(128, 128))
        (self.game / "art/ui/icons/cost.svg").write_text(CLEAN_SVG, encoding="utf-8")
        self._write_manifest(_entry("cost", status="locked"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])

    def test_listing_reports_sizes(self) -> None:
        self._write_icon("cost")
        self._write_manifest(_entry("cost"))
        lines = icon_check.icon_listing(self.manifest)
        self.assertEqual(len(lines), 1)
        self.assertIn("ui.icon.cost [draft]", lines[0])
        self.assertIn("svg", lines[0])
        self.assertIn("png/cost_128.png 128x128", lines[0])

    def test_frame_row_checks_250x400_png(self) -> None:
        # T174: ui.frame.card_* rows — svg at art/ui/frames/<name>.svg,
        # png export png/<name>_250x400.png must be 250x400 at locked
        frames = self.game / "art/ui/frames"
        (frames / "png").mkdir(parents=True)
        (frames / "common.svg").write_text(CLEAN_SVG, encoding="utf-8")
        entry = {
            "id": "ui.frame.card_common",
            "kind": "ui_frame",
            "status": "locked",
            "tier": "T2",
            "path": "res://art/ui/frames/common.svg",
        }
        # wrong size fails
        (frames / "png/common_250x400.png").write_bytes(_png(500, 800))
        self._write_manifest(entry)
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(count, 1)
        self.assertTrue(any("500x800" in p for p in problems), problems)
        # right size passes
        (frames / "png/common_250x400.png").write_bytes(_png(250, 400))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])
        # draft without png passes
        (frames / "png/common_250x400.png").unlink()
        self._write_manifest(dict(entry, status="draft"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])

    def test_widget_row_checks_1x_slice_png(self) -> None:
        # T194: ui.widget.* rows — svg at art/ui/widgets/<id>.svg, png export
        # png/<id>_<W>x<H>.png at the 1x 9-slice size (T168: buttons 192x64)
        widgets = self.game / "art/ui/widgets"
        (widgets / "png").mkdir(parents=True)
        (widgets / "button_normal.svg").write_text(CLEAN_SVG, encoding="utf-8")
        entry = {
            "id": "ui.widget.button_normal",
            "kind": "ui_widget",
            "status": "locked",
            "tier": "T2",
            "path": "res://art/ui/widgets/button_normal.svg",
        }
        # 2x export size is not the 1x gate: 384x128 must fail
        (widgets / "png/button_normal_192x64.png").write_bytes(_png(384, 128))
        self._write_manifest(entry)
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(count, 1)
        self.assertTrue(any("384x128" in p for p in problems), problems)
        # right 1x size passes
        (widgets / "png/button_normal_192x64.png").write_bytes(_png(192, 64))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])
        # draft without png passes
        (widgets / "png/button_normal_192x64.png").unlink()
        self._write_manifest(dict(entry, status="draft"))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])

    def test_unknown_widget_id_fails(self) -> None:
        # T194: only the five T168 widget ids have a defined 1x size
        widgets = self.game / "art/ui/widgets"
        widgets.mkdir(parents=True)
        (widgets / "slider.svg").write_text(CLEAN_SVG, encoding="utf-8")
        entry = {
            "id": "ui.widget.slider",
            "kind": "ui_widget",
            "status": "draft",
            "tier": "T2",
            "path": "res://art/ui/widgets/slider.svg",
        }
        self._write_manifest(entry)
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertTrue(any("unknown id suffix" in p for p in problems), problems)

    def test_card_back_and_rarity_pip_rows(self) -> None:
        # T194: ui.card.back (250x400 like the frames) and ui.pip.rarity_*
        # (128x128 like the icons) live under art/ui/cards/
        cards = self.game / "art/ui/cards"
        (cards / "png").mkdir(parents=True)
        (cards / "card_back.svg").write_text(CLEAN_SVG, encoding="utf-8")
        (cards / "rarity_common.svg").write_text(CLEAN_SVG, encoding="utf-8")
        back = {
            "id": "ui.card.back",
            "kind": "ui_card",
            "status": "locked",
            "tier": "T2",
            "path": "res://art/ui/cards/card_back.svg",
        }
        pip = {
            "id": "ui.pip.rarity_common",
            "kind": "ui_pip",
            "status": "locked",
            "tier": "T2",
            "path": "res://art/ui/cards/rarity_common.svg",
        }
        (cards / "png/card_back_250x400.png").write_bytes(_png(250, 800))
        (cards / "png/rarity_common_128.png").write_bytes(_png(64, 64))
        self._write_manifest(back, pip)
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(count, 2)
        self.assertTrue(any("card_back_250x400.png is 250x800" in p for p in problems), problems)
        self.assertTrue(any("rarity_common_128.png is 64x64" in p for p in problems), problems)
        (cards / "png/card_back_250x400.png").write_bytes(_png(250, 400))
        (cards / "png/rarity_common_128.png").write_bytes(_png(128, 128))
        problems, _ = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])

    def test_map_and_relic_rows_check_128_png(self) -> None:
        # T204: ui.map.* (art/ui/map) and ui.relic.* (art/ui/relics) rows are
        # 128x128 like the icons; locked requires the png export, draft does not
        for prefix, kind, art_dir, short in (
            ("ui.map.", "ui_map", "art/ui/map", "battle"),
            ("ui.relic.", "ui_relic", "art/ui/relics", "vigor_heart"),
        ):
            folder = self.game / art_dir
            (folder / "png").mkdir(parents=True)
            (folder / f"{short}.svg").write_text(CLEAN_SVG, encoding="utf-8")
            entry = {
                "id": f"{prefix}{short}",
                "kind": kind,
                "status": "locked",
                "tier": "T2",
                "path": f"res://{art_dir}/{short}.svg",
            }
            # wrong size fails
            (folder / "png" / f"{short}_128.png").write_bytes(_png(64, 64))
            self._write_manifest(entry)
            problems, count = icon_check.check_manifest(self.manifest)
            self.assertEqual(count, 1)
            self.assertTrue(any("64x64" in p for p in problems), problems)
            # right size passes
            (folder / "png" / f"{short}_128.png").write_bytes(_png(128, 128))
            problems, _ = icon_check.check_manifest(self.manifest)
            self.assertEqual(problems, [])
            # draft without png passes
            (folder / "png" / f"{short}_128.png").unlink()
            self._write_manifest(dict(entry, status="draft"))
            problems, _ = icon_check.check_manifest(self.manifest)
            self.assertEqual(problems, [])

    def test_no_icon_rows_is_ok(self) -> None:
        self._write_manifest(
            {"id": "card.sample.art", "path": "res://assets/placeholders/sample_card.svg"}
        )
        problems, count = icon_check.check_manifest(self.manifest)
        self.assertEqual(problems, [])
        self.assertEqual(count, 0)

    def test_real_manifest_icon_rows_pass(self) -> None:
        # T163: the six T149 icon SVGs are on main with their draft rows; the gate
        # checks them against the real tree (PNG exports pending T161, draft ok)
        icon_check.GAME_DIR = icon_check.REPO_ROOT / "game"
        problems, count = icon_check.check_manifest()
        self.assertEqual(problems, [])
        # 10 icons + 3 frames (T184) + 22 icons, 5 widgets, 1 card back +
        # 4 rarity pips (T194) + 8 icons, 6 map, 6 relics (T204) = 65 ui.* rows
        self.assertGreaterEqual(count, 65)  # grows as icon rows are registered


if __name__ == "__main__":
    unittest.main()
