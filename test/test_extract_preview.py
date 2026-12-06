"""#207: H.264 proxy preview routes for the dashboard Extract player."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from src.artlab.accounts import bootstrap_overseer, save_account
from src.artlab.server import serve
from src.dashboard.review import extract as extract_dashboard


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
class ExtractPreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.root),
                                           "ROGUE_PLAY_HOT": str(self.root / "hot")})
        env.start()
        self.addCleanup(env.stop)
        extract_dashboard._preview_jobs.clear()
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.clip = self.root / "src" / "clip.mkv"
        self.clip.parent.mkdir()
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                        "-i", "testsrc2=size=320x240:rate=12:duration=2", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", str(self.clip)], check=True)

    def req(self, method, path, payload=None, token=None, headers=None):
        data = json.dumps(payload).encode() if payload is not None else None
        h = {"Authorization": "Bearer " + (token or self.overseer), **(headers or {})}
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, response.headers, response.read()

    def post(self, source, token=None):
        status, _, body = self.req("POST", "/extract/preview", {"source": str(source)}, token)
        return status, json.loads(body)

    def build(self):
        status, body = self.post(self.clip)
        self.assertEqual(status, 200)
        for _ in range(200):
            if body["state"] != "building":
                break
            time.sleep(0.1)
            body = json.loads(self.req("GET", f"/extract/preview/{body['id']}/status")[2])
        self.assertEqual(body["state"], "ready", body)
        return body

    def test_build_ready_cache_reuse_and_range(self):
        body = self.build()
        pid = body["id"]
        self.assertEqual(body["url"], f"/extract/preview/{pid}.mp4")
        cached = self.root / "extract" / "_preview" / f"{pid}.mp4"
        self.assertTrue(cached.is_file())
        self.assertEqual(list(self.clip.parent.iterdir()), [self.clip])  # nothing beside the source
        self.assertFalse(list(cached.parent.glob("*.part")))
        mtime = cached.stat().st_mtime_ns
        status, again = self.post(self.clip)
        self.assertEqual((status, again["state"], again["id"]), (200, "ready", pid))
        self.assertEqual(cached.stat().st_mtime_ns, mtime)
        data = cached.read_bytes()
        status, headers, got = self.req("GET", body["url"])
        self.assertEqual((status, headers["Content-Type"], headers["Accept-Ranges"]), (200, "video/mp4", "bytes"))
        self.assertIn("private", headers["Cache-Control"])
        self.assertEqual(got, data)
        # HEAD works cleanly (WebKitGTK/libsoup probes Range/Content-Length via HEAD).
        status, headers, got = self.req("HEAD", body["url"])
        self.assertEqual((status, headers["Content-Type"], headers["Content-Length"], got),
                         (200, "video/mp4", str(len(data)), b""))
        status, headers, got = self.req("GET", body["url"], headers={"Range": "bytes=10-99"})
        self.assertEqual(status, 206)
        self.assertEqual(headers["Content-Range"], f"bytes 10-99/{len(data)}")
        self.assertEqual(headers["Content-Length"], "90")
        self.assertEqual(got, data[10:100])
        # <video> tags cannot send headers: ?token= works for the file URL.
        request = urllib.request.Request(f"{self.base}{body['url']}?token={self.overseer}",
                                         headers={"Range": "bytes=0-3"})
        with urllib.request.urlopen(request) as r:
            self.assertEqual((r.status, r.read()), (206, data[:4]))

    def test_window_ids_and_progress(self):
        a = self.build()
        for key in ("progress", "start_ms", "duration_ms", "state", "url", "signed_url", "error"):
            self.assertIn(key, a)
        self.assertEqual((a["start_ms"], a["duration_ms"], a["progress"]), (0, 180000, 1.0))
        status, _, raw = self.req("POST", "/extract/preview",
                                  {"source": str(self.clip), "start_ms": 1000, "duration_ms": 1000})
        b = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertRegex(b["id"], r"^[a-f0-9]{32}$")
        self.assertNotEqual(b["id"], a["id"])
        for _ in range(200):
            if b["state"] != "building":
                break
            time.sleep(0.1)
            b = json.loads(self.req("GET", f"/extract/preview/{b['id']}/status")[2])
        self.assertEqual((b["state"], b["start_ms"], b["duration_ms"]), ("ready", 1000, 1000))
        self.assertIsNotNone(b["progress"])
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(self.root / "extract" / "_preview" / f"{b['id']}.mp4")],
                               capture_output=True, text=True)
        if probe.returncode == 0 and probe.stdout.strip():
            self.assertLess(float(probe.stdout), 1.6)

    def test_superseded_preview_build_is_cancelled(self):
        terminated = []

        class _SlowProc:
            def __init__(self):
                self.returncode = 0
                self._done = False
                self.stderr = mock.Mock(read=lambda: "")
                self.stdout = self._iter_out()

            def _iter_out(self):
                for _ in range(40):
                    if self._done:
                        break
                    time.sleep(0.05)
                    yield "out_time_us=100000\n"

            def terminate(self):
                terminated.append(True)
                self._done = True
                self.returncode = -15

            def kill(self):
                self.terminate()

            def poll(self):
                return self.returncode if self._done else None

            def wait(self, timeout=None):
                self._done = True
                return self.returncode

        with mock.patch.object(extract_dashboard.subprocess, "Popen", side_effect=lambda *a, **kw: _SlowProc()):
            s1, _, r1 = self.req("POST", "/extract/preview", {"source": str(self.clip), "start_ms": 0})
            self.assertEqual(s1, 200)
            pid1 = json.loads(r1)["id"]
            time.sleep(0.1)
            s2, _, r2 = self.req("POST", "/extract/preview", {"source": str(self.clip), "start_ms": 1000})
            self.assertEqual(s2, 200)
            pid2 = json.loads(r2)["id"]
            self.assertNotEqual(pid1, pid2)
            # Cancel pid2 too so cleanup finishes fast.
            extract_dashboard._cancel_superseded_previews(str(self.clip.resolve()), "none")
            time.sleep(0.15)
        self.assertTrue(terminated)
        st1 = json.loads(self.req("GET", f"/extract/preview/{pid1}/status")[2])
        self.assertEqual(st1["state"], "failed")
        self.assertIn("superseded", st1["error"])

    def test_window_validation(self):
        for bad in ({"start_ms": -1}, {"duration_ms": 600001}, {"duration_ms": "x"}, {"start_ms": True}, {"format": "avi"}):
            status, _, _ = self.req("POST", "/extract/preview", {"source": str(self.clip), **bad})
            self.assertEqual(status, 400, bad)

    def test_rejections(self):
        self.assertEqual(self.post(self.root / "nope.mkv")[0], 404)
        self.assertEqual(self.post(self.clip.parent)[0], 400)
        self.assertEqual(self.post("")[0], 400)
        self.assertEqual(self.req("GET", "/extract/preview/..%2f..%2fx/status")[0], 404)
        self.assertEqual(self.req("GET", "/extract/preview/XYZ/status")[0], 404)
        self.assertEqual(self.req("GET", "/extract/preview/" + "a" * 32 + "/status")[0], 404)
        self.assertEqual(self.req("GET", "/extract/preview/" + "a" * 32 + ".mp4")[0], 404)
        self.assertEqual(self.req("GET", "/extract/preview/" + "a" * 32 + ".ogv")[0], 404)
        self.assertEqual(self.req("GET", "/extract/preview/../../etc/passwd.mp4")[0], 404)

    def test_overseer_only(self):
        self.assertEqual(self.post(self.clip, token=self.partner)[0], 403)
        body = self.build()
        self.assertEqual(self.req("GET", body["url"], token=self.partner)[0], 403)
        self.assertEqual(self.req("GET", f"/extract/preview/{body['id']}/status", token=self.partner)[0], 403)
