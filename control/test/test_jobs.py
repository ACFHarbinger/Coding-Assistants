"""Job queue, edit, and human decision."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src.artlab.png_edit import decode_png, encode_png
from src.artlab import jobs
from src.shared.errors import JobError
from rp_host import HOST as REPO_ROOT, needs_host


def _png() -> bytes:
    row = bytearray((10, 20, 30, 40, 50, 60))
    return encode_png(2, 2, 3, [bytearray(row), bytearray(row)])


class _Stats(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] != "/system_stats":
            self.send_response(404)
            self.end_headers()
            return
        body = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        return


class JobTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    @needs_host("pipeline/data/comfyui/workflows")
    def test_queue_edit_keep_and_freeze(self) -> None:
        self.assertIn("card_art", jobs.workflow_names())
        unscreened = jobs.create_job(workflow="card_art", prompt="nude portrait", seed=1)
        self.assertEqual(unscreened["status"], "pending")

        job = jobs.create_job(
            workflow="card_art",
            prompt="anime wooden training dummy, full figure",
            seed=7,
            asset_id="card.advance.art",
        )
        self.assertEqual(job["status"], "pending")
        updated = jobs.attach_image(job["id"], _png())
        self.assertTrue(updated["has_image"])
        edited = jobs.edit_job(job["id"], rotate_degrees=180)
        self.assertEqual(len(edited["edits"]), 1)
        restored = jobs.undo_job(job["id"])
        self.assertEqual(restored["edits"], [])
        self.assertEqual(decode_png(jobs.image_bytes(job["id"]))[3][0][:3], bytearray((10, 20, 30)))

        kept = jobs.decide_job(job["id"], decision="keep", note="matches the dummy")
        self.assertEqual(kept["status"], "kept")
        self.assertEqual(len(kept["image_sha256"]), 64)
        stored = Path(self._tmp.name) / "artlab" / "approved" / f"{job['id']}.png"
        self.assertTrue(stored.is_file())
        game_png = REPO_ROOT / "game" / f"{job['id']}.png"
        self.assertFalse(game_png.exists())
        with self.assertRaises(JobError) as frozen:
            jobs.edit_job(job["id"], rotate_degrees=90)
        self.assertEqual(frozen.exception.status, 409)

    @needs_host("pipeline/data/comfyui/workflows")
    def test_probe_records_command_without_running_batch(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Stats)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        job = jobs.create_job(workflow="background", prompt="empty arena, warm wood", seed=3, asset_id="background.fight_arena.art")
        missed = jobs.record_comfy(job["id"], url="http://127.0.0.1:9")
        self.assertFalse(missed["comfy"]["reachable"])
        self.assertEqual(missed["status"], "pending")
        with unittest.mock.patch("subprocess.Popen", side_effect=AssertionError("batch launched")):
            recorded = jobs.record_comfy(job["id"], url=f"http://127.0.0.1:{port}")
        self.assertEqual(recorded["status"], "ready_for_batch")
        self.assertTrue(recorded["comfy"]["reachable"])
        self.assertEqual(
            recorded["comfy"]["batch_command"],
            "python3 pipeline/src/assets/images/run_batch.py --only background.fight_arena.art",
        )
        with self.assertRaises(JobError):
            jobs.record_comfy(job["id"], url="http://example.com")

    @needs_host("pipeline/data/comfyui/workflows")
    def test_comfy_url_must_be_loopback_without_credentials(self) -> None:
        # RP-27H audit regression: no egress and no credential smuggling.
        job = jobs.create_job(workflow="background", prompt="empty arena, warm wood", seed=3)
        for bad in (
            "http://example.com",
            "http://127.0.0.1.evil.com",
            "http://user:pass@127.0.0.1:8188",
            "ftp://127.0.0.1:8188",
        ):
            with self.assertRaises(JobError, msg=bad):
                jobs.record_comfy(job["id"], url=bad)
        accepted = jobs.record_comfy(job["id"], url="http://localhost:9")
        self.assertFalse(accepted["comfy"]["reachable"])

    @needs_host("pipeline/data/comfyui/workflows")
    def test_keep_requires_an_image(self) -> None:
        job = jobs.create_job(workflow="enemy_sprite", prompt="standing wooden dummy", seed=0)
        with self.assertRaises(JobError):
            jobs.decide_job(job["id"], decision="keep")
        rejected = jobs.decide_job(job["id"], decision="reject", note="no pixels yet")
        self.assertEqual(rejected["status"], "rejected")
        self.assertFalse((Path(self._tmp.name) / "artlab" / "rejected" / f"{job['id']}.png").exists())


if __name__ == "__main__":
    unittest.main()
