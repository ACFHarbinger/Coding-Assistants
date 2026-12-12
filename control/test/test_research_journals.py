"""Research journal parsing and append tests."""

from __future__ import annotations

import unittest

from src.dashboard.research import journals as rj
from src.shared.errors import JobError

from _research_util import JOURNAL, MINUS, REPO, JournalBase
from rp_host import needs_host


class JournalParseTests(JournalBase):
    def test_parse_front_matter_sections_sessions_rows(self):
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual(j["path"], "docs/design/journals/test_line.md")
        self.assertEqual(j["front_matter"]["pipeline"], "comfyui")
        self.assertEqual(j["front_matter"]["updated"], "2026-11-30")
        self.assertEqual([s["anchor"] for s in j["sections"]],
                         ["goal", "setup", "current-state", "log", "what-worked", "dead-ends",
                          "open-questions-and-future-work"])
        self.assertEqual(len(j["sessions"]), 2)
        newest = j["sessions"][0]
        self.assertEqual(newest["date"], "2026-11-30")
        self.assertEqual(newest["title"], "Newest session (Claude Cross)")
        self.assertEqual(newest["anchor"], "2026-11-30--newest-session-claude-cross")
        self.assertIn("Narrative before.", newest["narrative"])
        self.assertIn("Narrative after.", newest["narrative"])
        self.assertNotIn("| ID |", newest["narrative"])
        rows = {r["id"]: r for r in newest["rows"]}
        self.assertEqual(list(rows), ["g_cfg30", "c3", "j3", "d6c"])
        g = rows["g_cfg30"]
        self.assertEqual(g["dev"], {"value": 0.7546, "delta": -0.0003, "text": f"0.7546 ({MINUS}0.0003)"})
        self.assertEqual(g["eval"]["value"], 0.6868)
        self.assertAlmostEqual(g["eval"]["delta"], 0.02)
        self.assertEqual(g["eval"]["text"], "**0.6868 (+0.0200)**")
        self.assertEqual(g["change"], "`cfg` 5.0 → 3.0")
        self.assertEqual(g["run"], "_agent_claude_g_cfg30")
        self.assertEqual(g["verdict"], "candidate")
        c3 = rows["c3"]
        self.assertEqual(c3["verdict"], "candidate")
        self.assertEqual(c3["verdict_text"], "**candidate**")
        self.assertIsNone(c3["eval"]["delta"])
        self.assertEqual(rows["j3"]["dev"], None)
        self.assertEqual(rows["j3"]["eval"], None)
        self.assertEqual(rows["j3"]["change"], "a | b")
        self.assertEqual(rows["j3"]["verdict"], "keep")
        self.assertIsNone(rows["d6c"]["verdict"])
        self.assertEqual(len(j["warnings"]), 1)
        self.assertEqual(j["sessions"][1]["rows"], [])
        self.assertIsNone(j["sessions"][1]["table_line"])

    def test_list(self):
        listed = rj.list_journals(self.repo)["journals"]
        self.assertEqual(len(listed), 1)
        entry = listed[0]
        self.assertEqual(entry["id"], "test-line")
        self.assertEqual(entry["rows"], 4)
        self.assertEqual(entry["errors"], 0)
        self.assertIsNone(entry["candidate"])
        self.assertEqual(entry["updated"], "2026-11-30")

    def test_errors_are_reported_per_line(self):
        bad = JOURNAL.replace("| j3 | v1 | dev1 | a \\| b | — | — | keep (in v2) | `_agent_cursor_j3` |",
                              "| j3 | v1 | dev1 | — | — | keep |\n| g_cfg30 | v1 | all | x | 0.1 | 0.2 | drop | `r` |"
                              "\n| k9 | v1 | all | x | abc | 0.2 | drop | `r` |")
        bad = bad.replace("### 2026-11-29 · Older session", "### Older session without a date")
        self.path.write_text(bad, encoding="utf-8")
        j = rj.get_journal("test-line", self.repo)
        messages = {e["line"]: e["message"] for e in j["errors"]}
        lines = bad.splitlines()
        short = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| j3 "))
        dup = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| g_cfg30 | v1"))
        nonnum = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| k9 "))
        heading = next(i for i, ln in enumerate(lines, 1) if ln.startswith("### Older"))
        self.assertIn("6 cells", messages[short])
        self.assertIn("duplicate", messages[dup])
        self.assertIn("DEV", messages[nonnum])
        self.assertIn("YYYY-MM-DD", messages[heading])
        self.assertEqual(rj.check_all(self.repo)["errors"], 4)
        self.assertEqual(rj._check_main(self.repo), 1)

    def test_missing_front_matter(self):
        self.path.write_text("# no front matter\n\n## Log\n", encoding="utf-8")
        report = rj.check_all(self.repo)
        self.assertGreaterEqual(report["errors"], 1)
        self.assertEqual(report["journals"][0]["errors"][0]["line"], 1)

    @needs_host()
    def test_real_journal_parses_with_zero_errors(self):
        report = rj.check_all(REPO)
        ids = [j["id"] for j in report["journals"]]
        self.assertIn("comfyui-style-recreation", ids)
        self.assertEqual(report["errors"], 0, report)
        real = rj.get_journal("comfyui-style-recreation", REPO)
        self.assertGreater(sum(len(s["rows"]) for s in real["sessions"]), 30)


class JournalAppendTests(JournalBase):
    def test_append_session_is_byte_stable(self):
        before = self.path.read_bytes()
        out = rj.append_session("test-line", {"date": "2026-12-01", "title": "Next round",
                                              "narrative": "Line one.\nLine two."}, self.repo)
        after = self.path.read_bytes()
        block = ("### 2026-12-01 · Next round\n\nLine one.\nLine two.\n\n"
                 "| ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |\n"
                 "| --- | --- | --- | --- | --- | --- | --- | --- |\n\n").encode()
        anchor = "### 2026-11-30 · Newest session".encode()
        cut = before.index(anchor)
        self.assertEqual(after, before[:cut] + block + before[cut:])
        self.assertEqual(out["session"]["date"], "2026-12-01")
        self.assertEqual(out["session"]["rows"], [])
        self.assertEqual(rj.get_journal("test-line", self.repo)["errors"], [])
        # No temp files left behind.
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["README.md", "test_line.md"])

    def test_append_row_is_byte_stable_and_parses_back(self):
        before = self.path.read_bytes()
        out = rj.append_row("test-line", {"id": "g_new", "base": "c3", "shots": "dev3_gym", "change": "x | y",
                                          "dev": f"0.7500 ({MINUS}0.0049)", "eval": "—", "verdict": "drop (noise)",
                                          "run": "_agent_claude_g_new"}, self.repo)
        after = self.path.read_bytes()
        last = "| d6c | v2 | dev6 | wall | 0.7501 (−0.0007) | 0.6616 (−0.0036) | visual-vs-metric call | `_agent_claude_d6c` |\n"
        cut = before.index(last.encode("utf-8")) + len(last.encode("utf-8"))
        row = (f"| g_new | c3 | dev3_gym | x \\| y | 0.7500 ({MINUS}0.0049) | — | drop (noise) | "
               "`_agent_claude_g_new` |\n").encode()
        self.assertEqual(after, before[:cut] + row + before[cut:])
        r = out["row"]
        self.assertEqual(r["id"], "g_new")
        self.assertEqual(r["change"], "x | y")
        self.assertEqual(r["dev"]["delta"], -0.0049)
        self.assertIsNone(r["eval"])
        self.assertEqual(r["verdict"], "drop")
        self.assertEqual(r["run"], "_agent_claude_g_new")

    def test_append_row_to_session_without_table(self):
        anchor = rj.get_journal("test-line", self.repo)["sessions"][1]["anchor"]
        out = rj.append_row("test-line", {"session_anchor": anchor, "id": "p1", "base": "v1", "shots": "all",
                                          "change": "c", "dev": "0.5", "eval": "0.4", "verdict": "pending",
                                          "run": "_agent_x_p1"}, self.repo)
        self.assertEqual(out["row"]["verdict"], "pending")
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual([r["id"] for r in j["sessions"][1]["rows"]], ["p1"])
        self.assertIn("No table here yet.\n\n| ID | Base |", self.path.read_text(encoding="utf-8"))

    def test_session_then_row_goes_into_new_session(self):
        rj.append_session("test-line", {"date": "2026-12-01", "title": "Next"}, self.repo)
        rj.append_row("test-line", {"id": "n1", "base": "c3", "shots": "all", "change": "c", "dev": "—",
                                    "eval": "—", "verdict": "pending", "run": "r"}, self.repo)
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual([r["id"] for r in j["sessions"][0]["rows"]], ["n1"])

    def test_append_refusals(self):
        good = {"id": "z1", "base": "c3", "shots": "all", "change": "c", "dev": "0.1", "eval": "0.2",
                "verdict": "keep", "run": "r"}
        before = self.path.read_bytes()
        cases = [
            ({**good, "id": "g_cfg30"}, 409),
            ({**good, "id": "**c3**"}, 409),
            ({**good, "verdict": "maybe"}, 400),
            ({**good, "verdict": "visual call, keep"}, 400),
            ({k: v for k, v in good.items() if k != "run"}, 400),
            ({k: v for k, v in good.items() if k != "dev"}, 400),
            ({**good, "dev": "high"}, 400),
            ({**good, "change": "two\nlines"}, 400),
            ({**good, "session_anchor": "nope"}, 404),
        ]
        for payload, status in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    rj.append_row("test-line", payload, self.repo)
                self.assertEqual(ctx.exception.status, status)
        for payload, status in [({"date": "2026-13-01", "title": "x"}, 400), ({"date": "2026-12-01"}, 400),
                                ({"date": "2026-12-01", "title": "x", "narrative": "## heading"}, 400)]:
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    rj.append_session("test-line", payload, self.repo)
                self.assertEqual(ctx.exception.status, status)
        with self.assertRaises(JobError) as ctx:
            rj.get_journal("missing", self.repo)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(self.path.read_bytes(), before)

    def test_crlf_journal_keeps_crlf(self):
        self.path.write_bytes(JOURNAL.replace("\n", "\r\n").encode("utf-8"))
        rj.append_row("test-line", {"id": "w1", "base": "c3", "shots": "all", "change": "c", "dev": "—",
                                    "eval": "—", "verdict": "keep", "run": "r"}, self.repo)
        data = self.path.read_bytes()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertEqual(rj.get_journal("test-line", self.repo)["errors"], [])


if __name__ == "__main__":
    unittest.main()
