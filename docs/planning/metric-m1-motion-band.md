# Metric M1 — Arm-Region Motion Band + Smoothness (Q12 row 1, recalibration)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Code:** `pipeline/src/assets/videos/clip_arm_energy.py` (T201), tests `test_clip_arm_energy.py`

**Advisory only.** Recalibrate on every owner keep/reject with a 0–4 score; the owner's verdict is authority.

## What changed in this recalibration (Q12 row 1 asks for two things)

1. **Smoothness index added**: `smoothness = 1 / (1 + cv)` of the per-frame step series (cv = std/mean), reported per region next to `jerkR`. Dimensionless, bounded (0, 1]: a perfectly steady mover approaches 1.0; a bursty/snapping profile drops. `jerkR` measures second-difference energy relative to the mean step; smoothness measures the spread — they complement (a clip can be smooth but jerky in bursts, or steady with one snap).
2. **Calibration baseline** from the 24-take idle-roster study (`docs/planning/idle-arm-energy.md`): per-subject arm_R step p95 sits at `3.0–4.7` (strike), `5.8–7.3` (advance), `7.2–14.3` (block shield region). **The measured-cut T173 gate hints (arm_R p95 floor 16.0 / ceiling 42.0) do NOT transfer across subjects** — the floor would reject every roster take. Per-subject calibration: once the owner marks keeps, the kept take's p95/max anchors that subject's floor; flagged takes anchor the ceiling. `f0max` is the terminal-frame outlier signal (the block f64 flare reads 61.5 vs 19–45 siblings).

## Honest notes

- Boxes come from eyeballed lock joints (±10 px joint error just shifts a padded box); the block arm_R box necessarily includes the kite shield, and left-arm boxes include some hair for block/advance. Fine for ranking within a subject; never compare absolutes across subjects.
- The smoothness index is a summary statistic: two clips with the same smoothness can feel very different (periodic vs bursty). Always read it next to the step series, which `Inspect` can plot.
