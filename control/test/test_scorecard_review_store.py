"""Review findings and owner corrections (``store/scorecard_review.py``).

Ported from ``crates/hub/src/store/scorecard/review_tests.rs``; each test names its source. The
Rust ``HubStore::reviewer_signature`` is ``scorecard.reviewer_signature`` here.
"""

from __future__ import annotations

import json
import os
import unittest

import golden_support as g
from src.agents.store import StoreError, audit, open_hub, scorecard, sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.agents import upsert_agent
from src.agents.store.oversight import set_oversight_role
from src.agents.store.scorecard_review import (
    REVIEW_FINDING_CORRECTED_OP,
    REVIEW_FINDING_OP,
    record_review_finding,
    record_review_finding_corrected,
)


def finding(reviewer: str, task: str | None, severity: str, origin: str) -> dict:
    return {"reviewer": reviewer, "task_id": task, "severity": severity, "origin": origin,
            "note": "checked against the slice's stamped rows"}


class ReviewStoreTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub().__enter__()
        self.addCleanup(self.hub.__exit__, None, None, None)

    def row(self, reviewer_id: str) -> dict:
        return next(r for r in scorecard.reviewer_signature(self.hub) if r["reviewer_id"] == reviewer_id)

    def resolved_approval(self, approval_id: str, from_agent: str, task_id: str) -> None:
        self.hub.conn.execute(
            "INSERT INTO pending_gate_approvals (id, subject, from_agent, to_agents_json, is_task, is_wake, body,"
            " workspace_path, task_id, session_id, reason, status, created_at, resolved_at)"
            " VALUES (?, 's', ?, '[\"human\"]', 1, 0, 'b', NULL, ?, NULL, 'r', 'approved',"
            " '2026-10-19T10:00:00Z', '2026-10-19T10:05:00Z')",
            (approval_id, from_agent, task_id),
        )

    def test_findings_per_task_excludes_findings_without_a_task(self) -> None:
        """review_tests.rs findings_per_task_excludes_findings_without_a_task."""
        record_review_finding(self.hub, finding("chat", "task-a", "major", "implementation_defect"))
        record_review_finding(self.hub, finding("chat", None, "minor", "clarification"))
        row = self.row("chat")
        self.assertEqual(row["findings_recorded"]["value"], 2.0)
        self.assertEqual(row["findings_per_task"]["value"], 1.0)

    def test_finding_rejects_bad_severity_origin_blank_and_unknown_reviewer(self) -> None:
        """review_tests.rs finding_rejects_bad_severity_origin_blank_and_unknown_reviewer, with Rust's texts."""
        cases = [
            (finding("chat", "t", "fatal", "implementation_defect"),
             'invalid argument: unknown severity "fatal" (expected one of ["blocking", "major", "minor", "note"])'),
            (finding("chat", "t", "major", "taste"),
             'invalid argument: unknown origin "taste" (expected one of ["implementation_defect", '
             '"changed_requirement", "clarification", "reviewer_preference"])'),
            (finding("  ", "t", "major", "clarification"), "invalid argument: reviewer is required"),
            (finding("not-an-agent", "t", "major", "clarification"),
             'invalid argument: reviewer "not-an-agent" is not an enrolled roster agent'),
        ]
        for bad, text in cases:
            with self.assertRaises(StoreError) as caught:
                record_review_finding(self.hub, bad)
            self.assertEqual(str(caught.exception), text)
        record_review_finding(self.hub, finding("chat", None, "note", "reviewer_preference"))

    def test_finding_roundtrips_through_the_audit_chain(self) -> None:
        """review_tests.rs finding_roundtrips_through_the_audit_chain."""
        event = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        self.assertEqual(event["operation"], REVIEW_FINDING_OP)
        process = json.loads(event["process_json"])
        self.assertEqual(
            {k: process[k] for k in ("reviewer", "severity", "origin", "task_id", "agent", "attribution")},
            {"reviewer": "chat", "severity": "major", "origin": "implementation_defect", "task_id": "task-1",
             "agent": "chat", "attribution": "registered"})
        # serde_json's Value map: keys sorted, compact.
        self.assertEqual(event["process_json"], (
            '{"agent":"chat","attribution":"registered","kind":"review.finding",'
            '"note":"checked against the slice\'s stamped rows","origin":"implementation_defect",'
            '"reviewer":"chat","severity":"major","task_id":"task-1"}'))
        self.assertEqual(event["root_path"], str(self.hub.data_dir))
        audit.verify_audit_chain(self.hub.conn)

    def test_identical_finding_resubmission_dedupes_to_one_row(self) -> None:
        """review_tests.rs identical_finding_resubmission_dedupes_to_one_row."""
        first = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        second = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        self.assertEqual(first["id"], second["id"], "retry returns the existing row")
        other = record_review_finding(self.hub, finding("chat", "task-1", "major", "changed_requirement"))
        self.assertNotEqual(first["id"], other["id"])
        self.assertEqual(self.row("chat")["findings_recorded"]["value"], 2.0)

    def test_dedupe_compares_task_untrimmed_and_note_trimmed(self) -> None:
        """Not a Rust test: ``same_finding`` trims the stored values and the note, not the task id."""
        first = record_review_finding(self.hub, {**finding("chat", "t", "major", "clarification"), "note": " n "})
        self.assertEqual(record_review_finding(self.hub, {**finding(" chat ", "t", "major", "clarification"),
                                                          "note": "n"})["id"], first["id"])
        padded = record_review_finding(self.hub, {**finding("chat", " t ", "major", "clarification"), "note": "n"})
        self.assertNotEqual(padded["id"], first["id"])  # stored "t" never equals the untrimmed " t "

    def test_correction_requires_owner_actor(self) -> None:
        """review_tests.rs correction_requires_owner_actor, with Rust's texts."""
        recorded = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        with self.assertRaisesRegex(StoreError, "^not found: audit event no-such-id$"):
            record_review_finding_corrected(self.hub, "human", "no-such-id", "human", "wrong call")
        with self.assertRaisesRegex(StoreError, "^invalid argument: only the owner can correct a review finding$"):
            record_review_finding_corrected(self.hub, "chat", recorded["id"], "human", "self-correction")
        record_review_finding_corrected(self.hub, " human ", recorded["id"], "human", "requirement moved")
        with self.assertRaisesRegex(StoreError, "^invalid argument: corrected_by and reason are required$"):
            record_review_finding_corrected(self.hub, "human", recorded["id"], "human", "  ")
        corrected = record_review_finding_corrected(self.hub, "human", recorded["id"], "human", "x")
        with self.assertRaisesRegex(StoreError, f"^invalid argument: audit event {corrected['id']} is not a review"):
            record_review_finding_corrected(self.hub, "human", corrected["id"], "human", "x")

    def test_repeated_corrections_of_one_finding_count_once(self) -> None:
        """review_tests.rs repeated_corrections_of_one_finding_count_once."""
        one = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        record_review_finding(self.hub, finding("chat", "task-1", "minor", "clarification"))
        record_review_finding_corrected(self.hub, "human", one["id"], "human", "first reason")
        record_review_finding_corrected(self.hub, "human", one["id"], "human", "second reason")
        chat = self.row("chat")
        self.assertEqual(chat["findings_recorded"]["value"], 2.0)
        self.assertEqual(chat["findings_corrected_by_owner"]["value"], 1.0)
        self.assertEqual(chat["owner_override_reversal_rate"]["value"], 0.5)

    def test_correction_links_back_to_the_original_reviewer(self) -> None:
        """review_tests.rs correction_links_back_to_the_original_reviewer."""
        recorded = record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        corrected = record_review_finding_corrected(self.hub, "human", recorded["id"], "human",
                                                    "  requirement moved mid-slice ")
        self.assertEqual(corrected["operation"], REVIEW_FINDING_CORRECTED_OP)
        self.assertEqual(corrected["process_json"], (
            f'{{"corrected_by":"human","finding_id":"{recorded["id"]}","kind":"review.finding_corrected",'
            '"original_reviewer":"chat","reason":"requirement moved mid-slice"}'))
        audit.verify_audit_chain(self.hub.conn)

    def test_signature_composes_figures_and_keeps_zero_evidence_unknown(self) -> None:
        """review_tests.rs signature_composes_figures_and_keeps_zero_evidence_unknown."""
        upsert_agent(self.hub, "chat", "Chat")
        set_oversight_role(self.hub, "human", "chat", "reviewer")
        record_review_finding(self.hub, finding("chat", "task-1", "major", "implementation_defect"))
        record_review_finding(self.hub, finding("chat", "task-1", "minor", "changed_requirement"))
        record_review_finding(self.hub, finding("chat", "task-2", "blocking", "implementation_defect"))
        record_review_finding(self.hub, finding("grok", "task-1", "note", "clarification"))
        self.resolved_approval("ga-1", "chat", "task-1")
        self.resolved_approval("ga-2", "chat", "task-none")

        chat = self.row("chat")
        self.assertEqual(chat["findings_recorded"]["value"], 3.0)
        self.assertEqual(chat["findings_per_task"]["value"], 1.5)
        self.assertEqual(chat["findings_per_task"]["unit"], "findings/task")
        self.assertEqual(chat["zero_evidence_approvals"]["provenance"], "unknown")
        self.assertEqual(self.row("grok")["findings_recorded"]["value"], 1.0)

        upsert_agent(self.hub, "codex", "Codex")
        set_oversight_role(self.hub, "human", "codex", "reviewer")
        codex = self.row("codex")
        for figure in ("findings_recorded", "findings_per_task", "owner_override_reversal_rate",
                       "zero_evidence_approvals"):
            self.assertEqual(codex[figure]["provenance"], "unknown", figure)

    def test_sync_lock_refuses_new_rows_but_not_a_deduped_finding(self) -> None:
        """Rust's record_review_finding has no ensure_mutable of its own: the lock is met in
        record_audit_event, after the checks and the dedupe lookup."""
        first = record_review_finding(self.hub, finding("chat", "t", "minor", "clarification"))
        lock = self.hub.data_dir / "sync" / "lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": now_rfc3339(), "action": "push"}))
        self.assertEqual(record_review_finding(self.hub, finding("chat", "t", "minor", "clarification"))["id"],
                         first["id"])
        with self.assertRaises(StoreError) as caught:
            record_review_finding(self.hub, finding("chat", "t", "major", "clarification"))
        self.assertEqual(caught.exception.message, sync_lock.LOCKED_MESSAGE)
        with self.assertRaises(StoreError) as caught:  # input checks still come first
            record_review_finding(self.hub, finding("chat", "t", "fatal", "clarification"))
        self.assertIn("unknown severity", caught.exception.message)
        with self.assertRaises(StoreError) as caught:
            record_review_finding_corrected(self.hub, "human", first["id"], "human", "reason")
        self.assertEqual(caught.exception.message, sync_lock.LOCKED_MESSAGE)
        ops = [e["operation"] for e in audit.list_audit_events(self.hub.conn)]
        self.assertEqual(ops.count(REVIEW_FINDING_OP), 1)
        self.assertNotIn(REVIEW_FINDING_CORRECTED_OP, ops)


if __name__ == "__main__":
    unittest.main()
