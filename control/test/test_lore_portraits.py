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

from rp_host import HOST as REPO_ROOT, needs_host
from src.dashboard.lore import index as lore_index
from src.dashboard.lore import portraits as lore_portraits
from src.dashboard.lore.index import LoreIndexError, build_index
from src.server import serve
from src.server.accounts import bootstrap_overseer

EXPECTED_GAPS = {"client", "childhood_friend", "louise", "maelis", "kestra", "victoria"}


def _manifest_rows_by_path(repo: Path) -> dict:
    rows = {}
    for rel in (lore_portraits.MANIFEST_REL, lore_portraits.CONCEPTS_MANIFEST_REL):
        data = json.loads((repo / rel).read_text(encoding="utf-8"))
        for row in data.get("assets", []):
            rows[row.get("path")] = row
    return rows


@needs_host("docs/design/bibles/lore_bible.md")
class PortraitMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = REPO_ROOT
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
        # Tiers come only from the two manifests (game assets + concept
        # stills), matched by res:// path — never from filenames or hunches.
        rows = _manifest_rows_by_path(self.repo)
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

    def test_concept_manifest_covers_every_mapped_portrait(self) -> None:
        # Every mapped still is registered in the concept manifest (tier set
        # by Overseer Cross, all T1 at writing): the index and Safe Share
        # rely on that registration.
        rows = _manifest_rows_by_path(self.repo)
        for char in self.index["characters"]:
            portrait = char["portrait"]
            if not portrait["available"]:
                continue
            self.assertIn("res://" + portrait["path"].split("/", 1)[1], rows,
                          f"{char['id']}: portrait still not in a manifest")

    def test_thalassa_and_tsuki_repointed(self) -> None:
        thalassa = self.by_id["thalassa"]["portrait"]
        self.assertTrue(thalassa["available"])
        self.assertEqual(thalassa["path"], "game/art/concepts/boss-1/thalassa-combat.jpg")
        self.assertIsNone(thalassa["crop"])
        tsuki = self.by_id["tsuki"]["portrait"]
        self.assertTrue(tsuki["available"])
        self.assertEqual(len(tsuki["crop"]), 4)
        self.assertEqual(tsuki["source"]["file"], tsuki["path"])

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

    def test_safe_masks_everything_not_t0(self) -> None:
        # Every mapped portrait is registered above T0 today (all concept
        # stills are T1), so safe mode masks each one and never leaks
        # original bytes.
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

    def _repo_with_crop(self, tmp: str, crop: object) -> Path:
        repo = Path(tmp)
        rel = lore_portraits.PORTRAITS["tsuki"]["path"]
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.repo / rel, dst)
        for manifest_rel in (lore_portraits.MANIFEST_REL, lore_portraits.CONCEPTS_MANIFEST_REL):
            m_dst = repo / manifest_rel
            m_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo / manifest_rel, m_dst)
        original = lore_portraits.PORTRAITS["tsuki"]
        lore_portraits.PORTRAITS["tsuki"] = {"path": rel, "crop": crop}
        self.addCleanup(lambda: lore_portraits.PORTRAITS.__setitem__("tsuki", original))
        return repo

    def test_bad_crop_rects_fail_loudly(self) -> None:
        for bad in ([0.9, 0.0, 0.2, 0.2], [-0.1, 0.0, 0.5, 0.5], [0.0, 0.0, 0.0, 0.5],
                    [0.0, 0.0, 1.0, 0.5, 0.1], "nope", [0.0, 0.0, "a", 0.5]):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(crop=bad):
                repo = self._repo_with_crop(tmp, bad)
                with self.assertRaises(LoreIndexError):
                    lore_portraits.portrait_map(repo, ["tsuki"])

    def test_crop_serves_derivative_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo_with_crop(tmp, [0.10, 0.58, 0.24, 0.35])
            data_dir = Path(tmp) / "data"
            derivative = data_dir / "atlas" / "portraits" / "tsuki.jpg"
            derivative.parent.mkdir(parents=True)
            derivative.write_bytes(b"cropped-derivative")
            env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(data_dir)})
            env.start()
            self.addCleanup(env.stop)
            data, ctype = lore_portraits.serve_portrait(repo, "tsuki", size="full", safe=False)
            self.assertEqual((data, ctype), (b"cropped-derivative", "image/jpeg"))
            # safe mode still masks, derivative or not
            data, ctype = lore_portraits.serve_portrait(repo, "tsuki", size="full", safe=True)
            self.assertEqual((data, ctype), (lore_portraits.mask_png(), "image/png"))

    def test_crop_falls_back_to_original_without_derivative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo_with_crop(tmp, [0.10, 0.58, 0.24, 0.35])
            env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(Path(tmp) / "data")})
            env.start()
            self.addCleanup(env.stop)
            rel = lore_portraits.PORTRAITS["tsuki"]["path"]
            data, ctype = lore_portraits.serve_portrait(repo, "tsuki", size="full", safe=False)
            self.assertEqual((data, ctype), ((self.repo / rel).read_bytes(), "image/jpeg"))
            record = lore_portraits.portrait_map(repo, ["tsuki"])["tsuki"]
            self.assertEqual(record["crop"], [0.10, 0.58, 0.24, 0.35])

    def test_mapped_file_missing_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]["path"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"placeholder")
            for manifest_rel in (lore_portraits.MANIFEST_REL, lore_portraits.CONCEPTS_MANIFEST_REL):
                manifest_dst = repo / manifest_rel
                manifest_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.repo / manifest_rel, manifest_dst)
            ok = lore_portraits.portrait_map(repo, ["charlotte"])
            self.assertTrue(ok["charlotte"]["available"])
            dst.unlink()
            with self.assertRaises(LoreIndexError):
                lore_portraits.portrait_map(repo, ["charlotte"])

    def test_t0_manifest_row_unmasks_in_safe_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]["path"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"fake-jpeg-bytes")
            empty = {"schema_version": 1, "assets": []}
            concepts = {"schema_version": 1, "assets": [{
                "id": "concept.portrait.charlotte",
                "path": "res://art/concepts/character-1/neutral-locked.jpg",
                "kind": "concept_portrait",
                "tier": "T0",
                "status": "locked",
            }]}
            for manifest_rel, data in (
                    (lore_portraits.MANIFEST_REL, empty),
                    (lore_portraits.CONCEPTS_MANIFEST_REL, concepts)):
                path = repo / manifest_rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data), encoding="utf-8")
            data, ctype = lore_portraits.serve_portrait(repo, "charlotte", size="full", safe=True)
            self.assertEqual((data, ctype), (b"fake-jpeg-bytes", "image/jpeg"))
            record = lore_portraits.portrait_map(repo, ["charlotte"])["charlotte"]
            self.assertEqual(record["tier"], "T0")
            self.assertEqual(record["source"]["manifest"], "concept.portrait.charlotte")

    def test_manifest_tier_conflict_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]["path"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"fake-jpeg-bytes")
            res = "res://art/concepts/character-1/neutral-locked.jpg"
            game_row = {"id": "g", "path": res, "tier": "T0"}
            concept_row = {"id": "c", "path": res, "tier": "T1"}
            for manifest_rel, row in ((lore_portraits.MANIFEST_REL, game_row),
                                      (lore_portraits.CONCEPTS_MANIFEST_REL, concept_row)):
                path = repo / manifest_rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"assets": [row]}), encoding="utf-8")
            with self.assertRaises(LoreIndexError):
                lore_portraits.portrait_map(repo, ["charlotte"])

    def test_duplicate_registration_with_same_tier_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            rel = lore_portraits.PORTRAITS["charlotte"]["path"]
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo / rel, dst)
            res = "res://art/concepts/character-1/neutral-locked.jpg"
            row_a = {"id": "game.row", "path": res, "tier": "T1"}
            row_b = {"id": "concept.portrait.charlotte", "path": res, "tier": "T1"}
            for manifest_rel, row in ((lore_portraits.MANIFEST_REL, row_a),
                                      (lore_portraits.CONCEPTS_MANIFEST_REL, row_b)):
                path = repo / manifest_rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"assets": [row]}), encoding="utf-8")
            record = lore_portraits.portrait_map(repo, ["charlotte"])["charlotte"]
            self.assertEqual(record["tier"], "T1")
            self.assertEqual(record["source"]["manifest"], "concept.portrait.charlotte")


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

    @needs_host("game/data/assets/manifest.json")
    def test_serves_original(self) -> None:
        status, body, ctype = self._get("/lore/portrait/charlotte?size=full&safe=0")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/jpeg")
        rel = lore_portraits.PORTRAITS["charlotte"]["path"]
        self.assertEqual(body, (REPO_ROOT / rel).read_bytes())

    @needs_host("game/data/assets/manifest.json")
    def test_safe_masks(self) -> None:
        status, body, ctype = self._get("/lore/portrait/charlotte?safe=1")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/png")
        self.assertEqual(body, lore_portraits.mask_png())

    def test_thumb_alias(self) -> None:
        _, full, _ = self._get("/lore/portrait/sabine?size=full")
        _, thumb, _ = self._get("/lore/portrait/sabine?size=thumb")
        self.assertEqual(full, thumb)

    @needs_host("game/data/assets/manifest.json")
    def test_unknown_and_unavailable_404(self) -> None:
        for cid in ("nobody", "client", "childhood_friend"):
            status, body, ctype = self._get(f"/lore/portrait/{cid}")
            self.assertEqual(status, 404, cid)
            self.assertEqual(ctype, "application/json")
            self.assertIn(b"no portrait", body)

    def test_bad_size_400(self) -> None:
        status, _, _ = self._get("/lore/portrait/charlotte?size=huge")
        self.assertEqual(status, 400)

    @needs_host("game/data/assets/manifest.json")
    def test_index_exposes_portrait_urls(self) -> None:
        status, body, ctype = self._get("/lore/index")
        self.assertEqual(status, 200)
        index = json.loads(body.decode())
        charlotte = next(c for c in index["characters"] if c["id"] == "charlotte")
        self.assertTrue(charlotte["portrait"]["available"])
        self.assertIn("url_full", charlotte["portrait"])


if __name__ == "__main__":
    unittest.main()
