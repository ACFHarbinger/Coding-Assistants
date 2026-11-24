# Charlotte A/B spike results (#146), 2026-11-24

Mechanics-only spike, not a keeper adapter. Base: Illustrious-XL-v2.0. Both arms: 1 GPU, batch 1, AdamW8bit, dim 32/alpha 16, lr 1e-4, 2 repeats x 8 epochs, `CACHE_TE=0`, trigger `charlotte_rp`. Arm A = full set (223 images, 3,568 steps); arm B = curated (215 images, 3,440 steps). Grid = 7 probes x 3 seeds x (base, A, B) = 63 images, 832x1216, 28 steps, cfg 6, evaluated against the 29 shared held-out files. All scores are advisory; the owner rates samples 0-4 in Inspect.

## What the numbers say (DINOv2 best cosine to held-out references, mean of 3 seeds)
| probe | base | A full | B curated |
|---|---|---|---|
| p1 recall | 0.578 | 0.743 | 0.735 |
| p2 unseen outfit | 0.518 | 0.671 | 0.677 |
| p3 unseen background | 0.438 | 0.589 | 0.600 |
| p4 close-up | 0.465 | 0.685 | 0.685 |
| p5 new pose | 0.429 | 0.693 | 0.695 |
| p6 no-trigger bleed control | 0.515 | 0.714 | 0.729 |
| p7 trigger + other look | 0.581 | 0.761 | 0.809 |

- Both adapters move every probe far above the base model, and A and B are within noise of each other (differences of 0.01 on three seeds are not evidence). More data did not visibly beat the curated set here.
- **Bleed:** probe 6 has no trigger and should look like the base model. Both arms score about 0.2 higher than base, and in the contact sheet seed 11 both arms draw the same dark-blue-haired character with the cap-and-uniform look without being asked. That is a real bleed finding; B scored slightly worse than A on it.
- p7 (asked for red hair, green eyes, blue dress): the adapters mostly override the prompt to the learned look.
- Caveat: DINOv2 similarity cannot separate "this is Charlotte" from "this is the dataset's art style", and the HSV baseline is crude. Held-out images come from the same series as training images, so this is not an out-of-distribution test.

## Files
- Generated grid: `temp/renders/clips/charlotte-eval/` (Inspect root `clips`), contact sheet `contact_seed11.png`.
- `eval_report.json` (this folder), staging and adapters under `~/RoguePlay-Data/training/charlotte-ab/` (`arm_a/out/charlotte_a.safetensors`, `arm_b/out/charlotte_b.safetensors`, checkpoints every 2 epochs).

## Suggested next steps (proposals)
1. Owner rates a few pairs (note task) before any further GPU time.
2. If bleed matters, retrain with `CACHE_TE=1` (text encoder untouched), lower rank, or fewer epochs, and add regularisation images; compare the p6 score.
3. Do not call either arm a keeper; pose-lock risk from the official lock stills remains.
