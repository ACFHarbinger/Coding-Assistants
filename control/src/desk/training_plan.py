"""Show the pinned LoRA plan. The desk does not start training."""

from __future__ import annotations

import importlib.util
import json

from src.artlab.jobs import JobError, repo_root
from src.desk.scope import allowed_path, load_lock, models_root


def _training_dir():
    return repo_root() / "game" / "tools" / "art" / "lora_training"


def training_plan() -> dict:
    folder = _training_dir()
    pin = json.loads((folder / "sd_scripts.lock.json").read_text(encoding="utf-8"))
    models = load_lock().get("models") or {}
    checkpoint_key = next((key for key in models if str(key).startswith("checkpoints/")), "")
    root = models_root()
    checkpoint = (root / checkpoint_key) if checkpoint_key else None
    dataset = folder / "dataset"
    trainer = repo_root() / "vendor" / "sd-scripts" / "sdxl_train_network.py"
    return {
        "output_name": "rogue_play_style_v1",
        "resolution": 1024,
        "epochs": 10,
        "repeats": 10,
        "checkpoint_key": checkpoint_key,
        "checkpoint_present": bool(checkpoint and checkpoint.is_file()),
        "sd_scripts_commit": str(pin.get("commit") or ""),
        "trainer_present": trainer.is_file(),
        "dataset_dir": str(dataset),
        "dataset_present": dataset.is_dir(),
        "command": "bash game/tools/art/lora_training/train_lora.sh",
        "notes": [
            "The dataset gate runs before training and refuses a caption that hits lora_policy.deny_tags.",
            "train_lora.sh trains the U-Net only and leaves captions unshuffled.",
            "The wrapper is sized for one 24 GB card. The dashboard does not launch it.",
            "Each training image needs a .txt caption and a manifest row the owner confirms.",
        ],
    }


def _checker():
    path = _training_dir() / "check_dataset.py"
    spec = importlib.util.spec_from_file_location("rogue_play_check_dataset", path)
    if spec is None or spec.loader is None:
        raise JobError("dataset gate is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_dataset_gate(dataset_dir: str, manifest: str | None = None) -> dict:
    dataset = allowed_path(dataset_dir)
    manifest_path = allowed_path(manifest) if manifest else dataset / "dataset_manifest.json"
    try:
        errors = _checker().check_dataset(dataset, manifest_path, repo_root() / "game" / "tools" / "art" / "comfyui" / "models.lock.json")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        errors = [str(exc)]
    return {"ok": not errors, "errors": list(errors)}
