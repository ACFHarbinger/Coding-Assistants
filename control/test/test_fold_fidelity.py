"""Points where a duplicate port differed from its owner, folded by lane F1.

Each case pins the owner's behaviour, which follows the Rust named beside it. The removed copy
answered differently.
"""

from __future__ import annotations

import shutil
import unittest

import golden_support as g

from src.agents.harness.hermes_spawn import hermes_disk_session_id
from src.agents.harness.kimi_spawn import kimi_disk_session_id
from src.agents.providers import values
from src.agents.store import guardrails, handoff_filter, jsontext, open_hub, schedule_handoff, slice_stamp, tagged
from src.agents.store import tasks, tasks_handoff, team, text, wakes_serde
from src.agents.store.errors import StoreError
from src.agents.store.messages import send_message
from src.agents.store.tasks_steps import parse_step


class OneCopyTest(unittest.TestCase):
    def test_rust_lines_keeps_a_bare_final_cr(self) -> None:
        # core str::lines: "\r" goes only with the "\n" after it (the schedule and provider copies dropped it).
        self.assertEqual(text.rust_lines("a\r\nb\r"), ["a", "b\r"])
        self.assertEqual(text.rust_lines("a\n"), ["a"])
        self.assertIs(values.rust_lines, text.rust_lines)

    def test_f64_display_has_one_copy(self) -> None:
        self.assertIs(values.f64_display, jsontext.f64_display)
        self.assertIs(wakes_serde.f64_display, jsontext.f64_display)
        cases = ((0.1, "0.1"), (1e21, "1000000000000000000000"), (-0.0, "-0"), (3.0, "3"), (float("nan"), "NaN"),
                 (float("-inf"), "-inf"))
        for value, shown in cases:
            with self.subTest(value=value):
                self.assertEqual(jsontext.f64_display(value), shown)


class GuardrailTest(unittest.TestCase):
    def test_secret_tokens_split_on_rust_whitespace_only(self) -> None:
        # guardrails/builtin.rs secret_shape: char::is_whitespace, which \x1f is not (str.isspace says it is).
        self.assertIsNone(guardrails.secret_shape("xx\x1fsk-" + "a" * 20))
        self.assertEqual(guardrails.secret_shape("xx sk-" + "a" * 20), 'token with prefix "sk-" (23 chars)')

    def test_phrases_are_shown_with_rust_debug(self) -> None:
        # builtin.rs format!("{p:?}"): Rust 1.99 escapes a no-break space; the workflow copy did not.
        spec = guardrails.parse_spec('{"kind":"deny_phrases","phrases":["a\\u00a0b"]}')
        self.assertEqual(guardrails.check(spec, "x a b"), (True, 'denied phrase present: "a\\u{a0}b"'))

    def test_a_spec_serde_refuses_fails_the_read(self) -> None:
        # store/guardrails.rs map_rule reads spec_json with serde_json::from_str.
        for text_ in ('{"kind":"no_secrets","x":1e400}', '{"kind":"deny_phrases","phrases":["\\ud800"]}'):
            with self.subTest(spec=text_), self.assertRaises(guardrails.SpecError):
                guardrails.parse_spec(text_)


class HandoffTest(unittest.TestCase):
    def test_tool_noise_reads_json_as_serde(self) -> None:
        # handoff_filter.rs is_tool_noise: a line serde refuses is not noise (the schedule copy used json.loads).
        self.assertTrue(handoff_filter.is_tool_noise('{"type":"VIEW_FILE"}'))
        for line in ('{"type":"VIEW_FILE","x":NaN}', '{"type":"VIEW_FILE","x":1e400}',
                     '{"type":"VIEW_FILE","x":"\\ud800"}', '{"type":"VIEW_FILE","x":' + "[" * 130 + "]" * 130 + "}"):
            with self.subTest(line=line[:40]):
                self.assertFalse(handoff_filter.is_tool_noise(line))

    def test_schedule_priority_must_be_a_json_number(self) -> None:
        # handoff_filter.rs validate_handoff_metadata: a serde Value never holds NaN or inf.
        for bad in (float("inf"), float("nan")):
            with self.subTest(priority=bad), self.assertRaises(StoreError) as caught:
                schedule_handoff.validate_schedule_handoff_options({"priority": bad}, None)
            self.assertEqual(str(caught.exception), "invalid argument: handoff_metadata.priority must be a string or number")
        schedule_handoff.validate_schedule_handoff_options({"priority": 2.5}, "cap:3")

    def test_schedules_share_the_workflow_prior_context(self) -> None:
        self.assertIs(schedule_handoff.prior_lines, tasks_handoff.prior_lines)
        self.assertIs(schedule_handoff.render_filtered, tasks_handoff.render_filtered)


class OwnerSideEffectTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)

    def test_prior_context_keeps_a_bare_final_cr(self) -> None:
        # tasks/handoff.rs prior_lines: body.lines().
        task = tasks.create_task(self.hub, "t", None, [parse_step({"agent": "a", "instruction": "x"})], 4, False)
        send_message(self.hub, "a", "human", "message", "first\nlast\r", None, None, task["id"])
        texts = [line.text for line in tasks_handoff.prior_lines(self.hub, task["id"], None)]
        self.assertEqual(texts[-2:], ["first", "last\r"])

    def test_a_corrupt_wake_policy_is_shown_with_serde_text(self) -> None:
        # policies/mod.rs:31 "wake_policy JSON corrupt: {e}", e being serde_json's error with its position.
        team.set_team_member(self.hub, "grok", True)
        self.hub.conn.execute("INSERT INTO meta(key, value) VALUES ('wake_policy', '{\"default_requires_human_gate\":true}')")
        outcome = tagged.send_tagged_message(self.hub, "human", ["grok"], False, True, "hello")[0]
        self.assertEqual(outcome["reason"], "wake request denied: invalid argument: wake_policy JSON corrupt: "
                                            "missing field `allow_auto_wake` at line 1 column 36")

    def test_a_blocked_wake_file_is_rusts_io_error(self) -> None:
        # messages/wakes.rs:100 fs::write(..)? -> HubError::Io, shown as io::Error's Display.
        task = tasks.create_task(self.hub, "t", None, [parse_step({"agent": "a", "instruction": "x"})], 4, False)
        wake_dir = self.hub.data_dir / "wake"
        shutil.rmtree(wake_dir)
        wake_dir.write_text("blocked", encoding="utf-8")
        with self.assertRaises(StoreError) as caught:
            tasks.advance_task(self.hub, task["id"], None, None)
        self.assertEqual(str(caught.exception), "io: Not a directory (os error 20)")


class ParkedOwnerTest(unittest.TestCase):
    def test_disk_session_ids(self) -> None:
        for fn in (kimi_disk_session_id, hermes_disk_session_id):
            with self.subTest(fn=fn.__name__):
                self.assertEqual(fn(" managed-abc "), "abc")
                self.assertEqual(fn("abc"), "abc")
                self.assertIsNone(fn("pending"))
                self.assertIsNone(fn("  "))
                self.assertIsNone(fn("managed-"))

    def test_slice_stamp(self) -> None:
        stamp = slice_stamp.registered(" t1 ", "", "grok")
        self.assertEqual(stamp, {"task_id": "t1", "work_session_id": None, "agent": "grok", "attribution": "registered"})
        self.assertEqual(slice_stamp.apply(stamp, {"kind": "x"}),
                         {"kind": "x", "task_id": "t1", "agent": "grok", "attribution": "registered"})
        both = slice_stamp.registered(None, "s1", None)
        self.assertEqual(slice_stamp.apply(both, {})["session_id"], "s1")
        self.assertEqual(slice_stamp.apply(slice_stamp.unknown(), {}), {"attribution": "unknown"})
        self.assertEqual([slice_stamp.parse_attribution(v) for v in (" observed ", "bogus", None)],
                         ["observed", "unknown", "unknown"])


if __name__ == "__main__":
    unittest.main()
