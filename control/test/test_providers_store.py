"""``provider.usage`` / ``quota.snapshot`` rows and harness spend keys, ported from the Rust
tests in ``crates/hub/src/store/policies/{provider_usage,quota_snapshot}.rs``, plus a shape
check against the ``quota.snapshot`` row of ``fixtures/golden/audit/shape.json``."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from golden_support import load_fixture
from src.agents.providers import quotas, usage_store
from src.agents.providers.usage_store import ProviderUsage, SliceStamp
from src.agents.store import StoreError, audit, open_hub


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "ca"
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.data)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def rows(self, hub, operation: str) -> list[dict]:  # noqa: ANN001
        return [e for e in audit.list_audit_events(hub.conn) if e["operation"] == operation]


class ProviderUsageTest(StoreCase):
    def test_gateway_route_splits_upstream(self) -> None:
        self.assertEqual(ProviderUsage.gateway_route("openrouter", "openai/gpt-5"), ("openai", "openrouter"))
        self.assertEqual(ProviderUsage.gateway_route("openrouter", "plain"), ("unknown", "openrouter"))

    def test_skips_when_nothing_was_measured(self) -> None:
        with open_hub() as hub:
            self.assertIsNone(usage_store.record_provider_usage(hub, ProviderUsage("openai", "chat")))
            self.assertEqual(audit.list_audit_events(hub.conn), [])

    def test_writes_measured_cost_and_stamps(self) -> None:
        usage = ProviderUsage("openai", "chat", prompt_tokens=3, completion_tokens=5, cost=0.0015,
                              via_gateway="openrouter", model="openai/gpt",
                              stamp=SliceStamp.registered("task-1", " sess-1 ", "chat"))
        with open_hub() as hub:
            event = usage_store.record_provider_usage(hub, usage)
            self.assertEqual(event["operation"], "provider.usage")
            self.assertEqual(event["root_path"], str(hub.data_dir))
            body = json.loads(event["process_json"])
        self.assertEqual(body, {"kind": "provider.usage", "provider": "openai", "actor_agent": "chat",
                                "currency": "measured", "prompt_tokens": 3, "completion_tokens": 5,
                                "cost": 0.0015, "via_gateway": "openrouter", "model": "openai/gpt",
                                "task_id": "task-1", "work_session_id": "sess-1", "session_id": "sess-1",
                                "agent": "chat", "attribution": "registered"})
        self.assertEqual(list(json.loads(event["process_json"], object_pairs_hook=list)),
                         sorted(body.items()))  # keys sorted, as serde_json writes them

    def test_usage_once_keeps_distinct_keys_and_skips_a_repeat(self) -> None:
        usage = ProviderUsage("claude", "claude", prompt_tokens=1)
        with open_hub() as hub:
            self.assertIsNotNone(usage_store.record_provider_usage_once(hub, usage, "s:a"))
            self.assertIsNone(usage_store.record_provider_usage_once(hub, usage, " s:a "))
            self.assertIsNotNone(usage_store.record_provider_usage_once(hub, usage, "s:b"))
            self.assertEqual(len(self.rows(hub, "provider.usage")), 2)
            # A blank key records plainly; nothing measured writes no key.
            self.assertIsNotNone(usage_store.record_provider_usage_once(hub, usage, "  "))
            self.assertIsNone(usage_store.record_provider_usage_once(hub, ProviderUsage("c", "c"), "s:c"))
            keys = [r[0] for r in hub.conn.execute("SELECT usage_key FROM harness_spend_keys")]
            self.assertEqual(sorted(keys), ["s:a", "s:b"])

    def test_latest_absolute_spend_key_is_newest_for_that_session_only(self) -> None:
        usage = ProviderUsage("mistral", "mistral", prompt_tokens=1)
        with open_hub() as hub:
            for key in ("aaa:abs:1:na:na", "aaa:abs:2:na:na", "aaa-more:abs:9:na:na", "aa:abs:3:na:na"):
                usage_store.record_provider_usage_once(hub, usage, key)
            latest = lambda s: usage_store.latest_absolute_spend_key(hub, s)  # noqa: E731
            self.assertEqual(latest("aaa"), "aaa:abs:2:na:na")
            self.assertEqual(latest("aaa-more"), "aaa-more:abs:9:na:na")
            self.assertEqual(latest("aa"), "aa:abs:3:na:na")
            self.assertIsNone(latest("zzz"))
            self.assertIsNone(latest("  "))

    def test_commit_absolute_spend_rejects_a_stale_baseline(self) -> None:
        def usage(prompt: int) -> ProviderUsage:
            return ProviderUsage("mistral", "mistral", prompt_tokens=prompt)

        with open_hub() as hub:
            commit = usage_store.commit_absolute_spend
            self.assertEqual(commit(hub, "sess", None, usage(10), "sess:abs:1:10:na:na"), "committed")
            self.assertEqual(commit(hub, "sess", None, usage(20), "sess:abs:1:20:na:na"), "stale")
            self.assertEqual(commit(hub, "sess", "sess:abs:1:10:na:na", usage(10), "sess:abs:1:10:na:na"),
                             "duplicate")
            self.assertEqual(len(self.rows(hub, "provider.usage")), 1)
            with self.assertRaises(StoreError):
                commit(hub, "sess", None, ProviderUsage("m", "m"), "sess:abs:2:na:na:na")
            self.assertEqual(audit.verify_audit_chain(hub.conn), 1)


class QuotaSnapshotTest(StoreCase):
    def test_skips_when_nothing_measured_and_dedupes_unchanged(self) -> None:
        with open_hub() as hub:
            self.assertIsNone(usage_store.record_quota_snapshot(hub, "deepseek"))
            first = usage_store.record_quota_snapshot(hub, "deepseek", 12.5)
            self.assertEqual(first["operation"], "quota.snapshot")
            self.assertIsNone(usage_store.record_quota_snapshot(hub, "deepseek", 12.5))
            self.assertIsNotNone(usage_store.record_quota_snapshot(hub, "deepseek", 10.0))
            self.assertEqual(len(audit.list_audit_events(hub.conn)), 2)

    def test_rejects_negative_or_non_finite_balance_and_blank_provider(self) -> None:
        with open_hub() as hub:
            for bad in (-1.0, float("nan"), float("inf")):
                with self.assertRaises(StoreError):
                    usage_store.record_quota_snapshot(hub, "deepseek", bad)
            with self.assertRaises(StoreError):
                usage_store.record_quota_snapshot(hub, "  ", 1.0)

    def test_row_shape_matches_the_audit_fixture(self) -> None:
        fixture = next(e for e in load_fixture("audit", "shape.json")["events"]
                       if e["operation"] == "quota.snapshot")
        with open_hub() as hub:
            event = usage_store.record_quota_snapshot(hub, "deepseek", 12.5)
            data_dir = str(hub.data_dir)
        self.assertEqual(event["process_json"], fixture["process_json"])
        self.assertEqual((event["root_path"], event["path"]), (data_dir, data_dir))
        self.assertEqual(fixture["root_path"], "<data_dir>")
        self.assertEqual(event["status"], fixture["status"])
        self.assertIsNone(event["content_hash"])

    def test_refresh_records_the_first_window_and_balance_total(self) -> None:
        quota = {"provider": "kimi", "windows": [{"label": " 5h limit ", "used_percent": 42}],
                 "balance_info": {"currency": "USD", "total": 20.0}}
        self.assertEqual(quotas.snapshot_of(quota), {"provider": "kimi", "balance": 20.0,
                                                     "used_percent": 42, "window_label": " 5h limit "})
        quotas.record_snapshot_best_effort(quota, self.data)
        quotas.record_snapshot_best_effort({"provider": "", "windows": []}, self.data)  # error swallowed
        with open_hub() as hub:
            rows = self.rows(hub, "quota.snapshot")
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0]["process_json"]),
                         {"kind": "quota.snapshot", "provider": "kimi", "balance": 20.0, "used_percent": 42,
                          "window_label": "5h limit"})


if __name__ == "__main__":
    unittest.main()
