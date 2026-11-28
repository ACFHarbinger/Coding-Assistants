"""Show the pinned LoRA plan. The dashboard does not start training."""

from __future__ import annotations

import json

from src.artlab.jobs import repo_root
from src.dashboard.scope import load_lock, models_root


def _training_dir():
    return repo_root() / "pipeline" / "src" / "train" / "lora"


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
        "command": "bash pipeline/src/train/lora/train_lora.sh",
        "notes": [
            "train_lora.sh trains the U-Net only and leaves captions unshuffled.",
            "The wrapper is sized for one 24 GB card. The dashboard does not launch it.",
            "Each training image needs a .txt caption and a manifest row the overseer confirms.",
        ],
    }

