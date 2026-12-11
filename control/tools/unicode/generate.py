"""Regenerate the memory module's Unicode tables from this machine's Rust standard library.

    cd control && python3 tools/unicode/generate.py

Builds tools/unicode/probe.rs with rustc, reads what core::char reports (is_alphanumeric,
to_lowercase, and the cased / case-ignorable sets behind str::to_lowercase's final-sigma rule),
and rewrites src/agents/memory/alphanumeric.py and src/agents/memory/lowercase.py. Run it when
the Rust toolchain moves to a new Unicode version, then rerun the control tests.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEMORY = HERE.parents[1] / "src" / "agents" / "memory"


def _probe() -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "probe"
        subprocess.run(["rustc", "-O", "-o", str(binary), str(HERE / "probe.rs")], check=True)
        rustc = subprocess.run(["rustc", "--version"], check=True, capture_output=True, text=True).stdout.strip()
        lines = subprocess.run([str(binary)], check=True, capture_output=True, text=True).stdout.splitlines()
    return [f"R {rustc}", *lines]


def _ranges(lines: list[str], tag: str) -> list[tuple[int, int]]:
    return [(int(a, 16), int(b, 16)) for t, a, b in (line.split() for line in lines if line.startswith(tag + " ")) if t == tag]


def _flat(pairs: list[tuple[int, int]]) -> str:
    values = [f"0x{v:X}" for pair in pairs for v in pair]
    rows = [", ".join(values[i:i + 10]) for i in range(0, len(values), 10)]
    return "".join(f"    {row},\n" for row in rows)


def main() -> int:
    lines = _probe()
    rustc = lines[0][2:]
    version = next(line.split()[1] for line in lines if line.startswith("V "))
    source = f"rustc's core::char (``{rustc}``, Unicode {version}) via tools/unicode/generate.py"
    alnum = _ranges(lines, "A")
    (MEMORY / "alphanumeric.py").write_text(f'''"""``char::is_alphanumeric`` as one static table, so every interpreter splits words alike.

Generated from {source}; do not edit by hand. ``unicodedata`` cannot stand in for it: it has no
``Other_Alphabetic``, and its Unicode version follows the interpreter (15.0 on 3.12, 16.0 on 3.14).
"""

from __future__ import annotations

from bisect import bisect_right

UNICODE_VERSION = "{version}"

# Inclusive (first, last) code point pairs, sorted and merged.
_RANGES = (
{_flat(alnum)})
_STARTS = _RANGES[0::2]
_ENDS = _RANGES[1::2]


def is_alphanumeric(c: str) -> bool:
    """``char::is_alphanumeric`` for one character."""
    cp = ord(c)
    if cp < 0x80:
        return c.isascii() and c.isalnum()
    index = bisect_right(_STARTS, cp) - 1
    return index >= 0 and cp <= _ENDS[index]
''', encoding="utf-8")
    lower = []
    for line in lines:
        if line.startswith("L "):
            _, cp, out = line.split()
            lower.append((int(cp, 16), "".join(chr(int(x, 16)) for x in out.split(","))))
    entries = "".join(f"    0x{cp:X}: {text!r},\n" for cp, text in lower)
    (MEMORY / "lowercase.py").write_text(f'''"""``str::to_lowercase`` with static tables, so every interpreter lowercases as Rust does.

Generated from {source}; do not edit by hand. ``str.lower()`` follows the interpreter's Unicode
version (15.0 on 3.12, 16.0 on 3.14), so it disagrees with Rust and between interpreters.
Capital sigma becomes final ``ς`` when, as in Rust's ``map_uppercase_sigma``, it follows a cased
letter (skipping case-ignorable characters) and no cased letter follows it.
"""

from __future__ import annotations

from bisect import bisect_right

UNICODE_VERSION = "{version}"

_LOWER = {{
{entries}}}

# Case_Ignorable, and Cased-but-not-Case_Ignorable: inclusive (first, last) pairs.
_IGNORABLE = (
{_flat(_ranges(lines, "C"))})
_CASED = (
{_flat(_ranges(lines, "K"))})


def _in(table: tuple[int, ...], c: str) -> bool:
    index = bisect_right(table[0::2], ord(c)) - 1
    return index >= 0 and ord(c) <= table[1::2][index]


def _cased_after_ignorable(chars) -> bool:
    for c in chars:
        if not _in(_IGNORABLE, c):
            return _in(_CASED, c)
    return False


def to_lowercase(text: str) -> str:
    """``str::to_lowercase``."""
    out = []
    for index, c in enumerate(text):
        if c == "\\u03a3":
            final = (_cased_after_ignorable(reversed(text[:index]))
                     and not _cased_after_ignorable(text[index + 1:]))
            out.append("\\u03c2" if final else "\\u03c3")
        else:
            out.append(_LOWER.get(ord(c), c))
    return "".join(out)
''', encoding="utf-8")
    print(f"wrote alphanumeric.py ({len(alnum)} ranges) and lowercase.py ({len(lower)} mappings), Unicode {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
