"""clip_run.py: slot patching, naming, the GPU lock, and the owner-go gate. No ComfyUI."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO_ROOT))

import clip_run  # noqa: E402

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

            def fake_convert(_mp4, ogv):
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


if __name__ == "__main__":
    unittest.main()
