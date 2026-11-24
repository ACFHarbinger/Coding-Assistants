"""Run record dataclass for training (§6.6 interface).

A training run record captures the full context of a training job:
- dataset version
- model family
- network type and parameters
- training hyperparameters
- leased GPU information
- command executed
- output paths

This module provides the canonical run record shape used by the desk
and training scripts.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class RunRecord:
    """Immutable training run record following §6.6 interface.

    Attributes:
        run_id: Unique identifier for this training run (e.g., timestamp + purpose).
        dataset_version: The immutable dataset version id from the catalog.
        family: Model family key from pipeline/configs/models.yaml.
        network: Network type string (lora, loha, lokr, dora, lycoris, etc.).
        network_dim: Network dimension (rank).
        network_alpha: Network alpha parameter.
        steps: Total training steps.
        seed: Random seed used.
        checkpoint_key: The checkpoint key from the models lock.
        gpu_ids: List of leased GPU UUIDs.
        process_count: Number of processes in DDP (1 for single-GPU, >1 for multi-GPU).
        command: Full command string that was executed.
        tensorboard_dir: Path to TensorBoard log directory on hot SSD.
        output_path: Path to the output adapter file.
        created: ISO timestamp when the record was created.
        per_rank_batch: Per-rank batch size (from accelerate launch).
        gradient_accumulation: Gradient accumulation steps.
        effective_batch: Effective batch size (per_rank_batch * gradient_accumulation *
            process_count).
        learning_rate: Learning rate used.
        notes: Optional human-readable notes.
    """

    run_id: str
    dataset_version: str
    family: str
    network: str
    network_dim: int
    network_alpha: float
    steps: int
    seed: int
    checkpoint_key: str
    gpu_ids: list[str]
    process_count: int
    command: str
    tensorboard_dir: str
    output_path: str
    created: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    per_rank_batch: int = 1
    gradient_accumulation: int = 1
    effective_batch: int = 1
    learning_rate: float = 1e-4
    notes: str = ""

    def __post_init__(self):
        """Validate invariants on construction."""
        if not self.run_id:
            raise ValueError("run_id must be non-empty")
        if not self.dataset_version:
            raise ValueError("dataset_version must be non-empty")
        if not self.family:
            raise ValueError("family must be non-empty")
        if not self.network:
            raise ValueError("network must be non-empty")
        if self.network_dim <= 0:
            raise ValueError("network_dim must be positive")
        if self.network_alpha <= 0:
            raise ValueError("network_alpha must be positive")
        if self.steps <= 0:
            raise ValueError("steps must be positive")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if not self.checkpoint_key:
            raise ValueError("checkpoint_key must be non-empty")
        if not self.gpu_ids:
            raise ValueError("gpu_ids must be non-empty")
        if self.process_count <= 0:
            raise ValueError("process_count must be positive")
        if not self.command:
            raise ValueError("command must be non-empty")
        if not self.tensorboard_dir:
            raise ValueError("tensorboard_dir must be non-empty")
        if not self.output_path:
            raise ValueError("output_path must be non-empty")
        if self.per_rank_batch <= 0:
            raise ValueError("per_rank_batch must be positive")
        if self.gradient_accumulation <= 0:
            raise ValueError("gradient_accumulation must be positive")
        if self.effective_batch <= 0:
            raise ValueError("effective_batch must be positive")
        if self.learning_rate <= 0:
            raise ValueError("learning_rate must be positive")

        # Validate that effective_batch matches the computed value
        computed_effective = self.per_rank_batch * self.gradient_accumulation * self.process_count
        if self.effective_batch != computed_effective:
            raise ValueError(
                f"effective_batch ({self.effective_batch}) does not match "
                f"per_rank_batch ({self.per_rank_batch}) * "
                f"gradient_accumulation ({self.gradient_accumulation}) * "
                f"process_count ({self.process_count}) = {computed_effective}"
            )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)

    def to_json(self) -> str:
        """Return a JSON string representation."""
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunRecord:
        """Create a RunRecord from a dictionary."""
        return cls(**data)

    @classmethod
    def from_json(cls, json_str: str) -> RunRecord:
        """Create a RunRecord from a JSON string."""
        return cls.from_dict(json.loads(json_str))

    def write_json(self, path: str) -> None:
        """Write the run record to a JSON file."""
        with Path(path).open("w", encoding="utf-8") as f:
            f.write(self.to_json())
            f.write("\n")

    @classmethod
    def read_json(cls, path: str) -> RunRecord:
        """Read a RunRecord from a JSON file."""
        with Path(path).open(encoding="utf-8") as f:
            return cls.from_json(f.read())
