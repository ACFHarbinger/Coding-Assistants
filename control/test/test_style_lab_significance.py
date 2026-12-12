"""harness/src/style_lab/significance.py and suite_consistency.py on synthetic per-image
data: paired statistics, the per-image composite, the noise-floor model, the journal
re-judge, and how the dashboard's run routes expose ``significance.json``.

No GPU, style venv, cv2 or real run folders needed.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rp_host import HOST, package, require_host

REPO = HOST
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

require_host("harness/src/style_lab/significance.py")
package("PIL", "Pillow")  # harness.src.style_lab.exp imports it

from harness.src.style_lab import exp
from harness.src.style_lab import significance as sg
from harness.src.style_lab import suite_consistency as sc
from src.dashboard.research import runs as rr

SHOTS = ("dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind", "dev5_cheer_stand",
         "dev6_cheer_shock", "dev7_bikini_up", "dev8_closeup")
FILES = [f"{s}_s{seed}.png" for s in SHOTS for seed in (101, 202)]
NOISE = {"dev": {"pair_sd": 0.02, "slot_sd": 0.0, "rescore_sd": 0.0, "slot_bias": 0.0},
         "eval": {"pair_sd": 0.02, "slot_sd": 0.0, "rescore_sd": 0.0, "slot_bias": 0.0},
         "source": "test"}


def rows(shift: dict[str, float] | None = None, z: float = 2.0, jitter: int = 0) -> dict[str, dict]:
    """Per-image component rows. ``shift`` adds to dino_cos per file or per shot."""
    rng = random.Random(jitter)
    out = {}
    for i, f in enumerate(FILES):
        d = (shift or {}).get(f, (shift or {}).get(sg.shot_of(f), 0.0))
        out[f] = {"dino_style_cos": 0.95, "dino_cos": round(0.70 + 0.004 * i + d, 4),
                  "siglip_cos": round(0.85 + (rng.uniform(-0.01, 0.01) if jitter else 0.0), 4),
                  "cel_low_z": z + 0.05 * i}
    return out


def write_run(folder: Path, data: dict[str, dict], split: str = "dev", extra: bool = False,
              summary: dict | None = None) -> None:
    """A run folder as the scorer leaves it: cosines per image, only the set mean of z."""
    folder.mkdir(parents=True, exist_ok=True)
    n = len(data)
    mean = {k: sum(r[k] for r in data.values()) / n for k in sg.WEIGHTS}
    score = {
        "composite_score": round(sum(sg.WEIGHTS[k] * mean[k] for k in sg.WEIGHTS), 4),
        "dino_style_cos": round(mean["dino_style_cos"], 4), "dino_cos": round(mean["dino_cos"], 4),
        "siglip_cos": round(mean["siglip_cos"], 4), "cel_low_zdist": round(mean["cel_low_z"], 3),
        "per_image": [{"file": f, **{k: r[k] for k in sg.COS}} for f, r in data.items()],
    }
    (folder / f"score_{split}_t1.json").write_text(json.dumps(score))
    if extra:
        (folder / f"score_extra_{split}.json").write_text(json.dumps(
            {"per_image": {f: {"cel_low_z": r["cel_low_z"]} for f, r in data.items()}}))
    if summary is not None:
        (folder / "summary.json").write_text(json.dumps(summary))


class StatTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(sg.shot_of("dev5_cheer_stand_s101.png"), "dev5_cheer_stand")
        self.assertEqual(sg.seed_of("dev5_cheer_stand_s101.png"), "101")
        self.assertEqual(sg.shot_of("Show - 01 [x]_3ms.png"), "Show - 01 [x]_3ms")
        self.assertIsNone(sg.seed_of("frame.png"))

    def test_sign_test(self):
        self.assertAlmostEqual(sg.sign_test_p(8, 0), 2 / 256)
        self.assertEqual(sg.sign_test_p(4, 4), 1.0)
        self.assertEqual(sg.sign_test_p(0, 0), 1.0)
        self.assertAlmostEqual(sg.sign_test_p(7, 1), 2 * 9 / 256)

    def test_wilcoxon_exact(self):
        self.assertAlmostEqual(sg.wilcoxon_p([0.1 * i for i in range(1, 9)]), 2 / 256)
        self.assertAlmostEqual(sg.wilcoxon_p([0.3, 0.1, 0.2]), 0.25)
        self.assertEqual(sg.wilcoxon_p([0.0, 0.0]), 1.0)
        self.assertEqual(sg.wilcoxon_p([1.0, -1.0]), 1.0)
        # zeros are dropped; seven of eight positive with the negative one smallest
        self.assertAlmostEqual(sg.wilcoxon_p([-0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.0]), 4 / 256)

    def test_wilcoxon_normal_approximation_for_large_n(self):
        d = [0.01 * (i + 1) for i in range(20)]
        self.assertLess(sg.wilcoxon_p(d), 0.001)
        self.assertGreater(sg.wilcoxon_p([x * (-1) ** i for i, x in enumerate(d)]), 0.5)

    def test_bootstrap_is_deterministic_and_resamples_shots(self):
        groups = [[0.01, 0.03], [0.02, 0.02], [-0.01, 0.0], [0.04, 0.02]]
        a = sg.bootstrap_ci(groups, n_boot=2000, seed=1)
        self.assertEqual(a, sg.bootstrap_ci(groups, n_boot=2000, seed=1))
        mean = sum(sum(g) for g in groups) / 8
        self.assertLess(a[0], mean)
        self.assertGreater(a[1], mean)
        # Every shot equal: resampling cannot move the mean.
        lo, hi = sg.bootstrap_ci([[0.01, 0.01]] * 8, n_boot=500)
        self.assertAlmostEqual(lo, 0.01)
        self.assertAlmostEqual(hi, 0.01)
        # One changed shot of eight: the interval reaches zero (the shot may not be drawn).
        lo, hi = sg.bootstrap_ci([[0.08, 0.08]] + [[0.0, 0.0]] * 7, n_boot=2000)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.01)

    def test_bootstrap_weights_shots_by_image_count(self):
        # A shot with one image left (an T1 deletion) counts once, not twice.
        lo, hi = sg.bootstrap_ci([[0.03], [0.0, 0.0]], n_boot=4000)
        self.assertAlmostEqual(hi, 0.03)
        self.assertEqual(lo, 0.0)

    def test_paired_stats_counts_and_top_shot(self):
        deltas = {f: 0.0 for f in FILES}
        deltas |= {"dev1_cap_s101.png": 0.08, "dev1_cap_s202.png": 0.04,
                   "dev2_bucket_s101.png": 0.01, "dev2_bucket_s202.png": 0.01,
                   "dev3_gym_s101.png": -0.02, "dev3_gym_s202.png": 0.0}
        st = sg.paired_stats(deltas, n_boot=500)
        self.assertEqual((st["shots_improved"], st["shots_worsened"], st["shots_unchanged"]), (2, 1, 5))
        self.assertAlmostEqual(st["delta"], 0.12 / 16, places=5)
        self.assertEqual(st["top_shot"], "dev1_cap")
        self.assertAlmostEqual(st["top_shot_contrib"], 0.12 / 16, places=5)
        self.assertAlmostEqual(st["delta_without_top_shot"], 0.0, places=5)
        self.assertTrue(st["one_shot_carries"])
        self.assertEqual(st["n_shots"], 8)

    def test_one_shot_flag_is_off_for_an_even_gain_and_for_a_single_shot(self):
        even = sg.paired_stats({f: 0.01 for f in FILES}, n_boot=200)
        self.assertFalse(even["one_shot_carries"])
        self.assertEqual(even["shots_improved"], 8)
        self.assertTrue(even["ci_excludes_zero"])
        self.assertAlmostEqual(even["wilcoxon_p"], round(2 / 256, 4))
        single = sg.paired_stats({f: (0.05 if f.startswith("dev5") else 0.0) for f in FILES}, n_boot=200)
        self.assertFalse(single["one_shot_carries"])  # a shot-local change is one shot by design
        self.assertFalse(single["ci_excludes_zero"])
        self.assertEqual(single["sign_p"], 1.0)

    def test_orientation_for_lower_is_better(self):
        st = sg.paired_stats({f: -0.1 for f in FILES}, orientation=-1, n_boot=200)
        self.assertEqual((st["shots_improved"], st["shots_worsened"]), (8, 0))


class NoiseModelTests(unittest.TestCase):
    def test_delta_se_scales_with_changed_images(self):
        n = {"pair_sd": 0.024}
        self.assertAlmostEqual(sg.delta_se(n, 16, 16), 0.024 / 4)
        self.assertAlmostEqual(sg.delta_se(n, 2, 16), 0.024 * math.sqrt(2) / 16)
        self.assertEqual(sg.delta_se(n, 0, 16), 0.0)
        # The render-state effect is deterministic: a fixed allowance, never a variance.
        both = {"pair_sd": 0.03, "slot_sd": 0.04, "slot_bias": -0.002}
        self.assertAlmostEqual(sg.delta_se(both, 16, 16, cross_slot=True), 0.03 / 4)
        self.assertAlmostEqual(sg.state_allowance(both, 16, 16), 0.002)
        self.assertAlmostEqual(sg.state_allowance(both, 2, 16), 0.00025)
        self.assertEqual(sg.state_allowance(both, 0, 16), 0.0)
        self.assertAlmostEqual(sg.min_detectable(both, cross_slot=True) - sg.min_detectable(both), 0.002)

    def test_seed_correlation_inflates_multi_shot_changes_only(self):
        n = {"pair_sd": 0.02, "seed_icc": 0.1}
        # 16 images on two seeds: two clusters of 8, design effect 1 + 7 * 0.1.
        self.assertAlmostEqual(sg.delta_se(n, 16, 16), 0.02 * math.sqrt(16 * 1.7) / 16)
        # One shot on two seeds: one image per seed, nothing to correlate with.
        self.assertAlmostEqual(sg.delta_se(n, 2, 16), 0.02 * math.sqrt(2) / 16)
        self.assertAlmostEqual(sg.delta_se(n, 4, 16, clusters=[4]), 0.02 * math.sqrt(4 * 1.3) / 16)
        self.assertEqual(sg.seeds_needed(n, 0.005), math.ceil(7.6829 * 1.7))
        self.assertGreater(sg.min_detectable(n, seeds=2), sg.min_detectable({"pair_sd": 0.02}))

    def test_min_detectable_and_seeds(self):
        n = {"pair_sd": 0.02}
        self.assertAlmostEqual(sg.min_detectable(n), 1.959964 * 0.005, places=6)
        self.assertGreater(sg.min_detectable(n, power=True), sg.min_detectable(n))
        self.assertLess(sg.min_detectable(n, n_changed=2), sg.min_detectable(n))
        # (1.96 * 0.02 / 0.005)^2 / 8 shots = 7.68 -> 8 seeds; a looser target needs fewer.
        self.assertEqual(sg.seeds_needed(n, 0.005), 8)
        self.assertEqual(sg.seeds_needed(n, 0.01), 2)
        self.assertEqual(sg.seeds_needed({"pair_sd": 0.0}, 0.01), 0)

    def test_pooled_within_sd(self):
        s, df = sg.pooled_within_sd([[1.0, 3.0], [10.0, 12.0], [5.0]])
        self.assertAlmostEqual(s, math.sqrt(2.0))
        self.assertEqual(df, 2)

    def test_classify_and_overall(self):
        self.assertEqual(sg.classify(0.012, 0.005), "real")
        self.assertEqual(sg.classify(-0.012, 0.005), "real")
        self.assertEqual(sg.classify(0.009, 0.005), "noise")
        self.assertEqual(sg.classify(0.012, 0.005, floor_bias=0.005), "noise")
        self.assertEqual(sg.overall("real", "real"), "real")
        self.assertEqual(sg.overall("noise", "noise"), "noise")
        self.assertEqual(sg.overall("real", "noise"), "mixed")
        self.assertEqual(sg.overall("real", None), "real")
        self.assertIsNone(sg.overall(None, None))


class FolderBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.runs = Path(self._tmp.name) / "ref" / "runs"
        self.runs.mkdir(parents=True)
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.runs.parent)})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("ROGUE_PLAY_GPU_POOL", None)

    def pair(self, shift, split_shift=None, **kw):
        base, run = self.runs / "base", self.runs / "run"
        for split in sg.SPLITS:
            write_run(base, rows(), split)
            write_run(run, rows((split_shift or {}).get(split, shift)), split, **kw)
        return run, base


class PerImageTests(FolderBase):
    def test_set_composite_is_the_mean_of_per_image_composites(self):
        data = rows(jitter=3)
        write_run(self.runs / "a", data, extra=True)
        got = sg.per_image(self.runs / "a", "dev")
        self.assertEqual(got["n"], 16)
        self.assertLessEqual(got["recon_err"], 6e-5)  # only the 4-decimal rounding of the JSON
        self.assertEqual({r["low_src"] for r in got["rows"].values()}, {"extra"})
        f = FILES[5]
        self.assertAlmostEqual(got["rows"][f]["composite"], sg.composite_of(data[f]))

    def test_missing_low_z_is_the_residual_of_the_set_mean(self):
        data = rows()
        write_run(self.runs / "a", data, extra=True)
        extra_path = self.runs / "a" / "score_extra_dev.json"
        extra = json.loads(extra_path.read_text())
        gone = "dev3_gym_s202.png"  # an T1 deletion: scored, then removed everywhere
        del extra["per_image"][gone]
        extra_path.write_text(json.dumps(extra))
        got = sg.per_image(self.runs / "a", "dev")
        self.assertEqual(got["rows"][gone]["low_src"], "residual")
        self.assertAlmostEqual(got["rows"][gone]["cel_low_z"], data[gone]["cel_low_z"], delta=0.009)

    def test_without_any_per_image_z_every_image_gets_the_set_mean(self):
        write_run(self.runs / "a", rows())
        got = sg.per_image(self.runs / "a", "dev")
        zs = {round(r["cel_low_z"], 6) for r in got["rows"].values()}
        self.assertEqual(len(zs), 1)
        self.assertLessEqual(got["recon_err"], 6e-5)

    def test_missing_or_broken_score_file(self):
        self.assertIsNone(sg.per_image(self.runs / "nope", "dev"))
        (self.runs / "bad").mkdir()
        (self.runs / "bad" / "score_dev_t1.json").write_text("{not json")
        self.assertIsNone(sg.per_image(self.runs / "bad", "dev"))

    def test_copied_images_have_an_exact_zero_delta(self):
        base = rows()
        run = rows({"dev5_cheer_stand": 0.05})
        for f in run:  # a different z source must not fake a change in copied images
            run[f] = dict(run[f], composite=0.0, cel_low_z=run[f]["cel_low_z"] + 0.3)
            base[f] = dict(base[f], composite=0.0)
        deltas, changed = sg.paired_deltas(run, base)
        self.assertEqual(changed, 2)
        self.assertEqual(deltas["cel_low_z"]["dev1_cap_s101.png"], 0.0)
        self.assertAlmostEqual(deltas["dino_cos"]["dev5_cheer_stand_s101.png"], 0.05)
        self.assertAlmostEqual(deltas["cel_low_z"]["dev5_cheer_stand_s202.png"], 0.3)


class AnalyseTests(FolderBase):
    def test_cuped_block_is_optional_and_keeps_the_plain_delta(self):
        run, base = self.pair({s: 0.06 for s in SHOTS})
        plain = sg.analyse(run, base, noise=NOISE, n_boot=100)
        self.assertNotIn("cuped", plain["dev"])
        with_cuped = sg.analyse(run, base, noise=NOISE, n_boot=100, cuped=True)
        self.assertEqual(with_cuped["dev"]["composite"]["delta"],
                         plain["dev"]["composite"]["delta"])
        cup = with_cuped["dev"]["cuped"]
        self.assertEqual(cup["n"], plain["dev"]["n_images"])
        self.assertEqual(cup["n_folds"], 8)
        self.assertFalse(cup["exploratory"])
        self.assertAlmostEqual(cup["mean_delta"], plain["dev"]["composite"]["delta"], places=5)
        self.assertEqual(with_cuped["sig"], plain["sig"])

    def test_cross_fitted_cuped_matches_a_manual_computation(self):
        groups = [f"shot{i}" for i in range(4) for _ in range(2)]
        x = [0.4 + 0.03 * i for i in range(8)]
        y = [1.5 * v + 0.002 * i for i, v in enumerate(x)]
        got = sg.cuped_delta(x, y, groups)
        self.assertEqual((got["n"], got["n_folds"]), (8, 4))
        self.assertTrue(got["exploratory"])  # n < 16
        adjusted, thetas = [], []
        for group in dict.fromkeys(groups):
            fit = [i for i, g in enumerate(groups) if g != group]
            mx = sum(x[i] for i in fit) / len(fit)
            my = sum(y[i] for i in fit) / len(fit)
            var = sum((x[i] - mx) ** 2 for i in fit) / len(fit)
            theta = sum((x[i] - mx) * (y[i] - my) for i in fit) / len(fit) / var
            thetas.append(theta)
            for i, g in enumerate(groups):
                if g == group:
                    adjusted.append((y[i] - x[i]) - (theta - 1.0) * (x[i] - mx))
        self.assertAlmostEqual(got["theta"], sum(thetas) / len(thetas), places=6)
        self.assertAlmostEqual(got["cuped_mean_delta"], sum(adjusted) / len(adjusted), places=6)
        self.assertAlmostEqual(got["var_cuped"], sum(
            (v - sum(adjusted) / len(adjusted)) ** 2 for v in adjusted) / len(adjusted), places=8)

    def test_cuped_cli_flag(self):
        run, _base = self.pair({s: 0.06 for s in SHOTS})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sg.main(["run", run.name, "--base", "base", "--cuped", "--json"])
        self.assertEqual(rc, 0)
        self.assertIn("cuped", json.loads(buf.getvalue())["dev"])

    def test_full_rerender_with_a_large_gain_is_real(self):
        run, base = self.pair({s: 0.06 for s in SHOTS})
        res = sg.analyse(run, base, noise=NOISE, n_boot=300)
        self.assertEqual(res["sig"], "real")
        dev = res["dev"]
        self.assertEqual((dev["n_images"], dev["n_changed"]), (16, 16))
        self.assertAlmostEqual(dev["composite"]["delta"], 0.35 * 0.06, places=4)
        self.assertAlmostEqual(dev["reported_delta"], 0.021, places=4)
        self.assertAlmostEqual(dev["noise"]["se"], 0.005)
        self.assertEqual(dev["composite"]["shots_improved"], 8)
        self.assertEqual(dev["dino_cos"]["shots_improved"], 8)
        self.assertEqual(dev["cel_low_z"]["shots_unchanged"], 8)
        self.assertTrue(res["slots"]["cross_slot_possible"])

    def test_small_gain_is_noise_and_tradeoff_is_mixed(self):
        run, base = self.pair({s: 0.01 for s in SHOTS})
        self.assertEqual(sg.analyse(run, base, noise=NOISE, n_boot=200)["sig"], "noise")
        run, base = self.pair(None, split_shift={"dev": {s: 0.01 for s in SHOTS},
                                                 "eval": {s: 0.09 for s in SHOTS}})
        res = sg.analyse(run, base, noise=NOISE, n_boot=200)
        self.assertEqual((res["dev"]["noise"]["label"], res["eval"]["noise"]["label"]), ("noise", "real"))
        self.assertEqual(res["sig"], "mixed")

    def test_shot_local_change_has_a_smaller_floor(self):
        run, base = self.pair({"dev5_cheer_stand": 0.14})
        res = sg.analyse(run, base, noise=NOISE, n_boot=300)
        dev = res["dev"]
        self.assertEqual(dev["n_changed"], 2)
        self.assertAlmostEqual(dev["noise"]["se"], 0.02 * math.sqrt(2) / 16, places=5)
        self.assertAlmostEqual(dev["composite"]["delta"], 0.35 * 0.14 * 2 / 16, places=4)
        self.assertEqual(dev["noise"]["label"], "real")
        self.assertEqual(dev["composite"]["shots_unchanged"], 7)
        self.assertFalse(dev["composite"]["ci_excludes_zero"])  # one shot cannot speak for all shots
        self.assertFalse(dev["composite"]["one_shot_carries"])

    def test_render_state_allowance_raises_the_floor(self):
        run, base = self.pair({s: 0.03 for s in SHOTS})  # +0.0105, se 0.005, floor 0.0098
        self.assertEqual(sg.analyse(run, base, noise=NOISE, n_boot=100)["dev"]["noise"]["label"], "real")
        shifted = {sp: dict(NOISE[sp], slot_bias=0.002) for sp in sg.SPLITS}
        res = sg.analyse(run, base, noise=shifted, n_boot=100)["dev"]["noise"]
        self.assertEqual((res["state_allowance"], res["label"]), (0.002, "noise"))
        self.assertAlmostEqual(res["floor95"], 1.959964 * 0.005 + 0.002, places=5)

    def test_no_change_is_noise_with_zero_floor(self):
        run, base = self.pair(None)
        res = sg.analyse(run, base, noise=NOISE, n_boot=100)
        self.assertEqual(res["dev"]["n_changed"], 0)
        self.assertEqual(res["dev"]["noise"]["label"], "noise")
        self.assertEqual(res["sig"], "noise")

    def test_slots_from_gpu_slot_file(self):
        run, base = self.pair({s: 0.06 for s in SHOTS})
        (run / "gpu_slot.txt").write_text("1\n")
        (base / "gpu_slot.txt").write_text("1\n")
        res = sg.analyse(run, base, noise=NOISE, n_boot=100)
        self.assertEqual(res["slots"], {"run": 1, "base": 1, "cross_slot_possible": False})
        (base / "gpu_slot.txt").write_text("0\n")
        self.assertTrue(sg.analyse(run, base, noise=NOISE, n_boot=100)["slots"]["cross_slot_possible"])

    def test_write_and_measured_noise_file(self):
        run, _base = self.pair({s: 0.03 for s in SHOTS},
                               summary={"base": "base", "shots": "all"})
        (self.runs / "_claude_lab").mkdir()
        (self.runs / "_claude_lab" / sg.NOISE_FILE).write_text(json.dumps(
            {"dev": {"pair_sd": 0.001}, "eval": {"pair_sd": 0.5}, "source": "file"}))
        res = sg.write_for_run(run)
        saved = json.loads((run / "significance.json").read_text())
        self.assertEqual(saved, json.loads(json.dumps(res)))
        self.assertEqual(saved["noise_source"], "file")
        self.assertEqual(saved["base"], "base")
        self.assertEqual((saved["dev"]["noise"]["label"], saved["eval"]["noise"]["label"]), ("real", "noise"))
        self.assertEqual(saved["sig"], "mixed")

    def test_write_for_run_never_raises(self):
        self.assertIsNone(sg.write_for_run(self.runs / "missing"))
        self.assertIsNone(sg.write_for_run(self.runs / "missing", "also_missing"))

    def test_built_in_noise_floor_is_filled_in(self):
        for split in sg.SPLITS:
            self.assertGreater(sg.DEFAULT_NOISE[split]["pair_sd"], 0.0)
        self.assertEqual(sg.load_noise(self.runs), sg.DEFAULT_NOISE)

    def test_exp_writes_significance_next_to_summary(self):
        run, _base = self.pair({s: 0.06 for s in SHOTS})
        exp.write_significance(run, "base", sys.executable)
        saved = json.loads((run / "significance.json").read_text())
        self.assertEqual(saved["run"], "run")
        self.assertIn(saved["sig"], ("real", "noise", "mixed"))
        exp.write_significance(run, "base", str(self.runs / "no-such-python"))  # must not raise

    def test_multi_seed_merge(self):
        base, run = rows(), rows({s: 0.02 for s in SHOTS})
        more = {f.replace("_s101", "_s303").replace("_s202", "_s404"): r for f, r in rows().items()}
        more_run = {f: dict(r, dino_cos=r["dino_cos"] + 0.02) for f, r in more.items()}
        for name, data in (("b1", base), ("b2", more), ("r1", run), ("r2", more_run)):
            for split in sg.SPLITS:
                write_run(self.runs / name, data, split, extra=True)
        res = sg.analyse_multi([self.runs / "r1", self.runs / "r2"], [self.runs / "b1", self.runs / "b2"],
                               noise=NOISE, n_boot=200)
        self.assertEqual(res["dev"]["n_images"], 32)
        self.assertEqual(res["dev"]["seeds"], ["101", "202", "303", "404"])
        self.assertAlmostEqual(res["dev"]["composite"]["delta"], 0.007, places=4)
        self.assertAlmostEqual(res["dev"]["noise"]["se"], 0.02 / math.sqrt(32), places=5)
        self.assertEqual(res["dev"]["noise"]["df_own"], 24)

    def six_seed_folders(self, extra: bool = True) -> None:
        """r1/b1 on seeds 101/202; r2/b2 on 303/404 with their configs. Every image gains 0.007."""
        def fresh(data):
            return {f.replace("_s101", "_s303").replace("_s202", "_s404"): r for f, r in data.items()}
        base, run = rows(), rows({s: 0.02 for s in SHOTS})
        for name, data, seeds in (("b1", base, [101, 202]), ("b2", fresh(base), [303, 404]),
                                  ("r1", run, [101, 202]), ("r2", fresh(run), [303, 404])):
            for split in sg.SPLITS:
                write_run(self.runs / name, data, split, extra=extra)
            (self.runs / name / "config.json").write_text(json.dumps({"workflow_defaults": {"seeds": seeds}}))

    def multi(self, run: str, base: str) -> dict | None:
        return sg.analyse_multi(sg._folders(run, self.runs), sg._folders(base, self.runs), noise=NOISE, n_boot=100)

    def test_multi_seed_merge_ignores_stale_copies_in_any_folder_order(self):
        self.six_seed_folders()
        # What exp.py used to leave behind: the fresh-seed run r2 also holds (and scored)
        # the old base's s101/s202 images. Listed first, they replaced r1's own renders.
        for split in sg.SPLITS:
            stale = sg.per_image(self.runs / "b1", split)["rows"] | sg.per_image(self.runs / "r2", split)["rows"]
            write_run(self.runs / "r2", stale, split, extra=True)
        for run, base in (("r1+r2", "b1+b2"), ("r2+r1", "b2+b1")):
            res = self.multi(run, base)["dev"]
            self.assertEqual((res["n_images"], res["n_changed"]), (32, 32), run)
            self.assertAlmostEqual(res["composite"]["delta"], 0.007, places=4)

    def test_multi_seed_merge_says_why_it_cannot_measure_images(self):
        # Without cv2 or score_extra the images on disk have no cel_low_z of their own.
        # They were dropped silently: "no per-image scores to compare", or fewer seeds.
        self.six_seed_folders(extra=False)
        for name in ("r1", "r2", "b1", "b2"):
            (self.runs / name / "images").mkdir()
            for f in json.loads((self.runs / name / "score_dev_t1.json").read_text())["per_image"]:
                (self.runs / name / "images" / f["file"]).write_bytes(b"not decoded")
        with patch.object(sg, "ref_low", return_value=None):
            with self.assertRaisesRegex(ValueError, "cel_low_z.*cv2"):
                self.multi("r1+r2", "b1+b2")
            with patch("sys.stderr") as err:
                self.assertEqual(sg.main(["run", "r1+r2", "--base", "b1+b2"]), 1)
            self.assertIn("cv2", "".join(str(c.args[0]) for c in err.write.call_args_list))
            # Only one folder affected: an error, not a verdict on the other folder's seeds.
            for name in ("r1", "b1"):
                for split in sg.SPLITS:
                    write_run(self.runs / name, rows(), split, extra=True)
            with self.assertRaisesRegex(ValueError, "r2"):
                self.multi("r1+r2", "b1+b2")

    def test_multi_seed_merge_refuses_missing_or_unmatched_seed_sets(self):
        self.six_seed_folders()
        with self.assertRaisesRegex(ValueError, "r2_typo"):
            self.multi("r1+r2_typo", "b1+b2")
        with self.assertRaisesRegex(ValueError, "seeds differ"):
            self.multi("r1+r2", "b1")
        with self.assertRaisesRegex(ValueError, "r1_again"):  # two different renders of one image
            write_run(self.runs / "r1_again", rows({s: 0.05 for s in SHOTS}), extra=True)
            self.multi("r1+r1_again", "b1")
        # A '+' only in --base is a merge too, not one folder called "b1+b2".
        with patch("sys.stderr") as err:
            self.assertEqual(sg.main(["run", "r1", "--base", "b1+b2"]), 1)
        self.assertIn("seeds differ", "".join(str(c.args[0]) for c in err.write.call_args_list))

    def test_multi_seed_merge_still_drops_an_image_deleted_from_disk(self):
        self.six_seed_folders()
        gone = "dev3_gym_s404.png"  # T1 deletion: still in the score file, gone everywhere else
        for split in sg.SPLITS:
            path = self.runs / "b2" / f"score_extra_{split}.json"
            extra = json.loads(path.read_text())
            del extra["per_image"][gone]
            path.write_text(json.dumps(extra))
        res = self.multi("r1+r2", "b1+b2")["dev"]
        self.assertEqual((res["n_images"], res["seeds"]), (31, ["101", "202", "303", "404"]))


class NoiseFromFoldersTests(FolderBase):
    def test_seed_pair_and_same_config_noise(self):
        a = rows()
        b = {f.replace("_s101", "_s303").replace("_s202", "_s404"): r for f, r in rows().items()}
        write_run(self.runs / "a", a, extra=True)
        write_run(self.runs / "b", b, extra=True)
        seed = sg.seed_noise([[self.runs / "a", self.runs / "b"]], "dev")
        self.assertEqual((seed["df"], seed["n_images"]), (24, 32))
        # Each shot holds two values twice: x, x, y, y with y - x = one index step.
        step = 0.35 * 0.004 - 0.05 * 0.05
        self.assertAlmostEqual(seed["seed_sd"], abs(step) * math.sqrt(1 / 3), places=4)

        # A candidate that gains +0.04 dino_cos on s101 and +0.00 on s202 of every shot.
        cand = rows({f: 0.04 for f in FILES if f.endswith("_s101.png")})
        cand = {f: (r if f.endswith("_s101.png") else dict(r, siglip_cos=r["siglip_cos"] + 0.0001))
                for f, r in cand.items()}
        write_run(self.runs / "c", cand, extra=True)
        pair = sg.pair_noise([([self.runs / "c"], [self.runs / "a"])], "dev")
        d1, d2 = 0.35 * 0.04, 0.25 * 0.0001
        self.assertAlmostEqual(pair["pair_sd"], abs(d1 - d2) / math.sqrt(2), places=4)
        self.assertEqual(pair["df"], 8)
        only = sg.pair_noise([([self.runs / "c"], [self.runs / "a"], ["dev1_cap"])], "dev")
        self.assertEqual((only["df"], only["n_images"]), (1, 2))

        same = sg.same_config_noise([(self.runs / "a", self.runs / "a")], "dev")
        self.assertEqual((same["n_images"], same["bias"], same["sd"], same["n_identical"]), (16, 0.0, 0.0, 16))
        drift = sg.same_config_noise([(self.runs / "c", self.runs / "a")], "dev")
        self.assertAlmostEqual(drift["bias"], (d1 + d2) / 2, places=4)
        self.assertAlmostEqual(drift["max_abs"], d1, places=4)


class JudgeTests(unittest.TestCase):
    def sig(self, dev, ev):
        def blk(x):
            return None if x is None else {"composite": {"delta": x[0]}, "noise": {"label": x[1]}}
        return {"dev": blk(dev), "eval": blk(ev)}

    def test_judgements(self):
        j = sg.judge
        self.assertEqual(j("keep", self.sig((0.01, "real"), (0.002, "noise"))), "supported")
        self.assertEqual(j("candidate (note)", self.sig((0.001, "noise"), (0.002, "noise"))), "within noise")
        self.assertEqual(j("drop", self.sig((-0.02, "real"), (-0.02, "real"))), "supported")
        self.assertEqual(j("drop", self.sig((0.0, "noise"), (0.02, "real"))), "flips")
        self.assertEqual(j("keep", self.sig((-0.02, "real"), None)), "flips")
        self.assertEqual(j("drop", self.sig((-0.07, "real"), (0.02, "real"))), "mixed")
        self.assertEqual(j("locked", self.sig((0.03, "real"), (0.06, "real"))), "supported")
        self.assertEqual(j("pending", self.sig((0.03, "real"), (0.06, "real"))), "n/a")
        self.assertEqual(j("invalid (control)", self.sig((0.0, "noise"), (0.0, "noise"))), "n/a")
        self.assertEqual(j("keep", None), "n/a")


class RoutesTests(FolderBase):
    def test_list_and_detail_expose_significance(self):
        run, base = self.pair({s: 0.06 for s in SHOTS}, summary={"base": "base", "shots": "all"})
        (run / "config.json").write_text("{}")
        (base / "config.json").write_text("{}")
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}
        self.assertIsNone(listed["run"]["sig"])
        self.assertIsNone(rr.get_run("run")["significance"])
        sg.write(run, base, noise=NOISE, n_boot=200)
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}
        self.assertEqual(listed["run"]["sig"], "real")
        self.assertIsNone(listed["base"]["sig"])
        detail = rr.get_run("run")["significance"]
        self.assertEqual(detail["sig"], "real")
        self.assertEqual(detail["dev"]["composite"]["shots_improved"], 8)
        json.dumps(rr.get_run("run"))  # the detail stays JSON-serialisable

    def test_garbage_significance_file_is_ignored(self):
        run, _base = self.pair(None)
        (run / "config.json").write_text("{}")
        (run / "significance.json").write_text("[1, 2")
        self.assertIsNone(rr.get_run("run")["significance"])
        (run / "significance.json").write_text(json.dumps({"sig": "certain"}))
        self.assertIsNone({r["name"]: r for r in rr.list_runs()["runs"]}["run"]["sig"])
        self.assertEqual(rr.get_run("run")["significance"], {"sig": "certain"})


class SuiteConsistencyTests(unittest.TestCase):
    def test_hellinger_and_cosine(self):
        self.assertEqual(sc.hellinger([0.5, 0.5, 0.0], [0.5, 0.5, 0.0]), 0.0)
        self.assertAlmostEqual(sc.hellinger([1.0, 0.0], [0.0, 1.0]), 1.0)
        self.assertAlmostEqual(sc.cosine([1.0, 0.0], [1.0, 1.0]), 1 / math.sqrt(2))
        self.assertEqual(sc.cosine([0.0, 0.0], [1.0, 1.0]), 0.0)

    def test_pair_stats_separates_seeds_of_one_shot(self):
        names = ["dev1_cap_s101.png", "dev1_cap_s202.png", "dev2_bucket_s101.png", "dev2_bucket_s202.png"]
        vecs = [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]]
        st = sc.pair_stats(names, vecs, sc.cosine)
        self.assertEqual((st["n_cross"], st["n_same"]), (4, 2))
        self.assertEqual((st["cross"], st["same_shot"]), (0.0, 1.0))
        # Reference frames: every frame is its own shot.
        og = sc.pair_stats(names, vecs, sc.cosine, groups=["a", "b", "c", "d"])
        self.assertEqual(og["n_cross"], 6)
        self.assertNotIn("same_shot", og)
        self.assertAlmostEqual(og["cross"], 2 / 6, places=5)


if __name__ == "__main__":
    unittest.main()
