# pipeline/

Asset generation, media processing, LoRA training, advisory evaluation, and
catalog/crawl/filter tooling for Project Rogue Play. Supervised by `control/`
over subprocess boundaries and never imported directly by `control/`.

## Layout

| Path | Purpose |
| --- | --- |
| `src/assets/images/` | Character sheets, batch runs, pose maps, frame metrics, sweeps, regressions, skin locks, and `hitl/` helpers |
| `src/assets/videos/` | Clip sheets, clip runner, Ogg Theora encoding, motion sources, clip lessons, and clip quality metrics |
| `src/assets/animation/` | Pose guides, loop seams, idle loops, arm-skin warp, and `blender/` / `opentoonz/` helpers |
| `src/assets/effects/` | Attack FX-over-idle and roster warp compositors |
| `src/assets/sprites/` | 2D cut-out rig cutout, preview, and rig record tooling |
| `src/assets/icons/` | SVG icon checks and contact-sheet builders |
| `src/assets/audio/` | Procedural SFX generator (`gen_sfx.py`) |
| `src/assets/registry/` | Asset manifest, register checks, status summaries, and verdict export |
| `src/assets/_paths.py` | Shared `REPO_ROOT`, `GAME_DIR`, and `COMFY_DATA_DIR` constants |
| `src/train/` | Training runner and `lora/` wrapper (`train_lora.sh`, Charlotte A/B prep, CPU eval harness, `train/` metrics) |
| `src/extract/` | Frame extractor v0 (FFmpeg decode, hold dedup, quality flags) |
| `src/stitch/` | Clean-room Stitcher v0 benchmarked against `harness/` |
| `src/judge/` | Advisory-only Stage 0–1 learned judge (see [`src/judge/README.md`](src/judge/README.md)) |
| `src/catalog/`, `crawl/`, `datasets/`, `eval/`, `gpu/`, `storage/` | Media catalog, crawler adapters, dataset import, eval, GPU scheduling, and hot/cold storage |
| `src/filter/` | Protected tag-screening module (see [`AGENTS.md`](../AGENTS.md) §1) |
| `data/comfyui/` | ComfyUI character sheets, clip specs, prompts, rigs, workflows, `provenance.jsonl`, and lockfiles |
| `data/generation/` | Local llama.cpp presets, `models-ledger.csv`, eval review sheet, and LoRA dataset docs (see [`data/generation/README.md`](data/generation/README.md)) |
| `configs/` | Pipeline YAML configuration and lockfiles |
| `test/` | Pipeline tests (`test/assets/` for asset-tool tests plus `test_*.py` at package root) |
| `ruff.assets.toml`, `mypy.ini`, `pyrightconfig.json` | Lint, format, and type-check configs for `src/assets/` and `test/assets/` |

## Common commands

Run from the repository root:

```bash
just pipeline-test     # Run all pipeline/ tests + python3 -m pipeline.src check-config
just comfy-check       # Ruff, format, mypy, pyright, pipeline/test/assets, and 15 GPU-free CLI dry-runs
just stitch-v0         # Run clean-room Stitcher v0 against harness/
just assets-status     # Summarize asset manifest rows by kind and status
```
