"""harness/src/style_lab/merge_forensics.py on small synthetic safetensors files: the reader,
the merge fit, its warnings and the report. No real checkpoint, GPU or torch needed.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.src.style_lab import merge_forensics as mf

KEYS = {
    "model.diffusion_model.input_blocks.4.1.weight": (64, 64),
    "model.diffusion_model.output_blocks.0.0.weight": (64, 32),
    "conditioner.embedders.0.transformer.weight": (48, 32),
    "conditioner.embedders.1.model.weight": (48, 32),
    "first_stage_model.decoder.weight": (32, 32),
}
BLOCK = "unet.input_blocks.4"


def write(path: Path, tensors: dict[str, np.ndarray], dtype: str = "F32",
          extra: dict[str, tuple[str, list[int], bytes]] | None = None,
          metadata: dict[str, str] | None = None) -> Path:
    """A minimal safetensors writer, so the tests do not depend on the reader's own code."""
    header: dict = {"__metadata__": metadata} if metadata else {}
    blobs: list[bytes] = []
    entries = {}
    for key, x in tensors.items():
        if dtype == "BF16":  # exact for the values the bf16 test uses
            raw = (x.astype("<f4").view("<u4") >> 16).astype("<u2").tobytes()
        else:
            raw = x.astype({"F16": "<f2", "F32": "<f4", "F64": "<f8"}[dtype]).tobytes()
        entries[key] = (dtype, list(x.shape), raw)
    pos = 0
    for key, (kind, shape, raw) in {**entries, **(extra or {})}.items():
        header[key] = {"dtype": kind, "shape": shape, "data_offsets": [pos, pos + len(raw)]}
        blobs.append(raw)
        pos += len(raw)
    head = json.dumps(header).encode()
    path.write_bytes(struct.pack("<Q", len(head)) + head + b"".join(blobs))
    return path


def weights(seed: int, scale: float = 1.0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    return {k: rng.normal(0, scale, shape) for k, shape in KEYS.items()}


def mix(*parts: tuple[float, dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
    return {k: sum(w * p[k] for w, p in parts) for k in KEYS}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.root = weights(0)
        self.a = mix((1, self.root), (1, weights(1, 0.1)))
        self.b = mix((1, self.root), (1, weights(2, 0.1)))

    def save(self, name: str, tensors, **kw) -> Path:
        return write(self.dir / f"{name}.safetensors", tensors, **kw)

    def run_fit(self, target, dtype="F32", **candidates):
        candidates = candidates or {"a": self.a, "b": self.b}
        return mf.compare(self.save("target", target, dtype=dtype),
                          [self.save(n, t, dtype=dtype) for n, t in candidates.items()],
                          self.save("root", self.root, dtype=dtype))


class ReaderTests(Base):
    def test_reads_every_float_dtype_in_chunks(self):
        x = {"t": np.array([0.0, -0.5, 1.0, 1.5, -3.25, 96.0, 2.0**-10])}
        for dtype in ("F16", "BF16", "F32", "F64"):
            with self.subTest(dtype):
                parts = list(mf.SafeFile(self.save(dtype, x, dtype=dtype)).chunks("t", chunk=3))
                self.assertEqual([len(p) for p in parts], [3, 3, 1])
                np.testing.assert_array_equal(np.concatenate(parts), x["t"])

    def test_refuses_other_formats_without_opening_them(self):
        for suffix in (".ckpt", ".pt", ".pth", ".bin"):
            path = self.dir / f"model{suffix}"
            path.write_bytes(b"\x80\x04.")
            with self.subTest(suffix), patch.object(Path, "open", side_effect=AssertionError("opened")), \
                    self.assertRaisesRegex(mf.ForensicsError, "only .safetensors"):
                mf.SafeFile(path)

    def test_refuses_a_renamed_pickle_and_damaged_files(self):
        fake = self.dir / "fake.safetensors"
        fake.write_bytes(b"PK\x03\x04" + b"\x00\xff" * 50)
        with self.assertRaisesRegex(mf.ForensicsError, "bad header length"):
            mf.SafeFile(fake)
        cut = self.save("cut", self.root)
        cut.write_bytes(cut.read_bytes()[:-4])
        with self.assertRaisesRegex(mf.ForensicsError, "offsets"):
            mf.SafeFile(cut)

    def test_unknown_dtype_fails_and_names_the_tensor(self):
        path = self.save("odd", self.root, extra={"odd.weight": ("F8_E4M3", [4], b"\0" * 4)})
        with self.assertRaisesRegex(mf.ForensicsError, r"odd\.weight has dtype F8_E4M3"):
            mf.SafeFile(path)

    def test_errors_never_name_the_directory(self):
        with self.assertRaises(mf.ForensicsError) as ctx:
            mf.SafeFile(self.dir / "absent.safetensors")
        self.assertIn("absent.safetensors", str(ctx.exception))
        self.assertNotIn(str(self.dir), str(ctx.exception))

    def test_refuses_loras_and_files_without_a_unet(self):
        good = self.save("good", self.root)
        lora = self.save("lora", self.root, extra={"lora_unet_x.lora_up.weight": ("F32", [1], b"\0" * 4)})
        bare = self.save("bare", {"x": np.ones(3)})
        for path, text in ((lora, "LoRA"), (bare, "no SDXL UNet")):
            with self.subTest(text), self.assertRaisesRegex(mf.ForensicsError, text):
                mf.compare(good, [path])


class FitTests(Base):
    def test_recovers_a_known_two_parent_merge(self):
        report = self.run_fit(mix((0.1, self.root), (0.6, self.a), (0.3, self.b)))
        for group in ("all", "unet", "te", "vae", BLOCK, "te.clip_l"):
            with self.subTest(group):
                fit = report["groups"][group]["fit"]
                self.assertAlmostEqual(fit["weights"]["a.safetensors"], 0.6, places=4)
                self.assertAlmostEqual(fit["weights"]["b.safetensors"], 0.3, places=4)
                self.assertAlmostEqual(fit["implied_root_share"], 0.1, places=4)
                self.assertLess(fit["residual"], 1e-4)
                self.assertTrue(fit["weights_trustworthy"], fit["reasons"])
        self.assertFalse(report["sum_to_one"]["constrained"])
        self.assertIn("root takes the remaining share", report["sum_to_one"]["why"])

    def test_weights_may_differ_per_block_and_sum_above_one(self):
        target = mix((0.5, self.a), (0.5, self.b))
        key = "model.diffusion_model.output_blocks.0.0.weight"
        target[key] = self.root[key] + 1.5 * (self.a[key] - self.root[key])
        groups = self.run_fit(target)["groups"]
        self.assertAlmostEqual(groups[BLOCK]["fit"]["sum"], 1.0, places=4)
        fit = groups["unet.output_blocks.0"]["fit"]
        self.assertAlmostEqual(fit["sum"], 1.5, places=4)
        self.assertAlmostEqual(fit["implied_root_share"], -0.5, places=4)

    def test_an_unknown_third_parent_leaves_a_high_residual(self):
        c = mix((1, self.root), (1, weights(3, 0.1)))
        fit = self.run_fit(mix((0.3, self.a), (0.2, self.b), (0.5, c)))["groups"]["all"]["fit"]
        # The changes are nearly orthogonal: 0.5 / sqrt(0.3² + 0.2² + 0.5²) = 0.81.
        self.assertAlmostEqual(fit["residual"], 0.81, delta=0.03)
        self.assertGreater(fit["residual"], 100 * fit["rounding_residual"])

    def test_negative_weights_are_not_fitted(self):
        target = mix((1, self.root), (0.8, self.a), (-0.8, self.b))  # add-difference
        fit = self.run_fit(target)["groups"]["all"]["fit"]
        self.assertEqual(fit["weights"]["b.safetensors"], 0.0)
        self.assertGreater(fit["residual"], 0.5)

    def test_nearly_identical_parents_are_flagged(self):
        twin = mix((1, self.a), (1, weights(4, 0.001)))
        report = self.run_fit(mix((0.5, self.a), (0.5, self.root)), a=self.a, twin=twin, b=self.b)
        all_ = report["groups"]["all"]
        self.assertTrue(all_["candidate_collinearity"]["near_collinear"])
        self.assertEqual(all_["candidate_collinearity"]["pair"], ["a.safetensors", "twin.safetensors"])
        self.assertFalse(all_["fit"]["weights_trustworthy"])
        self.assertLess(all_["fit"]["residual"], 0.02)  # the residual is still usable
        self.assertTrue(any("collinear" in w for w in report["warnings"]))

    def test_joint_collinearity_without_an_alike_pair_is_flagged(self):
        ab = mix((0.5, self.a), (0.5, self.b), (1, weights(5, 1e-4)))
        report = self.run_fit(self.a, a=self.a, b=self.b, ab=ab)
        coll = report["groups"]["all"]["candidate_collinearity"]
        self.assertLess(coll["max_cosine"], mf.COSINE_WARN)
        self.assertTrue(coll["near_collinear"])

    def test_identical_parents_do_not_crash_the_fit(self):
        report = self.run_fit(mix((0.5, self.a), (0.5, self.root)), a=self.a, copy=self.a)
        fit = report["groups"]["all"]["fit"]
        self.assertAlmostEqual(fit["sum"], 0.5, places=4)
        self.assertFalse(fit["weights_trustworthy"])
        self.assertTrue(any("same file" in w for w in report["warnings"]))

    def test_a_group_equal_to_the_root_is_not_fitted(self):
        target = mix((0.5, self.a), (0.5, self.b))
        target["first_stage_model.decoder.weight"] = self.root["first_stage_model.decoder.weight"]
        vae = self.run_fit(target)["groups"]["vae"]
        self.assertIsNone(vae["fit"])
        self.assertIn("equals the root", vae["fit_note"])
        self.assertEqual(vae["relative_difference"]["root.safetensors"],
                         {"value": 0.0, "identical_tensors": 1})

    def test_root_must_differ_from_the_other_files(self):
        with self.assertRaisesRegex(mf.ForensicsError, "same hash"):
            self.run_fit(self.a, a=self.a, copy=self.root)


class RoundingTests(Base):
    def test_fp16_merge_is_recovered_with_a_residual_near_the_estimate(self):
        target = mix((0.1, self.root), (0.6, self.a), (0.3, self.b))
        fit = self.run_fit(target, dtype="F16")["groups"]["all"]["fit"]
        self.assertAlmostEqual(fit["weights"]["a.safetensors"], 0.6, delta=0.005)
        self.assertAlmostEqual(fit["weights"]["b.safetensors"], 0.3, delta=0.005)
        self.assertGreater(fit["residual"], 0)
        self.assertAlmostEqual(fit["residual"] / fit["rounding_residual"], 1.0, delta=0.15)
        self.assertTrue(fit["weights_trustworthy"], fit["reasons"])

    def test_changes_at_the_rounding_scale_are_flagged(self):
        tiny = mix((1, self.root), (1, weights(6, 1e-4)))
        fit = self.run_fit(tiny, dtype="F16")["groups"]["all"]["fit"]
        self.assertFalse(fit["weights_trustworthy"])
        self.assertIn("target change is close to the rounding error", fit["reasons"])

    def test_rounding_estimate_matches_measured_fp16_error(self):
        x = np.random.default_rng(7).normal(0, 1, 100_000)
        stored = x.astype(np.float16).astype(np.float64)
        self.assertAlmostEqual(mf.rounding_energy(stored, "F16") / np.sum((stored - x) ** 2), 1.0,
                               delta=0.05)
        self.assertEqual(mf.rounding_energy(x, "F32"), 0.0)


class ReportTests(Base):
    def test_missing_mismatched_and_unusable_tensors_are_all_listed(self):
        key = "conditioner.embedders.0.transformer.weight"
        shape_key = "first_stage_model.decoder.weight"
        nan_key = "conditioner.embedders.1.model.weight"
        short = {k: v for k, v in self.b.items() if k != key}
        short[shape_key] = np.ones((32, 16))
        target = {**self.a, nan_key: np.full(KEYS[nan_key], np.nan)}
        ids = {"position_ids": ("I64", [1], b"\0" * 8), "v_pred": ("F32", [0], b"")}
        report = mf.compare(self.save("target", target, extra=ids),
                            [self.save("short", short, extra=ids)],
                            self.save("root", self.root, extra=ids))
        cov = report["coverage"]
        self.assertEqual(cov["missing"], {"target.safetensors": [], "short.safetensors": [key],
                                          "root.safetensors": []})
        self.assertEqual([m["tensor"] for m in cov["shape_mismatch"]], [shape_key])
        self.assertEqual(cov["shape_mismatch"][0]["shapes"]["short.safetensors"], [32, 16])
        self.assertEqual((cov["non_finite"], cov["non_float"], cov["empty"]),
                         ([nan_key], ["position_ids"], ["v_pred"]))
        self.assertEqual((cov["tensor_names_seen"], cov["tensors_used"]), (7, 2))
        self.assertEqual(sum(w.startswith("coverage:") for w in report["warnings"]), 3)

    def test_without_a_root_only_direct_differences_are_reported(self):
        report = mf.compare(self.save("target", self.a), [self.save("b", self.b)])
        self.assertEqual((report["mode"], report["root"], report["sum_to_one"]), ("direct", None, None))
        self.assertIn("cannot establish ancestry", report["limits"][0])
        for group in report["groups"].values():
            self.assertEqual(set(group), {"tensors", "elements", "relative_difference"})
        a = np.concatenate([v.ravel() for v in self.a.values()])
        b = np.concatenate([v.ravel() for v in self.b.values()])
        self.assertAlmostEqual(report["groups"]["all"]["relative_difference"]["b.safetensors"]["value"],
                               np.linalg.norm(a - b) / np.linalg.norm(b), places=5)

    def test_cli_writes_hashes_but_no_paths_or_metadata(self):
        target = self.save("target", self.a, metadata={"note": "/home/someone/secret"})
        out = self.dir / "report.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = mf.main(["--target", str(target), "--candidate", str(self.save("b", self.b)),
                            "--out", str(out), "--min-free-gib", "0"])
        self.assertEqual(code, 0)
        text = out.read_text()
        self.assertNotIn(str(self.dir), text)
        self.assertNotIn("/home/", text)
        record = json.loads(text)["files"][0]
        self.assertEqual((record["name"], record["size"], record["metadata_entries"]),
                         ("target.safetensors", target.stat().st_size, 1))
        self.assertEqual(record["sha256"], hashlib.sha256(target.read_bytes()).hexdigest())
        self.assertEqual(record["components"], ["te", "unet", "vae"])

    def test_cli_stops_before_reading_when_ram_is_low(self):
        for free in (1.0, None):
            with self.subTest(free), patch.object(mf, "available_gib", return_value=free), \
                    patch.object(mf, "compare", side_effect=AssertionError("read")), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mf.main(["--target", "t", "--candidate", "c", "--out", "o.json"]), 2)

    def test_group_names(self):
        for key, group in (("model.diffusion_model.middle_block.1.x", "unet.middle_block.1"),
                           ("model.diffusion_model.time_embed.0.weight", "unet.time_embed"),
                           ("model.diffusion_model.input_blocks.10.0.x", "unet.input_blocks.10"),
                           ("first_stage_model.encoder.x", "vae"), ("alphas_cumprod", "other")):
            self.assertEqual(mf.group_of(key), group)


if __name__ == "__main__":
    unittest.main()
