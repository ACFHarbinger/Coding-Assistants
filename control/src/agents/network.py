"""The network sampler (``src-tauri/src/commands/system/network.rs``, Team Scorecard T6).

``system_snapshot`` calls ``sample_network_connections`` on every poll; there is no timer of its
own. For each registered harness session it walks ``/proc/<pid>/fd``, matches socket inodes
against ``/proc/<pid>/net/tcp`` and ``tcp6``, and records the destination IP and port of each
established socket. No reverse DNS, no payloads, no byte counts.

Attribution and the PID-reuse guard:

* **Managed sessions** trust the registered ``managed_pid``. If that pid's start time differs
  from the trusted baseline, the pid was recycled: the scan is recorded as ``pid_reused`` (a
  visible gap) with the trusted start time, and nothing is attributed.
* **Observed sessions** have no pid, so ownership is found again on every scan: the executable
  must be the harness binary (``HarnessId::executable``) and the working directory the
  registered workspace.

Only Linux is sampled. Every ``/proc`` read goes through ``proc_root``, so tests use a fake tree.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from src.agents import net_samples, paths
from src.agents.providers.values import parse_u32, parse_u64
from src.agents.settings import harness_ids
from src.agents.store.text import rust_lines, split_whitespace


def sample_network_connections(now: int, proc_root: Path = Path("/proc"), home: Path | None = None,
                               targets: Callable[[], list[dict] | None] | None = None) -> None:
    """Sample every registered session and merge the result into the ring. Never raises."""
    if not sys.platform.startswith("linux"):
        return
    try:
        listed = (targets or registered_targets)()
        if listed is None:
            return
        home = paths.data_root() if home is None else home
        baseline = net_samples.trusted_identity_baseline(net_samples.read_samples(home), now)
        samples, scans = scan_targets(proc_root, listed, baseline, now)
        # Merge and prune even when this poll found nothing: retention runs on idle scans too.
        net_samples.append_samples(home, samples, scans, now)
    except Exception:  # noqa: BLE001  (Rust: best effort, a sampling failure never fails the snapshot)
        return


def registered_targets() -> list[dict] | None:
    """``{harness, workspace, session_id, mode, pid}`` per registration; None if the store fails."""
    from src.agents.store import open_hub
    from src.agents.store.harness_sessions import list_harness_sessions

    try:
        with open_hub() as hub:
            sessions = list_harness_sessions(hub)
    except Exception:  # noqa: BLE001  (an unreadable roster skips the sample)
        return None
    return [{"harness": s["harness"], "workspace": s["workspace"], "session_id": s["disk_session_id"],
             "mode": s["mode"], "pid": s["managed_pid"]} for s in sessions]


def scan_targets(proc_root: Path, targets: list[dict], baseline: dict[str, tuple[int, int]],
                 now: int) -> tuple[list[dict], list[dict]]:
    """Sample rows and the latest-scan record per session."""
    samples: list[dict] = []
    scans: list[dict] = []
    for target in targets:
        key = net_samples.session_key(target)
        pid = target["pid"]
        if pid is not None:
            start_time = read_pid_start_time(proc_root, pid)
            if start_time is None:
                continue  # the process is gone: nothing to sample or record
            recorded = baseline.get(key)
            if recorded is not None and recorded[0] == pid and recorded[1] != start_time:
                scans.append(_scan(target, pid, recorded[1], now, True, 0, net_samples.PID_REUSED))
                continue  # the trusted start time is kept; recording the new one would authorise it
            attributed = [pid]
        else:
            attributed = attribute_observed(proc_root, target)
            if not attributed:
                continue
        for owner in attributed:
            start_time = read_pid_start_time(proc_root, owner)
            if start_time is None:
                continue
            inodes, fds_unreadable = read_socket_inodes(proc_root, owner)
            destinations = read_tcp_destinations(proc_root, owner)
            socket_count = 0
            for inode in inodes:
                found = destinations.get(inode)
                if found is None:
                    continue
                socket_count += 1
                protocol, ip, port = found
                samples.append({
                    "harness": target["harness"], "workspace": target["workspace"],
                    "session_id": target["session_id"], "mode": target["mode"], "pid": owner,
                    "pid_start_time": start_time, "protocol": protocol, "dest_ip": ip, "dest_port": port,
                    "sampled_at": now, "fds_unreadable": fds_unreadable,
                })
            scans.append(_scan(target, owner, start_time, now, fds_unreadable, socket_count, net_samples.SAMPLED))
    return samples, scans


def _scan(target: dict, pid: int, start_time: int, now: int, fds_unreadable: bool, socket_count: int,
          status: str) -> dict:
    return {"harness": target["harness"], "workspace": target["workspace"], "session_id": target["session_id"],
            "mode": target["mode"], "pid": pid, "pid_start_time": start_time, "scanned_at": now,
            "fds_unreadable": fds_unreadable, "socket_count": socket_count, "status": status}


def _readlink(path: Path) -> str | None:
    try:
        return os.readlink(path)
    except OSError:
        return None


def attribute_observed(proc_root: Path, target: dict) -> list[int]:
    """Pids whose executable is the harness binary and whose cwd is the workspace, sorted."""
    try:
        harness = harness_ids.parse_harness(target["harness"])
    except ValueError:
        return []
    executable = harness_ids.static_executable(harness)
    try:
        names = [entry.name for entry in os.scandir(proc_root)]
    except OSError:
        return []
    pids = []
    for name in names:
        pid = parse_u32(name)
        if pid is None:
            continue
        proc = proc_root / str(pid)
        exe = _readlink(proc / "exe")
        if exe is None or PurePosixPath(exe).name != executable:
            continue
        if _readlink(proc / "cwd") == target["workspace"]:
            pids.append(pid)
    return sorted(pids)


def read_pid_start_time(proc_root: Path, pid: int) -> int | None:
    try:
        stat = (proc_root / str(pid) / "stat").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return parse_stat_start_time(stat)


def parse_stat_start_time(stat: str) -> int | None:
    """``/proc/<pid>/stat`` field 22 (ticks since boot), parsed after the last ``)`` of the comm."""
    if ")" not in stat:
        return None
    rest = split_whitespace(stat.rsplit(")", 1)[1])
    return parse_u64(rest[19]) if len(rest) > 19 else None


def read_socket_inodes(proc_root: Path, pid: int) -> tuple[list[int], bool]:
    """Socket inodes the pid holds, and whether some fd could not be read (a coverage gap)."""
    try:
        entries = list(os.scandir(proc_root / str(pid) / "fd"))
    except OSError:
        return [], True
    inodes, unreadable = [], False
    for entry in entries:
        link = _readlink(Path(entry.path))
        if link is None:
            unreadable = True
            continue
        inode = parse_socket_inode(link)
        if inode is not None:
            inodes.append(inode)
    return inodes, unreadable


def parse_socket_inode(link: str) -> int | None:
    """``socket:[12345]`` -> 12345; any other fd target is None."""
    if not (link.startswith("socket:[") and link.endswith("]")) or len(link) < len("socket:[]"):
        return None
    return parse_u64(link[len("socket:["):-1])


def read_tcp_destinations(proc_root: Path, pid: int) -> dict[int, tuple[str, str, int]]:
    """Established destinations by inode, from the pid's namespace ``tcp`` then ``tcp6`` tables."""
    found: dict[int, tuple[str, str, int]] = {}
    for name in ("tcp", "tcp6"):
        try:
            text = (proc_root / str(pid) / "net" / name).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for row in parse_net_tcp_rows(text, name):
            found[row["inode"]] = (row["protocol"], row["dest_ip"], row["dest_port"])
    return found


def parse_net_tcp_rows(text: str, protocol: str) -> list[dict]:
    """Rows in state ``01`` (established); the header line is skipped."""
    rows = []
    for line in rust_lines(text)[1:]:
        fields = split_whitespace(line)
        if len(fields) < 10 or fields[3] != "01":
            continue
        address = parse_proc_address(fields[2])
        inode = parse_u64(fields[9])
        if address is None or inode is None:
            continue
        rows.append({"inode": inode, "protocol": protocol, "dest_ip": address[0], "dest_port": address[1]})
    return rows


def _from_hex(text: str, bits: int) -> int | None:
    """``uN::from_str_radix(text, 16)``: an optional ``+``, then hex digits, in range."""
    digits = text[1:] if text.startswith("+") else text
    if not digits or any(c not in "0123456789abcdefABCDEF" for c in digits):
        return None
    value = int(digits, 16)
    return value if value < 2**bits else None


def parse_proc_address(field: str) -> tuple[str, int] | None:
    """``0100007F:1F90`` -> ``("127.0.0.1", 8080)``: each 32-bit word little-endian, port big-endian."""
    if ":" not in field:
        return None
    ip_hex, port_hex = field.split(":", 1)
    port = _from_hex(port_hex, 16)
    if port is None:
        return None
    size = len(ip_hex.encode("utf-8"))
    if size == 8:
        ip = decode_hex_ipv4(ip_hex)
    elif size == 32:
        ip = decode_hex_ipv6(ip_hex)
    else:
        return None
    return None if ip is None else (ip, port)


def decode_hex_ipv4(text: str) -> str | None:
    raw = _from_hex(text, 32)
    if raw is None:
        return None
    return f"{raw & 0xFF}.{(raw >> 8) & 0xFF}.{(raw >> 16) & 0xFF}.{(raw >> 24) & 0xFF}"


def decode_hex_ipv6(text: str) -> str | None:
    if len(text) != 32 or any(c not in "0123456789abcdefABCDEF" for c in text):
        return None
    groups = []
    for start in range(0, 32, 8):
        word = int.from_bytes(int(text[start:start + 8], 16).to_bytes(4, "big"), "little")
        groups += [f"{word >> 16:04x}", f"{word & 0xFFFF:04x}"]
    return ":".join(groups)
