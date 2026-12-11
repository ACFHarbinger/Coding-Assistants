"""Gallery: read-only, sandboxed, hides blind-pack secrets."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from src.dashboard.review import gallery
from src.shared.errors import JobError


class GalleryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._old = os.environ.get("ROGUE_PLAY_PACKS")
        os.environ["ROGUE_PLAY_PACKS"] = self._tmp.name
        self.addCleanup(lambda: os.environ.pop("ROGUE_PLAY_PACKS", None) if self._old is None else os.environ.__setitem__("ROGUE_PLAY_PACKS", self._old))
        root = Path(self._tmp.name)
        (root / "a").mkdir()
        (root / "a" / "x.png").write_bytes(b"\x89PNGdata")
        (root / "a" / "note.txt").write_text("no")
        (root / "pack" / "PRIVATE").mkdir(parents=True)
        (root / "pack" / "PRIVATE" / "mapping.csv").write_text("secret")
        (root / "pack" / "reviews").mkdir()
        (root / "pack" / "reviews" / "me.json").write_text("{}")
        (root / "pack" / "public").mkdir()
        (root / "pack" / "public" / "pair_01.png").write_bytes(b"\x89PNG")

    def test_listing_hides_private_and_non_images(self):
        top = gallery.list_dir("")
        self.assertEqual(top["dirs"], ["a", "pack"])
        self.assertEqual([img["name"] for img in gallery.list_dir("a")["images"]], ["x.png"])
        pack = gallery.list_dir("pack")
        self.assertEqual(pack["dirs"], ["public"])

    def test_sandbox_and_hidden_paths_refused(self):
        for bad in ("../x", "a/../../x", "pack/PRIVATE", "pack/reviews", "pack/PRIVATE/mapping.csv", "/etc"):
            with self.assertRaises(JobError):
                gallery.list_dir(bad)
        for bad in ("pack/PRIVATE/mapping.csv", "pack/reviews/me.json", "a/note.txt", "../a/x.png", "a/missing.png"):
            with self.assertRaises(JobError):
                gallery.image_file(bad)

    def test_image_bytes_and_type(self):
        data, ctype = gallery.image_file("a/x.png")
        self.assertEqual((data[:4], ctype), (b"\x89PNG", "image/png"))


if __name__ == "__main__":
    unittest.main()
