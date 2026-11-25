"""motion_sources.py: the motion-source register and its take-record check (T113c)."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import motion_sources, take_record  # noqa: E402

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
        "preview": "motions/cmu-01-take/composite.png",
    }
    row.update(overrides)
    return row


def _log(root: Path, *rows: dict) -> Path:
    log = root / "media" / "verdicts.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return log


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
        log = _log(
            self.root,
            {
                "ts": 1,
                "root": "clips",
                "path": "motions/cmu-01-take/composite.png",
                "verdict": "keep",
            },
        )
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.validate_register(rows, self.repo), [])
        self.assertEqual(motion_sources.check_records(self.clips, rows, log), [])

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
        problems = motion_sources.check_records(self.clips, rows, None)
        self.assertTrue(any("not approved" in p for p in problems))

    def test_record_citing_unapproved_preview_fails(self) -> None:
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record())
        rows = motion_sources.load_register(self.register)
        # no verdict on the preview at all
        log = _log(self.root)
        problems = motion_sources.check_records(self.clips, rows, log)
        self.assertTrue(any("not owner-approved" in p for p in problems), problems)
        # a reject verdict does not approve either
        log = _log(
            self.root,
            {
                "ts": 1,
                "root": "clips",
                "path": "motions/cmu-01-take/composite.png",
                "verdict": "reject",
            },
        )
        problems = motion_sources.check_records(self.clips, rows, log)
        self.assertTrue(any("not owner-approved" in p for p in problems), problems)

    def test_record_citing_source_without_preview_fails(self) -> None:
        row = _row(sha256=self.sha)
        del row["preview"]
        self._write_register(row)
        self._write_record(_record())
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.check_records(self.clips, rows, None)
        self.assertTrue(any("no registered preview" in p for p in problems), problems)

    def test_temp_path_rows_skip_existence_but_check_sha_when_present(self) -> None:
        bvh = self.repo / "temp" / "mocap" / "x.bvh"
        bvh.parent.mkdir(parents=True)
        bvh.write_bytes(b"BVH")
        sha = hashlib.sha256(b"BVH").hexdigest()
        self._write_register(_row(id="t1", path="temp/mocap/x.bvh", sha256=sha, preview=None))
        self._write_register(_row(id="t1", path="temp/mocap/x.bvh", sha256=sha))
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.validate_register(rows, self.repo), [])
        self._write_register(_row(id="t1", path="temp/mocap/x.bvh", sha256=SHA))
        rows = motion_sources.load_register(self.register)
        self.assertTrue(
            any("sha256 mismatch" in p for p in motion_sources.validate_register(rows, self.repo))
        )
        # absent temp file: no existence complaint
        bvh.unlink()
        self.assertEqual(motion_sources.validate_register(rows, self.repo), [])

    def test_check_previews_traces_guide_manifests(self) -> None:
        self._write_register(_row(sha256=self.sha))
        guide_dir = self.clips.parent / "motions" / "cmu-01-take"
        guide_dir.mkdir(parents=True)
        (guide_dir / "guide.json").write_text(
            json.dumps(
                {
                    "source_bvh": "/data/mocap/cmu-01.bvh",
                    "source_sha256": self.sha,
                }
            ),
            encoding="utf-8",
        )
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.check_previews(self.clips.parent, rows), [])
        # unknown sha -> problem
        (guide_dir / "guide.json").write_text(
            json.dumps({"source_bvh": "/x/y.bvh", "source_sha256": "f" * 64}), encoding="utf-8"
        )
        problems = motion_sources.check_previews(self.clips.parent, rows)
        self.assertTrue(any("matches no motion-sources.jsonl row" in p for p in problems), problems)

    def test_check_previews_variant_dir_traces_to_source_row(self) -> None:
        # T133: an unregistered variant guide dir (yaw/ease-in/speed variant) is
        # fine as long as its source_sha256 matches a register row
        self._write_register(_row(sha256=self.sha))
        variant = self.clips.parent / "motions" / "cmu-01-take-yaw45"
        variant.mkdir(parents=True)
        (variant / "guide.json").write_text(
            json.dumps({"source_bvh": "/data/mocap/cmu-01.bvh", "source_sha256": self.sha}),
            encoding="utf-8",
        )
        rows = motion_sources.load_register(self.register)
        self.assertEqual(motion_sources.check_previews(self.clips.parent, rows), [])

    def test_guide_report_groups_by_state(self) -> None:
        # T133: guides are listed grouped by state with a states: summary line
        self._write_register(
            _row(sha256=self.sha, preview="motions/a/composite.png"),
            _row(
                id="cmu-02",
                sha256=self.sha,
                preview="motions/b/composite.png",
                path="game/tools/art/comfyui/clips/motions/cmu-02.bvh",
            ),
            _row(
                id="cmu-03",
                sha256=self.sha,
                preview="motions/c/composite.png",
                path="game/tools/art/comfyui/clips/motions/cmu-03.bvh",
            ),
            _row(
                id="cmu-04",
                sha256=self.sha,
                preview="motions/d/composite.png",
                path="game/tools/art/comfyui/clips/motions/cmu-04.bvh",
            ),
            _row(
                id="cmu-05",
                sha256=self.sha,
                preview=None,
                path="game/tools/art/comfyui/clips/motions/cmu-05.bvh",
            ),
        )
        log = _log(
            self.root,
            {"ts": 1, "root": "clips", "path": "motions/a/composite.png", "verdict": "keep"},
            {"ts": 2, "root": "clips", "path": "motions/b/composite.png", "verdict": "reject"},
            {"ts": 3, "root": "clips", "path": "motions/c/composite.png", "verdict": "maybe"},
        )
        rows = motion_sources.load_register(self.register)
        report = motion_sources.guide_report(rows, log)
        self.assertEqual(report[0], "  states: approved 1, maybe 1, reject 1, pending 1")
        self.assertTrue(any("guide cmu-01-take" in line and "approved" in line for line in report))
        self.assertTrue(any("guide cmu-02" in line and "reject" in line for line in report))
        self.assertTrue(any("guide cmu-03" in line and "maybe" in line for line in report))
        self.assertTrue(any("guide cmu-04" in line and "pending" in line for line in report))
        self.assertFalse(any("cmu-05" in line for line in report))  # no preview -> not listed

    def test_take_summary_counts_verdicts_by_route_branch(self) -> None:
        # T133: takes are summarised per route/branch with verdict counts
        self._write_record(_record(), name="measured-cut_step-thrust_seed7_fast.take.json")
        self._write_record(
            _record(branch="20step", seed=23),
            name="measured-cut_step-thrust_seed23_20step.take.json",
        )
        self._write_record(
            _record(branch="20step", seed=99, route="local_i2v"),
            name="measured-cut_step-thrust_seed99_20step.take.json",
        )
        log = _log(
            self.root,
            {
                "ts": 1,
                "root": "clips",
                "path": "measured-cut_step-thrust_seed7_fast.ogv",
                "verdict": "reject",
            },
            {
                "ts": 2,
                "root": "clips",
                "path": "measured-cut_step-thrust_seed23_20step.ogv",
                "verdict": "keep",
            },
        )
        lines = motion_sources.take_summary(self.clips, log)
        self.assertEqual(
            lines,
            [
                "  takes fun_control/20step: keep 1",
                "  takes fun_control/fast: reject 1",
                "  takes local_i2v/20step: unjudged 1",
            ],
        )

    def test_record_citing_unknown_source_fails(self) -> None:
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record(motion_source="nope"))
        rows = motion_sources.load_register(self.register)
        problems = motion_sources.check_records(self.clips, rows, None)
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
        self.assertEqual(motion_sources.check_records(self.clips, rows, None), [])

    def test_real_repo_register_passes(self) -> None:
        # the committed register validates on the worktree tree: the two rejected
        # hand-authored motions (in-repo paths) plus the 8 CMU rows (temp/ runtime
        # paths, sha verified only when the files are present), five of which carry
        # a guide preview (the four T116 candidates plus the s075 variant, T133)
        rows = motion_sources.load_register(motion_sources.REGISTER_PATH)
        self.assertEqual(motion_sources.validate_register(rows, motion_sources.REPO_ROOT), [])
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(by_id["upright-slash"]["status"], "rejected")
        self.assertEqual(by_id["upright-thrust"]["status"], "rejected")
        cmu = [r for r in rows if r["id"].startswith("cmu-")]
        self.assertEqual(len(cmu), 8)
        self.assertTrue(all(r["status"] == "approved" for r in cmu))
        self.assertTrue(all("mocap.cs.cmu.edu" in r["credit"] for r in cmu))
        with_preview = [r for r in cmu if r.get("preview")]
        self.assertEqual(len(with_preview), 5)
        self.assertEqual(
            by_id["cmu-02_07-s075"]["preview"],
            "motions/cmu-02_07-strike-easein-s075/composite.png",
        )

    def test_strip_skeleton_keep_also_approves(self) -> None:
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record())
        rows = motion_sources.load_register(self.register)
        strip = "motions/cmu-01-take/strip_skeleton.png"
        log = _log(self.root, {"ts": 1, "root": "clips", "path": strip, "verdict": "keep"})
        self.assertEqual(motion_sources.check_records(self.clips, rows, log), [])
        self.assertEqual(motion_sources.guide_status(rows[0], log), "approved")
        report = motion_sources.guide_report(rows, log)
        self.assertTrue(any("cmu-01-take" in line and "approved" in line for line in report))
        log2 = _log(self.root, {"ts": 1, "root": "clips", "path": strip, "verdict": "maybe"})
        self.assertEqual(motion_sources.guide_status(rows[0], log2), "maybe")

    def test_waived_take_passes_gate_without_keep(self) -> None:
        # T128: a record with owner_waives_keep is accepted even when the preview
        # has no keep verdict
        self._write_register(_row(sha256=self.sha))
        self._write_record(_record(owner_waives_keep={"date": "2026-11-22", "note": "sprint 23"}))
        rows = motion_sources.load_register(self.register)
        log = _log(self.root)  # no verdicts at all
        self.assertEqual(motion_sources.check_records(self.clips, rows, log), [])
        # same record without the waiver still fails
        self._write_record(_record(), name="plain.take.json")
        problems = motion_sources.check_records(self.clips, rows, log)
        self.assertTrue(any("owner_waives_keep" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
