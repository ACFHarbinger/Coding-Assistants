# Metric M2 — Texture-Noise (Stipple) + Flat-Fill HF (Q12 row 2, recalibration)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Code:** `pipeline/src/assets/videos/clip_metrics.py` (`texture_energy` from T132; `flat_fill_hf` / `temporal_hf` added now), tests in `test_clip_metrics.py`

**Advisory only.** Recalibrate on every owner keep/reject with a 0–4 score.

## The two signals and their division of labour (Q12 row 2)

- **`texture_energy` (the stipple probe, gate 1.7 from T132)**: fraction of pixels that are local extrema along BOTH axes with amplitude ≥ 12 grey levels — the 2–3 px checkerboard signature of an uncollapsed latent grid ("point cloud"). Cel line art is a monotonic ramp (one-axis extremum at most) and flat fills qualify **nowhere**; screentone and hatching are the documented false-positive class.
- **`flat_fill_hf` / `temporal_hf` (added in this recalibration)**: where the REFERENCE (locked still or a clean frame) says "this should be flat" (3×3 range < 4), measure the mean |frame − 3×3 median| there. This catches **coarse** pollution the stipple probe structurally misses — a 2 px lattice passes a 3×3 median untouched (measured: checkerboard energy ≈ 0) — and compression salt/banding specks never land on the flat-fill mask of the reference. `temporal_hf` adds the variance-over-time signal: a clean clip holds steady; a stipple burst spikes the frames it touches.

## Calibration

- Stipple gate stays at `PROPOSED_TEXTURE_RATIO = 1.7` (T132: rejected fast fun-slash 2.31 both seeds; clean 20-step 1.50).
- `flat_fill_hf` has no gate yet: collect per-clip series on the next batch, correlate with owner 0–4 scores, then set a floor. Until then it is a reported diagnostic beside the stipple ratio.

## Honest notes

- A 3×3 median passes anything at lattice scale ≤ 2 px — by construction. The two probes are complements, not duplicates.
- The reference mask inherits the reference's own noise: a still with sensor noise has fewer flat pixels, shrinking the mask (safe direction).
- `temporal_hf` needs decoded frame files; wire it into the extractor's QA path when the stitcher harness consumes clips (Q10 Inspect overlay is the planned UI).
