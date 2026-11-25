"""clip_lessons.py: the generated lessons ledger and its --check (T109)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import clip_lessons, take_record  # noqa: E402

SHA = "d" * 64
OG = "measured-cut/measured-cut_blade-ready_seed7_fast.ogv"


def _record(**overrides: object) -> dict:
    record: dict = {
        "format": "rp-take-record@1",
        "sheet_id": "measured-cut",
        "beat": "blade-ready",
        "seed": 7,
        "route": "local_i2v",
        "branch": "fast",
        "workflow": "pipeline/data/comfyui/clips/workflows/wan22_i2v.api.json",
        "workflow_sha256": SHA,
        "models": [],
        "prompt_file": "pipeline/data/comfyui/clips/prompts/measured-cut.json",
        "prompt_sha256": SHA,
        "width": 480,
        "height": 640,
        "frames": 65,
        "fps": 16,
        "mp4_sha256": SHA,
        "ogv_sha256": SHA,
        "ffmpeg": ["ffmpeg", "-i", "a.mp4", "b.ogv"],
        "metrics": {"status": "skipped"},
    }
    record.update(overrides)
    return record


class ClipLessonsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.clips = root / "clips" / "measured-cut"
        self.clips.mkdir(parents=True)
        self.log = root / "media" / "verdicts.jsonl"
        self.log.parent.mkdir(parents=True)
        self.doc = root / "clip-lessons.md"
        take_record.write_record(
            self.clips / "measured-cut_blade-ready_seed7_fast.take.json", _record()
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _log_rows(self, *rows: dict) -> None:
        self.log.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_render_table_and_rules(self) -> None:
        self._log_rows(
            {
                "ts": 9,
                "root": "clips",
                "path": OG,
                "verdict": "reject",
                "note": "awkward aimless | grip, knife floating",
            }
        )
        rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        self.assertEqual(len(rows), 1)
        text = clip_lessons.render(rows)
        row_line = (
            "| `measured-cut_blade-ready_seed7_fast` | measured-cut.json | "
            "local_i2v/fast | - | reject | aimless, awkward, floating-prop |"
        )
        self.assertIn(row_line, text)
        self.assertIn("aimless \\| grip", text)  # pipe in the note is escaped
        self.assertIn("Hand-placed joint motions are rejected", text)
        self.assertIn("aimless appears in 1 of 1 judged", text)

    def test_rules_include_fun_control_fast_branch_rejection(self) -> None:
        # T133: the ledger carries the fast-branch Fun Control rule and the s075 reject
        text = clip_lessons.render([])
        self.assertIn("Fun Control", text)
        self.assertIn("point-cloud", text)
        self.assertIn("texture-noise", text)
        self.assertIn("s075", text)

    def test_rules_include_full_body_swing_distortion(self) -> None:
        # T139: the ledger records that a full-body video-gen swing distorts even on
        # the 20-step branch -> build the attack as a 2D rig
        text = clip_lessons.render([])
        self.assertIn("2D cut-out rig", text)
        self.assertIn("20-step", text)
        self.assertIn("ts 1795398547/1795398568", text)

    def test_render_rig_section_empty_and_with_clip(self) -> None:
        # T139: rig clips get their own ledger section; empty without records
        text = clip_lessons.render([], [], [])
        self.assertIn("## Rig clips (2D cut-out rig, T139)", text)
        self.assertIn("_No rig clips yet", text)
        rig = {
            "stem": "attack-01",
            "record": {
                "keys_file": "pipeline/data/comfyui/rigs/attack-01.keys.json",
                "parts": {"id": "measured-cut-rig"},
                "source_still": {"path": "game/art/concepts/cards/measured_cut-locked.jpg"},
                "owner_verdict": {
                    "verdict": "reject",
                    "ts": 7,
                    "note": "warped",
                    "source": "media/verdicts.jsonl",
                    "reason_tags": ["distortion"],
                },
            },
            "verdict": {
                "verdict": "reject",
                "ts": 7,
                "note": "warped",
                "source": "media/verdicts.jsonl",
                "reason_tags": ["distortion"],
            },
        }
        text = clip_lessons.render([], [], [rig])
        row = (
            "| `attack-01` | attack-01.keys.json | measured-cut-rig | "
            "measured_cut-locked.jpg | reject | distortion | warped |"
        )
        self.assertIn(row, text)

    def test_rules_include_idle_visible_motion(self) -> None:
        # T144: idle loops need visible motion (too-still tag, idle-breath verdicts)
        text = clip_lessons.render([])
        self.assertIn("too-still", text)
        self.assertIn("idle-breeze", text)
        self.assertIn("ts 1795401217/1795401278", text)

    def test_animation_status_table(self) -> None:
        # T150: idle / Fun Control / rig attack rows with verdict counts and last verdict
        idle = {
            "stem": "measured-cut_blade-ready_idle-alert_seed7_fast",
            "record": {
                "route": "local_i2v",
                "prompt_file": "pipeline/data/comfyui/clips/prompts/measured-cut-idle-alert.json",
            },
            "verdict": {"verdict": "keep", "ts": 1795444649, "note": "winner", "reason_tags": []},
        }
        fun = {
            "stem": "measured-cut_blade-ready_fun-slash_fun_seed7_20step",
            "record": {
                "route": "fun_control",
                "prompt_file": "pipeline/data/comfyui/clips/prompts/measured-cut-fun-slash.json",
            },
            "verdict": {
                "verdict": "reject",
                "ts": 1795398547,
                "note": "terrible",
                "reason_tags": ["distortion"],
            },
        }
        text = clip_lessons.render([idle, fun], [], [])
        self.assertIn("## Animation status (T150)", text)
        self.assertIn(
            "| Idle loop (Wan 2.2 i2v) | 1 | keep 1 | keep (ts 1795444649) | approved |", text
        )
        self.assertIn(
            "| Fun Control swing (Wan 2.2 + mocap guide) | 1 | reject 1 | "
            "reject (ts 1795398547) | rejected |",
            text,
        )
        self.assertIn("| 2D rig attack (cut-out rig, CPU) | 0 | — | — | pending |", text)
        # a category with any keep is approved even if the last verdict is a reject
        # (keeper fast take vs rejected 20-step)
        idle2 = {
            "stem": "measured-cut_blade-ready_idle-alert_seed7_20step",
            "record": {
                "route": "local_i2v",
                "prompt_file": "pipeline/data/comfyui/clips/prompts/measured-cut-idle-alert.json",
            },
            "verdict": {"verdict": "reject", "ts": 1795450772, "note": "stiff", "reason_tags": []},
        }
        text = clip_lessons.render([idle, idle2, fun], [], [])
        self.assertIn(
            "| Idle loop (Wan 2.2 i2v) | 2 | keep 1, reject 1 | "
            "reject (ts 1795450772) | approved |",
            text,
        )

    def test_rules_and_gate_hint_include_stiff_20step_lesson(self) -> None:
        # T173: the stiff-20-step lesson is in the rules and the idle gate hint
        # (two-sided floor/ceiling) renders under the animation status table
        text = clip_lessons.render([], [], [])
        self.assertIn("ts 1795450772", text)
        self.assertIn("83.2", text)
        self.assertIn("arm_R >= 16.0", text)
        self.assertIn("max_step <= 50.0", text)
        self.assertIn("jerk_ratio <= 1.52", text)
        self.assertIn("idle-stiffness.md", text)

    def test_unjudged_take_renders_dash(self) -> None:
        rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        text = clip_lessons.render(rows)
        self.assertIn("— (unjudged)", text)

    def test_check_stale_fails_and_fresh_passes(self) -> None:
        self._log_rows({"ts": 9, "root": "clips", "path": OG, "verdict": "keep", "note": ""})
        rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        # main() renders with the guide section from the real register + this log
        text = clip_lessons.render(rows, clip_lessons.guide_rows(self.log))
        self.doc.write_text(text, encoding="utf-8")
        argv = [
            "--clips-root",
            str(self.clips.parent),
            "--log",
            str(self.log),
            "--doc",
            str(self.doc),
        ]
        self.assertEqual(clip_lessons.main([*argv, "--check"]), 0)
        self.doc.write_text("# old\n", encoding="utf-8")
        self.assertEqual(clip_lessons.main([*argv, "--check"]), 1)

    def test_check_skips_without_records(self) -> None:
        empty = Path(self._tmp.name) / "empty"
        empty.mkdir()
        rc = clip_lessons.main(
            ["--clips-root", str(empty), "--log", str(self.log), "--doc", str(self.doc), "--check"]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(self.doc.exists())

    def test_write_mode_creates_doc(self) -> None:
        self._log_rows({"ts": 9, "root": "clips", "path": OG, "verdict": "maybe", "note": "ok"})
        rc = clip_lessons.main(
            ["--clips-root", str(self.clips.parent), "--log", str(self.log), "--doc", str(self.doc)]
        )
        self.assertEqual(rc, 0)
        self.assertIn("## Takes and owner verdicts", self.doc.read_text(encoding="utf-8"))

    def test_render_includes_guide_section(self) -> None:
        guides = [
            {
                "id": "cmu-02_07",
                "kind": "strike",
                "window": [1686, 2045],
                "preview": "motions/cmu-02_07-strike/composite.png",
                "status": "pending",
            }
        ]
        rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        text = clip_lessons.render(rows, guides)
        self.assertIn("## Guide previews (motion-source register + verdict log)", text)
        row = (
            "| `cmu-02_07` | strike | 1686-2045 | "
            "`motions/cmu-02_07-strike/composite.png` | pending |"
        )
        self.assertIn(row, text)
        self.assertIn("strip_skeleton.png", text)

    def test_render_guide_column_and_guide_vs_take(self) -> None:
        fun = _record(
            route="fun_control",
            motion_source="cmu-02_07",
            guide={
                "id": "cmu-02_07-strike-easein",
                "source_file": "temp/mocap/cmu/02_07.bvh",
                "window": [1686, 2045],
                "sha256": SHA,
            },
            owner_waives_keep={"date": "2026-11-22"},
        )
        take_record.write_record(
            self.clips / "measured-cut_blade-ready_fun_seed7_fast.take.json", fun
        )
        self._log_rows(
            {
                "ts": 9,
                "root": "clips",
                "path": "measured-cut/measured-cut_blade-ready_fun_seed7_fast.ogv",
                "verdict": "reject",
                "note": "awkward",
            }
        )
        rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        guides = [
            {
                "id": "cmu-02_07",
                "kind": "strike",
                "window": [1686, 2045],
                "preview": "motions/cmu-02_07-strike/composite.png",
                "status": "pending",
            }
        ]
        text = clip_lessons.render(rows, guides)
        self.assertIn("cmu-02_07-strike-easein (waived) | reject | awkward", text)
        self.assertIn("## Guide vs take", text)
        self.assertIn("measured-cut_blade-ready_fun_seed7_fast`: reject awkward", text)

    def test_clips_without_take_record_are_listed_not_dropped(self) -> None:
        rows = [
            {
                "ts": 1,
                "root": "clips",
                "path": "roster-strike-montage.ogv",
                "verdict": "keep",
                "note": "much better",
            },
            {
                "ts": 2,
                "root": "clips",
                "path": "measured-cut/measured-cut_attack-warp_idle-alert_seed7.ogv",
                "verdict": "maybe",
                "note": "hand moves less than the effects",
            },
            {
                "ts": 3,
                "root": "clips",
                "path": "measured-cut/measured-cut_blade-ready_seed7_fast.ogv",
                "verdict": "reject",
                "note": "x",
            },
            {
                "ts": 4,
                "root": "ui",
                "path": "icons/contact_sheet.png",
                "verdict": "keep",
                "note": "",
            },
        ]
        self.log.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        other = clip_lessons.collect_other_clips(self.clips.parent, self.log)
        self.assertEqual(
            [(o["path"], o["verdict"]) for o in other],
            [
                ("measured-cut/measured-cut_attack-warp_idle-alert_seed7.ogv", "maybe"),
                ("roster-strike-montage.ogv", "keep"),
            ],
        )
        take_rows = clip_lessons.collect_rows(self.clips.parent, self.log)
        text = clip_lessons.render(take_rows, None, None, other)
        self.assertIn("| `roster-strike-montage.ogv` | keep |", text)
        self.assertIn("attack-warp_idle-alert_seed7.ogv` | maybe |", text)
        self.assertIn("The strike idle roster (plain Wan i2v idle takes", text)
        self.assertIn("_None: every judged clip", clip_lessons.render(take_rows, None, None, []))


if __name__ == "__main__":
    unittest.main()
