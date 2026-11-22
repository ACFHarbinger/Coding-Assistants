"""motion_sources.py: the motion-source register and its take-record check (T113c)."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
sys.path.insert(0, str(TOOLS))

import motion_sources  # noqa: E402
import take_record  # noqa: E402

SHA = "c" * 64


def _record(**overrides: object) -> dict:
    record: dict = {
        "format": "rp-take-record@1",
        "sheet_id": "measured-cut",
        "beat": "step-thrust",
        "seed": 7,
        "route": "fun_control",
        "branch": "fast",
        "workflow": "game/tools/art/comfyui/clips/workflows/wan22_fun_control.api.json",
        "workflow_sha256": SHA,
        "models": [],
        "prompt_file": "game/tools/art/comfyui/clips/prompts/measured-cut.json",
        "prompt_sha256": SHA,
        "width": 480,
        "height": 640,
        "frames": 65,
        "fps": 16,
        "mp4_sha256": SHA,
        "ogv_sha256": SHA,
        "ffmpeg": ["ffmpeg", "-i", "a.mp4", "b.ogv"],
        "metrics": {"status": "skipped"},
        "control_video": "temp/renders/clips/motions/guide/skeleton",
        "control_video_sha256": SHA,
        "control_generator": {"name": "pose_from_bvh.py"},
        "motion_source": "cmu-01-take",
    }
    record.update(overrides)
    return record


def _row(**overrides: object) -> dict:
    row: dict = {
        "id": "cmu-01-take",
        "path": "game/tools/art/comfyui/clips/motions/cmu-01.bvh",
        "sha256": SHA,
        "license": "CMU mocap terms (commercial products allowed)",
        "license_url": "https://mocap.cs.cmu.edu/",
        "source_url": "https://huggingface.co/datasets/una-dinosauria/cmu-mocap",
        "approved_by": "owner 2026-11-23",
        "status": "approved",
    }
    row.update(overrides)
    return row


class MotionSourcesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        self.clips = self.root / "clips"
        (self.repo / "game/tools/art/comfyui/clips/motions").mkdir(parents=True)
        self.clips.mkdir(parents=True)
        self.register = self.repo / "game/tools/art/comfyui/clips/motion-sources.jsonl"
        self.bvh = self.repo / "game/tools/art/comfyui/clips/motions/cmu-01.bvh"
        self.bvh.write_bytes(b"BVHIERARCHY...")
        self.sha = hashlib.sha256(b"BVHIERARCHY...").hexdigest()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_register(self, *rows: dict) -> None:
        self.register.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def _write_record(
        self, record: dict, name: str = "measured-cut_step-thrust_seed7_fast.take.json"
    ) -> None:
        take_record.write_record(self.clips / name, record)

    def test_register_valid_and_approved_source_passes(self) -> None:
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record())
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.validate_register(rows, self.repo), [])
        self.assertEqual(motion_sources.check_records(self.clips, rows), [])

    def test_register_sha_mismatch_fails(self) -> None:
        self._write_register(_row(sha256=SHA))
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.validate_register(rows, self.repo)
        self.assertTrue(any("sha256 mismatch" in p for p in problems))

    def test_missing_field_and_bad_status_fail(self) -> None:
        row = _row(sha256=self.sha)
        del row["license"]
        row2 = _row(id="x", status="maybe", sha256=self.sha)
        self._write_register(row, row2)
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.validate_register(rows, self.repo)
        self.assertTrue(any("missing 'license'" in p for p in problems))
        self.assertTrue(any("status must be" in p for p in problems))

    def test_record_citing_rejected_source_fails(self) -> None:
        self._write_register(_row(sha256=self.sha, status="rejected"))
        self._write_record(_record())
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.check_records(self.clips, rows)
        self.assertTrue(any("not approved" in p for p in problems))

    def test_record_citing_unknown_source_fails(self) -> None:
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record(motion_source="nope"))
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.check_records(self.clips, rows)
        self.assertTrue(any("not in motion-sources.jsonl" in p for p in problems))

    def test_record_without_control_video_needs_no_source(self) -> None:
        self._write_register(_row(sha256=self.sha))
        rec = _record(
            route="local_i2v",
            workflow="game/tools/art/comfyui/clips/workflows/wan22_i2v.api.json",
        )
        rec.pop("control_video")
        rec.pop("control_video_sha256")
        rec.pop("control_generator")
        rec.pop("motion_source")
        self._write_record(rec)
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.check_records(self.clips, rows), [])

    def test_real_repo_register_passes(self) -> None:
        # the committed register (rejected hand-authored motions) validates on main's tree
        rows = motion_sources.load_register(motion_sources.REGISTER_PATH)
        self.assertEqual(motion_sources.validate_register(rows, motion_sources.REPO_ROOT), [])
        self.assertTrue(all(r["status"] == "rejected" for r in rows))


if __name__ == "__main__":
    unittest.main()
