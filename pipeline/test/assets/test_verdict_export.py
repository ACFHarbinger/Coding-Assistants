"""verdict_export.py: fold the dashboard's latest owner verdict per clip into take records (T96)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMFY_TOOLS = REPO_ROOT / "game" / "tools" / "art" / "comfyui"
for _p in (REPO_ROOT, COMFY_TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from pipeline.src.assets.registry import verdict_export  # noqa: E402

import take_record  # noqa: E402

SHA = "b" * 64
OG = "measured-cut/measured-cut_blade-ready_seed7_fast.ogv"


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
    }
    record.update(overrides)
    return record


class VerdictExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.log = root / "media" / "verdicts.jsonl"
        self.log.parent.mkdir(parents=True)
        self.clips = root / "clips" / "measured-cut"
        self.clips.mkdir(parents=True)
        self.record_path = self.clips / "measured-cut_blade-ready_seed7_fast.take.json"
        take_record.write_record(self.record_path, _record())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _log_rows(self, *rows: dict) -> None:
        self.log.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_folds_latest_verdict_into_matching_record(self) -> None:
        self._log_rows(
            {"ts": 100, "root": "clips", "path": OG, "verdict": "reject", "note": "blade grows"},
            {"ts": 200, "root": "clips", "path": OG, "verdict": "keep", "note": "watched all"},
            {"ts": 150, "root": "concepts", "path": "cards/x.jpg", "verdict": "keep", "note": "no"},
        )
        changes = verdict_export.fold(self.log, self.clips.parent, write=True)
        self.assertEqual(len(changes), 1)
        record = take_record.load_record(self.record_path)
        self.assertEqual(record["owner_verdict"]["verdict"], "keep")  # newest by ts wins
        self.assertEqual(record["owner_verdict"]["ts"], 200)
        self.assertEqual(record["owner_verdict"]["source"], verdict_export.VERDICT_SOURCE)
        self.assertNotIn("tier", record)  # verdict never adds tier or lock state
        self.assertEqual(take_record.validate_record(record), [])

    def test_record_with_score_folds_and_score_is_ignored(self) -> None:
        self._log_rows(
            {"ts": 100, "root": "clips", "path": OG, "verdict": "maybe", "note": "a", "score": 1},
            {"ts": 200, "root": "clips", "path": OG, "verdict": "keep", "note": "b", "score": 4},
        )
        verdict_export.fold(self.log, self.clips.parent, write=True)
        record = take_record.load_record(self.record_path)
        self.assertEqual(record["owner_verdict"]["verdict"], "keep")
        self.assertNotIn("score", record["owner_verdict"])
        self.assertEqual(take_record.validate_record(record), [])

    def test_check_mode_reports_without_writing(self) -> None:
        self._log_rows(
            {
                "ts": 1,
                "root": "clips",
                "path": "measured-cut/measured-cut_blade-ready_seed7_fast.ogv",
                "verdict": "maybe",
                "note": "",
            }
        )
        changes = verdict_export.fold(self.log, self.clips.parent, write=False)
        self.assertEqual(len(changes), 1)
        record = json.loads(self.record_path.read_text(encoding="utf-8"))
        self.assertNotIn("owner_verdict", record)  # not written

    def test_no_verdict_no_change(self) -> None:
        self._log_rows(
            {
                "ts": 1,
                "root": "clips",
                "path": "measured-cut/other.ogv",
                "verdict": "keep",
                "note": "",
            }
        )
        self.assertEqual(verdict_export.fold(self.log, self.clips.parent, write=True), [])

    def test_missing_log_is_ok(self) -> None:
        missing = self.log.with_name("nope.jsonl")
        self.assertEqual(verdict_export.fold(missing, self.clips.parent, True), [])

    def test_bad_verdict_value_fails_validation(self) -> None:
        self._log_rows(
            {
                "ts": 1,
                "root": "clips",
                "path": "measured-cut/measured-cut_blade-ready_seed7_fast.ogv",
                "verdict": "super-keep",
                "note": "",
            }
        )
        changes = verdict_export.fold(self.log, self.clips.parent, write=True)
        self.assertTrue(any("INVALID" in c for c in changes))
        self.assertNotIn("owner_verdict", json.loads(self.record_path.read_text(encoding="utf-8")))

    def test_derive_reason_tags_keyword_rules(self) -> None:
        self.assertEqual(
            verdict_export.derive_reason_tags(
                "The movement makes no sense and the knife looks like its floating"
            ),
            ["aimless", "floating-prop"],
        )
        self.assertEqual(
            verdict_export.derive_reason_tags("the knife literally clips through the skin"),
            ["clipping"],
        )
        self.assertEqual(verdict_export.derive_reason_tags("worst, awkward grip"), ["awkward"])
        # T133: fast-branch Fun Control rejects tag as point-cloud / texture-noise
        self.assertEqual(
            verdict_export.derive_reason_tags(
                "point cloud all over the skin, terrible quality, moire noise"
            ),
            ["point-cloud", "texture-noise"],
        )
        # T139: full-body swing distortion (20-step Fun Control reject)
        self.assertEqual(
            verdict_export.derive_reason_tags("her face and body are all fucked up, distorted"),
            ["distortion"],
        )
        # T144: too-still idle verdicts
        self.assertEqual(
            verdict_export.derive_reason_tags("barely any movement at all"),
            ["too-still"],
        )
        # T173: stiff/unnatural arm movement tags as awkward (20-step idle reject)
        self.assertEqual(
            verdict_export.derive_reason_tags("Arm movement too stiff and unatural"),
            ["awkward"],
        )
        self.assertEqual(verdict_export.derive_reason_tags(""), [])
        self.assertEqual(verdict_export.derive_reason_tags("a lovely take"), [])

    def test_fold_adds_reason_tags_to_owner_verdict(self) -> None:
        self._log_rows(
            {
                "ts": 5,
                "root": "clips",
                "path": OG,
                "verdict": "reject",
                "note": "awkward and aimless, knife floating",
            }
        )
        verdict_export.fold(self.log, self.clips.parent, write=True)
        record = take_record.load_record(self.record_path)
        self.assertEqual(
            record["owner_verdict"]["reason_tags"], ["aimless", "awkward", "floating-prop"]
        )

    def test_group_by_reason(self) -> None:
        other = self.clips / "measured-cut_v2_seed7_fast.take.json"
        take_record.write_record(other, _record(beat="v2"))
        self._log_rows(
            {"ts": 5, "root": "clips", "path": OG, "verdict": "reject", "note": "aimless"},
            {
                "ts": 6,
                "root": "clips",
                "path": "measured-cut/measured-cut_v2_seed7_fast.ogv",
                "verdict": "reject",
                "note": "clips through her hand",
            },
        )
        verdict_export.fold(self.log, self.clips.parent, write=True)
        groups, untagged = verdict_export.group_by_reason(self.clips.parent)
        self.assertEqual(len(groups["aimless"]), 1)
        self.assertEqual(len(groups["clipping"]), 1)
        self.assertEqual(untagged, [])

    def test_guide_verdict_spans_composite_and_strip(self) -> None:
        preview = "motions/cmu-02_07-strike/composite.png"
        strip = "motions/cmu-02_07-strike/strip_skeleton.png"
        # reject on the composite, later keep on the strip -> keep wins (T123)
        self._log_rows(
            {"ts": 1, "root": "clips", "path": preview, "verdict": "reject", "note": ""},
            {"ts": 2, "root": "clips", "path": strip, "verdict": "keep", "note": "strip reads"},
        )
        row = verdict_export.guide_verdict(preview, self.log)
        assert row is not None
        self.assertEqual(row["verdict"], "keep")
        # a later reject on the composite overrides the earlier keep on the strip
        self._log_rows(
            {"ts": 1, "root": "clips", "path": strip, "verdict": "keep", "note": ""},
            {
                "ts": 3,
                "root": "clips",
                "path": preview,
                "verdict": "reject",
                "note": "changed mind",
            },
        )
        row = verdict_export.guide_verdict(preview, self.log)
        assert row is not None
        self.assertEqual(row["verdict"], "reject")
        # no verdicts at all -> None
        self._log_rows({"ts": 1, "root": "concepts", "path": "cards/x.jpg", "verdict": "keep"})
        self.assertIsNone(verdict_export.guide_verdict(preview, self.log))


if __name__ == "__main__":
    unittest.main()
