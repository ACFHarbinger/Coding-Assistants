"""Tests for rogue_play_pipeline.gpu (inventory, leases, heartbeats, placement)."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace

from rogue_play_pipeline import config
from rogue_play_pipeline.gpu import (
    GPUS_ROUTE,
    MIXED_WARNING,
    NVIDIA_SMI_QUERY,
    GpuInventoryError,
    LeaseError,
    LeasePool,
    LeaseRefused,
    collect,
    devices_from_csv,
    sku_map,
    static_two_card_lock,
)

TWO_CARD_CSV = """\
GPU-ti-a, NVIDIA GeForce RTX 3090 Ti, 24576 MiB
GPU-ti-b, NVIDIA GeForce RTX 3090 Ti, 24576 MiB
"""

FIVE_CARD_CSV = """\
GPU-ti-0, NVIDIA GeForce RTX 3090 Ti, 24576 MiB
GPU-ti-1, NVIDIA GeForce RTX 3090 Ti, 24576 MiB
GPU-ti-2, NVIDIA GeForce RTX 3090 Ti, 24576 MiB
GPU-30-a, NVIDIA GeForce RTX 3090, 24576 MiB
GPU-30-b, NVIDIA GeForce RTX 3090, 24576 MiB
"""


class FakeClock:
    def __init__(self, t: float = 0.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def _pool(csv: str, clock: FakeClock | None = None) -> LeasePool:
    return LeasePool(devices_from_csv(csv), cfg=config.load_gpu(), clock=clock or FakeClock())


class InventoryTests(unittest.TestCase):
    def test_two_and_five_card_sku_map_from_gpu_yaml(self):
        skus = sku_map()
        two = devices_from_csv(TWO_CARD_CSV, skus)
        self.assertEqual([d.uuid for d in two], ["GPU-ti-a", "GPU-ti-b"])
        self.assertEqual({d.sku for d in two}, {"3090-ti"})
        self.assertEqual(two[0].memory_total_mib, 24576)
        self.assertEqual(two[0].index, 0)
        self.assertEqual(two[1].index, 1)

        five = devices_from_csv(FIVE_CARD_CSV, skus)
        self.assertEqual(len(five), 5)
        self.assertEqual([d.sku for d in five], ["3090-ti", "3090-ti", "3090-ti", "3090", "3090"])

    def test_collect_uses_injectable_command_and_runner(self):
        seen = {}

        def runner(command, capture_output, text, check):
            seen["command"] = tuple(command)
            seen["kwargs"] = (capture_output, text, check)
            return SimpleNamespace(returncode=0, stdout=TWO_CARD_CSV, stderr="")

        devices = collect(command=NVIDIA_SMI_QUERY, runner=runner)
        self.assertEqual(seen["command"], NVIDIA_SMI_QUERY)
        self.assertEqual(seen["kwargs"], (True, True, False))
        self.assertEqual(len(devices), 2)

    def test_collect_csv_text_skips_nvidia_smi(self):
        devices = collect(csv_text=TWO_CARD_CSV)
        self.assertEqual(len(devices), 2)

    def test_duplicate_uuid_and_bad_row_rejected(self):
        with self.assertRaises(GpuInventoryError):
            devices_from_csv("GPU-x, NVIDIA GeForce RTX 3090 Ti, 24576 MiB\n"
                             "GPU-x, NVIDIA GeForce RTX 3090, 24576 MiB\n")
        with self.assertRaises(GpuInventoryError):
            devices_from_csv("not-a-row\n")

    def test_item_10_lock_is_a_hook_and_is_not_applied(self):
        five = devices_from_csv(FIVE_CARD_CSV)
        with self.assertRaises(NotImplementedError) as ctx:
            static_two_card_lock(five)
        self.assertIn("§13 item 10", str(ctx.exception))
        pool = _pool(FIVE_CARD_CSV)
        self.assertEqual(len(pool.devices), 5)


class TwoCardLeaseTests(unittest.TestCase):
    def test_grant_homogeneous_pair_and_cuda_visible_devices(self):
        pool = _pool(TWO_CARD_CSV)
        lease = pool.request({"count": 2, "vram_gb": 20, "prefer": "homogeneous"})
        self.assertEqual(lease.device_ids, ("GPU-ti-a", "GPU-ti-b"))
        self.assertEqual(lease.cuda_visible_devices, "GPU-ti-a,GPU-ti-b")
        self.assertEqual(lease.child_environ()["CUDA_VISIBLE_DEVICES"], lease.cuda_visible_devices)
        self.assertTrue(lease.exclusive)
        self.assertEqual(lease.state, "active")
        self.assertEqual(lease.warnings, ())

    def test_second_exclusive_request_refused_with_held_reason(self):
        pool = _pool(TWO_CARD_CSV)
        first = pool.request(count=2, vram_gb=20)
        with self.assertRaises(LeaseRefused) as ctx:
            pool.request(count=1, vram_gb=8)
        self.assertIn("held", ctx.exception.reason)
        self.assertIn(first.lease_id[:8], ctx.exception.reason)
        self.assertIn("GPU-ti-a", ctx.exception.reason)

    def test_release_only_after_process_exited(self):
        pool = _pool(TWO_CARD_CSV)
        lease = pool.request(count=1, vram_gb=10, prefer="ti")
        with self.assertRaises(LeaseError) as ctx:
            pool.release(lease.lease_id)
        self.assertIn("process_exited", str(ctx.exception))
        pool.request(count=1, vram_gb=10)  # the other card is still free
        pool.process_exited(lease.lease_id)
        pool.release(lease.lease_id)
        again = pool.request(count=1, vram_gb=10, prefer="ti")
        self.assertIn(lease.device_ids[0], again.device_ids)

    def test_shared_lease_fits_vram_then_refuses(self):
        pool = _pool(TWO_CARD_CSV)
        a = pool.request(count=1, vram_gb=10, exclusive=False, job_id="tagger-a")
        b = pool.request(count=1, vram_gb=10, exclusive=False, job_id="tagger-b")
        self.assertEqual(a.device_ids, b.device_ids)
        c = pool.request(count=1, vram_gb=10, exclusive=False, job_id="tagger-c")
        d = pool.request(count=1, vram_gb=10, exclusive=False, job_id="tagger-d")
        self.assertEqual(c.device_ids, d.device_ids)
        self.assertNotEqual(a.device_ids, c.device_ids)
        with self.assertRaises(LeaseRefused):
            pool.request(count=1, vram_gb=10, exclusive=False)
        with self.assertRaises(LeaseRefused):
            pool.request(count=1, vram_gb=8, exclusive=True)


class FiveCardPlacementTests(unittest.TestCase):
    def test_prefer_ti_takes_three_and_leaves_3090s(self):
        pool = _pool(FIVE_CARD_CSV)
        train = pool.request(count=3, vram_gb=22, prefer="ti")
        self.assertEqual(len(train.device_ids), 3)
        self.assertTrue(all(d.startswith("GPU-ti-") for d in train.device_ids))
        enrich = pool.request(count=2, vram_gb=8, prefer="3090")
        self.assertEqual(set(enrich.device_ids), {"GPU-30-a", "GPU-30-b"})

    def test_homogeneous_prefers_matching_skus_over_mix(self):
        pool = _pool(FIVE_CARD_CSV)
        lease = pool.request(count=2, vram_gb=20, prefer="homogeneous")
        skus = {d.sku for d in pool.devices if d.uuid in lease.device_ids}
        self.assertEqual(skus, {"3090-ti"})
        self.assertTrue(all(uid.startswith("GPU-ti-") for uid in lease.device_ids))

    def test_mixed_refused_without_flag_warned_with_flag(self):
        pool = _pool(FIVE_CARD_CSV)
        pool.request(count=2, vram_gb=20, prefer="ti")
        pool.request(count=1, vram_gb=20, prefer="ti")
        # One Ti and two 3090s remain: homogeneous count=2 still works on 3090s.
        homog = pool.request(count=2, vram_gb=8, prefer="any", allow_mixed=False)
        self.assertTrue(all(uid.startswith("GPU-30-") for uid in homog.device_ids))
        pool.process_exited(homog.lease_id)
        pool.release(homog.lease_id)

        mixed_pool = _pool(FIVE_CARD_CSV)
        mixed_pool.request(count=2, vram_gb=20, prefer="ti")
        mixed_pool.request(count=1, vram_gb=8, prefer="3090")
        # One Ti + one 3090 free.
        with self.assertRaises(LeaseRefused) as ctx:
            mixed_pool.request(count=2, vram_gb=8, prefer="any", allow_mixed=False)
        self.assertIn("homogeneous only", ctx.exception.reason)
        mixed = mixed_pool.request(count=2, vram_gb=8, prefer="any", allow_mixed=True)
        self.assertIn(MIXED_WARNING, mixed.warnings)
        skus = {d.sku for d in mixed_pool.devices if d.uuid in mixed.device_ids}
        self.assertEqual(skus, {"3090-ti", "3090"})


class HeartbeatAndSnapshotTests(unittest.TestCase):
    def test_stale_heartbeat_still_holds_cards(self):
        clock = FakeClock()
        pool = _pool(TWO_CARD_CSV, clock=clock)
        lease = pool.request(count=2, vram_gb=20, job_id="train")
        clock.advance(59)
        pool.heartbeat(lease.lease_id)
        self.assertEqual(lease.state, "active")
        clock.advance(60)
        with self.assertRaises(LeaseRefused) as ctx:
            pool.request(count=1, vram_gb=8)
        self.assertIn("stale", ctx.exception.reason)
        self.assertEqual(lease.state, "stale")
        snap = pool.snapshot()
        self.assertEqual({row["state"] for row in snap["devices"]}, {"stale"})
        pool.heartbeat(lease.lease_id)
        self.assertEqual(lease.state, "active")
        pool.process_exited(lease.lease_id)
        pool.release(lease.lease_id)
        freed = pool.request(count=2, vram_gb=20)
        self.assertEqual(freed.state, "active")

    def test_stale_shared_holder_blocks_device_until_exit_and_release(self):
        clock = FakeClock()
        pool = _pool(TWO_CARD_CSV.splitlines()[0] + "\n", clock=clock)
        first = pool.request(count=1, vram_gb=8, exclusive=False)
        clock.advance(30)
        active = pool.request(count=1, vram_gb=8, exclusive=False)
        clock.advance(30)
        # The active second holder and 8 GiB spare do not clear the stale first holder.
        with self.assertRaises(LeaseRefused) as ctx:
            pool.request(count=1, vram_gb=8, exclusive=False)
        self.assertIn("stale", ctx.exception.reason)
        with self.assertRaises(LeaseError):
            pool.release(first.lease_id)
        pool.process_exited(first.lease_id)
        with self.assertRaises(LeaseRefused):
            pool.request(count=1, vram_gb=8, exclusive=False)
        pool.release(first.lease_id)
        again = pool.request(count=1, vram_gb=8, exclusive=False)
        self.assertEqual(again.device_ids, active.device_ids)

    def test_snapshot_is_json_get_gpus_shape(self):
        clock = FakeClock(10.0)
        pool = _pool(FIVE_CARD_CSV, clock=clock)
        lease = pool.request(count=2, vram_gb=20, prefer="ti", job_id="c1-ddp")
        body = pool.snapshot()
        json.dumps(body)
        self.assertEqual(body["route"], GPUS_ROUTE)
        self.assertEqual(body["visible"], 5)
        self.assertEqual(len(body["devices"]), 5)
        self.assertEqual(body["heartbeat"]["stale_after_s"], 60)
        leased = [row for row in body["devices"] if row["lease_id"] == lease.lease_id]
        self.assertEqual(len(leased), 2)
        self.assertEqual({row["state"] for row in leased}, {"active"})
        self.assertEqual(body["leases"][0]["cuda_visible_devices"], lease.cuda_visible_devices)
        self.assertEqual(body["leases"][0]["job_id"], "c1-ddp")
        free = [row for row in body["devices"] if row["state"] == "free"]
        self.assertEqual(len(free), 3)


if __name__ == "__main__":
    unittest.main()
