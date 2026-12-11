"""Golden replay of the Rust ``ca`` binary's recordings (``fixtures/golden/cli/*.json``), lane P13.

Every recorded invocation runs through ``src.agents.cli.main`` in a fresh sandbox and stdout,
stderr and the exit code must match byte for byte after the recorder's own normalization (see
``test_cli_golden_replay``). The cases that cannot match yet are listed in ``KNOWN`` with the
exact fields that differ, why, and a check for whether the gap still holds. The list is strict both ways: any
other difference fails, and a listed case whose gap still holds must still differ in exactly
those fields (so a stale entry fails too). Once a gap closes (the store port or P15's
``src.agents.remote`` lands) its entries stop applying and those cases must match.
``ADJUST`` holds the one narrow rewrite (worker log files the sync plan counts).
"""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path
from typing import Callable

from test_cli_golden_replay import FAMILIES, Adjust, Sandbox, replay

from src.agents.cli import seams

_EVERYTHING = ("exit_code", "stderr", "stdout")
_BUS = "journal --shared / journal list need the store's bus entries (append_bus_entry, list_bus_entries), not ported yet"
_REVIEW = "review findings need store.record_review_finding(_corrected), not ported yet; its checks live there"
_GUARDRAIL = "guardrail add/enable/remove need store add_guardrail/set_guardrail_enabled/remove_guardrail, not ported yet"
_REMOTE = "src.agents.remote (lane P15) is not in this tree yet"
_EMBED = ("the memory worker's offline message (store/memory_vectors.py, workers/memory) differs from "
          "\"invalid argument: ... Failed to retrieve model file 'model.onnx'\"; results and exit codes match")
_ESCAPE = "the Python store refuses the agent id ../escape; Rust wrote outside journals/"
_WORKER_LOG = ("workers/__init__.py logs to $CA_HOME/control/workers/<name>.log and the sync policy counts any "
               "unknown file as secret_config; Rust has no such files (upstream note for the workers/sync owners)")


def _always() -> bool:
    return True


def _seams_pending(*names: str) -> Callable[[], bool]:
    return lambda: any(seams.pending(n) for n in names)


def _remote_missing() -> bool:
    return importlib.util.find_spec("src.agents.remote") is None


_bus = _seams_pending("append_bus_entry", "list_bus_entries")
_review = _seams_pending("record_review_finding", "record_review_finding_corrected")
_guardrail = _seams_pending("add_guardrail", "set_guardrail_enabled", "remove_guardrail")

Known = tuple[tuple[str, ...], str, Callable[[], bool]]


def _cases(indices, fields, reason, holds) -> dict[int, Known]:
    return {i: (tuple(sorted(fields)), reason, holds) for i in indices}


_E, _O = ("stderr",), ("stdout",)  # only stderr / only stdout differs (the rest of the case matches)

KNOWN: dict[str, dict[int, Known]] = {
    "memory": _cases([102, 103, 104, 105, 106, 107, 108, 110], _E, _EMBED, _always),
    "journal": {
        **_cases([4, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19], _EVERYTHING, _BUS, _bus),
        **_cases([7], _EVERYTHING, _ESCAPE, _always),
        **_cases([8], ("journal_files",), _ESCAPE + " (follows from case 7)", _always),
    },
    "flow": _cases([26, 27], _EVERYTHING, _BUS, _bus),
    "review": {**_cases([8, 9, 10], _EVERYTHING, _REVIEW, _review),
               **_cases([4, 5, 6, 7, 11], _E, _REVIEW, _review),
               **_cases([13, 14], _O, _REVIEW, _review)},
    "audit": {**_cases([17, 18], _EVERYTHING, _REVIEW + " (seeded rows)", _review),
              **_cases([15, 16, 19, 22, 23], _O, _REVIEW + " (seeded rows)", _review)},
    "guardrail": {**_cases([12, 13, 14, 15, 20, 21, 22, 23, 26, 28, 30, 33], _EVERYTHING, _GUARDRAIL, _guardrail),
                  **_cases([16, 17, 18, 19, 24, 27, 29, 35], _O, _GUARDRAIL, _guardrail),
                  **_cases([32, 34], _E, _GUARDRAIL, _guardrail)},
    "telegram": {**_cases([5, 6, 7, 8, 9], _EVERYTHING, _REMOTE, _remote_missing),
                 **_cases([11], _E, _REMOTE, _remote_missing)},
    "discord": {**_cases([5, 7, 8, 9, 10], _EVERYTHING, _REMOTE, _remote_missing),
                **_cases([11, 12], _E, _REMOTE, _remote_missing)},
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
                known = {i: k for i, k in KNOWN.get(family, {}).items() if k[2]()}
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
