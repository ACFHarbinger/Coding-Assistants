"""The network sampler on a fake ``/proc`` tree: cases ported from
``src-tauri/src/commands/system/network_tests.rs``, plus the end-to-end write into the ring."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import net_samples, network

TCP_HEADER = ("  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout"
              " inode\n")
ROW_443 = ("   0: 0100007F:1F90 0A00000A:01BB 01 00000000:00000000 00:00000000 00000000  1000        0 405931 2"
           " 0000000000000000 100 0 0 10 0\n")


class FakeProc:
    """One directory per pid with ``exe``, ``cwd``, ``stat``, ``fd/`` and ``net/tcp[6]``.
    Symlink targets dangle on purpose: only ``readlink`` is used."""

    def __init__(self, base: Path) -> None:
        self.root = base / "proc"
        self.root.mkdir()

    def add_process(self, pid: int, exe: str, cwd: str, start_time: int) -> Path:
        d = self.root / str(pid)
        (d / "fd").mkdir(parents=True)
        (d / "net").mkdir()
        os.symlink(exe, d / "exe")
        os.symlink(cwd, d / "cwd")
        (d / "stat").write_text(f"{pid} ((claude code)) R 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 "
                                f"{start_time} 20 21")
        return d

    def add_fd(self, pid: int, name: str, target: str) -> None:
        os.symlink(target, self.root / str(pid) / "fd" / name)

    def set_tcp(self, pid: int, text: str, name: str = "tcp") -> None:
        (self.root / str(pid) / "net" / name).write_text(text)


def managed_target(pid: int | None) -> dict:
    return {"harness": "claude", "workspace": "/tmp/ws-a", "session_id": "sess-1", "mode": "managed", "pid": pid}


def observed_target() -> dict:
    return {"harness": "vibe", "workspace": "/tmp/ws-b", "session_id": "sess-2", "mode": "observed", "pid": None}


class ParseTest(unittest.TestCase):
    def test_parses_socket_inodes_and_ignores_other_fd_targets(self) -> None:  # parses_socket_inodes_...
        self.assertEqual(network.parse_socket_inode("socket:[405931]"), 405931)
        for other in ("pipe:[123]", "/home/user/notes.txt", "socket:[abc]", "socket:[", "socket:[]"):
            self.assertIsNone(network.parse_socket_inode(other), other)

    def test_parses_stat_start_time_after_a_comm_with_parens_and_spaces(self) -> None:  # parses_stat_start_time_...
        stat = "123 ((claude code)) R 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 9999 21"
        self.assertEqual(network.parse_stat_start_time(stat), 9999)
        self.assertIsNone(network.parse_stat_start_time("no closing paren"))

    def test_decodes_proc_addresses_little_endian_per_group(self) -> None:  # decodes_proc_addresses_...
        self.assertEqual(network.parse_proc_address("0100007F:1F90"), ("127.0.0.1", 8080))
        self.assertEqual(network.parse_proc_address("0100A8C0:0035"), ("192.168.0.1", 53))
        self.assertEqual(network.parse_proc_address("00000000000000000000000001000000:0500"),
                         ("0000:0000:0000:0000:0000:0000:0000:0001", 1280))
        self.assertIsNone(network.parse_proc_address("0100:1F90"))

    def test_tcp_rows_keep_established_sockets_only(self) -> None:  # tcp_rows_keep_established_sockets_only
        closed = ROW_443.replace(" 01 ", " 06 ").replace("405931", "405932")
        rows = network.parse_net_tcp_rows(TCP_HEADER + ROW_443 + closed, "tcp")
        self.assertEqual(rows, [{"inode": 405931, "protocol": "tcp", "dest_ip": "10.0.0.10", "dest_port": 443}])


class ScanTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-net-sampler-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.proc = FakeProc(self.base)

    def test_managed_pid_produces_samples_matching_fd_inodes_to_tcp_rows(self) -> None:  # managed_pid_produces_...
        self.proc.add_process(42, "/usr/bin/claude", "/tmp/ws-a", 100)
        self.proc.add_fd(42, "3", "socket:[405931]")
        self.proc.add_fd(42, "4", "pipe:[7]")
        self.proc.set_tcp(42, TCP_HEADER + ROW_443)
        samples, scans = network.scan_targets(self.proc.root, [managed_target(42)], {}, 1_000)
        self.assertEqual(samples, [{"harness": "claude", "workspace": "/tmp/ws-a", "session_id": "sess-1",
                                    "mode": "managed", "pid": 42, "pid_start_time": 100, "protocol": "tcp",
                                    "dest_ip": "10.0.0.10", "dest_port": 443, "sampled_at": 1_000,
                                    "fds_unreadable": False}])
        self.assertEqual([(s["socket_count"], s["status"]) for s in scans], [(1, net_samples.SAMPLED)])

    def test_a_recycled_managed_pid_is_a_visible_pid_reused_gap(self) -> None:  # a_recycled_managed_pid_...
        self.proc.add_process(42, "/usr/bin/claude", "/tmp/ws-a", 555)
        self.proc.add_fd(42, "3", "socket:[405931]")
        self.proc.set_tcp(42, TCP_HEADER + ROW_443)
        baseline = {"claude\x01/tmp/ws-a\x01sess-1": (42, 100)}
        samples, scans = network.scan_targets(self.proc.root, [managed_target(42)], baseline, 1_000)
        self.assertEqual(samples, [])
        self.assertEqual([(s["status"], s["socket_count"], s["fds_unreadable"], s["pid_start_time"]) for s in scans],
                         [(net_samples.PID_REUSED, 0, True, 100)])
        next_baseline = {net_samples.session_key(s): (s["pid"], s["pid_start_time"]) for s in scans}
        samples, scans = network.scan_targets(self.proc.root, [managed_target(42)], next_baseline, 1_001)
        self.assertEqual(samples, [], "a rejected PID must stay rejected on the next scan")
        self.assertEqual(scans[0]["status"], net_samples.PID_REUSED)

    def test_observed_sessions_attribute_by_exe_and_cwd_each_scan(self) -> None:  # observed_sessions_attribute_...
        self.proc.add_process(100, "/usr/local/bin/vibe", "/tmp/ws-b", 700)
        self.proc.add_fd(100, "3", "socket:[55]")
        self.proc.set_tcp(100, TCP_HEADER + "   0: 00000000000000000000000000000000:01BB "
                          "0000012A000000000000000001000000:0035 01 00000000:00000000 00:00000000 00000000  1000"
                          "        0 55 1 0000000000000000 100 0 0 10 0\n", "tcp6")
        self.proc.add_process(101, "/usr/local/bin/vibe", "/tmp/other", 701)
        self.proc.add_process(102, "/usr/bin/make", "/tmp/ws-b", 702)
        self.proc.add_process(103, "/usr/bin/claude", "/tmp/ws-b", 703)
        samples, scans = network.scan_targets(self.proc.root, [observed_target()], {}, 1_000)
        self.assertEqual([s["pid"] for s in scans], [100])
        self.assertEqual([(s["protocol"], s["dest_ip"], s["dest_port"]) for s in samples],
                         [("tcp6", "2a01:0000:0000:0000:0000:0000:0000:0001", 53)])

    def test_an_unreadable_fd_table_is_a_field_not_an_empty_list(self) -> None:  # an_unreadable_fd_table_...
        d = self.proc.add_process(42, "/usr/bin/claude", "/tmp/ws-a", 100)
        (d / "fd").rmdir()
        (d / "fd").write_text("not a directory")
        self.proc.set_tcp(42, TCP_HEADER + ROW_443)
        samples, scans = network.scan_targets(self.proc.root, [managed_target(42)], {}, 1_000)
        self.assertEqual(samples, [])
        self.assertEqual([(s["fds_unreadable"], s["socket_count"], s["status"]) for s in scans],
                         [(True, 0, net_samples.SAMPLED)])

    def test_a_dead_managed_pid_is_skipped_without_a_scan_record(self) -> None:  # a_dead_managed_pid_...
        self.assertEqual(network.scan_targets(self.proc.root, [managed_target(42)], {}, 1_000), ([], []))

    def test_sampling_writes_the_ring_and_never_raises(self) -> None:
        self.proc.add_process(42, "/usr/bin/claude", "/tmp/ws-a", 100)
        self.proc.add_fd(42, "3", "socket:[405931]")
        self.proc.set_tcp(42, TCP_HEADER + ROW_443)
        home = self.base / "home"
        network.sample_network_connections(1_000, self.proc.root, home, lambda: [managed_target(42)])
        view = net_samples.network_samples_view(home, 1_000)
        self.assertEqual([(s["pid"], len(s["samples"])) for s in view["sessions"]], [(42, 1)])
        # An unreadable roster skips the sample; a failing write is swallowed.
        network.sample_network_connections(1_001, self.proc.root, home, lambda: None)
        self.assertEqual(net_samples.read_samples(home)["scans"][0]["scanned_at"], 1_000)
        with mock.patch.object(net_samples, "append_samples", side_effect=OSError(28, "No space left")):
            network.sample_network_connections(1_002, self.proc.root, home, lambda: [managed_target(42)])
        # The next poll with nothing live still prunes: an idle append runs retention.
        network.sample_network_connections(1_000 + net_samples.RETENTION_SECS + 1, self.proc.root, home,
                                           lambda: [])
        self.assertEqual(net_samples.read_samples(home)["samples"], [])


if __name__ == "__main__":
    unittest.main()
