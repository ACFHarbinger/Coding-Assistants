"""Provider parsing refuses what serde_json refuses and splits whitespace as Rust does."""

from __future__ import annotations

import unittest

from src.agents.providers import values
from src.agents.providers.deps import Deps
from src.agents.providers.quota import opencode
from src.agents.store.text import split_whitespace


class DepthTest(unittest.TestCase):
    def test_127_levels_parse_and_128_fail(self) -> None:
        self.assertEqual(values.loads("[" * 127 + "]" * 127), values.loads("[" * 127 + "]" * 127))
        with self.assertRaises(ValueError):
            values.loads("[" * 128 + "]" * 128)

    def test_very_deep_input_is_a_value_error_not_recursion(self) -> None:
        with self.assertRaises(ValueError):
            values.loads("[" * 100_000 + "]" * 100_000)

    def test_brackets_inside_strings_do_not_count(self) -> None:
        text = '{"a": "' + "[" * 500 + '\\"' + '"}'
        self.assertEqual(values.loads(text), {"a": "[" * 500 + '"'})


class WhitespaceTest(unittest.TestCase):
    def test_split_whitespace_keeps_information_separators(self) -> None:
        self.assertEqual(split_whitespace("  a b\x1cc \n"), ["a", "b\x1cc"])

    def test_opencode_reset_is_one_token_across_x1c(self) -> None:
        self.assertIsNone(opencode._reset_seconds("5h\x1c3m"))
        self.assertEqual(opencode._reset_seconds("5h 3m"), 18_180)

    def test_dir_var_trims_like_rust(self) -> None:
        deps = Deps(env={"QWEN_HOME": "\x1c"}, transport=None, run=None, secret=None, which=None)
        self.assertEqual(str(deps.dir_var("QWEN_HOME", None)), "\x1c")


if __name__ == "__main__":
    unittest.main()
