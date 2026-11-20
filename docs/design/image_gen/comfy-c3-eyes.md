# Character 3 eyes closed

**Date:** 2026-11-20
**Task:** sprint 9 T48. On the peach lock, `eyes_closed` should shut the eyes on seeds 7, 23 and 101 and keep the riding-crop tip between the lips. One change at a time, on the `eyes_closed` entry only. Smile is not in this pass. `--retries 0`. Judge by eye.

**Result: no setting works.** `character-3.json` is unchanged. Seed 23 already closes with the crop in the mouth. Seed 7 keeps open purple eyes on every pass that still holds the crop. Seed 101 closes only when the face pass is given a short prompt, and seed 7 stays open on that same prompt.

## Baseline

T47's peach-lock renders, current sheet (`closed_eyes, smile, parted_lips`, eyes slot empty, `free_face` off, `free_face_shrink` 0.1875, `face_denoise` 0.45): `temp/renders/character_sheet/gemini/t47_c3_base/character-3_eyes_closed_seed{7,23,101}.png`.

| seed | eyes | crop tip |
| --- | --- | --- |
| 7 | Open, purple | At the right corner of the mouth |
| 23 | Closed | Between the lips |
| 101 | Open, red | At the corner, outside the lips |

`face_box_grow` and `free_face_shrink` do nothing while `free_face` is off. The shrink stays at the sheet's 0.1875 on every pass that turns the stage on.

## One change

| change | 7 | 23 | 101 |
| --- | --- | --- | --- |
| `free_face` on | Open; crop at the corner | Closed; crop in the mouth | Open; crop outside the lips |
| `face_denoise` 0.50 | Open; crop below the lip | Closed; crop in the mouth | Open; crop at the corner |
| `face_denoise` 0.55 | Open; crop below the chin | Closed; crop leaves the mouth | Open; crop below the chin |
| expression `closed_eyes, eyelashes, smile, parted_lips` | Open; crop at the corner | Closed; crop in the mouth | Open; crop between the lips |
| `face_positive` only: `closed_eyes, eyes_closed, eyelashes, smile, parted_lips` | Open; crop at the corner | Closed; crop in the mouth | Closed; crop between the lips |

The short `face_positive` is the only single change that closes seed 101, and it leaves seed 7 open. `face_denoise` 0.55 is already enough to walk the crop off the mouth, which matches the earlier `face_denoise` 0.6 pass on the old lock (crop stick cut, seeds 7 and 101 still open).

## Two changes, after the singles

| change | 7 | 23 | 101 |
| --- | --- | --- | --- |
| `free_face` on and the short `face_positive` | Open; crop at the corner | Closed; crop in the mouth | Closed; crop between the lips |
| short `face_positive` and `face_denoise` 0.50 | Open; crop below the chin | Closed; crop in the mouth | Closed; crop below the lip |
| `free_face` on and `face_box_grow` -32 | Open; crop at the corner | Closed; crop in the mouth | Open; crop outside the lips |

None of these close seed 7 and keep the tip between the lips on all three seeds. Nothing was written into the sheet.

Crops: `temp/renders/character_sheet/t48/preview/{base,ff,fd050,fd055,lashes,facepos,ffpos,pos050,grow}_s{7,23,101}_face.jpg`.
