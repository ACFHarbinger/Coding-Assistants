"""Turn markers (``agent/turn_markers.py``), ported from the ``#[cfg(test)]`` module of
``src-tauri/src/agent/turn_markers.rs``."""

from __future__ import annotations

import unittest

from src.agents.agent import suborch
from src.agents.agent.turn_markers import (
    AskAgentCall,
    AskAgentMalformed,
    AskUser,
    Finished,
    Suborch,
    ask_agent,
    ask_user_question,
    continuation,
)


class TurnMarkersRustTest(unittest.TestCase):
    def test_ask_user_wins_over_a_suborch_and_an_ask_agent(self) -> None:
        # turn_markers.rs: ask_user_wins_over_a_suborch_and_an_ask_agent
        response = "[[ASK_AGENT:Reviewer]] look\n[[SUBORCH:Router]] classify\n[[ASK_USER]]\nWhich file?"
        self.assertEqual(continuation(response, True), AskUser("Which file?"))

    def test_empty_ask_user_is_still_an_ask_user(self) -> None:
        # turn_markers.rs: empty_ask_user_is_still_an_ask_user
        self.assertEqual(continuation("done\n[[ASK_USER]]   ", False), AskUser(""))

    def test_suborch_wins_over_ask_agent_when_the_caller_parsed_one(self) -> None:
        # turn_markers.rs: suborch_wins_over_ask_agent_when_the_caller_parsed_one
        response = "[[ASK_AGENT:Reviewer]] hi\n[[SUBORCH:Router]] classify"
        self.assertEqual(continuation(response, True), Suborch())
        self.assertEqual(continuation(response, False),
                         AskAgentCall("Reviewer", "hi\n[[SUBORCH:Router]] classify"))

    def test_ask_agent_reads_role_and_trimmed_question(self) -> None:
        # turn_markers.rs: ask_agent_reads_role_and_trimmed_question
        self.assertEqual(ask_agent("note\n[[ASK_AGENT:Writer]]  draft the notes  "),
                         AskAgentCall("Writer", "draft the notes"))

    def test_unclosed_ask_agent_is_malformed_and_does_not_finish_the_turn(self) -> None:
        # turn_markers.rs: unclosed_ask_agent_is_malformed_and_does_not_finish_the_turn
        self.assertEqual(continuation("[[ASK_AGENT:Writer] forgot the closer", False), AskAgentMalformed())

    def test_prose_finishes_the_turn(self) -> None:
        # turn_markers.rs: prose_finishes_the_turn
        self.assertEqual(continuation("WRITE: notes.txt means overwrite, in prose.", False), Finished())
        self.assertIsNone(ask_user_question("no marker"))
        self.assertIsNone(ask_agent("no marker"))


class TurnMarkersRulesTest(unittest.TestCase):
    def test_role_is_not_trimmed_and_question_uses_rust_whitespace(self) -> None:
        self.assertEqual(ask_agent("[[ASK_AGENT: Writer ]]　q　"), AskAgentCall(" Writer ", "q"))
        # U+001C is not Rust whitespace, so it stays
        self.assertEqual(ask_user_question("[[ASK_USER]]\x1cq"), "\x1cq")

    def test_first_marker_counts(self) -> None:
        self.assertEqual(ask_user_question("[[ASK_USER]] a [[ASK_USER]] b"), "a [[ASK_USER]] b")
        self.assertEqual(ask_agent("[[ASK_AGENT:A]] x [[ASK_AGENT:B]] y"), AskAgentCall("A", "x [[ASK_AGENT:B]] y"))


class SuborchParseRustTest(unittest.TestCase):
    def test_parse_reads_role_and_instruction(self) -> None:
        # suborch.rs: parse_reads_role_and_instruction
        parsed = suborch.parse("plan it\n[[SUBORCH:Router]] classify as bug or feature")
        self.assertEqual((parsed.role, parsed.instruction), ("Router", "classify as bug or feature"))
        self.assertIsNone(suborch.parse("no marker"))
        self.assertIsNone(suborch.parse("[[SUBORCH:]] empty"))
        self.assertIsNone(suborch.parse("[[SUBORCH:Router"))

    def test_parse_defaults_an_empty_instruction(self) -> None:
        # suborch.rs: parse_defaults_an_empty_instruction
        self.assertIn("Classify", suborch.parse("[[SUBORCH:Router]]").instruction)

    def test_role_is_trimmed(self) -> None:
        self.assertEqual(suborch.parse("[[SUBORCH:  Router ]] go").role, "Router")
        self.assertIsNone(suborch.parse("[[SUBORCH:   ]] go"))


if __name__ == "__main__":
    unittest.main()
