"""Tests for bus.py / bus_parse.py. Every write goes to a temp copy; the real bus is only ever read."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus
import bus_parse as bp

NOW = datetime(2026, 12, 2, 12, 0)

SAMPLE = """# AGENT_BUS — Project Rogue Play

Append-only.

---

## rogue-play · Rogue Play Cross — 2026-11-30 — CALL FOR HELP: something
### Journal rows
not a post header
```
### 2026-12-02 11:00 · fenced · CLAIM GPU slot 0
```
— **Rogue Play Cross**

### 2026-12-02 09:00 · rogueplay · CLAIM GPU slot 0
`_agent_a`: 12 images.
— Rogue Play Cross

### 2026-12-02 09:30 · rogueplay · RELEASE GPU slot 0
`_agent_a`: done.
— Rogue Play Cross

### 2026-12-02 10:00 · rogueplay · CLAIM GPU slot 1
`_agent_b` run.

### 2026-12-02 10:30 · claude · CLAIM: Playtests tab (answers rogueplay REQUEST 00:17)
files...
— Claude Cross

## agent/claude · Claude Cross — 2026-12-02 11:00 — CLAIM: Playtests follow-up (branch `agent/playtests`)
— Claude Cross

## agent/claude · Claude Cross — 2026-12-02 11:30 — RESULT: Playtests follow-up
— Claude Cross

## main · Rogue Play Cross — 2026-12-02 11:40 — GPU CLAIM: slots 0 and 1, `_agent_c`
— Rogue Play Cross

## main · Rogue Play Cross — 2026-12-02 11:50 — RELEASE: GPU slot 1, `_agent_c` done
— Rogue Play Cross

### 2026-12-02 11:55 · cursor · REQUEST: Review please
— Cursor Cross
"""


def make_bus(tmp: str, text: str = SAMPLE) -> Path:
    path = Path(tmp) / "AGENT_BUS.md"
    path.write_text(text, encoding="utf-8")
    return path


class FormatTest(unittest.TestCase):
    def test_gpu_claim_header_body_signature(self) -> None:
        block = bus.format_post("claim", "rogueplay", "_agent_x run", gpu_slot=0, body="12 images",
                                now=datetime(2026, 12, 2, 0, 7))
        self.assertEqual(block, "### 2026-12-02 00:07 · rogueplay · CLAIM GPU slot 0\n_agent_x run\n12 images\n— Rogue Play Cross\n")

    def test_plain_request_and_signature_names(self) -> None:
        block = bus.format_post("request", "claude", "Need a review", now=NOW)
        self.assertEqual(block, "### 2026-12-02 12:00 · claude · REQUEST: Need a review\n— Claude Cross\n")
        self.assertTrue(bus.format_post("note", "newbie", "x", now=NOW).endswith("— Newbie Cross\n"))
        self.assertTrue(bus.format_post("note", "claude", "x", signature="Other", now=NOW).endswith("— Other\n"))

    def test_round_trip_through_parser(self) -> None:
        for kind, slot in (("claim", 1), ("release", 1), ("claim", None), ("result", None), ("request", None), ("note", None)):
            block = bus.format_post(kind, "gemini", "Title with `ticks`", gpu_slot=slot, body="line", now=NOW)
            posts = bp.parse_posts(block)
            self.assertEqual(len(posts), 1, kind)
            post = posts[0]
            self.assertEqual((post.kind, post.agent_key, post.ts, post.time_known), (kind.upper(), "gemini", NOW, True))
            self.assertEqual(post.slots, (slot,) if slot is not None else ())
            self.assertIn("Title with `ticks`", post.title if slot is None else post.body[0])

    def test_rejects_bad_input(self) -> None:
        for kwargs in (
            {"kind": "claim", "agent": "bad agent", "title": "x"},
            {"kind": "claim", "agent": "a", "title": "  "},
            {"kind": "request", "agent": "a", "title": "x", "gpu_slot": 0},
            {"kind": "bogus", "agent": "a", "title": "x"},
            {"kind": "note", "agent": "a", "title": "x", "body": "### 2026-12-02 12:00 · evil · CLAIM GPU slot 0"},
            {"kind": "note", "agent": "a", "title": "x", "body": "## main · X Cross — 2026-12-02 — RELEASE: y"},
        ):
            with self.assertRaises(bus.BusError, msg=str(kwargs)):
                bus.format_post(**kwargs)


class AppendTest(unittest.TestCase):
    def test_append_only_prefix_unchanged_for_each_ending(self) -> None:
        block = bus.format_post("note", "claude", "hello", now=NOW)
        for ending in ("\n", "\n\n", "", "text\n"):
            with tempfile.TemporaryDirectory() as tmp:
                path = make_bus(tmp, SAMPLE.rstrip("\n") + ending if ending != "text\n" else SAMPLE + "tail\n")
                before = path.read_bytes()
                bus.append_post(path, block)
                after = path.read_bytes()
                self.assertTrue(after.startswith(before), repr(ending))
                self.assertTrue(after.endswith(block.encode()))
                self.assertIn(after[len(before):-len(block.encode())], (b"", b"\n", b"\n\n"))
                self.assertNotIn(b"\n\n\n", after[len(before) - 2:])  # one blank line between posts at most

    def test_posts_are_separated_by_one_blank_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = make_bus(tmp)
            bus.append_post(path, bus.format_post("note", "claude", "one", now=NOW))
            bus.append_post(path, bus.format_post("note", "claude", "two", now=NOW))
            text = path.read_text(encoding="utf-8")
            self.assertIn("— Cursor Cross\n\n### 2026-12-02 12:00 · claude · NOTE: one\n— Claude Cross\n\n### ", text)
            self.assertTrue(text.endswith("NOTE: two\n— Claude Cross\n"))

    def test_missing_file_is_refused_and_not_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nope.md"
            with self.assertRaises(bus.BusError):
                bus.append_post(path, "x\n")
            self.assertFalse(path.exists())

    def test_cli_post_and_list_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = make_bus(tmp)
            before = path.read_bytes()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = bus.main(["post", "claim", "--agent", "claude", "--title", "Lane 6", "--bus", str(path),
                                 "--body", "files: x"])
            self.assertEqual(code, 0)
            self.assertTrue(path.read_bytes().startswith(before))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = bus.main(["list", "--json", "--bus", str(path)])
            data = json.loads(out.getvalue())
            self.assertEqual(code, 0)
            self.assertIn("Lane 6", [c["title"] for c in data["open_claims"]])
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(bus.main(["post", "note", "--agent", "a", "--title", "t", "--bus", str(Path(tmp) / "gone")]), 1)
            self.assertIn("not found", err.getvalue())

    def test_body_file_and_both_body_args(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = make_bus(tmp)
            body = Path(tmp) / "b.md"
            body.write_text("from file\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bus.main(["post", "note", "--agent", "a", "--title", "t", "--bus", str(path),
                                           "--body-file", str(body)]), 0)
            self.assertIn("from file\n— A Cross\n", path.read_text(encoding="utf-8"))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(bus.main(["post", "note", "--agent", "a", "--title", "t", "--bus", str(path),
                                           "--body", "x", "--body-file", str(body)]), 1)


class AnalyzeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.posts = bp.parse_posts(SAMPLE)
        self.result = bp.analyze(self.posts, NOW)

    def test_headers_in_fences_and_subheadings_are_body(self) -> None:
        self.assertEqual(len(self.posts), 10)
        self.assertEqual(self.posts[0].kind, "OTHER")
        self.assertIn("### Journal rows", self.posts[0].body)

    def test_old_and_new_header_shapes(self) -> None:
        by_line = {p.title: p for p in self.posts}
        old = by_line["Playtests follow-up (branch `agent/playtests`)"]
        self.assertEqual((old.agent_key, old.ts, old.kind), ("claude", datetime(2026, 12, 2, 11, 0), "CLAIM"))
        multi = self.posts[7]
        self.assertEqual((multi.kind, multi.slots), ("CLAIM", (0, 1)))
        dated = bp.parse_header("## Rogue Play Cross — 2026-12-01 — OPEN CALL: x")
        self.assertFalse(dated.time_known)
        self.assertEqual(dated.ts, datetime(2026, 12, 1, 23, 59))

    def test_gpu_slots(self) -> None:
        slots = {s["slot"]: s for s in self.result["gpu_slots"]}
        self.assertEqual(slots[0]["state"], "held")  # claimed 09:00, released 09:30, claimed again 11:40 by slots 0 and 1
        self.assertEqual(slots[0]["holder"], "rogueplay")
        self.assertEqual(slots[0]["age_minutes"], 20)
        self.assertEqual(slots[1]["state"], "free")  # released 11:50

    def test_open_stale_and_closed(self) -> None:
        titles = {c["title"]: c for c in self.result["open_claims"]}
        self.assertNotIn("Playtests follow-up (branch `agent/playtests`)", titles)  # closed by RESULT, same agent+topic
        tab = titles["Playtests tab (answers rogueplay REQUEST 00:17)"]
        self.assertFalse(tab["stale"])  # a different topic than 'follow-up' stays open
        self.assertEqual(tab["age_minutes"], 90)
        self.assertEqual(sorted(c["line"] for c in self.result["stale"]), [])
        later = bp.analyze(self.posts, NOW + timedelta(hours=2))
        stale = {c["title"] for c in later["stale"]}
        self.assertIn("Playtests tab (answers rogueplay REQUEST 00:17)", stale)
        self.assertEqual({c["gpu_slots"][0] for c in later["stale"] if c["gpu_slots"]}, {0})

    def test_release_by_other_agent_frees_slot(self) -> None:
        text = ("### 2026-12-02 08:00 · rogueplay · CLAIM GPU slot 0\nx\n\n"
                "### 2026-12-02 09:00 · claude · RELEASE GPU slot 0\nx\n")
        result = bp.analyze(bp.parse_posts(text), NOW)
        self.assertEqual(result["open_claims"], [])
        self.assertEqual({s["slot"]: s["state"] for s in result["gpu_slots"]}, {0: "free", 1: "free"})

    def test_partial_slot_release_keeps_claim(self) -> None:
        text = ("## main · Rogue Play Cross — 2026-12-02 08:00 — GPU CLAIM: slots 0 and 1, run\n\n"
                "## main · Rogue Play Cross — 2026-12-02 08:30 — RELEASE: GPU slot 0, run\n")
        result = bp.analyze(bp.parse_posts(text), NOW)
        self.assertEqual([c["gpu_slots"] for c in result["open_claims"]], [[1]])
        self.assertEqual({s["slot"]: s["state"] for s in result["gpu_slots"]}, {0: "free", 1: "held"})
        self.assertTrue(result["open_claims"][0]["stale"])

    def test_stale_threshold_is_two_hours(self) -> None:
        text = "### 2026-12-02 10:00 · claude · CLAIM: edge case topic\n"
        self.assertFalse(bp.analyze(bp.parse_posts(text), NOW)["open_claims"][0]["stale"])  # exactly 2 h
        self.assertTrue(bp.analyze(bp.parse_posts(text), NOW + timedelta(minutes=1))["open_claims"][0]["stale"])

    def test_other_agent_same_topic_does_not_close(self) -> None:
        text = ("### 2026-12-02 10:00 · claude · CLAIM: shared topic words here\n\n"
                "### 2026-12-02 10:30 · gemini · RELEASE: shared topic words here\n")
        self.assertEqual(len(bp.analyze(bp.parse_posts(text), NOW)["open_claims"]), 1)

    def test_garbage_input_does_not_raise(self) -> None:
        for text in ("", "###", "## — — —", "### 9999-99-99 99:99 · x · CLAIM", "\x00\xff", "### 2026-13-40 25:61 · a · CLAIM: x"):
            try:
                bp.analyze(bp.parse_posts(text), NOW)
            except ValueError:
                self.fail(repr(text))


class RealBusTest(unittest.TestCase):
    def test_parses_real_bus_read_only(self) -> None:
        # The old live path is now a read-only pointer. Exercise the archived entries
        # from the date preceding NOW instead of counting a changing live file.
        path = bp.default_bus_path().parents[1] / "archive" / "AGENT_BUS-2026-12-01.md"
        if not (path.parents[2] / "game" / "project.godot").is_file():
            self.skipTest("the historical bus assertions require a Rogue Play host")
        before = path.stat()
        result = bp.analyze_file(path, NOW)
        self.assertEqual(path.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(result["bus_path_name"], path.name)
        self.assertGreater(result["posts"], 20)
        self.assertGreater(result["counts"].get("CLAIM", 0), 0)
        self.assertGreaterEqual(result["counts"].get("RELEASE", 0), 1)
        self.assertLessEqual(len(result["open_claims"]), result["counts"]["CLAIM"])
        self.assertTrue({0, 1} <= {s["slot"] for s in result["gpu_slots"]})
        self.assertTrue(all(c["stale"] for c in result["stale"]))


class PathTest(unittest.TestCase):
    def test_env_and_explicit_override(self) -> None:
        import os

        old = os.environ.get(bp.ENV_BUS)
        try:
            os.environ[bp.ENV_BUS] = "/tmp/x/BUS.md"
            self.assertEqual(bp.resolve_bus_path(), Path("/tmp/x/BUS.md"))
            self.assertEqual(bp.resolve_bus_path("/tmp/y.md"), Path("/tmp/y.md"))
        finally:
            if old is None:
                os.environ.pop(bp.ENV_BUS, None)
            else:
                os.environ[bp.ENV_BUS] = old


if __name__ == "__main__":
    unittest.main()
