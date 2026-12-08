"""Blind pair review: gating, sandbox, isolation, sealing."""

from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.png_edit import encode_png
from src.artlab.server import serve
from src.dashboard.review.blind import pairs as blind
from src.shared.errors import JobError


def _png() -> bytes:
    row = bytearray((1, 2, 3) * 4)
    return encode_png(4, 2, 3, [bytearray(row), bytearray(row)])


class BlindTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name,
                                      "ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_PACKS")
        os.environ["ROGUE_PLAY_PACKS"] = self._tmp.name
        self.addCleanup(lambda: os.environ.pop("ROGUE_PLAY_PACKS", None) if self._old is None else os.environ.__setitem__("ROGUE_PLAY_PACKS", self._old))
        pack = Path(self._tmp.name) / "p1"
        (pack / "public").mkdir(parents=True)
        (pack / "PRIVATE").mkdir()
        rows = []
        for n, (left_base, variant) in enumerate([(True, "void"), (False, "void"), (True, "b2")], 1):
            (pack / "public" / f"pair_{n:02d}.png").write_bytes(_png())
            base = {"pair": f"Pair {n:02d}", "source": "x/B0_v11_rerun_seed1.png", "variant": "baseline", "seed": "1"}
            cand = {"pair": f"Pair {n:02d}", "source": f"x/{variant}_SECRET.png", "variant": variant, "seed": "1"}
            rows.append({**base, "cell": "L" if left_base else "R"})
            rows.append({**cand, "cell": "R" if left_base else "L"})
        with (pack / "PRIVATE" / "mapping.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["pair", "source", "variant", "seed", "cell"])
            w.writeheader()
            w.writerows(rows)

    def _picks(self, choice="left"):
        return {f"{n:02d}": {"choice": choice, "note": "n", "criteria": {"c1": "right"}} for n in (1, 2, 3)}

    def test_info_never_exposes_mapping_before_reveal(self):
        text = json.dumps(blind.pack_info("p1")) + json.dumps(blind.get_review("p1", "Overseer"))
        for secret in ("SECRET", "B0_v11", "void", "b2", "PRIVATE"):
            self.assertNotIn(secret, text)
        self.assertEqual(blind.pack_info("p1")["pairs"], ["01", "02", "03"])

    def test_path_sandbox(self):
        for bad in ("../x", "p1/..", "P1", "", "a" * 80):
            with self.assertRaises(JobError):
                blind.pack_info(bad)
        for bad in ("../01", "1", "01.png", "aa"):
            with self.assertRaises(JobError):
                blind.pair_image("p1", bad)
        with self.assertRaises(JobError):
            blind.save_review("p1", "../evil", [], {}, False)
        self.assertEqual(blind.pair_image("p1", "01")[:4], b"\x89PNG")

    def test_submit_requires_all_pairs_and_seals(self):
        blind.save_review("p1", "Overseer", ["gloss"], {"01": {"choice": "left"}}, False)
        with self.assertRaises(JobError):
            blind.save_review("p1", "Overseer", ["gloss"], {"01": {"choice": "left"}}, True)
        with self.assertRaises(JobError):
            blind.save_review("p1", "Overseer", [], {"01": {"choice": "best"}}, False)
        blind.save_review("p1", "Overseer", ["gloss"], self._picks(), True)
        with self.assertRaises(JobError):
            blind.save_review("p1", "Overseer", [], self._picks("right"), False)
        sealed = blind.get_review("p1", "Overseer")
        self.assertEqual(sealed, {"reviewer": "Overseer", "exists": True, "submitted": True})

    def test_reviewer_isolation_and_atomic_files(self):
        blind.save_review("p1", "Ana", ["a"], self._picks(), True)
        blind.save_review("p1", "Bo", ["b"], {"02": {"choice": "right"}}, False)
        self.assertNotIn("picks", blind.get_review("p1", "Ana"))
        self.assertEqual(blind.get_review("p1", "Bo")["picks"]["02"]["choice"], "right")
        files = sorted(p.name for p in (Path(self._tmp.name) / "p1" / "reviews").iterdir())
        self.assertEqual(files, ["ana.json", "bo.json"])

    def test_reveal_gating_and_counts_without_verdict(self):
        with self.assertRaises(JobError):
            blind.reveal("p1", True)  # no reviews
        blind.save_review("p1", "Ana", [], self._picks("left"), True)
        blind.save_review("p1", "Bo", [], {"01": {"choice": "right"}}, False)
        with self.assertRaises(JobError):
            blind.reveal("p1", False)
        with self.assertRaises(JobError):
            blind.reveal("p1", True)  # Bo not submitted
        blind.save_review("p1", "Bo", [], self._picks("neither"), True)
        out = blind.reveal("p1", True)
        # pairs 1 and 3 have baseline left, pair 2 baseline right; Ana always picks left
        self.assertEqual(out["counts"]["void"], {"baseline": 1, "candidate": 1, "neither": 2})
        self.assertEqual(out["counts"]["b2"], {"baseline": 1, "neither": 1})
        self.assertIn("pair,variant,seed,left_is", out["csv"])
        for word in ("winner", "best", "pass", "fail", "rank"):
            self.assertNotIn(word, json.dumps({k: out[k] for k in ("counts", "per_reviewer", "note")}).replace("no ranking or verdict", ""))
        with self.assertRaises(JobError):
            blind.save_review("p1", "Cy", [], self._picks(), False)  # locked after reveal
        self.assertTrue(blind.pack_info("p1")["revealed"])

    def test_http_routes(self):
        headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        with urllib.request.urlopen(urllib.request.Request(f"{base}/blind/p1", headers=headers)) as r:
            self.assertEqual(json.load(r)["pairs"], ["01", "02", "03"])
        with urllib.request.urlopen(urllib.request.Request(f"{base}/blind/p1/pair?n=02", headers=headers)) as r:
            self.assertEqual(r.headers["Content-Type"], "image/png")
        req = urllib.request.Request(f"{base}/blind/p1/reveal", data=b"{}", method="POST",
                                     headers={**headers, "content-type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)
        ctx.exception.close()


if __name__ == "__main__":
    unittest.main()
