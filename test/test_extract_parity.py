"""Extractor parity routes: /extract/frame, still, export-job, delete, outputs (overseer-only, path-confined)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from src.artlab.accounts import bootstrap_overseer, save_account
from src.artlab.server import serve
from src.dashboard.review import extract as extract_dashboard
from src.pipeline.store import JobStore
from src.pipeline.supervisor import Supervisor
from src.shared.errors import JobError

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8ffff3f0005fe02fea7d6a5e90000000049454e44ae426082")


class _NullBroker:
    def call(self, operation, **args):
        return {}

    def close(self):
        pass


class ParityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self._env = mock.patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.root), "ROGUE_PLAY_HOT": str(self.root / "hot"),
            "ROGUE_PLAY_PIPELINE_PYTHON": sys.executable})
        self._env.start()
        self.addCleanup(self._env.stop)
        extract_dashboard._stores.clear()
        self.store = JobStore()
        self.supervisor = Supervisor(self.store, cpu_job_cap=1, broker=_NullBroker(),
                                     worker_factory=self.spawn, cancel_grace=0.02)
        self.addCleanup(self.supervisor.close)
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.out = self.root / "extract" / "clip" / "run1"
        (self.out / "frames").mkdir(parents=True)
        self.img = self.out / "frames" / "frame_000001.png"
        self.img.write_bytes(PNG)

    def spawn(self, row, env):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"], env=env,
                                start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def req(self, method, path, payload=None, token="overseer", raw=False):
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + (self.overseer if token == "overseer" else self.partner)
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            body = response.read()
            return response.status, (body if raw else json.loads(body)), response.headers

    def frame_path(self, path, w=None):
        q = "/extract/frame?path=" + urllib.parse.quote(str(path))
        return q + (f"&w={w}" if w else "")

    # -- frame bytes ---------------------------------------------------------

    def test_frame_serves_image_inside_extract_root(self):
        status, body, headers = self.req("GET", self.frame_path(self.img), raw=True)
        self.assertEqual(status, 200)
        self.assertEqual(body, PNG)
        self.assertEqual(headers["Content-Type"], "image/png")
        self.assertIn("max-age", headers["Cache-Control"])
        self.assertIn("private", headers["Cache-Control"])

    def test_frame_overseer_only_and_signed_url(self):
        self.assertEqual(self.req("GET", self.frame_path(self.img), token="partner")[0], 403)
        self.assertEqual(self.req("GET", self.frame_path(self.img), token=None)[0], 401)
        row = extract_dashboard.frame_row({"path": str(self.img)})
        status, body, _ = self.req("GET", row["url"], token=None, raw=True)  # <img> has no bearer
        self.assertEqual(status, 200)
        self.assertEqual(body, PNG)
        bad = row["url"].replace("sig=", "sig=0")
        self.assertEqual(self.req("GET", bad, token=None)[0], 401)
        other = self.out / "frames" / "other.png"
        other.write_bytes(PNG)
        swapped = row["url"].replace("frame_000001", "other")
        self.assertEqual(self.req("GET", swapped, token=None)[0], 401)  # sig is bound to the path

    def test_frame_confinement(self):
        secret = self.root / "secret.png"
        secret.write_bytes(PNG)
        for bad in (secret,                                            # outside the extract root
                    self.out / ".." / ".." / ".." / "secret.png",      # .. traversal (resolves outside)
                    "/etc/passwd", ""):
            status, body, _ = self.req("GET", self.frame_path(bad))
            self.assertIn(status, (400, 403, 404), str(bad))
        # symlink inside the root pointing outside
        link = self.out / "frames" / "link.png"
        link.symlink_to(secret)
        self.assertEqual(self.req("GET", self.frame_path(link))[0], 403)
        # directory symlink
        (self.out / "dirlink").symlink_to(self.root)
        self.assertEqual(self.req("GET", self.frame_path(self.out / "dirlink" / "secret.png"))[0], 403)
        # raw ".." in the URL path is refused by the dispatcher
        self.assertEqual(self.req("GET", "/extract/../etc/passwd")[0], 404)
        # non-media extension
        txt = self.out / "frames.jsonl"
        txt.write_text("{}")
        self.assertEqual(self.req("GET", self.frame_path(txt))[0], 404)
        # forbidden roots win even for a registered folder
        with self.assertRaises(JobError):
            extract_dashboard.confine(Path.home() / "Downloads" / "Data" / "x.png")

    def test_frame_thumbnail_uses_cli_and_caches(self):
        calls = []

        def fake_cli(args, **kw):
            calls.append(args)
            Path(args[args.index("--out") + 1]).write_bytes(b"\xff\xd8thumb")
            return {}

        with mock.patch.object(extract_dashboard.frames, "_cli", fake_cli):
            status, body, headers = self.req("GET", self.frame_path(self.img, 240), raw=True)
            self.assertEqual((status, body, headers["Content-Type"]), (200, b"\xff\xd8thumb", "image/jpeg"))
            self.assertEqual(self.req("GET", self.frame_path(self.img, 240), raw=True)[0], 200)
        self.assertEqual(len(calls), 1)  # second request hit _thumbs cache
        self.assertEqual(calls[0][0], "thumb")
        self.assertTrue(any((self.root / "extract" / "_thumbs").glob("*.jpg")))
        self.assertEqual(self.req("GET", self.frame_path(self.img, 99999))[0], 400)

    # -- rows ---------------------------------------------------------------

    def test_run_frames_rows_have_urls(self):
        (self.out / "frames.jsonl").write_text(json.dumps(
            {"index": 0, "blob_path": str(self.img), "t_ms": 5.0, "mode": "v0", "keep": True}) + "\n")
        job = self.supervisor.enqueue("extract", {"source": "/tmp/clip.mp4", "out_dir": str(self.out)})
        status, body, _ = self.req("GET", f"/extract/runs/{job['id']}/frames")
        row = body["frames"][0]
        self.assertTrue(row["url"].startswith("/extract/frame?path="))
        self.assertIn("w=240", row["thumb_url"])
        self.assertEqual(self.req("GET", row["url"], raw=True)[1], PNG)

    # -- outputs ------------------------------------------------------------

    def test_outputs_listing_and_confinement(self):
        (self.out / "clip_snap_1500ms.png").write_bytes(PNG)
        (self.out / "notes.txt").write_text("x")
        status, body, _ = self.req("GET", "/extract/outputs?dir=" + urllib.parse.quote(str(self.out)))
        self.assertEqual(status, 200)
        names = [i["name"] for i in body["items"]]
        self.assertEqual(names, ["clip_snap_1500ms.png", "frame_000001.png"])
        snap = body["items"][0]
        self.assertEqual((snap["kind"], snap["t_ms"], snap["size"]), ("image", 1500, len(PNG)))
        self.assertIn("thumb_url", snap)
        self.assertEqual(self.req("GET", "/extract/outputs?dir=" + urllib.parse.quote(str(self.root)))[0], 403)
        self.assertEqual(self.req("GET", "/extract/outputs?dir=/etc")[0], 403)
        self.assertEqual(self.req("GET", "/extract/outputs?dir=" + urllib.parse.quote(str(self.out)),
                                  token="partner")[0], 403)
        # symlinked entries pointing outside are not listed
        outside = self.root / "outside.png"
        outside.write_bytes(PNG)
        (self.out / "evil.png").symlink_to(outside)
        body = self.req("GET", "/extract/outputs?dir=" + urllib.parse.quote(str(self.out)))[1]
        self.assertNotIn("evil.png", [i["name"] for i in body["items"]])

    # -- delete -------------------------------------------------------------

    def test_delete_moves_to_trash_never_unlinks(self):
        outside = self.root / "keep.png"
        outside.write_bytes(PNG)
        status, body, _ = self.req("POST", "/extract/delete",
                                   {"paths": [str(self.img), str(outside), str(self.out), str(self.out / "nope.png")]})
        self.assertEqual(status, 200)
        self.assertEqual(len(body["moved"]), 1)
        moved = Path(body["moved"][0]["trash_path"])
        self.assertTrue(moved.is_file())
        self.assertEqual(moved.read_bytes(), PNG)
        self.assertIn("/extract/_trash/", str(moved))
        self.assertFalse(self.img.exists())
        self.assertTrue(outside.exists())
        reasons = {s["path"]: s["reason"] for s in body["skipped"]}
        self.assertEqual(len(reasons), 3)
        self.assertEqual(reasons[str(self.out)], "not a file")
        # trash is not itself deletable or viewable-by-delete
        again = self.req("POST", "/extract/delete", {"paths": [str(moved)]})[1]
        self.assertEqual(again["moved"], [])
        # collisions keep both
        self.img.write_bytes(PNG)
        second = self.req("POST", "/extract/delete", {"paths": [str(self.img)]})[1]
        self.assertTrue(Path(second["moved"][0]["trash_path"]).is_file())
        # validation + overseer-only
        self.assertEqual(self.req("POST", "/extract/delete", {"paths": []})[0], 400)
        self.assertEqual(self.req("POST", "/extract/delete", {"paths": [str(self.img)]}, token="partner")[0], 403)

    # -- still --------------------------------------------------------------

    def test_still_overseer_only_validation_and_cache(self):
        clip = self.root / "clip.mp4"
        clip.write_bytes(b"x")
        self.assertEqual(self.req("POST", "/extract/still", {"source": str(clip), "t_ms": 1}, token="partner")[0], 403)
        self.assertEqual(self.req("POST", "/extract/still", {"source": str(clip), "t_ms": -1})[0], 400)
        self.assertEqual(self.req("POST", "/extract/still", {"source": str(clip), "t_ms": 1, "width": 5})[0], 400)
        calls = []

        def fake_cli(args, **kw):
            calls.append(args)
            Path(args[args.index("--out") + 1]).write_bytes(b"\xff\xd8\xff\xc0\x00\x0b\x08\x00\x20\x00\x40\x01\x01\x11\x00\xff\xd9")
            return {}

        with mock.patch.object(extract_dashboard.frames, "_cli", fake_cli):
            body = self.req("POST", "/extract/still", {"source": str(clip), "t_ms": 300000})[1]
            self.req("POST", "/extract/still", {"source": str(clip), "t_ms": 300000})
        self.assertEqual(len(calls), 1)
        self.assertEqual((body["t_ms"], body["width"], body["height"]), (300000, 64, 32))
        self.assertTrue(body["url"].startswith("/extract/frame?path="))
        self.assertTrue(Path(body["path"]).is_file())

    # -- export job ---------------------------------------------------------

    def test_export_job_enqueues_with_payload(self):
        clip = self.root / "clip.mp4"
        clip.write_bytes(b"x")
        req = {"source": str(clip), "start_ms": 1000, "end_ms": 11000, "format": "gif", "fps": 12,
               "size": "480p", "vertical": True, "colors": 128, "audio": False, "speed": 2,
               "cuts_ms": [[2000, 3000]]}
        status, job, _ = self.req("POST", "/extract/export-job", req)
        self.assertEqual(status, 201)
        self.assertEqual(job["kind"], "extract")
        p = self.store.get(job["id"])["payload"]
        self.assertEqual(p["action"], "export")
        self.assertEqual((p["source"], p["start_ms"], p["end_ms"], p["format"], p["fps"], p["size"]),
                         (str(clip), 1000, 11000, "gif", 12, "480p"))
        self.assertEqual((p["vertical"], p["colors"], p["audio"], p["speed"], p["cuts_ms"]),
                         (True, 128, False, 2, [[2000, 3000]]))
        self.assertTrue(p["out_dir"].endswith("/extract/clip/exports"))
        # the job's out_dir is viewable afterwards
        Path(p["out_dir"]).mkdir(parents=True)
        (Path(p["out_dir"]) / "a.gif").write_bytes(b"GIF89a")
        self.assertEqual(self.req("GET", "/extract/outputs?dir=" + urllib.parse.quote(p["out_dir"]))[0], 200)

    def test_export_job_validation_and_overseer_only(self):
        clip = self.root / "clip.mp4"
        clip.write_bytes(b"x")
        ok = {"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "mp4"}
        self.assertEqual(self.req("POST", "/extract/export-job", ok, token="partner")[0], 403)
        for patch in ({"end_ms": 0}, {"format": "avi"}, {"fps": 99}, {"size": "9k"}, {"colors": 4},
                      {"speed": 9}, {"cuts_ms": [[5, 1]]}, {"out_dir": str(Path.home() / "Downloads/Data/x")},
                      {"out_dir": str(self.root / "Rogue-Play-Datasets/x")}):
            self.assertEqual(self.req("POST", "/extract/export-job", {**ok, **patch})[0], 400, patch)
        self.assertEqual(self.req("POST", "/extract/export-job", {**ok, "source": "/nonexistent.mp4"})[0], 404)
        self.assertEqual(self.store.list(), [])


if __name__ == "__main__":
    unittest.main()
