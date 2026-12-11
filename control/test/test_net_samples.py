"""The network-sample ring: cases ported from ``crates/hub/src/net_samples_tests.rs``."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path

from src.agents import net_samples as ns


def sample(harness: str, session: str, at: int) -> dict:
    return {"harness": harness, "workspace": "/tmp/ws", "session_id": session, "mode": "managed", "pid": 42,
            "pid_start_time": 100, "protocol": "tcp", "dest_ip": "1.2.3.4", "dest_port": 443,
            "sampled_at": at, "fds_unreadable": False}


def scan(harness: str, session: str, at: int, fds: bool) -> dict:
    return {"harness": harness, "workspace": "/tmp/ws", "session_id": session, "mode": "managed", "pid": 42,
            "pid_start_time": 100, "scanned_at": at, "fds_unreadable": fds, "socket_count": 1,
            "status": ns.SAMPLED}


class RingTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-net-samples-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_append_then_read_roundtrips(self) -> None:  # append_then_read_roundtrips
        ns.append_samples(self.home, [sample("claude", "s1", 100)], [scan("claude", "s1", 100, False)], 100)
        file = ns.read_samples(self.home)
        self.assertEqual(file["version"], ns.NETWORK_SAMPLES_VERSION)
        self.assertEqual([s["dest_ip"] for s in file["samples"]], ["1.2.3.4"])
        self.assertEqual(len(file["scans"]), 1)

    def test_the_file_is_serde_json_compact_in_struct_order(self) -> None:
        ns.append_samples(self.home, [sample("claude", "s1", 100)], [scan("claude", "s1", 100, False)], 100)
        text = ns.samples_path(self.home).read_text()
        self.assertEqual(text, (
            '{"version":1,"samples":[{"harness":"claude","workspace":"/tmp/ws","session_id":"s1","mode":"managed",'
            '"pid":42,"pid_start_time":100,"protocol":"tcp","dest_ip":"1.2.3.4","dest_port":443,"sampled_at":100,'
            '"fds_unreadable":false}],"scans":[{"harness":"claude","workspace":"/tmp/ws","session_id":"s1",'
            '"mode":"managed","pid":42,"pid_start_time":100,"scanned_at":100,"fds_unreadable":false,'
            '"socket_count":1,"status":"sampled"}],"identities":[{"harness":"claude","workspace":"/tmp/ws",'
            '"session_id":"s1","pid":42,"pid_start_time":100,"updated_at":100}]}'))

    def test_samples_older_than_24h_are_dropped(self) -> None:  # samples_older_than_24h_are_dropped
        now = 1_000_000
        ns.append_samples(self.home, [sample("claude", "s1", now - 1), sample("claude", "s1", now - 86_401)], [], now)
        self.assertEqual([s["sampled_at"] for s in ns.read_samples(self.home)["samples"]], [now - 1])

    def test_per_session_rows_are_capped_at_the_newest_300(self) -> None:  # per_session_rows_are_capped_...
        now = 1_000_000
        rows = [sample("claude", "s1", now - 350 + i) for i in range(350)]
        rows += [sample("grok", "s2", now), sample("grok", "s2", now - 1)]
        ns.append_samples(self.home, rows, [], now)
        file = ns.read_samples(self.home)
        self.assertEqual(len(file["samples"]), 302)
        s1 = [s for s in file["samples"] if s["session_id"] == "s1"]
        self.assertEqual((len(s1), s1[0]["sampled_at"], s1[-1]["sampled_at"]), (300, now - 300, now - 1))

    def test_scans_replace_the_latest_record_per_session(self) -> None:  # scans_replace_the_latest_record_...
        ns.append_samples(self.home, [], [scan("claude", "s1", 100, False), scan("claude", "s1", 200, True)], 200)
        scans = ns.read_samples(self.home)["scans"]
        self.assertEqual([(s["scanned_at"], s["fds_unreadable"]) for s in scans], [(200, True)])

    def test_a_corrupt_ring_file_reads_as_empty_not_as_an_error(self) -> None:  # a_corrupt_ring_file_...
        ns.samples_path(self.home).parent.mkdir(parents=True)
        ns.samples_path(self.home).write_text("{ not json")
        self.assertEqual(ns.read_samples(self.home), ns.empty_file())
        ns.append_samples(self.home, [sample("claude", "s1", 5)], [], 5)
        self.assertEqual(len(ns.read_samples(self.home)["samples"]), 1)

    def test_a_file_serde_would_refuse_reads_as_empty(self) -> None:
        good = {"version": 1, "samples": [sample("claude", "s1", 5)], "scans": [], "identities": []}
        bad_rows = [
            {**sample("c", "s", 5), "pid": -1}, {**sample("c", "s", 5), "dest_port": 70_000},
            {**sample("c", "s", 5), "pid": 1.0}, {**sample("c", "s", 5), "fds_unreadable": 0},
        ]
        ns.samples_path(self.home).parent.mkdir(parents=True)
        for row in bad_rows:
            ns.samples_path(self.home).write_text(json.dumps({**good, "samples": [row]}))
            self.assertEqual(ns.read_samples(self.home), ns.empty_file(), row)
        missing = dict(sample("c", "s", 5))
        del missing["mode"]
        ns.samples_path(self.home).write_text(json.dumps({**good, "samples": [missing]}))
        self.assertEqual(ns.read_samples(self.home), ns.empty_file())
        ns.samples_path(self.home).write_text(json.dumps({**good, "scans": [{**scan("c", "s", 1, False),
                                                                                "status": "gone"}]}))
        self.assertEqual(ns.read_samples(self.home), ns.empty_file())
        # `identities` may be missing (#[serde(default)]); `scans` may not. Unknown keys are ignored.
        ns.samples_path(self.home).write_text(json.dumps({"version": 1, "samples": [], "scans": [], "extra": 1}))
        self.assertEqual(ns.read_samples(self.home), ns.empty_file())
        ns.samples_path(self.home).write_text(json.dumps({"version": 1, "samples": [sample("c", "s", 5)]}))
        self.assertEqual(ns.read_samples(self.home), ns.empty_file())

    def test_an_unknown_version_resets_the_ring_instead_of_misreading_it(self) -> None:  # an_unknown_version_...
        ns.append_samples(self.home, [sample("claude", "s1", 10)], [], 10)
        path = ns.samples_path(self.home)
        path.write_text(path.read_text().replace('"version":1', '"version":99'))
        ns.append_samples(self.home, [sample("claude", "s2", 20)], [], 20)
        self.assertEqual([s["session_id"] for s in ns.read_samples(self.home)["samples"]], ["s2"])

    def test_view_groups_coverage_and_samples_per_session(self) -> None:  # view_groups_coverage_and_samples_...
        ns.append_samples(self.home, [sample("claude", "s1", 100), sample("claude", "s1", 101),
                                      sample("grok", "s2", 100)],
                          [scan("claude", "s1", 101, False), scan("grok", "s2", 100, True)], 101)
        view = ns.network_samples_view(self.home, 101)
        self.assertEqual((view["version"], view["generated_at"], view["unavailable"]), (1, 101, None))
        claude, grok = view["sessions"]
        self.assertEqual((claude["harness"], len(claude["samples"]), claude["fds_unreadable"], claude["status"]),
                         ("claude", 2, False, ns.SAMPLED))
        self.assertEqual((grok["harness"], grok["fds_unreadable"], len(grok["samples"])), ("grok", True, 1))
        self.assertEqual(list(claude), ["harness", "workspace", "session_id", "mode", "pid", "pid_start_time",
                                        "last_scanned_at", "fds_unreadable", "socket_count", "status", "samples"])

    def test_view_falls_back_to_the_newest_sample_when_a_scan_is_missing(self) -> None:
        ns.append_samples(self.home, [sample("claude", "s1", 100), {**sample("claude", "s1", 101), "pid": 7}], [], 101)
        (only,) = ns.network_samples_view(self.home, 101)["sessions"]
        self.assertEqual((only["pid"], only["last_scanned_at"], only["socket_count"], only["status"]),
                         (7, 101, 0, ns.SAMPLED))

    def test_a_pid_reused_scan_is_a_visible_coverage_gap(self) -> None:  # a_pid_reused_scan_is_a_visible_...
        reused = {**scan("claude", "s1", 100, False), "status": ns.PID_REUSED, "socket_count": 0}
        ns.append_samples(self.home, [], [reused], 100)
        (only,) = ns.network_samples_view(self.home, 100)["sessions"]
        self.assertEqual((only["status"], only["socket_count"]), (ns.PID_REUSED, 0))

    def test_an_idle_append_prunes_expired_scans_and_samples(self) -> None:  # an_idle_append_prunes_...
        ns.append_samples(self.home, [sample("claude", "s1", 100)], [scan("claude", "s1", 100, False)], 100)
        day_later = 100 + ns.RETENTION_SECS + 1
        ns.append_samples(self.home, [], [], day_later)
        file = ns.read_samples(self.home)
        self.assertEqual((file["samples"], file["scans"], len(file["identities"])), ([], [], 1))
        self.assertEqual(ns.trusted_identity_baseline(file, day_later)["claude\x01/tmp/ws\x01s1"], (42, 100))

    def test_trusted_identities_expire_after_a_week_without_a_refresh(self) -> None:  # trusted_identities_...
        ns.append_samples(self.home, [], [scan("claude", "s1", 100, False)], 100)
        ns.append_samples(self.home, [], [], 100 + ns.IDENTITY_RETENTION_SECS)
        self.assertEqual(len(ns.read_samples(self.home)["identities"]), 1)
        ns.append_samples(self.home, [], [], 100 + ns.IDENTITY_RETENTION_SECS + 1)
        self.assertEqual(ns.read_samples(self.home)["identities"], [])

    def test_expired_identities_are_not_used_before_the_next_pruning_write(self) -> None:  # expired_identities_...
        ns.append_samples(self.home, [], [scan("claude", "s1", 100, False)], 100)
        self.assertEqual(ns.trusted_identity_baseline(ns.read_samples(self.home), 101 + ns.IDENTITY_RETENTION_SECS),
                         {})

    def test_the_read_view_expires_stale_rows_without_an_append(self) -> None:  # the_read_view_expires_...
        ns.append_samples(self.home, [sample("claude", "s1", 100)], [scan("claude", "s1", 100, False)], 100)
        self.assertEqual(ns.network_samples_view(self.home, 100 + ns.RETENTION_SECS + 1)["sessions"], [])
        self.assertEqual(len(ns.network_samples_view(self.home, 100 + ns.RETENTION_SECS - 1)["sessions"]), 1)

    def test_pid_reused_scans_refresh_the_trusted_identity_not_the_rejected_one(self) -> None:  # pid_reused_scans_...
        ns.append_samples(self.home, [], [scan("claude", "s1", 100, False)], 100)
        reused = {**scan("claude", "s1", 200, True), "status": ns.PID_REUSED, "pid_start_time": 100}
        ns.append_samples(self.home, [], [reused], 200)
        file = ns.read_samples(self.home)
        self.assertEqual(len(file["identities"]), 1)
        self.assertEqual(ns.trusted_identity_baseline(file, 200)["claude\x01/tmp/ws\x01s1"], (42, 100))

    def test_the_baseline_prefers_identities_over_scan_records(self) -> None:  # the_baseline_prefers_identities_...
        ns.append_samples(self.home, [], [scan("claude", "s1", 100, False)], 100)
        file = ns.read_samples(self.home)
        file["scans"].append({**scan("grok", "s2", 100, False), "pid": 99, "pid_start_time": 999})
        baseline = ns.trusted_identity_baseline(file, 100)
        self.assertEqual(baseline["claude\x01/tmp/ws\x01s1"], (42, 100))
        self.assertEqual(baseline["grok\x01/tmp/ws\x01s2"], (99, 999))
        file["scans"].append({**scan("kimi", "s3", 100, False), "scanned_at": 100 - ns.RETENTION_SECS - 1})
        self.assertNotIn("kimi\x01/tmp/ws\x01s3", ns.trusted_identity_baseline(file, 100))

    def test_concurrent_writers_never_expose_a_partial_file(self) -> None:  # concurrent_writers_never_expose_...
        path = ns.samples_path(self.home)
        path.parent.mkdir(parents=True)
        failures: list[str] = []

        def read_loop() -> None:
            for _ in range(400):
                try:
                    text = path.read_text()
                except OSError:
                    continue
                try:
                    ns.parse_file(text)
                except ValueError as err:
                    failures.append(str(err))

        def write_loop() -> None:
            for round_ in range(25):
                ns.append_samples(self.home, [sample("claude", "s1", 100 + round_)],
                                  [scan("claude", "s1", 100 + round_, False)], 100 + round_)

        threads = [threading.Thread(target=read_loop)] + [threading.Thread(target=write_loop) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(failures, [])
        file = ns.read_samples(self.home)
        self.assertTrue(file["samples"])
        self.assertEqual(len(file["identities"]), 1)
        self.assertEqual([p.name for p in path.parent.iterdir() if p.name.endswith(".tmp")], [])

    def test_a_failed_write_leaves_no_temp_file(self) -> None:
        (self.home / "cache").mkdir()
        ns.samples_path(self.home).mkdir()  # the target is a directory: the rename fails
        with self.assertRaises(OSError):
            ns.append_samples(self.home, [sample("claude", "s1", 1)], [], 1)
        self.assertEqual([p.name for p in (self.home / "cache").iterdir()], ["network-samples.json"])

    def test_non_linux_views_report_unavailable(self) -> None:  # non_linux_views_report_unavailable
        from unittest import mock

        with mock.patch.object(ns.sys, "platform", "darwin"):
            view = ns.network_samples_view(Path("/nonexistent"), 1)
        self.assertEqual((view["unavailable"], view["sessions"]),
                         ("network samples need Linux /proc; this platform has no sampler", []))


if __name__ == "__main__":
    unittest.main()
