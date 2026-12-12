"""Security-review fixes: overseer gates, out-dir guards, preview hardening, drain, worker pipes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from rp_host import HOST as REPO_ROOT, needs_package  # the game/ folder a job may not write is the host's
from src.dashboard.review import extract as extract_dashboard
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError
from src.supervise.store import OVERSEER_KINDS, JobStore
from src.supervise.supervisor import Supervisor, _Drain


class _NullBroker:
    def call(self, operation, **args):
        return {}

    def close(self):
        pass


class ServerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.root),
                                           "ROGUE_PLAY_HOT": str(self.root / "hot")})
        env.start()
        self.addCleanup(env.stop)
        extract_dashboard._stores.clear()
        extract_dashboard._preview_jobs.clear()
        self.supervisor = Supervisor(JobStore(), cpu_job_cap=1, broker=_NullBroker(),
                                     worker_factory=self.spawn, cancel_grace=0.02)
        self.addCleanup(self.supervisor.close)
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def spawn(self, row, env):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"],
                                env=env, start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def call(self, method, path, payload=None, token=None):
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
        try:
            return response.status, json.loads(raw)
        except ValueError:
            return response.status, raw


class OverseerGateTests(ServerCase):
    def test_extract_stitch_frames_need_overseer(self):
        self.assertLessEqual({"extract", "stitch"}, OVERSEER_KINDS)
        for kind in ("extract", "stitch", "frames"):
            status, _ = self.call("POST", "/jobs/pipeline", {"kind": kind, "payload": {}}, self.partner)
            self.assertEqual(status, 403, kind)
            status, body = self.call("POST", "/jobs/pipeline", {"kind": kind, "payload": {}}, self.overseer)
            self.assertEqual(status, 201, (kind, body))  # overseer works without confirm
        self.assertEqual(self.call("POST", "/jobs/pipeline", {"kind": "crawl", "payload": {}}, self.partner)[0], 201)

    def test_cancel_extract_needs_overseer(self):
        job = self.supervisor.enqueue("extract", {})
        self.assertEqual(self.call("POST", f"/jobs/pipeline/{job['id']}/cancel", {}, self.partner)[0], 403)

    def test_extract_gets_overseer_only(self):
        job = self.supervisor.enqueue("extract", {"out_dir": str(self.root / "run")})
        path = f"/extract/runs/{job['id']}/frames"
        self.assertEqual(self.call("GET", path, token=self.partner)[0], 403)
        self.assertEqual(self.call("GET", path, token=self.overseer)[0], 200)


class OutDirTests(ServerCase):
    def test_repo_game_tree_rejected(self):
        game = REPO_ROOT / "game"
        for out in (game, game / "assets" / "x", game / "sub" / "deeper"):
            with self.assertRaises(JobError):
                extract_dashboard._check_out_arg(str(out))
        extract_dashboard._check_out_arg(str(self.root / "ok"))

    def test_run_frames_revalidates_out_dir_and_skips_bad_lines(self):
        bad = self.supervisor.enqueue("extract", {"out_dir": str(REPO_ROOT / "game" / "run")})
        with self.assertRaises(JobError):
            extract_dashboard.run_frames(bad["id"])
        run = self.root / "run"
        run.mkdir()
        (run / "frames.jsonl").write_text(
            '{"index": 0, "t_ms": 1, "keep": true}\n{not json\n[1,2]\n{"index": 1, "keep": true}\n',
            encoding="utf-8")
        job = self.supervisor.enqueue("extract", {"out_dir": str(run)})
        self.assertEqual([f["index"] for f in extract_dashboard.run_frames(job["id"])["frames"]], [0, 1])


class _FakeProc:
    """Stand-in for the ffmpeg Popen: emits one progress block, exits 0."""
    returncode = 0

    def __init__(self):
        import io
        self.stdout = io.StringIO("out_time_us=1000000\nprogress=end\n")
        self.stderr = io.StringIO("")

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0

    def kill(self):
        pass


class PreviewTests(ServerCase):
    def _clip(self):
        clip = self.root / "clip.mkv"
        clip.write_bytes(b"not really a video")
        return clip

    def test_ready_with_missing_file_is_rebuilt(self):
        clip = self._clip()
        pid = extract_dashboard.preview_id(str(clip))
        extract_dashboard._preview_jobs[pid] = {"state": "ready", "error": None}
        state = extract_dashboard._preview_state(pid)
        self.assertNotEqual(state["state"], "ready")
        self.assertIsNone(state["url"])
        with mock.patch.object(extract_dashboard.threading, "Thread") as thread:
            extract_dashboard.preview_start({"source": str(clip)})
        thread.assert_called_once()
        self.assertEqual(extract_dashboard._preview_jobs[pid]["state"], "building")

    def test_ffmpeg_command_has_nostdin_and_devnull(self):
        clip = self._clip()
        pid = extract_dashboard.preview_id(str(clip))
        extract_dashboard._preview_jobs[pid] = {"state": "building", "error": None}
        seen = {}

        def fake_popen(cmd, **kwargs):
            seen["cmd"], seen["kwargs"] = cmd, kwargs
            Path(cmd[-1]).write_bytes(b"ogg")
            return _FakeProc()

        with mock.patch.object(extract_dashboard.shutil, "which", return_value="/usr/bin/ffmpeg"), \
                mock.patch.object(extract_dashboard.subprocess, "Popen", fake_popen):
            extract_dashboard._preview_build(pid, str(clip), 5000, 60000)
        cmd = seen["cmd"]
        self.assertLess(cmd.index("-ss"), cmd.index("-i"))  # input seeking
        self.assertEqual(cmd[cmd.index("-ss") + 1], "5.000")
        self.assertEqual(cmd[cmd.index("-t") + 1], "60.000")
        self.assertIn("libx264", cmd)
        self.assertIn("+faststart", cmd)
        self.assertIn("-nostdin", seen["cmd"])
        self.assertIs(seen["kwargs"]["stdin"], subprocess.DEVNULL)
        self.assertEqual(extract_dashboard._preview_jobs[pid]["state"], "ready")

    def test_concurrent_encodes_capped_at_two(self):
        active = peak = 0
        lock = threading.Lock()

        def fake_popen(cmd, **kwargs):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.15)
            with lock:
                active -= 1
            Path(cmd[-1]).write_bytes(b"x")
            return _FakeProc()

        threads = []
        with mock.patch.object(extract_dashboard.shutil, "which", return_value="/usr/bin/ffmpeg"), \
                mock.patch.object(extract_dashboard.subprocess, "Popen", fake_popen):
            for i in range(6):
                pid = f"{i:032x}"
                extract_dashboard._preview_jobs[pid] = {"state": "building", "error": None}
                t = threading.Thread(target=extract_dashboard._preview_build, args=(pid, "/src"))
                t.start()
                threads.append(t)
            for t in threads:
                t.join(10)
        self.assertEqual(peak, 2)

    def test_cache_eviction_keeps_newest_and_current(self):
        d = extract_dashboard._preview_dir()
        d.mkdir(parents=True)
        files = []
        for i in range(8):
            p = d / f"{i:032x}.ogv"
            p.write_bytes(b"x" * 10)
            os.utime(p, (1000 + i, 1000 + i))
            files.append(p)
        with mock.patch.object(extract_dashboard.previews, "_PREVIEW_KEEP", 3):
            extract_dashboard._evict_previews(files[0])  # oldest is the one being built
        left = sorted(p.name for p in d.glob("*.ogv"))
        self.assertIn(files[0].name, left)
        self.assertEqual({p.name for p in files[5:]} - set(left), set())
        self.assertLessEqual(len(left), 4)
        with mock.patch.object(extract_dashboard.previews, "_PREVIEW_MAX_BYTES", 25):
            extract_dashboard._evict_previews(files[7])
        self.assertLessEqual(sum(p.stat().st_size for p in d.glob("*.ogv")), 30)
        self.assertTrue(files[7].exists())

    def test_signed_url_roundtrip_expiry_and_binding(self):
        pid = "a" * 32
        sig, exp = extract_dashboard.sign_preview(pid)
        self.assertTrue(extract_dashboard.verify_preview(pid, sig, exp))
        self.assertFalse(extract_dashboard.verify_preview("b" * 32, sig, exp))
        self.assertFalse(extract_dashboard.verify_preview(pid, sig, exp + 1))
        self.assertFalse(extract_dashboard.verify_preview(pid, "0" * 64, exp))
        self.assertFalse(extract_dashboard.verify_preview(pid, "", "x"))
        old_sig, old_exp = extract_dashboard.sign_preview(pid, ttl=-5)
        self.assertFalse(extract_dashboard.verify_preview(pid, old_sig, old_exp))

    def test_signed_url_serves_file_without_bearer(self):
        pid = "c" * 32
        final = extract_dashboard.preview_path(pid)
        final.parent.mkdir(parents=True)
        final.write_bytes(b"0123456789")
        extract_dashboard._preview_jobs[pid] = {"state": "ready", "error": None}
        state = extract_dashboard._preview_state(pid)
        self.assertIn("sig=", state["signed_url"])
        status, body = self.call("GET", state["signed_url"])  # no Authorization header
        self.assertEqual((status, body), (200, b"0123456789"))
        other = "d" * 32
        extract_dashboard.preview_path(other).write_bytes(b"zzz")
        bad = state["signed_url"].replace(pid, other)
        self.assertEqual(self.call("GET", bad)[0], 401)
        self.assertEqual(self.call("GET", f"/extract/preview/{pid}.ogv")[0], 401)
        self.assertEqual(self.call("GET", f"/extract/preview/{pid}.ogv?token={self.overseer}")[0], 200)  # legacy
        self.assertEqual(self.call("GET", f"/extract/preview/{pid}.ogv?token={self.partner}")[0], 403)


class DrainTests(unittest.TestCase):
    def _drain(self, script):
        proc = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        drain = _Drain(proc)
        proc.wait(10)
        drain.finish(5)
        return drain

    def test_large_result_survives_and_progress_is_never_result(self):
        drain = self._drain(
            "import json\n"
            "print(json.dumps({'progress': 0.9, 'status': 's'}))\n"
            "print(json.dumps({'ok': True, 'result': {'blob': 'x' * 200000}}))\n"
            "print(json.dumps({'progress': 1.0, 'status': 'late'}), flush=True)\n")
        line = drain.result_line()
        self.assertTrue(line["ok"])
        self.assertEqual(len(line["result"]["blob"]), 200000)
        self.assertEqual(drain.progress, (1.0, "late"))

    def test_only_progress_gives_no_result(self):
        drain = self._drain("print('{\"progress\": 0.5}')")
        self.assertIsNone(drain.result_line())


class WorkerPipeTests(unittest.TestCase):
    @needs_package("PIL", "Pillow")  # pipeline.src.operations imports it
    def test_emit_and_result_tolerate_broken_stdout(self):
        sys.path.insert(0, str(REPO_ROOT))
        self.addCleanup(sys.path.remove, str(REPO_ROOT))
        try:
            from pipeline.src import job_worker
        except ImportError as exc:
            self.skipTest(f"pipeline imports unavailable: {exc}")

        class Broken:
            def write(self, _):
                raise BrokenPipeError

            def flush(self):
                raise BrokenPipeError

        fake = mock.MagicMock()
        fake.run.return_value = {"x": 1}

        def run(payload, emit):
            emit(0.5, "half")
            return {"x": 1}

        fake.run = run
        with mock.patch.object(sys, "stdout", Broken()), \
                mock.patch.dict(sys.modules, {}), \
                mock.patch("pipeline.src.operations.job.run", run, create=True), \
                mock.patch.object(job_worker, "send_heartbeat"):
            self.assertEqual(job_worker._run_dashboard_job("extract", "j1", {}), 0)
            with mock.patch("pipeline.src.operations.job.run", side_effect=ValueError("bad"), create=True):
                self.assertEqual(job_worker._run_dashboard_job("extract", "j1", {}), 1)


if __name__ == "__main__":
    unittest.main()
