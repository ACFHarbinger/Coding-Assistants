# Metric M7 — Effect-vs-Body Travel Ratio (Q12 row 7, issue #136)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Code:** `pipeline/src/assets/videos/clip_effect_travel.py` (+ `pipeline/test/assets/test_clip_effect_travel.py`)

**Advisory only.** Flags; never gates. The owner reviews every attack clip before a keeper.

## 1. What it detects

Failure A1 — the owner's exact rejection of the FX-over-idle attack: *"her hand doesn't move with the swing animation"*. The effect arcs across the frame while the visible hand stays still. The metric reports the two travel distances and their ratio.

## 2. Method

1. **Hand signal: M4's validated tracker** (`clip_limb.analyze_frames`, forward-backward LK on hand-capsule corners), keyed off the `rp-arm-track@1` rest pose. Reusing M4 matters: a change-residual centroid was measured to be FX-polluted (21 px of fake "hand travel" on the known-static-hand clip — the slash overlaps the hand window), while the FX overlay has too few corners to move M4's tracks. `hand_travel = max(hand_disp_px)` over the track's frame window.
2. **Effect centroid** per frame: the FX palette (white/ivory cores, crimson/gold speed rims — the colours `fx_over_idle.py` paints with), centroid over the mask. The mask **excludes the arm hull plus the torso side** (1.6× chain width toward the shoulder): her ivory blouse is otherwise the dominant "effect" (measured: centroid locked at ~(199, 321) — her costume).
3. **Ratio** = effect path length / `max(hand_travel, HAND_FLOOR_PX)`. `effect_without_hand` fires when effect travel ≥ `EFFECT_MIN_PX` and ratio > `RATIO_MAX`.
4. **Peak alignment**: frame of peak hand step vs peak effect step; `peak_misaligned` fires when |Δ| > `ALIGN_MAX_FRAMES` (only when the effect actually travelled — idle starfield specks must not fire it).

## 3. Calibration (measured on the owner-rejected FX clip vs the keeper idle, 2026-11-24)

| Constant | Value | Basis |
| --- | --- | --- |
| `EFFECT_MIN_PX` | 20 | keeper blouse/starfield leak reads 16.1; the owner-rejected slash reads 26.7 |
| `RATIO_MAX` | 2.0 | rejected clip: hand 7.6 / effect 26.7 = 3.53; keeper: 6.3 / 16.1 = 2.54 (below via the travel floor, not the ratio) |
| `HAND_FLOOR_PX` | 4 | a truly static hand must not explode the ratio |
| `ALIGN_MAX_FRAMES` | 4 | the attack beat is ~4 frames |

Recalibrate on every owner keep/reject with a 0–4 score (Q12 protocol). The keeper's 2.54 ratio shows the metric is threshold-sensitive: the EFFECT_MIN floor, not the ratio, separates these two clips today.

## 4. Honest false-positive / false-negative notes

- **Palette collision with the costume** is the big one: ivory-on-ivory means the exclusion box does the real work. A character whose costume IS crimson/gold would need a per-character exclusion (the arm track's rest pose provides it, but the torso extension is heuristic).
- **Effects designed as long trails** read a high ratio by design — the owner sees the same number; the flag is advisory.
- **Effects fully inside the exclusion** (an impact flash on the blade) don't move the centroid; M7 measures travel, not presence.
- **Tracks dying mid-window**: if M4 loses all hand tracks the metric raises (needs ≥3 seed corners); a hand fully occluded by the FX for the whole beat has no signal here.

## 5. Validation

- **Unit tests** (7): white-bar and crimson-bar centroids found at the right position; plain frame has no effect; path length math; ratio-flag inequality; CLI guard; JSON round-trip.
- **Real-content validation**: the owner-rejected `measured-cut_attack-fx_idle-alert_seed7.ogv` **flags `effect_without_hand` (hand 7.6 px, effect 26.7 px, ratio 3.53)** — the owner's "her hand doesn't move" quantified; the owner-kept `measured-cut_blade-ready_idle-alert_seed7_fast.ogv` is **silent** (hand 6.3, effect leak 16.1 < floor).
