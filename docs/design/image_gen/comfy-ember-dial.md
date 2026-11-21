# Ember Retort Still chest dial

**Date:** 2026-11-20
**Task:** sprint 10 T54. On `ember-retort-still`, seed `2026111142` paints the circular chest dial cold white-grey. Seeds 7 and 23 already keep a warm face and must stay intact. One sheet setting at a time, `--expression none`, `--retries 0`. Judge the dial by eye. Tags were already tried in T47 and are not in this pass.

**Result: no setting works.** `ember-retort-still.json` is unchanged.

## Baseline

T47's committed tag set (`t47_ember_candA`): seeds 7 and 23 pass, seed `2026111142` is `RECOLOURED, DESATURATED` and the dial face is cold white. The lock face is warm cream. Renders: `temp/renders/character_sheet/gemini/t47_ember_candA/ember-retort-still_seed{2026111142,7,23}.png`.

The lightest eighth of the dial box `(250, 410, 360, 530)` on an 864×1152 resize is a check on that read, not the verdict. Lock R−B is about 88. The baseline bad seed is about 24. Seeds 7 and 23 are about 85 and 68.

`controlnet` strength and `end_percent` are not sheet keys. Both the `controlnet` stage and the `refine` stage call `ControlNetApply` with strength `0.9` written in the workflow, and that node has no end percent. `pose_strength` is the repose ControlNet, and repose stays off (`skip_poses: ["*"]`). The sheet-level stand-in for the asked strength knob is `--stage controlnet=false`. Refine still runs its own Canny after that, so refine was turned off as its own change.

## One change

| change | seed 2026111142 | seed 7 | seed 23 |
| --- | --- | --- | --- |
| `controlnet` off | Dial stays cold white. Amber jar goes red and the pincers lose the claw. | Dial stays warm. Amber jar goes red and the pincers become a glass bulb. | Dial stays warm. Jars and pincers hold. |
| `refine` off | Dial stays cold white. Jars, seal and pincers hold. | Dial stays warm. Figure holds. | Dial stays warm. Figure holds. |
| `denoise` 0.2 | Dial stays cold white. Figure holds. | Dial stays warm. Figure holds. | Dial stays warm. Figure holds. |
| `denoise` 0.5 | Dial goes colder. | Dial stays warm. Checker marks the render recoloured. | Dial face goes pale. |
| `color_init` off | Dial face goes dark and muddy. | Same, all three seeds. | Same. |
| `color_match` off | Dial stays grey-white. | Dial stays warm. | Dial stays warm. |
| `color_init_scale` 0.0625 | Whole figure smears. Dial stays grey. | Figure smears and the dial goes orange. Both jars go orange. | Figure smears. Dial stays white. |

`color_init_scale` is the sheet knob for large colour areas. It is not named in the task. It was tried once after the listed stages and denoise values failed.

## Two changes, after each stage alone failed

| change | seed 2026111142 | seed 7 | seed 23 |
| --- | --- | --- | --- |
| `controlnet` off and `refine` off | Dial warms a little and is still grey-white, not the lock's cream. | Dial stays warm. Both jars go red and the pincers become a flask. | Dial stays warm. Jars and pincers hold. |

Nothing clears seed `2026111142` and keeps seeds 7 and 23. Nothing was written into the sheet.

Renders: `temp/renders/character_sheet/t54/{cn_off,refine_off,denoise_020,denoise_050,color_init_off,color_match_off,cn_refine_off,scale_00625}/`.
