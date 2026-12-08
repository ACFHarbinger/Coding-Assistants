"""Media browser: sandbox, kinds, take records, verdict log, HTTP Range."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.server import serve
from src.dashboard import api
from src.dashboard.review import media
from src.shared.errors import JobError


class MediaTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.clips = base / "clips"
        (self.clips / "cut").mkdir(parents=True)
        (self.clips / "cut" / "take_seed7.ogv").write_bytes(bytes(range(200)))
        (self.clips / "cut" / "take_seed7.take.json").write_text(json.dumps({"seed": 7, "branch": "fast"}))
        (self.clips / "cut" / "take_seed7.mp4").write_bytes(b"mp4data")
        (self.clips / "cut" / "notes.txt").write_text("no")
        (self.clips / "cut" / ".hidden.mp4").write_bytes(b"x")
        (base / "models").mkdir()
        (base / "models" / "prop.glb").write_bytes(b"glTF")
        self.ui = base / "ui"
        (self.ui / "icons").mkdir(parents=True)
        (self.ui / "icons" / "cost.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.ui / "icons" / "cost.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        self.art_models = base / "art_models"
        (self.art_models / "props").mkdir(parents=True)
        (self.art_models / "props" / "lantern.glb").write_bytes(b"glTF")
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(base / "data"),
            "ROGUE_PLAY_HOT": str(base / "hot"),
            "ROGUE_PLAY_MEDIA_CLIPS": str(self.clips),
            "ROGUE_PLAY_MEDIA_MODELS": str(base / "models"),
            "ROGUE_PLAY_MEDIA_CONCEPTS": str(base / "missing"),
            "ROGUE_PLAY_MEDIA_UI": str(self.ui),
            "ROGUE_PLAY_MEDIA_ART_MODELS": str(self.art_models),
            "ROGUE_PLAY_MEDIA_OUTFITS": str(base / "outfits"),
        })
        env.start()
        self.addCleanup(env.stop)

    def test_listing_kinds_and_hidden(self):
        top = media.list_dir("clips", "")
        self.assertEqual(top["dirs"], ["cut"])
        files = {f["name"]: f for f in media.list_dir("clips", "cut")["files"]}
        self.assertEqual(sorted(files), ["take_seed7.mp4", "take_seed7.ogv"])
        self.assertEqual(files["take_seed7.ogv"]["kind"], "video")
        self.assertTrue(files["take_seed7.ogv"]["has_record"])
        self.assertEqual(media.list_dir("models", "")["files"][0]["kind"], "model")
        self.assertEqual(media.list_dir("concepts", "")["files"], [])  # missing root is empty, not an error
        ui_files = {f["name"]: f for f in media.list_dir("ui", "icons")["files"]}
        self.assertEqual(sorted(ui_files), ["cost.png", "cost.svg"])
        self.assertEqual(ui_files["cost.png"]["kind"], "image")
        self.assertEqual(ui_files["cost.svg"]["kind"], "image")
        art_model_files = media.list_dir("art_models", "props")["files"]
        self.assertEqual([(f["name"], f["kind"]) for f in art_model_files], [("lantern.glb", "model")])
        root_ids = {r["id"]: r["present"] for r in media.list_roots()["roots"]}
        self.assertTrue(root_ids["ui"])
        self.assertTrue(root_ids["art_models"])

    def test_missing_folder_and_unknown_worktree_are_empty(self):
        missing = media.list_dir("clips", "layered-gt-w1/adult_f_tpose")
        self.assertEqual(missing["files"], [])
        self.assertEqual(missing["dirs"], [])
        self.assertEqual(missing["path"], "layered-gt-w1/adult_f_tpose")
        with patch.dict(os.environ, {"ROGUE_PLAY_MEDIA_MODELS": ""}):
            gone = media.list_dir("models", "layered-gt-w1/adult_f_tpose", "no-such-tree")
        self.assertEqual(gone["files"], [])
        self.assertEqual(gone["dirs"], [])
        self.assertEqual(gone["worktree"], "no-such-tree")
        with self.assertRaises(JobError):
            media.list_dir("nope", "")

    def test_media_worktree_listing_alias(self):
        self.assertEqual(api.media_worktree_path("/media/art-lab"), "art-lab")
        self.assertIsNone(api.media_worktree_path("/media/list"))
        self.assertIsNone(api.media_worktree_path("/media/file"))
        self.assertIsNone(api.media_worktree_path("/media/meta"))
        self.assertTrue(api.claims("GET", "/media/art-lab"))
        self.assertTrue(api.claims("GET", "/media/list"))
        status, body, ctype = api.handle(
            "GET", "/media/art-lab",
            {"root": ["models"], "dir": ["layered-gt-w1/adult_f_tpose"], "worktree": ["art-lab"]},
            None, b"", None,
        )
        self.assertEqual((status, ctype.split(";")[0]), (200, "application/json"))
        self.assertEqual(body["root"], "models")
        self.assertEqual(body["path"], "layered-gt-w1/adult_f_tpose")
        self.assertEqual(body["files"], [])
        self.assertEqual(body["dirs"], [])
        self.assertEqual(body["worktree"], "art-lab")

    def test_mark_dir_seen_is_recursive_idempotent_and_keeps_verdicts(self):
        (self.ui / "icons" / "sub").mkdir()
        (self.ui / "icons" / "sub" / "deep.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        media.save_verdict("ui", "icons/cost.png", "keep", "", False, None)
        first = media.mark_dir_seen("ui", "icons", None, True)
        self.assertEqual(first["files"], 3)
        self.assertEqual(first["marked"], 3)
        self.assertEqual(first["folders"], 2)
        listing = media.list_dir("ui", "icons")
        self.assertTrue(all(f["seen"] for f in listing["files"]))
        self.assertTrue(media.list_dir("ui", "icons/sub")["files"][0]["seen"])
        self.assertEqual(media.mark_dir_seen("ui", "icons", None, True)["marked"], 0)
        self.assertEqual(len(media.latest_verdicts("ui")["verdicts"]), 1)  # seen never writes a verdict

    def test_mark_dir_seen_not_recursive_and_rejects_bad_input(self):
        (self.ui / "icons" / "sub").mkdir()
        (self.ui / "icons" / "sub" / "deep.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        out = media.mark_dir_seen("ui", "icons", None, False)
        self.assertEqual(out["files"], 2)
        self.assertFalse(media.list_dir("ui", "icons/sub")["files"][0]["seen"])
        with self.assertRaises(JobError):
            media.mark_dir_seen("nope", "", None, True)
        with self.assertRaises(JobError):
            media.mark_dir_seen("ui", "../etc", None, True)

    def test_ui_and_art_models_file_info_and_verdict(self):
        path, mime = media.file_info("ui", "icons/cost.svg")
        self.assertEqual(path.name, "cost.svg")
        self.assertEqual(mime, "image/svg+xml")
        model_path, model_mime = media.file_info("art_models", "props/lantern.glb")
        self.assertEqual(model_path.name, "lantern.glb")
        self.assertEqual(model_mime, "model/gltf-binary")
        saved = media.save_verdict("ui", "icons/cost.png", "keep", "crisp at 32px", True)
        self.assertEqual((saved["root"], saved["verdict"]), ("ui", "keep"))
        saved_model = media.save_verdict("art_models", "props/lantern.glb", "maybe", "check silhouette", False)
        self.assertEqual((saved_model["root"], saved_model["verdict"]), ("art_models", "maybe"))
        self.assertEqual(len(media.latest_verdicts("ui")["verdicts"]), 1)
        self.assertEqual(len(media.latest_verdicts("art_models")["verdicts"]), 1)
        with self.assertRaises(JobError):
            media.file_info("ui", "../clips/cut/take_seed7.ogv")

    def test_sandbox(self):
        for bad in ("../x", "cut/../../x", "/etc", "cut/..", "a\\b"):
            with self.assertRaises(JobError, msg=bad):
                media.list_dir("clips", bad)
        with self.assertRaises(JobError):
            media.list_dir("nope", "")
        with self.assertRaises(JobError):
            media.file_info("clips", "cut/notes.txt")
        outside = Path(self._tmp.name) / "secret.png"
        outside.write_bytes(b"x")
        (self.clips / "link.png").symlink_to(outside)
        with self.assertRaises(JobError):
            media.file_info("clips", "link.png")

    def test_record_beside_clip(self):
        self.assertEqual(media.record("clips", "cut/take_seed7.ogv")["record"], {"seed": 7, "branch": "fast"})
        # the same record serves the mp4 and the ogv of one take
        self.assertEqual(media.record("clips", "cut/take_seed7.mp4")["record"]["seed"], 7)
        self.assertIsNone(media.record("models", "prop.glb")["record"])

    def test_verdicts_latest_wins_and_validates(self):
        media.save_verdict("clips", "cut/take_seed7.ogv", "maybe", "blade grows", False)
        media.save_verdict("clips", "cut/take_seed7.ogv", "reject", " blade too long ", True)
        rows = media.latest_verdicts("clips")["verdicts"]
        latest = next(row for row in rows if row["path"] == "cut/take_seed7.ogv")
        self.assertEqual((latest["verdict"], latest["note"], latest["watched_all"]), ("reject", "blade too long", True))
        self.assertEqual(media.latest_verdicts("clips", "other")["verdicts"], [])
        with self.assertRaises(JobError):
            media.save_verdict("clips", "cut/take_seed7.ogv", "winner", "", False)
        with self.assertRaises(JobError):
            media.save_verdict("clips", "cut/missing.ogv", "keep", "", False)

    def test_verdict_score_optional_and_validated(self):
        media.save_verdict("clips", "cut/take_seed7.ogv", "keep", "", False)
        self.assertNotIn("score", media.latest_verdicts("clips")["verdicts"][0])
        media.save_verdict("clips", "cut/take_seed7.ogv", "keep", "", False, score=3)
        self.assertEqual(media.latest_verdicts("clips")["verdicts"][0]["score"], 3)
        media.save_verdict("clips", "cut/take_seed7.ogv", "maybe", "", False, score=0)
        self.assertEqual(media.latest_verdicts("clips")["verdicts"][0]["score"], 0)
        media.save_verdict("clips", "cut/take_seed7.ogv", "maybe", "", False)
        self.assertIsNone(media.latest_verdicts("clips")["verdicts"][0].get("score"))
        for bad in (5, -1, True, 2.0, "3"):
            with self.assertRaises(JobError) as ctx:
                media.save_verdict("clips", "cut/take_seed7.ogv", "keep", "", False, score=bad)
            self.assertIn("score must be an integer from 0 to 4", str(ctx.exception))
        lines = media._log().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 4)

    def test_http_range_and_verdict(self):
        headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        url = f"{base}/media/file?root=clips&path=cut/take_seed7.ogv"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.headers["Accept-Ranges"]), (200, "video/ogg", "bytes"))
            self.assertEqual(len(r.read()), 200)
        with urllib.request.urlopen(urllib.request.Request(url, headers={**headers, "Range": "bytes=10-19"})) as r:
            self.assertEqual(r.status, 206)
            self.assertEqual(r.headers["Content-Range"], "bytes 10-19/200")
            self.assertEqual(r.read(), bytes(range(10, 20)))
        with urllib.request.urlopen(urllib.request.Request(url, headers={**headers, "Range": "bytes=-5"})) as r:
            self.assertEqual(r.read(), bytes(range(195, 200)))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(urllib.request.Request(url, headers={**headers, "Range": "bytes=500-"}))
        self.assertEqual(ctx.exception.code, 416)
        ctx.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(urllib.request.Request(f"{base}/media/file?root=clips&path=../x", headers=headers))
        self.assertEqual(ctx.exception.code, 400)
        ctx.exception.close()
        body = json.dumps({"root": "clips", "path": "cut/take_seed7.ogv", "verdict": "keep", "note": "ok", "watched_all": True}).encode()
        req = urllib.request.Request(f"{base}/media/verdict", data=body, method="POST",
                                     headers={**headers, "content-type": "application/json"})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(json.load(r)["verdict"], "keep")
        with urllib.request.urlopen(urllib.request.Request(f"{base}/media/verdicts?root=clips", headers=headers)) as r:
            self.assertIn("cut/take_seed7.ogv", [row["path"] for row in json.load(r)["verdicts"]])


if __name__ == "__main__":
    unittest.main()
