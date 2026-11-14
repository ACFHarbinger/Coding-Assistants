"""Training run record and metrics parsing for LoRA training (§6.6 interface).

This package provides:
- RunRecord: dataclass for training run records
- metrics: parsers for kohya/Accelerate log lines into structured JSONL

Usage:
    from game.tools.art.lora_training.train.run_record import RunRecord
    from game.tools.art.lora_training.train.metrics import parse_file, write_jsonl

The spike record template is in game/docs/experiments/EXP-007-ddp-spike.md
for the owner to fill when they run the DDP spike.
"""

from .metrics import (
    FIXTURE_LINES,
    LogParseError,
    parse_file,
    parse_line,
    parse_lines,
    parse_stream,
    read_jsonl,
    write_jsonl,
)
from .run_record import RunRecord

__all__ = [
    "RunRecord",
    "LogParseError",
    "FIXTURE_LINES",
    "parse_line",
    "parse_lines",
    "parse_file",
    "parse_stream",
    "write_jsonl",
    "read_jsonl",
]
