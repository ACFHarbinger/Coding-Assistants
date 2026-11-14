"""GPU inventory by stable UUID (§3.1).

Devices come from ``nvidia-smi --query-gpu=uuid,name,memory.total`` (command
injectable; tests pass CSV or a fake runner). SKU strings come from
``configs/gpu.yaml``. Driver index order is recorded but never used as identity.

§13 item 10 (static two-card lock versus auto-scale to five) is an open owner
decision. :func:`static_two_card_lock` is the hook; the pool does not call it
and uses every visible card.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from rogue_play_pipeline import config

NVIDIA_SMI_QUERY: tuple[str, ...] = (
    "nvidia-smi",
    "--query-gpu=uuid,name,memory.total",
    "--format=csv,noheader",
)

_MEM = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(MiB|GiB|MB|GB)?\s*$", re.IGNORECASE)

# nvidia-smi CSV uses a space after each comma.
_Runner = Callable[..., Any]


class GpuError(Exception):
    """Base error for inventory and lease failures."""


class GpuInventoryError(GpuError, RuntimeError):
    """nvidia-smi failed or a row could not be parsed."""


@dataclass(frozen=True)
class GpuDevice:
    uuid: str
    name: str
    memory_total_mib: int
    sku: str | None
    index: int

    @property
    def memory_total_gb(self) -> float:
        return self.memory_total_mib / 1024.0

    @property
    def group_key(self) -> str:
        """Homogeneous grouping: mapped SKU, else the board name."""
        return self.sku if self.sku is not None else f"name:{self.name}"


def sku_map(cfg: Mapping[str, Any] | None = None) -> dict[str, str]:
    cfg = dict(cfg) if cfg is not None else config.load_gpu()
    raw = cfg.get("skus") or {}
    if not isinstance(raw, Mapping):
        raise GpuInventoryError("gpu.yaml: skus must be a mapping of nvidia-smi name to SKU")
    return {str(name): str(sku) for name, sku in raw.items()}


def parse_memory_mib(text: str) -> int:
    match = _MEM.match(text.strip())
    if match is None:
        raise GpuInventoryError(f"unrecognised memory.total {text!r}")
    value = float(match.group(1))
    unit = (match.group(2) or "MiB").lower()
    if unit in ("gib", "gb"):
        return int(value * 1024)
    return int(value)


def devices_from_csv(
    text: str,
    skus: Mapping[str, str] | None = None,
    *,
    cfg: Mapping[str, Any] | None = None,
) -> list[GpuDevice]:
    """Parse ``csv,noheader`` nvidia-smi output into :class:`GpuDevice` rows."""
    mapping = dict(skus) if skus is not None else sku_map(cfg)
    devices: list[GpuDevice] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("uuid"):
            continue
        uuid, name, memory = _split_csv_row(line)
        devices.append(
            GpuDevice(
                uuid=uuid,
                name=name,
                memory_total_mib=parse_memory_mib(memory),
                sku=mapping.get(name),
                index=len(devices),
            )
        )
    seen: set[str] = set()
    for device in devices:
        if device.uuid in seen:
            raise GpuInventoryError(f"duplicate GPU uuid {device.uuid}")
        seen.add(device.uuid)
    return devices


def collect(
    *,
    csv_text: str | None = None,
    command: Sequence[str] = NVIDIA_SMI_QUERY,
    runner: _Runner | None = None,
    skus: Mapping[str, str] | None = None,
    cfg: Mapping[str, Any] | None = None,
) -> list[GpuDevice]:
    """Return the visible inventory. Tests inject ``csv_text`` or ``runner``."""
    if csv_text is None:
        csv_text = _run_query(command, runner)
    return devices_from_csv(csv_text, skus, cfg=cfg)


def static_two_card_lock(devices: Sequence[GpuDevice]) -> list[GpuDevice]:
    """Hook for the open owner decision §13 item 10. Not applied by the pool."""
    raise NotImplementedError(
        "§13 item 10 is an open owner decision: static two-card lock versus "
        "the written five-card placement rules; the lease pool uses every "
        "visible card and does not apply a lock"
    )


def _split_csv_row(line: str) -> tuple[str, str, str]:
    try:
        uuid, rest = line.split(",", 1)
        name, memory = rest.rsplit(",", 1)
    except ValueError as exc:
        raise GpuInventoryError(f"expected uuid,name,memory.total in {line!r}") from exc
    uuid, name, memory = uuid.strip(), name.strip(), memory.strip()
    if not uuid or not name or not memory:
        raise GpuInventoryError(f"empty field in {line!r}")
    return uuid, name, memory


def _run_query(command: Sequence[str], runner: _Runner | None) -> str:
    run = runner if runner is not None else subprocess.run
    try:
        result = run(list(command), capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise GpuInventoryError(f"{command[0]}: not found") from exc
    stdout = getattr(result, "stdout", "") or ""
    stderr = getattr(result, "stderr", "") or ""
    code = getattr(result, "returncode", 1)
    if code != 0:
        detail = stderr.strip() or stdout.strip() or f"exit {code}"
        raise GpuInventoryError(f"{' '.join(command)}: {detail}")
    return stdout
