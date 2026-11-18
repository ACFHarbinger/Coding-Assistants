# Character 2 left hand on the thigh

**Date:** 2026-11-18
**Task:** sprint 5 T27. One change at a time, on seeds 7, 23 and 101, `--retries 0`. The workflow, the presets and the other sheets were not edited. A change was kept only if the bare left hand read as resting on the left thigh on all three seeds, with the candle hand, the breast clamp and the red glove still in place.

**Result: no setting works.** `character-2.json` and `c2_thigh` in `pose_maps.py` are unchanged.

The pose entry under test is `left_hand_on_thigh`: area `[572, 295, 684, 658]`, skeleton `c2_thigh` with elbow `(638, 462)` and wrist `(612, 612)`, `repose_positive` already naming `hand_on_own_thigh, bare_hands` and omitting `red_gloves` and `holding_candle`. `repose_denoise` and `pose_strength` are the workflow defaults 0.9 and 0.8. The mask is that box after the sheet fit (scale 1.3, offset -139, -135). It covers the left arm and stops at the hip. The left thigh continues past the box toward the knee.

Seed `2026111142` (already on disk, `temp/renders/character_sheet/c2rep/character-2_left_hand_on_thigh_seed2026111142.png`) still shows a bare hand with dark nails on the upper thigh. These three seeds do not.

Renders and hip crops are under `temp/renders/character_sheet/t27/`. Crops are the ship image (1296×1728) box `(700, 480, 1290, 1450)`, saved as `t27/preview/<trial>_seed<n>_hip.jpg`.

## Baseline

| seed | hand |
| --- | --- |
| 7 | No hand. The left arm ends in the red jacket. |
| 23 | A hand at the hip crease, fingers against the waist, not on the thigh. |
| 101 | A hand at the same hip crease, fingers on the waistband. |

The breast clamp stays on the left breast. The candle stays in the red right glove. Full frames: `t27/base/character-2_left_hand_on_thigh_seed{7,23,101}.png`. Crops: `t27/preview/base_seed{7,23,101}_hip.jpg`.

## Trials

Each row is one change from the baseline, judged on the hip crop. "Better" means the hand reads as resting on the thigh.

| change | seed 7 | seed 23 | seed 101 |
| --- | --- | --- | --- |
| `more_areas` `[[620, 500, 800, 780]]` | Hand flat on the thigh. Better. | Hand gone. Worse. | Still at the hip. |
| wrist `(660, 648)`, still inside the original box | Hand gone. | Hand gone. | Hand gone. |
| `pose_strength` 1.0 | No hand. | Hand more hidden in the jacket. Worse. | Still at the hip. |
| `repose_denoise` 1.0 | No hand. | Hand gone. Worse. | Still at the hip. |
| `pose_strength` 0.45 | No hand. | Hand gone. Worse. | Hand gone. Worse. |
| elbow `(590, 540)`, wrist unchanged | No hand. | Hand gone. Worse. | Hand gone. Worse. |
| area grown to `[572, 295, 740, 760]` | No hand. | Hand gone. Worse. | Bare hand, spread fingers, dark nails, on the thigh. Better. |
| `repose_positive` plus `spread_fingers` | No hand. | Still at the hip. | Fingers at the hip edge, not on the thigh. |
| grown area and `spread_fingers` together | No hand. | Hand gone. Worse. | (not a keep; 7 and 23 already fail) |
| wrist `(690, 700)` inside the grown area | A few fingertips at the right edge. | Hand gone. Worse. | Hand gone. Worse. |

Nothing was better on all three seeds. The sheet and `c2_thigh` stay at the baseline. The clamp stayed on every crop that still showed the left breast. The candle hand was outside the pose mask.
