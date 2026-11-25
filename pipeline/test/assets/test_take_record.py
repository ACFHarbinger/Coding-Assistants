"""take_record.py: the rp-take-record@1 schema for clip take records (T90, T103 FLF fields)."""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.videos import take_record  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR

SHA = "a" * 64


def _record(**overrides: object) -> dict:
    record: dict = {
        "format": "rp-take-record@1",
        "sheet_id": "measured-cut",
        "beat": "blade-ready",
        "seed": 7,
        "route": "local_i2v",
        "branch": "fast",
        "workflow": "game/tools/art/comfyui/clips/workflows/wan22_i2v.api.json",
        "workflow_sha256": SHA,
        "models": [
            {
                "key": "diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
                "sha256": SHA,
            }
        ],
        "prompt_file": "game/tools/art/comfyui/clips/prompts/measured-cut.json",
        "prompt_sha256": SHA,
        "width": 480,
        "height": 640,
        "frames": 65,
        "fps": 16,
        "comfy_prompt_id": "ec7da562-7e21-4dac-a0d2-f4441e1efd3b",
        "mp4_sha256": SHA,
        "ogv_sha256": SHA,
        "ffmpeg": [
            "ffmpeg",
            "-y",
            "-i",
            "in.mp4",
            "-c:v",
            "libtheora",
            "-q:v",
            "8",
            "-an",
            "out.ogv",
        ],
        "metrics": {"status": "skipped"},
    }
    record.update(overrides)
    return record


class TakeRecordTests(unittest.TestCase):
    def test_valid_record_passes(self) -> None:
        self.assertEqual(take_record.validate_record(_record()), [])

    def test_missing_field_fails(self) -> None:
        record = _record()
        del record["ogv_sha256"]
        self.assertTrue(any("ogv_sha256" in e for e in take_record.validate_record(record)))

    def test_bad_sha_and_format_fail(self) -> None:
        self.assertTrue(
            any(
                "workflow_sha256" in e
                for e in take_record.validate_record(_record(workflow_sha256="xyz"))
            )
        )
        self.assertTrue(
            any(
                "format" in e
                for e in take_record.validate_record(_record(format="rp-take-record@2"))
            )
        )

    def test_bad_branch_fails(self) -> None:
        self.assertTrue(
            any("branch" in e for e in take_record.validate_record(_record(branch="slow")))
        )

    def test_extra_key_fails(self) -> None:
        self.assertTrue(
            any(
                "unexpected property" in e for e in take_record.validate_record(_record(surprise=1))
            )
        )

    def test_write_refuses_overwrite_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.take.json"
            take_record.write_record(path, _record())
            loaded = take_record.load_record(path)
            self.assertEqual(loaded["sheet_id"], "measured-cut")
            with self.assertRaises(ValueError):
                take_record.write_record(path, _record())  # no overwrite
            with self.assertRaises(ValueError):
                take_record.write_record(Path(tmp) / "bad.take.json", _record(seed="7"))  # invalid

    def test_clip_run_take_record_matches_schema(self) -> None:
        # clip_run.take_record's field list must validate against the schema
        from pipeline.src.assets.videos import clip_run

        game = clip_run.GAME_DIR
        plan = clip_run.PlannedTake(
            sheet_id="measured-cut",
            beat_id="blade-ready",
            seed=7,
            branch="fast",
            still=game / "art/concepts/cards/measured_cut-locked.jpg",
            prompt="a blade readies",
            prompt_file=TOOLS / "clips/prompts/measured-cut.json",
            width=480,
            height=640,
            duration_s=4.0,
            fps=16,
            length=65,
            prefix="measured-cut_blade-ready_seed7_fast",
            stem="measured-cut_blade-ready_seed7_fast",
            turbo=True,
            workflow_path=clip_run.WORKFLOW_PATH,
            out_dir=clip_run.REPO_ROOT / "temp/renders/clips/measured-cut",
            route="local_i2v",
            end_still=None,
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mp4 = tmp_path / "t.mp4"
            ogv = tmp_path / "t.ogv"
            mp4.write_bytes(b"mp4")
            ogv.write_bytes(b"ogv")
            record = clip_run.take_record(
                plan,
                {"nodes": []},
                prompt_id="pid",
                mp4=mp4,
                ogv=ogv,
                ffmpeg=["ffmpeg", "-i", "t.mp4", "t.ogv"],
                metrics={"status": "skipped"},
            )
        self.assertEqual(take_record.validate_record(record), [])
        self.assertEqual(record["format"], "rp-take-record@1")

    def _sheet(self, **overrides: object) -> dict:
        sheet: dict = {
            "format": "rp-clip-sheet@1",
            "id": "measured-cut",
            "source": {
                "still": "art/concepts/cards/measured_cut-locked.jpg",
                "end_still": "art/concepts/cards/measured_cut-lunge-end.png",
            },
            "route": "first_last_frame",
        }
        sheet.update(overrides)
        return sheet

    def _flf_record(self, **overrides: object) -> dict:
        record = _record(
            route="first_last_frame",
            workflow="game/tools/art/comfyui/clips/workflows/wan22_flf2v.api.json",
            end_still="art/concepts/cards/measured_cut-lunge-end.png",
            end_still_sha256=SHA,
            end_still_provenance={
                "kind": "krita_paintover",
                "register_file": "game/art/concepts/cards/measured_cut-lunge-end.png",
            },
        )
        record.update(overrides)
        return record

    def test_flf_record_valid_and_cross_checks_pass(self) -> None:
        record = self._flf_record()
        self.assertEqual(take_record.validate_record(record), [])
        self.assertEqual(take_record.flf_failures(record, self._sheet()), [])

    def test_flf_record_requires_end_still_fields(self) -> None:
        record = _record(route="first_last_frame")
        errors = take_record.flf_failures(record, self._sheet())
        self.assertTrue(any("end_still:" in e for e in errors))
        self.assertTrue(any("end_still_sha256" in e for e in errors))
        self.assertTrue(any("end_still_provenance" in e for e in errors))
        self.assertTrue(any("FLF workflow" in e for e in errors))

    def test_flf_end_still_must_match_sheet(self) -> None:
        record = self._flf_record(end_still="art/concepts/cards/other-end.png")
        errors = take_record.flf_failures(record, self._sheet())
        self.assertTrue(any("!= sheet source.end_still" in e for e in errors))

    def test_end_still_on_non_flf_take_fails(self) -> None:
        record = _record(end_still="art/concepts/cards/measured_cut-lunge-end.png")
        errors = take_record.flf_failures(record, {"route": "local_i2v", "source": {}})
        self.assertEqual(len(errors), 1)
        self.assertIn("not 'first_last_frame'", errors[0])

    def test_flf_schema_fields_validate(self) -> None:
        self.assertEqual(take_record.validate_record(self._flf_record()), [])
        bad = self._flf_record(end_still_provenance={"kind": "magic", "register_file": "x"})
        self.assertTrue(take_record.validate_record(bad))

    def _fun_control_record(self, **overrides: object) -> dict:
        record = _record(
            route="fun_control",
            workflow="game/tools/art/comfyui/clips/workflows/wan22_fun_control.api.json",
            control_video="temp/renders/clips/motions/upright-slash/skeleton",
            control_video_sha256=SHA,
            control_generator={
                "name": "pose_motion.py",
                "keyframes_file": "game/tools/art/comfyui/clips/motions/upright-slash.json",
                "keyframes_sha256": SHA,
            },
            motion_source="upright-slash",
        )
        record.update(overrides)
        return record

    def test_fun_control_record_valid_and_guide_checks_pass(self) -> None:
        record = self._fun_control_record()
        self.assertEqual(take_record.validate_record(record), [])
        sheet = {
            "route": "fun_control",
            "source": {"still": "art/concepts/cards/measured_cut-locked.jpg"},
        }
        self.assertEqual(take_record.guide_failures(record, sheet), [])

    def test_fun_control_record_requires_guide_fields(self) -> None:
        record = _record(route="fun_control")
        errors = take_record.guide_failures(record, {"route": "fun_control", "source": {}})
        self.assertTrue(any("control_video:" in e for e in errors))
        self.assertTrue(any("control_video_sha256" in e for e in errors))
        self.assertTrue(any("control_generator" in e for e in errors))
        self.assertTrue(any("motion_source" in e for e in errors))
        self.assertTrue(any("Fun Control workflow" in e for e in errors))

    def test_control_video_on_non_fun_control_take_fails(self) -> None:
        record = _record(control_video="temp/renders/clips/motions/x")
        errors = take_record.guide_failures(record, {"route": "local_i2v", "source": {}})
        self.assertEqual(len(errors), 1)
        self.assertIn("not 'fun_control'", errors[0])

    def test_end_still_provenance_krita_spec_fields_validate(self) -> None:
        record = self._flf_record(
            end_still_provenance={
                "kind": "krita_paintover",
                "register_file": "game/art/concepts/cards/measured_cut-lunge-end.png",
                "tool": "Krita",
                "tool_version": "5.3.4.1",
                "source_still_sha256": SHA,
            }
        )
        self.assertEqual(take_record.validate_record(record), [])
        self.assertEqual(take_record.flf_failures(record, self._sheet()), [])

    def test_guide_provenance_validates(self) -> None:
        record = self._fun_control_record(
            guide={
                "id": "cmu-02_07-strike",
                "source_file": "temp/mocap/cmu/02_07.bvh",
                "window": [1686, 2045],
                "sha256": SHA,
            }
        )
        self.assertEqual(take_record.validate_record(record), [])
        bad = self._fun_control_record(guide={"id": "x"})
        self.assertTrue(take_record.validate_record(bad))
        timed = self._fun_control_record(gpu_wall_s=12.5)
        self.assertEqual(take_record.validate_record(timed), [])
        negative = self._fun_control_record(gpu_wall_s=-1)
        self.assertTrue(take_record.validate_record(negative))
        waived = self._fun_control_record(
            owner_waives_keep={"date": "2026-11-22", "note": "owner passed --owner-waives-keep"},
            loop_crossfade=10,
        )
        self.assertEqual(take_record.validate_record(waived), [])
        bad_date = self._fun_control_record(owner_waives_keep={"date": "22-11-2026"})
        self.assertTrue(take_record.validate_record(bad_date))
        posted = self._fun_control_record(
            post={
                "name": "hqdn3d",
                "ogv": "take.post.ogv",
                "ogv_sha256": SHA,
                "ffmpeg": ["ffmpeg", "-vf", "hqdn3d=4:3:6:4.5"],
            }
        )
        self.assertEqual(take_record.validate_record(posted), [])
        self.assertTrue(
            take_record.validate_record(self._fun_control_record(post={"name": "blur"}))
        )

    def test_owner_waives_keep_field_validates(self) -> None:
        record = _record(owner_waives_keep={"date": "2026-11-22", "note": "sprint 23 waiver"})
        self.assertEqual(take_record.validate_record(record), [])
        bad = _record(owner_waives_keep={"date": "22-11-2026"})
        self.assertTrue(take_record.validate_record(bad))
        bad2 = _record(owner_waives_keep={"note": "no date"})
        self.assertTrue(take_record.validate_record(bad2))


if __name__ == "__main__":
    unittest.main()
