"""W4: the doc's Mermaid block must equal the one generated from the table."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.core import fsm_diagram
from src.core.fsm import Machine
from src.dashboard.overseer.tasks import TASK_MACHINE
from rp_host import HOST, needs_host

DOC = HOST / "docs" / "planning" / "state-machines.md"
BEGIN = "<!-- fsm-diagram:begin TASK_MACHINE -->"
END = "<!-- fsm-diagram:end -->"


def _toy() -> Machine:
    return Machine("toy", states=("a", "b", "c"), initial="a", terminal={"c"},
                   transitions={"b": {"c", "a"}, "a": {"b"}, "c": set()})


class MermaidTests(unittest.TestCase):
    def test_output_is_sorted_and_deterministic(self):
        text = fsm_diagram.mermaid(_toy())
        self.assertEqual(text.splitlines(), [
            "stateDiagram-v2", "    [*] --> a", "    a --> b", "    b --> a", "    b --> c",
            "    c --> [*]"])
        self.assertEqual(text, fsm_diagram.mermaid(_toy()))

    def test_task_machine_has_no_terminal_exit(self):
        self.assertNotIn("--> [*]", fsm_diagram.mermaid(TASK_MACHINE))


class DocTests(unittest.TestCase):
    @needs_host("docs/planning/state-machines.md")
    def test_committed_doc_is_current(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertEqual(fsm_diagram.stale_blocks(text), [])
        self.assertIn(fsm_diagram.mermaid(TASK_MACHINE), text)

    @needs_host("docs/planning/state-machines.md")
    def test_edited_table_fails_then_regeneration_fixes(self):
        text = DOC.read_text(encoding="utf-8")
        edited = Machine("task_board", states=TASK_MACHINE.states, initial="pending", terminal=(),
                         transitions={**TASK_MACHINE.transitions,
                                      "done": {"pending", "in_progress"}})
        self.assertEqual(fsm_diagram.stale_blocks(text, {**fsm_diagram.machines(), "TASK_MACHINE": edited}), ["TASK_MACHINE"])
        fixed = fsm_diagram.regenerate(text, {**fsm_diagram.machines(), "TASK_MACHINE": edited})
        self.assertNotEqual(fixed, text)
        self.assertEqual(fsm_diagram.stale_blocks(fixed, {**fsm_diagram.machines(), "TASK_MACHINE": edited}), [])

    @needs_host("docs/planning/state-machines.md")
    def test_hand_edited_block_is_stale(self):
        text = DOC.read_text(encoding="utf-8").replace("    done --> pending", "    done --> rejected")
        self.assertEqual(fsm_diagram.stale_blocks(text), ["TASK_MACHINE"])

    def test_no_marker_is_an_error(self):
        with self.assertRaises(ValueError):
            fsm_diagram.stale_blocks("no markers here")

    def test_unknown_machine_name_is_stale(self):
        self.assertEqual(fsm_diagram.stale_blocks(f"<!-- fsm-diagram:begin NOPE -->\n{END}"), ["NOPE"])


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.doc = Path(self._tmp.name) / "doc.md"
        self.doc.write_text(f"intro\n{BEGIN}\nold\n{END}\nouter\n", encoding="utf-8")

    def test_check_fails_then_write_then_check_passes(self):
        self.assertEqual(fsm_diagram.main(["--check", str(self.doc)]), 1)
        self.assertEqual(fsm_diagram.main(["--write", str(self.doc)]), 0)
        self.assertEqual(fsm_diagram.main(["--check", str(self.doc)]), 0)
        text = self.doc.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("intro\n") and text.endswith(f"{END}\nouter\n"))

    def test_doc_without_markers_exits_2(self):
        self.doc.write_text("plain", encoding="utf-8")
        self.assertEqual(fsm_diagram.main(["--check", str(self.doc)]), 2)


if __name__ == "__main__":
    unittest.main()
