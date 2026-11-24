# Local abliterated models

`presets.ini` is a llama.cpp `--models-preset` file. The weights are the GGUF
files already in the Hugging Face cache. Nothing in this directory downloads a
model.

The art desk lists each preset and whether its file is on disk. A preset may
draft a caption or a prompt. Prompts and captions are not screened by any
filter; a human keep or reject is the only approval.

| Preset | GPUs | Port | Job |
| --- | --- | --- | --- |
| `qwen3.8-27b-q6-agent` | both | 9932 | Main actor. Stop ComfyUI first. |
| `qwen3.5-9b-service` | the card ComfyUI is not using | 9933 | Caption assistant. Text only. |
| `qwen3.6-35b-a3b-fast` | one almost empty card | — | Low-stakes drafts. It does not fit beside ComfyUI. |
| `qwen3.5-122b-a10b-big` | four | — | Cannot load on this two-GPU rig. |

```bash
bash pipeline/data/generation/llm/serve-agent.sh
bash pipeline/data/generation/llm/serve-caption.sh
```

Send `"chat_template_kwargs": {"enable_thinking": false}` when a tool loop
should answer quickly.
