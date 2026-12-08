"""Review metadata overrides, the out-of-repo outfits root, and outfit batch tasks."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.overseer import tasks
from src.dashboard.review import media, meta
from src.server import routes
from src.shared.errors import JobError

SYNC_SCRIPT = '''import json, pathlib, sys
here = pathlib.Path(sys.argv[0]).resolve().parent
src = pathlib.Path(here.parent / "fullpass" / "curated" / "overrides.json")
(here / "synced.json").write_text(src.read_text())
'''


class OutfitMetaTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.scripts = base / "outfit-mining" / "scripts"
        self.scripts.mkdir(parents=True)
        self.full = base / "outfit-mining" / "fullpass"
        images = self.full / "curated" / "images"
        images.mkdir(parents=True)
        (images / "b01-02_desert-kit.jpg").write_bytes(b"\xff\xd8jpg")
        batch = self.full / "batches" / "batch-01"
        batch.mkdir(parents=True)
        (batch / "02_t1_desert-kit_Anime-Bleach_abc.jpg").write_bytes(b"\xff\xd8jpg")
        (batch / "03_t2_nun_Anime-Black_Lagoon_def.jpg").write_bytes(b"\xff\xd8jpg")
        (batch / "19_t0_none_Anime-Azur_Lane_ghi.jpg").write_bytes(b"\xff\xd8jpg")
        (self.full / "raw_failures").mkdir()
        (self.full / "raw_failures" / "secret.png").write_bytes(b"\x89PNG")
        (self.full / "stray.png").write_bytes(b"\x89PNG")
        src_02 = "/data/Anime/Bleach/abc.jpg"
        src_03 = "/data/Anime/Black_Lagoon/def.jpg"
        index = {"count": 2, "items": [
            {
                "id": "b01-02", "batch": "01", "image_path": str(images / "b01-02_desert-kit.jpg"),
                "source_path": src_02, "series": "Bleach", "franchise": "Bleach",
                "concept": "desert-kit", "concepts": ["desert-kit"], "overseer_tier": "T1", "status": "keep",
                "school_flag": False, "warnings": [], "notes": "",
                "outfit_description": "Two women in desert gear.",
                "tags_general": [{"tag": "midriff", "score": 0.9}, {"tag": "2girls", "score": 0.95}],
                "characters": [{"name": "Kuchiki Rukia", "slug": "kuchiki_rukia", "source": "wd14"}],
                "labels": ["desert-kit", "T1", "keep"], "allowed_target_tiers": ["T1", "T2"],
            },
            {
                "id": "b01-03", "batch": "01", "image_path": "", "source_path": src_03,
                "series": "Black Lagoon", "concepts": ["nun"], "overseer_tier": "T2", "status": "reference-only",
                "school_flag": False, "warnings": ["⚠ T2 (VLM)"], "characters": [], "labels": ["T2"],
            },
        ]}
        (self.full / "curated" / "index.json").write_text(json.dumps(index))
        (batch / "batch.json").write_text(json.dumps({"batch": "01", "items": [
            {"index": 2, "filename": "02_t1_desert-kit_Anime-Bleach_abc.jpg", "path": src_02,
             "folder": "Anime/Bleach", "vlm_tier": "T1", "my_tier": "T1", "concept": "desert-kit",
             "school_flag": False, "warnings": []},
            {"index": 3, "filename": "03_t2_nun_Anime-Black_Lagoon_def.jpg", "path": src_03,
             "folder": "Anime/Black_Lagoon", "vlm_tier": "T2", "my_tier": "T2", "concept": "nun",
             "school_flag": False, "warnings": ["⚠ T2 (VLM)"]},
            {"index": 19, "filename": "19_t0_none_Anime-Azur_Lane_ghi.jpg", "path": "/data/Anime/Azur_Lane/ghi.jpg",
             "folder": "Anime/Azur_Lane", "vlm_tier": "T0", "my_tier": "T1", "concept": "none",
             "school_flag": True, "school_tags": [{"tag": "serafuku", "score": 0.9}],
             "warnings": ["⚠ school-uniform flag"]},
        ]}))
        self.batch_02 = "batches/batch-01/02_t1_desert-kit_Anime-Bleach_abc.jpg"
        self.batch_03 = "batches/batch-01/03_t2_nun_Anime-Black_Lagoon_def.jpg"
        self.batch_19 = "batches/batch-01/19_t0_none_Anime-Azur_Lane_ghi.jpg"
        self.curated_02 = "curated/images/b01-02_desert-kit.jpg"
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(base / "data"),
            "ROGUE_PLAY_MEDIA_CLIPS": str(base / "clips"),
            "ROGUE_PLAY_MEDIA_MODELS": str(base / "models"),
            "ROGUE_PLAY_MEDIA_CONCEPTS": str(base / "concepts"),
            "ROGUE_PLAY_MEDIA_UI": str(base / "ui"),
            "ROGUE_PLAY_MEDIA_ART_MODELS": str(base / "art_models"),
            "ROGUE_PLAY_MEDIA_OUTFITS": str(self.full),
            "ROGUE_PLAY_OUTFIT_SCRIPTS": str(self.scripts),
        })
        env.start()
        self.addCleanup(env.stop)
        (base / "concepts" / "mob-1").mkdir(parents=True)
        (base / "concepts" / "mob-1" / "a.png").write_bytes(b"\x89PNG")
        meta._CACHE["key"] = None

    # -- outfits root ------------------------------------------------------

    def test_outfits_root_only_exposes_allowlisted_folders(self):
        top = media.list_dir("outfits", "")
        self.assertEqual(sorted(top["dirs"]), ["batches", "curated"])
        self.assertEqual(top["files"], [])
        names = [f["name"] for f in media.list_dir("outfits", "batches/batch-01")["files"]]
        self.assertEqual(len(names), 3)
        self.assertNotIn("worktree", media.list_dir("outfits", "batches/batch-01", "art-lab")["files"][0])
        for bad in ("raw_failures/secret.png", "stray.png", "../outside.png", "curated/../raw_failures/secret.png"):
            with self.assertRaises(JobError):
                media.file_info("outfits", bad)
        self.assertIn("outfits", {r["id"] for r in media.list_roots()["roots"]})

    def test_outfit_verdicts_and_seen_carry_no_worktree(self):
        row = media.save_verdict("outfits", self.batch_02, "keep", "", False, "art-lab")
        self.assertNotIn("worktree", row)
        counts = media.unreviewed()
        self.assertEqual(counts["by_root"]["outfits"], 3)  # 3 batch + 1 curated - 1 verdict
        media.mark_seen("outfits", self.batch_03)
        self.assertEqual(media.unreviewed()["by_root"]["outfits"], 2)

    # -- automatic data and overrides ---------------------------------------

    def test_auto_prefill_from_curated_index_and_batch_manifest(self):
        curated = meta.get("outfits", self.curated_02)
        self.assertEqual(curated["auto"]["characters"], ["Kuchiki Rukia"])
        self.assertEqual(curated["auto"]["tags"], ["2girls", "midriff"])
        self.assertEqual(curated["info"]["curated_id"], "b01-02")
        via_batch = meta.get("outfits", self.batch_02)
        self.assertEqual(via_batch["info"]["curated_id"], "b01-02")
        self.assertEqual(via_batch["auto"]["series"], "Bleach")
        only_batch = meta.get("outfits", self.batch_19)
        self.assertIsNone(only_batch["info"]["curated_id"])
        self.assertTrue(only_batch["info"]["school_flag"])
        self.assertEqual(only_batch["auto"]["tier"], "T1")
        self.assertEqual(only_batch["auto"]["concepts"], [])
        repo = meta.get("concepts", "mob-1/a.png")
        self.assertEqual(repo["auto"]["characters"], [])
        self.assertEqual(repo["info"], {})

    def test_manual_overrides_win_and_reset_by_omission(self):
        saved = meta.save("outfits", self.batch_02, None, {
            "characters": ["Matsumoto Rangiku", "Soi Fon", "soi fon"],
            "tier": "t2",
            "note": "Rangiku and Soi Fon, not Rukia",
        })
        self.assertEqual(saved["manual"]["characters"], ["Matsumoto Rangiku", "Soi Fon"])
        self.assertEqual(saved["effective"]["characters"], ["Matsumoto Rangiku", "Soi Fon"])
        self.assertEqual(saved["effective"]["tier"], "T2")
        self.assertEqual(saved["effective"]["series"], "Bleach")  # still automatic
        self.assertEqual(saved["manual_fields"], ["characters", "tier", "note"])
        again = meta.get("outfits", self.batch_02)
        self.assertEqual(again["manual"], saved["manual"])
        reset = meta.save("outfits", self.batch_02, None, {"characters": ["Matsumoto Rangiku"]})
        self.assertEqual(reset["effective"]["tier"], "T1")
        self.assertEqual(reset["manual_fields"], ["characters"])
        log = (Path(os.environ["ROGUE_PLAY_DATA"]) / "media" / "meta.jsonl").read_text().splitlines()
        self.assertEqual(len(log), 2)

    def test_repo_items_are_tagged_with_their_worktree(self):
        row = meta.save("concepts", "mob-1/a.png", None, {"tags": ["armour"]})
        self.assertEqual(row["effective"]["tags"], ["armour"])
        self.assertEqual(row["sync"], {"status": "skipped"})

    def test_validation(self):
        for bad in ({"tier": "T3"}, {"colour": ["red"]}, {"tags": "x" * 81}, {"note": 5},
                    {"characters": [f"c{i}" for i in range(21)]}, "nope"):
            with self.assertRaises(JobError):
                meta.save("outfits", self.batch_02, None, bad)
        self.assertEqual(meta.normalize({"tags": ["  a\tb  ", "", "A B"]}), {"tags": ["a b"]})

    def test_badges_mark_t2_school_and_manual(self):
        meta.save("outfits", self.batch_19, None, {"tier": "T0", "tags": ["serafuku"]})
        rows = {r["name"]: r for r in meta.badges("outfits", "batches/batch-01")["files"]}
        self.assertEqual(rows["03_t2_nun_Anime-Black_Lagoon_def.jpg"]["tier"], "T2")
        self.assertEqual(rows["03_t2_nun_Anime-Black_Lagoon_def.jpg"]["tier_source"], "auto")
        nineteen = rows["19_t0_none_Anime-Azur_Lane_ghi.jpg"]
        self.assertTrue(nineteen["school_flag"])
        self.assertEqual((nineteen["tier"], nineteen["tier_source"]), ("T0", "manual"))
        self.assertEqual(nineteen["manual_fields"], ["tags", "tier"])

    def test_suggestions_merge_index_and_overseer_values(self):
        meta.save("outfits", self.batch_19, None, {"characters": ["Taihou"], "tags": ["wings"]})
        got = meta.suggestions()
        self.assertIn("Kuchiki Rukia", got["characters"])
        self.assertIn("Taihou", got["characters"])
        self.assertIn("wings", got["tags"])
        self.assertIn("Bleach", got["series"])

    # -- curated sync --------------------------------------------------------

    def test_sync_exports_overrides_by_curated_id_and_runs_script(self):
        (self.scripts / "curated_sync.py").write_text(SYNC_SCRIPT)
        meta.save("outfits", self.curated_02, None, {"characters": ["Soi Fon"]}, sync=False)
        result = meta.save("outfits", self.batch_02, None, {"characters": ["Matsumoto Rangiku", "Soi Fon"]})
        self.assertEqual(result["sync"]["status"], "synced")
        exported = json.loads((self.full / "curated" / "overrides.json").read_text())
        self.assertEqual(exported["overrides"], {"b01-02": {"characters": ["Matsumoto Rangiku", "Soi Fon"]}})
        self.assertTrue((self.scripts / "synced.json").is_file())
        # batch-only images have no curated record and are not exported
        meta.save("outfits", self.batch_19, None, {"tier": "T0"})
        self.assertNotIn("b01-19", meta.curated_overrides())

    def test_sync_without_script_still_exports(self):
        meta.save("outfits", self.batch_02, None, {"tier": "T2"}, sync=False)
        result = meta.sync_curated()
        self.assertEqual(result["status"], "exported-no-script")
        self.assertEqual(result["overrides"], 1)

    def test_auto_ignores_previously_applied_overrides(self):
        index = json.loads((self.full / "curated" / "index.json").read_text())
        rec = index["items"][0]
        rec["auto"] = {"characters": rec["characters"]}
        rec["characters"] = [{"name": "Soi Fon", "source": "manual"}]
        rec["manual"] = {"characters": ["Soi Fon"]}
        (self.full / "curated" / "index.json").write_text(json.dumps(index))
        meta._CACHE["key"] = None
        self.assertEqual(meta.get("outfits", self.curated_02)["auto"]["characters"], ["Kuchiki Rukia"])

    # -- tasks and routes ----------------------------------------------------

    def test_batch_task_links_to_the_batch_folder(self):
        task = meta.batch_task("batches/batch-01", "rogue-play")
        self.assertEqual(task["link"], "#/review?library=outfits&dir=batches/batch-01")
        self.assertIn("⚠ T2: 1 (03)", task["description"])
        self.assertIn("School-uniform flag (warning only): 1 (19)", task["description"])
        self.assertEqual(task["where"], "Review / outfits / batches/batch-01")
        self.assertEqual(len(tasks.list_tasks()["tasks"]), 1)
        with self.assertRaises(JobError):
            meta.batch_task("raw_failures")

    def test_task_items_accept_outfits_without_worktree_in_link(self):
        item = tasks.parse_item("rogue-play:outfits:" + self.batch_03)
        self.assertEqual(item["root"], "outfits")
        link = tasks.link_from_items([item])
        self.assertTrue(link.startswith("#/review?library=outfits&paths=batches/"))
        self.assertNotIn("worktree=", link)

    def test_http_routes(self):
        self.assertTrue(routes.claims("GET", "/media/meta"))
        self.assertTrue(routes.claims("POST", "/media/meta"))
        self.assertTrue(routes.claims("GET", "/media/meta/list"))
        self.assertTrue(routes.claims("GET", "/media/meta/suggest"))
        self.assertTrue(routes.claims("POST", "/media/meta/sync"))
        status, body, _ = routes.handle("POST", "/media/meta", {}, {
            "root": "outfits", "path": self.batch_19, "overrides": {"labels": ["wing"]}}, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(body["effective"]["labels"], ["wing"])
        status, body, _ = routes.handle("GET", "/media/meta/list", {"root": ["outfits"], "dir": ["batches/batch-01"]},
                                     None, b"", None)
        self.assertEqual(len(body["files"]), 3)
        status, body, _ = routes.handle("GET", "/media/meta", {"root": ["outfits"], "path": [self.batch_19]},
                                     None, b"", None)
        self.assertEqual(body["manual"], {"labels": ["wing"]})


if __name__ == "__main__":
    unittest.main()
