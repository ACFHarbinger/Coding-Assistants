# ComfyUI

The ComfyUI checkout is `vendor/ComfyUI` at the commit in
`game/tools/art/comfyui/custom_nodes.lock.json`. Workflows are the segment
files in `game/tools/art/comfyui/workflows/`, not raw API graphs.

| Workflow | What it makes |
| --- | --- |
| `card_art.json` | Card illustrations, shipped 360×576 |
| `character_card.json` | Portrait cards, 1:1.6 |
| `enemy_sprite.json` | Standing sprites with alpha |
| `background.json` | 16:9 backgrounds |

Models are pinned in `game/tools/art/comfyui/models.lock.json` and listed again
in [`../models-ledger.csv`](../models-ledger.csv). On this machine they live in
`~/ComfyUI-Installs/Hyperion/ComfyUI/models/`. One 24 GB card runs the chain at
batch 1. The 27B preset needs both GPUs, so it stays down while this server is up.

## Start

From the repository root, after the venv in `vendor/ComfyUI/.venv` exists:

```bash
bash generation/comfyui/serve.sh
```

That runs `main.py --listen 127.0.0.1 --port 8188`. It does not install nodes
and it does not download models. The install steps are in
`docs/design/art_pipeline_v0.md`.

## Generate

The desk can probe `http://127.0.0.1:8188/system_stats` and record a command.
The owner runs the batch:

```bash
python3 game/tools/art/comfyui/run_batch.py --dry-run
python3 game/tools/art/comfyui/run_batch.py --only card.advance.art --models-root ~/ComfyUI-Installs/Hyperion/ComfyUI/models
```

A real run writes the asset the prompt names and appends
`game/tools/art/comfyui/provenance.jsonl`. Review the PNG in the desk before it
is treated as kept.
