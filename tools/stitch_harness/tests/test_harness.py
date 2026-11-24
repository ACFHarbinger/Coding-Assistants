"""Unit tests for the GPU-free stitch/extractor harness. Standard library only."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from stitch_harness.cases import ExtractorReport, HarnessError, StitchReport
from stitch_harness.cli import main as harness_main
from stitch_harness.ci import run_self_check
from stitch_harness.frozen import SCHEMA_FROZEN, load_frozen
from stitch_harness.gates import (
    DUPLICATION_NCC_MIN,
    GHOST_CORR_MIN,
    SEAM_LEVEL_MIN,
    TORN_SHIFT_MIN_PX,
    beats_baseline,
    duplication_score,
    ghost_correlation,
    score_extractor,
    score_stitch,
    seam_step_score,
    torn_shift_px,
)
from stitch_harness.generator import CASE_IDS, generate
from stitch_harness.image import read_png, write_png
from stitch_harness.known_bad import KNOWN_BAD, materialize
from stitch_harness.mutations import duplicate_torso, periodic_ghost, seam_step, tear_face
from stitch_harness.ratings import latest, load_ratings, lookup
from stitch_harness.reference import naive_hold_extractor, oracle_extractor, oracle_stitch, zero_stitch
from stitch_harness.store import write_suite


class GeneratorTests(unittest.TestCase):
    def test_suite_covers_the_amendment_and_the_issue_list(self) -> None:
        self.assertEqual(
            CASE_IDS,
            (
                "flat_pan",
                "zoom",
                "moving_foreground",
                "subpixel_pan",
                "compression_noise",
                "extractor_quality",
            ),
        )

    def test_flat_pan_is_half_pixel_and_deterministic(self) -> None:
        first = generate("flat_pan")
        second = generate("flat_pan")
        self.assertEqual(write_png(first.frames[4].image), write_png(second.frames[4].image))
        self.assertEqual(first.frames[0].truth.camera.tx, 0.0)
        self.assertEqual(first.frames[1].truth.camera.tx, 0.5)
        self.assertEqual(first.frames[0].truth.camera.scale, 1.0)
        self.assertTrue(all(frame.truth.label == "pan_static" for frame in first.frames))

    def test_zoom_scale_and_moving_foreground_drawings(self) -> None:
        zoom = generate("zoom")
        self.assertEqual(zoom.frames[0].truth.camera.scale, 1.0)
        self.assertAlmostEqual(zoom.frames[7].truth.camera.scale, 1.28)
        self.assertEqual(zoom.frames[7].truth.camera.tx, 0.0)

        moving = generate("moving_foreground")
        self.assertEqual(moving.frames[2].truth.drawing, 0)
        self.assertEqual(moving.frames[3].truth.label, "pose_change")
        self.assertEqual(moving.frames[3].truth.drawing, 1)
        self.assertEqual(moving.frames[6].truth.label, "pose_change")
        self.assertEqual(moving.frames[4].truth.camera.tx, 5.0)
        self.assertIsNotNone(moving.face_box)
        self.assertIsNotNone(moving.torso_box)
        # Screen-fixed figure: the foreground box does not follow the camera.
        self.assertEqual(moving.frames[0].truth.foreground_box, moving.frames[7].truth.foreground_box)

    def test_subpixel_is_not_an_integer_step(self) -> None:
        case = generate("subpixel_pan")
        step = case.frames[1].truth.camera
        self.assertNotEqual(step.tx, round(step.tx))
        self.assertNotEqual(step.ty, round(step.ty))

    def test_compression_quantizes_pixels_and_keeps_poses(self) -> None:
        case = generate("compression_noise")
        self.assertEqual(case.frames[5].truth.camera.tx, 5.0)
        self.assertEqual(case.degraded, ("block_quantize_8",))
        image = case.frames[3].image
        block = 8
        for by in range(0, image.height, block):
            for bx in range(0, image.width, block):
                color = image.get(bx, by)
                for y in range(by, min(image.height, by + block)):
                    for x in range(bx, min(image.width, bx + block)):
                        self.assertEqual(image.get(x, y), color)

    def test_extractor_quality_flags(self) -> None:
        case = generate("extractor_quality")
        self.assertEqual(case.frames[2].truth.flags, ("blur",))
        self.assertEqual(case.frames[4].truth.flags, ("border",))
        self.assertEqual(case.frames[6].truth.flags, ("subtitle",))
        self.assertEqual(case.frames[0].truth.t_end, 1 / 24)

    def test_png_roundtrip_and_suite_write(self) -> None:
        case = generate("flat_pan")
        self.assertEqual(read_png(write_png(case.frames[0].image)).rgb, case.frames[0].image.rgb)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root, (case,))
            stored = json.loads((root / "flat_pan" / "gt.json").read_text(encoding="utf-8"))
            self.assertEqual(stored["schema"], "rp-synth-case@1")
            self.assertEqual(stored["frames"][2]["camera"]["tx"], 1.0)
            self.assertTrue((root / "flat_pan" / "frames" / "000.png").is_file())


class GateTests(unittest.TestCase):
    def test_oracle_passes_and_zero_fails(self) -> None:
        for case_id in ("flat_pan", "zoom", "subpixel_pan", "moving_foreground"):
            case = generate(case_id)
            oracle = score_stitch(case, oracle_stitch(case), case.frames[0].image)
            self.assertTrue(oracle.passed, oracle.to_dict())
            self.assertEqual(oracle.translation_rmse, 0.0)
            zero = score_stitch(case, zero_stitch(case))
            self.assertFalse(zero.passed, case_id)

    def test_clean_figure_does_not_trip_structural_vetoes(self) -> None:
        case = generate("moving_foreground")
        image = case.frames[0].image
        assert case.torso_box is not None and case.face_box is not None
        self.assertLess(duplication_score(image, case.torso_box), DUPLICATION_NCC_MIN, "clean duplication")
        self.assertLess(torn_shift_px(image, case.face_box), TORN_SHIFT_MIN_PX, "clean tear")
        self.assertLess(seam_step_score(image), SEAM_LEVEL_MIN, "clean seam")
        self.assertLess(ghost_correlation(image), GHOST_CORR_MIN, "clean ghost")

    def test_mutations_fire_their_vetoes(self) -> None:
        case = generate("moving_foreground")
        clean = case.frames[0].image
        assert case.torso_box is not None and case.face_box is not None
        duplicated = duplicate_torso(clean, case.torso_box)
        torn = tear_face(clean, case.face_box)
        flat = generate("flat_pan").frames[0].image
        stepped = seam_step(flat)
        ghosted = periodic_ghost(clean)
        self.assertGreaterEqual(duplication_score(duplicated, case.torso_box), DUPLICATION_NCC_MIN)
        self.assertGreaterEqual(torn_shift_px(torn, case.face_box), TORN_SHIFT_MIN_PX)
        self.assertLess(seam_step_score(flat), SEAM_LEVEL_MIN)
        self.assertGreaterEqual(seam_step_score(stepped), SEAM_LEVEL_MIN)
        self.assertGreaterEqual(ghost_correlation(ghosted), GHOST_CORR_MIN)

    def test_block_quantized_frame_does_not_trip_ghost_veto(self) -> None:
        # #162 regression: a raw block-quantized frame has a periodic edge
        # profile at multiples of the block size. Without the exclusion the
        # ghost veto false-fires (measured 0.898); with it the same pixels pass.
        case = generate("compression_noise")
        raw = case.frames[0].image
        self.assertGreaterEqual(ghost_correlation(raw), GHOST_CORR_MIN, "quantization periodicity would false-fire")
        self.assertLess(
            ghost_correlation(raw, exclude_block=8),
            GHOST_CORR_MIN,
            "block-multiple lags must be excluded for quantized content",
        )
        scored = score_stitch(case, oracle_stitch(case), raw)
        self.assertNotIn("periodic_ghost", scored.failed_vetoes)
        self.assertTrue(scored.passed, scored.to_dict())

    def test_seam_veto_fires_on_wide_panorama_like_images(self) -> None:
        # #162 regression: the old per-pixel stability detector missed seams on
        # textured, wider-than-frame panoramas. Tile a textured frame into a
        # 2x-wide stand-in and check the windowed detector both ways.
        from stitch_harness.image import blank, from_buffer, put

        case = generate("subpixel_pan")
        frame = case.frames[0].image
        wide = blank(frame.width * 2, frame.height, (0, 0, 0))
        buf = bytearray(wide.rgb)
        for y in range(frame.height):
            for x in range(frame.width):
                put(buf, wide.width, x, y, frame.get(x, y))
                put(buf, wide.width, x + frame.width, y, frame.get(x, y))
        wide = from_buffer(wide.width, wide.height, buf)
        self.assertLess(seam_step_score(wide), SEAM_LEVEL_MIN, "clean wide image")
        self.assertGreaterEqual(seam_step_score(seam_step(wide)), SEAM_LEVEL_MIN, "cut wide image")
        # A narrow full-height pole must stay under the bar on its own.
        flat = generate("flat_pan").frames[0].image
        self.assertLess(seam_step_score(flat), SEAM_LEVEL_MIN, "pole is not a seam")

    def test_perfect_poses_still_fail_a_duplicated_torso(self) -> None:
        case = generate("moving_foreground")
        assert case.torso_box is not None
        mutated = duplicate_torso(case.frames[0].image, case.torso_box)
        scored = score_stitch(case, oracle_stitch(case), mutated)
        self.assertIn("duplication", scored.failed_vetoes)
        self.assertFalse(scored.passed)
        self.assertEqual(scored.translation_rmse, 0.0)

    def test_owner_score_decides_and_keeps_vetoes_advisory(self) -> None:
        case = generate("moving_foreground")
        assert case.torso_box is not None
        mutated = duplicate_torso(case.frames[0].image, case.torso_box)
        scored = score_stitch(case, oracle_stitch(case), mutated, human_score=4)
        self.assertTrue(scored.passed)
        self.assertIn("duplication", scored.failed_vetoes)
        veto = next(gate for gate in scored.gates if gate.name == "duplication")
        self.assertTrue(veto.advisory)
        self.assertFalse(veto.passed)
        rejected = score_stitch(case, oracle_stitch(case), human_score=1)
        self.assertFalse(rejected.passed)
        self.assertEqual(rejected.human_score, 1)

    def test_beats_baseline_human_and_geometric(self) -> None:
        case = generate("zoom")
        oracle = score_stitch(case, oracle_stitch(case))
        zero = score_stitch(case, zero_stitch(case))
        self.assertTrue(beats_baseline(oracle, zero))
        self.assertFalse(beats_baseline(zero, oracle))
        tied_high = score_stitch(case, zero_stitch(case), human_score=3)
        tied_low = score_stitch(case, oracle_stitch(case), human_score=3)
        self.assertFalse(beats_baseline(tied_high, tied_low))
        better_eye = score_stitch(case, zero_stitch(case), human_score=4)
        worse_eye = score_stitch(case, oracle_stitch(case), human_score=2)
        self.assertTrue(beats_baseline(better_eye, worse_eye))

    def test_bad_report_schema(self) -> None:
        with self.assertRaises(HarnessError):
            StitchReport.from_dict({"schema": "nope", "case_id": "flat_pan", "method": "x", "poses": []})


class ExtractorTests(unittest.TestCase):
    def test_oracle_passes_and_naive_hold_fails(self) -> None:
        moving = generate("moving_foreground")
        self.assertTrue(score_extractor(moving, oracle_extractor(moving)).passed)
        naive = score_extractor(moving, naive_hold_extractor(moving))
        self.assertFalse(naive.passed)
        recall = next(gate for gate in naive.gates if gate.name == "pose_change_recall")
        self.assertEqual(recall.value, 0.0)

        quality = generate("extractor_quality")
        self.assertTrue(score_extractor(quality, oracle_extractor(quality)).passed)
        blind = score_extractor(quality, naive_hold_extractor(quality))
        flag = next(gate for gate in blind.gates if gate.name == "quality_flag_recall")
        self.assertEqual(flag.value, 0.0)

    def test_report_requires_times_and_parent(self) -> None:
        with self.assertRaises(HarnessError):
            ExtractorReport.from_dict(
                {
                    "schema": "rp-extractor-report@1",
                    "case_id": "flat_pan",
                    "method": "x",
                    "parent_video_id": "",
                    "frames": [
                        {
                            "index": 0,
                            "t_start": 0,
                            "t_end": 0.1,
                            "label": "hold",
                            "hold_id": 0,
                        }
                    ],
                }
            )


class RatingsTests(unittest.TestCase):
    def test_inspect_jsonl_newest_score_wins(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "verdicts.jsonl"
            path.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "ts": 10,
                                "root": "concepts",
                                "path": "stitch/flat_pan/candidate.png",
                                "verdict": "maybe",
                                "score": 2,
                                "note": "early",
                                "watched_all": False,
                            }
                        ),
                        json.dumps(
                            {
                                "ts": 20,
                                "root": "concepts",
                                "path": "stitch/flat_pan/candidate.png",
                                "verdict": "keep",
                                "score": 4,
                                "note": "later",
                                "watched_all": True,
                            }
                        ),
                        json.dumps(
                            {
                                "ts": 5,
                                "path": "stitch/zoom/baseline.png",
                                "verdict": "reject",
                                "score": 0,
                                "note": "",
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            rows = load_ratings(path)
            chosen = lookup(rows, "flat_pan", "candidate")
            assert chosen is not None
            self.assertEqual(chosen.score, 4)
            self.assertEqual(chosen.verdict, "keep")
            baseline = lookup(rows, "zoom", "baseline")
            assert baseline is not None
            self.assertEqual(baseline.score, 0)
            self.assertEqual(len(latest(rows)), 2)

    def test_compact_json_and_rejected_score(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ratings.json"
            path.write_text(
                json.dumps(
                    {
                        "schema": "rp-stitch-ratings@1",
                        "ratings": [
                            {"case_id": "zoom", "score": 3, "side": "candidate", "verdict": "keep"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            row = lookup(load_ratings(path), "zoom")
            assert row is not None
            self.assertEqual(row.score, 3)
            path.write_text(
                json.dumps({"schema": "rp-stitch-ratings@1", "ratings": [{"case_id": "zoom", "score": 5}]}),
                encoding="utf-8",
            )
            with self.assertRaises(HarnessError):
                load_ratings(path)

    def test_missing_score_does_not_become_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "verdicts.jsonl"
            path.write_text(
                json.dumps({"path": "stitch/flat_pan/candidate.png", "verdict": "keep", "note": "unscored"})
                + "\n",
                encoding="utf-8",
            )
            row = lookup(load_ratings(path), "flat_pan")
            assert row is not None
            self.assertIsNone(row.score)


class KnownBadAndFrozenTests(unittest.TestCase):
    def test_catalogue_is_a_synthetic_stand_in(self) -> None:
        ids = tuple(spec.case_id for spec in KNOWN_BAD)
        self.assertEqual(ids, ("duplicated_torso", "torn_face"))
        for spec in KNOWN_BAD:
            item = materialize(spec)
            self.assertFalse(item.using_owner_clip)
            self.assertEqual(item.source, "synthetic_stand_in")
            scored = score_stitch(
                item.synthetic,
                oracle_stitch(item.synthetic),
                item.image,
                face_box=item.face_box,
                torso_box=item.torso_box,
            )
            self.assertIn(spec.expects_veto, scored.failed_vetoes)
            self.assertFalse(scored.passed)

    def test_owner_png_is_loaded_without_borrowing_synthetic_boxes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "duplicated-torso"
            folder.mkdir()
            image = generate("flat_pan").frames[0].image
            (folder / "failure.png").write_bytes(write_png(image))
            item = materialize(KNOWN_BAD[0], owner_root=root)
            self.assertTrue(item.using_owner_clip)
            self.assertIsNone(item.face_box)
            self.assertIsNone(item.torso_box)
            self.assertEqual(item.image.rgb, image.rgb)

    def test_missing_frozen_root_is_not_a_suite(self) -> None:
        status = load_frozen(Path("/nonexistent/rogue-play-stitch-frozen"))
        self.assertFalse(status.available)
        self.assertFalse(status.complete)

    def test_frozen_manifest_requires_the_three_amendment_kinds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "clips" / "pan"
            clip.mkdir(parents=True)
            (clip / "note.txt").write_text("frozen before tuning\n", encoding="utf-8")
            (root / "ratings").mkdir()
            (root / "ratings" / "verdicts.jsonl").write_text("", encoding="utf-8")
            (root / "manifest.json").write_text(
                json.dumps(
                    {
                        "schema": SCHEMA_FROZEN,
                        "frozen_on": "2026-11-24",
                        "clips": [
                            {
                                "id": "flat-bg-pan-01",
                                "kind": "flat_background_pan",
                                "path": "clips/pan",
                            }
                        ],
                        "ratings": "ratings/verdicts.jsonl",
                    }
                ),
                encoding="utf-8",
            )
            partial = load_frozen(root)
            self.assertTrue(partial.available)
            self.assertFalse(partial.complete)
            self.assertIn("zoom", partial.missing_kinds)
            self.assertIn("moving_foreground", partial.missing_kinds)

            for kind, name in (
                ("zoom", "zoom"),
                ("moving_foreground", "mover"),
            ):
                path = root / "clips" / name
                path.mkdir()
                partial_clips = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
                partial_clips["clips"].append({"id": name, "kind": kind, "path": f"clips/{name}"})
                (root / "manifest.json").write_text(json.dumps(partial_clips), encoding="utf-8")
            complete = load_frozen(root)
            self.assertTrue(complete.complete, complete.to_dict())
            self.assertEqual(complete.frozen_on, "2026-11-24")
            self.assertTrue(complete.ratings_present)


class SelfCheckTests(unittest.TestCase):
    def test_self_check_is_clean(self) -> None:
        self.assertEqual(run_self_check(), [])

    def test_score_cli_accepts_an_oracle_report(self) -> None:
        case = generate("flat_pan")
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            report.write_text(json.dumps(oracle_stitch(case).to_dict()), encoding="utf-8")
            code = harness_main(["score", "--case", "flat_pan", "--report", str(report)])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
