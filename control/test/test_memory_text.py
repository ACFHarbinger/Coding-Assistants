"""Word splitting as Rust's ``char::is_alphanumeric`` does it (no worker needed)."""

from __future__ import annotations

import unicodedata
import unittest

from src.agents.memory.alphanumeric import UNICODE_VERSION, is_alphanumeric
from src.agents.memory.text import split_words
from src.agents.store import memories, memory_links, open_hub
from src.agents.store.memory_consolidation import consolidation_clusters
from src.agents.store.memory_links import _tokenize
from test_memory_support import MemoryHome, needs_worker

LETTERS_AND_NUMBERS = frozenset({"Lu", "Ll", "Lt", "Lm", "Lo", "Nl", "Nd", "No"})


class SplitWordsTest(unittest.TestCase):
    def test_other_alphabetic_marks_stay_inside_words(self) -> None:
        # Devanagari and Thai vowel signs (Mn/Mc) and circled letters (So) are Other_Alphabetic.
        for word in ("नीति", "नेता", "समिति", "ภาษา", "เรียน", "ⒶⒷ", "xͅy"):
            with self.subTest(word=word):
                self.assertEqual(split_words(word), [word])

    def test_marks_that_are_not_alphabetic_still_split(self) -> None:
        # The virama (U+094D) and the Thai tone mark (U+0E48) are Mn but not Other_Alphabetic.
        self.assertFalse(is_alphanumeric("्"))
        self.assertFalse(is_alphanumeric("่"))
        self.assertEqual(split_words("क्ष"), ["क", "ष"])
        self.assertEqual(split_words("ก่อน"), ["ก", "อน"])
        self.assertFalse(is_alphanumeric("́"))  # combining acute: not alphabetic either
        self.assertFalse(is_alphanumeric("☃"))  # So that is not a circled letter

    def test_ascii_and_numbers(self) -> None:
        self.assertEqual(split_words("a-b_c 9"), ["a", "b", "c", "9"])
        self.assertEqual(split_words("½ Ⅻ ٣"), ["½", "Ⅻ", "٣"])  # No, Nl, Nd
        self.assertEqual(split_words(""), [""])

    def test_tokenize_keeps_whole_indic_words(self) -> None:
        self.assertEqual(_tokenize("नीति"), {"नीति"})
        self.assertEqual(_tokenize("नेता"), {"नेता"})

    @unittest.skipUnless(unicodedata.unidata_version == UNICODE_VERSION, "unicodedata is another Unicode version")
    def test_table_holds_every_letter_and_number(self) -> None:
        for code in range(0x110000):
            if 0xD800 <= code <= 0xDFFF:
                continue
            c = chr(code)
            if unicodedata.category(c) in LETTERS_AND_NUMBERS:
                self.assertTrue(is_alphanumeric(c), hex(code))
            elif is_alphanumeric(c):  # the rest is Other_Alphabetic: marks and circled letters
                self.assertIn(unicodedata.category(c), {"Mn", "Mc", "So"}, hex(code))


@needs_worker
class IndicWordsStoreTest(MemoryHome):
    """Rust sees 'नीति' and 'नेता' as two different whole words: no link, no cluster."""

    def write(self, hub, body: str) -> dict:
        return memories.write_memory(hub, memories.SHORT_TERM, "global", None, None, None, body, [])

    def test_no_auto_link_from_word_fragments(self) -> None:
        with open_hub() as hub:
            source = self.write(hub, "नीति")
            self.write(hub, "नेता")
            got = memory_links.apply_link_suggestions(hub, source["id"], "auto", 10)
            self.assertEqual(got, [])
            self.assertEqual(memory_links.list_memory_links(hub, source["id"]), [])

    def test_no_consolidation_cluster_from_word_fragments(self) -> None:
        with open_hub() as hub:
            for body in ("नीति", "नेता", "समिति नियम"):
                self.write(hub, body)
            self.assertEqual(consolidation_clusters(hub), [])


if __name__ == "__main__":
    unittest.main()
