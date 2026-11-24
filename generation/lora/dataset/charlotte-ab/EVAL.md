# Charlotte A/B evaluation protocol (#165)

Completed by Claude (Fernandes's) from Kimi's partial work, 2026-11-24. Mechanics-only spike, not a keeper adapter. Advisory only: the owner rates samples 0-4 in Inspect.

1. `python3 game/tools/art/lora_training/eval_harness.py plan --out plan.json` writes the 7 probes x 3 arms (`base`, `a`, `b`) x 3 seeds grid. Probe 6 is the no-trigger bleed control.
2. Generation (needs the owner's go and the GPU lock, not part of this harness): render each cell with the base Illustrious-XL-v2.0 and each arm's LoRA, saving `<arm>__<probe>__<seed>.png`.
3. `eval_harness.py shared --a arm_a/held_out.json --b arm_b/held_out.json` lists the shared held-out files (29 expected: both arms reserve them and arm B excludes the rejected rows).
4. `eval_harness.py score --generated DIR --heldout <shared held_out.json> --out report.json [--weights DIR]` scores each image against the held-out references. The always-available baseline is an HSV histogram intersection. DINOv2, SigLIP, LPIPS and RT-DETR run only if their weights exist under `--weights`; otherwise the report says why they are `null`.
5. The report's `inspect_pairs` list pairs each generated image with its nearest held-out reference for Inspect.

## Weights (owner go needed before any download)
`eval_weights_manifest.json` lists the repos and licences (DINOv2 Apache-2.0, SigLIP Apache-2.0, RT-DETR Apache-2.0, LPIPS BSD-2). `fetch_eval_weights.sh --i-have-owner-go` is the only downloader and refuses without that flag.

## Caveats
- **RT-DETR is a general (COCO) detector, not a face detector.** The earlier plan called it the "face-crop default". Use its person box and crop the head region, and say so in the report; a real face detector needs its own licence check.
- Scores are advisory and the histogram baseline is crude; it cannot judge identity. Do not tune on it.
- LPIPS also fetches backbone weights through torchvision on first use: a second download under the same go.
