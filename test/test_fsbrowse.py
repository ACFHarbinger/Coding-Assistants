"""Overseer-only read-only file browser: GET /fs/roots and /fs/list."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from src.artlab.accounts import bootstrap_overseer, save_account
from src.artlab.server import serve
from src.dashboard.files import fsbrowse


class FsBrowseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        home = self.root / "home"
        (home / "Videos").mkdir(parents=True)
        (home / "Downloads" / "Data").mkdir(parents=True)
        self.home = home
        self._env = mock.patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.root / "data"), "ROGUE_PLAY_HOT": str(self.root / "hot")})
        self._env.start()
        self.addCleanup(self._env.stop)
        self._home = mock.patch("pathlib.Path.home", return_value=home)
        self._home.start()
        self.addCleanup(self._home.stop)
        d = self.root / "browse"
        (d / "beta").mkdir(parents=True)
        (d / "Alpha").mkdir()
        (d / ".hidden").mkdir()
        for name in ["b.mp4", "A.MKV", "pic.png", "notes.txt", ".dot.mp4"]:
            (d / name).write_bytes(b"x" * 5)
        self.d = d
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def get(self, path, token=None):
        req = urllib.request.Request(self.base + path, headers={"Authorization": "Bearer " + (token or self.overseer)})
        try:
            resp = urllib.request.urlopen(req, timeout=10)
        except urllib.error.HTTPError as exc:
            resp = exc
        with resp:
            return resp.status, json.load(resp)

    def lst(self, path, **q):
        q = {"path": str(path), **q}
        return self.get("/fs/list?" + urllib.parse.urlencode(q))

    def test_roots(self):
        status, body = self.get("/fs/roots")
        self.assertEqual(status, 200)
        labels = [r["label"] for r in body["roots"]]
        self.assertEqual(labels[0], "Home")
        self.assertIn("Videos", labels)
        self.assertIn("Downloads/Data", labels)
        self.assertNotIn("RoguePlay-Data", labels)  # only roots that exist

    def test_list_sorted_dirs_first_hidden_off(self):
        status, body = self.lst(self.d)
        self.assertEqual(status, 200)
        self.assertEqual([x["name"] for x in body["dirs"]], ["Alpha", "beta"])
        self.assertEqual([x["name"] for x in body["files"]], ["A.MKV", "b.mp4", "notes.txt", "pic.png"])
        self.assertEqual(body["parent"], str(self.root))
        self.assertFalse(body["truncated"])
        self.assertEqual(body["files"][0]["kind"], "video")
        self.assertEqual(body["files"][0]["size"], 5)

    def test_kinds_filter(self):
        _, video = self.lst(self.d, kinds="video")
        self.assertEqual([f["name"] for f in video["files"]], ["A.MKV", "b.mp4"])
        _, image = self.lst(self.d, kinds="image")
        self.assertEqual([f["name"] for f in image["files"]], ["pic.png"])
        self.assertEqual(len(image["dirs"]), 2)  # folders always listed

    def test_hidden(self):
        _, body = self.lst(self.d, hidden="1")
        self.assertIn(".hidden", [x["name"] for x in body["dirs"]])
        self.assertIn(".dot.mp4", [x["name"] for x in body["files"]])

    def test_traversal_is_resolved(self):
        status, body = self.lst(self.d / "beta" / ".." / "Alpha")
        self.assertEqual(status, 200)
        self.assertEqual(body["path"], str(self.d / "Alpha"))

    def test_rejections(self):
        self.assertEqual(self.lst("relative/dir")[0], 400)
        self.assertEqual(self.lst(self.d / "missing")[0], 404)
        self.assertEqual(self.lst(self.d / "b.mp4")[0], 400)
        for bad in ("/proc", "/sys", "/dev"):
            self.assertEqual(self.lst(bad)[0], 403, bad)
        self.assertEqual(self.lst(self.d, kinds="bogus")[0], 400)

    def test_symlink_resolved(self):
        (self.root / "link").symlink_to(self.d)
        _, body = self.lst(self.root / "link")
        self.assertEqual(body["path"], str(self.d))

    def test_truncated(self):
        big = self.root / "big"
        big.mkdir()
        for i in range(5):
            (big / f"f{i}.png").write_bytes(b"")
        with mock.patch.object(fsbrowse, "MAX_ENTRIES", 3):
            out = fsbrowse.listing(str(big))
        self.assertTrue(out["truncated"])
        self.assertEqual(len(out["files"]), 3)

    def test_partner_forbidden(self):
        self.assertEqual(self.get("/fs/roots", self.partner)[0], 403)
        self.assertEqual(self.get("/fs/list?path=" + str(self.d), self.partner)[0], 403)


if __name__ == "__main__":
    unittest.main()
