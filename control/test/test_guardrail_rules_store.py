"""Guardrail rule writes (``store/guardrails.py``: add, enable/disable, remove).

``test_rules_round_trip_scope_and_toggle`` is ported from ``crates/hub/src/store/tests/guardrails.rs``;
the validate and serialization cases follow ``guardrails/builtin.rs`` (``GuardrailSpec::validate``
and serde's internally tagged layout). Screening through rules written here is in
``test_guardrail_rules_screening.py``.
"""

from __future__ import annotations

import json
import os
import unittest

import golden_support as g
from src.agents.store import StoreError, open_hub
from src.agents.store import guardrails as gr
from src.agents.store.clock import now_rfc3339


def deny(*phrases: str) -> dict:
    return {"kind": "deny_phrases", "phrases": list(phrases), "case_insensitive": True}


class GuardrailRulesTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub().__enter__()
        self.addCleanup(self.hub.__exit__, None, None, None)
        self.ws = str(self.tmp / "ws")

    def test_rules_round_trip_scope_and_toggle(self) -> None:
        """tests/guardrails.rs rules_round_trip_scope_and_toggle."""
        hub, ws = self.hub, self.ws
        glob = gr.add_guardrail(hub, "no-force", None, gr.INPUT, gr.BLOCKING, deny("force-push"))
        scoped = gr.add_guardrail(hub, "short", ws, gr.OUTPUT, gr.PARALLEL, {"kind": "max_chars", "max": 10})
        self.assertIsNone(glob["workspace"])
        self.assertEqual(scoped["workspace"], ws)
        self.assertEqual(len(gr.list_guardrails(hub, None)), 2)
        self.assertEqual(len(gr.list_guardrails(hub, "/elsewhere")), 1)
        self.assertEqual(len(gr.effective_guardrails(hub, gr.OUTPUT, ws)), 1)
        self.assertEqual(gr.effective_guardrails(hub, gr.OUTPUT, "/elsewhere"), [])

        gr.set_guardrail_enabled(hub, scoped["id"], False)
        self.assertEqual(gr.effective_guardrails(hub, gr.OUTPUT, ws), [])
        gr.remove_guardrail(hub, glob["id"])
        with self.assertRaises(StoreError) as caught:
            gr.remove_guardrail(hub, glob["id"])
        self.assertEqual((caught.exception.kind, str(caught.exception)), ("not_found", f"not found: {glob['id']}"))

        with self.assertRaisesRegex(StoreError, r"^invalid argument: max_chars needs max > 0$"):
            gr.add_guardrail(hub, "bad", None, gr.INPUT, gr.BLOCKING, {"kind": "max_chars", "max": 0})
        with self.assertRaisesRegex(StoreError, "^invalid argument: guardrail workspace must be an absolute path$"):
            gr.add_guardrail(hub, "rel", "relative/ws", gr.INPUT, gr.BLOCKING, deny("x"))

    def test_validation_texts_and_order(self) -> None:
        """``add_guardrail``: name, then ``validate``, then the workspace; nothing is written on a refusal."""
        cases = [
            (("  ", None, deny("x")), "guardrail name must not be empty"),
            (("n", "relative", deny(" ", "")), "deny_phrases needs at least one non-empty phrase"),
            (("n", None, {"kind": "require_phrases", "phrases": [], "case_insensitive": False}),
             "require_phrases needs at least one non-empty phrase"),
            (("n", "relative", {"kind": "no_secrets"}), "guardrail workspace must be an absolute path"),
        ]
        for (name, workspace, spec), text in cases:
            with self.assertRaises(StoreError) as caught:
                gr.add_guardrail(self.hub, name, workspace, gr.INPUT, gr.BLOCKING, spec)
            self.assertEqual(str(caught.exception), f"invalid argument: {text}")
        self.assertEqual(gr.list_guardrails(self.hub, None), [])

    def test_stored_spec_json_is_serde_tagged_order(self) -> None:
        """``serde_json::to_string(&spec)``: the tag first, then fields in declaration order."""
        specs = [
            (deny("a", "b"), '{"kind":"deny_phrases","phrases":["a","b"],"case_insensitive":true}'),
            ({"kind": "require_phrases", "phrases": ["é\n"], "case_insensitive": False},
             '{"kind":"require_phrases","phrases":["é\\n"],"case_insensitive":false}'),
            ({"kind": "max_chars", "max": 18446744073709551615}, '{"kind":"max_chars","max":18446744073709551615}'),
            ({"kind": "no_secrets"}, '{"kind":"no_secrets"}'),
        ]
        for spec, text in specs:
            rule = gr.add_guardrail(self.hub, " name ", f" {self.ws} ", gr.OUTPUT, gr.PARALLEL, spec)
            stored = self.hub.conn.execute("SELECT spec_json, name, workspace_path FROM guardrail_rules WHERE id = ?",
                                           (rule["id"],)).fetchone()
            self.assertEqual(stored, (text, "name", self.ws))
            self.assertEqual(rule["spec"], gr.parse_spec(text))

    def test_enable_toggles_and_unknown_ids_are_not_found(self) -> None:
        rule = gr.add_guardrail(self.hub, "n", None, gr.INPUT, gr.BLOCKING, {"kind": "no_secrets"})
        self.assertTrue(rule["enabled"])
        self.assertFalse(gr.set_guardrail_enabled(self.hub, rule["id"], False)["enabled"])
        self.assertTrue(gr.set_guardrail_enabled(self.hub, rule["id"], True)["enabled"])
        with self.assertRaisesRegex(StoreError, "^not found: missing$"):
            gr.set_guardrail_enabled(self.hub, "missing", True)
        self.assertIsNone(gr.get_guardrail(self.hub, "missing"))

    def test_rule_json_drops_only_a_missing_workspace(self) -> None:
        """``#[serde(skip_serializing_if = "Option::is_none")] workspace``; field order kept."""
        glob = gr.add_guardrail(self.hub, "n", None, gr.INPUT, gr.BLOCKING, {"kind": "no_secrets"})
        scoped = gr.add_guardrail(self.hub, "n", self.ws, gr.INPUT, gr.BLOCKING, {"kind": "no_secrets"})
        self.assertEqual(list(gr.rule_json(glob)), ["id", "name", "stage", "mode", "spec", "enabled", "created_at"])
        self.assertEqual(list(gr.rule_json(scoped))[2], "workspace")

    def test_sync_lock_refuses_writes(self) -> None:
        rule = gr.add_guardrail(self.hub, "n", None, gr.INPUT, gr.BLOCKING, {"kind": "no_secrets"})
        lock = self.hub.data_dir / "sync" / "lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": now_rfc3339(), "action": "push"}))
        for write in (lambda: gr.add_guardrail(self.hub, "m", None, gr.INPUT, gr.BLOCKING, {"kind": "no_secrets"}),
                      lambda: gr.set_guardrail_enabled(self.hub, rule["id"], False),
                      lambda: gr.remove_guardrail(self.hub, rule["id"])):
            with self.assertRaisesRegex(StoreError, "hub is locked for cloud sync"):
                write()
        self.assertEqual([r["enabled"] for r in gr.list_guardrails(self.hub, None)], [True])


if __name__ == "__main__":
    unittest.main()
