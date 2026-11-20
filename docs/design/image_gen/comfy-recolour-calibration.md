# Recolour-check calibration (`colour_patches`)

**Date:** 2026-11-17  
**Task:** sprint 2 T9 (measurement only; `character_sheet.py` and presets unchanged).  
**Detector under test:** `colour_patches` — CIELAB Δ on a coarse grid, fail when a solid **2×2** block of cells each exceed threshold `t` (pose repaint area ignored via `area_fractions`).

## Corpus

75 renders across 7 sheets: every expression from `--expression all` (plus a neutral where available) and every pose that sheet can run (preset standing poses for sheets with a skeleton; per-sheet seated/lying poses for Characters 2 and 3). Pose areas used the same ignore box as `--report`.

| sheet | n | sources |
| --- | ---: | --- |
| character-1 | 11 | `gemini/character-1-expressions`, `gemini/character-1-poses` |
| character-2 | 8 | `gemini/character-2-expressions`, `gemini/character-2-poses-v2` |
| character-3 | 8 | `gemini/character-3-expressions`, `gemini/character-3-poses-v2` |
| boss-1 | 12 | `boss-1/` expressions + `t9-calibrate/boss-1/` poses |
| boss-2 | 12 | `boss-2/` expressions + `t9-calibrate/boss-2/` poses |
| boss-3 | 12 | `boss-3/` expressions + `t9-calibrate/boss-3/` poses |
| elite-2 | 12 | `elite-2/` expressions + `t9-calibrate/elite-2/` poses |

Contact sheets used:  
`temp/renders/character_sheet/{boss-1,boss-2,boss-3,elite-2}/_contact.png`,  
`temp/renders/character_sheet/gemini/{character-1,character-2,character-3}-expressions/_contact.png`,  
`temp/renders/character_sheet/gemini/character-1-poses/_contact.png`,  
`temp/renders/character_sheet/gemini/{character-2,character-3}-poses-v2/_contact.png`,  
`temp/renders/character_sheet/t9-calibrate/{boss-1,boss-2,boss-3,elite-2}/_contact.png`.

## Fire counts (default grid 27×36)

Number of renders that fire at least one solid 2×2 block at threshold `t`:

| sheet | n | t=8 | t=10 | t=12 | t=15 | t=20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| boss-1 | 12 | 5 | 0 | 0 | 0 | 0 |
| boss-2 | 12 | 3 | 0 | 0 | 0 | 0 |
| boss-3 | 12 | 0 | 0 | 0 | 0 | 0 |
| character-1 | 11 | 0 | 0 | 0 | 0 | 0 |
| character-2 | 8 | 8 | 8 | 3 | 0 | 0 |
| character-3 | 8 | 5 | 2 | 1 | 0 | 0 |
| elite-2 | 12 | 12 | 12 | 10 | 10 | 9 |
| **TOTAL** | **75** | **33** | **22** | **14** | **10** | **9** |

Raw CSV: `temp/renders/character_sheet/t9-calibrate/fires_summary.csv` (gitignored drafts).

## Sampled fires — TRUE / FALSE

Grid cells are `(column, row)` on 27×36. Rough bands: row &lt; 0.22·H ≈ face/top; mid ≈ props; row ≥ 0.78·H ≈ boots.

| sample | t | cells (sample) | band | label |
| --- | ---: | --- | --- | --- |
| elite-2 teasing / hip / etc. | 15–20 | `(18–19, 20–21)` | mid/hips (held flask) | **TRUE** — flask orange→red |
| elite-2 teasing | 12 | same | mid/hips | **TRUE** flask |
| character-2 smile | 12 | `(22–23, 1–2)` | face/hair/top (bed corner) | **FALSE** — red sheet / top-edge jitter |
| character-2 smile | 10 | top `(21–24, 0–3)` + mid `(20–21, 16–17)` | top + mid | **FALSE** top; mid is wax/clothing drift (weak TRUE at best) |
| character-2 left_hand_on_thigh | 12 | `(21–23, 0–2)` | face/hair/top | **FALSE** |
| character-3 flustered | 12 | `(9–10, 3–4)` | face/hair/top | **FALSE** — expression / crop-tip face pass |
| character-3 smile | 8–10 | `(9–10, 4–5)` | face/hair/top | **FALSE** face |
| boss-1 eyes_closed | 8 | `(14–15, 1–2)` | face/hair/top | **FALSE** face |
| boss-1 hand_on_hip | 8 | `(13–14, 8–10)` | chest/upper | **FALSE** — glow/tattoo jitter, not a named prop fail |
| boss-2 defeated | 8 | `(13–14, 9–10)`, `(14–15, 18–19)` | chest + mid | **FALSE** — not the boots (boots never form a 2×2) |

### Known misses (never a solid 2×2 on 27×36)

| target | evidence | max single-cell Δ (ignore pose area) |
| --- | --- | --- |
| boss-2 red→brown boots (`hand_on_hip`) | neighbours around `(11,32)` Δ≈15.3 never all four &gt; t together | boot-row max **15.25**; **0** solid 2×2 for t∈{8…15} |
| character-3 green→purple potion / navel | `(17,15)` Δ≈15.3 alone on smile; face cells fire first when t drops | potion does not form a 2×2 before face FALSEs |

### Approximate TRUE/FALSE among corpus fires (default grid)

Using the sample labels above (elite-2 mid/hips flask = TRUE; character-2/3/boss face-or-top and non-boot chest = FALSE):

| t | fires | TRUE (elite-2 flask pattern) | FALSE / other | notes |
| ---: | ---: | ---: | ---: | --- |
| 20 | 9 | 9 | 0 | all elite-2 |
| 15 | 10 | 10 | 0 | current default; catches flask only |
| 12 | 14 | 10 | 4 | + character-2 top-edge, character-3 face |
| 10 | 22 | 12 | 10 | character-2 all 8 fire; character-3 face |
| 8 | 33 | 12 | 21 | bosses start firing on face/chest |

## Alternate grids (advisory probe only)

Same hand-picked cases; `Y` = fired:

| case | (27,36) t8–20 | (36,48) | (18,24) |
| --- | --- | --- | --- |
| elite-2 flask | Y Y Y Y Y | Y Y Y Y Y | Y . . . . |
| boss-2 boots | . . . . . | Y . . . . | . . . . . |
| c3 smile (face FALSE, not potion) | Y Y . . . | Y Y Y . . | . . . . . |
| c2 smile (FALSE top) | Y Y Y . . | Y Y Y . . | Y Y . . . |
| c3 flustered (FALSE face) | Y Y Y . . | Y Y Y Y . | . . . . . |

Finer **(36,48)** can catch boots at **t=8** only, and still lights character-3 face at **t=15**. Coarser **(18,24)** drops the flask above t=8. No grid×threshold pair in this probe catches boots **and** potion **without** face/top FALSEs.

## Recommendation

**Keep `threshold=15` and `grid=(27, 36)` with the solid 2×2 rule.**

- On this corpus it is the lowest threshold that stays **precision-clean** (only elite-2’s strong flask recolour).
- **None of 8 / 10 / 12 / 15 / 20** on the current 27×36 + 2×2 rule separates the other named TRUEs (boss-2 boots, character-3 potion) from FALSE face/expression/top-edge fires. Lowering toward 10–12 matches the sprint brief: Character 2 and 3 start failing for the wrong reasons.
- Boots fail the **geometry** of the check (isolated high-Δ cells, no solid 2×2), not merely the threshold. Potion is the same shape of miss.

**If Claude wants more recall later** (not applied here): a second, legs-only pass on a finer grid (e.g. 36×48 at t≈8–10), or a sparse rule (single cell above a higher bar, e.g. Δ≥20), would be a code change — not a retune of the global 15.

## Pose `--report` note (for the bus)

elite-2 preset poses at default t=15: `hand_on_cap` / `hand_on_hip` / `open_palm` / `salute` **RECOLOURED** (flask); `left_hand_on_hip` ok. Reports under `temp/renders/character_sheet/t9-calibrate/*_pose_report.txt`.
