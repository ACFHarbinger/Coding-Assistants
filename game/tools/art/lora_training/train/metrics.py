"""Parse kohya/Accelerate training log lines into structured JSONL metrics.

This module provides line parsers for kohya-ss sdxl_train_network.py
and Accelerate DDP training logs, outputting structured records in the
format: {run_id, step, key, value, ts, gpu_id}

The parsers handle:
- kohya: loss, lr, epoch/step progress, timing
- Accelerate: rank-specific info, gradient norms, etc.
- Common patterns: speed, ETA, memory usage

Example log lines:
  - kohya: "step=100 loss=0.5000 lr=1e-4 epoch=1/10"
  - Accelerate: "[rank0] step=100 loss=0.5000"
  - Common: "100%|████| 100/100 [00:05<00:00, 10.00it/s]"
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

# Timestamp format: ISO 8601 with Z suffix for UTC
_TIMESTAMP_FMT = "%Y-%m-%dT%H:%M:%S.%fZ"

# kohya-ss sdxl_train_network.py patterns
# Main training step: "step=100 loss=0.5000 lr=1e-4"
_KOHYA_STEP_RE = re.compile(
    r"step=(?P<step>\d+)"
    r"(?:\s+loss=(?P<loss>\S+))?"
    r"(?:\s+lr=(?P<lr>\S+))?"
    r"(?:\s+epoch=(?P<epoch>\S+))?"
)

# Accelerate DDP patterns
# "[rank0] step=100 loss=0.5000 lr=1e-4"
_ACCELERATE_RANK_RE = re.compile(
    r"\[rank(?P<rank>\d+)\]\s*"
    r"step=(?P<step>\d+)"
    r"(?:\s+loss=(?P<loss>\S+))?"
    r"(?:\s+lr=(?P<lr>\S+))?"
)

# tqdm progress bar patterns
# "100%|████| 100/100 [00:05<00:00, 10.00it/s]"
_TQDM_RE = re.compile(
    r"(?P<percent>\d+)%"
    r"\|[^|]*\|"
    r"\s*(?P<current>\d+)/(?P<total>\d+)"
    r"\s*\[(?P<elapsed>[^<]+)<(?P<eta>[^\]]+)"
    r"(?:\s*,\s*(?P<rate>[^\]]+))?\]"
)

# Memory usage pattern: "Memory: 20480MiB / 24576MiB"
_MEMORY_RE = re.compile(r"Memory:\s*(?P<used>\d+)MiB\s*/\s*(?P<total>\d+)MiB")

# Gradient norm pattern: "Grad norm: 1.2345"
_GRAD_NORM_RE = re.compile(r"Grad norm:\s*(?P<grad_norm>\S+)")


class LogParseError(Exception):
    """Raised when a log line cannot be parsed."""

    pass


def _make_timestamp() -> str:
    """Generate current UTC timestamp."""
    return datetime.utcnow().strftime(_TIMESTAMP_FMT)


def _float_value(value: str | None) -> float | None:
    """Safely convert a string to float, or return None."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _int_value(value: str | None) -> int | None:
    """Safely convert a string to int, or return None."""
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _parse_kohya_step(line: str) -> dict[str, Any] | None:
    """Parse a kohya-ss step line.

    Returns a dict with keys: step, loss, lr, epoch (all optional except step).
    """
    match = _KOHYA_STEP_RE.search(line)
    if not match:
        return None

    result: dict[str, Any] = {
        "step": _int_value(match.group("step")),
    }
    if match.group("loss"):
        result["loss"] = _float_value(match.group("loss"))
    if match.group("lr"):
        result["lr"] = _float_value(match.group("lr"))
    if match.group("epoch"):
        result["epoch"] = match.group("epoch")

    return result


def _parse_accelerate_step(line: str) -> dict[str, Any] | None:
    """Parse an Accelerate DDP step line.

    Returns a dict with keys: rank, step, loss, lr (step and rank are required).
    """
    match = _ACCELERATE_RANK_RE.search(line)
    if not match:
        return None

    result: dict[str, Any] = {
        "rank": _int_value(match.group("rank")),
        "step": _int_value(match.group("step")),
    }
    if match.group("loss"):
        result["loss"] = _float_value(match.group("loss"))
    if match.group("lr"):
        result["lr"] = _float_value(match.group("lr"))

    return result


def _parse_tqdm(line: str) -> dict[str, Any] | None:
    """Parse a tqdm progress bar line.

    Returns a dict with keys: percent, current, total, elapsed, eta, rate.
    """
    match = _TQDM_RE.search(line)
    if not match:
        return None

    return {
        "percent": _int_value(match.group("percent")),
        "current": _int_value(match.group("current")),
        "total": _int_value(match.group("total")),
        "elapsed": match.group("elapsed"),
        "eta": match.group("eta"),
        "rate": match.group("rate"),
    }


def _parse_memory(line: str) -> dict[str, Any] | None:
    """Parse a memory usage line.

    Returns a dict with keys: memory_used_mib, memory_total_mib.
    """
    match = _MEMORY_RE.search(line)
    if not match:
        return None

    return {
        "memory_used_mib": _int_value(match.group("used")),
        "memory_total_mib": _int_value(match.group("total")),
    }


def _parse_grad_norm(line: str) -> dict[str, Any] | None:
    """Parse a gradient norm line.

    Returns a dict with keys: grad_norm.
    """
    match = _GRAD_NORM_RE.search(line)
    if not match:
        return None

    return {"grad_norm": _float_value(match.group("grad_norm"))}


# Parser registry: list of (name, regex_pattern, parse_function, gpu_id_extractor)
# Order matters: try accelerate first (more specific with [rankN] prefix),
# then kohya (without prefix), then other patterns
_PARSERS = [
    (
        "accelerate_step",
        _ACCELERATE_RANK_RE,
        _parse_accelerate_step,
        lambda m: f"rank{m.group('rank')}",
    ),
    ("kohya_step", _KOHYA_STEP_RE, _parse_kohya_step, lambda m: None),
    ("tqdm", _TQDM_RE, _parse_tqdm, lambda m: None),
    ("memory", _MEMORY_RE, _parse_memory, lambda m: None),
    ("grad_norm", _GRAD_NORM_RE, _parse_grad_norm, lambda m: None),
]


def parse_line(line: str, run_id: str = "", default_gpu_id: str = "") -> list[dict[str, Any]]:
    """Parse a single log line into zero or more metric records.

    Each record is a dict with keys: run_id, step, key, value, ts, gpu_id.

    The parsers are tried in order, and the first matching parser is used.
    This prevents duplicate records from lines that might match multiple patterns.

    Args:
        line: The log line to parse.
        run_id: Optional run identifier to include in all records.
        default_gpu_id: Default GPU identifier if none extracted from the line.

    Returns:
        List of metric record dicts.
    """
    results: list[dict[str, Any]] = []
    timestamp = _make_timestamp()

    for _name, pattern, parser, gpu_extractor in _PARSERS:
        match = pattern.search(line)
        if not match:
            continue

        parsed = parser(line)
        if parsed is None:
            continue

        gpu_id = gpu_extractor(match) or default_gpu_id

        # Flatten the parsed dict into individual metric records
        for key, value in parsed.items():
            if value is not None:
                record = {
                    "run_id": run_id,
                    "step": parsed.get("step"),  # Include step from parsed if available
                    "key": key,
                    "value": value,
                    "ts": timestamp,
                    "gpu_id": gpu_id if gpu_id else default_gpu_id,
                }
                results.append(record)

        # If we got results from a parser, stop here to avoid duplicates
        # This is important for lines that might match multiple patterns
        if results:
            break

    return results


def parse_lines(
    lines: list[str], run_id: str = "", default_gpu_id: str = ""
) -> list[dict[str, Any]]:
    """Parse multiple log lines.

    Args:
        lines: List of log lines to parse.
        run_id: Optional run identifier to include in all records.
        default_gpu_id: Default GPU identifier if none extracted from the lines.

    Returns:
        List of all metric record dicts from all lines.
    """
    all_results: list[dict[str, Any]] = []
    for line in lines:
        all_results.extend(parse_line(line, run_id, default_gpu_id))
    return all_results


def parse_stream(
    stream: TextIO, run_id: str = "", default_gpu_id: str = ""
) -> Iterator[dict[str, Any]]:
    """Parse a stream of log lines.

    Args:
        stream: Text file or stream to read from.
        run_id: Optional run identifier to include in all records.
        default_gpu_id: Default GPU identifier if none extracted from the lines.

    Yields:
        Metric record dicts as they are parsed.
    """
    for raw in stream:
        line = raw.rstrip("\n").rstrip("\r")
        yield from parse_line(line, run_id, default_gpu_id)


def parse_file(path: str, run_id: str = "", default_gpu_id: str = "") -> list[dict[str, Any]]:
    """Parse a log file.

    Args:
        path: Path to the log file.
        run_id: Optional run identifier to include in all records.
        default_gpu_id: Default GPU identifier if none extracted from the lines.

    Returns:
        List of all metric record dicts from the file.
    """
    with Path(path).open(encoding="utf-8") as f:
        return list(parse_stream(f, run_id, default_gpu_id))


def write_jsonl(records: list[dict[str, Any]], path: str) -> None:
    """Write a list of metric records to a JSONL file.

    Args:
        records: List of metric record dicts.
        path: Path to the output JSONL file.
    """
    with Path(path).open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, sort_keys=True) + "\n")


def read_jsonl(path: str) -> list[dict[str, Any]]:
    """Read metric records from a JSONL file.

    Args:
        path: Path to the JSONL file.

    Returns:
        List of metric record dicts.
    """
    records: list[dict[str, Any]] = []
    with Path(path).open(encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line:
                records.append(json.loads(line))
    return records


# Fixture for testing: sample log lines that should be parsed
FIXTURE_LINES = [
    "step=100 loss=0.5000 lr=1e-4",
    "[rank0] step=100 loss=0.5000 lr=1e-4",
    "[rank1] step=100 loss=0.4500 lr=1e-4",
    "100%|████| 100/100 [00:05<00:00, 10.00it/s]",
    "Memory: 20480MiB / 24576MiB",
    "Grad norm: 1.2345",
]
