"""The memory module's Unicode tables match this machine's Rust (no worker needed).

The full comparison builds tools/unicode/probe.rs with rustc and is skipped when rustc is
missing; the fixed cases below always run.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.agents.memory import alphanumeric, lowercase
from src.agents.memory.alphanumeric import is_alphanumeric
from src.agents.memory.lowercase import to_lowercase
from src.agents.store import memory_links

PROBE = Path(__file__).resolve().parents[1] / "tools" / "unicode" / "probe.rs"


class FixedCasesTest(unittest.TestCase):
    def test_unicode_17_letters_are_alphanumeric(self) -> None:
        for c in ("\U000323B0", "\U00033479", "\U00011DB0", "\U00016EA0", "\U0001E6C0"):
            self.assertTrue(is_alphanumeric(c), hex(ord(c)))

    def test_lowercase_follows_rust_not_the_interpreter(self) -> None:
        self.assertEqual(to_lowercase("Ᲊxy"), "ᲊxy")
        self.assertEqual(memory_links._tokenize("Ᲊxy checkout"), {"ᲊxy", "checkout"})

    def test_final_sigma(self) -> None:
        self.assertEqual(to_lowercase("ΑΣ"), "ας")
        self.assertEqual(to_lowercase("ΑΣΑ"), "ασα")
        self.assertEqual(to_lowercase("Σ"), "σ")
        self.assertEqual(to_lowercase("Α'Σ"), "α'ς")  # apostrophe is case-ignorable
        self.assertEqual(to_lowercase("ΑΣ'Α"), "ασ'α")

    def test_multi_char_lowercase(self) -> None:
        self.assertEqual(to_lowercase("İ"), "i̇")


@unittest.skipUnless(shutil.which("rustc"), "rustc is not installed")
class RustProbeTest(unittest.TestCase):
    """Every code point: the tables equal what rustc's core::char reports."""

    @classmethod
    def setUpClass(cls) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "probe"
            subprocess.run(["rustc", "-O", "-o", str(binary), str(PROBE)], check=True, capture_output=True)
            cls.lines = subprocess.run([str(binary)], check=True, capture_output=True, text=True).stdout.splitlines()
        cls.version = next(line.split()[1] for line in cls.lines if line.startswith("V "))

    def test_version(self) -> None:
        # Fails, not skips: a rustc on a new Unicode version means Rust now splits and lowercases
        # differently from the tables. Run tools/unicode/generate.py.
        self.assertEqual((alphanumeric.UNICODE_VERSION, lowercase.UNICODE_VERSION), (self.version, self.version),
                         "rustc moved Unicode version; regenerate with control/tools/unicode/generate.py")

    def test_alphanumeric_every_code_point(self) -> None:
        if self.version != alphanumeric.UNICODE_VERSION:
            self.skipTest("another Unicode version")
        rust = bytearray(0x110000)
        for line in self.lines:
            if line.startswith("A "):
                _, a, b = line.split()
                rust[int(a, 16):int(b, 16) + 1] = b"\x01" * (int(b, 16) - int(a, 16) + 1)
        wrong = [cp for cp in range(0x110000)
                 if not 0xD800 <= cp <= 0xDFFF and is_alphanumeric(chr(cp)) != bool(rust[cp])]
        self.assertEqual(wrong[:10], [])

    def test_lowercase_every_code_point(self) -> None:
        if self.version != alphanumeric.UNICODE_VERSION:
            self.skipTest("another Unicode version")
        rust = {}
        for line in self.lines:
            if line.startswith("L "):
                _, cp, out = line.split()
                rust[int(cp, 16)] = "".join(chr(int(x, 16)) for x in out.split(","))
        wrong = [cp for cp in range(0x110000) if not 0xD800 <= cp <= 0xDFFF and cp != 0x3A3
                 and to_lowercase(chr(cp)) != rust.get(cp, chr(cp))]
        self.assertEqual(wrong[:10], [])


if __name__ == "__main__":
    unittest.main()
