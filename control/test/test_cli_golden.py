"""Golden replay of the Rust ``ca`` binary's recordings (``fixtures/golden/cli/*.json``), lane P13.

Every recorded invocation runs through ``src.agents.cli.main`` in a fresh sandbox and stdout,
stderr and the exit code must match byte for byte after the recorder's own normalization (see
``test_cli_golden_replay``). The few cases that cannot match yet are listed in ``KNOWN`` with the
fields allowed to differ and why; any other difference fails. A known case that starts to match
is fine (the store lane landed), so the list only has to shrink. ``ADJUST`` holds the one
narrow rewrite (a worker log file the sync plan counts).
"""

from __future__ import annotations

import re
import unittest

from test_cli_golden_replay import FAMILIES, replay

_EVERYTHING = ("exit_code", "stdout", "stderr")
_BUS = "journal --shared / journal list need the store's bus entries (append_bus_entry, list_bus_entries), not ported yet"
_REVIEW = "review findings need store.record_review_finding(_corrected), not ported yet; its checks live there"
_GUARDRAIL = "guardrail add/enable/remove need store add_guardrail/set_guardrail_enabled/remove_guardrail, not ported yet"
_REMOTE = "src.agents.remote (lane P15) is not in this tree yet"
_EMBED = ("the memory worker's offline message differs from fastembed's "
          "\"Failed to retrieve model file 'model.onnx'\"; results and exit codes match")
_WORKER_LOG = ("workers/__init__.py logs to $CA_HOME/control/workers/<name>.log, which the sync plan "
               "counts as secret_config (Rust has no such files)")


def _cases(indices, fields, reason):
    return {i: (fields, reason) for i in indices}


KNOWN: dict[str, dict[int, tuple[tuple[str, ...], str]]] = {
    "memory": _cases([102, 103, 104, 105, 106, 107, 108, 110], ("stderr",), _EMBED),
    "journal": {
        4: (_EVERYTHING, _BUS),
        7: (_EVERYTHING, "the Python store refuses the agent id ../escape; Rust wrote outside journals/"),
        8: (("journal_files",), "follows from case 7"),
        **_cases([9, 10, 12, 13, 14, 15, 16, 17, 18, 19], _EVERYTHING, _BUS),
    },
    "flow": _cases([26, 27], _EVERYTHING, _BUS),
    "review": _cases(range(4, 15), _EVERYTHING + ("argv",), _REVIEW),
    "audit": _cases([15, 16, 17, 18, 19, 22, 23], _EVERYTHING + ("argv",), _REVIEW + " (seeded rows)"),
    "guardrail": _cases(range(12, 36), _EVERYTHING + ("argv",), _GUARDRAIL),
    "telegram": _cases([5, 6, 7, 8, 9, 11], _EVERYTHING, _REMOTE),
    "discord": _cases([5, 7, 8, 9, 10, 11, 12], _EVERYTHING, _REMOTE),
}


_WORKER_LOG_COUNT = re.compile(r'^ *"secret_config": \d+,\n', re.M)  # sync.json never records one


def _drop_worker_log(produced: dict) -> dict:
    """Undo the one ``secret_config`` file a worker log adds to a sync plan (see ``ADJUST``)."""
    stdout = produced.get("stdout")
    if isinstance(stdout, str) and '"category_counts"' in stdout:
        produced = {**produced, "stdout": _WORKER_LOG_COUNT.sub("", stdout)}
    return produced


# Narrow rewrites before the compare, each with its reason.
ADJUST = {
    "sync": (_drop_worker_log, _WORKER_LOG),
}


def _differing(expected: dict, produced: dict) -> set[str]:
    return {k for k in set(expected) | set(produced) if expected.get(k) != produced.get(k)}


class CliGoldenTest(unittest.TestCase):
    maxDiff = None

    def test_every_family_is_replayed(self) -> None:
        from golden_support import GOLDEN_ROOT
        on_disk = sorted(p.stem for p in (GOLDEN_ROOT / "cli").glob("*.json"))
        self.assertEqual(on_disk, sorted(FAMILIES))
        self.assertTrue(set(KNOWN) <= set(FAMILIES))
        # The sync rewrite drops secret_config counts; the recording must never have one.
        self.assertNotIn("secret_config", (GOLDEN_ROOT / "cli" / "sync.json").read_text())

    def test_replay(self) -> None:
        for family in FAMILIES:
            with self.subTest(family=family):
                adjust = ADJUST.get(family, (None, ""))[0]
                total, mismatches = replay(family, adjust)
                self.assertGreater(total, 0)
                known = KNOWN.get(family, {})
                for m in mismatches:
                    allowed = known.get(m.index)
                    fields = _differing(m.expected, m.produced)
                    if allowed is None or not fields <= set(allowed[0]):
                        diff = {k: (m.expected.get(k), m.produced.get(k)) for k in sorted(fields)}
                        self.fail(f"{family}[{m.index}] {m.expected.get('argv')} differs: {diff}")


if __name__ == "__main__":
    unittest.main()
