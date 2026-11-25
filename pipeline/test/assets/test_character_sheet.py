"""character_sheet.py turns a character sheet plus shared presets into run_batch prompts."""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import character_sheet  # noqa: E402

run_batch = character_sheet.run_batch

try:
    import PIL  # noqa: F401

    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False


def _compiles(prompt):
    ctx = run_batch.Context()
    run_batch.validate_prompt(ctx, prompt)
    graph = run_batch.build_graph(ctx, prompt) if not ctx.errors else {}
    return ctx.errors, graph


class CharacterSheetTests(unittest.TestCase):
    def test_every_sheet_compiles_plain_and_with_every_expression(self):
        sheets = sorted(
            p.stem for p in character_sheet.SHEETS_DIR.glob("*.json") if not p.name.startswith("_")
        )
        self.assertIn("character-1", sheets)
        for name in sheets:
            sheet = character_sheet.load_sheet(name)
            self.assertTrue((run_batch.GAME_DIR / sheet["lock"]).is_file(), name)
            for expression in (None, *sheet["expressions"]):
                errors, graph = _compiles(character_sheet.build_prompt(sheet, expression))
                self.assertEqual(errors, [], f"{name} {expression}")
                prompt = character_sheet.build_prompt(sheet, expression)
                stage_on = prompt["stages"].get("free_face", False)
                self.assertEqual("free_face.freed" in graph, stage_on, f"{name} {expression}")
                if expression is None:
                    self.assertFalse(stage_on)

    def test_expression_replaces_its_slot_and_keeps_the_rest(self):
        sheet = character_sheet.load_sheet("character-1")
        plain = character_sheet.build_prompt(sheet)
        teasing = character_sheet.build_prompt(sheet, "teasing", seed=7)
        self.assertIn("expressionless", plain["positive"])
        self.assertNotIn("expressionless", teasing["positive"])
        self.assertIn("half-closed_eyes", teasing["positive"])
        self.assertIn(sheet["tags"]["outfit"], teasing["positive"])
        self.assertEqual(teasing["face_denoise"], 0.6)
        self.assertEqual(teasing["asset_id"], "character-1_teasing_seed7")

    def test_pose_tags_come_before_expression_and_outfit(self):
        sheet = character_sheet.load_sheet("character-1")
        positive = character_sheet.build_prompt(sheet)["positive"]
        self.assertLess(
            positive.index(sheet["tags"]["pose"]), positive.index(sheet["tags"]["expression"])
        )

    def test_face_pass_reads_face_slots_only(self):
        sheet = character_sheet.load_sheet("character-1")
        prompt = character_sheet.build_prompt(sheet, "teasing")
        self.assertIn(sheet["tags"]["head"], prompt["face_positive"])
        self.assertNotIn("heart_buckle", prompt["face_positive"])
        errors, graph = _compiles(prompt)
        self.assertEqual(errors, [])
        self.assertEqual(graph["face_detail.detail"]["inputs"]["positive"], ["base.face_pos", 0])
        self.assertTrue(graph["base.face_pos"]["inputs"]["text"].endswith(prompt["face_positive"]))
        self.assertNotIn("heart_buckle", graph["base.face_pos"]["inputs"]["text"])

    def test_eyes_closed_drops_the_eye_colour(self):
        sheet = character_sheet.load_sheet("character-3")
        self.assertIn("pink_eyes", character_sheet.build_prompt(sheet)["positive"])
        self.assertNotIn(
            "pink_eyes", character_sheet.build_prompt(sheet, "eyes_closed")["positive"]
        )

    def test_recolour_ignore_joins_the_pose_area_and_spares_drift(self):
        sheet = {"recolour_ignore": [[0.0, 0.0, 0.5, 0.5]], "poses": {}}
        self.assertEqual(character_sheet.ignore_boxes(sheet), [[0.0, 0.0, 0.5, 0.5]])
        self.assertIsNone(character_sheet.ignore_boxes({"poses": {}}))
        # a cell inside the box is ignored by the drift mean, one outside is not
        grid = (27, 36)
        self.assertTrue(character_sheet._ignored((1, 1), grid, [[0.0, 0.0, 0.5, 0.5]]))
        self.assertFalse(character_sheet._ignored((20, 30), grid, [[0.0, 0.0, 0.5, 0.5]]))

    def test_sheet_settings_override_the_presets(self):
        self.assertEqual(
            character_sheet.build_prompt(character_sheet.load_sheet("character-1"))[
                "face_top_trim"
            ],
            64,
        )
        self.assertNotIn(
            "face_top_trim", character_sheet.build_prompt(character_sheet.load_sheet("character-2"))
        )

    def test_choices_expand_none_and_all(self):
        self.assertEqual(character_sheet.choices(None, {"a": 1}), [None])
        self.assertEqual(character_sheet.choices("none,all", {"b": 1, "a": 1}), [None, "a", "b"])

    def test_skip_expressions_drops_the_shared_ones_and_keeps_its_own(self):
        sheet = character_sheet.load_sheet("ember-retort-still")
        self.assertEqual(sheet["expressions"], {})

    def test_caller_overrides_win(self):
        sheet = character_sheet.load_sheet("character-1")
        prompt = character_sheet.build_prompt(
            sheet,
            "teasing",
            overrides={"denoise": 0.25, "stages": {"ink": False}},
            tags={"scene": "full_body, night"},
        )
        self.assertEqual(prompt["denoise"], 0.25)
        self.assertEqual(prompt["stages"], {"free_face": True, "ink": False})
        self.assertIn("full_body, night", prompt["positive"])

    @unittest.skipUnless(HAVE_PIL, "pose images need Pillow")
    def test_pose_draws_its_images_and_turns_repose_on(self):
        sheet = character_sheet.load_sheet("character-1")
        with tempfile.TemporaryDirectory() as work:
            prompt = character_sheet.build_prompt(sheet, "smile", "hand_on_hip", work_dir=work)
            self.assertTrue(Path(prompt["pose_image"]).is_file())
            self.assertTrue(Path(prompt["pose_mask"]).is_file())
            errors, graph = _compiles(prompt)
        self.assertEqual(errors, [])
        self.assertIn("repose.reposed", graph)
        self.assertIn("hand_on_own_hip", prompt["positive"])
        self.assertNotIn("arms_at_sides", prompt["positive"])

    def test_character_3_keeps_the_face_pass_gentle_for_the_crop_in_her_mouth(self):
        sheet = character_sheet.load_sheet("character-3")
        smile = character_sheet.build_prompt(sheet, "smile")
        self.assertFalse(smile["stages"]["free_face"])
        self.assertEqual(smile["face_denoise"], 0.35)
        self.assertIn("smile", smile["positive"])  # the shared preset's tags survive the merge
        closed = character_sheet.build_prompt(sheet, "eyes_closed")
        self.assertTrue(closed["stages"]["free_face"])
        self.assertEqual(closed["free_face_shrink"], 0.1875)

    def test_a_pose_can_repaint_several_boxes(self):
        sheet = {
            "skeleton": {"scale": 1.0, "offset": [0, 0]},
            "settings": {"width": 100, "height": 200},
        }
        sheet["poses"] = {"p": {"area": [10, 20, 30, 40], "more_areas": [[60, 100, 80, 120]]}}
        self.assertEqual(len(character_sheet.area_boxes(sheet["poses"]["p"])), 2)
        self.assertEqual(len(character_sheet.area_fractions(sheet, "p")), 2)
        if HAVE_PIL:
            mask = character_sheet.draw_area(
                sheet, character_sheet.area_boxes(sheet["poses"]["p"]), (100, 200)
            )
            self.assertEqual(mask.getpixel((20, 30)), (255, 255, 255))
            self.assertEqual(mask.getpixel((70, 110)), (255, 255, 255))
            self.assertEqual(mask.getpixel((45, 70)), (0, 0, 0))

    def test_a_sheet_can_skip_shared_poses_but_keeps_its_own(self):
        seated = character_sheet.load_sheet("character-2")
        self.assertIn("left_hand_to_face", seated["poses"])
        self.assertNotIn("hand_on_hip", seated["poses"])
        standing = character_sheet.load_sheet("character-1")
        self.assertIn("hand_on_hip", standing["poses"])

    def test_a_sheet_entry_changes_only_what_it_names_of_a_shared_one(self):
        shared = {"smile": {"tags": {"expression": "smile"}, "stages": {"free_face": True}, "x": 1}}
        own = {"smile": {"stages": {"free_face": False}, "x": 2}, "mine": {"tags": {"pose": "a"}}}
        merged = character_sheet.merge_patches(shared, own)
        self.assertEqual(
            merged["smile"],
            {"tags": {"expression": "smile"}, "stages": {"free_face": False}, "x": 2},
        )
        self.assertEqual(merged["mine"], {"tags": {"pose": "a"}})
        self.assertEqual(shared["smile"]["stages"], {"free_face": True})  # inputs untouched

    def test_area_follows_the_skeleton_fit(self):
        sheet = {"skeleton": {"scale": 0.5, "offset": [10, -20]}}
        self.assertEqual(character_sheet.fit_point(sheet, (100, 200)), (60.0, 80.0))

    def test_pose_without_a_skeleton_fit_is_refused(self):
        sheet = character_sheet.load_sheet("character-2")
        sheet.pop("skeleton", None)
        with self.assertRaises(SystemExit):
            character_sheet.build_prompt(sheet, pose="hand_on_hip")

    def test_face_only_fit_matches_the_hand_fits_of_seated_figures(self):
        # face boxes and hand-set fits recorded for Characters 2 and 3 (Character 1: 139 px wide)
        c1 = character_sheet.fit_from_face((300, 60, 439, 240))
        self.assertAlmostEqual(c1["scale"], 0.94, places=2)
        c2 = character_sheet.fit_from_face((314, 51, 510, 256))
        self.assertAlmostEqual(c2["scale"], 1.3, delta=0.05)
        self.assertAlmostEqual(c2["offset"][0], -139, delta=35)
        self.assertAlmostEqual(c2["offset"][1], -135, delta=40)
        c3 = character_sheet.fit_from_face((255, 75, 430, 245))
        self.assertAlmostEqual(c3["scale"], 1.15, delta=0.05)
        self.assertAlmostEqual(c3["offset"][1], -84, delta=35)


class SmearCheckTests(unittest.TestCase):
    def test_smeared_needs_a_solid_block(self):
        self.assertFalse(character_sheet.smeared([(0, 0), (1, 0), (0, 1)]))
        self.assertFalse(character_sheet.smeared([(0, 0), (2, 2), (5, 7)]))
        self.assertTrue(character_sheet.smeared([(4, 1), (5, 1), (4, 2), (5, 2), (9, 9)]))

    @unittest.skipUnless(HAVE_PIL, "the detail check needs Pillow")
    def test_soft_cells_finds_a_wiped_patch_and_ignores_a_copy(self):
        import random

        from PIL import Image

        rng = random.Random(1)
        lock = Image.new("L", (288, 384))
        lock.putdata([rng.randrange(256) for _ in range(288 * 384)])
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "lock.png"), Path(tmp, "wiped.png")
            lock.save(a)
            wiped = lock.copy()
            wiped.paste(128, (96, 24, 144, 72))  # a flat 2x2-cell patch at (4..5, 1..2)
            wiped.save(b)
            self.assertEqual(character_sheet.soft_cells(a, a), [])
            cells = character_sheet.soft_cells(a, b)
            self.assertTrue(character_sheet.smeared(cells))
            self.assertEqual(sorted(cells), [(4, 1), (4, 2), (5, 1), (5, 2)])
            # a region that excludes the patch (fractions of the picture) hides it
            far = (0.6, 0.6, 1.0, 1.0)
            self.assertEqual(character_sheet.soft_cells(a, b, region=far), [])
            near = (0.3, 0.05, 0.5, 0.2)
            self.assertEqual(len(character_sheet.soft_cells(a, b, region=near)), 4)


@unittest.skipUnless(HAVE_PIL, "the colour check needs Pillow")
class ColourPatchTests(unittest.TestCase):
    def test_a_recoloured_block_is_found_unless_it_is_in_an_ignored_area(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "lock.png"), Path(tmp, "boots.png")
            lock = Image.new("RGB", (270, 360), (120, 40, 40))
            lock.save(a)
            changed = lock.copy()
            changed.paste((90, 70, 40), (100, 200, 140, 250))  # red boots turned brown
            changed.save(b)
            self.assertEqual(character_sheet.colour_patches(a, a), [])
            cells = character_sheet.colour_patches(a, b)
            self.assertGreaterEqual(len(cells), 4)
            self.assertEqual(character_sheet.colour_patches(a, b, ignore=(0.3, 0.5, 0.6, 0.8)), [])
            self.assertEqual(
                character_sheet.colour_patches(a, b, ignore=(0.7, 0.0, 1.0, 0.3)), cells
            )
            # a list of boxes works too: one elsewhere, one over the boots
            two = [(0.7, 0.0, 1.0, 0.3), (0.3, 0.5, 0.6, 0.8)]
            self.assertEqual(character_sheet.colour_patches(a, b, ignore=two), [])
            rows = character_sheet.report_rows(a, [b])
            self.assertEqual(rows[0]["render"], "boots")
            self.assertTrue(rows[0]["recoloured"])
            self.assertFalse(rows[0]["smeared"])
            self.assertFalse(rows[0]["ok"])
            lines, ok = character_sheet.report(a, [b])
            self.assertFalse(ok)
            self.assertIn("RECOLOURED", lines[1])


@unittest.skipUnless(HAVE_PIL, "the colour check needs Pillow")
class ChromaPatchTests(unittest.TestCase):
    def test_vivid_boots_gone_muted_are_found_but_a_darker_copy_is_not(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            a, muted, dark = (Path(tmp, n) for n in ("lock.png", "muted.png", "dark.png"))
            lock = Image.new("RGB", (540, 720), (20, 20, 20))
            lock.paste((150, 15, 15), (200, 400, 280, 520))  # deep vivid red boots
            lock.save(a)
            changed = lock.copy()
            changed.paste((90, 45, 40), (200, 400, 280, 520))  # same hue, muted brown
            changed.save(muted)
            darker = lock.copy()
            darker.paste((120, 12, 12), (200, 400, 280, 520))  # darker but as vivid
            darker.save(dark)
            self.assertEqual(character_sheet.chroma_patches(a, a), [])
            self.assertGreaterEqual(len(character_sheet.chroma_patches(a, muted)), 4)
            self.assertEqual(character_sheet.chroma_patches(a, dark), [])
            skip = (0.3, 0.5, 0.7, 0.8)
            self.assertEqual(character_sheet.chroma_patches(a, muted, ignore=skip), [])
            rows = character_sheet.report_rows(a, [muted])
            self.assertTrue(rows[0]["desaturated"])
            self.assertFalse(rows[0]["ok"])
            lines, ok = character_sheet.report(a, [muted])
            self.assertIn("DESATURATED", lines[1])
            self.assertFalse(ok)


@unittest.skipUnless(HAVE_PIL, "the report needs Pillow")
class ReportTests(unittest.TestCase):
    def test_report_passes_a_copy_and_fails_drift_and_smear(self):
        import random

        from PIL import Image

        rng = random.Random(2)
        lock = Image.new("RGB", (288, 384))
        lock.putdata([(rng.randrange(256),) * 3 for _ in range(288 * 384)])
        with tempfile.TemporaryDirectory() as tmp:
            a, same, dark, wiped = (
                Path(tmp, f"{n}.png") for n in ("lock", "same", "dark", "wiped")
            )
            lock.save(a)
            lock.save(same)
            lock.point([v // 3 for v in range(256)] * 3).save(dark)
            blob = lock.copy()
            blob.paste((128, 128, 128), (96, 24, 144, 72))
            blob.save(wiped)
            lines, ok = character_sheet.report(a, [same], max_drift=6)
            self.assertTrue(ok)
            self.assertEqual(lines[-1], "PASS")
            lines, ok = character_sheet.report(a, [same, dark, wiped], max_drift=6)
            self.assertFalse(ok)
            self.assertIn("drift over 6", lines[2])
            self.assertIn("SMEARED", lines[3])
            self.assertEqual(lines[-1], "FAIL")


class SheetPathTests(unittest.TestCase):
    def test_a_name_and_a_json_path_resolve_to_the_same_kind_of_file(self):
        self.assertEqual(
            character_sheet.sheet_path("character-1"),
            character_sheet.SHEETS_DIR / "character-1.json",
        )
        self.assertEqual(character_sheet.sheet_path("/x/y/s.json"), Path("/x/y/s.json"))


class FitEstimateTests(unittest.TestCase):
    def test_face_box_and_bottom_reproduce_the_hand_set_fit(self):
        fit = character_sheet.fit_from_boxes((375, 75, 514, 213), 1143)  # Character 1's lock
        self.assertAlmostEqual(fit["scale"], 0.94, places=2)
        self.assertLessEqual(abs(fit["offset"][0] - 54), 1)
        self.assertLessEqual(abs(fit["offset"][1] - -37), 1)

    def test_a_bigger_figure_gets_a_bigger_scale_and_a_moved_head(self):
        small = character_sheet.fit_from_boxes((400, 100, 500, 200), 900)
        large = character_sheet.fit_from_boxes((400, 100, 500, 200), 1100)
        self.assertGreater(large["scale"], small["scale"])
        head_x = character_sheet.SKELETON_NOSE[0] * large["scale"] + large["offset"][0]
        self.assertAlmostEqual(head_x, 450, delta=1)

    @unittest.skipUnless(HAVE_PIL, "needs Pillow")
    def test_figure_bottom_on_a_plain_and_a_busy_background(self):
        import random

        from PIL import Image

        plain = Image.new("RGB", (200, 300))
        plain.paste((255, 255, 255), (80, 20, 120, 250))
        self.assertEqual(character_sheet.figure_bottom(plain), 249)
        rng = random.Random(3)
        busy = Image.new("RGB", (200, 300))
        busy.putdata([(rng.randrange(256),) * 3 for _ in range(200 * 300)])
        with self.assertRaises(ValueError):
            character_sheet.figure_bottom(busy)

    @unittest.skipUnless(HAVE_PIL, "needs Pillow")
    def test_figure_bottom_ignores_floor_props_outside_the_column_band(self):
        from PIL import Image

        scene = Image.new("RGB", (200, 300))
        scene.paste((255, 255, 255), (80, 20, 120, 250))  # the figure
        scene.paste((255, 255, 255), (10, 200, 50, 290))  # a prop lower than the soles
        self.assertEqual(character_sheet.figure_bottom(scene), 289)
        self.assertEqual(character_sheet.figure_bottom(scene, columns=(60, 140)), 249)


class RenderCheckedTests(unittest.TestCase):
    def _run(self, verdicts, retries=2, recoloured=None, drifts=None, max_drift=None):
        calls, seeds = [], []
        originals = (
            character_sheet.render,
            character_sheet.soft_cells,
            character_sheet.smeared,
            character_sheet.colour_patches,
            character_sheet.chroma_patches,
            character_sheet.colour_drift,
        )
        results = iter(verdicts)
        drift_values = iter(drifts or [])
        colours = iter(recoloured or [])

        def fake_render(prompt, out_dir, base_url):
            seeds.append(prompt["seed"])
            dest = out_dir / f"r{len(seeds)}.png"
            dest.write_bytes(b"x")
            return dest

        character_sheet.render = fake_render
        character_sheet.soft_cells = lambda lock, path, region=None: calls.append(path)
        character_sheet.smeared = lambda cells: next(results)
        character_sheet.colour_patches = lambda lock, path, ignore=None: next(colours)
        character_sheet.chroma_patches = lambda lock, path, ignore=None: []
        character_sheet.colour_drift = lambda lock, path, ignore=None: next(drift_values)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                dest, tries = character_sheet.render_checked(
                    "lock.png",
                    lambda offset: {"seed": 5 + offset},
                    out,
                    "http://x",
                    retries,
                    colour=recoloured is not None,
                    max_drift=max_drift,
                )
                rejected = (
                    sorted(p.name for p in (out / "_rejected").glob("*"))
                    if (out / "_rejected").exists()
                    else []
                )
                return dest.name, tries, seeds, rejected
        finally:
            (
                character_sheet.render,
                character_sheet.soft_cells,
                character_sheet.smeared,
                character_sheet.colour_patches,
                character_sheet.chroma_patches,
                character_sheet.colour_drift,
            ) = originals

    @unittest.skipUnless(HAVE_PIL, "the smear check needs Pillow")
    def test_retries_with_a_bumped_seed_and_keeps_the_rejects(self):
        self.assertEqual(
            self._run([True, True, False]), ("r3.png", 2, [5, 1005, 2005], ["r1.png", "r2.png"])
        )

    @unittest.skipUnless(HAVE_PIL, "the smear check needs Pillow")
    def test_keeps_the_last_render_when_retries_run_out(self):
        self.assertEqual(self._run([True, True], retries=1), ("r2.png", 1, [5, 1005], ["r1.png"]))

    @unittest.skipUnless(HAVE_PIL, "the smear check needs Pillow")
    def test_a_recoloured_render_is_retried_too_when_asked(self):
        self.assertEqual(
            self._run([False, False], recoloured=[[(1, 1)], []]),
            ("r2.png", 1, [5, 1005], ["r1.png"]),
        )
        # the colour check is off unless asked for: the same render is kept
        self.assertEqual(self._run([False]), ("r1.png", 0, [5], []))

    @unittest.skipUnless(HAVE_PIL, "the smear check needs Pillow")
    def test_a_render_over_the_drift_limit_is_retried_when_a_limit_is_given(self):
        self.assertEqual(
            self._run([False, False], drifts=[6.5, 5.0], max_drift=6),
            ("r2.png", 1, [5, 1005], ["r1.png"]),
        )
        # no limit given: the drift is not looked at
        self.assertEqual(self._run([False]), ("r1.png", 0, [5], []))

    @unittest.skipUnless(HAVE_PIL, "the smear check needs Pillow")
    def test_a_clean_render_is_not_repeated(self):
        self.assertEqual(self._run([False]), ("r1.png", 0, [5], []))


class NewSheetTests(unittest.TestCase):
    def test_new_sheet_is_written_loads_and_is_not_overwritten(self):
        original = character_sheet.SHEETS_DIR
        with tempfile.TemporaryDirectory() as tmp:
            sheets = Path(tmp)
            (sheets / "_presets.json").write_text((original / "_presets.json").read_text())
            lock = Path(tmp, "lock.jpg")
            lock.write_bytes(b"x")
            old_game = run_batch.GAME_DIR
            character_sheet.SHEETS_DIR, run_batch.GAME_DIR = sheets, Path(tmp)
            try:
                path = character_sheet.new_sheet("character-9", "lock.jpg")
                sheet = character_sheet.load_sheet("character-9")
                self.assertEqual(sheet["lock"], "lock.jpg")
                self.assertEqual(sheet["tags"]["identity"], "")
                self.assertNotIn(
                    "style",
                    {
                        k
                        for k, v in sheet["tags"].items()
                        if v == "" and k not in sheet["tag_order"]
                    },
                )
                self.assertTrue(path.is_file())
                with self.assertRaises(SystemExit):
                    character_sheet.new_sheet("character-9", "lock.jpg")
                with self.assertRaises(SystemExit):
                    character_sheet.new_sheet("character-8", "missing.jpg")
            finally:
                character_sheet.SHEETS_DIR, run_batch.GAME_DIR = original, old_game


if __name__ == "__main__":
    unittest.main()
