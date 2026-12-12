"""``system_snapshot``: the pure GPU parsing (ported Rust tests), a fake ``/proc`` tree read
exactly, and the real host's snapshot checked for shape and field types only. ``nvidia-smi`` is
never run: the runner is a fake."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import system
from src.agents.providers.deps import Ran
from src.agents.store import open_hub
from src.agents.store.harness_sessions import list_harness_sessions

MIB = system.MIB


def runner(ran: Ran | None = None, error: OSError | None = None):  # noqa: ANN201
    calls = []

    def run(argv, **kwargs):  # noqa: ANN001, ANN202
        calls.append((list(argv), kwargs))
        if error is not None:
            raise error
        return ran

    run.calls = calls  # type: ignore[attr-defined]
    return run


class GpuParseTest(unittest.TestCase):
    def test_parses_a_two_gpu_csv_with_byte_math(self) -> None:
        gpus = system.parse_gpu_csv("0, NVIDIA GeForce RTX 4070, 12, 1024, 12282\n"
                                    "1, NVIDIA GeForce RTX 4070, 0, 512, 12282\n")
        self.assertEqual(gpus, [
            {"index": 0, "name": "NVIDIA GeForce RTX 4070", "usage_percent": 12.0,
             "mem_used_bytes": 1024 * MIB, "mem_total_bytes": 12282 * MIB},
            {"index": 1, "name": "NVIDIA GeForce RTX 4070", "usage_percent": 0.0,
             "mem_used_bytes": 512 * MIB, "mem_total_bytes": 12282 * MIB},
        ])

    def test_gpu_names_containing_commas_survive(self) -> None:
        gpus = system.parse_gpu_csv("0, Some, Fancy GPU XL, 42, 100, 200\n")
        self.assertEqual([(g["name"], g["mem_used_bytes"], g["mem_total_bytes"]) for g in gpus],
                         [("Some, Fancy GPU XL", 100 * MIB, 200 * MIB)])

    def test_malformed_gpu_lines_are_skipped_not_fatal(self) -> None:
        gpus = system.parse_gpu_csv("\n   \n0, Good GPU, 5, 10, 100\nshort, line\n"
                                    "1, Bad Percent, 101, 10, 100\n2, , 5, 10, 100\n")
        self.assertEqual([g["name"] for g in gpus], ["Good GPU"])

    def test_mib_conversion_rejects_garbage(self) -> None:
        self.assertEqual(system.mib_to_bytes(1.0), MIB)
        self.assertEqual(system.mib_to_bytes(0.0), 0)
        self.assertEqual(system.mib_to_bytes(-3.0), 0)
        self.assertEqual(system.mib_to_bytes(float("nan")), 0)
        self.assertEqual(system.mib_to_bytes(float("inf")), 0)

    def test_f32_readings_print_as_serde_prints_them(self) -> None:
        self.assertEqual(system.f32(33.3), 33.3)
        self.assertEqual(system.f32(0.1 + 0.2), 0.3)
        self.assertEqual(system.parse_gpu_line("0, G, 33.3, 8192.3, 1")["mem_used_bytes"],
                         round(8192.2998046875 * MIB))  # the reading is an f32 first

    def test_f32_rounds_to_nearest_near_its_maximum(self) -> None:
        # "3.40282350e38".parse::<f32>() is f32::MAX; "3.5e38" overflows to inf (0 bytes).
        self.assertEqual(system.f32_value(3.40282350e38), 3.4028234663852886e38)
        self.assertEqual(system.parse_gpu_line("0, X, 1, 3.40282350e38, 3.5e38")["mem_total_bytes"], 0)
        self.assertEqual(system.parse_gpu_line("0, X, 1, 3e38, 1")["mem_used_bytes"], 2**64 - 1)

    def test_nvidia_status_degrades_honestly(self) -> None:
        missing = system.nvidia_status(runner(error=FileNotFoundError(2, "No such file or directory")))
        self.assertEqual(missing, {"available": False, "gpus": [], "detail":
                                   "nvidia-smi not found (No such file or directory (os error 2)); "
                                   "GPU telemetry needs an NVIDIA host"})
        self.assertEqual(system.nvidia_status(runner(Ran([], None, "", True)))["detail"], "nvidia-smi timed out")
        failed = system.nvidia_status(runner(Ran([], 9, "  " + "x" * 300 + "\n", False)))
        self.assertEqual(failed["detail"], "nvidia-smi failed: " + "x" * 200)
        empty = system.nvidia_status(runner(Ran(["", "junk"], 0, "", False)))
        self.assertEqual(empty["detail"], "nvidia-smi answered but reported no GPUs")
        run = runner(Ran(["0, G, 5, 1, 2"], 0, "", False))
        self.assertEqual(system.nvidia_status(run)["available"], True)
        self.assertEqual(run.calls[0][0], system.NVIDIA_ARGV)
        self.assertEqual(run.calls[0][1]["timeout"], 8.0)


class FakeProcTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.proc = self.root / "proc"
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.root / "ca")})  # the sampler writes here
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sampled: list[tuple[Path, int]] = []
        sys_cpu = self.root / "sys/devices/system/cpu/cpu0/cpufreq"
        sys_cpu.mkdir(parents=True)
        (sys_cpu / "scaling_cur_freq").write_text("3400000\n")
        for pid, comm, ticks in ((10, "kimi", 50), (11, "busy (x)", 400), (12, "idle", 0)):
            (self.proc / str(pid)).mkdir(parents=True)
            (self.proc / str(pid) / "stat").write_text(
                f"{pid} ({comm}) S 1 1 1 0 -1 0 0 0 0 0 {ticks} 0 0 0 20 0 1 0 1 100 3 0\n")
        self.write_stat(0)
        (self.proc / "meminfo").write_text("MemTotal: 4000 kB\nMemAvailable: 1000 kB\n"
                                           "SwapTotal: 200 kB\nSwapFree: 50 kB\n")
        (self.proc / "cpuinfo").write_text("processor : 0\ncpu MHz : 1.0\nprocessor : 1\ncpu MHz : 2999.9\n")
        (self.proc / "mounts").write_text(
            "/dev/sda1 / ext4 rw 0 0\nproc /proc proc rw 0 0\ntmpfs /run tmpfs rw 0 0\n"
            "/dev/sdb1 /mnt/with\\040space xfs rw 0 0\n/dev/sdc1 /empty ext4 rw 0 0\n")
        (self.proc / "diskstats").write_text("8 1 sda1 1 0 10 0 1 0 20 0 0 0 0\n")
        system._PREVIOUS.clear()
        self.addCleanup(system._PREVIOUS.clear)

    def write_stat(self, extra: int) -> None:
        (self.proc / "stat").write_text(f"cpu  {100 + extra} 0 0 {300 + extra} 0 0 0 0 0 0\n"
                                        f"cpu0 {50 + extra} 0 0 150 0 0 0 0 0 0\ncpu1 50 0 0 {150 + extra} 0 0 0 0 0 0\n")

    def statvfs(self, path: str) -> os.statvfs_result:
        blocks = {"/": 100, "/mnt/with space": 50, "/empty": 0}[path]
        return os.statvfs_result((4096, 4096, blocks, 10, 7, 0, 0, 0, 0, 255))

    def sources(self, clock: list[float]) -> system.Sources:
        return system.Sources(proc=self.proc, sys=self.root / "sys", statvfs=self.statvfs,
                              run=runner(error=FileNotFoundError(2, "No such file or directory")),
                              managed=lambda: [(10, "kimi", "/w"), (99, "gone", "/x")],
                              clock=lambda: 1_800_000_000.7, monotonic=lambda: clock[0],
                              page_size=4096, clk_tck=100,
                              network=lambda proc, now: self.sampled.append((proc, now)))

    def test_two_snapshots_give_deltas(self) -> None:
        clock = [10.0]
        first = system.system_snapshot(self.sources(clock))
        self.assertEqual(first["fetched_at"], 1_800_000_000)
        self.assertEqual(first["cpu_total_percent"], 25.0)  # since boot on the first read
        self.assertEqual([(c["name"], c["freq_mhz"]) for c in first["cpus"]], [("cpu0", 3400), ("cpu1", 2999)])
        self.assertEqual(first["memory"], {"total_bytes": 4_096_000, "used_bytes": 3_072_000,
                                           "available_bytes": 1_024_000})
        self.assertEqual(first["swap"], {"total_bytes": 204_800, "used_bytes": 153_600})
        self.assertEqual(first["disks"], [
            {"name": "/dev/sda1", "mount_point": "/", "file_system": "ext4", "total_bytes": 409_600,
             "available_bytes": 28_672, "read_bytes_total": 5120, "written_bytes_total": 10_240},
            {"name": "/dev/sdb1", "mount_point": "/mnt/with space", "file_system": "xfs",
             "total_bytes": 204_800, "available_bytes": 28_672, "read_bytes_total": 0, "written_bytes_total": 0},
        ])
        self.assertEqual(first["processes"][0], {"pid": 10, "name": "kimi", "cpu_percent": 0.0,
                                                 "mem_bytes": 12_288, "harness": "kimi", "workspace": "/w"})
        # Ties (every process at 0% on the first read) keep no particular order, as in Rust.
        self.assertEqual(sorted((p["pid"], p["name"]) for p in first["processes"][1:]),
                         [(11, "busy (x)"), (12, "idle")])

        self.write_stat(100)
        (self.proc / "11" / "stat").write_text("11 (busy (x)) R 1 1 1 0 -1 0 0 0 0 0 500 0 0 0 20 0 1 0 1 100 3 0\n")
        clock[0] = 12.0
        second = system.system_snapshot(self.sources(clock))
        self.assertEqual(second["cpu_total_percent"], 50.0)
        self.assertEqual([c["usage_percent"] for c in second["cpus"]], [100.0, 0.0])
        self.assertEqual([(p["pid"], p["cpu_percent"]) for p in second["processes"]],
                         [(10, 0.0), (11, 50.0), (12, 0.0)])  # 100 ticks over 2 s
        self.assertEqual(second["gpu"]["available"], False)
        self.assertEqual(self.sampled, [(self.proc, 1_800_000_000)] * 2)  # once per snapshot

    def test_a_failing_sampler_never_fails_the_snapshot(self) -> None:
        def broken(proc: Path, now: int) -> None:
            raise OSError(28, "No space left on device")

        sources = self.sources([10.0])
        sources.network = broken
        self.assertEqual(system.system_snapshot(sources)["fetched_at"], 1_800_000_000)

    def test_the_default_sampler_records_registered_sessions(self) -> None:
        """T6: Rust's ``collect_snapshot`` samples on every poll; the store's sessions are the targets."""
        from src.agents import net_samples

        fd = self.proc / "10" / "fd"
        fd.mkdir()
        os.symlink("socket:[77]", fd / "3")
        (self.proc / "10" / "net").mkdir()
        (self.proc / "10" / "net" / "tcp").write_text(
            "  sl  local_address rem_address   st\n"
            "   0: 0100007F:1F90 0A00000A:01BB 01 00000000:00000000 00:00000000 00000000  1000 0 77 2\n")
        with open_hub() as hub:
            hub.conn.execute(
                "INSERT INTO harness_session_registrations (harness, workspace, disk_session_id, registered_at,"
                " mode, managed_pid) VALUES ('kimi', '/w', 'd', '2026-01-01T00:00:00Z', 'managed', 10)")
        sources = self.sources([10.0])
        sources.network = None
        system.system_snapshot(sources)
        view = net_samples.network_samples_view(self.root / "ca", 1_800_000_000)
        self.assertEqual([(s["harness"], s["pid"], s["pid_start_time"], [(x["dest_ip"], x["dest_port"])
                                                                         for x in s["samples"]])
                          for s in view["sessions"]], [("kimi", 10, 1, [("10.0.0.10", 443)])])


class HostShapeTest(unittest.TestCase):
    """The real host, as Rust's ``snapshot_reads_sane_values_on_this_host``: shape, not readings."""

    def test_snapshot_shape_on_this_host(self) -> None:
        if not Path("/proc/stat").exists():
            self.skipTest("no /proc on this host")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CA_HOME": tmp}):
            with open_hub() as hub:
                hub.conn.execute(
                    "INSERT INTO harness_session_registrations (harness, workspace, disk_session_id,"
                    " registered_at, managed_pid) VALUES ('kimi', '/w', 'd', '2026-01-01T00:00:00Z', ?)",
                    (os.getpid(),))
                self.assertEqual(list_harness_sessions(hub)[0]["managed_pid"], os.getpid())
            snap = system.system_snapshot(system.Sources(run=runner(Ran([], 1, "no driver", False))))
        self.assertEqual(set(snap), {"fetched_at", "cpu_total_percent", "cpus", "memory", "swap", "disks",
                                     "gpu", "processes"})
        self.assertIsInstance(snap["fetched_at"], int)
        self.assertIsInstance(snap["cpu_total_percent"], float)
        self.assertTrue(snap["cpus"])
        for cpu in snap["cpus"]:
            self.assertEqual((type(cpu["name"]), type(cpu["usage_percent"]), type(cpu["freq_mhz"])),
                             (str, float, int))
        self.assertGreater(snap["memory"]["total_bytes"], 0)
        self.assertLessEqual(snap["memory"]["used_bytes"], snap["memory"]["total_bytes"])
        self.assertTrue(all(d["total_bytes"] > 0 for d in snap["disks"]))
        self.assertEqual([d["mount_point"] for d in snap["disks"]], sorted(d["mount_point"] for d in snap["disks"]))
        self.assertEqual(snap["gpu"], {"available": False, "detail": "nvidia-smi failed: no driver", "gpus": []})
        self.assertEqual((snap["processes"][0]["pid"], snap["processes"][0]["harness"]), (os.getpid(), "kimi"))
        self.assertLessEqual(len(snap["processes"]), 1 + system.TOP_PROCESSES)
        for proc in snap["processes"]:
            self.assertEqual(set(proc), {"pid", "name", "cpu_percent", "mem_bytes", "harness", "workspace"})


if __name__ == "__main__":
    unittest.main()
