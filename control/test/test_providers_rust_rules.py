"""Edge cases where the port once differed from Rust (verifier fix round 2).

* Numbers: ``values.loads`` reads JSON numbers as serde_json 1.0.151 does without
  ``float_roundtrip`` (de.rs ``parse_integer`` / ``parse_number`` / ``f64_from_parts``): ``-0`` and
  integers outside i64/u64 become floats, and decimals are ``significand * 10^exp`` in f64, which
  is not always the correctly rounded value Python's ``float()`` gives.
* Names: ``file_stem`` and ``extension`` follow std's ``rsplit_file_at_dot``. pathlib's
  ``stem``/``suffix`` changed between Python 3.12 and 3.14, and neither matches Rust.

Expected values come from reading serde_json and std source, not from running Rust. Everything runs
against temp dirs.
"""

from __future__ import annotations

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.providers import values as v
from src.agents.providers.quota import codex as codex_quota
from src.agents.providers.quota import hermes as hermes_quota
from src.agents.providers.spend import codex as codex_spend
from src.agents.providers.spend import hermes as hermes_spend
from src.agents.providers.spend import qwen as qwen_spend
from src.agents.providers.spend.turns import file_stem
from src.agents.store import audit, open_hub


def _negative(x: object) -> bool:
    return isinstance(x, float) and math.copysign(1.0, x) < 0


class SerdeIntegerTest(unittest.TestCase):
    def test_minus_zero_is_a_float(self) -> None:
        value = v.loads("-0")
        self.assertIsInstance(value, float)
        self.assertTrue(_negative(value) and value == 0.0)
        self.assertIsNone(v.as_u64(value))
        self.assertIsNone(v.as_i64(value))
        self.assertIsNone(v.u32_of(v.loads('{"n":-0}')["n"]))

    def test_plain_zero_and_minus_zero_point_zero(self) -> None:
        self.assertEqual((v.loads("0"), type(v.loads("0"))), (0, int))
        self.assertTrue(_negative(v.loads("-0.0")))
        self.assertEqual(v.loads("[-0,0,-1]")[1:], [0, -1])

    def test_i64_bounds(self) -> None:
        self.assertEqual(v.loads("-9223372036854775808"), -(2**63))
        self.assertIsInstance(v.loads("-9223372036854775808"), int)
        below = v.loads("-9223372036854775809")
        self.assertIsInstance(below, float)
        self.assertEqual(below, -float(2**63 + 1))
        self.assertIsInstance(v.loads("-18446744073709551615"), float)

    def test_u64_bounds(self) -> None:
        self.assertEqual(v.loads("18446744073709551615"), v.U64_MAX)
        self.assertIsInstance(v.loads("18446744073709551615"), int)
        above = v.loads("18446744073709551616")
        self.assertIsInstance(above, float)
        # parse_long_integer: significand 1844674407370955161, one more digit as the exponent.
        self.assertEqual(above, float(1844674407370955161) * 10.0)
        self.assertIsNone(v.as_u64(above))

    def test_long_integers(self) -> None:
        big = v.loads("1" + "0" * 299)
        self.assertIsInstance(big, float)
        self.assertEqual(big, float(1000000000000000000) * float("1e281"))
        with self.assertRaises(ValueError):
            v.loads("1" + "0" * 400)  # NumberOutOfRange
        with self.assertRaises(ValueError):
            v.loads("9" * 5000)  # also past Python's int() digit limit
        self.assertTrue(_negative(v.loads("-" + "1" * 25)))


class SerdeFloatTest(unittest.TestCase):
    def test_decimals_are_significand_times_a_power_of_ten(self) -> None:
        # Correctly rounded these are 6.1686933e-27, 1e-301 and 3.84958e+236.
        self.assertEqual(v.loads("6.1686933e-27"), 6.168693300000001e-27)
        self.assertEqual(v.loads("0.1e-300"), 9.999999999999999e-302)
        self.assertEqual(v.loads("384958e231"), 3.8495800000000004e+236)
        self.assertEqual(v.loads("-1574703e169"), -1.5747029999999998e+175)

    def test_ordinary_values_are_unchanged(self) -> None:
        for text in ("0.1", "12.5", "0.03", "1e23", "1.5e300", "5e-324", "2.2250738585072014e-308",
                     "1.7976931348623157e308", "123456789012345678e-5", "-3.25"):
            with self.subTest(text=text):
                self.assertEqual(v.loads(text), float(text))

    def test_range_errors(self) -> None:
        for text in ("1e309", "1.8e308", "1e2147483648", "-1e99999999999"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                v.loads(text)
        self.assertEqual(v.loads("0e99999999999"), 0.0)
        self.assertTrue(_negative(v.loads("-1e-99999999999")))
        self.assertEqual(v.loads("1e-400"), 0.0)

    def test_long_mantissas_drop_digits_past_u64(self) -> None:
        # parse_decimal_overflow ignores the digits that would overflow the u64 significand.
        self.assertEqual(v.loads("0.123456789012345678901234567890"),
                         float(12345678901234567890) / float("1e20"))


def _zeros(count: int) -> str:
    return "0" * count


class SerdeJsonOwnTablesTest(unittest.TestCase):
    """The number tables of serde_json 1.0.151 tests/test.rs (test_parse_f64 / _i64 / _u64 /
    _negative_zero / _number_errors, default features), copied from the registry source."""

    OK = [
        ("0.0", 0.0), ("3.0", 3.0), ("3.1", 3.1), ("-1.2", -1.2), ("0.4", 0.4),
        ("2.638344616030823e-256", 2.638344616030823e-256), ("3.00", 3.0), ("0.4e5", 0.4e5),
        ("0.4e+5", 0.4e5), ("0.4e15", 0.4e15), ("0.4e+15", 0.4e15), ("0.4e-01", 0.4e-1),
        (" 0.4e-01 ", 0.4e-1), ("0.4e-001", 0.4e-1), ("0.4e-0", 0.4e0), ("0.00e00", 0.0),
        ("0.00e+00", 0.0), ("0.00e-00", 0.0), ("3.5E-2147483647", 0.0),
        ("0.0100000000000000000001", 0.01), ("-9223372036854775808", float(-(2**63)) - 1.0),
        ("18446744073709551616", float(2**64 - 1) + 1.0),
        ("0.0000000000000002220446049250313", 2.220446049250313e-16),
        ("0.0000000000000000000000000000000000000000000000000123e50", 1.23),
        ("100e-777777777777777777777777777", 0.0),
        ("1010101010101010101010101010101010101010", 10101010101010101010e20),
        ("0.1010101010101010101010101010101010101010", 0.1010101010101010101),
        ("0e1000000000000000000000000000000000000000000000", 0.0),
        ("1" + _zeros(308), 1e308), ("1" + _zeros(300) + ".0e8", 1e308),
        ("1" + _zeros(300) + "e8", 1e308), ("1" + _zeros(318) + "e-10", 1e308),
        ("-2", -2), ("-1234", -1234), (" -1234 ", -1234), (str(-(2**63)), -(2**63)),
        (str(2**63 - 1), 2**63 - 1), ("0", 0), ("3", 3), ("1234", 1234), (str(2**64 - 1), 2**64 - 1),
    ]
    NEGATIVE_ZERO = ["-0", "-0.0", "-0e2", "-0.0e2", "-1e-400",
                     "-1e-4000000000000000000000000000000000000000000000000"]
    ERRORS = ["+", ".", "-", "00", "0x80", ".0", "0.", "1.", "1.a", "1.e1", "1e", "1e+", "1a",
              "100e777777777777777777777777777", "-100e777777777777777777777777777",
              "1" + _zeros(309), "1" + _zeros(300) + ".0e9", "1" + _zeros(300) + "e9", "1e1000"]

    def test_values(self) -> None:
        for text, want in self.OK:
            with self.subTest(text=text[:40]):
                self.assertEqual(float(v.loads(text)), float(want))  # type: ignore[arg-type]

    def test_negative_zero(self) -> None:
        for text in self.NEGATIVE_ZERO:
            with self.subTest(text=text):
                self.assertTrue(_negative(v.loads(text)))

    def test_errors(self) -> None:
        for text in self.ERRORS:
            with self.subTest(text=text[:40]), self.assertRaises(ValueError):
                v.loads(text)


class NegativeZeroEffectsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.root / "hub")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_qwen_minus_zero_tokens_write_no_row(self) -> None:
        path = self.root / "usage_record.jsonl"
        path.write_text('{"sessionId":"S","models":{"m":{"inputTokens":-0}}}\n', encoding="utf-8")
        self.assertEqual(qwen_spend.session_turns(path, "S"), [])
        with open_hub() as hub:
            qwen_spend.record_qwen_session_usage(hub, path, "S", "hub-s")
            rows = [e for e in audit.list_audit_events(hub.conn) if e["operation"] == "provider.usage"]
        self.assertEqual(rows, [])

    def test_codex_minus_zero_id_falls_back_to_the_line_id(self) -> None:
        path = self.root / "sess.jsonl"
        line = ('{"type":"event_msg","id":-0,"payload":{"type":"token_count",'
                '"info":{"last_token_usage":{"input_tokens":7}}}}')
        path.write_text(line + "\n", encoding="utf-8")
        [turn] = codex_spend.codex_measured_turns(path, 10)
        self.assertEqual(turn.usage_key, "sess:" + v.stable_line_id(line))

    def test_codex_quota_minus_zero_percent_is_no_window(self) -> None:
        response = {"id": 2, "result": {"rateLimits": {"primary": v.loads('{"usedPercent":-0,"resetsAt":5}')}}}
        out = codex_quota.codex_quota_from_response(response, 0)
        self.assertEqual((out["status"], out["detail"], out["windows"]),
                         ("unavailable", "Codex returned no populated rate-limit windows", []))


class RustFileNameTest(unittest.TestCase):
    STEMS = {"sess.": "sess", "a.b.": "a.b", "..x": ".", ".x": ".x", "x": "x", "a.json": "a",
             "a..json": "a.", "...json": "..", "..json": ".", ".json": ".json", "a.json.": "a.json"}
    EXTENSIONS = {"..json": "json", "...json": "json", "a.json": "json", ".json": None, "a.json.": "",
                  "x": None, "a..json": "json", "sess.": ""}

    def test_file_stem(self) -> None:
        for name, stem in self.STEMS.items():
            with self.subTest(name=name):
                self.assertEqual(file_stem(Path("/t") / name), stem)
                self.assertEqual(v.file_stem(Path("/t") / name), stem)
        self.assertIsNone(v.file_stem(Path("/t/..")))
        self.assertIsNone(v.file_stem(Path("/")))

    def test_extension(self) -> None:
        for name, ext in self.EXTENSIONS.items():
            with self.subTest(name=name):
                self.assertEqual(v.extension(Path("/t") / name), ext)
        self.assertIsNone(v.extension(Path("/t/..")))

    def test_hermes_reads_a_dot_dot_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp)
            (reports / "..json").write_text('{"session_id":"s1","input_tokens":3}', encoding="utf-8")
            (reports / "s2.json.").write_text('{"session_id":"s2","input_tokens":4}', encoding="utf-8")
            [report] = hermes_spend.hermes_usage_turns(reports, None)
            self.assertEqual(report.turn.prompt_tokens, 3)
            self.assertTrue(report.turn.usage_key.startswith("s1:.:"))
            usage = hermes_quota.local_usage_from(reports)
        self.assertIsNotNone(usage)
        self.assertEqual(usage.sessions, 1)  # "s2.json." has an empty extension

    def test_transcript_session_key_from_a_trailing_dot_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sess."
            line = ('{"type":"event_msg","payload":{"type":"token_count",'
                    '"info":{"last_token_usage":{"input_tokens":7}}}}')
            path.write_text(line + "\n", encoding="utf-8")
            [turn] = codex_spend.codex_measured_turns(path, 10)
        self.assertEqual(turn.usage_key, "sess:" + v.stable_line_id(line))


if __name__ == "__main__":
    unittest.main()

