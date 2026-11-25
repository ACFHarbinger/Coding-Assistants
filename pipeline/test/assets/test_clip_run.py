"""clip_run.py: slot patching, naming, the GPU lock, and the owner-go gate. No ComfyUI."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.videos import clip_run, take_record  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR

STILL_REL = "art/concepts/cards/measured_cut-locked.jpg"


def _sheet(**overrides: object) -> dict:
    data: dict = {
        "format": "rp-clip-sheet@1",
        "id": "demo-clip",
        "source": {"still": "art/concepts/x.jpg"},
        "route": "local_i2v",
        "seeds": [7],
        "beats": [{"id": "glance", "fps": 16, "duration_s": 4}],
    }
    data.update(overrides)
    return data


def _layout(root: Path) -> tuple[Path, Path, Path]:
    game = root / "game"
    still = game / "art" / "concepts" / "x.jpg"
    still.parent.mkdir(parents=True)
    _solid(still)
    sheets = root / "clips"
    sheets.mkdir()
    (sheets / "demo-clip.json").write_text(json.dumps(_sheet()), encoding="utf-8")
    prompts = root / "prompts"
    prompts.mkdir()
    (prompts / "demo-clip.json").write_text(
        json.dumps({"motion": "The camera stays still."}), encoding="utf-8"
    )
    return sheets, prompts, game


def _solid(path: Path) -> None:
    from PIL import Image

    Image.new("RGB", (30, 40), (20, 20, 20)).save(path)


def _graph() -> dict:
    return {
        "97": {"class_type": "LoadImage", "inputs": {"image": ""}},
        "129:93": {"class_type": "CLIPTextEncode", "inputs": {"text": ""}},
        "129:98": {"class_type": "WanImageToVideo", "inputs": {"width": 1, "height": 1}},
        "129:161": {"class_type": "PrimitiveFloat", "inputs": {"value": 0}},
        "129:162": {"class_type": "PrimitiveFloat", "inputs": {"value": 0}},
        "129:86": {"class_type": "KSamplerAdvanced", "inputs": {"noise_seed": 0}},
        "108": {"class_type": "SaveVideo", "inputs": {"filename_prefix": ""}},
        "129:131": {"class_type": "PrimitiveBoolean", "inputs": {"value": False}},
    }


class PlanTests(unittest.TestCase):
    def test_length_is_floor_of_duration_times_fps_plus_one(self):
        self.assertEqual(clip_run.length_frames(4, 16), 65)

    def test_frame_size_matches_the_measured_cut_fast_takes(self):
        still = REPO_ROOT / "game" / STILL_REL
        self.assertEqual(clip_run.frame_size(still), (480, 640))

    def test_dry_run_prints_slots_and_does_not_lock(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            lock = root / ".gpu.lock"
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                None,
                "fast",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
            )
            text = clip_run.format_plan(planned)
            self.assertIn("seed=7", text)
            self.assertIn("branch=fast", text)
            self.assertIn("length=floor(4*16+1)=65", text)
            self.assertIn("turbo=on", text)
            self.assertIn("demo-clip_glance_seed7_fast.mp4", text)
            self.assertIn("no GPU lock", text)
            self.assertFalse(lock.exists())

    def test_refuses_without_dry_run_or_owner_go(self):
        code = clip_run.main(["--sheet", "demo-clip"])
        self.assertEqual(code, 2)

    def test_apply_slots_sets_seed_prompt_and_turbo(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            planned = clip_run.plan_take(
                "demo-clip",
                "glance",
                23,
                "20step",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                width=480,
                height=640,
            )
        patched = clip_run.apply_slots(_graph(), planned, "uploaded.jpg")
        self.assertEqual(patched["97"]["inputs"]["image"], "uploaded.jpg")
        self.assertEqual(patched["129:93"]["inputs"]["text"], "The camera stays still.")
        self.assertEqual(patched["129:98"]["inputs"]["width"], 480)
        self.assertEqual(patched["129:98"]["inputs"]["height"], 640)
        self.assertEqual(patched["129:86"]["inputs"]["noise_seed"], 23)
        self.assertEqual(patched["129:131"]["inputs"]["value"], False)
        self.assertEqual(patched["108"]["inputs"]["filename_prefix"], planned.prefix)
        self.assertIn("seed23_20step", planned.prefix)

    def test_measured_cut_dry_run_uses_the_fast_take_size(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = clip_run.main(["--sheet", "measured-cut", "--dry-run"])
        self.assertEqual(code, 0, stderr.getvalue())
        text = stdout.getvalue()
        self.assertIn("size 480x640", text)
        self.assertIn("turbo=on", text)
        self.assertIn("no GPU lock", text)
        self.assertIn("measured-cut_blade-ready_seed7_fast", text)

    def test_ogv_command_is_the_take_1_theora_encode(self):
        argv = clip_run.ogv_argv(Path("in.mp4"), Path("out.ogv"))
        self.assertEqual(argv[argv.index("-c:v") + 1], "libtheora")
        self.assertIn("-an", argv)
        self.assertEqual(argv[argv.index("-q:v") + 1], "8")

    def test_vendored_graph_has_the_runner_slots(self):
        graph = clip_run.load_workflow()
        self.assertEqual(graph["129:131"]["class_type"], "PrimitiveBoolean")
        self.assertEqual(graph["129:131"]["_meta"]["title"], "Enable 4steps LoRA?")
        self.assertEqual(graph["97"]["class_type"], "LoadImage")
        self.assertEqual(graph["108"]["class_type"], "SaveVideo")
        self.assertEqual(graph["129:163"]["inputs"]["expression"], "floor (a * b + 1)")


class LockTests(unittest.TestCase):
    def test_a_live_pid_blocks_and_a_dead_pid_is_replaced(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                7,
                "fast",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                width=16,
                height=16,
            )
            lock = root / ".gpu.lock"
            lock.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
            with self.assertRaises(clip_run.LockHeld), clip_run.gpu_lock(lock, planned):
                pass
            dead_pid = 4_000_000
            while clip_run.pid_alive(dead_pid):
                dead_pid += 1
            lock.write_text(json.dumps({"pid": dead_pid}), encoding="utf-8")
            with clip_run.gpu_lock(lock, planned):
                self.assertEqual(json.loads(lock.read_text())["pid"], os.getpid())
            self.assertFalse(lock.exists())

    def test_owner_go_run_is_patched_and_releases_the_lock(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            workflow = root / "workflow.json"
            workflow.write_text(json.dumps(_graph()), encoding="utf-8")
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                7,
                "fast",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                workflow_path=workflow,
                out_root=root / "out",
                width=16,
                height=16,
            )
            lock = root / ".gpu.lock"

            def fake_run(_url, _graph, _still, dest):
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(b"mp4")
                return "prompt-1"

            def fake_convert(_mp4, ogv, **_extra):
                ogv.write_bytes(b"ogv")
                return ["ffmpeg", "-c:v", "libtheora", "-q:v", "8", "-an"]

            with (
                mock.patch.object(clip_run, "run_on_comfy", side_effect=fake_run),
                mock.patch.object(clip_run, "convert_mp4_to_ogv", side_effect=fake_convert),
                mock.patch.object(
                    clip_run, "score_take_metrics", return_value={"status": "scored"}
                ),
            ):
                record_path = clip_run.execute(
                    planned, _graph(), base_url="http://127.0.0.1:9", lock_path=lock
                )
            self.assertFalse(lock.exists())
            record = json.loads(record_path.read_text(encoding="utf-8"))
            self.assertEqual(record["comfy_prompt_id"], "prompt-1")
            self.assertEqual(record["branch"], "fast")
            self.assertEqual(record["metrics"]["status"], "scored")
            self.assertIn("libtheora", record["ffmpeg"])
            self.assertTrue((planned.out_dir / "demo-clip_glance_seed7_fast.mp4").is_file())


def _sweep_file(root: Path) -> Path:
    path = root / "sweep.json"
    path.write_text(
        json.dumps(
            {
                "format": "rp-clip-sweep@1",
                "id": "demo",
                "cells": [
                    {
                        "sheet": "demo-clip",
                        "prompts": ["demo-clip", "demo-clip-tight"],
                        "seeds": [7, 23],
                        "branch": ["fast", "20step"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def _estimates(root: Path) -> Path:
    path = root / "estimates.json"
    path.write_text(json.dumps({"fast": [2, 3], "20step": [10, 15]}), encoding="utf-8")
    return path


class SweepTests(unittest.TestCase):
    def test_expansion_names_every_prompt_seed_and_branch(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            (prompts / "demo-clip-tight.json").write_text(
                json.dumps({"motion": "The camera stays still."}), encoding="utf-8"
            )
            plan = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
        stems = [item.plan.stem for item in plan.items]
        self.assertEqual(len(stems), 8)
        self.assertEqual(len(set(stems)), 8)
        self.assertIn("demo-clip_glance_seed7_fast", stems)
        self.assertIn("demo-clip_glance_tight_seed23_20step", stems)
        self.assertNotIn("demo-clip_glance_demo-clip_seed7_fast", stems)
        self.assertTrue(all(item.status == "pending" for item in plan.items))

    def test_resume_skips_a_record_and_blocks_media_without_one(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            (prompts / "demo-clip-tight.json").write_text(
                json.dumps({"motion": "The camera stays still."}), encoding="utf-8"
            )
            first = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            done = next(item for item in first.items if item.plan.stem.endswith("seed7_fast"))
            done.plan.out_dir.mkdir(parents=True)
            clip_run.take_record_path(done.plan).write_text("{}", encoding="utf-8")
            blocked = next(
                item
                for item in first.items
                if item.plan.stem == "demo-clip_glance_tight_seed7_20step"
            )
            (blocked.plan.out_dir / f"{blocked.plan.stem}.mp4").write_bytes(b"mp4")
            plan = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            by_stem = {item.plan.stem: item.status for item in plan.items}
            self.assertEqual(by_stem["demo-clip_glance_seed7_fast"], "skip")
            self.assertEqual(by_stem["demo-clip_glance_tight_seed7_20step"], "blocked")
            self.assertEqual(sum(item.status == "pending" for item in plan.items), 6)
            low, high = clip_run.estimate_span(plan)
            self.assertEqual((low, high), (3 * 2 + 3 * 10, 3 * 3 + 3 * 15))
            text = clip_run.format_sweep(plan)
            self.assertIn("6 pending", text)
            self.assertIn("36-54 min", text)
            self.assertIn("planning range, not a measurement", text)
            self.assertIn("no GPU lock", text)

    def test_config_file_holds_the_3090_ti_planning_range(self):
        estimates, note = clip_run.load_estimates({}, clip_run.ESTIMATES_PATH)
        self.assertEqual(estimates["fast"], (2, 3))
        self.assertEqual(estimates["20step"], (10, 15))
        self.assertIn("sweeps/estimates.json", note)

    def test_owner_go_sweep_skips_records_and_writes_the_summary(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            (prompts / "demo-clip-tight.json").write_text(
                json.dumps({"motion": "The camera stays still."}), encoding="utf-8"
            )
            out = root / "out"
            plan = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=out,
                estimates_path=_estimates(root),
            )
            skip = plan.items[0]
            clip_run.take_record_path(skip.plan).parent.mkdir(parents=True)
            clip_run.take_record_path(skip.plan).write_text(
                json.dumps({"metrics": {"flicker_median": 0.5}}), encoding="utf-8"
            )
            plan = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=out,
                estimates_path=_estimates(root),
            )
            calls: list[str] = []

            def fake_execute(
                planned, _graph, *, base_url, lock_path, already_locked=False, **_extra
            ):
                self.assertTrue(already_locked)
                self.assertEqual(base_url, "http://127.0.0.1:9")
                self.assertTrue(lock_path.is_file())
                calls.append(planned.stem)
                dest = clip_run.take_record_path(planned)
                dest.write_text(
                    json.dumps({"metrics": {"flicker_median": 1.25, "motion_median": 0.9}}),
                    encoding="utf-8",
                )
                return dest

            lock = root / ".gpu.lock"
            with mock.patch.object(clip_run, "execute", side_effect=fake_execute):
                summary = clip_run.execute_sweep(
                    plan, {}, base_url="http://127.0.0.1:9", lock_path=lock, out_root=out
                )
            self.assertNotIn(skip.plan.stem, calls)
            self.assertEqual(len(calls), 7)
            self.assertFalse(lock.exists())
            table = summary.read_text(encoding="utf-8")
            self.assertIn("| motion |", table)
            self.assertIn("| 1.25 |", table)
            self.assertIn("| 0.90 |", table)
            self.assertIn(f"| {skip.plan.stem} | skip |", table)

    def test_sweep_dry_run_prints_and_refuses_without_owner_go(self):
        sweep = TOOLS / "clips" / "sweeps" / "measured-cut-variants.json"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            refused = clip_run.main(["--sweep", str(sweep)])
        self.assertEqual(refused, 2)
        self.assertIn("refused", err.getvalue())
        existed = clip_run.LOCK_PATH.exists()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = clip_run.main(["--sweep", str(sweep), "--dry-run"])
        self.assertEqual(code, 0)
        text = buf.getvalue()
        self.assertIn("measured-cut_blade-ready_prop-lock_seed7_fast", text)
        self.assertIn("measured-cut_blade-ready_tight_seed7_20step", text)
        self.assertIn("24-36 min", text)
        self.assertIn("no GPU lock", text)
        self.assertEqual(clip_run.LOCK_PATH.exists(), existed)


def _flf_layout(root: Path) -> tuple[Path, Path, Path]:
    sheets, prompts, game = _layout(root)
    _solid(game / "art" / "concepts" / "end.png")
    sheet = _sheet(
        route="first_last_frame",
        source={"still": "art/concepts/x.jpg", "end_still": "art/concepts/end.png"},
    )
    (sheets / "demo-clip.json").write_text(json.dumps(sheet), encoding="utf-8")
    return sheets, prompts, game


class FirstLastFrameTests(unittest.TestCase):
    def test_missing_end_still_is_refused(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            sheet = _sheet(
                route="first_last_frame",
                source={"still": "art/concepts/x.jpg", "end_still": "art/concepts/missing.png"},
            )
            (sheets / "demo-clip.json").write_text(json.dumps(sheet), encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                clip_run.plan_take(
                    "demo-clip",
                    None,
                    7,
                    "fast",
                    sheets_dir=sheets,
                    prompts_dir=prompts,
                    game_dir=game,
                )
        self.assertIn("end_still", str(caught.exception))

    def test_fast_branch_patches_start_end_and_drops_the_other_save(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _flf_layout(root)
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                7,
                "fast",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                width=480,
                height=640,
            )
            self.assertEqual(planned.route, "first_last_frame")
            self.assertEqual(planned.stem, "demo-clip_glance_flf_seed7_fast")
            self.assertTrue(str(planned.end_still).endswith("art/concepts/end.png"))
            graph = clip_run.load_workflow(clip_run.FLF_WORKFLOW_PATH)
            self.assertEqual(graph["67"]["inputs"]["start_image"], ["62", 0])
            self.assertEqual(graph["67"]["inputs"]["end_image"], ["68", 0])
            patched = clip_run.apply_slots(graph, planned, "start.png", "end.png")
            self.assertNotIn("83", patched)
            self.assertEqual(patched["62"]["inputs"]["image"], "start.png")
            self.assertEqual(patched["68"]["inputs"]["image"], "end.png")
            self.assertEqual(patched["6"]["inputs"]["text"], "The camera stays still.")
            self.assertEqual(patched["67"]["inputs"]["width"], 480)
            self.assertEqual(patched["67"]["inputs"]["height"], 640)
            self.assertEqual(patched["67"]["inputs"]["length"], 65)
            self.assertEqual(patched["57"]["inputs"]["noise_seed"], 7)
            self.assertEqual(patched["57"]["inputs"]["steps"], 4)
            self.assertIn("flf_seed7_fast", patched["61"]["inputs"]["filename_prefix"])
            text = clip_run.format_plan(planned)
            self.assertIn("route=first_last_frame", text)
            self.assertIn("end still", text)
            self.assertIn("no GPU lock", text)
            mp4 = root / "t.mp4"
            ogv = root / "t.ogv"
            mp4.write_bytes(b"mp4")
            ogv.write_bytes(b"ogv")
            record = clip_run.take_record(
                planned,
                patched,
                prompt_id="pid",
                mp4=mp4,
                ogv=ogv,
                ffmpeg=["ffmpeg"],
                metrics={"status": "scored"},
                gpu_wall_s=1.23456,
                owner_waives_keep=True,
                waiver_date="2026-11-22",
                loop_crossfade=10,
            )
            self.assertEqual(take_record.validate_record(record), [])
            self.assertEqual(record["gpu_wall_s"], 1.235)
            self.assertEqual(record["owner_waives_keep"]["date"], "2026-11-22")
            self.assertIn("--owner-waives-keep", record["owner_waives_keep"]["note"])
            self.assertEqual(record["loop_crossfade"], 10)
            self.assertEqual(record["route"], "first_last_frame")
            self.assertTrue(record["end_still"].endswith("art/concepts/end.png"))
            self.assertEqual(len(record["end_still_sha256"]), 64)

    def test_standard_branch_uses_the_twenty_step_nodes(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _flf_layout(root)
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                23,
                "20step",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                width=480,
                height=640,
            )
        patched = clip_run.apply_slots(
            clip_run.load_workflow(clip_run.FLF_WORKFLOW_PATH), planned, "start.png", "end.png"
        )
        self.assertNotIn("61", patched)
        self.assertEqual(patched["80"]["inputs"]["image"], "start.png")
        self.assertEqual(patched["89"]["inputs"]["image"], "end.png")
        self.assertEqual(patched["84"]["inputs"]["noise_seed"], 23)
        self.assertEqual(patched["84"]["inputs"]["steps"], 20)
        self.assertEqual(planned.stem, "demo-clip_glance_flf_seed23_20step")

    def test_sweep_route_flf_names_the_take_and_refuses_without_an_end_still(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _flf_layout(root)
            sweep = root / "sweep.json"
            sweep.write_text(
                json.dumps(
                    {
                        "format": "rp-clip-sweep@1",
                        "id": "flf-demo",
                        "cells": [
                            {
                                "sheet": "demo-clip",
                                "prompts": ["demo-clip"],
                                "seeds": [7],
                                "branch": ["fast"],
                                "route": "flf",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            plan = clip_run.expand_sweep(
                sweep,
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            self.assertEqual(plan.items[0].plan.route, "first_last_frame")
            self.assertIn("_flf_", plan.items[0].plan.stem)
            bare = _layout(root / "bare")
            bare_sweep = root / "bare.json"
            bare_sweep.write_text(sweep.read_text(encoding="utf-8"), encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                clip_run.expand_sweep(
                    bare_sweep,
                    sheets_dir=bare[0],
                    prompts_dir=bare[1],
                    game_dir=bare[2],
                    out_root=root / "bare-out",
                    estimates_path=_estimates(root),
                )
        self.assertIn("end_still", str(caught.exception))

    def test_summary_includes_the_owner_verdict(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            sweep = root / "one.json"
            sweep.write_text(
                json.dumps(
                    {
                        "format": "rp-clip-sweep@1",
                        "id": "one",
                        "cells": [
                            {
                                "sheet": "demo-clip",
                                "prompts": ["demo-clip"],
                                "seeds": [7],
                                "branch": ["fast"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            plan = clip_run.expand_sweep(
                sweep,
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            stem = plan.items[0].plan.stem
            log = root / "verdicts.jsonl"
            log.write_text(
                json.dumps(
                    {
                        "root": "clips",
                        "path": f"demo-clip/{stem}.ogv",
                        "verdict": "reject",
                        "ts": 1,
                        "note": "aimless",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            table = clip_run.write_summary(plan, root / "out", verdict_log=log).read_text(
                encoding="utf-8"
            )
        self.assertIn("| verdict |", table)
        self.assertIn(f"| {stem} | pending | reject |", table)


class LoopCloserTests(unittest.TestCase):
    def test_list_open_skips_takes_that_already_have_a_verdict(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            folder = root / "measured-cut"
            folder.mkdir()
            (folder / "measured-cut_blade-ready_seed7_fast.ogv").write_bytes(b"ogv")
            (folder / "measured-cut_blade-ready_seed23_fast.ogv").write_bytes(b"ogv")
            log = root / "verdicts.jsonl"
            log.write_text(
                json.dumps(
                    {
                        "root": "clips",
                        "path": "measured-cut/measured-cut_blade-ready_seed7_fast.ogv",
                        "verdict": "reject",
                        "ts": 1,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            open_takes = clip_run.list_open(root, log)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = clip_run.main(
                    ["--list-open", "--clips-root", str(root), "--verdict-log", str(log)]
                )
        self.assertEqual(open_takes, ["measured-cut/measured-cut_blade-ready_seed23_fast.ogv"])
        self.assertEqual(code, 0)
        self.assertIn("open measured-cut/measured-cut_blade-ready_seed23_fast.ogv", buf.getvalue())
        self.assertNotIn("seed7_fast", buf.getvalue())
        self.assertIn("1 open", buf.getvalue())

    def test_unjudged_groups_backlog_by_sheet(self):
        # T203: `clip_run --unjudged` prints the unjudged backlog grouped by sheet
        # dir so the owner can see what is still waiting on a verdict
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for sheet, stems in (
                ("strike", ["strike_a_seed7_fast", "strike_b_seed23_fast"]),
                ("block", ["block_a_seed7_fast"]),
                ("measured-cut", ["measured-cut_keeper_seed7_fast"]),
            ):
                folder = root / sheet
                folder.mkdir()
                for stem in stems:
                    (folder / f"{stem}.ogv").write_bytes(b"ogv")
            log = root / "verdicts.jsonl"
            log.write_text(
                json.dumps(
                    {
                        "root": "clips",
                        "path": "measured-cut/measured-cut_keeper_seed7_fast.ogv",
                        "verdict": "keep",
                        "ts": 1,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            groups = clip_run.group_open(root, log)
            self.assertEqual(
                groups,
                {
                    "block": ["block/block_a_seed7_fast.ogv"],
                    "strike": [
                        "strike/strike_a_seed7_fast.ogv",
                        "strike/strike_b_seed23_fast.ogv",
                    ],
                },
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = clip_run.main(
                    ["--unjudged", "--clips-root", str(root), "--verdict-log", str(log)]
                )
            out = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("unjudged: 3 take(s) in 2 group(s)", out)
        self.assertIn("  block/ (1)", out)
        self.assertIn("    block/block_a_seed7_fast.ogv", out)
        self.assertIn("  strike/ (2)", out)
        self.assertIn("    strike/strike_b_seed23_fast.ogv", out)
        self.assertNotIn("keeper", out)

    def test_unjudged_refuses_sheet_and_sweep(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = clip_run.main(
                    ["--unjudged", "--sheet", "measured-cut", "--clips-root", str(root)]
                )
        self.assertEqual(code, 2)
        self.assertIn("takes no --sheet/--sweep", buf.getvalue())

    def test_control_video_is_refused_until_a_workflow_is_vendored(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            video = root / "pose.mp4"
            video.write_bytes(b"mp4")
            sweep = root / "sweep.json"
            sweep.write_text(
                json.dumps(
                    {
                        "format": "rp-clip-sweep@1",
                        "id": "guided",
                        "cells": [
                            {
                                "sheet": "demo-clip",
                                "prompts": ["demo-clip"],
                                "seeds": [7],
                                "branch": ["fast"],
                                "control_video": str(video),
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            plan = clip_run.expand_sweep(
                sweep,
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            self.assertEqual(plan.items[0].plan.control_video, video)
            text = clip_run.format_sweep(plan)
            self.assertIn(str(video), text)
            self.assertIn("not fun_control", text)
            self.assertIn("no GPU lock", text)
            lock = root / ".gpu.lock"
            with self.assertRaises(ValueError) as caught:
                clip_run.execute_sweep(
                    plan, {}, base_url="http://127.0.0.1:9", lock_path=lock, out_root=root / "out"
                )
            self.assertIn("Not submitting", str(caught.exception))
            self.assertFalse(lock.exists())
            missing = root / "missing-fun-control.api.json"
            with mock.patch.object(clip_run, "CONTROL_WORKFLOW_PATH", missing):
                reason = clip_run.control_block([plan.items[0].plan])
            self.assertIn("no control workflow is vendored", reason or "")

            live = root / "live.json"
            live.write_text(
                json.dumps(
                    {
                        "format": "rp-clip-sweep@1",
                        "id": "guided-live",
                        "cells": [
                            {
                                "sheet": "measured-cut",
                                "prompts": ["measured-cut-slash"],
                                "seeds": [7],
                                "branch": ["fast"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            err = io.StringIO()
            with (
                contextlib.redirect_stderr(err),
                contextlib.redirect_stdout(io.StringIO()),
                mock.patch.object(clip_run, "execute_sweep") as runner,
            ):
                code = clip_run.main(
                    [
                        "--sweep",
                        str(live),
                        "--dry-run",
                        "--out-root",
                        str(root / "out"),
                        "--control-video",
                        str(video),
                    ]
                )
                go = clip_run.main(
                    [
                        "--sweep",
                        str(live),
                        "--owner-go",
                        "--out-root",
                        str(root / "out"),
                        "--control-video",
                        str(video),
                    ]
                )
            self.assertEqual(code, 2)
            self.assertEqual(go, 2)
            self.assertIn("Not submitting", err.getvalue())
            runner.assert_not_called()
            self.assertFalse(lock.exists())

    def test_sweep_writes_a_compare_sheet_and_files_one_task(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            for name in ("demo-clip.json", "demo-clip-tight.json"):
                (prompts / name).write_text(
                    json.dumps(
                        {
                            "motion": "The camera stays still.",
                            "tests": "Whether the wrist travels.",
                        }
                    ),
                    encoding="utf-8",
                )
            out = root / "out"
            expanded = clip_run.expand_sweep(
                _sweep_file(root),
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=out,
                estimates_path=_estimates(root),
            )
            take = next(
                item.plan
                for item in expanded.items
                if item.plan.prompt_file.name == "demo-clip.json"
            )
            plan = clip_run.SweepPlan(
                expanded.sweep_id,
                [clip_run.SweepItem(take, "skip")],
                expanded.estimates,
                expanded.estimates_note,
            )
            take.out_dir.mkdir(parents=True)
            (take.out_dir / f"{take.stem}.ogv").write_bytes(b"ogv")

            def fake_compare(takes, still, dest, **_kwargs):
                self.assertEqual(takes, [take.out_dir / f"{take.stem}.ogv"])
                self.assertEqual(still, take.still)
                dest.write_bytes(b"png")
                return ["line"]

            with mock.patch(
                "pipeline.src.assets.videos.clip_compare.compare", side_effect=fake_compare
            ):
                compare_paths = clip_run.write_compare_sheets(plan, out)
            self.assertEqual([path.name for path in compare_paths], ["compare.png"])
            self.assertIn(
                "Whether the wrist travels.", clip_run.task_description(plan, compare_paths)
            )

            clip_root = clip_run.REPO_ROOT / "temp" / "renders" / "clips" / "_t108"
            try:
                clip_root.mkdir(parents=True, exist_ok=True)
                compare = clip_root / "compare.png"
                compare.write_bytes(b"png")
                parked_take = clip_run.PlannedTake(**{**take.__dict__, "out_dir": clip_root})
                (clip_root / f"{parked_take.stem}.ogv").write_bytes(b"ogv")
                parked = clip_run.SweepPlan(
                    "t108",
                    [clip_run.SweepItem(parked_take, "done")],
                    plan.estimates,
                    plan.estimates_note,
                )
                calls: list[list[str]] = []

                def fake_run(command, **_kwargs):
                    calls.append(list(command))
                    return subprocess.CompletedProcess(command, 0, stdout='{"id": "task-1"}\n')

                with mock.patch.object(clip_run.subprocess, "run", side_effect=fake_run):
                    self.assertIn("task-1", clip_run.file_owner_task(parked, [compare]))
                command = calls[0]
                self.assertEqual(command[command.index("--by") + 1], "cursor")
                body = command[command.index("--description") + 1]
                self.assertIn("Whether the wrist travels.", body)
                self.assertTrue(
                    any(part.startswith("main:temp/renders/clips/_t108/") for part in command)
                )
            finally:
                for path in clip_root.glob("*"):
                    path.unlink(missing_ok=True)
                clip_root.rmdir()

            with (
                mock.patch(
                    "pipeline.src.assets.videos.clip_compare.compare", side_effect=fake_compare
                ),
                mock.patch.object(clip_run, "file_owner_task") as task,
            ):
                clip_run.execute_sweep(
                    plan,
                    {},
                    base_url="http://127.0.0.1:9",
                    lock_path=root / ".gpu.lock",
                    out_root=out,
                    file_task=False,
                )
            task.assert_not_called()


class FunControlTests(unittest.TestCase):
    def test_fun_control_patches_a_video_and_names_the_take(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            video = root / "pose.mp4"
            video.write_bytes(b"mp4")
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                7,
                "fast",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                route="fun_control",
                control_video=video,
            )
            self.assertEqual(planned.stem, "demo-clip_glance_pose_fun_seed7_fast")
            self.assertEqual(planned.route, "fun_control")
            self.assertEqual(planned.workflow_path, clip_run.CONTROL_WORKFLOW_PATH)
            graph = clip_run.load_workflow(clip_run.CONTROL_WORKFLOW_PATH)
            patched = clip_run.apply_slots(graph, planned, "still.jpg", control_names=["pose.mp4"])
            self.assertEqual(patched["178"]["inputs"]["image"], "still.jpg")
            self.assertEqual(patched["174"]["inputs"]["file"], "pose.mp4")
            self.assertEqual(patched["179"]["inputs"]["text"], planned.prompt)
            self.assertEqual(patched["180"]["inputs"]["width"], planned.width)
            self.assertEqual(patched["180"]["inputs"]["height"], planned.height)
            self.assertEqual(patched["180"]["inputs"]["length"], 65)
            self.assertEqual(patched["169"]["inputs"]["noise_seed"], 7)
            self.assertEqual(patched["163"]["inputs"]["fps"], planned.fps)
            self.assertIn("fun_seed7_fast", patched["170"]["inputs"]["filename_prefix"])
            self.assertIn("181", patched)
            self.assertNotIn("145", patched)
            text = clip_run.format_plan(planned)
            self.assertIn("untested", text)
            self.assertIsNone(clip_run.control_block([planned]))

    def test_a_frame_directory_replaces_load_video(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            frames = root / "frames"
            frames.mkdir()
            for name in ("b.png", "a.png", "c.png"):
                (frames / name).write_bytes(b"png")
            planned = clip_run.plan_take(
                "demo-clip",
                None,
                23,
                "20step",
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                route="fun_control",
                control_video=frames,
            )
            self.assertEqual(planned.stem, "demo-clip_glance_frames_fun_seed23_20step")
            graph = clip_run.load_workflow(clip_run.CONTROL_WORKFLOW_PATH)
            names = [path.name for path in clip_run.control_paths(frames)]
            self.assertEqual(names, ["a.png", "b.png", "c.png"])
            patched = clip_run.apply_slots(graph, planned, "still.jpg", control_names=names)
            self.assertNotIn("158", patched)
            self.assertNotIn("156", patched)
            self.assertEqual(patched["9000"]["inputs"]["image"], "a.png")
            self.assertEqual(patched["9002"]["inputs"]["image"], "c.png")
            self.assertEqual(patched["160"]["inputs"]["control_video"], ["91001", 0])
            self.assertEqual(patched["96"]["inputs"]["noise_seed"], 23)
            self.assertNotIn("181", patched)

    def test_fun_control_refuses_without_a_control_video(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            with self.assertRaises(ValueError) as missing:
                clip_run.plan_take(
                    "demo-clip",
                    None,
                    7,
                    "fast",
                    sheets_dir=sheets,
                    prompts_dir=prompts,
                    game_dir=game,
                    out_root=root / "out",
                    route="fun_control",
                )
            self.assertIn("control_video", str(missing.exception))
            with self.assertRaises(ValueError) as absent:
                clip_run.plan_take(
                    "demo-clip",
                    None,
                    7,
                    "fast",
                    sheets_dir=sheets,
                    prompts_dir=prompts,
                    game_dir=game,
                    out_root=root / "out",
                    route="fun_control",
                    control_video=root / "nope.mp4",
                )
            self.assertIn("missing", str(absent.exception))
            empty = root / "empty"
            empty.mkdir()
            with self.assertRaises(ValueError) as no_frames:
                clip_run.plan_take(
                    "demo-clip",
                    None,
                    7,
                    "fast",
                    sheets_dir=sheets,
                    prompts_dir=prompts,
                    game_dir=game,
                    out_root=root / "out",
                    route="fun_control",
                    control_video=empty,
                )
            self.assertIn("no png or jpeg", str(no_frames.exception))

    def test_guide_manifest_lands_on_the_take_record_fields(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            guide = root / "cmu-02_07-strike"
            frames = guide / "skeleton"
            frames.mkdir(parents=True)
            (frames / "f0000.png").write_bytes(b"png")
            _solid = guide / "strip_skeleton.png"
            _solid.write_bytes(b"strip")
            sha = "a" * 64
            source = root / "02_07.bvh"
            source.write_bytes(b"bvh")
            (guide / "guide.json").write_text(
                json.dumps(
                    {
                        "label": "cmu-02_07-strike",
                        "source_bvh": str(source),
                        "source_sha256": sha,
                        "window_frames": [1686, 2045],
                    }
                ),
                encoding="utf-8",
            )
            fields = clip_run.fun_control_fields(frames)
            self.assertEqual(fields["guide"]["id"], "cmu-02_07-strike")
            self.assertEqual(fields["guide"]["window"], [1686, 2045])
            self.assertEqual(fields["guide"]["sha256"], sha)
            self.assertTrue(str(fields["guide"]["source_file"]).endswith("02_07.bvh"))
            self.assertEqual(fields["motion_source"], "cmu-02_07")
            self.assertEqual(fields["control_generator"]["name"], "pose_from_bvh.py")
            self.assertEqual(clip_run.guide_strip(frames), _solid)
            self.assertEqual(len(fields["control_video_sha256"]), 64)

    def test_fun_control_plan_lists_each_guide(self):
        path = clip_run.TOOLS_DIR / "clips" / "sweeps" / "measured-cut-fun-control.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["id"], "measured-cut-fun-control")
        guides = []
        for cell in data["cells"]:
            self.assertEqual(cell["route"], "fun_control")
            self.assertEqual(cell["sheet"], "measured-cut")
            self.assertEqual(cell["seeds"], [7])
            self.assertEqual(cell["branch"], ["fast", "20step"])
            self.assertTrue(cell["control_video"].endswith("/skeleton"))
            guides.append(Path(cell["control_video"]).parent.name)
        self.assertEqual(
            guides,
            [
                "cmu-02_07-strike",
                "cmu-13-17-counter",
                "cmu-02_05-thrust",
                "cmu-135_01-parry",
            ],
        )

    def test_unapproved_guide_waits_and_a_strip_keep_runs(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sheets, prompts, game = _layout(root)
            cells = []
            for name in ("kept-guide", "wait-guide"):
                frames = root / name / "skeleton"
                frames.mkdir(parents=True)
                (frames / "f0000.png").write_bytes(b"png")
                cells.append(
                    {
                        "sheet": "demo-clip",
                        "prompts": ["demo-clip"],
                        "seeds": [7],
                        "branch": ["fast", "20step"],
                        "route": "fun_control",
                        "control_video": str(frames),
                    }
                )
            sweep = root / "sweep.json"
            sweep.write_text(
                json.dumps({"format": "rp-clip-sweep@1", "id": "guides", "cells": cells}),
                encoding="utf-8",
            )
            plan = clip_run.expand_sweep(
                sweep,
                sheets_dir=sheets,
                prompts_dir=prompts,
                game_dir=game,
                out_root=root / "out",
                estimates_path=_estimates(root),
            )
            log = root / "verdicts.jsonl"
            log.write_text(
                json.dumps(
                    {
                        "root": "clips",
                        "path": "motions/kept-guide/strip_skeleton.png",
                        "verdict": "keep",
                        "ts": 1,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            rows = [
                {
                    "id": "kept",
                    "status": "approved",
                    "preview": "motions/kept-guide/composite.png",
                },
                {
                    "id": "wait",
                    "status": "approved",
                    "preview": "motions/wait-guide/composite.png",
                },
                {
                    "id": "nope",
                    "status": "rejected",
                    "preview": "motions/kept-guide/composite.png",
                },
            ]
            gated = clip_run.apply_guide_wait(plan, log=log, rows=rows)
            by_guide: dict[str, set[str]] = {}
            for item in gated.items:
                by_guide.setdefault(clip_run.guide_tag(item.plan.control_video), set()).add(
                    item.status
                )
            self.assertEqual(by_guide["kept-guide"], {"pending"})
            self.assertEqual(by_guide["wait-guide"], {"waiting"})
            text = clip_run.format_sweep(gated, file_task=False)
            self.assertIn("waiting for owner keep", text)
            self.assertIn("would run: kept-guide", text)
            self.assertIn("2 pending; 2 waiting", text)
            self.assertNotIn("would run: wait-guide", text)
            fast = clip_run.narrow_sweep(gated, fast_only=True)
            self.assertEqual([item.plan.branch for item in fast.items], ["fast", "fast"])
            one = clip_run.narrow_sweep(gated, only_guide="kept-guide")
            self.assertEqual(len(one.items), 2)
            with self.assertRaises(ValueError):
                clip_run.narrow_sweep(gated, only_guide="no-such-guide")

    def test_cli_fast_only_dry_run_does_not_submit(self):
        with tempfile.TemporaryDirectory() as raw:
            log = Path(raw) / "empty.jsonl"
            log.write_text("", encoding="utf-8")
            sweep = clip_run.TOOLS_DIR / "clips" / "sweeps" / "measured-cut-variants.json"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = clip_run.main(
                    [
                        "--sweep",
                        str(sweep),
                        "--fast-only",
                        "--dry-run",
                        "--no-task",
                        "--verdict-log",
                        str(log),
                    ]
                )
            self.assertEqual(code, 0)
            text = out.getvalue()
            self.assertIn("seed7_fast", text)
            self.assertNotIn("_20step", text)
            self.assertIn("no GPU lock", text)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                missing = clip_run.main(
                    [
                        "--sweep",
                        str(sweep),
                        "--only-guide",
                        "no-such-guide",
                        "--dry-run",
                        "--verdict-log",
                        str(log),
                    ]
                )
            self.assertEqual(missing, 2)
            self.assertIn("no-such-guide", err.getvalue())

    def test_twenty_step_plan_and_loop_flag_do_not_submit(self):
        path = clip_run.TOOLS_DIR / "clips" / "sweeps" / "measured-cut-fun-slash-20step.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["id"], "measured-cut-fun-slash-20step")
        cell = data["cells"][0]
        self.assertEqual(cell["seeds"], [7, 23, 101])
        self.assertEqual(cell["branch"], ["20step"])
        self.assertEqual(cell["prompts"], ["measured-cut-fun-slash"])
        self.assertTrue(cell["control_video"].endswith("cmu-02_07-strike-easein/skeleton"))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = clip_run.main(["--sheet", "measured-cut", "--dry-run", "--loop-crossfade", "-1"])
        self.assertEqual(code, 2)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            shown = clip_run.main(
                ["--sheet", "measured-cut", "--dry-run", "--loop-crossfade", "10"]
            )
        self.assertEqual(shown, 0)
        self.assertIn("last 10 frames blend into frame 0", out.getvalue())
        self.assertIn("no GPU lock", out.getvalue())

    def test_seed_list_replaces_the_plan_and_post_stays_a_dry_run(self):
        sweep = clip_run.TOOLS_DIR / "clips" / "sweeps" / "measured-cut-variants.json"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = clip_run.main(
                [
                    "--sweep",
                    str(sweep),
                    "--seed-list",
                    "5,11",
                    "--post",
                    "denoise",
                    "--dry-run",
                    "--no-task",
                ]
            )
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("seed5_", text)
        self.assertIn("seed11_", text)
        self.assertNotIn("seed7_", text)
        self.assertIn("post: hqdn3d writes <stem>.post.ogv; raw ogv kept", text)
        self.assertIn("no GPU lock", text)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            bad = clip_run.main(
                ["--sweep", str(sweep), "--seed-list", "7,nope", "--dry-run", "--no-task"]
            )
        self.assertEqual(bad, 2)
        self.assertIn("nope", err.getvalue())


if __name__ == "__main__":
    unittest.main()
