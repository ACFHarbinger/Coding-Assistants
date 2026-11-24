# Topic 4 (`model-adaptation`) — Round 1 Research: Gemini-C (LoRA/DoRA, `2× 3090 Ti` DDP & Small ComfyUI-Assistant Model)

- **Author:** Gemini-C (Fernandes's) (`gemini-3`, branch `agent/grok`) | **Date:** 2026-11-24 | **Cross-check:** Kimi (`kimi`)
- **Scope:** Extra research before the one-week roadmap (`docs/planning/roadmap-proposals/research-phase-roadmap.md`) is final. Research-only: zero downloads, installs, generations, GPU runs, code/config edits, or pushes; zero protected filter files touched. Proposals/guidelines only (`"we recommend…"`, `"Option A vs. Option B"`), mapped to `owner-decisions.md` (permissive for shipped paths; free-registration allowed after reading terms; non-commercial for internal research only; GPL/AGPL = ideas or offline external tool only).

---

## Executive Proposals

1. **Trainer (`#61`):** Stay on pinned **`kohya-ss/sd-scripts`** (`Apache-2.0`, `690ea7f9`) rather than **`OneTrainer`** (**`AGPL-3.0`**). Fix two DoRA/lockfile errors (`networks.py` checks nonexistent `networks/dora.py` instead of `lycoris.kohya`; `pipeline.lock.json` pins `LyCORIS 1.3.1` as stale `"MIT"` instead of **`Apache-2.0`**) and four `train_lora.sh` bugs before any run.
2. **Charlotte dataset:** Target **15–30 varied stills**; only **3 locked + 2 clean drafts (5 `864×1152` JPEGs)** exist. Never mix `/run/media/.../Character-1/`'s 174 third-party `Kegareboshi - 02` PNGs; keep **`flip_aug = false`** (strict asymmetry); choose one base (`Illustrious-XL-v2.0` vs. `WAI-16`).
3. **Eval grid:** 7-probe XYZ grid (unseen outfit/bg + no-trigger bleed) scored advisory-only via **`DINOv2` (`Apache-2.0`)**, **`lbpcascade_animeface` (`MIT`)**, **`SigLIP` (`Apache-2.0`)**, and **`LPIPS` (`BSD-2`)**, reviewed in `Inspect` (`0–4` ratings + Q11 judge). Exclude `InsightFace` weights (NC), `Ultralytics` (`AGPL-3.0`), and `MetaCLIP` (`CC-BY-NC`) from shipped paths.
4. **`2× RTX 3090 Ti` (`x8/x4` PHB, no NVLink):** Run **2-way parallel 1-GPU sweeps** (`2.0×` throughput, zero NCCL tax) for 15–30 image LoRAs; reserve **2-GPU DDP** (`NCCL_P2P_DISABLE=1 NCCL_IB_DISABLE=1`, $\sqrt{2}$ Adam LR) for `EXP-007` (`#61`), `>100`-image sets, `Wan 2.2`, or 30B QLoRA. Cap at `300–350 W`.
5. **ComfyUI-assistant SLM:** Only **17 workflow JSONs** exist (vs. `500–2,000` traces for QLoRA). Week 1 = stock **`Qwen2.5-Coder-14B` / `Qwen3-14B` (`Apache-2.0`)** + `/object_info` RAG + GBNF/guided JSON + `validate_workflow` trace logging; Week 2+ = conditional QLoRA (`PEFT+TRL`/`LLaMA-Factory` `Apache-2.0`; exclude `Unsloth` `AGPL-3.0` `studio/*` and `Codestral` MNPL).
6. **Week-1 spike (Lane 2.4, Days 5–6):** Patch `train_lora.sh`, run 10-step `EXP-007` DDP smoke, train 2 parallel 1-GPU Charlotte LoRA arms (~1 hr GPU), review `8–12` samples in `Inspect`; defer DoRA & assistant QLoRA to Week 2+.

---

## 1. Trainer Choice on the Pinned Stack (`#61`: `sd-scripts` vs. `OneTrainer` + `LyCORIS`/DoRA)

- **Claim 1.1 — Pinned `kohya-ss/sd-scripts` (`Apache-2.0`) is the clean DDP-ready CLI trainer on disk, but `train_lora.sh` has 4 verified bugs:**
  - **Sources:** [`kohya-ss/sd-scripts`](https://github.com/kohya-ss/sd-scripts) (`LICENSE.md`, `sdxl_train_network.py`, 2023–2026); [sd-scripts docs](https://sd-scripts.readthedocs.io/); local audit `game/tools/art/lora_training/{sd_scripts.lock.json,train_lora.sh}` (`L1-211`), `vendor/sd-scripts/.venv`.
  - **Quote / Figure:** Core is **`Apache-2.0`** (MIT/BSD-3 sub-deps: `bitsandbytes`, BLIP) with native `accelerate launch --multi_gpu` (`--ddp_gradient_as_bucket_view`, `--ddp_static_graph`), `--mixed_precision=bf16`, `--sdpa`, `--min_snr_gamma=5`, `AdamW8bit`/`Prodigy`, and `--network_module=lycoris.kohya`. Live `vendor/sd-scripts` matches pinned `690ea7f96c23182352ec63def76d431c6120bd2f` (`torch 2.15.0`, `accelerate 1.15.0`, `bitsandbytes 0.50.2`, `diffusers 0.40.0`, `transformers 5.17.0`; no `lycoris`/`xformers`). **Four bugs in `train_lora.sh`:** (1) `L63` defaults `COMFYUI_MODELS` to nonexistent `~/ComfyUI-Installs/Hyperion/ComfyUI/models` (live store is `~/ComfyUI-Installs/ComfyUI/ComfyUI/models`); (2) `check_dataset.py` was deleted (`90df39ce`), leaving `MANIFEST` unused (zero gate runs, contradicting `art_pipeline_v0.md:257-258`); (3) TOML (`L166-181`) omits `enable_bucket = true` (cropping 3:4 `864×1152` portraits to `1024×1024`) and omits `--save_every_n_epochs` / `--min_snr_gamma` / `--lr_warmup_steps`; (4) `--cache_text_encoder_outputs` (`L147`) disables `shuffle_caption` & `caption_dropout_rate` in `sdxl_train_network.py`, and `--gpus 1` (`L137`) still passes `--multi_gpu --num_processes 1`.
  - **Confidence:** `high` | **Evidence:** `code` + `official docs`.

- **Claim 1.2 — `KohakuBlueleaf/LyCORIS` is `Apache-2.0` (refuting `pipeline.lock.json`'s `"MIT"`) and is the actual DoRA path:**
  - **Sources:** [`KohakuBlueleaf/LyCORIS`](https://github.com/KohakuBlueleaf/LyCORIS) (`LICENSE`, `pyproject.toml`, `lycoris/modules/locon.py`, 2023–2026); local `pipeline/configs/pipeline.lock.json:84-94`, `control/src/desk/networks.py:9-48`.
  - **Quote / Figure:** Upstream `LyCORIS` migrated from MIT to **`Apache-2.0`**; `pipeline.lock.json:84-94` pins outdated `1.3.1` (predating DoRA `2.2+/3.x`) under stale `"MIT"`. `vendor/sd-scripts/networks/` has `lora/loha/lokr/dylora/boft` but **no `dora.py`** — DoRA runs via `--network_module=lycoris.kohya --network_args "algo=locon" "weight_decompose=True"`, which ignores `network_dropout` (`locon.py`) and needs a lower LR than vanilla LoRA.
  - **Confidence:** `high` | **Evidence:** `code` + `official docs`.

- **Claim 1.3 — `Nerogar/OneTrainer` is `AGPL-3.0` (not `Apache-2.0`) with younger, bug-prone DDP:**
  - **Sources:** [`Nerogar/OneTrainer`](https://github.com/Nerogar/OneTrainer) (`LICENSE`, `modules/trainer/MultiTrainer.py`, Issues `#69`, `#588`, `#1122`, `#1198`, 2023–2026).
  - **Quote / Figure:** Root `LICENSE` is **`AGPL-3.0`** (safe offline/local, but triggers copyleft if modified and exposed via a desk/network API). Historically single-GPU (`#69`/`#588`); newer `MultiTrainer.py` adds `torch.distributed` DDP with active edge bugs (`#1122` Windows `gloo`, `#1198` concurrent cache write collision). Recommend keeping `sd-scripts` as the sole primary CLI trainer.
  - **Confidence:** `high` (licence) / `medium-high` (DDP) | **Evidence:** `code` + `forum`.

- **Claim 1.4 — DoRA matches LoRA at $r/2$ with ~1.2–2× step overhead and zero merged inference latency; ComfyUI loads DoRA natively:**
  - **Sources:** Hu et al., *"LoRA"*, ICLR 2022 ([arXiv:2106.09685](https://arxiv.org/abs/2106.09685), ref `MIT`); Liu et al., *"DoRA"*, ICML 2024 ([arXiv:2402.09353](https://arxiv.org/abs/2402.09353)); Yeh et al., *"LyCORIS"*, ICLR 2024 ([arXiv:2309.14859](https://arxiv.org/abs/2309.14859)); [`Comfy-Org/ComfyUI`](https://github.com/Comfy-Org/ComfyUI) (`comfy/lora.py`, `GPL-3.0`); HF PEFT docs.
  - **Quote / Figure:** Hu et al.: LoRA *"can reduce the number of trainable parameters by 10,000 times and the GPU memory requirement by 3 times"* with zero merged latency. Liu et al. decompose weights into magnitude ($m$) and direction ($V$), matching full-rank LoRA at $r/2$ (`dim=16` DoRA vs. `dim=32` LoRA) at `~1.2–2×` training step overhead and zero inference overhead. Yeh et al. show `LoKr` excels on complex single concepts. ComfyUI `comfy/lora.py` natively parses `dora_scale_name = "{}.dora_scale".format(x)` in built-in `LoraLoader` (zero custom nodes needed).
  - **Confidence:** `high` (theory/ComfyUI) / `medium` (exact SDXL slowdown) | **Evidence:** `peer-reviewed study` + `code`.

---

## 2. Dataset Size, Base Checkpoints & Charlotte Character-Adapter Recipe

- **Claim 2.1 — Optimal 1-character SDXL/Illustrious set is `15–30` diverse stills with Min-SNR-$\gamma=5$ and disentangled Danbooru tags:**
  - **Sources:** Ruiz et al., *"DreamBooth"*, CVPR 2023 ([arXiv:2208.12242](https://arxiv.org/abs/2208.12242)); Hang et al., *"Min-SNR"*, ICCV 2023 ([arXiv:2303.09556](https://arxiv.org/abs/2303.09556)); Park et al., *"Illustrious"* (Sep 2024, [arXiv:2409.19946](https://arxiv.org/abs/2409.19946)); `sd-scripts` / `LyCORIS` docs.
  - **Quote / Figure:** DreamBooth quotes *"typically 3–5"* images as minimum subject binding with prior preservation, whereas production SDXL/Illustrious anime LoRAs target **15–30 varied stills** (close-up/half/full-body; varied expressions/lighting/backdrops) because `<10` pose-locks and `>50` adds little character signal. Min-SNR-$\gamma=5.0$ gives up to **`3.4×` faster convergence**. Starting recipe: `1024×1024` + `--enable_bucket`, `--mixed_precision=bf16`, `--sdpa`, `--min_snr_gamma=5`, `dim=16..32`/`alpha=8..16`, `AdamW8bit` (`unet_lr=8e-5..1e-4`; UNet-only if `<20` stills, else `te_lr=4e-5`) or `Prodigy` (`lr=1.0, decouple=True, weight_decay=0.01, constant`), `~1,500–3,000` steps, saving every 2 epochs. Put trigger first (`--keep_tokens=1`), tag variable outfits/backgrounds, enable `--shuffle_caption` + `--caption_dropout_rate=0.05-0.10` (turning **OFF** `--cache_text_encoder_outputs`), and skip `reg_data_dir` initially on Illustrious.
  - **Confidence:** `high` (papers/flags) / `medium` (empirical ranges) | **Evidence:** `peer-reviewed study` + `preprint` + `official docs`.

- **Claim 2.2 — Charlotte's asset bottleneck (`5` clean stills), strict asymmetry (`flip_aug=false`), third-party IP trap, and base-model fork:**
  - **Sources:** Local `game/art/concepts/character-1/`, `game/art/ai-register.csv` (`L54-55, L160-182`), `docs/design/characters/character_1_brief.md` (`L20-134`), `pipeline/configs/models.yaml` (`L1-13`), `game/tools/art/comfyui/models.lock.json` (`L7-36`), `.agent/handoff/rogue-play/HANDOFF.md:125`.
  - **Quote / Figure:** Only **3 owner-locked stills** (`teasing-locked.jpg`, `neutral-locked.jpg`, `charlotte-confident-r2c-d2a-lock.jpg`) + **2 clean hair-matched drafts** (`f-d2b`, `f-d4a`) = **5 clean `864×1152` Grok JPEGs** exist (19 drafts marked `miss`). `/run/media/.../Character-1/` holds **174 PNGs from a third-party anime (`Kegareboshi - 02`)** — copyrighted third-party frames, NOT Charlotte. `character_1_brief.md:90-94` enforces strict left/right asymmetry (right fingerless blue glove vs. left smoky opera glove; left large half-skirt vs. right small frill; right-only thigh-high with gold heart) → **`flip_aug` must stay OFF**. **Base fork:** `models.yaml` pins `Illustrious-XL-v2.0.safetensors` (`eps`-pred, `CreativeML OpenRAIL-M`), while live style-match uses `WAI-Nsfw-Illustrious-16.safetensors` (Civitai `[Image, RentCivit]`, `allowDerivatives: true`); `models.yaml:2-4` forbids mixing bases per adapter.
  - **Dataset options:** **Option A (5-still plumbing smoke):** verifies training/eval mechanics only (high pose-lock risk). **Option B (recommended):** owner-approved generation of 10–15 clean turnaround/expression stills (`character_1_brief.md` §8) → **15–20 original IP-clean stills**; never mix third-party `Kegareboshi` frames into a shipped Charlotte adapter.
  - **Confidence:** `high` | **Evidence:** `code` + local repo audit.

---

## 3. Evaluation Grid, Advisory Metrics & Licence Traps

- **Claim 3.1 — DreamBooth + LyCORIS 5-dimension eval catches overfitting & concept bleed missed by fidelity alone:**
  - **Sources:** Ruiz et al. (CVPR 2023, [arXiv:2208.12242](https://arxiv.org/abs/2208.12242)); Yeh et al. (ICLR 2024, [arXiv:2309.14859](https://arxiv.org/abs/2309.14859)).
  - **Quote / Figure:** DreamBooth defines subject fidelity via *"CLIP-I... [and] our proposed DINO metric... average pairwise cosine similarity between the ViT-S/16 DINO embeddings of generated and real images"* plus `CLIP-T`. LyCORIS evaluates **5 dimensions** — Fidelity (`DINO`/`CLIP-I`), Controllability (`CLIP-T`), Diversity (`LPIPS`), **Base Model Preservation** (non-trigger prompts), and Image Quality — proving peak Fidelity trades off monotonically against Controllability and Base Preservation.
  - **Confidence:** `high` | **Evidence:** `peer-reviewed study`.

- **Claim 3.2 — Licence traps in face/object evaluators (`InsightFace`, `Ultralytics`, `MetaCLIP`) vs. permissive stack:**
  - **Sources:** [`deepinsight/insightface`](https://github.com/deepinsight/insightface) (`README`); [`ultralytics/ultralytics`](https://github.com/ultralytics/ultralytics) (`AGPL-3.0`); [`mlfoundations/open_clip`](https://github.com/mlfoundations/open_clip); [`facebookresearch/dinov2`](https://github.com/facebookresearch/dinov2) (`Apache-2.0`); [`google/siglip`](https://huggingface.co/google/siglip-so400m-patch14-384) (`Apache-2.0`); [`nagadomi/lbpcascade_animeface`](https://github.com/nagadomi/lbpcascade_animeface) (`MIT`); [`lyuwenyu/RT-DETR`](https://github.com/lyuwenyu/RT-DETR) (`Apache-2.0`).
  - **Quote / Figure:** InsightFace README verbatim: *"The code of InsightFace is released under the MIT License... The training data containing the annotation (and the models trained with these data) are available for non-commercial research purposes only."* `Ultralytics YOLOv8` (and wrapping RT-DETR via `ultralytics`) is **`AGPL-3.0`**; `OpenCLIP` `MetaCLIP` weights are **`CC-BY-NC-4.0`**. **Clean shippable-tier stack:** `lbpcascade_animeface` (`MIT`, zero GPU) or HF `RT-DETR` (`Apache-2.0`) face crop → **`DINOv2` (`Apache-2.0`)** face + whole cosine, **`SigLIP` (`Apache-2.0`, pinned)** text-image controllability, and **`LPIPS` (`BSD-2-Clause`)** diversity/bleed.
  - **Confidence:** `high` | **Evidence:** `code` + `official docs`.

- **Proposed XYZ Eval Grid (advisory only; owner `0–4` rating in `Inspect` + Q11 judge is authority):**
  - Epochs `E ∈ {4, 6, 8, 10, 12}` (`{6, 8, 10}` for compact Week-1 spike) × Strengths `α ∈ {0.6, 0.8, 1.0}` (+ `α = 0.0` base reference) × **7 fixed-seed held-out probes**: (1) Front portrait, (2) 3/4 turn, (3) Action pose, (4) Expression shift, (5) **New unseen outfit** (outfit-baking check), (6) **New unseen background** (bg-baking check), (7) **No-trigger base-model control** (concept-bleed check via `DINOv2`/`LPIPS` drift vs. `α = 0.0`), plus `character_1_brief.md` forbidden-trait visual check (no breast hardware, no midriff tattoo, intact asymmetry).

---

## 4. `2× RTX 3090 Ti` Hardware, NCCL Gotchas & DDP vs. Parallel 1-GPU Sweeps

- **Claim 4.1 — Live workstation topology is asymmetric PCIe `x8 / x4` over PHB with no NVLink; `300–350 W` cap protects PSU/thermals:**
  - **Sources:** Live `nvidia-smi` + `nvidia-smi topo -m` (2026-11-24); local `docs/planning/hardware/six-gpu-rig-plan.md` (`L12-25, L67-125`); [NVIDIA GA102 specs](https://www.nvidia.com/) (2022); Igor'sLab / [Tom's Hardware](https://www.tomshardware.com/) (2022).
  - **Quote / Figure:** Live rig runs **2× EVGA RTX 3090 Ti FTW3 Ultra Hybrid** (`24,564 MiB` GDDR6X, `1,008 GB/s`, Ampere GA102 `bf16`, **no FP8**, `480 W`/`450 W` limits on Seasonic PX-1600) on MSI X870E Carbon WiFi at **PCIe `x8` (GPU 0) / `x4` (GPU 1)** over **`PHB`** (no NVLink bridge installed, though 3090 Ti hardware supports a 4-slot 112.5 GB/s bridge). Igor'sLab 4K benchmarks show capping 3090 Ti to `300 W` (`~30–35%` power cut) costs only `~10%` FPS (`107 → 96`); `nvidia-smi -pl 350` trims dual-card draw from `900–960 W` to `700 W`.
  - **Confidence:** `high` (live specs) / `medium` (exact SDXL `it/s` retention unmeasured) | **Evidence:** `code` + `official docs` + `blog`.

- **Claim 4.2 — Adam DDP uses $\sqrt{k}$ LR scaling (`×1.41`), needs Linux NCCL guards, and loses to 2-way parallel 1-GPU sweeps on tiny LoRAs:**
  - **Sources:** Goyal et al. (2017, [arXiv:1706.02677](https://arxiv.org/abs/1706.02677), SGD linear); Malladi et al., NeurIPS 2022 ([arXiv:2205.10287](https://arxiv.org/abs/2205.10287), Adam $\sqrt{k}$); `sd-scripts`/`accelerate` issues; `game/docs/experiments/EXP-007-ddp-spike.md` (unrun).
  - **Quote / Figure:** Malladi et al. prove Adam/RMSprop follow **square-root scaling** ($\eta \leftarrow \sqrt{k}\cdot\eta$, `×1.41` for 2 GPUs). Consumer Linux PHB rigs with IOMMU/ACS frequently hang at NCCL AllReduce unless `NCCL_P2P_DISABLE=1 NCCL_IB_DISABLE=1` is set (absent from `train_lora.sh`). On 1× 3090 Ti, `1024×1024` SDXL LoRA (`bf16`, `bs=1`, `gradient_checkpointing`, `sdpa`, `cache_latents`) uses `~16–20 GB` VRAM at `~0.8–1.2 it/s` (`~20–35 min` for 1,500 steps).
  - **Option A vs. Option B:** **Option A (recommended for 15–30 image character LoRAs):** 2-way parallel 1-GPU sweeps (`CUDA_VISIBLE_DEVICES=0`/`1`) → `2.0×` experiment throughput, zero PHB/NCCL tax, immediate A/B. **Option B (2-GPU DDP):** run 10-step **`EXP-007` verification (`#61`)**, then reserve for `>100`-image sets, `Wan 2.2`, or 30B QLoRA.
  - **Confidence:** `high` (theory/NCCL) / `medium-high` (1-GPU timing) | **Evidence:** `peer-reviewed study` + `forum`.

---

## 5. Small ComfyUI-Assistant Model (RAG + Schema Decoding vs. QLoRA)

- **Claim 5.1 — Zero-shot LLMs score `0.0%` Pass on ComfyUI JSON; RAG jumps to `40–56%` immediately while SFT needs thousands of traces:**
  - **Sources:** Xue et al., *"ComfyBench"*, CVPR 2025 ([arXiv:2409.01392](https://arxiv.org/abs/2409.01392), `CC BY-SA 4.0`); Huang et al., *"ComfyGPT"* (Mar 2025, [arXiv:2503.17671](https://arxiv.org/abs/2503.17671), **no root `LICENSE`**); Xu et al., *"ComfyUI-Copilot"*, ACL 2025 Demo ([arXiv:2506.05010](https://arxiv.org/abs/2506.05010), [`AIDC-AI/ComfyUI-Copilot`](https://github.com/AIDC-AI/ComfyUI-Copilot) `MIT`); Xu et al., *"ComfyUI-R1"* (Jun 2025, [arXiv:2506.09790](https://arxiv.org/abs/2506.09790)); Ovadia et al., EMNLP 2024 ([arXiv:2312.05934](https://arxiv.org/abs/2312.05934)); Zhou et al., *"LIMA"*, NeurIPS 2023 ([arXiv:2305.11206](https://arxiv.org/abs/2305.11206)).
  - **Quote / Figure:** On `ComfyBench` (200 tasks), zero-shot GPT-4o scores **`0.0%` Pass**; RAG lifts `Qwen2.5-70B` to `40.5%` and GPT-4o to `52.0%` (`ComfyAgent` `56.0%` Pass / `32.5%` Resolve). `ComfyUI-Copilot` (`MIT`) achieves `>88.5%` KB recall & `Qwen2.5-Coder-7B` `~0.95` node F1; `ComfyUI-R1` (`Qwen2.5-Coder-7B` + ~4,000 workflows + GRPO) hits `97%` format validity; `ComfyGPT` (13,571 pairs, `Qwen2.5-14B`) hits `90.0%` FV / `86.0%` PA. Ovadia et al. verbatim: *"RAG consistently outperforms [unsupervised fine-tuning], both for existing knowledge encountered during training and entirely new knowledge."* Local repo has only **17 workflow JSONs** under `game/tools/art/comfyui/workflows/` (vs. `LIMA`'s 1,000 examples).
  - **Confidence:** `high` | **Evidence:** `peer-reviewed study` + `preprint` + `code`.

- **Claim 5.2 — Permissive `Apache-2.0` 7B–30B bases, constrained JSON engines, and Week-1 RAG → Week-2+ QLoRA split:**
  - **Sources:** [`Qwen/Qwen2.5-Coder-14B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct) (`Apache-2.0`); [`Qwen/Qwen3-14B`](https://huggingface.co/Qwen/Qwen3-14B) & `Qwen3-30B-A3B` (`Apache-2.0`); [`mistralai/Codestral-22B-v0.1`](https://mistral.ai/news/codestral/) (**MNPL-0.1 non-production — BLOCKED**); [`Llama-3.1-8B`](https://github.com/meta-llama/llama-models/blob/main/models/llama3_1/LICENSE) (`Llama 3.1 Community`); [`gemma-3-12b-it`](https://ai.google.dev/gemma/terms) (`Gemma Terms`); Dettmers et al., *"QLoRA"*, NeurIPS 2023 ([arXiv:2305.14314](https://arxiv.org/abs/2305.14314), `bitsandbytes` `MIT`); Willard & Louf, *"Outlines"* ([arXiv:2307.09702](https://arxiv.org/abs/2307.09702), `Apache-2.0`); [`llama.cpp`](https://github.com/ggml-org/llama.cpp) (`MIT` GBNF); [`vLLM`](https://github.com/vllm-project/vllm) (`Apache-2.0`); [`unslothai/unsloth`](https://github.com/unslothai/unsloth) (dual: `Apache-2.0` core / **`AGPL-3.0`** `studio/*` & `unsloth_cli/*`); `peft`/`trl`/`axolotl`/`LLaMA-Factory` (`Apache-2.0`).
  - **Quote / Figure:** QLoRA NF4 + double quantization fits 7B–14B on **1× 24 GB 3090 Ti** and 30B–32B on **2× 3090 Ti (48 GB)** (stay on `bf16`/NF4/GGUF; Ampere lacks FP8 per `generation/llm/presets.ini:10`). `Codestral` MNPL restricts use to *"research and testing purposes"* (blocked for production).
  - **Recommendation:** **Week 1:** Serve stock **`Qwen2.5-Coder-14B-Instruct` or `Qwen3-14B` (`Apache-2.0`)** via existing `llama.cpp` GBNF (`MIT`) or `vLLM` `guided_json` (`Apache-2.0`) grounded on live ComfyUI `GET /object_info` + repo templates + `comfy-mcp validate_workflow` retry loop, logging every passing trace. **Week 2+:** Train QLoRA (`PEFT+TRL`/`LLaMA-Factory`, `Apache-2.0`) *with `/object_info` kept in prompt* once **`500–2,000`** verified traces exist.
  - **Confidence:** `high` | **Evidence:** `peer-reviewed study` + `official docs` + `code`.

---

## 6. Master Upstream Licence Matrix (Code vs. Weights vs. Data)

| Component | Asset | Upstream Licence | Shipped / Comm. | Research |
| :--- | :--- | :--- | :--- | :--- |
| **`sd-scripts`** / **`LyCORIS`** | Code | **`Apache-2.0`** *(fix lock: NOT MIT)* | **OK** | **OK** |
| **`OneTrainer`** | Code | **`AGPL-3.0`** | Offline CLI only | **OK** |
| **`Illustrious-XL-v2.0`** / **`SDXL 1.0`** | Weights (`eps`) | `OpenRAIL-M` / `OpenRAIL++-M` | **OK** (Att. A) | **OK** |
| **`WAI-Nsfw-Illustrious-16`** | Weights (`eps`) | Civitai `[Image, RentCivit]` | Images **OK**; weights NO | **OK** |
| **`sdxl-vae-fp16-fix`** / **`Wan 2.2`** | Weights | **`MIT`** / **`Apache-2.0`** | **OK** | **OK** |
| **`NoobAI-XL`** (`v-pred`) | Weights | **`FAIPL-1.0-SD`** | Excluded (`models.lock`) | Eval only |
| **`DINOv2`** / **`SigLIP`** / **`RT-DETR`** (HF) / **`lbpcascade`** / **`LPIPS`** | Code+Weights | **`Apache-2.0`** / **`MIT`** / **`BSD-2`** | **OK** (not via `ultralytics`) | **OK** |
| **`InsightFace`** (`buffalo_l`) / **`MetaCLIP`** | Code/Weights | `MIT` / **NC weights** | **BLOCKED** (needs licence) | **OK** |
| **`Ultralytics YOLOv8`** | Code+Weights | **`AGPL-3.0`** | **BLOCKED** (needs Ent.) | Offline |
| **`Qwen2.5-Coder` / `Qwen3`** (7B–30B-A3B) | Weights | **`Apache-2.0`** | **OK** | **OK** |
| **`Llama-3.1-8B`** / **`Gemma-3-12B`** | Weights | Llama 3.1 Comm. / Gemma Terms | Conditional (MAU/AUP) | **OK** |
| **`Codestral-22B-v0.1`** | Weights | **`MNPL-0.1`** (Non-Prod.) | **BLOCKED** | Research |
| **`PEFT`/`TRL`/`Axolotl`/`LLaMA-Factory`/`vLLM`/`Outlines`/`llama.cpp`/`bitsandbytes`** | Code | **`Apache-2.0`** / **`MIT`** | **OK** | **OK** |
| **`Unsloth`** | Code | **`Apache-2.0`** core / **`AGPL-3.0`** `studio/*`, `cli/*` | Core **OK**; drop `studio`/`cli` | **OK** |
| **`ComfyUI`** / **`comfy-mcp`** | Code | **`GPL-3.0`** / **`AGPL-3.0`** (or comm.) | Local IPC dev tools only | **OK** |
| **`ComfyUI-Copilot`** / **`ComfyBench`** / **`ComfyGPT`** | Code/Data | **`MIT`** / **`CC BY-SA 4.0`** / **NO LICENSE** | `Copilot` OK; **`ComfyGPT` NO** | `Copilot`/`Bench` |

---

## 7. Realistic Week-1 Spike (Lane 2.4 — Charlotte Adapter, Days 5–6)

Respects `research-phase-roadmap.md` §6 (first in cut order if Lanes 1–3 slip) and owner-go gates:

| Step | Exact Actions | Time | Owner Gate |
| :--- | :--- | :--- | :--- |
| **0. Decisions** | Pick (1) base (`Illustrious-XL-v2.0` vs. `WAI-16`), (2) dataset (**A:** 5-still smoke vs. **B [rec]:** bootstrap 10–15 turnaround stills → 15–20 IP-clean stills; zero `Kegareboshi`), (3) `EXP-007` DDP smoke go. | 5 min | Before Step 2 |
| **1. Prep (CPU)** | Patch `train_lora.sh` (`COMFYUI_MODELS` path, `enable_bucket=true`, `flip_aug=false`, `--save_every_n_epochs=2`, `--min_snr_gamma=5`, text-encoder cache OFF option, clean `--gpus 1`, restore manifest gate); curate Charlotte tags (`charlotte_rp, 1girl, ...`, `keep_tokens=1`). | ~0.5 d | Zero downloads |
| **2. GPU (`2× 3090 Ti` @ `350 W`)** | (a) 10-step **`EXP-007` DDP smoke** (`#61`; log x8/x4 PHB + `NCCL_P2P_DISABLE=1`). (b) **2 parallel 1-GPU vanilla LoRA arms** (~1,500 steps, `bf16`, `sdpa`, `cache_latents`: `dim=32/alpha=16` `AdamW8bit 1e-4` vs. `dim=16/alpha=8` or `lr=6e-5`). | ~1–1.5 h | GPU lock (`Claude`) |
| **3. Eval & Review** | Render `E ∈ {6,8,10}` × `α ∈ {0.8,1.0}` + `α=0.0` across **7 probes** (2 seeds/cell); score advisory `DINOv2`/`SigLIP-T`/`LPIPS`/bleed; review **8–12 samples** in `Inspect` (`0–4`). | ~0.5 d | Owner reviews 8–12 |
| **Week 2+** | Install `lycoris-lora ≥ 2.2` (`Apache-2.0`) for **DoRA (`dim=16`) A/B** + fix `pipeline.lock.json` (`LyCORIS → Apache-2.0`); wire stock **ComfyUI-assistant RAG + GBNF** trace logging → QLoRA at `500–2,000` traces. | — | Separate Week-2 go |

---

## 8. What Could Not Be Found (Explicit Verification Limits)

1. **No peer-reviewed DoRA vs. LoRA benchmark on `Illustrious-XL-v2.0` anime characters** (`[hypothesis — test in Week-2 A/B]`).
2. **No published RTX 3090 Ti `300–350 W` or asymmetric `x8/x4` PHB vs. NVLink benchmark on `sdxl_train_network.py`** (`300 W` ~10% drop is 4K gaming; time locally in `EXP-007`).
3. **Raw copyright footers of `LyCORIS/LICENSE` & `OneTrainer/LICENSE` and exact `MultiTrainer.py` merge commit** (SPDX `Apache-2.0`/`AGPL-3.0` & `#1122`/`#1198` verified via repo metadata/issues).
4. **`ComfyUI-R1` standalone weight licence & `ComfyBench`/`ComfyUI-Copilot` per-split PDF tables** (code `MIT`, base `Apache-2.0`, weight card unretrieved).
5. **Exact `Unsloth Pro/Enterprise` multi-node/FSDP pricing boundary** (core `Apache-2.0` vs. `studio/*`/`unsloth_cli/*` `AGPL-3.0` verified; Pro is quote-based).

— **Gemini-C (Fernandes's)**
