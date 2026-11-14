"""Exclusive GPU lease pool with heartbeats and homogeneous placement (§3.1, §8).

A job calls :meth:`LeasePool.request` with ``{count, vram_gb, prefer,
exclusive, allow_mixed}``. The grant is device UUIDs plus a
``CUDA_VISIBLE_DEVICES`` string. Heartbeats keep a lease ``active``; a missed
window marks it ``stale``. Cards stay held until :meth:`process_exited` then
:meth:`release`. A second job is never placed on cards a stale lease still
holds.

``GET /gpus`` (desk; the HTTP route lands with the supervisor) returns
:meth:`LeasePool.snapshot`.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from rogue_play_pipeline import config
from rogue_play_pipeline.gpu.inventory import GpuDevice, GpuError, collect

PREFER_VALUES = ("ti", "3090-ti", "3090", "homogeneous", "any")
PREFER_ALIASES = {"ti": "3090-ti", "3090-ti": "3090-ti", "3090": "3090"}
MIXED_WARNING = (
    "mixed 3090 + 3090 Ti: VRAM matches (24 GB), step time follows the slower card"
)

# JSON object returned by GET /gpus once the supervisor mounts this snapshot.
GPUS_ROUTE = "GET /gpus"


class LeaseError(GpuError, RuntimeError):
    """A lease id is unknown, or release ran before the process group exited."""


class LeaseRefused(GpuError, RuntimeError):
    """The request cannot be placed on currently visible, unheld cards."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class Lease:
    lease_id: str
    device_ids: tuple[str, ...]
    indices: tuple[int, ...]
    cuda_visible_devices: str
    exclusive: bool
    allow_mixed: bool
    vram_gb: float
    prefer: str
    job_id: str | None
    granted_at: float
    last_heartbeat: float
    state: str = "active"
    process_exited: bool = False
    warnings: tuple[str, ...] = ()
    reserved_per_device_gb: dict[str, float] = field(default_factory=dict)

    def child_environ(self) -> dict[str, str]:
        return {"CUDA_VISIBLE_DEVICES": self.cuda_visible_devices}


class LeasePool:
    """In-process supervisor over whatever cards :func:`collect` last returned."""

    def __init__(
        self,
        devices: Sequence[GpuDevice] | None = None,
        *,
        cfg: Mapping[str, Any] | None = None,
        clock: Callable[[], float] | None = None,
        query: Callable[[], Sequence[GpuDevice]] | None = None,
    ) -> None:
        self._cfg = dict(cfg) if cfg is not None else config.load_gpu()
        self._clock = clock if clock is not None else time.monotonic
        self._query = query
        self._leases: dict[str, Lease] = {}
        self._held: dict[str, list[str]] = {}
        if devices is not None:
            self._devices = list(devices)
        elif query is not None:
            self._devices = list(query())
        else:
            self._devices = collect(cfg=self._cfg)

    @property
    def devices(self) -> tuple[GpuDevice, ...]:
        return tuple(self._devices)

    def refresh(self, devices: Sequence[GpuDevice] | None = None) -> tuple[GpuDevice, ...]:
        """Re-read inventory. New cards join; leases stay on UUIDs they already hold."""
        if devices is not None:
            self._devices = list(devices)
        elif self._query is not None:
            self._devices = list(self._query())
        else:
            self._devices = collect(cfg=self._cfg)
        self._refresh_states()
        return self.devices

    def request(self, spec: Mapping[str, Any] | None = None, **kwargs: Any) -> Lease:
        data = {**(spec or {}), **kwargs}
        count = data.get("count")
        vram_gb = data.get("vram_gb")
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            raise LeaseRefused("count must be a positive integer")
        if not _is_positive_number(vram_gb):
            raise LeaseRefused("vram_gb must be a positive number")
        vram_gb = float(vram_gb)
        prefer = _normalise_prefer(data.get("prefer", "any"))
        placement = self._cfg.get("placement") or {}
        exclusive = data.get("exclusive")
        if exclusive is None:
            exclusive = bool(placement.get("exclusive_default", True))
        if not isinstance(exclusive, bool):
            raise LeaseRefused("exclusive must be true or false")
        allow_mixed = data.get("allow_mixed")
        if allow_mixed is None:
            allow_mixed = bool(placement.get("allow_mixed_default", False))
        if not isinstance(allow_mixed, bool):
            raise LeaseRefused("allow_mixed must be true or false")
        job_id = data.get("job_id")
        if job_id is not None:
            job_id = str(job_id)

        self._refresh_states()
        chosen, warnings = self._place(count, vram_gb, prefer, exclusive, allow_mixed)
        now = self._clock()
        lease_id = uuid.uuid4().hex
        device_ids = tuple(d.uuid for d in chosen)
        indices = tuple(d.index for d in chosen)
        lease = Lease(
            lease_id=lease_id,
            device_ids=device_ids,
            indices=indices,
            cuda_visible_devices=",".join(device_ids),
            exclusive=exclusive,
            allow_mixed=allow_mixed,
            vram_gb=vram_gb,
            prefer=prefer,
            job_id=job_id,
            granted_at=now,
            last_heartbeat=now,
            warnings=tuple(warnings),
            reserved_per_device_gb={d.uuid: vram_gb for d in chosen},
        )
        self._leases[lease_id] = lease
        for device in chosen:
            self._held.setdefault(device.uuid, []).append(lease_id)
        return lease

    def heartbeat(self, lease_id: str) -> Lease:
        lease = self._require(lease_id)
        lease.last_heartbeat = self._clock()
        lease.state = "active"
        return lease

    def process_exited(self, lease_id: str) -> Lease:
        lease = self._require(lease_id)
        lease.process_exited = True
        return lease

    def release(self, lease_id: str) -> Lease:
        """Drop the lease. Refuses until :meth:`process_exited` has been recorded."""
        lease = self._require(lease_id)
        if not lease.process_exited:
            raise LeaseError(
                f"lease {lease_id}: release only after process_exited "
                "(cards stay held while the process group may still be alive)"
            )
        for device_id in lease.device_ids:
            holders = self._held.get(device_id, [])
            self._held[device_id] = [lid for lid in holders if lid != lease_id]
            if not self._held[device_id]:
                self._held.pop(device_id, None)
        self._leases.pop(lease_id, None)
        return lease

    def snapshot(self) -> dict[str, Any]:
        """JSON-serialisable ``GET /gpus`` body: visible devices and live leases."""
        self._refresh_states()
        now = self._clock()
        heartbeat = self._cfg.get("heartbeat") or {}
        devices = []
        for device in self._devices:
            holders = [self._leases[lid] for lid in self._held.get(device.uuid, [])]
            primary = holders[0] if holders else None
            devices.append(
                {
                    "uuid": device.uuid,
                    "name": device.name,
                    "sku": device.sku,
                    "memory_total_mib": device.memory_total_mib,
                    "index": device.index,
                    "lease_id": primary.lease_id if primary else None,
                    "job_id": primary.job_id if primary else None,
                    "state": primary.state if primary else "free",
                    "reserved_vram_gb": round(self._reserved_gb(device.uuid), 4),
                    "lease_age_s": (now - primary.granted_at) if primary else None,
                }
            )
        leases = [
            {
                "lease_id": lease.lease_id,
                "job_id": lease.job_id,
                "device_ids": list(lease.device_ids),
                "indices": list(lease.indices),
                "cuda_visible_devices": lease.cuda_visible_devices,
                "exclusive": lease.exclusive,
                "allow_mixed": lease.allow_mixed,
                "vram_gb": lease.vram_gb,
                "prefer": lease.prefer,
                "state": lease.state,
                "warnings": list(lease.warnings),
                "age_s": now - lease.granted_at,
                "process_exited": lease.process_exited,
            }
            for lease in self._leases.values()
        ]
        return {
            "route": GPUS_ROUTE,
            "visible": len(self._devices),
            "devices": devices,
            "leases": leases,
            "heartbeat": {
                "interval_s": heartbeat.get("interval_s", 15),
                "stale_after_s": heartbeat.get("stale_after_s", 60),
            },
        }

    def _place(
        self,
        count: int,
        vram_gb: float,
        prefer: str,
        exclusive: bool,
        allow_mixed: bool,
    ) -> tuple[list[GpuDevice], list[str]]:
        candidates = [d for d in self._devices if self._can_place(d, vram_gb, exclusive)]
        if prefer in PREFER_ALIASES:
            sku = PREFER_ALIASES[prefer]
            candidates = [d for d in candidates if d.sku == sku]
        groups = _group(candidates)
        homogeneous = self._pick_homogeneous(groups, count, prefer)
        if homogeneous is not None:
            return homogeneous[:count], []
        may_mix = allow_mixed and prefer == "any"
        if may_mix and len(candidates) >= count:
            chosen = self._priority_order(candidates)[:count]
            warning = MIXED_WARNING if len({d.group_key for d in chosen}) > 1 else None
            return chosen, [warning] if warning else []
        raise LeaseRefused(self._refuse_reason(count, prefer, allow_mixed, exclusive, vram_gb))

    def _pick_homogeneous(
        self, groups: dict[str, list[GpuDevice]], count: int, prefer: str
    ) -> list[GpuDevice] | None:
        if prefer in PREFER_ALIASES:
            key = PREFER_ALIASES[prefer]
            pool = groups.get(key, [])
            return pool if len(pool) >= count else None
        ranked = []
        for key, members in groups.items():
            if len(members) >= count:
                ranked.append((self._sku_rank(key), -len(members), key, members))
        if not ranked:
            return None
        ranked.sort()
        return ranked[0][3]

    def _sku_rank(self, key: str) -> int:
        placement = self._cfg.get("placement") or {}
        order = [
            str(placement.get("prefer_for_training") or "3090-ti"),
            str(placement.get("prefer_for_enrich") or "3090"),
        ]
        try:
            return order.index(key)
        except ValueError:
            return len(order)

    def _priority_order(self, devices: Sequence[GpuDevice]) -> list[GpuDevice]:
        return sorted(devices, key=lambda d: (self._sku_rank(d.group_key), d.index))

    def _can_place(self, device: GpuDevice, vram_gb: float, exclusive: bool) -> bool:
        if device.memory_total_gb + 1e-9 < vram_gb:
            return False
        holders = self._held.get(device.uuid) or []
        if exclusive:
            return not holders
        if any(self._leases[lid].exclusive or self._leases[lid].state == "stale"
               for lid in holders):
            return False
        remaining = device.memory_total_gb - self._reserved_gb(device.uuid)
        return remaining + 1e-9 >= vram_gb

    def _reserved_gb(self, device_uuid: str) -> float:
        total = 0.0
        for lid in self._held.get(device_uuid, []):
            lease = self._leases[lid]
            if lease.exclusive:
                device = next((d for d in self._devices if d.uuid == device_uuid), None)
                return device.memory_total_gb if device is not None else lease.vram_gb
            total += lease.vram_gb
        return total

    def _refuse_reason(
        self, count: int, prefer: str, allow_mixed: bool, exclusive: bool, vram_gb: float
    ) -> str:
        held = []
        for device in self._devices:
            lids = self._held.get(device.uuid) or []
            if not lids:
                continue
            parts = []
            for lid in lids:
                lease = self._leases[lid]
                parts.append(f"{lid[:8]}:{lease.state}")
            held.append(f"{device.uuid} ({device.sku or device.name}; {','.join(parts)})")
        held_txt = "; ".join(held) if held else "none"
        mix = "mixed allowed" if allow_mixed else "homogeneous only"
        kind = "exclusive" if exclusive else "shared"
        return (
            f"refused {kind} request count={count} vram_gb={vram_gb} prefer={prefer} "
            f"({mix}); visible={len(self._devices)}; held: {held_txt}"
        )

    def _refresh_states(self) -> None:
        now = self._clock()
        stale_after = float((self._cfg.get("heartbeat") or {}).get("stale_after_s") or 60)
        for lease in self._leases.values():
            if now - lease.last_heartbeat >= stale_after:
                lease.state = "stale"
            else:
                lease.state = "active"

    def _require(self, lease_id: str) -> Lease:
        lease = self._leases.get(lease_id)
        if lease is None:
            raise LeaseError(f"unknown lease {lease_id}")
        return lease


def _group(devices: Sequence[GpuDevice]) -> dict[str, list[GpuDevice]]:
    groups: dict[str, list[GpuDevice]] = {}
    for device in devices:
        groups.setdefault(device.group_key, []).append(device)
    return groups


def _normalise_prefer(value: Any) -> str:
    if value is None:
        return "any"
    prefer = str(value).strip().lower()
    if prefer == "ti":
        return "ti"
    if prefer in PREFER_VALUES:
        return prefer
    raise LeaseRefused(
        f"prefer must be one of {', '.join(PREFER_VALUES)} (got {value!r})"
    )


def _is_positive_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and float(value) > 0.0
    )
