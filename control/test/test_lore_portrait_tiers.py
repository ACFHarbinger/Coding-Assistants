"""Tier-enforcement tests for the portrait route (#273 U1, Mistral Cross half).

Kimi Cross owns ``test_lore_portraits.py`` (mapping + route basics). This file
owns the rule-7 enforcement matrix: with a synthetic ``manifest.json`` it
proves ``serve_portrait`` masks everything that is not provably T0 under
``safe=1`` and never masks under ``safe=0``, plus one HTTP-level test proving
the mask is enforced by the server route (default ``safe=0`` serves the
original), not by any client. No image bytes are committed anywhere.
"""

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

from src.dashboard.lore import portraits as lore_portraits
from src.dashboard.lore.index import LoreIndexError
from src.server import serve
from src.server.accounts import bootstrap_overseer

from rp_host import HOST, needs_host

REPO_ROOT = HOST

REPO = HOST

CID = "charlotte"
REL = lore_portraits.PORTRAITS[CID]["path"]
RES_PATH = "res://" + REL.split("/", 1)[1]  # res://art/concepts/...


def make_repo_with_manifest(tier: str | None) -> Path:
    """Tmp repo with charlotte's still + a concept-manifest row of the given tier."""
    tmp = Path(tempfile.mkdtemp(prefix="rp_portrait_tier_"))
    dst = tmp / REL
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / REL, dst)
    assets = []
    if tier is not None:
        assets.append({"path": RES_PATH, "id": "test.portrait.charlotte", "tier": tier})
    empty = {"schema": "rp-asset-manifest@1", "assets": []}
    concepts = {"schema": "rp-concept-manifest@1", "assets": assets}
    for rel, data in ((lore_portraits.MANIFEST_REL, empty),
                      (lore_portraits.CONCEPTS_MANIFEST_REL, concepts)):
        path = tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return tmp


class TierMatrixTests(unittest.TestCase):
    """serve_portrait × {tier T0/T2/untracked} × {safe 0/1}."""

    def setUp(self):
        self._tmps = []

    def tearDown(self):
        for t in self._tmps:
            shutil.rmtree(t, ignore_errors=True)

    def _repo(self, tier):
        tmp = make_repo_with_manifest(tier)
        self._tmps.append(tmp)
        return tmp

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_safe0_serves_original_at_any_tier(self):
        original = (REPO / REL).read_bytes()
        for tier in ("T0", "T2", None):
            with self.subTest(tier=tier):
                data, ctype = lore_portraits.serve_portrait(
                    self._repo(tier), CID, size="full", safe=False)
                self.assertEqual(data, original)
                self.assertEqual(ctype, "image/jpeg")

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_safe1_serves_original_only_for_t0(self):
        original = (REPO / REL).read_bytes()
        mask = lore_portraits.mask_png()
        data, ctype = lore_portraits.serve_portrait(
            self._repo("T0"), CID, size="full", safe=True)
        self.assertEqual(data, original)  # provably T0 → not masked
        for tier in ("T2", None):  # above T0, or unknown (never guessed)
            with self.subTest(tier=tier):
                data, ctype = lore_portraits.serve_portrait(
                    self._repo(tier), CID, size="full", safe=True)
                self.assertEqual(data, mask)
                self.assertNotEqual(data, original)
                self.assertEqual(ctype, "image/png")

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_thumb_and_full_serve_same_locked_bytes(self):
        tmp = self._repo("T2")
        full, _ = lore_portraits.serve_portrait(tmp, CID, size="full", safe=False)
        thumb, _ = lore_portraits.serve_portrait(tmp, CID, size="thumb", safe=False)
        self.assertEqual(full, thumb)

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_unknown_id_raises_keyerror(self):
        with self.assertRaises(KeyError):
            lore_portraits.serve_portrait(self._repo("T0"), "nobody", size="full", safe=False)
        with self.assertRaises(KeyError):  # unmapped id = gap id
            lore_portraits.serve_portrait(self._repo("T0"), "client", size="full", safe=False)

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_bad_size_fails_loudly(self):
        with self.assertRaises(LoreIndexError):
            lore_portraits.serve_portrait(self._repo("T0"), CID, size="huge", safe=False)

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_missing_mapped_file_fails_loudly(self):
        tmp = self._repo("T0")
        (tmp / REL).unlink()
        with self.assertRaises(LoreIndexError):
            lore_portraits.serve_portrait(tmp, CID, size="full", safe=False)

    @needs_host("game/art/concepts/character-1/neutral-locked.jpg")
    def test_tier_comes_only_from_manifest_never_guessed(self):
        for tier in ("T0", "T2", None):
            rec = lore_portraits.portrait_map(self._repo(tier), [CID])[CID]
            self.assertEqual(rec["tier"], tier)
            self.assertTrue(rec["available"])


class ServerSideEnforcementTests(unittest.TestCase):
    """Rule 7 is enforced by the route itself, on the real repo server."""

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
    def test_default_safe_param_serves_original(self):
        # no safe param → safe=0 → original bytes even though every tier is
        # currently unknown; the mask must be an explicit opt-in
        status, body, ctype = self._get(f"/lore/portrait/{CID}")
        self.assertEqual(status, 200)
        self.assertEqual(body, (REPO_ROOT / REL).read_bytes())

    @needs_host("game/data/assets/manifest.json")
    def test_safe1_masks_server_side(self):
        # today all tiers are null → safe=1 masks; the client cannot get the
        # original by guessing params
        status, body, ctype = self._get(f"/lore/portrait/{CID}?safe=1&size=full")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/png")
        self.assertEqual(body, lore_portraits.mask_png())
        self.assertNotEqual(body, (REPO_ROOT / REL).read_bytes())


if __name__ == "__main__":
    unittest.main()
