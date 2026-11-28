"""The /lore/portrait route: mapping, tiers, safe mask, loud failures."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.jobs import repo_root
from src.artlab.server import serve
from src.dashboard import lore_index, lore_portraits
from src.dashboard.lore_index import LoreIndexError, build_index

EXPECTED_GAPS = {"thalassa", "tsuki", "client", "childhood_friend", "louise", "maelis", "kestra", "victoria"}


class PortraitMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = repo_root()
        cls.index = build_index(cls.repo)
        cls.by_id = {c["id"]: c for c in cls.index["characters"]}

    def test_every_character_has_portrait_block(self) -> None:
        for char in self.index["characters"]:
            portrait = char["portrait"]
            if portrait["available"]:
                self.assertTrue(portrait["path"].endswith((".jpg", ".png")), portrait)
                self.assertTrue((self.repo / portrait["path"]).is_file())
                self.assertEqual(
                    portrait["url_full"],
                    f"/lore/portrait/{char['id']}?size=full&safe=0")
                self.assertEqual(
                    portrait["url_thumb"],
                    f"/lore/portrait/{char['id']}?size=thumb&safe=0")
                self.assertEqual(portrait["source"]["file"], portrait["path"])
            else:
                self.assertIsNone(portrait["tier"])
                self.assertIsNone(portrait["url_full"])
                self.assertIsNone(portrait["source"])

    def test_gaps_match_intention(self) -> None:
        gaps = {c["id"] for c in self.index["characters"]
                if not c["portrait"]["available"]}
        self.assertEqual(gaps, EXPECTED_GAPS)

    def test_tiers_never_guessed(self) -> None:
        # No concept still is tracked in the manifest today, so no portrait
        # may claim a tier. When manifest rows appear they flow through.
        manifest = json.loads(
            (self.repo / lore_portraits.MANIFEST_REL).read_text(encoding="utf-8"))
        rows = {row.get("path"): row for row in manifest.get("assets", [])}
        for char in self.index["characters"]:
            portrait = char["portrait"]
            if not portrait["available"]:
                continue
            row = rows.get("res://" + portrait["path"].split("/", 1)[1])
            if row is None:
                self.assertIsNone(portrait["tier"], char["id"])
            else:
                self.assertEqual(portrait["tier"], row.get("tier"))
                self.assertEqual(portrait["source"]["manifest"], row.get("id"))

    def test_serve_original_bytes(self) -> None:
        for cid in ("charlotte", "circlet_guard"):
            data, ctype = lore_portraits.serve_portrait(
                self.repo, cid, size="full", safe=False)
            rel = self.by_id[cid]["portrait"]["path"]
            self.assertEqual(data, (self.repo / rel).read_bytes())
            self.assertEqual(ctype, "image/png" if rel.endswith(".png") else "image/jpeg")

    def test_serve_thumb_is_alias_today(self) -> None:
        full, _ = lore_portraits.serve_portrait(self.repo, "sabine", size="full", safe=False)
        thumb, _ = lore_portraits.serve_portrait(self.repo, "sabine", size="thumb", safe=False)
        self.assertEqual(full, thumb)

    def test_safe_masks_everything_until_tiers_exist(self) -> None:
        # All tiers are null today, so safe mode masks every mapped portrait
        # and never leaks original bytes.
        for char in self.index["characters"]:
            if not char["portrait"]["available"]:
                continue
            data, ctype = lore_portraits.serve_portrait(
                self.repo, char["id"], size="full", safe=True)
            self.assertEqual(ctype, "image/png", char["id"])
            self.assertEqual(data, lore_portraits.mask_png(), char["id"])

    def test_mask_is_deterministic_and_tiny(self) -> None:
        self.assertEqual(lore_portraits.mask_png(), lore_portraits.mask_png())
        self.assertLess(len(lore_portraits.mask_png()), 4096)

    def test_unavailable_raises_keyerror(self) -> None:
        for cid in EXPECTED_GAPS:
            with self.assertRaises(KeyError):
                lore_portraits.serve_portrait(self.repo, cid, size="full", safe=False)

    def test_bad_size_fails(self) -> None:
        with self.assertRaises(LoreIndexError):
            lore_portraits.serve_portrait(self.repo, "charlotte", size="huge", safe=False)

    def test_mapped_file_missing_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"placeholder")
            manifest_dst = repo / lore_portraits.MANIFEST_REL
            manifest_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo / lore_portraits.MANIFEST_REL, manifest_dst)
            ok = lore_portraits.portrait_map(repo, ["charlotte"])
            self.assertTrue(ok["charlotte"]["available"])
            dst.unlink()
            with self.assertRaises(LoreIndexError):
                lore_portraits.portrait_map(repo, ["charlotte"])

    def test_t0_manifest_row_unmasks_in_safe_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"fake-jpeg-bytes")
            manifest = {"schema_version": 1, "assets": [{
                "id": "concept.charlotte.neutral_locked",
                "path": "res://art/concepts/character-1/neutral-locked.jpg",
                "kind": "concept_still",
                "tier": "T0",
                "status": "locked",
            }]}
            manifest_path = repo / lore_portraits.MANIFEST_REL
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            data, ctype = lore_portraits.serve_portrait(repo, "charlotte", size="full", safe=True)
            self.assertEqual((data, ctype), (b"fake-jpeg-bytes", "image/jpeg"))
            record = lore_portraits.portrait_map(repo, ["charlotte"])["charlotte"]
            self.assertEqual(record["tier"], "T0")
            self.assertEqual(record["source"]["manifest"], "concept.charlotte.neutral_locked")


class PortraitEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def _get(self, path: str) -> tuple[int, bytes, str]:
        request = urllib.request.Request(self.base + path, method="GET")
        request.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read(), response.headers.get_content_type()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, exc.read(), exc.headers.get_content_type()
            finally:
                exc.close()

    def test_serves_original(self) -> None:
        status, body, ctype = self._get("/lore/portrait/charlotte?size=full&safe=0")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/jpeg")
        rel = lore_portraits.PORTRAITS["charlotte"]
        self.assertEqual(body, (repo_root() / rel).read_bytes())

    def test_safe_masks(self) -> None:
        status, body, ctype = self._get("/lore/portrait/charlotte?safe=1")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/png")
        self.assertEqual(body, lore_portraits.mask_png())

    def test_thumb_alias(self) -> None:
        _, full, _ = self._get("/lore/portrait/sabine?size=full")
        _, thumb, _ = self._get("/lore/portrait/sabine?size=thumb")
        self.assertEqual(full, thumb)

    def test_unknown_and_unavailable_404(self) -> None:
        for cid in ("nobody", "thalassa", "client"):
            status, body, ctype = self._get(f"/lore/portrait/{cid}")
            self.assertEqual(status, 404, cid)
            self.assertEqual(ctype, "application/json")
            self.assertIn(b"no portrait", body)

    def test_bad_size_400(self) -> None:
        status, _, _ = self._get("/lore/portrait/charlotte?size=huge")
        self.assertEqual(status, 400)

    def test_index_exposes_portrait_urls(self) -> None:
        status, body, ctype = self._get("/lore/index")
        self.assertEqual(status, 200)
        index = json.loads(body.decode())
        charlotte = next(c for c in index["characters"] if c["id"] == "charlotte")
        self.assertTrue(charlotte["portrait"]["available"])
        self.assertIn("url_full", charlotte["portrait"])


if __name__ == "__main__":
    unittest.main()
