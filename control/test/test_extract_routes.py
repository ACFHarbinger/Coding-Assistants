"""#202 tests: extract/stitch job kinds + dashboard Extract routes.

- ``extract``/``stitch`` register in the pipeline store; ``frames`` stays an
  alias normalized to ``extract`` on enqueue.
- ``POST /extract/probe|snapshot|export`` are overseer-only and validate payloads;
  ``GET /extract/runs/{id}/frames`` lists kept frames from the run's
  frames.jsonl on disk.
- End-to-end over HTTP with a real worker subprocess (skipped without ffmpeg):
  one synthetic video becomes kept frames through the job queue.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from src import REPO_ROOT
from src.dashboard.review import extract as extract_dashboard
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError
from src.supervise.store import KINDS, JobStore
from src.supervise.supervisor import Supervisor
from rp_host import needs_host, needs_package


class _NullBroker:
    def call(self, operation, **args):
        return {}

    def close(self):
        pass


def _write_video(path: Path, frames: int = 12, w: int = 96, h: int = 64) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg
    px = bytearray(w * h * 3)
    raw = bytes(px) * frames
    subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "24",
         "-i", "pipe:0", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(path)],
        input=raw, check=True,
    )


class ExtractRouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self._env = mock.patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.root),
            "ROGUE_PLAY_HOT": str(self.root / "hot"),
            # The pipeline venv is bare in this environment; the system python
            # has the stdlib+yaml+PIL the extract CLI needs.
            "ROGUE_PLAY_PIPELINE_PYTHON": sys.executable,
        })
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

    def spawn(self, row, env):
        # serve() starts the supervisor's background loop, so the factory must
        # return a real Popen; a short-lived stub stands in for the worker.
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"],
                                env=env, start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def call(self, method, path, payload=None, token=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"Authorization": "Bearer " + (token or self.partner)},
        )
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response)

    # -- job kinds -----------------------------------------------------------

    def test_extract_stitch_kinds_registered_and_frames_alias(self):
        self.assertIn("extract", KINDS)
        self.assertIn("stitch", KINDS)
        self.assertIn("frames", KINDS)  # legacy alias
        job = self.supervisor.enqueue("frames", {"source": "/tmp/x.mp4"})
        self.assertEqual(self.store.get(job["id"])["kind"], "extract")
        self.assertEqual(self.supervisor.enqueue("extract")["kind"], "extract")
        self.assertEqual(self.supervisor.enqueue("stitch")["kind"], "stitch")
        with self.assertRaises(JobError):
            self.supervisor.enqueue("bogus")

    # -- route permissions + validation --------------------------------------

    def test_extract_routes_overseer_only_and_payload_validation(self):
        # Partner is refused on the overseer-only POSTs.
        for path in ("/extract/probe", "/extract/snapshot", "/extract/export"):
            status, body = self.call("POST", path, {"source": "/tmp/x.mp4"})
            self.assertEqual(status, 403, path)
        # Overseer: missing source -> 400; nonexistent source -> 404.
        self.assertEqual(self.call("POST", "/extract/probe", {}, token=self.overseer)[0], 400)
        self.assertEqual(
            self.call("POST", "/extract/probe", {"source": "/nonexistent/v.mp4"}, token=self.overseer)[0],
            404,
        )
        # Forbidden output roots are rejected before any subprocess runs.
        clip = self.root / "clip.mp4"
        clip.write_bytes(b"x")
        status, body = self.call(
            "POST", "/extract/snapshot",
            {"source": str(clip), "t_ms": 100, "out": str(Path.home() / "Downloads/Data/x")},
            token=self.overseer,
        )
        self.assertEqual(status, 400)
        self.assertIn("Downloads/Data", body["error"])
        status, body = self.call(
            "POST", "/extract/export",
            {"source": str(clip), "start_ms": 0, "end_ms": 500, "format": "mp4",
             "out": str(self.root / "Rogue-Play-Datasets/Outfits")},
            token=self.overseer,
        )
        self.assertEqual(status, 400)
        self.assertIn("Rogue-Play-Datasets", body["error"])
        # Bad enum values -> 400.
        self.assertEqual(
            self.call("POST", "/extract/export",
                      {"source": str(clip), "start_ms": 0, "end_ms": 100, "format": "avi",
                       "out": str(self.root / "o")}, token=self.overseer)[0],
            400,
        )
        # Claims gate: the routes are claimed by the dashboard API.
        self.assertTrue(routes.claims("POST", "/extract/probe"))
        self.assertTrue(routes.claims("GET", "/extract/runs/" + "a" * 32 + "/frames"))
        self.assertFalse(routes.claims("GET", "/extract/probe"))

    @needs_host()
    @needs_package("PIL", "Pillow")
    def test_probe_route_runs_cli_subprocess(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not on PATH")
        video = self.root / "clip.mp4"
        _write_video(video)
        status, info = self.call("POST", "/extract/probe", {"source": str(video)}, token=self.overseer)
        self.assertEqual(status, 200)
        self.assertEqual(info["width"], 96)
        self.assertEqual(info["height"], 64)
        self.assertAlmostEqual(info["fps"], 24.0)

    def test_probe_route_with_mocked_cli(self):
        fake = mock.Mock(return_value={"available": True, "echo": ["probe", "/tmp/x.mp4"]})
        with mock.patch.object(extract_dashboard.frames, "_cli", fake):
            video = self.root / "clip.mp4"
            video.write_bytes(b"x")
            status, info = self.call("POST", "/extract/probe", {"source": str(video)}, token=self.overseer)
        self.assertEqual(status, 200)
        self.assertTrue(info["available"])
        fake.assert_called_once_with(["probe", str(video.resolve())])

    def test_run_frames_route_reads_frames_jsonl(self):
        run_dir = self.root / "run"
        run_dir.mkdir(parents=True)
        (run_dir / "frames.jsonl").write_text(
            json.dumps({"index": 0, "blob_path": str(run_dir / "frames/frame_000001.png"),
                        "t_ms": 0.0, "mode": "interval", "keep": True}) + "\n"
            + json.dumps({"index": 1, "blob_path": str(run_dir / "frames/frame_000002.png"),
                          "t_ms": 41.7, "mode": "interval", "keep": False}) + "\n",
            encoding="utf-8",
        )
        job = self.supervisor.enqueue("extract", {"source": "/tmp/clip.mp4", "out_dir": str(run_dir)})
        status, payload = self.call("GET", f"/extract/runs/{job['id']}/frames", token=self.overseer)
        self.assertEqual(status, 200)
        self.assertEqual(payload["job_id"], job["id"])
        self.assertEqual(len(payload["frames"]), 1)  # keep=False row filtered out
        self.assertEqual(payload["frames"][0]["t_ms"], 0.0)
        # Unknown id -> 404; non-extract job -> 404.
        self.assertEqual(self.call("GET", "/extract/runs/" + "0" * 32 + "/frames", token=self.overseer)[0], 404)
        other = self.supervisor.enqueue("crawl", {})
        self.assertEqual(self.call("GET", f"/extract/runs/{other['id']}/frames", token=self.overseer)[0], 404)

    def test_run_frames_aggregates_episode_subdirs(self):
        # #206: multi-video runs write <out_dir>/<episode>/frames.jsonl plus an
        # aggregate top-level file; when only the subdirs exist the route still
        # returns every kept frame with its episode.
        run_dir = self.root / "ep-run"
        for stem, t0 in (("ep1", 0.0), ("ep2", 41.7)):
            ep = run_dir / stem
            ep.mkdir(parents=True)
            (ep / "frames.jsonl").write_text(
                json.dumps({"index": 0, "blob_path": str(ep / "frames/frame_000001.png"),
                            "t_ms": t0, "mode": "interval", "keep": True, "episode": stem}) + "\n",
                encoding="utf-8",
            )
        job = self.supervisor.enqueue("extract", {"source": "/tmp/ep-folder", "out_dir": str(run_dir)})
        status, payload = self.call("GET", f"/extract/runs/{job['id']}/frames", token=self.overseer)
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["frames"]), 2)
        self.assertEqual({f["episode"] for f in payload["frames"]}, {"ep1", "ep2"})

    def test_out_inside_source_rejected_read_only(self):
        # #206: sources are read-only; out may not be inside the source.
        src_dir = self.root / "episode"
        src_dir.mkdir()
        clip = src_dir / "clip.mp4"
        clip.write_bytes(b"x")
        status, body = self.call(
            "POST", "/extract/snapshot",
            {"source": str(src_dir), "t_ms": 0, "out": str(src_dir / "out")},
            token=self.overseer,
        )
        self.assertEqual(status, 400)
        self.assertIn("read-only", body["error"])

    # -- end-to-end over HTTP with the real worker ----------------------------

    @needs_host()
    @needs_package("PIL", "Pillow")
    def test_extract_job_end_to_end_over_http(self):
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe not on PATH")
        self.supervisor.worker_factory = self.supervisor._spawn
        video = self.root / "clip.mp4"
        _write_video(video, frames=12)
        run_dir = self.root / "e2e-run"
        status, job = self.call(
            "POST", "/jobs/pipeline",
            {"kind": "extract",
             "payload": {"source": str(video), "out_dir": str(run_dir), "mode": "interval",
                         "interval": 2, "content_tier": "T0", "catalog": True,
                         "catalog_path": str(self.root / "catalog.sqlite3")}},
            token=self.overseer,
        )
        self.assertEqual(status, 201)
        self.assertEqual(job["kind"], "extract")
        # serve() already runs the supervisor's background loop; just poll the store.
        deadline = time.monotonic() + 90
        state = "queued"
        while time.monotonic() < deadline:
            state = self.store.get(job["id"])["state"]
            if state in ("succeeded", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual(state, "succeeded", self.store.get(job["id"]).get("error"))
        status, frames = self.call("GET", f"/extract/runs/{job['id']}/frames", token=self.overseer)
        self.assertEqual(status, 200)
        self.assertEqual(len(frames["frames"]), 6)
        self.assertTrue((run_dir / "frames.jsonl").is_file())
        self.assertTrue((run_dir / "extractor_report.json").is_file())
        # The "frames" alias runs the same extract worker.
        status, alias = self.call(
            "POST", "/jobs/pipeline",
            {"kind": "frames", "payload": {"source": str(video), "out_dir": str(self.root / "alias-run"),
                                           "mode": "interval", "interval": 4, "catalog": False}},
            token=self.overseer,
        )
        self.assertEqual(status, 201)
        self.assertEqual(alias["kind"], "extract")


if __name__ == "__main__":
    unittest.main()


class OutDefaultTests(unittest.TestCase):
    """Dashboard screens send ``out_dir`` (nullable) per the contract; the routes must accept it and default
    to ``$ROGUE_PLAY_DATA/extract/<stem>/<leaf>`` instead of failing with "out is required"."""

    def test_default_and_out_dir_alias(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"ROGUE_PLAY_DATA": tmp}):
            body = {"source": "/videos/ep01.mkv", "out_dir": None}
            out = extract_dashboard._out_for(body, "/videos/ep01.mkv", "snapshots")
            self.assertEqual(out, (Path(tmp) / "extract" / "ep01" / "snapshots").resolve())
            picked = Path(tmp) / "mine"
            out = extract_dashboard._out_for({"out_dir": str(picked)}, "/videos/ep01.mkv", "exports")
            self.assertEqual(out, picked.resolve())
            with self.assertRaises(JobError):
                extract_dashboard._out_for({"out_dir": str(Path.home() / "Downloads" / "Data" / "x")}, "/v/a.mkv", "snapshots")
