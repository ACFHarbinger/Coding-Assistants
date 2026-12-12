"""The golden harness itself: Normalizer, fixture text, RFC 3339, replay helpers."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents.store.clock import parse_rfc3339, rfc3339


class NormalizerTest(unittest.TestCase):
    """The two cases in ``crates/hub/src/golden.rs`` plus the rules they leave implicit."""

    def test_ids_and_times_get_stable_placeholders(self) -> None:  # golden.rs
        n = g.Normalizer()
        a = "123e4567-e89b-42d3-a456-426614174000"
        b = "7acdda1c-9a68-4d08-8ca0-6f2bce8327b7"
        value = n.normalize(
            {
                "id": a,
                "ref": f"task {a} after {b}",
                "at": "2026-12-10T21:00:00Z",
                "again": "2026-12-10T21:00:00Z",
                "later": "2026-12-10T22:00:00+00:00",
                "n": 3,
            }
        )
        self.assertEqual(
            value,
            {
                "id": "<uuid:1>",
                "ref": "task <uuid:1> after <uuid:2>",
                "at": "<ts:1>",
                "again": "<ts:1>",
                "later": "<ts:2>",
                "n": 3,
            },
        )

    def test_longer_path_prefixes_win(self) -> None:  # golden.rs
        n = g.Normalizer()
        n.add_path("/tmp/x", "<tmp>")
        n.add_path("/tmp/x/hub", "<hub>")
        self.assertEqual(n.normalize_str("/tmp/x/hub/hub.db"), "<hub>/hub.db")
        self.assertEqual(n.normalize_str("/tmp/x/other"), "<tmp>/other")

    def test_numbering_follows_sorted_keys_key_before_value(self) -> None:
        n = g.Normalizer()
        out = n.normalize({"b": "2026-01-01T00:00:00Z", "a": ["2026-01-02T00:00:00Z"]})
        self.assertEqual(out, {"a": ["<ts:1>"], "b": "<ts:2>"})
        uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        self.assertEqual(n.normalize({uid: "2026-01-03T00:00:00Z"}), {"<uuid:1>": "<ts:3>"})

    def test_uppercase_uuid_is_the_same_id(self) -> None:
        n = g.Normalizer()
        lower = "7acdda1c-9a68-4d08-8ca0-6f2bce8327b7"
        self.assertEqual(n.normalize_str(lower.upper()), "<uuid:1>")
        self.assertEqual(n.normalize_str(f"x{lower}y"), "x<uuid:1>y")

    def test_whole_timestamp_skips_paths_and_partial_ones_do_not_count(self) -> None:
        n = g.Normalizer()
        n.add_path("2026", "<year>")
        self.assertEqual(n.normalize_str("2026-12-10T21:00:00Z"), "<ts:1>")
        self.assertEqual(n.normalize_str("at 2026-12-10T21:00:00Z"), "at <year>-12-10T21:00:00Z")
        self.assertEqual(n.timestamps, {"2026-12-10T21:00:00Z": "<ts:1>"})

    def test_paths_replace_one_after_another(self) -> None:
        n = g.Normalizer()
        n.add_path("/a/b", "<ab>")
        n.add_path("<ab>/c", "<abc>")  # longest first, so it runs before "/a/b" has produced "<ab>"
        self.assertEqual(n.normalize_str("/a/b/c"), "<ab>/c")

    def test_new_maps_home(self) -> None:
        with mock.patch.dict("os.environ", {"HOME": "/home/someone"}):
            self.assertEqual(g.Normalizer.new().normalize_str("/home/someone/x"), "<home>/x")
        with mock.patch.dict("os.environ", {"HOME": ""}):
            self.assertEqual(g.Normalizer.new().paths, [])

    def test_absorb_advances_counters(self) -> None:
        n = g.Normalizer()
        n.normalize_str("2026-01-01T00:00:00Z")
        n.absorb({"x": ["<uuid:2>", "y <ts:3>"]})
        self.assertEqual(n.normalize_str("2026-01-02T00:00:00Z"), "<ts:4>")
        self.assertEqual(n.normalize_str("7acdda1c-9a68-4d08-8ca0-6f2bce8327b7"), "<uuid:3>")


class Rfc3339Test(unittest.TestCase):
    """chrono 0.4.45 ``parse_from_rfc3339`` accepts exactly these."""

    ACCEPT = [
        "2026-12-10T21:00:00Z",
        "2026-12-10t21:00:00z",
        "2026-12-10 21:00:00+00:00",
        "2026-12-10T21:00:00.123456789+05:30",
        "2026-12-10T21:00:00.1234567891234-01:00",
        "2026-12-10T23:59:60Z",
        "2024-02-29T00:00:00Z",
        "0000-01-01T00:00:00Z",
        "2026-12-10T21:00:00−01:00",
        "2026-12-10T21:00:00+23:59",
    ]
    REJECT = [
        "2026-12-10",
        "2026-12-10T21:00:00",
        "2026-12-10T21:00:00.Z",
        "2026-12-10T21:00:00+0000",
        "2026-12-10T21:00:00+24:00",
        "2026-12-10T21:00:00+00:60",
        "2025-02-29T00:00:00Z",
        "2026-13-01T00:00:00Z",
        "2026-12-10T24:00:00Z",
        "2026-12-10T21:00:61Z",
        "2026-12-10T21:00:00Z ",
        " 2026-12-10T21:00:00Z",
        "2026-12-10T21:00:00ZZ",
        "2026-12-10X21:00:00Z",
        "２026-12-10T21:00:00Z",
    ]

    def test_accept_and_reject(self) -> None:
        for text in self.ACCEPT:
            self.assertTrue(g.is_rfc3339(text), text)
        for text in self.REJECT:
            self.assertFalse(g.is_rfc3339(text), text)

    def test_error_text_is_chronos(self) -> None:
        cases = {
            "nope": "premature end of input",
            "2026-12-10T21:00:00Zx": "trailing input",
            "2026-02-30T21:00:00Z": "input is out of range",
            "2026-12-10T21:00:00?00:00": "input contains invalid characters",
        }
        for text, message in cases.items():
            with self.assertRaises(g.Rfc3339Error) as ctx:
                parse_rfc3339(text)
            self.assertEqual(str(ctx.exception), message, text)

    def test_value_and_round_trip(self) -> None:
        self.assertEqual(parse_rfc3339("1970-01-01T01:00:00+01:00"), 0)
        ns = 1_765_400_000_123_456_789
        self.assertEqual(parse_rfc3339(rfc3339(ns)), ns)
        self.assertTrue(rfc3339(1_765_400_000_000_000_000).endswith(":20+00:00"))
        self.assertTrue(rfc3339(1_765_400_000_120_000_000).endswith(".120+00:00"))
        self.assertTrue(rfc3339(1_765_400_000_123_400_000).endswith(".123400+00:00"))


class FixtureTextTest(unittest.TestCase):
    def test_every_recorded_json_fixture_round_trips_byte_for_byte(self) -> None:
        checked = 0
        for path in sorted(g.GOLDEN_ROOT.rglob("*.json")):
            text = path.read_text(encoding="utf-8")
            # Hand-written inputs and raw recorded payloads are not to_fixture_text output.
            if path.name.startswith("_") or not text.endswith("\n"):
                continue
            self.assertEqual(g.to_fixture_text(json.loads(text)), text, path)
            checked += 1
        self.assertGreater(checked, 200)

    def test_serde_float_layout(self) -> None:
        cases = {
            1.0: "1.0",
            -0.0: "-0.0",
            0.1: "0.1",
            1e-5: "0.00001",
            1.5e-5: "0.000015",
            2.2e-6: "2.2e-6",
            1e15: "1000000000000000.0",
            1e16: "1e+16",
            1.5e300: "1.5e+300",
            float("nan"): "null",
        }
        for value, text in cases.items():
            self.assertEqual(g.to_compact(value), text, value)

    def test_layout(self) -> None:
        value = {"b": [], "a": {}, "c": [1, {"y": "é\n", "x": None}], "d": True}
        self.assertEqual(
            g.to_fixture_text(value),
            '{\n  "a": {},\n  "b": [],\n  "c": [\n    1,\n    {\n      "x": null,\n      "y": "é\\n"\n'
            "    }\n  ],\n  \"d\": true\n}\n",
        )
        self.assertEqual(g.to_compact(value), '{"a":{},"b":[],"c":[1,{"x":null,"y":"é\\n"}],"d":true}')

    def test_fixture_names_cannot_escape(self) -> None:  # golden.rs
        with self.assertRaises(ValueError):
            g.fixture_path("..", "x.json")
        self.assertTrue(str(g.fixture_path("schema", "tables.json")).endswith("fixtures/golden/schema/tables.json"))


class SeededDbTest(unittest.TestCase):
    def test_reassembly_checks_the_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = g.reassemble_seeded_db(Path(tmp))
            manifest = g.load_fixture("schema", g.SEEDED_MANIFEST)
            self.assertEqual(db.stat().st_size, manifest["len"])
            # A copy of the fixtures with one flipped byte must be refused.
            fake = Path(tmp) / "golden"
            shutil.copytree(g.GOLDEN_ROOT / "schema", fake / "schema")
            part = fake / "schema" / manifest["parts"][-1]["name"]
            data = bytearray(part.read_bytes())
            data[-1] ^= 1
            part.write_bytes(bytes(data))
            with mock.patch.object(g, "GOLDEN_ROOT", fake), self.assertRaises(ValueError):
                g.reassemble_seeded_db(Path(tmp))


class ReplayHelpersTest(unittest.TestCase):
    def test_bind_reads_nested_json_text(self) -> None:
        out = {"id": "x", "rows": [{"a": 1}], "process_json": '{"grant_id":"g-1"}'}
        self.assertEqual(g.bind(out, "/id"), "x")
        self.assertEqual(g.bind(out, "/rows/0/a"), 1)
        self.assertEqual(g.bind(out, "/process_json#/grant_id"), "g-1")
        with self.assertRaises(KeyError):
            g.bind(out, "/rows/01/a")

    def test_output_walk_numbers_embedded_times_and_handoff_stamps(self) -> None:
        n = g.Normalizer()
        ts = "2026-12-10T21:00:00.123+00:00"
        stamp = "2026-12-10T21-00-00-123+00-00"
        out = g.walk(n, {"msg": f"at {ts}", "file": f"handoffs/{stamp}-claude.md", "age_seconds": 7}, True)
        self.assertEqual(out, {"age_seconds": 0, "file": "handoffs/<ts:1>-claude.md", "msg": "at <ts:1>"})
        self.assertEqual(g.walk(n, {"event_hash": "a" * 64}, True), {"event_hash": "<sha256>"})

    def test_input_walk_keeps_timestamps(self) -> None:
        n = g.Normalizer()
        self.assertEqual(g.walk(n, {"at": "2099-01-01T00:00:00Z"}, False), {"at": "2099-01-01T00:00:00Z"})
        self.assertEqual(n.timestamps, {})


if __name__ == "__main__":
    unittest.main()
