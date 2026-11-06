# Style LoRA plans

Training entry point: `game/tools/art/lora_training/train_lora.sh`.

It runs `check_dataset.py` first, then `sdxl_train_network.py` from
`vendor/sd-scripts` at the commit in `sd_scripts.lock.json`. The checkpoint is
Illustrious XL v2.0 from the shared model store. Output name default is
`rogue_play_style_v1`. Rank 32, alpha 16, U-Net only, captions unshuffled.

```bash
bash game/tools/art/lora_training/train_lora.sh
```

The control desk does not launch that command. It shows the plan, plus LoHa and
LoKr module lines, and a DoRA line that stays not runnable until the pinned
sd-scripts tree contains `networks/dora.py`.

Put training on the card ComfyUI is not using. The 27B preset needs both cards
and must be stopped first. Dataset images and captions stay outside `game/`
until the owner promotes a reviewed file.
