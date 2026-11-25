# Metric M6 — Identity + Second-Figure Check (Q12 row 6, issue #136)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Code:** `pipeline/src/assets/videos/clip_identity.py` (+ `clip_identity_mutation.py`, `pipeline/test/assets/test_clip_identity.py`)

**Advisory only.** Flags; never gates. The owner reviews every frame before a keeper.

## 1. What it detects

Two Q12 C4/E3 failure classes: **identity drift** — the character slides off-model or gets recoloured mid-clip (the crop stops resembling the locked still) — and **second figure** — a new person-sized shape appears (person-blob count exceeds the expected count).

## 2. Method

1. Body box from `rp-still-joints@1` (M4/M5 convention) scaled to the take; the locked still is cropped with the same fractions and resized to the frame crop (LANCZOS).
2. **Identity similarity** per sampled frame: `sim = 0.75 × hist + 0.25 × edge_iou` — per-channel 32-bin RGB histogram intersection plus Sobel edge-map IoU (thresholded at the crop's 70th percentile). Palette carries identity; edges forgive pose change (and, honestly, recolour — see §4).
3. **Drift flags**: `identity_drift` when the median sim over sampled frames < `DRIFT_MED_MIN` (sustained drift); `identity_swap` when the worst frame < `DRIFT_ABS_MIN` (short faults — a 4-frame identity break moves the worst, not the median, by design).
4. **Second figure**: foreground = |frame − temporal-median plate| > `FG_TOL`, dilated, connected components (4-connectivity) at quarter resolution; blobs with area in `[0.30, 2.5]×` the scaled body-box area are person-class. `second_figure` fires when the count exceeds `--expected-figures` (default 1).

## 3. Calibration (measured on the owner-kept measured-cut idle, 2026-11-24)

| Constant | Value | Basis |
| --- | --- | --- |
| `DRIFT_MED_MIN` / `DRIFT_ABS_MIN` | 0.60 / 0.55 | keeper control: median 0.782, worst 0.756; 4-frame recolour fault: worst 0.524 |
| `FG_TOL` | 24 | luma residual; plate-vs-frame idle noise sits well below |
| `PERSON_MIN_FRAC` / `PERSON_MAX_FRAC` | 0.30 / 2.5 | 0.55-scale pasted second figure must count; noise specks must not |

Recalibrate on every owner keep/reject with a 0–4 score (Q12 protocol).

## 4. Honest false-positive / false-negative notes

- **Edge IoU forgives recolour**: Sobel magnitude is inversion-invariant, so a pure palette swap only moves the histogram component; strong recolours still trip the worst-frame flag (measured 0.524 < 0.55), but subtle grading shifts can pass. The DINOv2 embedding upgrade (Q12's design; needs owner-approved weight downloads) is the planned replacement for this module's colour histogram.
- **Room-heavy body boxes cushion everything**: the measured-cut box is half background; a figure-dominant crop would separate clean and faulted clips much further. Thresholds here are conservative for exactly that reason.
- **Blob merging (under-detection, safe direction)**: two figures close together merge into one blob after dilation. The mutation places the second figure deliberately clear of the silhouette; a spawn hugging the original can be missed — M3's pair scanner is the complement.
- **Lighting changes** (a dusk backdrop) lower the histogram intersection without breaking identity — the classic palette-FP; the median flag tolerates it up to 0.60.
- **Held props crossing the box** add palette mass and can nudge sim down without an identity problem.

## 5. Validation

- **Unit tests** (10): identical crops > 0.95; full recolour (body + head) drops the histogram component < 0.40 and sim < 0.65; moved figure stays > 0.40 (pose tolerance); blob counter: one figure = 1, two separated figures = 2, noise specks ignored; box geometry; JSON round-trip; CLI guard.
- **Mutation test on the kept clip** (`clip_identity_mutation.py`): `second_figure` (0.55-scale copy in the top-right corner, 4 frames) **fires (`blobs=2`)**; `recolour` (channel inversion + rotation over the body box) **fires (`identity_swap`, worst 0.524)**; `none` (control) **silent (median 0.782, worst 0.756, blobs 1)**.

## 6. CLI

```bash
python3 pipeline/src/assets/videos/clip_identity.py CLIP.ogv \
    --still game/art/concepts/cards/measured_cut-locked.jpg \
    --joints pipeline/data/comfyui/clips/motions/measured_cut-locked.joints.json \
    --json out.json
```
