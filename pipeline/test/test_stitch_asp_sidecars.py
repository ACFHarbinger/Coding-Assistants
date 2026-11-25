"""Tests for ASP Match Graph & Adjustments sidecars and re-run CLI (#205).

CPU-only, offline, zero downloads, zero writes outside TemporaryDirectory.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image as PilImage
from pipeline.src.catalog import db as catalog_db
from pipeline.src.stitch import (
    SCHEMA_ADJUSTMENTS,
    SCHEMA_MATCH_GRAPH,
    SCHEMA_POSES,
    PairAlignment,
    StitchOutput,
    build_match_graph_payload,
    load_adjustments,
    rerun_from_adjustments,
    solve_pose_graph,
)
from pipeline.src.stitch import cli as stitch_cli
from pipeline.src.stitch import job as stitch_job

_REPO_ROOT = Path(__file__).resolve().parents[2]
_REAL_ART = _REPO_ROOT / "game" / "art" / "concepts" / "cards" / "measured_cut-locked.jpg"


def _synthetic_pan_scene(width: int = 240, height: int = 120, seed: int = 205) -> np.ndarray:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width]
    r = 105 + 45 * np.sin(xx / 9.0) + 35 * np.cos(yy / 11.0)
    g = 115 + 40 * np.cos((xx + yy) / 13.0) + 30 * np.sin(xx / 5.0)
    b = 125 + 45 * np.sin((xx - yy) / 10.0) + 25 * np.cos(yy / 7.0)
    scene = np.stack([r, g, b], axis=-1)
    for _ in range(32):
        bx = int(rng.integers(0, max(1, width - 20)))
        by = int(rng.integers(0, max(1, height - 20)))
        bw = int(rng.integers(8, 22))
        bh = int(rng.integers(8, 22))
        col = rng.integers(30, 235, size=(3,)).astype(np.float64)
        scene[by : by + bh, bx : bx + bw] = col
    return np.clip(scene, 0, 255).astype(np.uint8)


def _write_pan_frames(directory: Path, shifts: tuple[int, ...] = (0, 14, 28, 42)) -> list[Path]:
    scene = _synthetic_pan_scene(240, 120, seed=205)
    paths: list[Path] = []
    for idx, x0 in enumerate(shifts):
        p = directory / f"frame_{idx:02d}.png"
        PilImage.fromarray(scene[:, x0 : x0 + 140], mode="RGB").save(p)
        paths.append(p)
    return paths


class MatchGraphSidecarTests(unittest.TestCase):
    def test_pose_graph_edge_diagnostics_flag_corrupted_outlier(self) -> None:
        # 4 frames panning +10 px each; corrupt edge (1, 2) with a +40 px spike.
        edges = [
            PairAlignment(0, 1, 10.0, 0.0, 1.0, 0.95, 20.0, 4000, 0.1, False, True),
            PairAlignment(1, 2, 50.0, 0.0, 1.0, 0.90, 18.0, 4000, 0.2, False, True),  # outlier
            PairAlignment(2, 3, 10.0, 0.0, 1.0, 0.95, 20.0, 4000, 0.1, False, True),
            PairAlignment(0, 2, 20.0, 0.0, 1.0, 0.94, 19.0, 3500, 0.1, False, True),
            PairAlignment(1, 3, 20.0, 0.0, 1.0, 0.94, 19.0, 3500, 0.1, False, True),
            PairAlignment(0, 3, 30.0, 0.0, 1.0, 0.93, 18.0, 3000, 0.1, False, True),
            PairAlignment(0, 3, 0.0, 0.0, 1.0, 0.05, 1.0, 500, 100.0, False, False),  # invalid
        ]
        res = solve_pose_graph(4, edges, anchor=0)
        self.assertEqual(len(res.edge_diagnostics), len(edges))

        dummy_rgb = np.zeros((10, 10, 3), dtype=np.uint8)
        out = StitchOutput(
            method="stitcher_v0_skip",
            mode="skip",
            poses=res,
            alignments=edges,
            anchor_rgb=dummy_rgb,
            panorama_rgb=dummy_rgb,
            panorama_origin=(0.0, 0.0),
            auto_foreground_pixels=0,
        )
        mg = build_match_graph_payload(
            out,
            input_paths=[Path(f"f{i}.png") for i in range(4)],
            output_path=Path("out_stitch1.png"),
            poses_path=Path("out_stitch1_poses.json"),
        )
        self.assertEqual(mg["schema"], SCHEMA_MATCH_GRAPH)
        self.assertEqual(mg["summary"]["adjacent_edges"], 3)
        self.assertEqual(mg["summary"]["skip_edges"], 4)
        self.assertEqual(mg["summary"]["valid_edges"], 6)
        self.assertEqual(mg["summary"]["outlier_edges"], 1)
        self.assertEqual(mg["summary"]["inlier_edges"], 5)

        corrupted = mg["edges"][1]
        self.assertEqual((corrupted["src_index"], corrupted["dst_index"]), (1, 2))
        self.assertEqual(corrupted["source"], "adjacent")
        self.assertTrue(corrupted["valid"])
        self.assertFalse(corrupted["inlier"])
        self.assertGreater(corrupted["residual_px"], 20.0)

        invalid = mg["edges"][-1]
        self.assertFalse(invalid["valid"])
        self.assertFalse(invalid["inlier"])
        self.assertIsNone(invalid["residual_px"])

    def test_job_writes_match_graph_and_adjustments_for_skip_and_adjacent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = _write_pan_frames(d)
            out_dir = d / "out"

            res_skip = stitch_job.run(
                {
                    "inputs": [str(p) for p in frames],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "skip",
                    "out_dir": str(out_dir),
                    "stem": "pan",
                    "catalog": False,
                }
            )
            self.assertIsNotNone(res_skip["poses_path"])
            self.assertIsNotNone(res_skip["match_graph_path"])
            self.assertIsNotNone(res_skip["adjustments_path"])
            mg_skip = json.loads(Path(res_skip["match_graph_path"]).read_text(encoding="utf-8"))
            self.assertEqual(mg_skip["schema"], SCHEMA_MATCH_GRAPH)
            self.assertEqual(mg_skip["summary"]["node_count"], 4)
            self.assertGreater(mg_skip["summary"]["skip_edges"], 0)
            self.assertEqual(mg_skip["summary"]["adjacent_edges"], 3)
            self.assertEqual(mg_skip["summary"]["inlier_edges"], mg_skip["summary"]["valid_edges"])

            adj_skip = load_adjustments(res_skip["adjustments_path"])
            self.assertEqual(adj_skip["schema"], SCHEMA_ADJUSTMENTS)
            self.assertEqual(len(adj_skip["frames"]), 4)
            self.assertTrue(all(f["dtx"] == 0.0 and f["dty"] == 0.0 and f["enabled"] for f in adj_skip["frames"]))

            # Adjacent compare mode must emit zero skip edges
            res_adj = stitch_job.run(
                {
                    "inputs": [str(p) for p in frames],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "adjacent",
                    "out_dir": str(out_dir),
                    "stem": "pan",
                    "catalog": False,
                }
            )
            mg_adj = json.loads(Path(res_adj["match_graph_path"]).read_text(encoding="utf-8"))
            self.assertEqual(mg_adj["summary"]["skip_edges"], 0)
            self.assertEqual(mg_adj["summary"]["adjacent_edges"], 3)


class AdjustmentsRerunAndCliTests(unittest.TestCase):
    def test_edit_adjustments_and_rerun_via_api_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = _write_pan_frames(d)
            out_dir = d / "out"
            cat_db = d / "catalog.sqlite3"

            initial = stitch_job.run(
                {
                    "inputs": [str(p) for p in frames],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "skip",
                    "out_dir": str(out_dir),
                    "stem": "nudge",
                    "catalog": False,
                }
            )
            orig_bytes = Path(initial["output_path"]).read_bytes()
            orig_width = initial["width"]

            # Edit adjustments: push frame 3 right by +12 px and disable frame 0 (old anchor)
            adj_path = Path(initial["adjustments_path"])
            adj_doc = json.loads(adj_path.read_text(encoding="utf-8"))
            adj_doc["frames"][3]["dtx"] = 12.0
            adj_doc["frames"][3]["note"] = "nudge +12px right"
            adj_doc["frames"][0]["enabled"] = False
            adj_path.write_text(json.dumps(adj_doc, indent=2) + "\n", encoding="utf-8")

            events: list[tuple[float, str]] = []
            rerun = rerun_from_adjustments(
                adj_path,
                catalog=True,
                catalog_path=cat_db,
                job_id="job-adj-1",
                emit=lambda p, m: events.append((p, m)),
            )
            self.assertEqual(rerun["n"], 2)
            self.assertEqual(Path(rerun["output_path"]).name, "nudge_stitch2.png")
            self.assertTrue(rerun["adjusted"])
            self.assertEqual(rerun["enabled_frames"], 3)
            self.assertEqual(rerun["total_frames"], 4)
            # Original stitch1 must never be overwritten
            self.assertEqual(Path(initial["output_path"]).read_bytes(), orig_bytes)
            # Width changed because frame 0 (+0) was dropped and frame 3 shifted +12px right
            self.assertNotEqual(rerun["width"], orig_width)
            self.assertEqual(events[-1][0], 1.0)

            poses2 = json.loads(Path(rerun["poses_path"]).read_text(encoding="utf-8"))
            self.assertEqual(poses2["schema"], SCHEMA_POSES)
            self.assertTrue(poses2["adjusted"])
            self.assertEqual(len(poses2["poses"]), 3)
            self.assertAlmostEqual(poses2["poses"][-1]["dtx"], 12.0, places=5)

            with catalog_db.connect(cat_db) as cat:
                fetched = cat.get_image(rerun["catalog_row"]["id"])
                self.assertIsNotNone(fetched)
                self.assertEqual(fetched["media_type"], "stitch")

            # Also exercise the CLI subcommand `apply-adjustments` -> writes stitch3
            rc = stitch_cli.main(["apply-adjustments", str(adj_path)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "nudge_stitch3.png").is_file())
            self.assertTrue((out_dir / "nudge_stitch3_poses.json").is_file())
            self.assertTrue((out_dir / "nudge_stitch3_adjustments.json").is_file())

    def test_cli_run_writes_match_graph_and_adjustments_next_to_poses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames_dir = d / "frames"
            frames_dir.mkdir()
            _write_pan_frames(frames_dir)
            out_dir = d / "run_out"

            rc = stitch_cli.main(["run", str(frames_dir), "--out", str(out_dir), "--mode", "skip"])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "panorama.png").is_file())
            self.assertTrue((out_dir / "poses.json").is_file())
            self.assertTrue((out_dir / "match_graph.json").is_file())
            self.assertTrue((out_dir / "adjustments.json").is_file())

            rc2 = stitch_cli.main(["apply-adjustments", str(out_dir / "adjustments.json")])
            self.assertEqual(rc2, 0)
            self.assertTrue((out_dir / "frames_stitch1.png").is_file())

    def test_adjustments_validation_rejects_bad_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            bad_schema = d / "bad_schema.json"
            bad_schema.write_text(json.dumps({"schema": "wrong@1", "frames": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_adjustments(bad_schema)

            all_off = d / "all_off.json"
            all_off.write_text(
                json.dumps(
                    {
                        "schema": SCHEMA_ADJUSTMENTS,
                        "anchor": 0,
                        "frames": [{"path": "a.png", "enabled": False}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_adjustments(all_off)

            bad_scale = d / "bad_scale.json"
            bad_scale.write_text(
                json.dumps(
                    {
                        "schema": SCHEMA_ADJUSTMENTS,
                        "anchor": 0,
                        "frames": [{"path": "a.png", "enabled": True, "base_scale": 1.0, "dscale": -1.5}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_adjustments(bad_scale)

    def test_end_to_end_real_anime_art_pan_and_adjustment_rerun(self) -> None:
        if not _REAL_ART.is_file():
            self.skipTest(f"missing real art fixture: {_REAL_ART}")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            with PilImage.open(_REAL_ART) as art:
                rgb = art.convert("RGB").resize((216, 288), PilImage.Resampling.LANCZOS)
                frame_paths: list[Path] = []
                for idx, y0 in enumerate((20, 38, 56, 74)):
                    p = d / f"real_pan_{idx:02d}.png"
                    rgb.crop((28, y0, 188, y0 + 160)).save(p, format="PNG")
                    frame_paths.append(p)

            out_dir = d / "out"
            res = stitch_job.run(
                {
                    "inputs": [str(p) for p in frame_paths],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "skip",
                    "out_dir": str(out_dir),
                    "stem": "measured_cut_pan",
                    "catalog": False,
                }
            )
            # True vertical pan span is 54 px on a 160 px frame -> ~214 px tall
            self.assertGreaterEqual(res["height"], 205)
            mg = json.loads(Path(res["match_graph_path"]).read_text(encoding="utf-8"))
            self.assertGreaterEqual(mg["summary"]["inlier_edges"], 3)
            self.assertLess(mg["summary"]["mean_residual_px"], 1.0)

            adj_path = Path(res["adjustments_path"])
            adj = json.loads(adj_path.read_text(encoding="utf-8"))
            adj["frames"][-1]["dty"] = 6.0
            adj_path.write_text(json.dumps(adj, indent=2) + "\n", encoding="utf-8")

            res2 = rerun_from_adjustments(adj_path)
            self.assertEqual(res2["n"], 2)
            self.assertGreaterEqual(res2["height"], res["height"] + 5)


if __name__ == "__main__":
    unittest.main()
