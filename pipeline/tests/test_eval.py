"""Unit tests for Eval v0 (suite, grid, run, compare, SigLIP stub, ledger candidate)."""

from __future__ import annotations

import csv
import json
import os
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from rogue_play_pipeline import REPO_ROOT
from rogue_play_pipeline.eval import (
    SIGLIP_LOCK_KEY,
    ComfyEvalRenderer,
    CompareError,
    EvalRenderer,
    EvalRendererUnavailableError,
    EvalRunError,
    EvalSuiteError,
    GridEntry,
    LockedSiglipSimilarity,
    RenderRequest,
    SiglipWeightsError,
    SimilarityResult,
    assemble_contact_sheet,
    build_blind_pack,
    build_ledger_candidate,
    create_eval_run,
    decode_png,
    encode_png,
    evaluate_siglip,
    load_run_record,
    load_siglip_lock_entry,
    load_suite,
    plan_grid,
    suite_from_mapping,
    validate_blind_pack,
)
from rogue_play_pipeline.storage.tiers import StorageGuardError


def _make_solid_png(path: Path, width: int, height: int, rgb: tuple[int, int, int]) -> Path:
    pixels = bytes(rgb) * (width * height)
    return encode_png(path, width, height, pixels)


def _make_rgba_subfilter_png(path: Path, width: int, height: int, rgba: tuple[int, int, int, int]) -> Path:
    """Create an 8-bit RGBA PNG using PNG filter type 1 (Sub) to exercise decoder filters."""
    stride = width * 4
    raw = bytearray()
    for _ in range(height):
        raw.append(1)  # filter=1 (Sub)
        row = bytearray(stride)
        row[0:4] = bytes(rgba)
        # Remaining pixels differ by 0 from previous pixel under Sub filter.
        raw.extend(row)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _sample_suite_yaml() -> str:
    return """
version: 1
suite_id: rp-char-v0
seeds: [101, 202]
metrics: [sample_grid, siglip_similarity]
sections:
  identity:
    - id: id_portrait
      prompt: "1girl, portrait, front view"
  clothing:
    - id: cloth_cloak
      prompt: "1girl, hooded cloak, leather trim"
  poses:
    - id: pose_walk
      prompt: "1girl, walking, full body"
  T0:
    - id: t0_tavern
      prompt: "1girl, sitting at tavern table"
  T2:
    - id: t2_explicit
      prompt: "1girl, nsfw explicit test prompt"
  out-of-distribution:
    - id: ood_neon
      prompt: "1girl, neon cyberpunk skyline"
"""


def _fake_statvfs(free_gb: float = 500.0):
    block_size = 4096
    free_blocks = int((free_gb * (1024**3)) // block_size)

    class _Stat:
        f_frsize = block_size
        f_bsize = block_size
        f_bavail = free_blocks
        f_blocks = free_blocks * 2

    return lambda _path: _Stat()


class _FakeRenderer:
    def __init__(self, color_map: dict[tuple[str, int], tuple[int, int, int]]) -> None:
        self.color_map = color_map
        self.calls: list[RenderRequest] = []

    def render(self, request: RenderRequest) -> Path:
        self.calls.append(request)
        color = self.color_map.get((request.prompt_id, request.seed), (80, 120, 160))
        return _make_solid_png(request.output_path, 16, 16, color)


class _FakeSiglip:
    model_key = SIGLIP_LOCK_KEY

    def __init__(self, score: float = 0.875) -> None:
        self.score = score

    def score_outputs(self, image_paths, reference_paths) -> SimilarityResult:
        return SimilarityResult(
            model_key=self.model_key,
            score=self.score,
            reference_set=f"{len(reference_paths)} refs",
            status="scored",
            details={"image_count": len(image_paths)},
        )


class EvalSuiteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_dir = Path(self._tmp.name)

    def test_load_suite_sections_seeds_and_tier_filtering(self) -> None:
        suite_path = self.tmp_dir / "suite.yaml"
        suite_path.write_text(_sample_suite_yaml(), encoding="utf-8")
        suite = load_suite(suite_path)

        self.assertEqual(suite.version, "1")
        self.assertEqual(suite.seeds, (101, 202))
        self.assertEqual(len(suite.sha256()), 64)

        t0_cases = suite.cases_for_tier("T0")
        t1_cases = suite.cases_for_tier("T1")
        t2_cases = suite.cases_for_tier("T2")

        self.assertEqual([c.prompt_id for c in t0_cases], [c.prompt_id for c in t1_cases])
        self.assertNotIn("t2_explicit", [c.prompt_id for c in t0_cases])
        self.assertIn("t2_explicit", [c.prompt_id for c in t2_cases])
        self.assertIn("ood_neon", [c.prompt_id for c in t0_cases])
        self.assertEqual(t0_cases[-1].section, "out_of_distribution")

    def test_t2_adapter_requires_t2_prompts(self) -> None:
        suite = suite_from_mapping(
            {
                "version": 1,
                "seeds": [7],
                "sections": {
                    "identity": ["id prompt"],
                    "clothing": ["cloth prompt"],
                    "poses": ["pose prompt"],
                    "T0": ["t0 prompt"],
                    "out_of_distribution": ["ood prompt"],
                },
            }
        )
        self.assertEqual(len(suite.cases_for_tier("T0")), 5)
        with self.assertRaises(EvalSuiteError):
            suite.cases_for_tier("T2")

    def test_rejects_invalid_suite_configs(self) -> None:
        with self.assertRaises(EvalSuiteError):
            suite_from_mapping({"version": 1, "seeds": [1, 1], "sections": {}})
        with self.assertRaises(EvalSuiteError):
            suite_from_mapping({"version": 1, "seeds": [True], "sections": {}})
        with self.assertRaises(EvalSuiteError):
            suite_from_mapping(
                {
                    "version": 1,
                    "seeds": [1],
                    "sections": {
                        "identity": ["a"],
                        "clothing": ["b"],
                        "poses": ["c"],
                        "T0": ["d"],
                        # missing out_of_distribution
                    },
                }
            )


class EvalGridTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_dir = Path(self._tmp.name)

    def test_real_renderer_raises_and_protocol_is_injectable(self) -> None:
        real = ComfyEvalRenderer()
        self.assertIsInstance(real, EvalRenderer)
        req = RenderRequest(
            prompt_id="id_portrait",
            section="identity",
            prompt="1girl",
            negative_prompt="",
            seed=101,
            checkpoint="ckpt-a",
            output_path=self.tmp_dir / "out.png",
        )
        with self.assertRaises(EvalRendererUnavailableError):
            real.render(req)

        fake = _FakeRenderer({})
        self.assertIsInstance(fake, EvalRenderer)

    def test_png_codec_rgba_subfilter_and_contact_sheet_assembly(self) -> None:
        p1 = _make_solid_png(self.tmp_dir / "p1.png", 8, 8, (200, 10, 20))
        p2 = _make_rgba_subfilter_png(self.tmp_dir / "p2.png", 16, 8, (20, 180, 40, 255))
        w2, h2, rgb2 = decode_png(p2)
        self.assertEqual((w2, h2), (16, 8))
        self.assertEqual(rgb2[:3], bytes((20, 180, 40)))

        entries = [
            GridEntry(prompt_id="id_01", section="identity", seed=101, image_path=p1),
            GridEntry(prompt_id="id_01", section="identity", seed=202, image_path=p2),
        ]
        plan = plan_grid(entries, cols=2, cell_size=(8, 8), gap=4, margin=2, background=(1, 2, 3))
        self.assertEqual((plan.sheet_width, plan.sheet_height), (24, 12))
        self.assertEqual((plan.cells[0].x, plan.cells[0].y), (2, 2))
        self.assertEqual((plan.cells[1].x, plan.cells[1].y), (14, 2))

        sheet_path = self.tmp_dir / "sheet.png"
        meta = assemble_contact_sheet(plan, sheet_path)
        self.assertEqual(meta["cell_count"], 2)
        sw, sh, srgb = decode_png(sheet_path)
        self.assertEqual((sw, sh), (24, 12))

        def pixel(x: int, y: int) -> tuple[int, int, int]:
            idx = (y * sw + x) * 3
            return (srgb[idx], srgb[idx + 1], srgb[idx + 2])

        # Background border at (0, 0), first cell at (2, 2), second letterboxed cell center at (17, 5).
        self.assertEqual(pixel(0, 0), (1, 2, 3))
        self.assertEqual(pixel(2, 2), (200, 10, 20))
        self.assertEqual(pixel(17, 5), (20, 180, 40))


class EvalRunAndCompareTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_dir = Path(self._tmp.name)
        self.hot_root = self.tmp_dir / "hot"
        self.cold_root = self.tmp_dir / "cold"
        self.hot_root.mkdir()
        self.cold_root.mkdir()
        self.env = patch.dict(
            os.environ,
            {"ROGUE_PLAY_HOT": str(self.hot_root), "ROGUE_PLAY_COLD": str(self.cold_root)},
        )
        self.env.start()
        self.addCleanup(self.env.stop)

        suite_path = self.tmp_dir / "suite.yaml"
        suite_path.write_text(_sample_suite_yaml(), encoding="utf-8")
        self.suite = load_suite(suite_path)

    def _build_existing_images(self, prefix: str, base_color: int) -> dict[tuple[str, int], Path]:
        out: dict[tuple[str, int], Path] = {}
        for idx, case in enumerate(self.suite.cases_for_tier("T0")):
            for s_idx, seed in enumerate(self.suite.seeds):
                path = self.tmp_dir / "inputs" / prefix / f"{case.prompt_id}_{seed}.png"
                color = ((base_color + idx * 15) % 250, 50 + s_idx * 80, 120)
                _make_solid_png(path, 12, 12, color)
                out[(case.prompt_id, seed)] = path
        return out

    def test_run_persists_on_hot_root_and_refuses_escape_or_low_space(self) -> None:
        with self.assertRaises(EvalRunError):
            create_eval_run(
                run_id="run-escape",
                checkpoint="lora-step-1000",
                suite=self.suite,
                existing_images=self._build_existing_images("esc", 20),
                output_dir=self.cold_root / "outside",
                statvfs=_fake_statvfs(500.0),
            )

        with self.assertRaises(StorageGuardError):
            create_eval_run(
                run_id="run-full-disk",
                checkpoint="lora-step-1000",
                suite=self.suite,
                existing_images=self._build_existing_images("low", 20),
                statvfs=_fake_statvfs(5.0),
            )

        existing = self._build_existing_images("b0", 10)
        record = create_eval_run(
            run_id="run-b0",
            checkpoint="B0_v11",
            suite=self.suite,
            adapter_tier="T0",
            existing_images=existing,
            cell_size=(16, 16),
            statvfs=_fake_statvfs(500.0),
        )
        self.assertTrue(record.output_dir.is_relative_to(self.hot_root.resolve() / "eval"))
        self.assertIsNotNone(record.grid_path)
        self.assertTrue(record.grid_path.is_file())
        self.assertEqual(len(record.items), 10)  # 5 T0 sections * 2 seeds
        self.assertEqual(record.metric_results["siglip_similarity"]["model_key"], SIGLIP_LOCK_KEY)
        self.assertEqual(record.metric_results["siglip_similarity"]["status"], "stub")

        reloaded = load_run_record(record.output_dir)
        self.assertEqual(reloaded.run_id, "run-b0")
        self.assertEqual(reloaded.suite_version, "1")
        self.assertEqual(len(reloaded.items), 10)

    def test_run_without_existing_images_uses_renderer_protocol_and_real_stub_raises(self) -> None:
        with self.assertRaises(EvalRendererUnavailableError):
            create_eval_run(
                run_id="run-no-pngs",
                checkpoint="ckpt-a",
                suite=self.suite,
                statvfs=_fake_statvfs(500.0),
            )

        fake_renderer = _FakeRenderer({("t2_explicit", 101): (255, 0, 0)})
        record = create_eval_run(
            run_id="run-t2-fake",
            checkpoint="lora-t2-v1",
            suite=self.suite,
            adapter_tier="T2",
            renderer=fake_renderer,
            siglip=_FakeSiglip(0.91),
            reference_images=[self.tmp_dir / "ref.png"],
            cell_size=(16, 16),
            statvfs=_fake_statvfs(500.0),
        )
        # 6 sections (including T2) * 2 seeds = 12 rendered images
        self.assertEqual(len(fake_renderer.calls), 12)
        self.assertEqual(len(record.items), 12)
        self.assertEqual(record.metric_results["siglip_similarity"]["score"], 0.91)
        self.assertEqual(record.metric_results["siglip_similarity"]["status"], "scored")

    def test_siglip_stub_and_human_only_ledger_candidate(self) -> None:
        lock_entry = load_siglip_lock_entry()
        self.assertEqual(lock_entry["key"], "SigLIP")
        self.assertEqual(lock_entry["version"], "siglip-base-patch16-224")

        stub = LockedSiglipSimilarity()
        with self.assertRaises(SiglipWeightsError):
            stub.score_outputs([], [])

        record = create_eval_run(
            run_id="run-ledger-check",
            checkpoint="lora-step-1500",
            suite=self.suite,
            existing_images=self._build_existing_images("lc", 30),
            cell_size=(16, 16),
            statvfs=_fake_statvfs(500.0),
        )
        with self.assertRaises(SiglipWeightsError):
            evaluate_siglip(record, [])

        ledger_csv = REPO_ROOT / "generation" / "models-ledger.csv"
        models_lock = REPO_ROOT / "generation" / "models.lock.json"
        before_ledger = ledger_csv.read_bytes() if ledger_csv.is_file() else None
        before_lock = models_lock.read_bytes() if models_lock.is_file() else None

        candidate = build_ledger_candidate(
            record,
            source="local://runs/lora-step-1500",
            license_name="Apache-2.0",
            notes="Awaiting owner grid inspection",
        )
        self.assertFalse(candidate["human_reviewed"])
        self.assertEqual(candidate["status"], "pending_human_acceptance")
        self.assertEqual(candidate["checkpoint"], "lora-step-1500")
        self.assertEqual(
            ledger_csv.read_bytes() if ledger_csv.is_file() else None,
            before_ledger,
        )
        self.assertEqual(
            models_lock.read_bytes() if models_lock.is_file() else None,
            before_lock,
        )

    def test_compare_two_runs_emits_control_blind_pack(self) -> None:
        run_a = create_eval_run(
            run_id="run-baseline",
            checkpoint="B0_v11",
            suite=self.suite,
            existing_images=self._build_existing_images("base", 10),
            cell_size=(16, 16),
            statvfs=_fake_statvfs(500.0),
        )
        run_b = create_eval_run(
            run_id="run-candidate",
            checkpoint="lora-v2",
            suite=self.suite,
            existing_images=self._build_existing_images("cand", 180),
            cell_size=(16, 16),
            statvfs=_fake_statvfs(500.0),
        )

        packs_root = self.tmp_dir / "packs"
        manifest = build_blind_pack(
            run_a,
            run_b,
            pack_name="eval-b0-vs-lorav2",
            packs_root=packs_root,
            candidate_variant="lora-v2",
            shuffle_seed=42,
        )
        self.assertEqual(manifest.pair_count, 10)
        summary = validate_blind_pack(manifest.pack_dir)
        self.assertEqual(len(summary["pairs"]), 10)

        # Confirm public/ contains only pair_NN.png images and no candidate/baseline secrets.
        public_names = sorted(p.name for p in (manifest.pack_dir / "public").iterdir())
        self.assertEqual(public_names, [f"pair_{i:02d}.png" for i in range(1, 11)])
        public_blob = json.dumps(public_names)
        for secret in ("lora-v2", "B0_v11", "PRIVATE", "mapping.csv"):
            self.assertNotIn(secret, public_blob)

        # Confirm PRIVATE/mapping.csv columns & B0_v11 baseline marker match control/src/desk/blind.py.
        with manifest.mapping_path.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 20)
        self.assertEqual(rows[0]["pair"], "Pair 01")
        cells_for_01 = {r["cell"]: r for r in rows[:2]}
        self.assertEqual(set(cells_for_01), {"L", "R"})
        baseline_rows = [r for r in rows if "B0_v11" in Path(r["source"]).name]
        self.assertEqual(len(baseline_rows), 10)

        with self.assertRaises(CompareError):
            build_blind_pack(
                run_a,
                run_a,
                pack_name="eval-same-run",
                packs_root=packs_root,
            )


if __name__ == "__main__":
    unittest.main()
