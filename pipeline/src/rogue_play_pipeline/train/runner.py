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


class TrainConfigError(ValueError):
    """The run record asks for something train_lora.sh cannot express.

    A record that cannot be mapped is rejected rather than reported against
    an unrelated dry-run (RP-15F review).
    """


# Type for cloud settings: dict with wandb and huggingface_public booleans
CloudSettings = dict[str, bool]

# train_lora.sh (RP-14E) relative to the repository root.
SCRIPT_RELATIVE = Path("game") / "tools" / "art" / "lora_training" / "train_lora.sh"

# Settings the wrapper fixes; a run record asking for a different value is
# rejected instead of silently training with the wrapper's defaults.
_WRAPPER_FIXED: dict[str, Any] = {
    "network": "lora",
    "network_dim": 32,
    "network_alpha": 16,
    "seed": 42,
    "learning_rate": 1e-4,
    "per_rank_batch": 1,
    "gradient_accumulation": 1,
}

# Run-record keys that map to train_lora.sh environment knobs.
_ENV_KNOBS = {
    "manifest_path": "MANIFEST",
    "resolution": "RESOLUTION",
    "num_repeats": "NUM_REPEATS",
    "max_train_epochs": "MAX_TRAIN_EPOCHS",
}


def data_root() -> Path:
    """Resolve the desk data root exactly as control/ does (§2.1).

    ``$ROGUE_PLAY_DATA`` when set, otherwise ``~/RoguePlay-Data``. The worker
    and the desk are different processes and must land on the same directory.
    """
    base = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    if not base:
        base = os.path.expanduser("~/RoguePlay-Data")
    return Path(base)


def _settings_dir() -> Path:
    """Get the settings directory path (same resolution as control)."""
    return data_root() / "settings"


def load_cloud_settings() -> CloudSettings:
    """Load cloud settings from $ROGUE_PLAY_DATA/settings/cloud.json.

    Returns a dict with keys 'wandb' and 'huggingface_public', both booleans.
    Defaults to both False if the file doesn't exist or is invalid.
    """
    settings_path = _settings_dir() / "cloud.json"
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


def _default_script_path() -> Path:
    """Locate train_lora.sh by walking up to the repository root.

    Works from the source tree and from any install layout: the first
    ancestor that actually holds the script wins, so a miscounted parent
    level can never point outside the repository.
    """
    for ancestor in Path(__file__).resolve().parents:
        candidate = ancestor / SCRIPT_RELATIVE
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"train_lora.sh not found in any ancestor of {Path(__file__).resolve()}")


def _primary_checkpoint_key() -> str:
    from rogue_play_pipeline import config as pipeline_config

    models = pipeline_config.load_models()
    return str(models["families"][models["primary"]]["checkpoint_key"])


def _require_supported(run_record: dict[str, Any], gpu_count: int) -> None:
    """Reject record values train_lora.sh cannot express."""
    problems = []
    for key, fixed in _WRAPPER_FIXED.items():
        value = run_record.get(key)
        if value is not None and value != fixed:
            problems.append(f"{key}={value!r} (train_lora.sh only supports {fixed!r})")
    checkpoint_key = run_record.get("checkpoint_key")
    if checkpoint_key:
        primary = _primary_checkpoint_key()
        if checkpoint_key != primary:
            problems.append(
                f"checkpoint_key={checkpoint_key!r} (the wrapper trains the "
                f"models.yaml primary {primary!r})")
    process_count = run_record.get("process_count")
    if process_count is not None and int(process_count) != gpu_count:
        problems.append(
            f"process_count={process_count!r} but the lease provides {gpu_count} GPU(s)")
    if problems:
        raise TrainConfigError(
            "run record cannot be expressed by train_lora.sh: " + "; ".join(problems))


def train_env_overrides(run_record: dict[str, Any]) -> dict[str, str]:
    """Run-record values that reach train_lora.sh through its environment."""
    env: dict[str, str] = {}
    output_path = str(run_record.get("output_path") or "").strip()
    if output_path:
        env["OUTPUT_NAME"] = Path(output_path).stem
    for key, env_name in _ENV_KNOBS.items():
        value = run_record.get(key)
        if value is not None:
            env[env_name] = str(value)
    return env


def build_train_command(
    run_record: dict[str, Any],
    gpu_devices: str,
    script_path: str | Path | None = None,
) -> list[str]:
    """Build the train_lora.sh command from a run record and GPU lease.

    Args:
        run_record: Run record dict. ``dataset_path`` and ``output_path`` map
            to the wrapper's positional DATASET_DIR/OUTPUT_DIR; ``manifest_path``,
            ``resolution``, ``num_repeats`` and ``max_train_epochs`` map to its
            environment knobs. Values the wrapper fixes (network family, dim,
            alpha, seed, learning rate, per-rank batch, gradient accumulation,
            the models.yaml primary checkpoint) must match or a
            :exc:`TrainConfigError` is raised.
        gpu_devices: CUDA_VISIBLE_DEVICES string from the lease
        script_path: Optional path to train_lora.sh; auto-detected if not provided

    Returns:
        Command as a list of strings: [train_lora.sh, --gpus, N, --dry-run,
        DATASET_DIR, OUTPUT_DIR]
    """
    if script_path is None:
        script_path = _default_script_path()

    script_path = Path(script_path)
    if not script_path.is_file():
        raise FileNotFoundError(f"train_lora.sh not found at {script_path}")

    # Get GPU count from CUDA_VISIBLE_DEVICES
    if not gpu_devices:
        gpu_count = 1
    else:
        gpu_count = len(gpu_devices.split(","))
    _require_supported(run_record, gpu_count)

    dataset_dir = str(run_record.get("dataset_path") or "").strip()
    if not dataset_dir:
        dataset_dir = str(script_path.parent / "dataset")
    output_dir = str(run_record.get("output_path") or "").strip()
    output_dir = str(Path(output_dir).parent) if output_dir else str(script_path.parent / "output")

    return [
        str(script_path),
        "--gpus", str(gpu_count),
        "--dry-run",
        dataset_dir,
        output_dir,
    ]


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

    # Set CUDA_VISIBLE_DEVICES in the environment, then apply the run-record
    # overrides (OUTPUT_NAME, MANIFEST, RESOLUTION, NUM_REPEATS,
    # MAX_TRAIN_EPOCHS) train_lora.sh reads from its environment.
    env = os.environ.copy()
    env.update(train_env_overrides(run_record))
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
    "TrainConfigError",
    "assert_upload_hook_allowed",
    "build_train_command",
    "check_upload_hook_allowed",
    "data_root",
    "load_cloud_settings",
    "parse_per_rank_output",
    "run_dry_train",
    "train_env_overrides",
]
