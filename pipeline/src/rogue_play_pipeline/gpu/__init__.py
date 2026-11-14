"""GPU inventory and exclusive lease pool (§3.1).

Inventory is discovered by UUID from ``nvidia-smi`` (injectable; tests use a
fake CSV). :class:`LeasePool` grants device ids and ``CUDA_VISIBLE_DEVICES``,
tracks heartbeats (``active`` / ``stale``), and releases only after
``process_exited``. Homogeneous SKUs are preferred; a mixed 3090 + 3090 Ti
pair needs ``allow_mixed`` and carries a warning.

The static two-card lock is §13 item 10 and is not applied. The HTTP
``GET /gpus`` route lands with the supervisor; :meth:`LeasePool.snapshot`
is that payload.
"""

from __future__ import annotations

from rogue_play_pipeline.gpu.inventory import (
    NVIDIA_SMI_QUERY,
    GpuDevice,
    GpuError,
    GpuInventoryError,
    collect,
    devices_from_csv,
    sku_map,
    static_two_card_lock,
)
from rogue_play_pipeline.gpu.pool import (
    GPUS_ROUTE,
    MIXED_WARNING,
    Lease,
    LeaseError,
    LeasePool,
    LeaseRefused,
)

__all__ = [
    "GPUS_ROUTE",
    "MIXED_WARNING",
    "NVIDIA_SMI_QUERY",
    "GpuDevice",
    "GpuError",
    "GpuInventoryError",
    "Lease",
    "LeaseError",
    "LeasePool",
    "LeaseRefused",
    "collect",
    "devices_from_csv",
    "sku_map",
    "static_two_card_lock",
]
