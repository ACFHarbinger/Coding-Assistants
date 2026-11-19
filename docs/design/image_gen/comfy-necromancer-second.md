# Necromancer second face

**Date:** 2026-11-19
**Task:** sprint 6 T33. The right-hand woman's face (ship crop `x 1250-1650, y 420-640`) should stay the lock's pale scream. The necromancer's own detail should stay. Seeds `2026111142`, 7 and 23. One change at a time. Judge by eye.

**Result: no setting of the listed knobs works.** `necromancer.json` is unchanged. The committed `lock_paste` box already holds that crop.

## What the committed sheet does

`settings.lock_box` is `[1200, 400, 1920, 1080]` and `stages.lock_paste` is on. That paste runs after sample and refine, so `denoise`, `refine_denoise` and `color_init_scale` cannot move pixels inside the box. `face_keep_box` is `[550, 40, 950, 300]`, the necromancer only. ControlNet strength is the literal `0.9` in `character_lock.v1.json`. It is not a sheet key.

Smile renders already on disk, with the paste on:

| seed | second face | necromancer |
| --- | --- | --- |
| `2026111142` | Pale, mouth open, glowing eyes. Matches the lock. | Crown, purple eyes, gold trim, smile. |
| 7 | Same scream. | Same detail, smile. |
| 23 | Same scream. | Same detail, smile. |

Crops: `temp/renders/character_sheet/t33/preview/t30_smile_s{1142,7,23}_{second,necro}.jpg` from `temp/renders/character_sheet/t30/necromancer/` and `temp/renders/regress/2026-11-19-t30/necromancer/expressions/`. Mean absolute difference of the second-face crop against the lock scaled to 1920×1080 is about 3.5 on each seed.

## Knobs, with the paste turned off

`--stage lock_paste=false`, `--expression smile`, `--retries 0`, seed `2026111142`. The second face becomes a calm dark-eyed woman. The necromancer still has the crown, the gold and a smile.

| change | second face | necromancer |
| --- | --- | --- |
| paste off, defaults (`denoise` 0.35, `refine_denoise` 0.3, `color_init_scale` 1.0) | Calm smile, dark eyes. | Detail holds, smile holds. |
| `denoise` 0.25 | Calm, mouth closed. | Detail holds. |
| `denoise` 0.15 | Calm, mouth closed. | Detail holds; the smile is weaker. |
| `refine_denoise` 0.15 | Smile, dark eyes. | Detail holds. |

Crops: `temp/renders/character_sheet/t33/preview/{pasteoff,dn025,dn015,rf015}_s1142_{second,necro}.jpg`.

`color_init_scale` is already 1.0, the sharp end of that knob. `face_keep_box` already excludes her face; widening it would send the expression pass onto her. ControlNet strength is not exposed. None of the exposed knobs put the scream back, so they were not run on seeds 7 and 23 and none were written into the sheet.
