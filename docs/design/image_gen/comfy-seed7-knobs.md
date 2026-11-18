# Character 3 seed 7 knob study

**Date:** 2026-11-18
**Task:** sprint 4 T20. CLI flags only. The workflow was not edited. `face_ref` was not repeated.

The sweep used the committed sheet at `6f30a363` (before T17, `e97f7fdf`, which changes the `smile` and `eyes_closed` expression tags). A copy of that file was passed to `character_sheet.py` so the in-progress working tree was not what rendered. Every run was `--seed 7 --retries 0`. Renders are in `temp/renders/character_sheet/t20/<name>/`. Faces were judged on the ship image (1296×1728) inside the box `(360, 80, 680, 420)`.

Effective settings on that sheet:

- `smile`: shared tags `smile, closed_mouth`, `free_face` off, `face_denoise` 0.35.
- `eyes_closed`: shared tags `closed_mouth, smile, closed_eyes`, `eyes` cleared, `free_face` on, `face_denoise` 0.45, `free_face_shrink` 0.1875.
- Shared defaults otherwise: `denoise` 0.35, `free_face_shrink` 0.125, `face_pass_grow` 10, `face_box_grow` 0, `face_top_trim` 0, `ink_strength` 1.0, `refine_denoise` 0.3, `color_init_scale` 1.0.

## What seed 7 does with no knob

Two renders of that unchanged graph were not the same file.

| draw | eyes_closed | smile |
| --- | --- | --- |
| `t20/base/` | Narrow tip in the mouth, eyes shut. Not a flat paddle. | Thin tip, closed smile, dark lines at both mouth corners. |
| `t20/base_rerun/` | Narrow tip, a little wider, eyes shut. Still not a flat paddle. | Brown smudge where the tip meets the mouth, corner lines worse. |

`free_face` is off for `smile`, so `free_face_shrink` and `face_box_grow` do not enter the graph. Those smile files matched one or the other of the two baseline files (`face_box_grow=16` compiled to the same graph and, on a second run, matched `t20/base/` byte for byte). The corner lines and the brown smudge are two outcomes of the current smile graph, not two knobs.

The flat paddle in `temp/renders/character_sheet/fref/off/character-3_eyes_closed_seed7.png` did not show up on either draw of this sheet.

## One knob at a time

Verdicts are against the lock: the tip stays a thin rod in the mouth, `eyes_closed` stays shut, `smile` stays a smile without corner lines or a brown smudge. A render that only matches a failing baseline is not a fix.

| knob | value | eyes_closed | smile | renders |
| --- | --- | --- | --- | --- |
| (none) | sheet | narrow tip, eyes shut | corner lines, or a brown smudge on the second draw | `t20/base/`, `t20/base_rerun/` |
| `free_face_shrink` | 0.0625 | flat paddle with holes | same graph as the smile baseline | `t20/free_face_shrink_0.0625/` |
| `free_face_shrink` | 0.5 | eyes open, rectangular tip | same graph as the smile baseline | `t20/free_face_shrink_0.5/` |
| `face_denoise` | 0.2 | soft blurred mouth, tip not seated | mouth opens back to the lock, tongue out | `t20/face_denoise_0.2/` |
| `face_denoise` | 0.55 | sharp triangular blade | T-shaped tip | `t20/face_denoise_0.55/` |
| `face_pass_grow` | 0 | narrow tip, eyes shut | corner lines remain | `t20/face_pass_grow_0/` |
| `face_pass_grow` | 24 | spoon-shaped tip | corner lines remain | `t20/face_pass_grow_24/` |
| `face_box_grow` | -12 | narrow tip, eyes shut | same graph as the smile baseline | `t20/face_box_grow_-12/` |
| `face_box_grow` | 16 | tip sits outside the mouth | same graph as the smile baseline | `t20/face_box_grow_16/`, `t20/face_box_grow_16_rerun/` |
| `face_top_trim` | 48 | narrow tip, eyes shut | corner lines remain | `t20/face_top_trim_48/` |
| `face_top_trim` | 96 | small rectangular paddle | corner lines remain | `t20/face_top_trim_96/` |
| `ink_strength` | 0 | narrow tip, eyes shut | flat paddle | `t20/ink_strength_0/` |
| `ink_strength` | 0.5 | tip misses the mouth | brown fuzzy mouth | `t20/ink_strength_0.5/` |
| `refine_denoise` | 0.15 | narrow tip, eyes shut | mouth opens, tongue out | `t20/refine_denoise_0.15/` |
| `refine_denoise` | 0.5 | flat paddle | short tip, corner lines remain | `t20/refine_denoise_0.5/` |
| `color_init_scale` | 0.5 | wide flat paddle | mouth opens, tongue out | `t20/color_init_scale_0.5/` |
| `color_init_scale` | 0.0625 | smeared face, wide paddle (smear warning at `--retries 0`) | smeared face, forked tip, heart pasties break | `t20/color_init_scale_0.0625/` |
| `denoise` | 0.2 | capped tip outside the mouth | thin tip, corner lines remain | `t20/denoise_0.2/` |
| `denoise` | 0.5 | narrow tip, eyes shut | corner lines and a brown smudge | `t20/denoise_0.5/` |

## The two least-bad together

`face_denoise=0.2` and `refine_denoise=0.15` were the only smile renders where the corner crease was not the main event, because the mouth had opened back toward the lock. Together (`t20/combo_fd0.2_rd0.15/`):

- `eyes_closed`: blurred face, tongue out, tip not in the mouth.
- `smile`: brown smudge around the tip, tongue out, not a closed smile.

That pair is worse than the sheet.

## Recommendation

No listed knob, and not that pair, is better on both expressions. Leave `face_denoise`, `free_face_shrink`, `face_pass_grow`, `face_box_grow`, `face_top_trim`, `ink_strength`, `refine_denoise`, `color_init_scale`, and `denoise` where the sheet already has them.

Seeds 23 and 101 were not run. Nothing cleared seed 7 on both expressions, so there was no candidate to carry forward.

One later check, not part of the sweep: the sheet after T17 (`e97f7fdf`, expression tags `smile, parted_lips` and `closed_eyes, smile, parted_lips`) rendered once at seed 7 into `t20/after_t17/`. That single pair has a thin tip, shut eyes, and a parted smile without the corner crease. It is one draw, on Gemini's tags, and it is not a knob result.
