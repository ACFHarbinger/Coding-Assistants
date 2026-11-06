# generation/

Local ComfyUI and abliterated llama.cpp setup for Rogue Play art. Weights stay
in the ComfyUI model store and the Hugging Face cache. This directory does not
download them.

| Path | Purpose |
| --- | --- |
| [`llm/presets.ini`](llm/presets.ini) | Four local GGUF presets. The desk lists them. None of them approve an image. |
| [`comfyui/`](comfyui/README.md) | How to start the pinned ComfyUI on loopback and which workflows the batch runner uses. |
| [`models-ledger.csv`](models-ledger.csv) | One row per file in `game/tools/art/comfyui/models.lock.json`. |
| [`lora/`](lora/README.md) | Where style LoRA and LoHa/LoKr/DoRA plans live. |
| [`eval/`](eval/README.md) | T0 review sheet the owner fills after a batch. |

Pipeline v0 is tier T0: no nudity, no sexual content, and every character is an
adult. Generation stays the owner's run.
