"""Golden replay of the Rust ``ca`` binary's recordings (``fixtures/golden/cli/*.json``), lane P13.

Every recorded invocation runs through ``src.agents.cli.main`` in a fresh sandbox and stdout,
stderr and the exit code must match byte for byte after the recorder's own normalization (see
``test_cli_golden_replay``). The cases that cannot match yet are listed in ``KNOWN`` with the
exact fields that differ and why. The list is strict both ways: any other difference fails, and
a listed case must still differ in exactly those fields (so a stale entry fails too).
``ADJUST`` holds the one narrow rewrite (worker log files the sync plan counts).
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from test_cli_golden_replay import FAMILIES, Adjust, Sandbox, replay

_EMBED = ("the memory worker's offline message (store/memory_vectors.py, workers/memory) differs from "
          "\"invalid argument: ... Failed to retrieve model file 'model.onnx'\"; results and exit codes match")
_ESCAPE = "the Python store refuses the agent id ../escape; Rust wrote outside journals/"
_WORKER_LOG = ("workers/__init__.py logs to $CA_HOME/control/workers/<name>.log and the sync policy counts any "
               "unknown file as secret_config; Rust has no such files (upstream note for the workers/sync owners)")

Known = tuple[tuple[str, ...], str]


def _cases(indices, fields, reason) -> dict[int, Known]:
    return {i: (tuple(sorted(fields)), reason) for i in indices}


_E = ("stderr",)  # only stderr differs (the rest of the case matches)

# Both gaps are deliberate and live outside the CLI: the store's own refusal (journal.py) and the
# memory worker's error text. Every other recorded case must match byte for byte.
KNOWN: dict[str, dict[int, Known]] = {
    "memory": _cases([102, 103, 104, 105, 106, 107, 108, 110], _E, _EMBED),
    "journal": {
        **_cases([7], ("exit_code", "stderr", "stdout"), _ESCAPE),
        **_cases([8], ("journal_files",), _ESCAPE + " (follows from case 7)"),
    },
}


_SECRET_CONFIG = re.compile(r'^( *)"secret_config": (\d+),\n', re.M)  # sync.json never records one


def _worker_logs(sb: Sandbox) -> int:
    logs = Path(sb.ca_home) / "control" / "workers"
    return sum(1 for p in logs.iterdir() if p.is_file()) if logs.is_dir() else 0


def drop_worker_logs(stdout: str, logs: int) -> str:
    """Take ``logs`` worker log files back out of a sync plan's ``secret_config`` count.

    Only that many: a count left over stays (and fails the compare), as does a count too small.
    """
    def fix(match: re.Match) -> str:
        left = int(match.group(2)) - logs
        if left < 0:
            return match.group(0)
        return "" if left == 0 else f'{match.group(1)}"secret_config": {left},\n'
    return _SECRET_CONFIG.sub(fix, stdout) if logs and '"category_counts"' in stdout else stdout


def _after(produced: dict, _sb: Sandbox, logs: object) -> dict:
    stdout = produced.get("stdout")
    if isinstance(stdout, str):
        produced = {**produced, "stdout": drop_worker_logs(stdout, int(logs))}
    return produced


# Narrow rewrites before the compare, each with its reason. The log count is taken before each
# case: a worker the case itself starts logs after the sync scan.
ADJUST = {"sync": Adjust(_worker_logs, _after, _WORKER_LOG)}


def _differing(expected: dict, produced: dict) -> set[str]:
    return {k for k in set(expected) | set(produced) if expected.get(k) != produced.get(k)}


class CliGoldenTest(unittest.TestCase):
    maxDiff = None

    def test_every_family_is_replayed(self) -> None:
        from golden_support import GOLDEN_ROOT
        on_disk = sorted(p.stem for p in (GOLDEN_ROOT / "cli").glob("*.json"))
        self.assertEqual(on_disk, sorted(FAMILIES))
        self.assertTrue(set(KNOWN) <= set(FAMILIES))
        # The sync rewrite edits secret_config counts; the recording must never have one.
        self.assertNotIn("secret_config", (GOLDEN_ROOT / "cli" / "sync.json").read_text())

    def test_worker_log_rewrite_is_exact(self) -> None:
        plan = '{\n  "category_counts": {\n    "hub_database": 3,\n    "secret_config": 3,\n    "sync_local": 5\n'
        self.assertEqual(drop_worker_logs(plan, 3), plan.replace('    "secret_config": 3,\n', ""))
        self.assertIn('"secret_config": 1,', drop_worker_logs(plan, 2))  # a real extra file still shows
        self.assertEqual(drop_worker_logs(plan, 4), plan)  # fewer than the logs: left alone, fails
        self.assertEqual(drop_worker_logs(plan, 0), plan)

    def test_replay(self) -> None:
        for family in FAMILIES:
            with self.subTest(family=family):
                total, mismatches = replay(family, ADJUST.get(family))
                self.assertGreater(total, 0)
                known = KNOWN.get(family, {})
                seen: set[int] = set()
                for m in mismatches:
                    seen.add(m.index)
                    fields = _differing(m.expected, m.produced)
                    allowed = known.get(m.index)
                    if allowed is None or tuple(sorted(fields)) != allowed[0]:
                        diff = {k: (m.expected.get(k), m.produced.get(k)) for k in sorted(fields)}
                        self.fail(f"{family}[{m.index}] {m.expected.get('argv')} differs: {diff}"
                                  + ("" if allowed is None else f" (known fields {allowed[0]})"))
                stale = sorted(set(known) - seen)
                self.assertEqual(stale, [], f"{family}: listed in KNOWN but these cases match now; drop them")


if __name__ == "__main__":
    unittest.main()
