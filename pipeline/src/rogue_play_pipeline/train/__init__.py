"""Training runner for LoRA jobs (dry-run only).

This module provides:
- Cloud settings management (wandb, huggingface_public)
- Training runner that builds and executes dry-run commands
- Per-rank metrics capture from train_lora.sh output

NEVER starts real training. Real training requires confirm: true and
owner execution on the workstation (§5.6).
"""

from .runner import (
    CloudSettings,
    CloudUploadError,
    assert_upload_hook_allowed,
    build_train_command,
    check_upload_hook_allowed,
    load_cloud_settings,
    parse_per_rank_output,
    run_dry_train,
)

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
