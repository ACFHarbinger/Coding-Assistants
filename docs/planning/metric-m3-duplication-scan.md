# Metric M3 — Non-Periodic Duplication Scan (Q12 row 3, issue #136)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Code:** `pipeline/src/assets/videos/clip_duplication.py` (+ `clip_duplication_mutation.py`, `pipeline/test/assets/test_clip_duplication.py`)

**Advisory only.** M3 flags; it never gates. The owner reviews every frame before a keeper.

## 1. What it detects

The duplicated-limb / duplicated-torso class (S1): "2 arms, 1 made of skin and 1 made of energy", the old stitcher's "duplicated torso collage", and the clip variant "a second figure spawns". Per frame it reports `peaks: [{dy, dx, ncc}]` — a detected second copy at that shift — plus a `check`/`ok` status.

## 2. Method

1. **Domain: frame edges, box-cropped.** `analyze_clip` builds a per-pixel temporal median plate `bg` (used by the guards) and crops the frame's Sobel edge map to the joints-derived body box (`rp-still-joints@1`, like M4/M5) as a standalone array (zero-fill would add rectangle border edges that self-correlate at box-dimension shifts). This is the translation-invariant domain: a duplicated structure and its copy are pixel-identical there. An absolute-value change residual (`|frame − bg|`) was implemented, measured, and **rejected**: the fold against the two copies' different backgrounds destroys the pair identity (two identical patches scored `ncc = 0.04`); the bg-ratio guard (step 2) separates new structure from static texture instead.
2. **FFT autocorrelation** of the cropped edge map: every integer shift's edge-weighted NCC in one transform. Peak candidates must beat `max(NCC_MIN = 0.20, 1.8 × the shift-annulus median)`. Calibration is measurement-backed: an ink-rich pasted pair on the real keeper reads `0.234` at the true shift; the untouched keeper's strongest annulus peak is `0.08`.
3. **Mass floor (honest scope):** a global-NCC pair detector needs the duplicated structure to carry a substantial share of the box's edge energy (rule of thumb ≳ 20%; measured directly). Below that — one extra finger, a faint ghost — global NCC is blind by dilution; M6's blob/shape checks are the right tool. The real S1 target (duplicated torso/second figure) is ink-rich and sits above the floor.
4. **bg-ratio guard:** static texture self-similarity (hair strands, cloth folds repeating every ~25–35 px) fires at fixed shifts even in the control keeper. The background plate has the same signature, so a peak is rejected when the plate's own autocorr at that shift is > 0.05 and the frame peak is < 1.4× it — the peak must be genuinely NEW structure, not the room's rhythm.
5. **Scale guard:** shift magnitude in `[36, 260]` px.
6. **Periodicity guards** (the tiled-background false-positive class — shoji grids, star tiles, brickwork are the anime norm):
   - `_is_periodic(shift)`: reject when the two copies' **interior** overlap matches its shifted source (≥ 0.85 — the image already looked like that), or when their **rings** (8 px outside the search box) match (≥ 0.85) while interiors mostly match (≥ 0.30). Ring test mirrors to (−dx, −dy) when the frame edge clips the rings (autocorr symmetry).
   - `_near_periodic`: reject when any shift within 20 px is periodic. Lattice lobes sit up to half a period off the true period and slide outward as inner lobes are consumed (20 → 22 → 25 → 27 observed); chasing them by radius fails — the invariant "a real duplicated object has no periodic shift anywhere near its own" holds. (Step 1 sampling: a step-2 scan from an odd candidate shift never lands on an even period — parity bug caught in testing.)
   - `_lobe_of_stronger_period`: reject when a strictly stronger peak within ±12 px is periodic (a lobe never exceeds its parent period peak).
   - `_harmonic_is_periodic`: reject when 2s or 3s is periodic (a lattice repeats at every multiple; a two-copy duplication has nothing at 2s).
   - `_lattice_basis` comb pre-filter: ≥3 near-multiples on an axis with spacing `(k·bx, m·by)` suppresses the whole basis family, diagonal shifts included. A patch with regular internal lines forms a legitimate comb and IS suppressed — structured test fixtures must be non-periodic (learned in testing).
7. Non-maximum suppression over a `SHIFT_MIN_PX` neighbourhood; top `6` peaks per frame. All periodicity verdicts are cached per frame (12× speedup, 24 s → 2 s in the unit suite).

## 3. Calibration

| Constant | Value | Basis |
| --- | --- | --- |
| `SHIFT_MIN_PX` / `SHIFT_MAX_PX` | 36 / 260 | design: texture rhythm lives at 20–30 px; limbs/torsos at 40+ |
| `NCC_MIN` / `NCC_REL` | 0.20 / 1.8× | measured ink-rich pair on real keeper = 0.234; keeper control top = 0.08 |
| `BG_RATIO_MIN` | 1.4 | keeper texture self-matches at ~1.0× plate; new structure ≥ 1.4× |
| `CONSISTENCY_MAX` | 0.85 | pure-grid overlap consistency 1.0 at every period; real copies 0.1–0.5 |
| `RING_OC_MIN` | 0.30 | grid + single figure: rings 1.0, interior 0.32 |

Recalibrate on every owner keep/reject with a 0–4 score (the Q12 protocol): values are the advisory band, the owner's verdict is authority.

## 4. Honest false-positive / false-negative notes

- **Mass floor**: the duplicated structure must carry ≳ 20% of the search box's edge energy, else global NCC dilutes below the floor (measured: two identical 120×160 photo patches on a busy 480×640 frame score 0.01–0.13). Below the floor: M6's person-blob/shape checks. This is a property of global autocorrelation, not a tuning gap.
- **Copy on an identical lattice, within 20 px of a lattice period**: under-detected by construction (`_near_periodic`). The copy and the lattice are then statistically indistinguishable without edge-truncation analysis; flagged as future work if it ever surfaces on a real clip.
- **Whole-frame search without joints** (the CLI fallback) is weaker than the joints-box path: lattice suppression relies on the comb pre-filter and guards rather than box isolation. Always pass `--joints` for clips.
- **Identical repeated sub-shapes** (symmetric costume pieces, twin characters at regular spacing, a row of identical minions): can read as periodic and be suppressed, or — if spacing is irregular — fire. Check `peaks` visually; M6's second-figure count is the complementary detector.
- **Small boxes (< ~35 px tall)**: the ring test gets brittle (measured 0.69 on a true period); the interior-only guard still fires. Prefer boxes that contain the full figure.
- **Structured patches with regular internal lines** (a fence, a grille): form a legitimate lattice comb and are suppressed wholesale — correct behaviour, but a duplicated object with a grid texture inside the search box can ride into the same suppression.

## 5. Validation

- **Unit tests** (`test_clip_duplication.py`, 9): clean frame silent; two-blob duplicate fires at the right shift (±2 px); duplicate on a textured (noise + painted moon) background fires; pure periodic grid silent; grid + single figure silent (joints box); 8 px copy below the scale guard silent; joints box geometry; JSON round-trip; CLI guard.
- **Mutation test on a kept clip** (`clip_duplication_mutation.py`) against the owner-kept `measured-cut_blade-ready_idle-alert_seed7_fast.ogv` with `measured_cut-locked.joints.json` (2026-11-24): `duplicate` (two ink-rich non-periodic patches pasted in the box at +72 px for 4 frames) **fires at exactly `(dx=72, dy=0)`**; `none` (untouched control) **silent 0/17 sampled frames**; `tiled` (pasted lattice patch) **silent** — the real shoji-room background passes clean, which is the false-positive class the guard stack exists for.

## 6. CLI

```bash
python3 pipeline/src/assets/videos/clip_duplication.py CLIP.ogv \
    --joints pipeline/data/comfyui/clips/motions/<subject>-locked.joints.json \
    --json out.json --sample-every 2
python3 pipeline/src/assets/videos/clip_duplication_mutation.py KEEPER.ogv \
    --joints .../measured_cut-locked.joints.json --json mutation.json
```
