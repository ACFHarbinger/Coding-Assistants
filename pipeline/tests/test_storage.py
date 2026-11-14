"""Tests for rogue_play_pipeline.storage (tiering, layout, guards, usage, retention)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rogue_play_pipeline import config, storage
from rogue_play_pipeline.storage import (
    BYTES_PER_GB,
    StorageGuardError,
    StoragePathError,
    retention,
)


def _fake_statvfs(*, free_gb: float, total_gb: float = 1000.0, block_size: int = 4096):
    bavail = int((free_gb * BYTES_PER_GB) / block_size)
    blocks = int((total_gb * BYTES_PER_GB) / block_size)

    def _stat(_path):
        return SimpleNamespace(
            f_frsize=block_size,
            f_bsize=block_size,
            f_bavail=bavail,
            f_blocks=blocks,
        )

    return _stat


class StorageTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.hot = self.base / "hot"
        self.cold = self.base / "cold"
        self.outside = self.base / "outside"
        self.outside.mkdir()
        self.env = {
            "ROGUE_PLAY_HOT": str(self.hot),
            "ROGUE_PLAY_COLD": str(self.cold),
        }
        self.cfg = config.load_storage(env=self.env)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class ResolveAndLayoutTests(StorageTestCase):
    def test_resolve_roots_from_load_storage_env(self):
        roots = storage.resolve_roots(env=self.env)
        self.assertEqual(roots, {"hot": self.hot, "cold": self.cold})

    def test_overlapping_or_identical_roots_rejected(self):
        bad_same = dict(self.cfg, roots={"hot": self.hot, "cold": self.hot})
        with self.assertRaises(StoragePathError):
            storage.resolve_storage(bad_same)

        bad_nested = dict(self.cfg, roots={"hot": self.hot, "cold": self.hot / "sub"})
        with self.assertRaises(StoragePathError):
            storage.resolve_storage(bad_nested)

    def test_non_delete_safety_retention_rejected(self):
        bad_ret = dict(self.cfg["retention"], hard_deny_hits="archive")
        bad_cfg = dict(self.cfg, retention=bad_ret)
        with self.assertRaises(StoragePathError):
            storage.resolve_storage(bad_cfg)

    def test_ensure_layout_creates_only_listed_subdirectories(self):
        created = storage.ensure_layout(self.cfg)
        self.assertEqual(set(created), {"hot", "cold"})

        expected_hot = {
            "catalog",
            "catalog/index",
            "catalog/thumbs",
            "catalog/blobs-hot",
            "datasets",
            "caches",
            "caches/latents",
            "caches/text_encoder",
            "runs",
            "tmp",
        }
        expected_cold = {
            "archive",
            "archive/crawl",
            "archive/frames",
            "archive/blobs-cold",
            "archive/checkpoints",
            "archive/eval",
        }
        actual_hot = {
            p.relative_to(self.hot).as_posix() for p in self.hot.rglob("*") if p.is_dir()
        }
        actual_cold = {
            p.relative_to(self.cold).as_posix() for p in self.cold.rglob("*") if p.is_dir()
        }
        self.assertEqual(actual_hot, expected_hot)
        self.assertEqual(actual_cold, expected_cold)
        self.assertEqual(
            [p.relative_to(self.hot).as_posix() for p in created["hot"]],
            list(self.cfg["layout"]["hot"]),
        )
        self.assertEqual(
            [p.relative_to(self.cold).as_posix() for p in created["cold"]],
            list(self.cfg["layout"]["cold"]),
        )

    def test_ensure_layout_rejects_escape_entries_and_symlinks(self):
        for bad_entry in ("../escape", "/abs/path", "sub\\win", ".", ""):
            bad_cfg = dict(self.cfg, layout={"hot": [bad_entry], "cold": ["archive/crawl"]})
            with self.assertRaises(StoragePathError):
                storage.ensure_layout(bad_cfg)

        self.hot.mkdir(parents=True, exist_ok=True)
        (self.hot / "catalog").symlink_to(self.outside)
        with self.assertRaises(StoragePathError):
            storage.ensure_layout(self.cfg)
        self.assertFalse((self.outside / "index").exists())


class FreeAndGuardTests(StorageTestCase):
    def test_free_gb_uses_injected_statvfs(self):
        fake = _fake_statvfs(free_gb=250.5)
        self.assertAlmostEqual(storage.free_gb("hot", self.cfg, statvfs=fake), 250.5, places=4)
        self.assertAlmostEqual(storage.free_gb("cold", self.cfg, statvfs=fake), 250.5, places=4)

    def test_free_gb_real_statvfs_works_before_root_exists(self):
        # Neither self.hot nor self.cold exists yet; should query existing parent mount.
        val = storage.free_gb("hot", self.cfg)
        self.assertGreater(val, 0.0)

    def test_free_gb_rejects_unknown_tier(self):
        with self.assertRaises(StoragePathError):
            storage.free_gb("warm", self.cfg, statvfs=_fake_statvfs(free_gb=500.0))

    def test_guard_enforces_min_free_gb_and_needed_gb(self):
        # min_free_gb is 100 for hot, 200 for cold in storage.yaml.
        remaining = storage.guard("hot", 50.0, self.cfg, statvfs=_fake_statvfs(free_gb=150.0))
        self.assertAlmostEqual(remaining, 100.0, places=3)

        with self.assertRaises(StorageGuardError):
            storage.guard("hot", 0.0, self.cfg, statvfs=_fake_statvfs(free_gb=99.9))

        with self.assertRaises(StorageGuardError):
            storage.guard("hot", 50.1, self.cfg, statvfs=_fake_statvfs(free_gb=150.0))

        with self.assertRaises(StorageGuardError):
            storage.guard("cold", 10.0, self.cfg, statvfs=_fake_statvfs(free_gb=205.0))

    def test_guard_rejects_invalid_needed_gb(self):
        fake = _fake_statvfs(free_gb=500.0)
        for bad in (-1.0, float("nan"), float("inf"), True):
            with self.assertRaises(StoragePathError):
                storage.guard("hot", bad, self.cfg, statvfs=fake)

    def test_guard_checks_optional_quota_gb(self):
        storage.ensure_layout(self.cfg)
        payload = self.hot / "datasets" / "blob.bin"
        payload.write_bytes(b"x" * 1024)
        quota_cfg = dict(
            self.cfg,
            guards={"min_free_gb": {"hot": 100, "cold": 200}, "quota_gb": 1.0},
        )
        fake = _fake_statvfs(free_gb=500.0)
        storage.guard("hot", 0.5, quota_cfg, statvfs=fake)
        with self.assertRaises(StorageGuardError):
            storage.guard("hot", 1.1, quota_cfg, statvfs=fake)


class UsageReportTests(StorageTestCase):
    def test_usage_report_counts_bytes_and_ignores_external_symlinks(self):
        storage.ensure_layout(self.cfg)
        (self.hot / "catalog" / "index" / "db.sqlite").write_bytes(b"a" * 1200)
        (self.cold / "archive" / "crawl" / "raw.bin").write_bytes(b"b" * 3400)
        (self.outside / "secret.bin").write_bytes(b"c" * 99999)
        (self.hot / "tmp" / "escape_link").symlink_to(self.outside / "secret.bin")

        report = storage.usage_report(self.cfg, statvfs=_fake_statvfs(free_gb=150.0, total_gb=500.0))
        json.dumps(report)  # must be JSON-serializable

        self.assertEqual(report["tiers"]["hot"]["used_bytes"], 1200)
        self.assertEqual(report["tiers"]["cold"]["used_bytes"], 3400)
        self.assertEqual(report["total_used_bytes"], 4600)
        self.assertFalse(report["tiers"]["hot"]["below_min_free"])
        self.assertTrue(report["tiers"]["cold"]["below_min_free"])  # 150 < 200
        self.assertEqual(
            report["tiers"]["hot"]["subdirs"]["catalog/index"]["used_bytes"], 1200
        )


class RetentionTests(StorageTestCase):
    def _touch_with_age(self, path: Path, size: int, age_days: float, now_ts: float) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"z" * size)
        mtime = now_ts - (age_days * 86400.0)
        os.utime(path, (mtime, mtime))
        return path

    def test_plan_dry_run_lists_actions_without_touching_files(self):
        storage.ensure_layout(self.cfg)
        now_ts = 1_800_000_000.0

        old_hot_ckpt = self._touch_with_age(
            self.hot / "runs" / "r1" / "checkpoints" / "current" / "step-100.safetensors",
            512,
            10.0,
            now_ts,
        )
        fresh_hot_ckpt = self._touch_with_age(
            self.hot / "runs" / "r1" / "checkpoints" / "current" / "step-200.safetensors",
            256,
            2.0,
            now_ts,
        )
        pinned_hot_ckpt = self._touch_with_age(
            self.hot / "runs" / "r1" / "checkpoints" / "current" / "best.safetensors",
            256,
            20.0,
            now_ts,
        )
        old_cold_ckpt = self._touch_with_age(
            self.cold / "archive" / "checkpoints" / "r0" / "step-050.safetensors",
            1024,
            35.0,
            now_ts,
        )
        raw_crawl = self._touch_with_age(
            self.cold / "archive" / "crawl" / "danbooru" / "post.jpg",
            777,
            120.0,
            now_ts,
        )
        flagged = self._touch_with_age(
            self.hot / "tmp" / "bad_post.png",
            300,
            0.1,
            now_ts,
        )
        cache_file = self._touch_with_age(
            self.hot / "caches" / "latents" / "ds_v1" / "001.npz",
            400,
            1.0,
            now_ts,
        )

        plan = retention.plan(
            self.cfg,
            dry_run=True,
            now=now_ts,
            pinned=[pinned_hot_ckpt],
            retired_datasets=["ds_v1"],
            flagged_paths=[(flagged, "hard_deny_hits")],
        )

        self.assertTrue(plan.dry_run)
        self.assertFalse(plan.executed)
        self.assertEqual(len(plan), 4)

        by_path = {a.path: a for a in plan}
        self.assertEqual(by_path[old_hot_ckpt.resolve()].action, "demote")
        self.assertEqual(
            by_path[old_hot_ckpt.resolve()].dest,
            (self.cold / "archive" / "checkpoints" / "r1" / "current" / "step-100.safetensors").resolve(),
        )
        self.assertEqual(by_path[old_cold_ckpt.resolve()].action, "delete")
        self.assertEqual(by_path[flagged.resolve()].action, "delete")
        self.assertEqual(by_path[(self.hot / "caches" / "latents" / "ds_v1").resolve()].action, "delete")

        self.assertNotIn(fresh_hot_ckpt.resolve(), by_path)
        self.assertNotIn(pinned_hot_ckpt.resolve(), by_path)
        self.assertNotIn(raw_crawl.resolve(), by_path)

        # Dry run must leave every file untouched.
        for f in (old_hot_ckpt, fresh_hot_ckpt, pinned_hot_ckpt, old_cold_ckpt, raw_crawl, flagged, cache_file):
            self.assertTrue(f.exists())
        self.assertFalse((self.cold / "archive" / "checkpoints" / "r1").exists())
        json.dumps(plan.to_dict())

    def test_demotion_preserves_checkpoint_subdirectories(self):
        now = 1_800_000_000.0
        checkpoint_root = self.hot / "runs/r1/checkpoints"
        sources = [self._touch_with_age(checkpoint_root / name, size, 10, now)
                   for name, size in [("step.safetensors", 3), ("current/step.safetensors", 7)]]
        planned = retention.plan(self.cfg, now=now)
        self.assertEqual(len({action.dest for action in planned}), 2)
        retention.plan(self.cfg, dry_run=False, now=now)
        archive = self.cold / "archive/checkpoints/r1"
        self.assertEqual((archive / "step.safetensors").read_bytes(), b"z" * 3)
        self.assertEqual((archive / "current/step.safetensors").read_bytes(), b"z" * 7)
        self.assertTrue(all(not path.exists() for path in sources))

    def test_demotion_refuses_existing_destination(self):
        now = 1_800_000_000.0
        for kind in ("file", "directory", "symlink"):
            with self.subTest(kind=kind):
                source = self._touch_with_age(self.hot / f"runs/r1/checkpoints/{kind}", 3, 10, now)
                destination = self.cold / f"archive/checkpoints/r1/{kind}"
                destination.parent.mkdir(parents=True, exist_ok=True)
                if kind == "file":
                    destination.write_bytes(b"archive")
                elif kind == "directory":
                    destination.mkdir()
                else:
                    destination.symlink_to(destination.parent / "missing")
                with self.assertRaises(StoragePathError):
                    retention.plan(self.cfg, dry_run=False, now=now)
                self.assertEqual(source.read_bytes(), b"z" * 3)
                if kind == "file":
                    self.assertEqual(destination.read_bytes(), b"archive")
                    destination.unlink()
                elif kind == "directory":
                    self.assertEqual(list(destination.iterdir()), [])
                    destination.rmdir()
                else:
                    self.assertTrue(destination.is_symlink())
                    destination.unlink()
                source.unlink()

    def test_demotion_refuses_destination_created_during_execution(self):
        now = 1_800_000_000.0
        source = self._touch_with_age(self.hot / "runs/r1/checkpoints/step", 3, 10, now)
        action, = retention.plan(self.cfg, now=now)
        original_open = Path.open

        def competing_open(path, mode="r", *args, **kwargs):
            if path == action.dest and mode == "xb":
                path.write_bytes(b"competing checkpoint")
            return original_open(path, mode, *args, **kwargs)

        with patch.object(Path, "open", competing_open), self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=False, now=now)
        self.assertEqual(source.read_bytes(), b"z" * 3)
        self.assertEqual(action.dest.read_bytes(), b"competing checkpoint")

    def test_failed_checkpoint_copy_preserves_source_and_removes_partial_archive(self):
        now = 1_800_000_000.0
        source = self._touch_with_age(self.hot / "runs/r1/checkpoints/step", 3, 10, now)
        action, = retention.plan(self.cfg, now=now)

        def failed_copy(_source, destination):
            destination.write(b"partial")
            raise OSError("copy failed")

        with patch.object(retention.shutil, "copyfileobj", failed_copy), self.assertRaises(OSError):
            retention.plan(self.cfg, dry_run=False, now=now)
        self.assertEqual(source.read_bytes(), b"z" * 3)
        self.assertFalse(action.dest.exists())

    def test_never_delete_outside_roots(self):
        storage.ensure_layout(self.cfg)
        outside_file = self.outside / "keep_me.txt"
        outside_file.write_text("do not delete", encoding="utf-8")

        # Direct external path
        with self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=True, flagged_paths=[outside_file])

        # Root directory itself
        with self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=True, flagged_paths=[self.hot])

        # Traversal in retired dataset version
        with self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=True, retired_datasets=["../outside"])

        # Symlink inside root escaping to outside_file
        escape_link = self.hot / "tmp" / "sneaky.txt"
        escape_link.symlink_to(outside_file)
        with self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=True, flagged_paths=[escape_link])

        # Symlink inside checkpoints dir escaping outside root
        ckpt_dir = self.hot / "runs" / "r1" / "checkpoints"
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        (ckpt_dir / "escape.safetensors").symlink_to(outside_file)
        with self.assertRaises(StoragePathError):
            retention.plan(self.cfg, dry_run=True)

        self.assertTrue(outside_file.exists())

    def test_dry_run_false_executes_contained_actions_only(self):
        storage.ensure_layout(self.cfg)
        now_ts = 1_800_000_000.0
        old_hot_ckpt = self._touch_with_age(
            self.hot / "runs" / "r1" / "checkpoints" / "current" / "step-100.safetensors",
            128,
            10.0,
            now_ts,
        )
        flagged = self._touch_with_age(self.hot / "tmp" / "hit.png", 64, 0.0, now_ts)
        rejected = self._touch_with_age(
            self.cold / "archive" / "rejected" / "old.png",
            32,
            95.0,
            now_ts,
        )

        # Without prune_rejected=True, rejected stays untouched.
        plan = retention.plan(
            self.cfg,
            dry_run=False,
            now=now_ts,
            flagged_paths=[(flagged, "character_block_hits")],
        )
        self.assertTrue(plan.executed)
        self.assertFalse(plan.dry_run)
        self.assertFalse(old_hot_ckpt.exists())
        self.assertTrue((self.cold / "archive" / "checkpoints" / "r1" / "current" / "step-100.safetensors").is_file())
        self.assertFalse(flagged.exists())
        self.assertTrue(rejected.exists())

        # With prune_rejected=True, old rejected item deletes.
        prune_plan = retention.plan(self.cfg, dry_run=False, now=now_ts, prune_rejected=True)
        self.assertEqual(len(prune_plan), 1)
        self.assertFalse(rejected.exists())


if __name__ == "__main__":
    unittest.main()
