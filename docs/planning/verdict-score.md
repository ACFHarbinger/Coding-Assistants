# Verdict score (optional coherence 0-4)

The Review screen's verdict record (`<data_root>/media/verdicts.jsonl`, one JSON
line per save, append-only) may carry an optional integer `score`.

| score | meaning |
|---|---|
| 0 | unusable |
| 1 | poor |
| 2 | acceptable with visible faults |
| 3 | good |
| 4 | excellent |

- Optional: absent or null on old records and whenever the owner picks no score.
  The dashboard score row is unselected by default and sends `score` only when chosen.
- Validation: `POST /media/verdict` rejects anything but an integer 0..4 (no bool,
  no float, no string) with `score must be an integer from 0 to 4`.
- The latest line per file wins, as for `verdict`; a later line without a score
  clears the score for that file.
- Advisory only. It sits next to keep / maybe / reject and never replaces them.
  `verdict_export.py` ignores it (the take record's `owner_verdict` is unchanged).
- A learned judge may train on it as a benchmark label, but the owner's eye stays
  the authority.
