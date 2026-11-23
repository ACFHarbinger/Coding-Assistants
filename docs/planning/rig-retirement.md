# Rig Retirement — the measured-cut 2D cut-out rig is retired for body swings

**Date:** 2026-11-23
**Author:** Kimi (`agent/kimi`, T181)
**Status:** Owner decision (Sprint 30 header, after the `attack.v4` crop review). **Do not iterate the rig for body swings.** It stays online as the FX/smear compositing testbed.

---

## 1. What the rig is

A 2D cut-out rig: the owner-locked still `measured_cut-locked.jpg` segmented into 19 hinged RGBA parts + a background plate (`game/art/concepts/cards/measured_cut-rig/`, built by `rig_cutout.py`, spec `parts.spec.json`), posed by sparse keyframe files (`attack.json`, `attack.v2.json`, `attack.v3.json`, `attack.v4.json`) and rendered by `rig_preview.py`. The goal was a loopable dagger-attack clip for the measured-cut card without GPU generation.

## 2. Why it fails on swings

The rig converged on every **gate** and still failed the **eye**. Each fix round removed the artifacts it targeted and exposed a new class somewhere else on the sweep:

| Round | Change | Removed | Newly exposed |
| --- | --- | --- | --- |
| T141/T146 | v2 parts: label-map ownership, painted hidden fills, opaque plate; 100% crop audit | flat fills, coverage gaps | floating black ribbons (deep hidden fill swinging out), ghost dagger tip, black-wedge forearm, chest/waist blocks |
| T148 | silhouette annex + extended dagger polygon, per-part collars `8–18 px`, arms-over-blazer painter order, plate inpaint | ribbons, ghost tip, wedge | — (`attack.v2` clean at `f00/24/32/48`) |
| T154 | `attack.v3.json` bold strike (`148.5°` sweep, `24 px` lunge) — motion envelope widened | tame v2 read | tan collar shards at sleeve/forearm, smeared ghost arm+dagger on the plate at `x≈88..250, y≈290..340`, wood bar on the dagger tip |
| T160 | structure-preserving row-extension plate fill, feather clipped to part domain, collars `16 → 8 px` on the 5 swinging parts, dagger trim `x ≥ 113` | ghost smear, shards, wood bar | small flat collar slivers at the sleeve/forearm edges on the widest sweep (`f24–f48`) |
| T165 | `attack.v4.json` clean-range keys (every limb inside the `8–12 px` collars, bold strike kept through `hand_R`/`dagger` only) | — | owner verdict: **torn sleeve slivers, smeared parts, duplicate ghost dagger at `f24–f48` still present** |

The pattern is structural, not a matter of one more fix:

1. **Rest exactness does not predict motion cleanliness.** `rest_diff` was `0.0` (max 0) from T141 onward and the Krita flatten of the `.kra` matched pixel-exactly — yet every widened sweep found new seams. A still is a single solved frame; a swing is a one-parameter family of occlusion problems.
2. **The collar catch-22.** Hidden regions behind a part are *invented* pixels. Large collars keep seams covered but swing out as shards/ribbons; small collars (`8 px`) behave at rest but expose flat slivers and plate holes at sweep extremes. T160's feather-clipped collars and row-extension fill pushed both sides of the trade as far as paint allows; v4 kept every limb inside the budget and it still read broken at 100%.
3. **Occlusion hierarchy is hand-authored per frame.** Real cloth solves elbow-over-blazer ordering continuously; the rig's painter order is a global stack plus per-key overrides, so mid-sweep the sleeve and blazer tail dispute ownership of the same pixels, and the plate behind them shows a duplicate ghost of whatever was trimmed.
4. **Artifacts moved instead of shrinking.** Four consecutive fix rounds each cleared their target and the remaining defect count at the sweep extremes stayed roughly constant. That is the empirical stop signal: effort was being redirected, not reduced.

## 3. Stop criteria (for the next cut-out attempt, wherever it starts)

- **Gates are necessary, not sufficient.** `rest_diff ≤ 1.5` mean (0.0 achieved), `--loop-check` clean, and no off-canvas parts must all pass *before* any eye review — but they say nothing about sweep extremes.
- **The only arbiter is a 100% crop audit of the sweep-extreme frames** (`f24/31/32/48` on this rig), inspected at native pixels, before calling anything clean. This was done every round here; the criterion that was missing was the next one.
- **Stop when a fix round moves artifacts rather than eliminating them.** Concretely: if round *N*'s crop audit shows the same total defect count as round *N−1* (different location or class counts as the same), do not start round *N+1* — change route instead. The rig survived four rounds only because each round genuinely removed its target class; the constant remainder is what should have halted it after T160's honest residue note.
- **Scope the motion envelope before authoring keys.** v2's safe bounds (§6 of `measured-cut-rig-attack.md`) were correct and v3 broke them deliberately for the read. On any future rig, envelope expansion is a new acceptance audit, not a keys edit.
- **Cut-out is for small motion.** The kept Wan i2v idles already cover living body motion. A still-derived rig can only ever compete at the bottom of that range — treat `±10°`/collar-budget motion as the ceiling and prototype at the extremes first.

## 4. What is reusable (and stays maintained)

- **The FX compositing testbed** (the owner-sanctioned role): `fx/{fx_smear_01..03,fx_impact_flash}.png`, the `fx_overlays`/`hide_parts` per-frame semantics, and the T171 compositing contract (overlays composite exactly on their frames, compose with hidden parts, leave the loop seam untouched; 17 tests in `test_rig_preview.py`).
- **`rig_preview.py` itself**: `--check-rest` and `--loop-check` remain the acceptance gates for any future cut-out; `--check-artefacts` stays a near-rest cut-out debugging tool (documented: it flags intentional fx pixels and ordinary sweep pixels); **new `--fx-only` (T181)** renders background plate + fx overlays with no part posing — the still-plate timing preview for the T175 fx-over-idle route, reusing any `rp-rig-keys@1` timing as-is.
- **The keys/easing discipline and v4's clean-range method.** The motion quality was never the problem — v4's strike reads well; the cut-out is the bottleneck. Keyframe tables, easing vocabulary, and sweep-budget derivation from `parts.json` collars all transfer to any future rig or to video-gen guide authoring.
- **The paint techniques**: structure-preserving row-extension plate fill (T160), feather-clipped-to-domain collars, dagger polygon/silhouette annex handling, and the two-layer visible/hidden Krita workflow — all documented in `rig_cutout.py` and the T141/T148/T160 changelog entries.
- **The parts cut-out at/near rest** is pixel-exact and stays valid as a still-pose base for FX compositing and reference.

## 5. The route that replaces it

Attack beats without body motion: decode the owner-kept idle `.ogv`, composite the same `fx/` smear + impact stack over the frames (`fx_over_idle.py`, T175), preview in `clip_player` with a key-triggered FX overlay (`Space`, T179). Body motion stays on the Wan i2v kept-idle route. The rig's remaining job is exactly what `--fx-only` renders: a plate, a timing table, and the smears/flash.
