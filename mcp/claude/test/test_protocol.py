"""``crates/claude/src/main/protocol.rs`` tests: tool schemas and result text."""

from __future__ import annotations

import unittest

import channel_support  # noqa: F401  (paths)
from events import ChannelEvent
from protocol import (
    check_inbox_outcome, check_inbox_tool_schema, format_quiet_events, reply_outcome, reply_tool_schema,
)


def sample_event(kind: str, sender: str, body: str) -> ChannelEvent:
    return ChannelEvent("msg-1", sender, None, kind, None, body)


class ProtocolTest(unittest.TestCase):
    def test_reply_tool_schema_requires_text_only(self) -> None:
        self.assertEqual(reply_tool_schema()["inputSchema"]["required"], ["text"])

    def test_check_inbox_tool_schema_takes_no_arguments(self) -> None:
        schema = check_inbox_tool_schema()
        self.assertEqual(schema["name"], "check_inbox")
        self.assertEqual(schema["inputSchema"]["properties"], {})

    def test_format_quiet_events_reports_when_nothing_is_waiting(self) -> None:
        self.assertEqual(format_quiet_events([]), "No new messages.")

    def test_format_quiet_events_renders_one_line_per_message(self) -> None:
        events = [sample_event("message", "grok", "hey"), sample_event("handoff", "gemini", "handing this off")]
        self.assertEqual(format_quiet_events(events), "[message] grok: hey\n[handoff] gemini: handing this off")

    def test_check_inbox_outcome_reports_success_and_failure_distinctly(self) -> None:
        self.assertEqual(check_inbox_outcome([sample_event("message", "grok", "hi")], []),
                         ("[message] grok: hi", False))
        self.assertEqual(check_inbox_outcome([], []), ("No new messages.", False))
        text, is_error = check_inbox_outcome("invalid argument: bad", [])
        self.assertTrue(is_error)
        self.assertEqual(text, "failed to check inbox: invalid argument: bad")

    def test_check_inbox_outcome_shows_buffered_disturb_events_first(self) -> None:
        task = ChannelEvent("msg-task", "human", "sess-9", "message", "t-1", "do the thing")
        self.assertEqual(check_inbox_outcome([sample_event("message", "grok", "fyi")], [task]),
                         ("⚡ [GOAL] human (session sess-9, msg msg-task): do the thing\n[message] grok: fyi", False))

    def test_disturb_only_and_wake_tags(self) -> None:
        """Not a Rust test: a wake is tagged WAKE, and no quiet line is added when there is none."""
        wake = ChannelEvent("m", "grok", None, "wake", None, "up")
        self.assertEqual(check_inbox_outcome([], [wake]), ("⚡ [WAKE] grok (session -, msg m): up", False))

    def test_reply_outcome_reports_success_and_failure_distinctly(self) -> None:
        self.assertEqual(reply_outcome({"id": "msg-1", "from_agent": "claude", "to_agent": "human"}),
                         ("relayed to Hub as message msg-1", False))
        self.assertTrue(reply_outcome("invalid argument: bad")[1])


if __name__ == "__main__":
    unittest.main()
