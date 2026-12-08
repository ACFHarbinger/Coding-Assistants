"""Markdown notes with an answer board: question parsing, answers, task storage, CLI."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.overseer import notes, tasks
from src.main import main
from src.shared.errors import JobError

NOTE = """# Plan

Intro text.

```ask
{"id": "route", "type": "single", "prompt": "Which route?", "options": ["Warp", "End still"], "other": true}
```

```ask
[
 {"id": "chars", "type": "multi", "prompt": "Which characters?", "options": ["strike", "block", "advance"], "other": true},
 {"id": "why", "type": "text", "prompt": "Why?", "required": false},
 {"id": "rate", "type": "scale", "prompt": "Rate it", "min": 1, "max": 5},
 {"id": "go", "type": "yesno", "prompt": "Go?"},
 {"id": "name", "type": "short", "prompt": "Name?", "required": false}
]
```
"""


class ParseTests(unittest.TestCase):
    def test_parses_all_types_in_order(self) -> None:
        questions = notes.parse_questions(NOTE)
        self.assertEqual([q["id"] for q in questions], ["route", "chars", "why", "rate", "go", "name"])
        self.assertTrue(questions[0]["other"])
        self.assertEqual(questions[0]["other_label"], "Something else")
        self.assertFalse(questions[2]["required"])
        self.assertEqual((questions[3]["min"], questions[3]["max"]), (1, 5))

    def test_rejects_bad_questions(self) -> None:
        bad = [
            '{"id": "A", "type": "text", "prompt": "x"}',
            '{"id": "a", "type": "radio", "prompt": "x"}',
            '{"id": "a", "type": "single", "prompt": "x", "options": ["only"]}',
            '{"id": "a", "type": "single", "prompt": "x", "options": ["a", "a"]}',
            '{"id": "a", "type": "scale", "prompt": "x", "min": 5, "max": 1}',
            '{"id": "a", "type": "text"}',
            "not json",
        ]
        for block in bad:
            with self.assertRaises(JobError, msg=block):
                notes.parse_questions(f"```ask\n{block}\n```")

    def test_duplicate_ids_rejected(self) -> None:
        block = '{"id": "a", "type": "text", "prompt": "x"}'
        with self.assertRaises(JobError):
            notes.parse_questions(f"```ask\n{block}\n```\n\n```ask\n{block}\n```")

    def test_plain_code_fences_are_not_questions(self) -> None:
        self.assertEqual(notes.parse_questions("```json\n{}\n```"), [])


class AnswerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.questions = notes.parse_questions(NOTE)

    def test_clean_and_required(self) -> None:
        values = notes.clean_answers(
            self.questions,
            {
                "route": {"choice": "Warp"},
                "chars": {"choices": ["block", "strike"], "other": "cloak"},
                "rate": 4,
                "go": "yes",
            },
            submit=True,
        )
        self.assertEqual(values["chars"], {"choices": ["strike", "block"], "other": "cloak"})
        self.assertEqual(values["route"], {"choice": "Warp", "other": ""})

    def test_submit_requires_required_questions(self) -> None:
        with self.assertRaises(JobError) as ctx:
            notes.clean_answers(self.questions, {"route": {"choice": "Warp"}}, submit=True)
        self.assertIn("chars", str(ctx.exception))
        notes.clean_answers(self.questions, {"route": {"choice": "Warp"}}, submit=False)

    def test_other_choice_needs_text_to_count(self) -> None:
        with self.assertRaises(JobError):
            notes.clean_answers(
                self.questions,
                {"route": {"choice": notes.OTHER, "other": ""}, "chars": {"choices": ["block"]}, "rate": 3, "go": "no"},
                submit=True,
            )

    def test_invalid_values_rejected(self) -> None:
        for bad in (
            {"route": {"choice": "Nope"}},
            {"chars": {"choices": ["ghost"]}},
            {"rate": 9},
            {"rate": True},
            {"go": "maybe"},
            {"unknown": "x"},
        ):
            with self.assertRaises(JobError, msg=str(bad)):
                notes.clean_answers(self.questions, bad, submit=False)


class NoteTaskTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.base / "data"), "ROGUE_PLAY_HOT": str(self.base / "hot")})
        env.start()
        self.addCleanup(env.stop)

    def test_note_task_links_to_itself_and_stores_answers(self) -> None:
        task = tasks.create("Read the plan", "Questions inside", created_by="claude", markdown=NOTE)
        self.assertEqual(task["link"], f"#/tasks?open={task['id']}")
        self.assertEqual(len(task["doc"]["questions"]), 6)
        saved = tasks.save_answers(task["id"], {"route": {"choice": "Warp"}})
        self.assertEqual(saved["status"], "pending")
        self.assertIsNone(saved["answers"]["submitted_at"])
        done = tasks.save_answers(
            task["id"],
            {"route": {"choice": "Warp"}, "chars": {"choices": ["block"]}, "rate": 5, "go": "yes"},
            submit=True,
        )
        self.assertEqual(done["status"], "done")
        self.assertTrue(done["answers"]["submitted_at"])
        self.assertTrue(done["read_at"])
        # Editing after submit keeps the submitted stamp semantics: a new submit refreshes it.
        again = tasks.save_answers(task["id"], done["answers"]["values"], submit=False)
        self.assertEqual(again["answers"]["submitted_at"], done["answers"]["submitted_at"])
        self.assertEqual(tasks.get_task(task["id"])["answers"]["values"]["rate"], 5)

    def test_plain_task_has_no_note(self) -> None:
        task = tasks.create("Plain", "No note", created_by="claude")
        self.assertNotIn("doc", task)
        with self.assertRaises(JobError):
            tasks.save_answers(task["id"], {})

    def test_bad_markdown_refused(self) -> None:
        with self.assertRaises(JobError):
            tasks.create("t", "d", created_by="claude", markdown="```ask\nnope\n```")

    def test_api_create_and_answer(self) -> None:
        from src.server import routes

        self.assertTrue(routes.claims("PUT", "/tasks/" + "a" * 32 + "/answers"))
        status, task, _ = routes.handle(
            "POST", "/tasks", {}, {"title": "Plan", "description": "d", "created_by": "claude", "markdown": NOTE}, b"", None
        )
        self.assertEqual(status, 201)
        status, row, _ = routes.handle(
            "PUT",
            f"/tasks/{task['id']}/answers",
            {},
            {"answers": {"route": {"choice": "Warp"}}, "submit": False},
            b"",
            None,
        )
        self.assertEqual(status, 200)
        self.assertEqual(row["answers"]["values"]["route"]["choice"], "Warp")
        with self.assertRaises(JobError):
            routes.handle("PUT", f"/tasks/{task['id']}/answers", {}, {"answers": {}, "submit": True}, b"", None)

    def test_markdown_over_the_limit_rejected(self) -> None:
        with self.assertRaises(JobError):
            tasks.create("Big", "d", created_by="claude", markdown="x" * (notes.MARKDOWN_MAX + 1))
        tasks.create("Edge", "d", created_by="claude", markdown="x" * notes.MARKDOWN_MAX)

    def test_answers_still_allowed_after_rejected(self) -> None:
        task = tasks.create("Read the plan", "Questions inside", created_by="claude", markdown=NOTE)
        tasks.update(task["id"], status="rejected")
        saved = tasks.save_answers(task["id"], {"route": {"choice": "Warp"}})
        self.assertEqual(saved["status"], "rejected")
        self.assertEqual(saved["answers"]["values"]["route"]["choice"], "Warp")

    def test_answers_to_unknown_task_is_404(self) -> None:
        from src.server import routes

        with self.assertRaises(JobError) as ctx:
            tasks.save_answers("f" * 32, {})
        self.assertEqual(ctx.exception.status, 404)
        with self.assertRaises(JobError) as ctx:
            routes.handle("PUT", f"/tasks/{'f' * 32}/answers", {}, {"answers": {}}, b"", None)
        self.assertEqual(ctx.exception.status, 404)

    def test_cli_add_and_answers(self) -> None:
        md = self.base / "note.md"
        md.write_text(NOTE, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["task", "add", "--title", "Plan", "--description", "d", "--by", "claude", "--markdown-file", str(md)])
        self.assertEqual(code, 0)
        task = json.loads(out.getvalue())
        tasks.save_answers(task["id"], {"route": {"choice": notes.OTHER, "other": "mixed"}, "chars": {"choices": ["strike"]}, "rate": 2, "go": "no"}, submit=True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["task", "answers", task["id"]])
        text = out.getvalue()
        self.assertIn("other: mixed", text)
        self.assertIn("[chars]", text)
        self.assertIn("submitted: 20", text)


if __name__ == "__main__":
    unittest.main()
