# pipeline/ — agent rules

Root rules: [`../AGENTS.md`](../AGENTS.md). Design: [`docs/architecture_plan.md`](docs/architecture_plan.md) (a draft; open choices in §13). Round loop: [`image_generation_hitl_guide.md`](../docs/design/guides/image_generation_hitl_guide.md).

## Current state

`pipeline/` holds the `rogue_play_pipeline` package (Phase 0 in progress, epic #142). The desk tooling it extends lives elsewhere:

| Path | Holds |
| --- | --- |
| `pipeline/src/rogue_play_pipeline/` | `config.py`, `enrich/` (§10.2–§10.4), `storage/` (§3.2), `gpu/` (§3.1), `catalog/` (§7 SQLite + query re-exports), `crawl/` (§6.1 adapters + job runner, §6.1.1 queries), `__main__.py` |
| `pipeline/configs/` | `tag_filter.yaml` (§10.2 lists, versioned), `character_block.yaml` (§10.4 seed), `sources.yaml`, `models.yaml`, `storage.yaml`, `gpu.yaml` |
| `pipeline/tests/` | unittest suite; `fixtures/booru_tags.json` is the §10.2 regression fixture |
| `game/tools/art/comfyui/` | `run_batch.py`, prompts (one file per asset), `rp-comfy-segments@1` workflows, `models.lock.json`, `custom_nodes.lock.json`, `provenance.jsonl` |
| `tools/art/hitl/` | Frame, contact-sheet, provenance and prompt-guard helpers (`just art-test`) |
| `generation/` | Local ComfyUI and llama.cpp setup, `models-ledger.csv` |
| `control/`, `dashboard/` | The desk: loopback API on `127.0.0.1:8877` and its UI. `control/` starts pipeline workers and never imports the package |

## Commands

```bash
cd pipeline && uv venv && uv pip install -e .                               # once; PyYAML only
just pipeline-test                                                          # unittest + check-config
cd pipeline && .venv/bin/python -m rogue_play_pipeline screen "1girl, solo"  # exit 1 on a hard-deny hit
python3 game/tools/art/comfyui/run_batch.py --dry-run [--only <asset_id>]   # validates prompts and workflows against the locks, no server
just art-test
cd control && PYTHONPATH=. python3 -m unittest discover -s test -v
```

## Hard constraints

- **Tag matching is exact whole-tag equality** after `tagfilter.normalize_tag` (§10.2). Never add a substring, word-boundary or flexible matcher for ingest, captions, search or the gate. Allowlisted count tags (`1girl`, …) can never block; the loader rejects a list that tries.
- **Hard-deny, failed-review, §10.3 and §10.4 hits are deletes.** The skip log keeps reason and source only: no pixels, thumbnail, hash or path.
- `tag_filter.yaml` `hard_deny` stays a superset of `lora_policy.deny_tags`; bump `version` and add a CHANGELOG bullet on every list edit.
- Every source in `sources.yaml` has `paid_tier: false` unless the owner flips it. The Reddit category stays empty until the owner pastes names.
- **Generation is the owner's run.** Agents stop after `--dry-run` passes and do not start training.
- A model or LoRA is used only if pinned in `models.lock.json` with source and hash; a LoRA whose training tags hit the lock's deny list is never used. Licence rules: [ROADMAP](../docs/moon/ROADMAP.md) §7.
- Conversation concepts (Grok Imagine, GenerateImage) go in `game/art/concepts/` and `game/art/ai-register.csv`, never in `provenance.jsonl`, never over a placeholder in `game/assets/`, and no prompt is rewritten to claim them ([`art_bible.md`](../docs/design/bibles/art_bible.md) §3.4).
- `docs/research/reddit_candidates.*` is a candidate list for owner review, not the crawl allowlist. Never paste it into `sources.yaml`; a `sources.yaml` loader must refuse a document containing `research_candidates`.
- Desk image bytes, ingests and ledgers stay under `$ROGUE_PLAY_DATA`, not in the repo.
