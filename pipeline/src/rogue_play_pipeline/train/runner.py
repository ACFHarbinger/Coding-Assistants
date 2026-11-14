"""Training runner for LoRA jobs. Dry-run only; never starts real training.

This module provides the training runner that:
- Reads cloud upload switches (wandb, huggingface_public) from settings
- Fails tests if upload hooks run while switches are off
- For train jobs: builds train_lora.sh command, captures per-rank metrics,
  and updates the run record with captured values

The runner NEVER starts real training. Real training requires:
- confirm: true on the job
- The owner running it on the workstation (§5.6)
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any


class CloudUploadError(Exception):
    """Raised when an upload hook runs while its cloud switch is off."""


# Type for cloud settings: dict with wandb and huggingface_public booleans
CloudSettings = dict[str, bool]


def load_cloud_settings() -> CloudSettings:
    """Load cloud settings from $ROGUE_PLAY_DATA/settings/cloud.json.

    Returns a dict with keys 'wandb' and 'huggingface_public', both booleans.
    Defaults to both False if the file doesn't exist or is invalid.
    """
    settings_path = Path(os.environ.get("ROGUE_PLAY_DATA", "")).resolve() / "settings" / "cloud.json"
    if not settings_path.is_file():
        return {"wandb": False, "huggingface_public": False}

    try:
        with open(settings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "wandb": bool(data.get("wandb", False)),
            "huggingface_public": bool(data.get("huggingface_public", False)),
        }
    except (json.JSONDecodeError, OSError):
        return {"wandb": False, "huggingface_public": False}


def check_upload_hook_allowed(hook_name: str, settings: CloudSettings | None = None) -> bool:
    """Check if an upload hook is allowed based on cloud settings.

    Args:
        hook_name: Name of the hook (e.g., 'wandb', 'huggingface')
        settings: Optional cloud settings dict; loaded if not provided

    Returns:
        True if the hook is allowed, False otherwise
    """
    if settings is None:
        settings = load_cloud_settings()

    if hook_name == "wandb":
        return settings.get("wandb", False)
    elif hook_name == "huggingface" or hook_name == "huggingface_public":
        return settings.get("huggingface_public", False)
    return False


def assert_upload_hook_allowed(hook_name: str, settings: CloudSettings | None = None) -> None:
    """Assert that an upload hook is allowed; raises CloudUploadError otherwise.

    This is used in tests to ensure upload hooks don't run when disabled.

    Args:
        hook_name: Name of the hook
        settings: Optional cloud settings dict

    Raises:
        CloudUploadError: If the hook is not allowed
    """
    if not check_upload_hook_allowed(hook_name, settings):
        raise CloudUploadError(
            f"Upload hook '{hook_name}' is disabled in cloud settings"
        )


def build_train_command(
    run_record: dict[str, Any],
    gpu_devices: str,
    script_path: str | Path | None = None,
) -> list[str]:
    """Build the train_lora.sh command from a run record and GPU lease.

    Args:
        run_record: Run record dict with fields: family, network, network_dim,
            network_alpha, steps, seed, checkpoint_key, dataset_version, output_path
        gpu_devices: CUDA_VISIBLE_DEVICES string from the lease
        script_path: Optional path to train_lora.sh; auto-detected if not provided

    Returns:
        Command as a list of strings: [train_lora.sh, --gpus, N, --dry-run, ...]
    """
    if script_path is None:
        # Find train_lora.sh relative to this file
        here = Path(__file__).resolve().parent
        # train_lora.sh is at game/tools/art/lora_training/train_lora.sh
        repo_root = here.parents[4]  # pipeline/src/rogue_play_pipeline/train -> pipeline -> src -> rogue_play_pipeline -> (repo root)
        script_path = repo_root / "game" / "tools" / "art" / "lora_training" / "train_lora.sh"

    script_path = Path(script_path)
    if not script_path.is_file():
        raise FileNotFoundError(f"train_lora.sh not found at {script_path}")

    # Get GPU count from CUDA_VISIBLE_DEVICES
    if not gpu_devices:
        gpu_count = 1
    else:
        gpu_count = len(gpu_devices.split(","))

    # Build the command
    cmd = [
        str(script_path),
        "--gpus", str(gpu_count),
        "--dry-run",
    ]

    # Add dataset directory and output directory if available
    # These would be derived from the run record
    return cmd


def parse_per_rank_output(output_text: str) -> dict[str, Any]:
    """Parse the per-rank configuration output from train_lora.sh --dry-run.

    Extracts: per_rank_batch, gradient_accumulation, process_count, effective_batch, learning_rate

    Args:
        output_text: The full output from train_lora.sh --dry-run

    Returns:
        Dict with the extracted values (strings that can be converted to int/float)
    """
    result: dict[str, Any] = {}

    # Pattern for DDP configuration
    # "Per-rank batch: 1"
    per_rank_match = re.search(r"Per-rank batch:\s*(\d+)", output_text)
    if per_rank_match:
        result["per_rank_batch"] = int(per_rank_match.group(1))

    # "Gradient accumulation: 1"
    grad_accum_match = re.search(r"Gradient accumulation:\s*(\d+)", output_text)
    if grad_accum_match:
        result["gradient_accumulation"] = int(grad_accum_match.group(1))

    # "Process count: 2"
    process_match = re.search(r"Process count:\s*(\d+)", output_text)
    if process_match:
        result["process_count"] = int(process_match.group(1))

    # "Effective batch: 2"
    effective_match = re.search(r"Effective batch:\s*(\d+)", output_text)
    if effective_match:
        result["effective_batch"] = int(effective_match.group(1))

    # "Learning rate: 1e-4" or "Learning rate: 0.0001"
    lr_match = re.search(r"Learning rate:\s*(\S+)", output_text)
    if lr_match:
        result["learning_rate"] = float(lr_match.group(1))

    return result


def run_dry_train(run_record: dict[str, Any], gpu_devices: str) -> dict[str, Any]:
    """Run a dry training job and capture the per-rank metrics.

    This function:
    1. Builds the train_lora.sh command from the run record and GPU lease
    2. Executes it with --dry-run
    3. Captures the output
    4. Parses the per-rank numbers
    5. Returns the updated run record with the captured values

    NEVER starts real training.

    Args:
        run_record: Run record dict to use as the base
        gpu_devices: CUDA_VISIBLE_DEVICES string from the GPU lease

    Returns:
        Updated run record dict with captured per-rank metrics added

    Raises:
        FileNotFoundError: If train_lora.sh is not found
        subprocess.CalledProcessError: If the dry-run command fails
    """
    # Build the command
    cmd = build_train_command(run_record, gpu_devices)

    # Set CUDA_VISIBLE_DEVICES in the environment
    env = os.environ.copy()
    if gpu_devices:
        env["CUDA_VISIBLE_DEVICES"] = gpu_devices

    # Run the command and capture output
    result = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,  # Dry-run should be quick
        check=False,
    )

    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, cmd, result.stdout, result.stderr
        )

    output_text = result.stdout + result.stderr

    # Parse the per-rank numbers
    per_rank_data = parse_per_rank_output(output_text)

    # Update the run record with the captured values
    updated_record = dict(run_record)
    for key, value in per_rank_data.items():
        # Convert the key to match the run record field names
        if key == "per_rank_batch":
            updated_record["per_rank_batch"] = value
        elif key == "gradient_accumulation":
            updated_record["gradient_accumulation"] = value
        elif key == "process_count":
            updated_record["process_count"] = value
        elif key == "effective_batch":
            updated_record["effective_batch"] = value
        elif key == "learning_rate":
            updated_record["learning_rate"] = value

    # Store the full command for reference
    updated_record["command"] = " ".join(cmd)

    # Store the GPU devices used
    if gpu_devices:
        updated_record["gpu_ids"] = gpu_devices.split(",")

    return updated_record


# Convenience imports
__all__ = [
    "CloudSettings",
    "CloudUploadError",
    "assert_upload_hook_allowed",
    "build_train_command",
    "check_upload_hook_allowed",
    "load_cloud_settings",
    "parse_per_rank_output",
    "run_dry_train",
]
