"""rig_record.py: the rig part-set register and rig-clip records (T139)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (TOOLS, REPO_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from pipeline.src.assets.registry import verdict_export  # noqa: E402

import rig_record  # noqa: E402


def _sha(data: bytes) -> str:
    return rig_record.hashlib.sha256(data).hexdigest()


PARTS_JSON = json.dumps(
    {
        "format": "rp-rig-parts@1",
        "rest_diff": {"mean_abs": 0.0, "max_abs": 0, "threshold": 1.5},
    }
)


class RigRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        self.rigs = self.repo / "temp" / "renders" / "rigs"
        # in-repo inputs: locked still, parts.json, keyframe file
        (self.repo / "game/art/concepts/cards").mkdir(parents=True)
        (self.repo / "game/art/concepts/cards/measured_cut-rig").mkdir(parents=True)
        (self.repo / "game/tools/art/rigs").mkdir(parents=True)
        self.still = self.repo / "game/art/concepts/cards/measured_cut-locked.jpg"
        self.still.write_bytes(b"JPEGDATA")
        self.parts = self.repo / "game/art/concepts/cards/measured_cut-rig/parts.json"
        self.parts.write_text(PARTS_JSON, encoding="utf-8")
        self.keys = self.repo / "game/tools/art/rigs/attack-01.keys.json"
        self.keys.write_text(
            json.dumps(
                {"format": "rp-rig-keys@1", "frames": 96, "fps": 24, "width": 864, "height": 1152}
            ),
            encoding="utf-8",
        )
        self.register = self.repo / "rigs-register.jsonl"
        self._write_register(self._row())
        # rendered clip dir
        self.out = self.rigs / "attack-01"
        (self.out / "frames").mkdir(parents=True)
        (self.out / "frames/frame_0000.png").write_bytes(b"PNG0")
        (self.out / "strip.png").write_bytes(b"STRIP")
        (self.out / "attack-01.ogv").write_bytes(b"OGV")
        self.record = rig_record.build_record(
            self.out,
            self.keys,
            self._row(),
            "rig_preview.py",
            "T138",
            "measured-cut",
            "attack",
            repo_root=self.repo,
        )
        rig_record.write_record(self.out / "attack-01.rig.json", self.record)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _row(self, **overrides: object) -> dict:
        row: dict = {
            "id": "measured-cut-rig",
            "parts_path": "game/art/concepts/cards/measured_cut-rig/parts.json",
            "source_still": "game/art/concepts/cards/measured_cut-locked.jpg",
            "source_still_sha256": _sha(b"JPEGDATA"),
            "status": "approved",
            "sha256": _sha(PARTS_JSON.encode()),
        }
        row.update(overrides)
        return row

    def _write_register(self, *rows: dict) -> None:
        self.register.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_build_record_hashes_everything(self) -> None:
        rec = self.record
        self.assertEqual(rec["format"], "rp-rig-clip-record@1")
        self.assertEqual(rec["route"], "rig_2d")
        self.assertEqual(rec["parts"]["sha256"], _sha(PARTS_JSON.encode()))
        self.assertEqual(rec["source_still"]["sha256"], _sha(b"JPEGDATA"))
        self.assertEqual(rec["keys_sha256"], _sha(self.keys.read_bytes()))
        self.assertEqual(rec["outputs"]["ogv_sha256"], _sha(b"OGV"))
        self.assertEqual(rec["outputs"]["strip_sha256"], _sha(b"STRIP"))
        self.assertEqual(rec["tool"], {"name": "rig_preview.py", "version": "T138"})
        self.assertEqual(rec["rest_diff"], {"mean_abs": 0.0, "max_abs": 0, "threshold": 1.5})
        self.assertEqual(
            (rec["width"], rec["height"], rec["frames"], rec["fps"]), (864, 1152, 96, 24)
        )
        self.assertEqual(rig_record.validate_record(rec), [])

    def test_write_record_refuses_overwrite(self) -> None:
        with self.assertRaises(ValueError):
            rig_record.write_record(self.out / "attack-01.rig.json", self.record)

    def test_check_rigs_passes_on_valid_fixture(self) -> None:
        problems, count = rig_record.check_rigs(
            self.rigs, register_path=self.register, repo_root=self.repo
        )
        self.assertEqual(problems, [])
        self.assertEqual(count, 1)

    def test_check_rigs_flags_bad_ogv_sha(self) -> None:
        (self.out / "attack-01.ogv").write_bytes(b"OGV2")
        problems, _ = rig_record.check_rigs(
            self.rigs, register_path=self.register, repo_root=self.repo
        )
        self.assertTrue(any("ogv_sha256" in p for p in problems), problems)

    def test_check_rigs_flags_unknown_parts_and_still_mismatch(self) -> None:
        rec = dict(self.record)
        rec["parts"] = dict(rec["parts"], id="other-rig")
        problems = rig_record.record_problems(
            rec,
            self.out / "attack-01.rig.json",
            self.rigs,
            rig_record.load_parts_register(self.register),
            self.repo,
        )
        self.assertTrue(any("not in rig-parts.jsonl" in p for p in problems), problems)
        rec2 = dict(self.record)
        rec2["source_still"] = dict(rec2["source_still"], sha256="f" * 64)
        problems = rig_record.record_problems(
            rec2,
            self.out / "attack-01.rig.json",
            self.rigs,
            rig_record.load_parts_register(self.register),
            self.repo,
        )
        self.assertTrue(any("source_still.sha256" in p for p in problems), problems)

    def test_check_rigs_flags_missing_keys_file(self) -> None:
        self.keys.unlink()
        problems, _ = rig_record.check_rigs(
            self.rigs, register_path=self.register, repo_root=self.repo
        )
        self.assertTrue(any("keys_file" in p and "not found" in p for p in problems), problems)

    def test_register_pending_row_may_be_missing_but_approved_may_not(self) -> None:
        rows = [self._row(status="pending", sha256=None)]
        self.assertEqual(rig_record.validate_parts_register(rows, self.repo), [])
        self.parts.unlink()
        problems = rig_record.validate_parts_register(rows, self.repo)
        self.assertEqual(problems, [])  # pending: file may not have landed yet
        problems = rig_record.validate_parts_register([self._row()], self.repo)
        self.assertTrue(any("not found" in p for p in problems), problems)

    def test_register_source_still_sha_verified(self) -> None:
        problems = rig_record.validate_parts_register(
            [self._row(source_still_sha256="f" * 64)], self.repo
        )
        self.assertTrue(any("source_still_sha256" in p for p in problems), problems)

    def test_real_repo_register_and_empty_rigs_pass(self) -> None:
        # the committed register validates (measured-cut-rig is pending; the locked
        # still's sha256 is verified); with no rendered rig clips there is nothing else
        problems, count = rig_record.check_rigs(rig_record.RIGS_ROOT)
        self.assertEqual(problems, [])
        self.assertEqual(count, 0)
        rows = rig_record.load_parts_register()
        self.assertEqual([r["id"] for r in rows], ["measured-cut-rig"])
        self.assertEqual(rows[0]["status"], "pending")

    def test_rest_diff_gate_refuses_missing_or_over_threshold(self) -> None:
        # T144: a record without rest_diff, or over threshold, is refused
        rec = dict(self.record)
        rec.pop("rest_diff")
        problems = rig_record.record_problems(
            rec,
            self.out / "attack-01.rig.json",
            self.rigs,
            rig_record.load_parts_register(self.register),
            self.repo,
        )
        self.assertTrue(any("rest_diff missing" in p for p in problems), problems)
        rec2 = dict(self.record)
        rec2["rest_diff"] = {"mean_abs": 6.96, "max_abs": 255, "threshold": 1.5}
        problems = rig_record.record_problems(
            rec2,
            self.out / "attack-01.rig.json",
            self.rigs,
            rig_record.load_parts_register(self.register),
            self.repo,
        )
        self.assertTrue(any("over threshold" in p for p in problems), problems)
        # build_record refuses parts.json without rest_diff
        self.parts.write_text('{"format": "rp-rig-parts@1"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            rig_record.build_record(
                self.out,
                self.keys,
                self._row(),
                "rig_preview.py",
                "T138",
                "measured-cut",
                "attack",
                repo_root=self.repo,
            )
        # and over threshold
        self.parts.write_text(
            json.dumps(
                {
                    "format": "rp-rig-parts@1",
                    "rest_diff": {"mean_abs": 6.96, "max_abs": 255, "threshold": 1.5},
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            rig_record.build_record(
                self.out,
                self.keys,
                self._row(),
                "rig_preview.py",
                "T138",
                "measured-cut",
                "attack",
                repo_root=self.repo,
            )

    def test_register_flags_parts_over_threshold(self) -> None:
        self.parts.write_text(
            json.dumps(
                {
                    "format": "rp-rig-parts@1",
                    "rest_diff": {"mean_abs": 6.96, "max_abs": 255, "threshold": 1.5},
                }
            ),
            encoding="utf-8",
        )
        problems = rig_record.validate_parts_register(
            [self._row(sha256=_sha(self.parts.read_bytes()))], self.repo
        )
        self.assertTrue(any("rest_diff" in p and "over" in p for p in problems), problems)

    def test_clip_report_lists_rest_diff_and_verdict(self) -> None:
        # T144: --check lists rig clips by rest diff + owner verdict, and
        # rendered-but-unregistered dirs
        log = self.root / "media" / "verdicts.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text(
            json.dumps(
                {
                    "ts": 9,
                    "root": "rigs",
                    "path": "attack-01/attack-01.ogv",
                    "verdict": "keep",
                    "note": "",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        other = self.rigs / "idle-01"
        other.mkdir()
        (other / "idle-01.ogv").write_bytes(b"OGV")
        lines = rig_record.clip_report(self.rigs, log=log)
        self.assertIn("  attack-01: rest_diff mean_abs 0.0 / threshold 1.5, verdict keep", lines)
        self.assertTrue(any("UNREGISTERED" in line and "idle-01" in line for line in lines), lines)

    def test_verdict_export_folds_rig_clips(self) -> None:
        # T139: dashboard rows with root "rigs" fold into the .rig.json owner_verdict
        log = self.root / "media" / "verdicts.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text(
            json.dumps(
                {
                    "ts": 7,
                    "root": "rigs",
                    "path": "attack-01/attack-01.ogv",
                    "verdict": "reject",
                    "note": "the body is distorted and warped",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        changes = verdict_export.fold_rigs(log, self.rigs, write=True)
        self.assertTrue(any("owner_verdict=reject" in c for c in changes), changes)
        rec = rig_record.load_record(self.out / "attack-01.rig.json")
        self.assertEqual(rec["owner_verdict"]["verdict"], "reject")
        self.assertEqual(rec["owner_verdict"]["reason_tags"], ["distortion"])
        # a clips-root row must NOT fold into a rig record
        log.write_text(
            json.dumps(
                {
                    "ts": 8,
                    "root": "clips",
                    "path": "attack-01/attack-01.ogv",
                    "verdict": "keep",
                    "note": "",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        self.assertEqual(verdict_export.fold_rigs(log, self.rigs, write=False), [])


if __name__ == "__main__":
    unittest.main()
