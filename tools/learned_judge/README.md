# Learned Judge (Stages 0–1, Issue #138)

Advisory-only, GPU-free label collection, readiness audit, grouped cross-validation,
cumulative-link ordinal baseline, conformal abstention, hard-negative evaluation,
and shortcut probes.

- **Owner eyes stay the authority.** The judge only flags, ranks, and abstains.
- **Zero downloads / zero GPU required.** Runs on stdlib + NumPy + Pillow.
- **Offline DINOv2 hook:** accepts an explicit local cache directory (`--dinov2-dir`)
  and skips cleanly when `torch` or local weights are unavailable.
- **Read-only toward `verdicts.jsonl`:** never modifies `~/RoguePlay-Data/media/verdicts.jsonl`.

## Usage

```bash
PYTHONPATH=tools/learned_judge/src python3 -m learned_judge audit
PYTHONPATH=tools/learned_judge/src python3 -m learned_judge benchmark
PYTHONPATH=tools/learned_judge/src python3 -m learned_judge report --out docs/planning/learned-judge-stage0-1-report.md
PYTHONPATH=tools/learned_judge/src python3 -m unittest discover -s tools/learned_judge/tests -p 'test_*.py'
```
