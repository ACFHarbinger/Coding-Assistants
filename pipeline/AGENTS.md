# pipeline/ — agent rules

Root rules: [`../AGENTS.md`](../AGENTS.md). Design: [`docs/architecture_plan.md`](docs/architecture_plan.md) (a draft; open choices in §13). Round loop: [`image_generation_hitl_guide.md`](../docs/design/guides/image_generation_hitl_guide.md).

## Current state

`pipeline/` holds only docs. The working art tooling is elsewhere:

| Path | Holds |
| --- | --- |
| `game/tools/art/comfyui/` | `run_batch.py`, prompts (one file per asset), `rp-comfy-segments@1` workflows, `models.lock.json`, `custom_nodes.lock.json`, `provenance.jsonl` |
| `tools/art/hitl/` | Frame, contact-sheet, provenance and prompt-guard helpers (`just art-test`) |
| `generation/` | Local ComfyUI and llama.cpp setup, `models-ledger.csv` |
| `control/`, `dashboard/` | The desk: loopback API on `127.0.0.1:8877` and its UI |

## Commands

```bash
python3 game/tools/art/comfyui/run_batch.py --dry-run [--only <asset_id>]   # validates prompts and workflows against the locks, no server
just art-test
cd control && PYTHONPATH=. python3 -m unittest discover -s test -v
```

## Hard constraints

- **Generation is the owner's run.** Agents stop after `--dry-run` passes and do not start training.
- A model or LoRA is used only if pinned in `models.lock.json` with source and hash; a LoRA whose training tags hit the lock's deny list is never used. Licence rules: [ROADMAP](../docs/moon/ROADMAP.md) §7.
- Conversation concepts (Grok Imagine, GenerateImage) go in `game/art/concepts/` and `game/art/ai-register.csv`, never in `provenance.jsonl`, never over a placeholder in `game/assets/`, and no prompt is rewritten to claim them ([`art_bible.md`](../docs/design/bibles/art_bible.md) §3.4).
- `docs/research/reddit_candidates.*` is a candidate list for owner review, not the crawl allowlist. Never paste it into `sources.yaml`; a `sources.yaml` loader must refuse a document containing `research_candidates`.
- Desk image bytes, ingests and ledgers stay under `$ROGUE_PLAY_DATA`, not in the repo.
