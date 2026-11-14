"""train/runner and the train worker path: command build, persistence, settings."""

import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rogue_play_pipeline import config as pipeline_config
from rogue_play_pipeline.__main__ import main
from rogue_play_pipeline.train import runner

RUN_ID = "ab" * 16  # 32 hex chars, the shape GET /training/runs/{id}/metrics serves


def consistent_record(**overrides):
    primary = pipeline_config.load_models()
    record = {
        "run_id": RUN_ID,
        "dataset_version": "dsv-1",
        "family": primary["primary"],
        "network": "lora",
        "network_dim": 32,
        "network_alpha": 16,
        "seed": 42,
        "checkpoint_key": primary["families"][primary["primary"]]["checkpoint_key"],
        "gpu_ids": ["GPU-0", "GPU-1"],
        "process_count": 2,
        "command": "",
        "tensorboard_dir": "/tmp/tb",
        "output_path": "/out/rogue_play_style_v1.safetensors",
    }
    record.update(overrides)
    return record


class ScriptResolutionTests(unittest.TestCase):
    def test_default_resolution_finds_the_repository_script(self):
        cmd = runner.build_train_command({}, "0,1")
        script = Path(cmd[0])
        self.assertTrue(script.is_file())
        self.assertEqual(script.name, "train_lora.sh")
        self.assertEqual(script, runner._default_script_path())
        self.assertEqual(cmd[1:4], ["--gpus", "2", "--dry-run"])

    def test_explicit_missing_script_raises(self):
        with self.assertRaises(FileNotFoundError):
            runner.build_train_command({}, "0", script_path="/nonexistent/train_lora.sh")


class CommandMappingTests(unittest.TestCase):
    def test_record_values_reach_the_command_and_env(self):
        record = consistent_record(
            dataset_path="/data/charlotte_v3",
            output_path="/out/charlotte_v3.safetensors",
            manifest_path="/data/charlotte_v3/dataset_manifest.json",
            resolution=1024,
            num_repeats=10,
            max_train_epochs=10,
        )
        cmd = runner.build_train_command(record, "0,1")
        self.assertEqual(cmd[-2:], ["/data/charlotte_v3", "/out"])
        env = runner.train_env_overrides(record)
        self.assertEqual(env["OUTPUT_NAME"], "charlotte_v3")
        self.assertEqual(env["MANIFEST"], "/data/charlotte_v3/dataset_manifest.json")
        self.assertEqual(env["RESOLUTION"], "1024")
        self.assertEqual(env["NUM_REPEATS"], "10")
        self.assertEqual(env["MAX_TRAIN_EPOCHS"], "10")

    def test_defaults_fill_both_positionals(self):
        cmd = runner.build_train_command({}, "0")
        script_dir = Path(cmd[0]).parent
        self.assertEqual(cmd[-2:], [str(script_dir / "dataset"), str(script_dir / "output")])

    def test_env_overrides_empty_without_record_values(self):
        self.assertEqual(runner.train_env_overrides({}), {})


class UnsupportedConfigTests(unittest.TestCase):
    def test_fixed_wrapper_settings_are_enforced(self):
        for overrides in ({"network": "loha"}, {"network_dim": 16},
                          {"network_alpha": 8}, {"seed": 7},
                          {"learning_rate": 5e-5}, {"per_rank_batch": 2},
                          {"gradient_accumulation": 4}):
            with self.subTest(overrides=overrides):
                with self.assertRaises(runner.TrainConfigError) as ctx:
                    runner.build_train_command(consistent_record(**overrides), "0,1")
                self.assertIn(next(iter(overrides)), str(ctx.exception))

    def test_checkpoint_must_match_the_primary(self):
        with self.assertRaises(runner.TrainConfigError) as ctx:
            runner.build_train_command(consistent_record(checkpoint_key="other"), "0,1")
        self.assertIn("checkpoint_key", str(ctx.exception))

    def test_process_count_must_match_the_lease(self):
        with self.assertRaises(runner.TrainConfigError) as ctx:
            runner.build_train_command(consistent_record(), "0")
        self.assertIn("process_count", str(ctx.exception))

    def test_consistent_record_builds(self):
        cmd = runner.build_train_command(consistent_record(), "0,1")
        self.assertEqual(cmd[1:4], ["--gpus", "2", "--dry-run"])


DRY_RUN_OUTPUT = """train_lora: [DRY-RUN] Full command:
  accelerate launch --multi_gpu --num_processes 2
train_lora: [DRY-RUN] DDP details:
  Per-rank batch: 1
  Gradient accumulation: 1
  Process count: 2
  Effective batch: 2
  Learning rate: 1e-4
"""


class DryRunTests(unittest.TestCase):
    def test_run_dry_train_parses_and_updates_the_record(self):
        record = consistent_record(output_path="/out/v9.safetensors",
                                   max_train_epochs=10)
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["env"] = kwargs["env"]
            return SimpleNamespace(returncode=0, stdout=DRY_RUN_OUTPUT, stderr="")

        with patch.object(runner.subprocess, "run", fake_run):
            updated = runner.run_dry_train(record, "0,1")
        self.assertEqual(updated["per_rank_batch"], 1)
        self.assertEqual(updated["gradient_accumulation"], 1)
        self.assertEqual(updated["process_count"], 2)
        self.assertEqual(updated["effective_batch"], 2)
        self.assertEqual(updated["learning_rate"], 1e-4)
        self.assertEqual(updated["gpu_ids"], ["0", "1"])
        self.assertIn("--gpus", captured["cmd"])
        # record values reach the wrapper environment
        self.assertEqual(captured["env"]["OUTPUT_NAME"], "v9")
        self.assertEqual(captured["env"]["MAX_TRAIN_EPOCHS"], "10")
        self.assertEqual(captured["env"]["CUDA_VISIBLE_DEVICES"], "0,1")

    def test_run_dry_train_raises_on_failure(self):
        def fake_run(cmd, **kwargs):
            return SimpleNamespace(returncode=2, stdout="", stderr="boom")

        with patch.object(runner.subprocess, "run", fake_run), \
                self.assertRaises(runner.subprocess.CalledProcessError):
            runner.run_dry_train(consistent_record(), "0,1")


class CloudSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_env_root_is_used(self):
        settings_dir = self.root / "custom" / "settings"
        settings_dir.mkdir(parents=True)
        (settings_dir / "cloud.json").write_text('{"wandb": true}', encoding="utf-8")
        with patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.root / "custom")}):
            self.assertEqual(runner.load_cloud_settings(),
                             {"wandb": True, "huggingface_public": False})

    def test_default_root_matches_control(self):
        # Isolated HOME, no ROGUE_PLAY_DATA: control writes
        # ~/RoguePlay-Data/settings/cloud.json and the runner must read it.
        home = self.root / "home"
        settings_dir = home / "RoguePlay-Data" / "settings"
        settings_dir.mkdir(parents=True)
        (settings_dir / "cloud.json").write_text(
            '{"wandb": false, "huggingface_public": true}', encoding="utf-8")
        env = {key: value for key, value in os.environ.items()
               if key not in ("ROGUE_PLAY_DATA", "HOME")}
        env["HOME"] = str(home)
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(runner.load_cloud_settings(),
                             {"wandb": False, "huggingface_public": True})

    def test_missing_or_invalid_file_defaults_off(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.root)}):
            self.assertEqual(runner.load_cloud_settings(),
                             {"wandb": False, "huggingface_public": False})
            bad = self.root / "settings"
            bad.mkdir()
            (bad / "cloud.json").write_text("not json", encoding="utf-8")
            self.assertEqual(runner.load_cloud_settings(),
                             {"wandb": False, "huggingface_public": False})


class WorkerPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.jobs = self.root / "jobs.sqlite3"
        with sqlite3.connect(self.jobs) as db:
            db.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, kind TEXT, state TEXT, payload TEXT)")
            db.execute("INSERT INTO jobs VALUES ('train', 'train', 'running', ?)",
                       (json.dumps({"run_record": consistent_record()}),))

    def invoke(self):
        env = {"ROGUE_PLAY_JOB_DB": str(self.jobs),
               "ROGUE_PLAY_DATA": str(self.root / "data")}

        def fake_dry_train(record, devices):
            updated = dict(record)
            updated.update({"per_rank_batch": 1, "gradient_accumulation": 1,
                            "process_count": 2, "effective_batch": 2,
                            "learning_rate": 1e-4,
                            "command": "bash train_lora.sh --dry-run"})
            return updated

        with patch.dict(os.environ, env), \
                patch("rogue_play_pipeline.job_worker.run_dry_train",
                      side_effect=fake_dry_train), \
                redirect_stdout(io.StringIO()) as output:
            code = main(["train", "--job", "train"])
        return code, json.loads(output.getvalue())

    def test_record_and_metrics_persist_under_the_run_directory(self):
        code, row = self.invoke()
        self.assertEqual(code, 0)
        run_dir = self.root / "data" / "training" / "runs" / RUN_ID
        record = json.loads((run_dir / "run_record.json").read_text(encoding="utf-8"))
        self.assertEqual(record["run_id"], RUN_ID)
        self.assertEqual(record["effective_batch"], 2)
        rows = [json.loads(line) for line in
                (run_dir / "metrics.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual({r["key"] for r in rows},
                         {"per_rank_batch", "gradient_accumulation", "process_count",
                          "effective_batch", "learning_rate"})
        for metric in rows:
            self.assertEqual(metric["run_id"], RUN_ID)
            self.assertEqual(metric["step"], 0)
            self.assertIn("ts", metric)
            self.assertIn("gpu_id", metric)
        self.assertEqual(row["run_dir"], str(run_dir))

    def test_unsafe_run_id_fails_instead_of_writing(self):
        with sqlite3.connect(self.jobs) as db:
            db.execute("UPDATE jobs SET payload=? WHERE id='train'",
                       (json.dumps({"run_record": consistent_record(run_id="../escape")}),))
        code, row = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn("persist", row["error"])
        self.assertFalse((self.root / "escape").exists())


if __name__ == "__main__":
    unittest.main()
