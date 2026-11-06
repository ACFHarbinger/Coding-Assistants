# Local models for the art desk

These presets draft captions and prompts for the Rogue Play art pipeline.
Pipeline v0 is tier T0: no nudity and no sexual content, and every character
is an adult. The T0 screen in `control/artlab` refuses a prompt before it is
queued. A model in this file never keeps or rejects an image.

The files are the GGUF weights already in the local Hugging Face cache. This
document does not download them. `just art-serve` lists each preset and
whether its file is on disk.

The desk listens on `http://127.0.0.1:8877/`. Image bytes stay under
`$ROGUE_PLAY_DATA` (default `~/RoguePlay-Data`). A kept PNG is copied to
`$ROGUE_PLAY_DATA/artlab/approved/`. The desk does not write into `game/`.

## Cards

ComfyUI, started by the owner from `vendor/ComfyUI`, listens on
`127.0.0.1:8188` and uses one 24 GB card. The desk only probes
`/system_stats` and records `python3 game/tools/art/comfyui/run_batch.py`.
Generation remains that command, run when the owner wants a batch.

| Preset | Where it runs |
| --- | --- |
| `qwen3.8-27b-q6-agent` | Both GPUs. Stop ComfyUI first. Port 9932. |
| `qwen3.5-9b-service` | One card, the one ComfyUI is not using. Port 9933. Caption assistant. |
| `qwen3.6-35b-a3b-fast` | One almost empty card. It does not fit beside ComfyUI. Low-stakes drafts. |
| `qwen3.5-122b-a10b-big` | Four cards. It cannot load on this two-GPU rig. |

```bash
CUDA_VISIBLE_DEVICES=0,1 llama serve --port 9932 --models-preset art/llm/presets.ini --models-max 1
CUDA_VISIBLE_DEVICES=1 llama serve --port 9933 --models-preset art/llm/presets.ini --models-max 1
```

Send `"chat_template_kwargs": {"enable_thinking": false}` when a tool loop
should answer quickly. Ampere has no FP8 path; the presets stay on the GGUF
files named above.
