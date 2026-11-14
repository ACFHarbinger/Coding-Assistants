"""Owner-folder import and kohya snapshot export: rows, idempotency, gate, storage guard."""

import binascii
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rogue_play_pipeline.catalog import db
from rogue_play_pipeline.datasets import import_folder as imp
from rogue_play_pipeline.storage import tiers as storage

GiB = 1024**3


def chunk(tag: bytes, payload: bytes) -> bytes:
    return (len(payload).to_bytes(4, "big") + tag + payload
            + binascii.crc32(tag + payload).to_bytes(4, "big"))


def encode_png(rows, color_type=0, filter_kind=0) -> bytes:
    """Minimal 8-bit PNG: rows are gray int rows or (r, g, b) tuple rows."""
    height = len(rows)
    width = len(rows[0])
    bpp = 1 if color_type == 0 else 3

    def to_bytes(row):
        if bpp == 1:
            return bytes(row)
        return bytes(c for px in row for c in px)

    prev = bytes(width * bpp)
    raw = bytearray()
    for row in rows:
        cur = to_bytes(row)
        if filter_kind == 0:
            enc = cur
        else:
            out = bytearray()
            for i, v in enumerate(cur):
                a = cur[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if filter_kind == 1:
                    pred = a
                elif filter_kind == 2:
                    pred = b
                elif filter_kind == 3:
                    pred = (a + b) // 2
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                out.append((v - pred) & 0xFF)
            enc = bytes(out)
        raw += bytes([filter_kind]) + enc
        prev = cur
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))


def gradient(width, height):
    return [[(x * 255) // max(width - 1, 1) for x in range(width)]
            for _ in range(height)]


def solid(width, height, value):
    return [[value for _ in range(width)] for _ in range(height)]


def fake_jpeg(width, height) -> bytes:
    sof = (b"\xff\xc0" + (11).to_bytes(2, "big") + b"\x08"
           + height.to_bytes(2, "big") + width.to_bytes(2, "big")
           + b"\x01\x01\x11\x00")
    return b"\xff\xd8" + b"\xff\xe0" + (2).to_bytes(2, "big") + sof + b"\xff\xd9"


def storage_cfg(root: Path, min_free_gb=0.5) -> dict:
    return {
        "version": 1,
        "roots": {"hot": str(root / "hot"), "cold": str(root / "cold")},
        "guards": {"min_free_gb": {"hot": min_free_gb, "cold": min_free_gb},
                   "quota_gb": None},
    }


def fake_statvfs(free_gib):
    def _statvfs(_path):
        return SimpleNamespace(f_frsize=4096,
                               f_bavail=int(free_gib * GiB) // 4096,
                               f_blocks=100 * GiB // 4096)
    return _statvfs


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / "owner" / "charlotte-renders"
        self.folder.mkdir(parents=True)
        (self.folder / "render_a.png").write_bytes(encode_png(gradient(16, 16)))
        (self.folder / "render_a.txt").write_text("1girl, solo, blue eyes\n", encoding="utf-8")
        (self.folder / "render_b.png").write_bytes(encode_png(solid(16, 16, 200)))
        self.catalog = db.connect(self.root / "catalog.sqlite3")

    def tearDown(self):
        self.catalog.close()
        self.tmp.cleanup()

    def run_import(self, **kwargs):
        return imp.import_folder(self.folder, catalog=self.catalog, **kwargs)

    def test_rows_carry_owner_provenance_block(self):
        result = self.run_import()
        self.assertEqual(result.new, 2)
        self.assertEqual(result.already_known, 0)
        row = result.rows[0]
        self.assertEqual(row["source_site"], "owner")
        self.assertEqual(row["licence"], "owner")
        self.assertEqual(row["author"], "owner")
        self.assertEqual(row["adult_only"], True)
        self.assertEqual(row["content_tier"], "T1")
        self.assertEqual(row["media_type"], "generated")
        self.assertEqual(row["review_state"], "kept")
        self.assertEqual(row["mime"], "image/png")
        self.assertEqual((row["width"], row["height"]), (16, 16))
        self.assertEqual(len(row["sha256"]), 64)
        self.assertEqual(len(row["dhash"]), 16)
        self.assertEqual(row["phash"], None)  # documented stub
        tags = {t["tag"]: t for t in row["tags"]}
        self.assertEqual(tags["1girl"]["origin"], "owner")
        self.assertEqual(row["caption"], "1girl, solo, blue eyes")
        stored = self.catalog.get_image(row["id"])
        self.assertIsNotNone(stored)
        self.assertEqual(stored["sha256"], row["sha256"])

    def test_idempotent_on_sha256(self):
        first = self.run_import()
        second = self.run_import()
        self.assertEqual(second.new, 0)
        self.assertEqual(second.already_known, 2)
        self.assertEqual({r["id"] for r in first.rows}, {r["id"] for r in second.rows})
        self.assertEqual(self.catalog.stats()["images"], 2)

    def test_dedupes_within_one_run(self):
        (self.folder / "render_a_copy.png").write_bytes(
            (self.folder / "render_a.png").read_bytes())
        result = self.run_import()
        self.assertEqual(result.duplicates, 1)
        self.assertEqual(len(result.rows), 2)

    def test_injectable_row_callback_without_catalog(self):
        seen = []

        def on_row(row):
            seen.append(row)
            return f"test-id-{len(seen)}"

        result = imp.import_folder(self.folder, on_row=on_row)
        self.assertEqual(result.new, 2)
        self.assertEqual([r["id"] for r in result.rows], ["test-id-1", "test-id-2"])
        self.assertEqual({r["licence"] for r in seen}, {"owner"})

    def test_rejects_missing_folder_and_bad_tier(self):
        with self.assertRaises(imp.DatasetImportError):
            imp.import_folder(self.root / "nope", catalog=self.catalog)
        with self.assertRaises(imp.DatasetImportError):
            imp.import_folder(self.folder, catalog=self.catalog, content_tier="T9")

    def test_jpeg_dimensions_without_dhash(self):
        (self.folder / "photo.jpg").write_bytes(fake_jpeg(640, 480))
        result = self.run_import()
        row = next(r for r in result.rows if r["mime"] == "image/jpeg")
        self.assertEqual((row["width"], row["height"]), (640, 480))
        self.assertIsNone(row["dhash"])

    def test_undecodable_file_still_imports(self):
        (self.folder / "broken.png").write_bytes(b"not a png at all")
        result = self.run_import()
        row = next(r for r in result.rows if "broken" in r["blob_path"])
        self.assertIsNone(row["dhash"])
        self.assertIsNone(row["width"])

    def test_truncated_ihdr_does_not_abort_folder_import(self):
        header = struct.pack(">IIBBBBB", 16, 16, 8, 0, 0, 0, 0)
        signature = b"\x89PNG\r\n\x1a\n"
        for length in range(13):
            data = signature + (13).to_bytes(4, "big") + b"IHDR" + header[:length]
            (self.folder / f"broken_{length:02}.png").write_bytes(data)
        result = self.run_import()
        broken = [r for r in result.rows if "broken_" in r["blob_path"]]
        self.assertEqual(len(broken), 13)
        self.assertEqual(len(result.rows), 15)
        for row in broken:
            self.assertIsNone(row["width"])
            self.assertIsNone(row["height"])
            self.assertIsNone(row["dhash"])

    def test_set_target_is_a_warning(self):
        result = self.run_import()
        self.assertEqual(len(result.rows), 2)
        self.assertTrue(any("40" in w for w in result.warnings), result.warnings)


class DHashTests(unittest.TestCase):
    def test_all_png_filters_decode_to_the_same_hash(self):
        rows = gradient(16, 16)
        hashes = {imp.probe_image(encode_png(rows, filter_kind=f))[3]
                  for f in range(5)}
        self.assertEqual(len(hashes), 1)
        self.assertIsNotNone(hashes.pop())

    def test_incorrect_ihdr_lengths_return_unknown_fields(self):
        for length in (*range(13), 14):
            with self.subTest(length=length):
                data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"x" * length)
                self.assertEqual(imp.probe_image(data), ("image/png", None, None, None))

    def test_rgb_and_gray_match_when_r_g_b_equal(self):
        gray = [[(v, v, v) for v in row] for row in gradient(16, 16)]
        same = imp.probe_image(encode_png(gradient(16, 16)))[3]
        rgb = imp.probe_image(encode_png(gray, color_type=2))[3]
        self.assertEqual(same, rgb)

    def test_different_images_differ(self):
        rows = gradient(16, 16)
        reversed_rows = [list(reversed(row)) for row in rows]
        a = imp.probe_image(encode_png(rows))[3]
        b = imp.probe_image(encode_png(reversed_rows))[3]
        self.assertNotEqual(a, b)
        striped_a = [[0 if x % 2 else 200 for x in range(16)] for _ in range(16)]
        striped_b = [[200 if x % 2 else 0 for x in range(16)] for _ in range(16)]
        self.assertNotEqual(imp.probe_image(encode_png(striped_a))[3],
                            imp.probe_image(encode_png(striped_b))[3])


class BuildCaptionTests(unittest.TestCase):
    def test_trigger_first_count_tags_kept(self):
        row = {"caption": "1girl, solo", "tags": [{"tag": "solo"},
                                                  {"tag": "blue_eyes"}]}
        caption = imp.build_caption(row, "rp_charlotte")
        self.assertEqual(caption, "rp_charlotte, 1girl, solo, blue eyes")

    def test_trigger_not_duplicated(self):
        row = {"caption": "rp_charlotte, 1girl", "tags": []}
        self.assertEqual(imp.build_caption(row, "rp_charlotte"),
                         "rp_charlotte, 1girl")


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / "owner" / "renders"
        self.folder.mkdir(parents=True)
        (self.folder / "a.png").write_bytes(encode_png(gradient(16, 16)))
        (self.folder / "a.txt").write_text("1girl, solo\n", encoding="utf-8")
        (self.folder / "b.png").write_bytes(encode_png(solid(16, 16, 128)))
        self.catalog = db.connect(self.root / "catalog.sqlite3")
        self.result = imp.import_folder(self.folder, catalog=self.catalog)
        self.out = self.root / "hot" / "datasets" / "snap1"
        self.cfg = storage_cfg(self.root)

    def tearDown(self):
        self.catalog.close()
        self.tmp.cleanup()

    def export(self, rows=None, **kwargs):
        return imp.export_snapshot(rows if rows is not None else self.result.rows,
                                   self.out, "rp_charlotte",
                                   cfg=self.cfg, **kwargs)

    def test_writes_kohya_tree_and_manifest(self):
        snap = self.export(statvfs=fake_statvfs(10))
        self.assertEqual(snap.images, 2)
        self.assertTrue((self.out / "0001.png").is_file())
        self.assertTrue((self.out / "0002.png").is_file())
        caption = (self.out / "0001.txt").read_text(encoding="utf-8").strip()
        self.assertTrue(caption.startswith("rp_charlotte"), caption)
        self.assertIn("1girl", caption.split(", "))
        manifest = json.loads((self.out / "dataset_manifest.json").read_text("utf-8"))
        self.assertEqual(manifest, [dict(row) for row in snap.manifest])
        for row in manifest:
            self.assertEqual(set(row), {"file", "source", "licence", "artist",
                                        "adult_only", "author", "content_tier",
                                        "image_id", "caption_file"})
            self.assertIs(row["adult_only"], True)
            self.assertEqual(row["content_tier"], "T1")
            self.assertEqual(row["caption_file"], row["file"].rsplit(".", 1)[0] + ".txt")
        ids = {r["id"] for r in self.result.rows}
        self.assertEqual({row["image_id"] for row in manifest}, ids)
        reg = self.out / "regularisation"
        self.assertTrue((reg / "README.txt").is_file())
        self.assertTrue(snap.gate_summary.startswith("check_dataset: PASS"))

    def test_gate_refuses_deny_tag_caption(self):
        bad_folder = self.root / "owner" / "bad"
        bad_folder.mkdir(parents=True)
        (bad_folder / "c.png").write_bytes(encode_png(solid(8, 8, 5)))
        (bad_folder / "c.txt").write_text("loli, 1girl\n", encoding="utf-8")
        rows = imp.import_folder(bad_folder, catalog=self.catalog).rows
        with self.assertRaises(imp.DatasetGateError) as ctx:
            imp.export_snapshot(rows, self.out, "rp_charlotte", cfg=self.cfg)
        self.assertIn("loli", str(ctx.exception))
        self.assertFalse(self.out.exists())

    def test_export_requires_explicit_provenance_and_confirmation(self):
        for field in ("licence", "author", "adult_only", "source_site"):
            for value in (None, "", "  "):
                with self.subTest(field=field, value=value):
                    row = dict(self.result.rows[0])
                    row[field] = value
                    with self.assertRaises(imp.DatasetGateError):
                        self.export(rows=[row], statvfs=fake_statvfs(10))
                    self.assertFalse(self.out.exists())
            with self.subTest(field=field, missing=True):
                row = dict(self.result.rows[0])
                del row[field]
                with self.assertRaises(imp.DatasetGateError):
                    self.export(rows=[row], statvfs=fake_statvfs(10))
                self.assertFalse(self.out.exists())

    def test_truthy_adult_confirmation_and_pending_review_are_refused(self):
        for value in (1, "true", "false", False):
            with self.subTest(value=value), self.assertRaises(imp.DatasetGateError):
                self.export(rows=[dict(self.result.rows[0], adult_only=value)])
            self.assertFalse(self.out.exists())
        for state in ("unreviewed", "failed"):
            row = dict(self.result.rows[0], adult_review={"state": state})
            with self.subTest(state=state), self.assertRaises(imp.DatasetGateError):
                self.export(rows=[row])
            self.assertFalse(self.out.exists())
        row = dict(self.result.rows[0], review_state="needs_adult_review")
        with self.assertRaises(imp.DatasetGateError):
            self.export(rows=[row])
        self.assertFalse(self.out.exists())

    def test_reexport_preserves_existing_snapshot_bytes(self):
        self.export(statvfs=fake_statvfs(10))
        before = {p.relative_to(self.out): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        for rows in (self.result.rows[:1], self.result.rows):
            with self.subTest(images=len(rows)), self.assertRaises(imp.DatasetImportError):
                self.export(rows=rows, statvfs=fake_statvfs(10))
            after = {p.relative_to(self.out): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
            self.assertEqual(after, before)

    def test_existing_empty_directory_is_not_a_fresh_snapshot(self):
        self.out.mkdir(parents=True)
        with self.assertRaises(imp.DatasetImportError):
            self.export(statvfs=fake_statvfs(10))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_destination_created_during_export_is_preserved(self):
        original_mkdir = Path.mkdir
        created = False

        def competing_mkdir(path, *args, **kwargs):
            nonlocal created
            if path == self.out and not created:
                created = True
                original_mkdir(path, parents=True)
                (path / "keep.txt").write_text("existing snapshot")
            return original_mkdir(path, *args, **kwargs)

        with patch.object(Path, "mkdir", competing_mkdir), self.assertRaises(imp.DatasetImportError):
            self.export(statvfs=fake_statvfs(10))
        self.assertEqual({p.name for p in self.out.iterdir()}, {"keep.txt"})
        self.assertEqual((self.out / "keep.txt").read_text(), "existing snapshot")

    def test_nonowner_provenance_is_preserved_without_inventing_an_artist(self):
        row = dict(self.result.rows[0], source_site="danbooru", source_url="https://example.test/post",
                   licence="CC-BY-4.0", author="credited author", artist=None)
        snapshot = self.export(rows=[row], statvfs=fake_statvfs(10))
        manifest = snapshot.manifest[0]
        self.assertEqual(manifest["source"], row["source_url"])
        self.assertEqual(manifest["licence"], row["licence"])
        self.assertEqual(manifest["author"], row["author"])
        self.assertIsNone(manifest["artist"])

    def test_failed_copy_removes_only_the_new_snapshot(self):
        rows = [self.result.rows[0], dict(self.result.rows[1], blob_path=str(self.root / "missing.png"))]
        with self.assertRaises(imp.DatasetImportError):
            self.export(rows=rows, statvfs=fake_statvfs(10))
        self.assertFalse(self.out.exists())
        for original in self.result.rows:
            self.assertTrue(Path(original["blob_path"]).is_file())

    def test_guard_runs_before_writing(self):
        with self.assertRaises(storage.StorageGuardError):
            self.export(statvfs=fake_statvfs(0.0))
        self.assertFalse(self.out.exists())

    def test_out_dir_must_be_inside_a_root(self):
        with self.assertRaises(storage.StoragePathError):
            imp.export_snapshot(self.result.rows, self.root / "elsewhere",
                                "rp_charlotte", cfg=self.cfg)

    def test_rejects_empty_rows_and_bad_trigger(self):
        with self.assertRaises(imp.DatasetImportError):
            imp.export_snapshot([], self.out, "rp_charlotte", cfg=self.cfg)
        with self.assertRaises(imp.DatasetImportError):
            imp.export_snapshot(self.result.rows, self.out, "charlotte", cfg=self.cfg)

    def test_adult_only_false_is_refused_by_the_gate(self):
        rows = [dict(row, adult_only=False) for row in self.result.rows]
        with self.assertRaises(imp.DatasetGateError):
            imp.export_snapshot(rows, self.out, "rp_charlotte", cfg=self.cfg)

    def test_injected_gate_callable(self):
        snap = imp.export_snapshot(self.result.rows, self.out, "rp_charlotte",
                                   cfg=self.cfg, gate=lambda _d, _m: "")
        self.assertEqual(snap.images, 2)
        with self.assertRaises(imp.DatasetGateError):
            imp.export_snapshot(self.result.rows, self.out.with_name("refused"), "rp_charlotte",
                                cfg=self.cfg, gate=lambda _d, _m: "boom")


if __name__ == "__main__":
    unittest.main()
