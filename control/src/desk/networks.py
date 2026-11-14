"""Network plans for the pinned trainer. The desk does not start a run."""

from __future__ import annotations

from pathlib import Path

from src.artlab.jobs import repo_root

_PLANS = (
    ("lora", "networks.lora", "lora.py", "Style LoRA. The runnable entry is train_lora.sh, dim 32, alpha 16, U-Net only."),
    ("loha", "networks.loha", "loha.py", "LoHa module shipped in the pinned trainer. Desk plan only; the shell wrapper is still the LoRA path."),
    ("lokr", "networks.lokr", "lokr.py", "LoKr module shipped in the pinned trainer. Desk plan only; the shell wrapper is still the LoRA path."),
    ("dora", "networks.dora", "dora.py", "DoRA plan. The pinned sd-scripts tree has no networks/dora.py, so this command is not runnable."),
)


def _command(module: str, algorithm: str) -> str:
    if algorithm == "lora":
        return "bash game/tools/art/lora_training/train_lora.sh"
    return (
        "python3 vendor/sd-scripts/sdxl_train_network.py "
        f"--network_module {module} --network_dim 32 --network_alpha 16 --network_train_unet_only"
    )


def network_plans(folder: Path | None = None) -> dict:
    """Plans against ``folder`` (default: the pinned ``vendor/sd-scripts/networks``)."""
    if folder is None:
        folder = repo_root() / "vendor" / "sd-scripts" / "networks"
    variants = []
    for algorithm, module, filename, note in _PLANS:
        present = (folder / filename).is_file()
        variants.append(
            {
                "id": algorithm,
                "module": module,
                "available": present,
                "dim": 32,
                "alpha": 16,
                "command": _command(module, algorithm),
                "reason": "" if present else f"pinned trainer has no networks/{filename}",
                "note": note,
            }
        )
    return {
        "variants": variants,
        "disclaimer": "Plans are commands for the owner. The desk does not launch training. The dataset gate still has to pass.",
    }
