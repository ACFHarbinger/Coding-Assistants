"""The hub side of the bridge: ``hub/src/bridge/channels/claude/{events,reply,permissions,acceptance}.rs``.

Each test names the Rust test it ports. Every test runs on a fresh temp hub.
"""

from __future__ import annotations

from pathlib import Path

from channel_support import TempHub

from events import (
    CLAUDE_AGENT_ID, poll_channel_events, poll_quiet_channel_events, session_id_from_subject,
)
from permissions import (
    ALLOWED, DENIED, PENDING, get_permission_request, record_permission_request, resolve_permission_request,
)
from reply import record_channel_reply
from src.agents.store import audit
from src.agents.store.agents import upsert_agent
from src.agents.store.errors import StoreError
from src.agents.store.messages import send_message
from src.agents.store.sessions import create_work_session
from src.agents.store.team import is_team_member, set_team_member


def enroll(hub, agent_id: str) -> None:  # noqa: ANN001
    upsert_agent(hub, agent_id, agent_id)
    set_team_member(hub, agent_id, True)


class EventsTest(TempHub):
    def test_poll_only_returns_events_from_enrolled_senders(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "wake", "from an enrolled sender")
            send_message(hub, "unknown-stray-id", CLAUDE_AGENT_ID, "wake", "from an unenrolled sender")
            events = poll_channel_events(hub)
            self.assertEqual([(e.from_agent, e.body) for e in events], [("grok", "from an enrolled sender")])
            self.assertEqual(poll_channel_events(hub), [])  # drained and acked

    def test_poll_extracts_session_id_from_the_channel_subject_convention(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "wake", "session-scoped", "channel:session:abc-123:message")
            self.assertEqual(poll_channel_events(hub)[0].session_id, "abc-123")

    def test_poll_channel_events_ignores_plain_untagged_messages(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "just chatting, not urgent")
            self.assertEqual(poll_channel_events(hub), [])
            quiet = poll_quiet_channel_events(hub)
            self.assertEqual([e.body for e in quiet], ["just chatting, not urgent"])

    def test_poll_channel_events_disturbs_for_task_tagged_plain_messages_too(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "/goal [GOAL] please do the thing",
                         task_id="task-1")
            events = poll_channel_events(hub)
            self.assertEqual([e.task_id for e in events], ["task-1"])
            self.assertEqual(poll_quiet_channel_events(hub), [])

    def test_poll_quiet_channel_events_only_returns_events_from_enrolled_senders(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "quiet from enrolled")
            send_message(hub, "unknown-stray-id", CLAUDE_AGENT_ID, "message", "quiet from unenrolled")
            self.assertEqual([e.from_agent for e in poll_quiet_channel_events(hub)], ["grok"])
            self.assertEqual(poll_quiet_channel_events(hub), [])

    def test_handoff_and_system_kinds_are_quiet(self) -> None:
        """Not a Rust test: ``is_disturbing`` is only wake or a task tag."""
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "handoff", "handing this off")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "system", "heartbeat")
            send_message(hub, "grok", "someone-else", "wake", "not for claude")
            self.assertEqual(poll_channel_events(hub), [])
            self.assertEqual(sorted(e.kind for e in poll_quiet_channel_events(hub)), ["handoff", "system"])

    def test_session_id_from_subject(self) -> None:
        """Not a Rust test: the subject convention's edge cases (``strip_prefix`` then ``split(':')``)."""
        self.assertEqual(session_id_from_subject(None), None)
        self.assertEqual(session_id_from_subject("team:x"), None)
        self.assertEqual(session_id_from_subject("channel:session:s1"), "s1")
        self.assertEqual(session_id_from_subject("channel:session:"), "")
        self.assertEqual(session_id_from_subject("channel:session:s1:reply:u"), "s1")


class ReplyTest(TempHub):
    def test_reply_routes_to_the_original_senders_and_falls_back_to_human(self) -> None:
        with self.hub() as hub:
            enroll(hub, "grok")
            original = send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "question")
            reply = record_channel_reply(hub, original["id"], None, "answer")
            self.assertEqual((reply["from_agent"], reply["to_agent"]), ("claude", "grok"))
            fallback = record_channel_reply(hub, None, None, "unprompted note")
            self.assertEqual(fallback["to_agent"], "human")

    def test_reply_gives_each_session_scoped_reply_a_distinct_subject(self) -> None:
        with self.hub() as hub:
            upsert_agent(hub, "human", "human")
            session = create_work_session(hub, "acceptance", ["human"])
            first = record_channel_reply(hub, None, session["id"], "first reply")
            second = record_channel_reply(hub, None, session["id"], "second reply")
        self.assertNotEqual(first["subject"], second["subject"])
        self.assertEqual(session_id_from_subject(first["subject"]), session["id"])
        self.assertEqual(session_id_from_subject(second["subject"]), session["id"])

    def test_reply_rejects_an_empty_body(self) -> None:
        with self.hub() as hub, self.assertRaises(StoreError) as caught:
            record_channel_reply(hub, None, None, "   ")
        self.assertEqual(str(caught.exception), "invalid argument: Channel reply body must not be empty")


class PermissionsTest(TempHub):
    def test_permission_request_starts_pending_and_is_never_auto_approved(self) -> None:
        with self.hub() as hub:
            record_permission_request(hub, "req-1", "Bash", "run tests", "cargo test")
            self.assertEqual(get_permission_request(hub, "req-1"), PENDING)
            watched = Path(self.home) / "watched"
            watched.mkdir()
            audit.record_audit_event(hub, str(watched), "file.rs", "modified", "{}")
            self.assertEqual(get_permission_request(hub, "req-1"), PENDING)

    def test_permission_request_resolves_only_through_explicit_human_action(self) -> None:
        with self.hub() as hub:
            record_permission_request(hub, "req-2", "Write", "edit file", "src/lib.rs")
            self.assertEqual(resolve_permission_request(hub, "req-2", True), ALLOWED)
            self.assertEqual(get_permission_request(hub, "req-2"), ALLOWED)

    def test_permission_request_can_be_denied(self) -> None:
        with self.hub() as hub:
            record_permission_request(hub, "req-3", "Bash", "rm -rf", "dangerous")
            self.assertEqual(resolve_permission_request(hub, "req-3", False), DENIED)

    def test_resolving_an_unknown_request_id_fails(self) -> None:
        with self.hub() as hub, self.assertRaises(StoreError) as caught:
            resolve_permission_request(hub, "does-not-exist", True)
        self.assertEqual(str(caught.exception), "not found: pending Channel permission request does-not-exist")

    def test_unrecorded_and_blank_requests(self) -> None:
        """Not a Rust test: no row is None; a blank id is refused with Rust's text."""
        with self.hub() as hub:
            self.assertIsNone(get_permission_request(hub, "never"))
            with self.assertRaises(StoreError) as caught:
                record_permission_request(hub, " \t", "Bash", "", "")
        self.assertEqual(str(caught.exception), "invalid argument: permission request_id must not be empty")

    def test_the_latest_row_for_a_repeated_request_id_wins(self) -> None:
        """Not a Rust test: ``rfind`` over the chain, as Rust reads it."""
        with self.hub() as hub:
            record_permission_request(hub, "req", "Bash", "", "")
            resolve_permission_request(hub, "req", True)
            record_permission_request(hub, "req", "Bash", "", "")
            self.assertEqual(get_permission_request(hub, "req"), PENDING)
            self.assertEqual(audit.verify_audit_chain(hub.conn), 2)


class AcceptanceTest(TempHub):
    def test_c14_3_channel_bridge_full_round_trip(self) -> None:
        """acceptance.rs c14_3_channel_bridge_full_round_trip."""
        with self.hub() as hub:
            upsert_agent(hub, "orchestrator", "Orchestrator")
            set_team_member(hub, "orchestrator", True)
            self.assertTrue(is_team_member(hub, "orchestrator"))
            task = send_message(hub, "orchestrator", "claude", "message",
                                "please implement the feature described in task-42",
                                "channel:session:sess-001:inbox", task_id="task-42")
            (event,) = poll_channel_events(hub)
            self.assertEqual((event.from_agent, event.task_id, event.session_id, event.message_id),
                             ("orchestrator", "task-42", "sess-001", task["id"]))
            self.assertEqual(poll_channel_events(hub), [])
            send_message(hub, "orchestrator", "claude", "message", "just a status update, no rush")
            self.assertEqual(poll_channel_events(hub), [])
            quiet = poll_quiet_channel_events(hub)
            self.assertEqual([(e.body, e.from_agent) for e in quiet],
                             [("just a status update, no rush", "orchestrator")])
            self.assertEqual(poll_quiet_channel_events(hub), [])
            reply = record_channel_reply(hub, task["id"], None, "Done — feature implemented and tests green.")
            self.assertEqual((reply["from_agent"], reply["to_agent"]), ("claude", "orchestrator"))
            record_permission_request(hub, "perm-req-001", "Bash", "run the integration test suite",
                                      "cargo test --workspace")
            self.assertEqual(get_permission_request(hub, "perm-req-001"), PENDING)
            send_message(hub, "orchestrator", "claude", "system", "heartbeat")
            self.assertEqual(get_permission_request(hub, "perm-req-001"), PENDING)
            self.assertEqual(resolve_permission_request(hub, "perm-req-001", True), ALLOWED)
            self.assertEqual(get_permission_request(hub, "perm-req-001"), ALLOWED)
            with self.assertRaises(StoreError):
                resolve_permission_request(hub, "does-not-exist", True)
