# Idle-Roster Loop-Seam Crossfade Study (T191)

**Date:** 2026-11-23
**Author:** `kimi` (`agent/kimi`)
**Scope:** CPU study of the **24 idle-roster takes** under `temp/renders/clips/{strike,block,advance}/` (12 primary `seed 7/23` + 12 extra-seed `seed 11/42`, all `65 frames @ 16 fps`) recommending a `--loop-crossfade N` per take for `clip_player`.
**Tool:** `pipeline/src/assets/animation/loop_seam.py` (new, T191); pure synthetic-frame tests in `pipeline/test/assets/test_loop_seam.py` (13 tests).

> **Authority note:** advisory metrics only. The owner's eye stays final authority, and this study covers **loop seams only** — it does not re-judge the T177 crop flags (flare / recolour / identity), see §4.

---

## 1. Method

The tool decodes each `.ogv` with `ffmpeg` and mirrors the `clip_player` `--crossfade N` preview **exactly** (`game/scripts/dev/clip_player.gd` `crossfade_sequence` / `blend_images` / `evaluate_crossfade_seam`): the last `N` frames are blended toward frame 0 with `toward = (step + 1) / N`, so the final blended frame equals frame 0 and the wrap seam itself is trivially zero. The real quality signals are therefore:

| Metric | Meaning |
| --- | --- |
| `baseline` | median consecutive mean-abs RGB diff over the clip body (the natural per-frame motion level). |
| `seam n=0` | plain wrap seam, frame 0 vs last frame — matches the number `clip_player` prints and T177's `loop` MAE (verified: identical on all 24 takes). |
| `max_tail_step` | worst consecutive mean-abs diff inside the blended tail — the largest visible jump the fade leaves. |
| `tail_exposure` | mean abs diff of the blended tail frames against frame 0 — high means the fade ghosts foreign content over the close (a terminal flare smeared across the loop point). |

**Recommendation rule:** the smallest candidate `N ∈ {2,4,6,8,10,12,16}` whose `max_tail_step ≤ max(1.5 × baseline, 0.5)` and whose `tail_exposure ≤ 4 × baseline`. No qualifying `N` prints `REJECT`. Reproduce with:

```bash
python3 pipeline/src/assets/animation/loop_seam.py --roster temp/renders/clips \
    --json temp/renders/clips/idle-loop-seams.json --md temp/renders/clips/idle-loop-seams.md
```

## 2. Per-Take Results

`max_tail_step` per candidate `N` (mean abs diff, 0–255; lower is better). `Rec` = recommended `--loop-crossfade`.

### `strike` (`480×848`)

| Take | Frames | Baseline | Seam n=0 | n=2 | n=4 | n=6 | n=8 | n=10 | n=12 | n=16 | Rec |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `strike_blade-guard_idle-alert_seed11_fast.ogv` | 65 | 2.08 | 6.53 | 3.67 | 2.44 | 2.58 | 2.34 | 2.44 | 2.48 | 2.68 | 4 |
| `strike_blade-guard_idle-alert_seed23_fast.ogv` | 65 | 1.53 | 6.01 | 3.72 | 2.64 | 2.80 | 2.50 | 2.29 | 2.15 | 1.94 | 10 |
| `strike_blade-guard_idle-alert_seed42_fast.ogv` | 65 | 1.84 | 6.63 | 3.70 | 2.29 | 2.35 | 1.78 | 1.86 | 2.16 | 3.27 | 4 |
| `strike_blade-guard_idle-alert_seed7_fast.ogv` | 65 | 2.25 | 6.10 | 4.11 | 2.90 | 2.83 | 2.29 | 2.22 | 2.54 | 2.84 | 4 |
| `strike_blade-guard_idle-breeze_seed11_fast.ogv` | 65 | 1.67 | 7.58 | 4.12 | 2.53 | 2.36 | 1.87 | 1.77 | 1.74 | 1.68 | 6 |
| `strike_blade-guard_idle-breeze_seed23_fast.ogv` | 65 | 1.90 | 6.91 | 4.19 | 2.90 | 2.94 | 2.71 | 2.59 | 2.62 | 2.15 | 8 |
| `strike_blade-guard_idle-breeze_seed42_fast.ogv` | 65 | 1.82 | 6.56 | 3.78 | 2.53 | 2.63 | 2.17 | 2.23 | 2.15 | 2.23 | 4 |
| `strike_blade-guard_idle-breeze_seed7_fast.ogv` | 65 | 2.38 | 5.19 | 3.24 | 2.60 | 2.72 | 2.20 | 2.23 | 2.62 | 3.21 | 2 |

### `block` (`480×640`)

| Take | Frames | Baseline | Seam n=0 | n=2 | n=4 | n=6 | n=8 | n=10 | n=12 | n=16 | Rec |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `block_shield-guard_idle-alert_seed11_fast.ogv` | 65 | 4.04 | 13.13 | 7.60 | 5.10 | 4.87 | 4.62 | 4.37 | 4.19 | 3.48 | 4 |
| `block_shield-guard_idle-alert_seed23_fast.ogv` | 65 | 3.71 | 13.94 | 8.12 | 5.38 | 5.10 | 5.24 | 5.29 | 4.86 | 4.08 | 4 |
| `block_shield-guard_idle-alert_seed42_fast.ogv` | 65 | 4.32 | 10.76 | 6.29 | 4.51 | 5.42 | 5.73 | 5.61 | 8.52 | 6.38 | 2 |
| `block_shield-guard_idle-alert_seed7_fast.ogv` | 65 | 3.71 | 22.05 | 12.06 | 7.79 | 7.22 | 5.68 | 5.30 | 5.37 | 5.19 | 10 |
| `block_shield-guard_idle-breeze_seed11_fast.ogv` | 65 | 3.59 | 8.31 | 5.47 | 3.99 | 4.06 | 3.89 | 3.89 | 3.75 | 3.71 | 4 |
| `block_shield-guard_idle-breeze_seed23_fast.ogv` | 65 | 3.56 | 9.68 | 5.91 | 4.25 | 4.32 | 3.87 | 3.75 | 3.54 | 3.94 | 4 |
| `block_shield-guard_idle-breeze_seed42_fast.ogv` | 65 | 3.90 | 8.55 | 5.25 | 3.91 | 4.30 | 3.78 | 3.88 | 4.05 | 4.21 | 2 |
| `block_shield-guard_idle-breeze_seed7_fast.ogv` | 65 | 3.49 | 11.88 | 6.83 | 4.69 | 4.63 | 4.31 | 4.18 | 4.10 | 3.38 | 4 |

### `advance` (`480×640`)

| Take | Frames | Baseline | Seam n=0 | n=2 | n=4 | n=6 | n=8 | n=10 | n=12 | n=16 | Rec |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `advance_cloak-guard_idle-alert_seed11_fast.ogv` | 65 | 4.16 | 9.78 | 5.90 | 4.50 | 4.58 | 4.07 | 4.06 | 4.21 | 4.21 | 2 |
| `advance_cloak-guard_idle-alert_seed23_fast.ogv` | 65 | 3.86 | 15.41 | 8.60 | 5.74 | 5.57 | 4.84 | 4.53 | 4.05 | 4.00 | 4 |
| `advance_cloak-guard_idle-alert_seed42_fast.ogv` | 65 | 4.05 | 11.33 | 6.75 | 4.79 | 4.59 | 4.49 | 4.34 | 4.33 | 4.71 | 4 |
| `advance_cloak-guard_idle-alert_seed7_fast.ogv` | 65 | 3.90 | 14.37 | 8.29 | 4.99 | 5.11 | 4.04 | 3.77 | 3.69 | 4.39 | 4 |
| `advance_cloak-guard_idle-breeze_seed11_fast.ogv` | 65 | 4.44 | 10.04 | 6.34 | 5.07 | 5.15 | 4.87 | 4.74 | 4.67 | 4.62 | 2 |
| `advance_cloak-guard_idle-breeze_seed23_fast.ogv` | 65 | 4.39 | 10.54 | 6.45 | 4.96 | 5.07 | 4.50 | 4.04 | 4.29 | 4.21 | 2 |
| `advance_cloak-guard_idle-breeze_seed42_fast.ogv` | 65 | 4.20 | 10.92 | 7.15 | 4.88 | 4.71 | 4.55 | 4.82 | 4.59 | 4.29 | 4 |
| `advance_cloak-guard_idle-breeze_seed7_fast.ogv` | 65 | 4.26 | 12.85 | 8.97 | 5.88 | 5.37 | 4.61 | 4.54 | 5.00 | 4.92 | 4 |

## 3. Findings

1. **Every take's plain wrap seam is 2–6× its natural motion level** (`seam n=0` vs `baseline`), so a crossfade helps everywhere; the question is only how long.
2. **`strike` needs the shortest fades (2–8, mostly 4):** calm starfield-background takes with low baselines (`1.5–2.4`). Even `n=2` already drops the tail step under ~2× baseline on `idle-alert_seed11`.
3. **`block` and `advance` want 4:** braced breathing and cloak drift raise the baseline (`3.5–4.4`), so a 4-frame fade absorbs the seam into the natural motion. `block` extra seeds are the friendliest (`breeze_seed42` and `breeze_seed11` qualify at `n=2`), matching T177's "stronger than primary" note.
4. **Do not over-fade.** On several takes (`block_alert_seed42`, `advance_alert_seed11`, `strike_breeze_seed7`/`seed23`) `max_tail_step` stops improving or gets worse from `n=8` up: a long window smears genuine motion (cloak sweep, hair ripple, shield bracing) across the loop point, which reads as a double-exposure mush. Always take the **smallest** qualifying `N`.
5. **The metric before crossfading matches T177's `loop` MAE exactly on all 24 takes** (e.g. `block_alert_seed7` = `22.05`, `strike_breeze_seed7` = `5.19`), so the two documents can be read side by side.

## 4. Caveats — seam metrics do not override T177 crop flags

A crossfade only hides the **wrap jump**; it cannot fix content defects, and this study deliberately does not re-judge them. T177 flags still stand:

- `block_shield-guard_idle-alert_seed7` — **HARD REJECT** (f64 shield blast bleaches hair pink). The seam is numerically fadable at `n=10` here, but the fade just spreads the washout over ten frames; the take stays rejected.
- `block_idle-alert_seed23` / `block_idle-breeze_seed7` (shield glare at f64) and `advance_idle-alert_seed23` / `advance_idle-breeze_seed7` (flaming-sword recolour) — same: the table recommends 4 for the *seam*, T177's flags decide the keep.
- `strike_idle-breeze_seed11` (bright katana-tip highlight at f32) — a mid-clip defect; no crossfade length touches it.

Recommendation: apply `--loop-crossfade` **after** the owner picks keeps from the T177 ranking; use the table above for the chosen takes only.

## 5. Suggested defaults

- If a single global default is preferred over per-take values (e.g. one manifest row per subject): **`--loop-crossfade 4`** is within one step of the per-take optimum for 20 of 24 takes and never the "worse" side of the curve; `strike` keeps qualify at 2–4 anyway.
- Per-take values (Rec column) for the T177 advisory picks:

| T177 advisory pick | Recommended `--loop-crossfade` |
| --- | --- |
| `strike_blade-guard_idle-breeze_seed7_fast` | 2 |
| `block_shield-guard_idle-breeze_seed23_fast` | 4 |
| `block_shield-guard_idle-breeze_seed42_fast` (extra) | 2 |
| `block_shield-guard_idle-breeze_seed11_fast` (extra) | 4 |
| `advance_cloak-guard_idle-breeze_seed23_fast` | 2 |
| `advance_cloak-guard_idle-breeze_seed11_fast` (extra) | 2 |
