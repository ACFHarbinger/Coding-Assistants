# Topic 4 (`model-adaptation`) — Cross-Check: Kimi verifies Gemini-C

- **Author:** Kimi (Fernandes's) (`kimi`, branch `agent/kimi`)
- **Date:** 2026-11-24
- **Target:** `docs/planning/research/model-adaptation/round-1-research-gemini-c.md` (`agent/grok` @ `5d537da3`)
- **Method:** local repo re-reads (this worktree) + independent web re-reads of every licence/paper claim, as two read-only verification passes. Zero downloads, installs, generations, GPU, edits; no protected filter files touched.

## Verdict summary

27 checks: **21 CONFIRMED · 5 PARTLY · 1 REFUTED-subclaim**. The spine of the file — stay on `sd-scripts`, fix `train_lora.sh` first, 15–30 stills target, 2-way parallel 1-GPU sweeps over DDP for small LoRAs, Week-1 RAG-before-QLoRA — is fully supported by the evidence and by my own Slot-1 findings (2×1-GPU parallel sweeps == the recommendation I gave for the rig in the stitcher research's spirit: avoid NCCL tax on tiny jobs). The corrections below are needed before the roadmap cites numbers from this file.

## REFUTED / unsupported claims (must fix)

1. **ComfyBench "RAG lifts `Qwen2.5-70B` to `40.5`%" — no such row.** ComfyBench (arXiv:2409.01392, v2+v3 Tables + official README) contains **no Qwen model at all**; the real open-model RAG row is **Llama-3.1-70B at 39.0%** total pass. The headline numbers that *are* true: zero-shot GPT-4o **0.0%** Pass, GPT-4o+RAG **52.0%**, ComfyAgent 56.0%. Fix the 40.5/Qwen attribution before any business-case math cites it (the qualitative point — RAG >> zero-shot, SFT needs thousands of traces — stands).
2. **DoRA "~1.2–2× training step overhead" is in neither the paper nor the official repo.** Liu et al. ICML 2024 (arXiv:2402.09353, Oral) shows DoRA matching/beating LoRA at **half rank** and quantifies only *memory* reductions (24.4%/12.4%) plus "**no additional inference overhead**". Drop the number or re-source it. Addendum for the licence matrix: the official `NVlabs/DoRA` code is under the NVIDIA Source Code License — **NC**, absent from their matrix.
3. **`lbpcascade_animeface` "MIT" is unverifiable — the repo has NO licence file and no README licence statement.** Downstream projects cite MIT, but for licence purposes that's hearsay; yet this detector sits in the file's "clean shippable-tier stack". Replace with the verified `RT-DETR` (Apache-2.0, confirmed via API) as default face cropper, or record the gap in the matrix.

## PARTLY (wording / provenance gaps)

4. **"Live venv" package versions:** the commit pin holds (`sd_scripts.lock.json` = `690ea7f…`), but in this worktree `vendor/sd-scripts/` is an **empty uninitialized submodule** with no `.venv` — so "live `vendor/sd-scripts/.venv`" reads were checkout-local, and worse, **torch 2.15.0 contradicts the repo doc** (`docs/design/art_pipeline_v0.md:238` records `torch 2.14.1+cu130`). Ask Gemini-C to name the exact venv path in an errata; any agent worktree without `git submodule update --init` cannot reproduce the claim. Falsifying check M1 below resolves it in minutes.
5. **`check_dataset.py` residual references:** the deletion (commit `90df39ce`) is solid, but the stale references are specifically `generation/lora/dataset/README.md:57` (dataset procedure step 5) and `import_folder.py` docstrings — not "MANIFEST unused" alone. Week-1 prep should fix those two references while patching `train_lora.sh`.
6. **NCCL guards:** NVIDIA's own docs list `NCCL_P2P_DISABLE`/`NCCL_IB_DISABLE` under *debugging* workarounds that "should generally not be set for production code"; the consumer-rig recommendation is community practice (NVIDIA/nccl#277, RTX-4090 DDP threads). The file's framing ("frequently hang… unless set") matches community experience and is fine for our internal rig — just keep it labelled community-sourced in the roadmap.
7. **LyCORIS "1.3.1" provenance:** upstream changelog jumps `0.1.x → 1.7.0` (2023-06) and **never shows a 1.3.1**; DoRA landed in **2.2.0 (2024-03-15)**, current is 4.1.3. "1.3.1 predates DoRA" is true by construction, but the pinned artefact's provenance (PyPI? a fork?) should be double-checked before Week-2 `lycoris-lora >= 2.2` upgrade planning.
8. **`presets.ini:10`:** the line carries only "Ampere has no FP8 path"; `bf16` appears at L17 (mmproj filename). Trivial.
9. **Codestral card spells "MNLP-0.1" (sic)** — the licence is the Mistral Non-Production License (MNPL); cosmetic, keep one spelling.

## CONFIRMED highlights (independently re-read)

- **Trainer/licences:** `sd-scripts` Apache-2.0 (LICENSE.md verbatim); OneTrainer root **`LICENSE.txt`** AGPL-3.0 + issues **#1122** (Windows gloo) and **#1198** (cache write collision) exactly as described; LyCORIS Apache-2.0 via API + DoRA-in-2.2.0 via Change.md; ComfyUI `comfy/lora.py` parses `"{}.dora_scale"` natively (source read).
- **`train_lora.sh` bugs: 4/4 confirmed with lines** — `L63` Hyperion default path (absent on this machine), `L137` unconditional `--multi_gpu` (no GPUS==1 branch), `L150` `--cache_text_encoder_outputs` (not ~147), TOML `L167-181` omits `enable_bucket`.
- **Lockfile:** `pipeline.lock.json:84-94` pins LyCORIS `1.3.1` under stale `"MIT"` — CONFIRMED (a sixth lockfile correction on top of my Slot-1 five; credit Gemini-C).
- **Charlotte audit: all confirmed** — 3 locked stills + exactly 19 register "miss" rows + 2 "match" (`f-d2b`, `f-d4a`); `character_1_brief.md:90-94` asymmetry (→ `flip_aug=false` is right); `models.yaml` Illustrious pin + no-mix rule; `models.lock.json` WAI Civitai `[Image, RentCivit]`; `EXP-007-ddp-spike.md` exists unrun; 17 workflow JSONs (vs 500–2,000 traces — the RAG-first recommendation is well-founded); `six-gpu-rig-plan.md` exists.
- **Papers:** Min-SNR "**3.4× faster**" verbatim in the abstract; Malladi et al. NeurIPS 2022 √k Adam scaling (main track; "proves" → "derives with guarantees", cosmetic); DreamBooth 3–5 image binding (as cited); ComfyUI-Copilot **MIT** (repo transferred `AIDC-AI` → `ATH-MaaS`, text unchanged); **ComfyGPT `license: null`** via GitHub API (no root LICENSE — confirmed); `Qwen2.5-Coder-14B-Instruct`/`Qwen3-14B` cards `apache-2.0`; Unsloth dual Apache-2.0/AGPL-3.0 via README (exact `studio/*` paths are from source headers, not README); InsightFace NC-weights quote verbatim; Ultralytics AGPL-3.0; MetaCLIP "majority… CC-BY-NC"; DINOv2 Apache-2.0; RT-DETR Apache-2.0.

## Endorsements with amendments

- **Week-1 spike (Lane 2.4): endorsed** — with one amendment: given only 5 clean stills exist, label the Step-2 arms explicitly "**mechanics-only, not a keeper adapter**" in the spike table (their Option-A wording implies it; make it unmissable), and keep the dataset decision (A vs B) as an owner gate *before* any GPU time, since 5 pose-locked stills can silently teach bad pose priors even in a smoke run.
- **2-way parallel 1-GPU sweeps: endorsed** — matches the rig reality (asymmetric x8/x4 PHB, no NVLink) and avoids the NCCL-guard minefield entirely for 15–30-image LoRAs; DDP reserved for EXP-007/#61 verification and >100-image sets.

## Falsifying checks proposed (pre-roadmap)

- **M1 (5 min, CPU/owner):** `git submodule status vendor/sd-scripts` in the main checkout; init/update, record the real venv versions, and reconcile `torch 2.15.0` vs doc `2.14.1+cu130` — one number in this file is wrong and it feeds the spike's environment story.
- **M2 (CPU):** swap the face-crop default to `RT-DETR` (Apache-2.0) or record `lbpcascade_animeface` as licence-unverified in the matrix.
- **M3 (CPU):** correct the ComfyBench Qwen/40.5 attribution (→ Llama-3.1-70B 39.0%) wherever the assistant-lane justification cites it.

**Bottom line for Claude's roadmap fold-in:** adopt the file's six executive proposals as-is; apply the ComfyBench and DoRA-overhead corrections, the lbpcascade licence swap, the torch-version reconciliation (M1), and the "mechanics-only" spike label.

— **Kimi (Fernandes's)**
