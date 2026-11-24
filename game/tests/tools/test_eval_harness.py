"""Tests for the Charlotte evaluation harness (#165), CPU only, synthetic images."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "game/tools/art/lora_training"))
import eval_harness as eh  # noqa: E402


class EvalHarnessTest(unittest.TestCase):
    def test_plan_has_seven_probes_and_three_arms(self) -> None:
        p = eh.plan()
        self.assertEqual(len(p["probes"]), 7)
        self.assertEqual(len(p["cells"]), 3 * 7 * len(eh.SEEDS))
        control = [q for q in p["probes"] if not q["trigger"]]
        self.assertEqual(len(control), 1)
        self.assertNotIn(eh.TRIGGER, control[0]["prompt"])

    def test_shared_held_out_drops_rejected_and_unshared(self) -> None:
        a = [{"file": "1", "owner_status": "ok"}, {"file": "2", "owner_status": eh.REJECTED},
             {"file": "3", "owner_status": "ok"}]
        b = [{"file": "1", "owner_status": "ok"}, {"file": "3", "owner_status": "ok"}]
        self.assertEqual(eh.shared_held_out(a, b), ["1", "3"])

    def test_score_prefers_the_matching_reference(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (64, 64), (200, 30, 30)).save(d / "ref_red.png")
            Image.new("RGB", (64, 64), (20, 40, 220)).save(d / "ref_blue.png")
            gen = d / "gen"; gen.mkdir()
            Image.new("RGB", (64, 64), (205, 28, 33)).save(gen / "a__p1-recall__11.png")
            rep = eh.score(gen, [{"file": str(d / "ref_red.png")}, {"file": str(d / "ref_blue.png")}])
            self.assertEqual(len(rep["rows"]), 1)
            self.assertTrue(rep["rows"][0]["nearest_heldout"].endswith("ref_red.png"))
            self.assertGreater(rep["rows"][0]["hsv_best"], 0.5)
            self.assertTrue(rep["advisory"])

    def test_backends_report_missing_weights_without_downloading(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            status = eh.optional_backends(Path(d))
            self.assertTrue(all(v is not None for k, v in status.items() if k != "lpips"))
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_fetch_script_refuses_without_go(self) -> None:
        r = subprocess.run(["bash", str(ROOT / "game/tools/art/lora_training/fetch_eval_weights.sh")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_manifest_lists_licences(self) -> None:
        m = json.loads((ROOT / "game/tools/art/lora_training/eval_weights_manifest.json").read_text())
        self.assertTrue(all(w["licence"] for w in m["weights"]))


if __name__ == "__main__":
    unittest.main()
