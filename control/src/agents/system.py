"""Host resource snapshot (``src-tauri/src/commands/system/mod.rs``, Tauri ``system_snapshot``).

CPU (total and per core), RAM, swap, disks with I/O counters, NVIDIA GPUs and the busiest
processes, with the managed harness pids first. Rust read these through ``sysinfo``; here they
come from Linux ``/proc`` and ``/sys`` (roots are injectable), ``os.statvfs`` and an
``nvidia-smi`` subprocess through the injectable runner. CPU percentages are deltas against the
previous snapshot in this process, as sysinfo's were. Read-only: nothing here controls a process.
A missing GPU, an unreadable file or an unreadable store degrades that part, never the snapshot.

After each snapshot the network sampler (``network.py``, Team Scorecard T6) records the sockets of
registered harness sessions into the local ring, as Rust's ``collect_snapshot`` does; its failure
never fails the snapshot.
"""

from __future__ import annotations

import math
import os
import struct
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Ran, process_runner
from src.agents.store.text import trim

NVIDIA_ARGV = ["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total",
               "--format=csv,noheader,nounits"]
NVIDIA_TIMEOUT = 8.0
TOP_PROCESSES = 8
MIB = 1024 * 1024
SECTOR = 512

# Mount types that are never a real volume (sysinfo skips these too).
PSEUDO_FS = frozenset({
    "autofs", "binfmt_misc", "bpf", "cgroup", "cgroup2", "configfs", "debugfs", "devpts", "devtmpfs",
    "efivarfs", "fusectl", "hugetlbfs", "mqueue", "nsfs", "proc", "pstore", "ramfs", "rpc_pipefs",
    "securityfs", "selinuxfs", "squashfs", "sysfs", "tracefs", "overlay", "tmpfs",
})


# ---------------------------------------------------------------------------- f32 and GPU parsing


def f32_value(x: float) -> float:
    """``x as f32`` read back as f64 (the exact single-precision value)."""
    if math.isnan(x) or math.isinf(x):
        return x
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]  # round to nearest, as Rust
    except OverflowError:  # rounds past f32::MAX
        return math.copysign(math.inf, x)


def f32(x: float) -> float:
    """``x as f32``, shown with the fewest digits that read back as the same f32 (serde)."""
    single = f32_value(x)
    if math.isnan(single) or math.isinf(single):
        return single
    for digits in range(1, 10):
        text = f"{single:.{digits}g}"
        if struct.unpack("<f", struct.pack("<f", float(text)))[0] == single:
            return float(text)
    return single


def mib_to_bytes(mib: float) -> int:
    if not math.isfinite(mib) or mib < 0.0:
        return 0
    return v.to_u64(v.rust_round(mib * MIB))


def _parse_f32(text: str) -> float | None:
    """``str::parse::<f32>`` as the exact f32 value."""
    number = v.parse_f64(text)
    return None if number is None else f32_value(number)


def parse_gpu_line(line: str) -> dict | None:
    """One ``csv,noheader,nounits`` row: index first, three readings last, the name between
    (it may contain commas)."""
    fields = [trim(part) for part in line.split(",")]
    if len(fields) < 5:
        return None
    index = v.parse_u32(fields[0])
    usage = _parse_f32(fields[-3])
    used = _parse_f32(fields[-2])
    total = _parse_f32(fields[-1])
    if index is None or usage is None or used is None or total is None:
        return None
    name = trim(", ".join(fields[1:-3]))
    if not name or not 0.0 <= usage <= 100.0:
        return None
    return {"index": index, "name": name, "usage_percent": f32(usage),
            "mem_used_bytes": mib_to_bytes(used), "mem_total_bytes": mib_to_bytes(total)}


def parse_gpu_csv(stdout: str) -> list[dict]:
    lines = (trim(line) for line in v.rust_lines(stdout))
    return [gpu for gpu in (parse_gpu_line(line) for line in lines if line) if gpu is not None]


def nvidia_status(run: Callable[..., Ran]) -> dict:
    def down(detail: str) -> dict:
        return {"available": False, "detail": detail, "gpus": []}

    try:
        ran = run(NVIDIA_ARGV, timeout=NVIDIA_TIMEOUT, max_lines=10_000, capture_stderr=True)
    except OSError as err:
        return down(f"nvidia-smi not found ({v.io_error_text(err)}); GPU telemetry needs an NVIDIA host")
    if ran.timed_out:
        return down("nvidia-smi timed out")
    if ran.returncode != 0:
        return down(f"nvidia-smi failed: {trim(ran.stderr)[:200]}")
    gpus = parse_gpu_csv("\n".join(ran.lines))
    if not gpus:
        return down("nvidia-smi answered but reported no GPUs")
    return {"available": True, "detail": None, "gpus": gpus}


# ---------------------------------------------------------------------------- /proc readers


def _read(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return None


def _cpu_times(proc: Path) -> dict[str, tuple[int, int]]:
    """``{name: (busy, total)}`` jiffies from ``/proc/stat`` (``cpu`` is the aggregate)."""
    out: dict[str, tuple[int, int]] = {}
    for line in (_read(proc / "stat") or "").splitlines():
        parts = line.split()
        if not parts or not parts[0].startswith("cpu"):
            continue
        try:
            values = [int(x) for x in parts[1:]]
        except ValueError:
            continue
        idle = sum(values[3:5])  # idle + iowait
        total = sum(values[:8])  # guest time is already inside user/nice
        out[parts[0]] = (total - idle, total)
    return out


def _percent(now: tuple[int, int], before: tuple[int, int] | None) -> float:
    if before is None:
        before = (0, 0)
    busy, total = now[0] - before[0], now[1] - before[1]
    return f32(min(max(busy / total * 100.0, 0.0), 100.0)) if total > 0 else 0.0


def _meminfo(proc: Path) -> dict[str, int]:
    out = {}
    for line in (_read(proc / "meminfo") or "").splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            out[key] = int(parts[0]) * 1024
    return out


def _cpu_freq_mhz(sys_root: Path, proc: Path, index: int) -> int:
    raw = _read(sys_root / f"devices/system/cpu/cpu{index}/cpufreq/scaling_cur_freq")
    if raw is not None and trim(raw).isdigit():
        return int(trim(raw)) // 1000
    seen = -1
    for line in (_read(proc / "cpuinfo") or "").splitlines():
        key, _, value = line.partition(":")
        if trim(key) == "processor":
            seen += 1
        elif trim(key) == "cpu MHz" and seen == index:
            number = v.parse_f64(trim(value))
            return v.to_u64(number) if number is not None else 0
    return 0


def _unescape_mount(text: str) -> str:
    """``/proc/mounts`` writes space, tab, newline and backslash as octal escapes."""
    out, i = [], 0
    while i < len(text):
        code = text[i + 1:i + 4]
        if text[i] == "\\" and len(code) == 3 and all(c in "01234567" for c in code):
            out.append(chr(int(code, 8)))
            i += 4
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _diskstats(proc: Path) -> dict[str, tuple[int, int]]:
    out = {}
    for line in (_read(proc / "diskstats") or "").splitlines():
        parts = line.split()
        if len(parts) >= 10:
            try:
                out[parts[2]] = (int(parts[5]) * SECTOR, int(parts[9]) * SECTOR)
            except ValueError:
                continue
    return out


def _skip_mount(mount_point: str, fs_type: str) -> bool:
    if fs_type in PSEUDO_FS:
        return True
    for prefix in ("/proc", "/sys", "/dev"):
        if mount_point == prefix or mount_point.startswith(prefix + "/"):
            return True
    return (mount_point == "/run" or mount_point.startswith("/run/")) and not mount_point.startswith("/run/media")


# ---------------------------------------------------------------------------- the sources


@dataclass
class Sources:
    """Where a snapshot reads from. Tests point every field at fakes."""

    proc: Path = Path("/proc")
    sys: Path = Path("/sys")
    run: Callable[..., Ran] = process_runner
    statvfs: Callable[[str], os.statvfs_result] = os.statvfs
    managed: Callable[[], list[tuple[int, str, str]]] | None = None
    clock: Callable[[], float] = time.time
    monotonic: Callable[[], float] = time.monotonic
    page_size: int = field(default_factory=lambda: os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096)
    clk_tck: int = field(default_factory=lambda: os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100)
    network: Callable[[Path, int], None] | None = None  # (proc root, unix now); default: sample_network


def sample_network(proc: Path, now: int) -> None:
    """``network::sample_network_connections`` against ``proc`` and the store's sessions."""
    from src.agents.network import sample_network_connections

    sample_network_connections(now, proc)


# The previous refresh, so percentages are deltas (sysinfo kept one System per process).
_LOCK = threading.Lock()
_PREVIOUS: dict[str, object] = {}


def managed_pids_from_store() -> list[tuple[int, str, str]]:
    """``(pid, harness, workspace)`` per managed session; an unreadable store gives ``[]``."""
    from src.agents.store import open_hub
    from src.agents.store.harness_sessions import list_harness_sessions

    try:
        with open_hub() as hub:
            sessions = list_harness_sessions(hub)
    except Exception:  # noqa: BLE001  (Rust: any store failure degrades to no rows)
        return []
    out = []
    for session in sessions:
        pid = session["managed_pid"]
        if pid is None:
            continue
        if not isinstance(pid, int) or not 0 <= pid <= v.U32_MAX:
            return []  # rusqlite fails the whole read on a value that is not a u32
        out.append((pid, session["harness"], session["workspace"]))
    return out


def _processes(src: Sources) -> dict[int, tuple[str, int, int]]:
    """``{pid: (name, cpu ticks, rss bytes)}`` from ``/proc/<pid>/stat``."""
    out = {}
    try:
        entries = [e.name for e in os.scandir(src.proc) if e.name.isdigit()]
    except OSError:
        return out
    for name in entries:
        raw = _read(src.proc / name / "stat")
        if raw is None or ")" not in raw:
            continue
        comm = raw[raw.find("(") + 1:raw.rfind(")")]
        rest = raw[raw.rfind(")") + 2:].split()
        try:
            ticks = int(rest[11]) + int(rest[12])
            rss = int(rest[21]) * src.page_size
        except (IndexError, ValueError):
            continue
        out[int(name)] = (comm, ticks, max(rss, 0))
    return out


def _disks(src: Sources) -> list[dict]:
    stats = _diskstats(src.proc)
    disks, seen = [], set()
    for line in (_read(src.proc / "mounts") or "").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mount_point, fs_type = (_unescape_mount(p) for p in parts[:3])
        if _skip_mount(mount_point, fs_type) or mount_point in seen:
            continue
        try:
            st = src.statvfs(mount_point)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        if total <= 0:
            continue
        seen.add(mount_point)
        read, written = stats.get(os.path.basename(device), (0, 0))
        disks.append({"name": device, "mount_point": mount_point, "file_system": fs_type,
                      "total_bytes": total, "available_bytes": st.f_bavail * st.f_frsize,
                      "read_bytes_total": read, "written_bytes_total": written})
    disks.sort(key=lambda disk: disk["mount_point"].encode("utf-8", errors="surrogateescape"))
    return disks


def system_snapshot(src: Sources | None = None) -> dict:
    """``system_snapshot``: the whole ``SystemSnapshot``."""
    src = src or Sources()
    with _LOCK:
        times = _cpu_times(src.proc)
        procs = _processes(src)
        now = src.monotonic()
        previous_times = _PREVIOUS.get("cpu", {})
        previous_procs = _PREVIOUS.get("procs", {})
        previous_at = _PREVIOUS.get("at")
        _PREVIOUS.update(cpu=times, procs=procs, at=now)
    cores = sorted((name for name in times if name != "cpu"), key=lambda n: int(n[3:]) if n[3:].isdigit() else 0)
    cpus = [{"name": name, "usage_percent": _percent(times[name], previous_times.get(name)),  # type: ignore[union-attr]
             "freq_mhz": _cpu_freq_mhz(src.sys, src.proc, int(name[3:]) if name[3:].isdigit() else 0)}
            for name in cores]
    total = _percent(times["cpu"], previous_times.get("cpu")) if "cpu" in times else 0.0  # type: ignore[union-attr]

    memory = _meminfo(src.proc)
    mem_total = memory.get("MemTotal", 0)
    available = memory.get("MemAvailable", memory.get("MemFree", 0) + memory.get("Buffers", 0)
                           + memory.get("Cached", 0))
    swap_total = memory.get("SwapTotal", 0)

    elapsed = (now - previous_at) if isinstance(previous_at, float) else 0.0

    def cpu_percent(pid: int, ticks: int) -> float:
        before = previous_procs.get(pid)  # type: ignore[union-attr]
        if before is None or elapsed <= 0:
            return 0.0
        return f32(max(ticks - before[1], 0) / src.clk_tck / elapsed * 100.0)

    managed = (src.managed or managed_pids_from_store)()
    processes, seen = [], set()
    for pid, harness, workspace in managed:
        found = procs.get(pid)
        if found is None:
            continue
        seen.add(pid)
        processes.append({"pid": pid, "name": found[0], "cpu_percent": cpu_percent(pid, found[1]),
                          "mem_bytes": found[2], "harness": harness, "workspace": workspace})
    top = [{"pid": pid, "name": name, "cpu_percent": cpu_percent(pid, ticks), "mem_bytes": rss,
            "harness": None, "workspace": None}
           for pid, (name, ticks, rss) in procs.items() if pid not in seen]
    top.sort(key=lambda row: row["cpu_percent"], reverse=True)
    processes.extend(top[:TOP_PROCESSES])

    snapshot = {
        "fetched_at": int(src.clock()),
        "cpu_total_percent": total,
        "cpus": cpus,
        "memory": {"total_bytes": mem_total, "used_bytes": max(mem_total - available, 0),
                   "available_bytes": available},
        "swap": {"total_bytes": swap_total, "used_bytes": max(swap_total - memory.get("SwapFree", 0), 0)},
        "disks": _disks(src),
        "gpu": nvidia_status(src.run),
        "processes": processes,
    }
    try:  # T6: ride the snapshot cadence; best effort, as in Rust
        (src.network or sample_network)(src.proc, int(src.clock()))
    except Exception:  # noqa: BLE001
        pass
    return snapshot
