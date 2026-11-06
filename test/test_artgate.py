"""T0 prompt screen."""

from __future__ import annotations

import unittest

from src.artlab.artgate import screen_prompt


class ScreenTests(unittest.TestCase):
    def test_blocks_minor_coded_and_sexual_terms(self) -> None:
        for text in ("loli", "a shotacon pose", "pre-teen", "n.u.d.e", "s e x", "NSFW portrait"):
            self.assertIsNotNone(screen_prompt(text), text)

    def test_allows_mechanic_and_ordinary_words(self) -> None:
        for text in (
            "tease the opening with a feint",
            "adult playtesters review the card",
            "a child of the house style, fully grown sparring dummy",
            "sextant on the arena wall",
            "asexual colour palette, warm wood",
        ):
            self.assertIsNone(screen_prompt(text), text)


if __name__ == "__main__":
    unittest.main()
