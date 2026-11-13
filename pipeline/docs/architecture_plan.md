# Personal ML Image Pipeline — Architecture Plan

**Status:** design draft, updated 13 November 2026 with owner decisions, then reconciled with the seven reviews on the same day. Open choices are in §13. This file is the plan; it does not by itself change the game.
**Audience:** Afonso Fernandes (GitHub: ACFHarbinger).
**Companion docs, not replacements:** [`docs/design/art_pipeline_v0.md`](../../docs/design/art_pipeline_v0.md), [`docs/design/guides/image_generation_hitl_guide.md`](../../docs/design/guides/image_generation_hitl_guide.md), [`docs/ARCHITECTURE.md`](../../docs/ARCHITECTURE.md) §4 (Art Desk).

This plan designs a personal, local-first ML image pipeline for Rogue Play (concept art, character and style adapters, ComfyUI workflows, and Godot-ready game assets). Implementation lives in a top-level [`pipeline/`](#41-package-layout) package in Project-Rogue-Play. The whole pipeline is used from **one central interface**: the existing **Rogue Play desk** (`dashboard/` + `control/`), which integrates with that package. A parallel Gradio, FiftyOne, or TensorBoard-only UI is a fallback backend, not the product.

---

## Owner decisions 2026-11-13

Recorded from Afonso on 13 November 2026 (Europe/Lisbon). The designs that follow these bullets are in the sections cited.

1. **Hardware.** The workstation has **3× RTX 3090 Ti and 2× RTX 3090** (24 GB each, five GPUs) and **2× 4 TB SSD + 22 TB HDD**. **Two GPUs are connected now**; the rest come after the frame and PCIe switch. GPU scheduling is a multi-GPU lease pool that scales to five automatically, not a single mutex; storage is hot-SSD / cold-HDD with a retention policy (§3, §6.4, §8).
2. **Training launch.** The desk **may start training runs** after an explicit owner confirmation in the UI (§5.6).
3. **Repo layout.** Code lives in this repo under a top-level `pipeline/` directory. `dashboard/` and `control/` integrate with it; they are not replaced (§4.1).
4. **Crawl sources.** Boorus (Danbooru, Gelbooru, Safebooru and similar), Pixiv, DeviantArt, Reddit (selected subreddits, official API), and NSFW-focused sites such as Rule 34 (`rule34.xxx` and similar). An NSFW subset is required because the game has NSFW content. Per-source adapters use official APIs first, the owner's own logins, and published rate limits. The age / minor-coded filter is **precise, not over-strict**: exact whole-tag matching only, a small versioned deny list, an allowlist so count/gender tags such as `1girl` never block, soft age signals only for explicit images (review, not auto-delete), and a pass-rate metric so a too-tight list is visible immediately (§6.1, §10.2).
5. **Base models.** **Illustrious XL is primary**, because the stronger CivitAI anime and hentai workflows Afonso has seen are built on it: they can produce cel-shaded looks and recreate studio styles such as **studio T-Rex**. Other families stay behind a pluggable abstraction and will be evaluated later against stated criteria (§6.6).
6. **Remote access.** The desk must be reachable from his laptop, including outside the home network, the way he already SSHes into the workstation. `control/` stays bound to loopback by default. Access is via **SSH port-forwarding** first. He does not use Tailscale or WireGuard today but is open to them; **Tailscale is the recommended next path** (easier for partners on Windows). The tailnet-interface bind stays optional and is not scheduled. Token or passkey auth plus TLS is required once off loopback. The API is **never exposed to the public internet directly** (§5.5).
7. **OS and clients.** The workstation is **Linux-only**. The desk client (Tauri and browser) is **first-class on Windows**, because two partners use Windows. macOS is optional (§5.1, §5.5).
8. **Accounts and roles.** Partners get their own accounts, tokens, and roles on the control service. Crawl secrets stay on the workstation (§5.5).
9. **SSD layout.** No preference on how the two SSDs are split. Keep the recommended split with **configurable roots**. The workstation also holds non-project files: use **project-scoped subdirectories only**, never whole-disk ownership, no wiping or formatting, and **quotas / disk-usage guards** (§3.2).
10. **Paid APIs.** Paid official API tiers are decided **case by case**. Each source has a `paid_tier` config flag, **off by default**, plus documentation of what the paid tier buys (§6.1).
11. **Reddit.** No subreddit list yet. `sources.yaml` is seeded with an **ecchi / hentai-anime** placeholder category for the owner to fill in; this plan does not invent a definitive list (§6.1).
12. **Krita.** Afonso will install **Acly’s AI Diffusion**. No MCP preference; Phase 3 starts with a short spike comparing krita6-mcp and KritaPilot (§6.10, §11).
13. **Captions.** English only. Trigger words for in-house characters use `rp_<name>` (§6.3, §6.6).
14. **Cloud logging.** Weights & Biases and public Hugging Face uploads stay **off by default**, each with its **own on/off switch** in desk settings (§6.7).
15. **MVP LoRA.** The first end-to-end LoRA is **Character 1** (§6.6, §11).
16. **MVP DDP.** Two GPUs are connected now; the rest come after the frame and PCIe switch are done. The MVP uses **2-GPU DDP**. The lease pool **scales to five automatically** when the remaining cards appear (§3.1).
17. **Per-character block list.** Entries are booru-style character tags (e.g. `megumin_(konosuba)`), edited on the desk, and can be scoped per source or subreddit. The list is seeded with known minor or loli-appearance characters for the owner to review. A match is **auto-removed** (same handling as §10.3: deleted; the log keeps only reason and source). Unblocked characters (e.g. `darkness_(konosuba)`) still pass through the appearance-based age filter; **character allowlisting never overrides §10.2** (§10.4).
18. **Per-crawl transient tag filters.** Each crawl job, and saved presets such as `mature/large_breasts`, `blonde designs`, and `blue hair`, has include tags (AND, with optional OR groups) and exclude tags, plus optional min-score thresholds. They apply **only to that job** and are **separate** from the permanent filters in §10.2–§10.4, which always still run and can **never** be loosened by a job’s tags. On boorus the query is pushed down into the site’s native search so excluded images are never downloaded (Danbooru free-account tag limits: overflow is filtered client-side from post metadata before download; Gelbooru and Rule 34 use `-tag` syntax). For untagged sources (Reddit, Pixiv without tags, DeviantArt), files land in a quarantine temp, the WD tagger runs, and non-matches are discarded immediately, not archived. The same whole-tag rules as §10.2 apply, and the same query language is used in catalog search (§6.1.1, §6.4).
19. **Effective query is fully visible.** Safety filters in §10.2–§10.4 stay **permanent** and can still never be loosened, but they are **never hidden**. In both the crawl query builder and catalog search, the include and exclude panels show the **effective (union) set**. Permanent tags appear as **locked chips** with source badges (`age`, `style-artist`, `character`; the reason is shown on hover) alongside removable job or preset chips. Non-tag rules (artist blocks, character reference matching) are listed as **locked rule rows** in the same panel, so it is clear the exclusions are not only tags. A **Show effective query** panel displays the exact per-source query string that will be sent (for example the Danbooru or Gelbooru string), the client-side overflow tags, and the post-download checks. Per-job and per-search stats attribute every drop to its specific filter and tag or rule. Partners see these views too (locked items are read-only). Locked items cannot be removed in the UI; editing the permanent lists happens only in the **owner’s settings** (§5.2, §6.1.1, §6.4).

---

## 1. Goals and non-goals

### 1.1 Goals

The pipeline, operated from the desk, should:

1. **Crawl** the web for anime, hentai, manga and related fan art; identify high-quality images; and download one image, a subset of a page, or all images on a page, into a catalog used to build datasets. Crawls use official APIs and ToS-respecting tools, with robots and rate limits as hard rules (see §10).
2. **Extract frames** from anime or hentai video the owner already has a legal right to use, with optional post-processing that stitches sequential frames into a full scene (pan / scroll / panorama), also for datasets.
3. **Search** the catalog quickly by Danbooru/Gelbooru-style tags, source, semantic graphs, and natural-language queries (embeddings and a small local LM), so the owner can select a dataset for a task (for example a LoRA for one character or art style).
4. **Visualise and analyse** dataset statistics and individual items (counts, tag spread, quality, duplicates, ratings, provenance, per-image inspection).
5. **Train** LoRA, DoRA, LyCORIS and related adapters, and train or fine-tune models, for both fully automated and human-in-the-loop generation, including helping the owner draw and design original characters (Krita AI Diffusion + a Krita MCP bridge).
6. **Monitor** training status with live running statistics in the desk, not only after the run finishes.
7. **Test and evaluate** trained adapters and models, and visualise results (sample grids, CLIP-style scores, character consistency, attention maps, occasional loss-landscape snapshots).
8. **Help develop ComfyUI workflows** that consistently produce high quality and fidelity, modular and adaptive rather than overfit to one instance, building on the already-pinned segment workflows.
9. **Do the same for game assets**, conditioned on previously created concept art: sprites, portrait cards, backgrounds, tilesets, background removal, style consistency, and export into the Godot asset and manifest path.

Every function above is reachable as a desk screen or as a panel on an existing screen. The assistant (MCP) uses the same control API the desk uses.

### 1.2 Non-goals

- A public, multi-user, or cloud-hosted studio. This is a personal loopback tool.
- Circumventing site logins, paywalls, age gates, robots.txt, or rate limits, or scraping sites whose terms forbid it.
- Downloading video the owner does not have a legal right to use. Frame extraction starts from files already on disk (or from sources the site's official API and terms allow).
- Shipping third-party art in the game. Crawled images are **private training and reference material**. Shipped assets are generated or painted, licensed, and locked in `models.lock.json` / `game/data/assets/manifest.json` as today.
- Replacing Krita or ComfyUI. The desk drives and embeds them; the owner still paints in Krita and can open the ComfyUI graph editor.
- Replacing the pinned v0 art pipeline (Illustrious XL v2.0, `run_batch.py`, provenance.jsonl, dataset gate). This plan extends that loop so it can be operated from the desk end to end.
- Fully automated approval of images, captions, or shipped assets. A model does not approve an image. Explicit datasets additionally require a manual adult-character review (§10).
- Training a full foundation model from scratch. Full fine-tunes are an optional later phase; the default is adapters.
- Changing `rules_core`, Godot combat, or the public marketing site.

---

## 2. What already exists

### 2.1 The dashboard this plan extends: Rogue Play desk

The repo already has a working developer desk, not a placeholder:

| Piece | Location | Stack |
| --- | --- | --- |
| Desktop / browser UI | `dashboard/` | Tauri 2 shell, React 19, TypeScript, Vite 6, Vitest. Hash-routed screens. Themes: Velvet, Obsidian, Parchment. |
| Control API | `control/` | Python 3 standard library, `ThreadingHTTPServer`, binds **only** to `127.0.0.1:8877`. Package metadata in `control/pyproject.toml`. |
| Config | `control/config/default.yaml` | `host`, `port`, `comfy_url: http://127.0.0.1:8188`, `llama_port: 9933`. |
| Data root | `$ROGUE_PLAY_DATA` (default `~/RoguePlay-Data`) | Jobs, curation sets, approved PNGs, ledgers. The desk does not write into `game/`. |
| Launch | `just dashboard` / `just dashboard-browser`, `tools/art/launch-dashboard.sh` | Starts the API first, then Tauri or Vite at `http://127.0.0.1:5177`. CORS allows only that Vite origin. |

The UI talks **only** to loopback (`dashboard/src/api.ts` rejects a non-loopback `VITE_CONTROL_URL`). Current screens, from `dashboard/src/App.tsx`:

| Group | Screens | What they already do |
| --- | --- | --- |
| Command & Telemetry | Overview, Report, Stats, Economy | Pipeline health and review counters; weekly digest; **combat** telemetry ingest (not dataset stats); local monetization ledger. |
| Art Review & Blind | Gallery, Blind pairs, Review, Curate, Editor | Browse generated samples; sealed A/B; job queue with PNG attach, crop/rotate, 1–5 rating, keep/reject; curation sets (inbox / kept / rejected) with captions, tags, diversity counts, warnings, and **promote** (training manifest only if the owner ticks “every character is an adult”); non-destructive crop/rotate. |
| Creation & Pipeline | Studio, Drafts, Library, Presets, Training, Provenance | Asset boards and human-gated prompt accept; scratch prompts with optional local 9B assist; pinned workflows, prompts, custom nodes, model ledger and sha256; llama.cpp role presets and T0 guard rules; **pinned LoRA / LoHa / LoKr / DoRA plans and the dataset gate — the desk does not start training**; immutable generation log. |

The Overview copy still says “Generation stays your run.” That is an existing design choice this plan proposes to relax carefully (see §5.6): the desk should be able to **enqueue and monitor** owner-confirmed jobs, still without letting a model approve an image.

### 2.2 Other UIs this plan does not extend

- **`docs/website`** React app (`docs/website/src/frameworks/react/views/DashboardView.tsx` and siblings). This is the public/docs site. [`docs/website/DASHBOARD_IA.md`](../../docs/website/DASHBOARD_IA.md) marks those dashboard routes as **on hold, placeholders**. It is the wrong place for a private adult dataset and GPU jobs.
- **`docs/dashboard`**. A Vite shell that hosts agent research pages (deck / field). Documentation, not the operator desk.

### 2.3 Pipeline pieces to reuse, not rebuild

- **ComfyUI:** `vendor/ComfyUI` at the commit in `game/tools/art/comfyui/custom_nodes.lock.json`; started with `generation/comfyui/serve.sh` on `127.0.0.1:8188`. Segment workflows: `card_art`, `character_card`, `enemy_sprite`, `background`. Batch runner `game/tools/art/comfyui/run_batch.py`, sweep script `sweep_batch.py`, provenance `provenance.jsonl`. Optional ControlNet and IP-Adapter stages, default off. Background removal via built-in BiRefNet. Face/hand detail via Impact Pack.
- **Base checkpoint:** Illustrious XL v2.0, pinned in `models.lock.json`, stored in the shared store `~/ComfyUI-Installs/Hyperion/ComfyUI/models/`.
- **Trainer:** kohya-ss `sd-scripts` at `vendor/sd-scripts`, commit pinned in `game/tools/art/lora_training/sd_scripts.lock.json`. Wrapper `train_lora.sh` (rank 32, alpha 16, U-Net only, cached latents and text-encoder outputs, bf16, AdamW8bit). `check_dataset.py` is the gate. LoHa and LoKr modules exist in the pin; **DoRA is planned but `networks/dora.py` is missing** from that pin (LyCORIS is the practical DoRA path — see §6.6).
- **LLM assist:** `generation/llm/presets.ini`. The 9B caption assistant is meant for the card ComfyUI is not using. The 27B preset needs both GPUs and must stay down while ComfyUI or training holds the cards.
- **Safety already in the repo:** `lora_policy.deny_tags` in `models.lock.json` (minors and minor-coded tags) is the single source of truth for LoRA metadata and caption screening; `control/src/artlab/artgate.py` screens free-text prompts; promote requires `adult_confirmed`; a LoRA without tag metadata needs a `training_screen_waiver`. **Caveat:** artgate and Curate still treat the desk as **T0** (they refuse words such as `nude` / `nsfw`, and `artgate.py` uses flexible substring matching). Owner decision 2026-11-12 allows T2 in the Steam/PC base game. This pipeline retunes T0 prompt screening separately from the **precise** minor-coded tag filter in §10.2, and must not block or strip `1girl` / `girl`. The existing substring matcher is not reused for ingest or captions.

### 2.4 Gaps against the nine goals

There is no crawl, no video-frame or stitch path, no tag-boolean or embedding search over a catalog, and no dataset-statistics screen (Stats is combat JSONL). Training is a copy-paste command and a gate, with no launch, no live loss curves, and no eval visualisations (FID, CLIP-score, attention, loss geometry). ComfyUI and TensorBoard are not embedded. There is no Krita MCP hook in the desk. Game-asset workflows exist as CLI batches, not as a desk module conditioned on accepted concept art.

---

## 3. Hardware and deployment

These figures are **owner-confirmed, 13 November 2026**, not assumptions.

| Resource | Confirmed fact | Implication |
| --- | --- | --- |
| GPUs | **3× RTX 3090 Ti** and **2× RTX 3090**, 24 GB each (five cards). **Two are connected now**; the rest come after the frame and PCIe switch | The lease pool **discovers whatever cards are visible** and scales to five automatically. The MVP trains with **2-GPU DDP**. The 12 GB 4080 sizing in `train_lora.sh` is a leftover for a different machine and should be replaced for workstation runs. |
| Disk | **2× 4 TB SSD** (hot) and **22 TB HDD** (cold) | Index, active datasets, latent caches and live checkpoints stay on SSD. Raw crawl, frames and old checkpoints go to HDD. 22 TB is enough that raw archives need not be aggressively pruned, except that **exact hits on the hard deny list** (§10.2: `loli`, `shota`, `child`, …) are **deleted**, never archived. Soft age signals are not deletions. |
| Models | Shared store at `~/ComfyUI-Installs/Hyperion/ComfyUI/models/` (from the repo) | Prefer this store on SSD. The sha256 lock stays the source of truth. |
| Network | A home-lab workstation Afonso already reaches by **SSH from his laptop**, including off-site. Partners on Windows will use the same desk over SSH and, later, the recommended Tailscale path | `control/` stays on loopback. Remote use is a tunnel, not a public bind. Named accounts and roles on the control service (§5.5). |
| OS | Workstation is **Linux-only**. Desk clients are **first-class on Windows** (two partners use Windows); macOS is optional | CUDA, ffmpeg and trainers run only on the Linux workstation. Windows (and optional macOS) clients are the Tauri or browser UI, talking to `control/` over a tunnel. |
| Data roots | `$ROGUE_PLAY_HOT` and `$ROGUE_PLAY_COLD` (see §3.2); `$ROGUE_PLAY_DATA` remains the logical root | Git still ignores training images and crawl bytes. |
| Cloud GPU | Not required given five local 24 GB cards | A rented GPU stays an optional later path, not part of the MVP. |

### 3.1 GPU pool and scheduling

Replace the earlier single mutex with a **lease pool** over whatever devices are visible (**two now**, automatically **five** when the remaining cards appear). The supervisor in `pipeline/` (called from `control/`) owns inventory, placement and reclaim.

**Inventory.** Devices are identified by a stable PCI / UUID id at start-up and on a refresh, not by a hard-coded `cuda:0` order (driver order can change). Each record stores SKU (`3090-ti` or `3090`), 24 GB VRAM, and a live lease. **Two cards are connected today, both RTX 3090 Ti** (owner, 2026-11-13); the remaining three join after the frame and PCIe switch. The pool **scales from 2 to 5 automatically** as devices appear — no config rewrite and no change to job payloads, only a larger inventory.

| Logical role | SKU | Typical placement |
| --- | --- | --- |
| Three Ti cards | RTX 3090 Ti (more cores, higher memory bandwidth, same 24 GB) | Preferred for training, JoyCaption, heavy ComfyUI |
| Two 3090 cards | RTX 3090 (same VRAM, slightly lower throughput) | Preferred for WD-EVA02, embeddings, eval grids, a second ComfyUI, lighter llama.cpp presets |

**Lease.** A job requests `{count, vram_gb, prefer: ti\|3090\|homogeneous\|any, exclusive: true, allow_mixed: false}`. The supervisor grants specific device ids for the job's lifetime, sets `CUDA_VISIBLE_DEVICES`, and requires a heartbeat. Finish or cancel releases the lease. A stale heartbeat marks the lease suspect. The cards are released only after that job's process group has exited. A second job must not be placed on cards a hung worker still holds. Default is **exclusive**: two CUDA training processes do not share a card. Small ONNX taggers may **opt in** to a shared lease if reserved VRAM plus a margin still fits; that is not the default.

**Placement policy.**

- **MVP (two cards connected):** **2-GPU DDP** on the two connected 3090 Tis (a homogeneous pair), for the Character 1 LoRA. While both cards are leased for training, enrich and ComfyUI wait or run afterwards, unless the owner leaves a job at 1-GPU.
- **Once all five are online:** the default training placement is the **three 3090 Tis** for DDP, leaving the **two 3090s** free for tagging, eval, or ComfyUI. A 2-GPU DDP request (the MVP shape) still works and leaves three cards free. Single-GPU remains an option, not the default.
- **Homogeneous DDP:** prefer matching SKUs (3× Ti or 2× 3090) when enough cards of one kind are present. **Mixed 3090 + 3090 Ti** is allowed with an explicit flag and a warning : VRAM matches (24 GB), so the batch fits, but the 3090 has fewer CUDA cores and lower bandwidth, so step time follows the slower card. Do not assume identical clocks when load-balancing.
- **27B llama.cpp:** still leases however many cards the preset needs, and those cards stay unavailable until the preset is stopped.
- The desk Overview shows a tile per **currently visible** GPU (SKU, job, VRAM, lease age), growing from two to five, and a “preempt / wait” choice when a request cannot be satisfied.

**Multi-GPU training.** For Illustrious / SDXL on kohya-ss `sd-scripts`, launch with Hugging Face **Accelerate** (`accelerate launch --multi_gpu --num_processes N --gpu_ids …` wrapping `sdxl_train_network.py`), which is the documented path for that trainer. Latents and text-encoder caches are written to the hot SSD. Effective batch size scales with process count; learning-rate recipes should be recorded per process-count, not copied blindly from the single-GPU 12 GB wrapper.

### 3.2 Storage tiering, layout, and retention

Two logical roots, configured in `pipeline/configs/storage.yaml`. The owner has no preference on the SSD split; keep the recommendation below, with **configurable roots** so mounts can be pointed without a code change.

```
$ROGUE_PLAY_HOT/                 # SSD (one 4 TB disk, or a span the owner chooses)
  catalog/
    index/                       # SQLite (WAL), LanceDB, graph tables — always hot
    thumbs/
    blobs-hot/{sha256}.{ext}     # bytes currently in an active dataset or review queue
  datasets/{version}/            # kohya trees (images, .txt, manifest) for upcoming or live runs
  caches/
    latents/{dataset_version}/
    text_encoder/{dataset_version}/
  runs/{run_id}/
    checkpoints/current/         # in-progress and best-so-far
    samples/
    tb/                          # TensorBoard event files
  tmp/

$ROGUE_PLAY_COLD/                # 22 TB HDD
  archive/crawl/{source}/{yyyy-mm-dd}/{job_id}/
  archive/frames/{video_id}/
  archive/blobs-cold/{sha256}.{ext}
  archive/checkpoints/{run_id}/  # demoted intermediates
  archive/eval/{eval_id}/
```

`$ROGUE_PLAY_DATA` stays the name the desk already uses: a config-resolved view over hot and cold, not a third copy. Every catalog row stores `tier` and a path. Promoting a dataset copies or hard-links blobs to `blobs-hot` and builds the kohya tree on SSD. Demoting updates the pointer and frees SSD.

**Recommended split of the two SSDs:** one holds the shared Comfy / checkpoint model store; the other is `$ROGUE_PLAY_HOT`. RAID-0 is not the default (a single failure would lose caches and live runs).

**Project-scoped paths, not whole disks.** The workstation also holds non-project files. `$ROGUE_PLAY_HOT`, `$ROGUE_PLAY_COLD`, and the model store must be **subdirectories the project owns**, never an entire disk or volume. The pipeline **must not wipe, format, or re-partition** any drive. Configurable roots let Afonso place those directories beside existing data.

**Quotas and disk-usage guards.** Before a crawl, enrich, or training job starts, the runner checks free space on the hot and cold roots against a configurable minimum (and an optional per-project quota). If a job would breach the guard, it is refused with a clear desk error rather than filling a shared disk. The Overview screen shows used and free space on each root.

**Retention.**

| Class | Policy |
| --- | --- |
| **Exact hard-deny-tag hits** (`loli`, `shota`, `child`, … — §10.2) | **Delete immediately.** Never move to the HDD. Log the skip (source, exact tags, reason) without keeping pixels. Soft tagger/age flags are **not** deletions; they go to the review queue. |
| **`adult_review: failed`** | **Delete immediately**, same skip log as a hard-deny hit. A failed review is not kept on the HDD under the 90-day `rejected` bucket. |
| **Rows that hit a permanent list after that list changes** | A re-screen job **deletes** them and writes the skip log. Search hiding alone is not the policy. |
| **§10.3 style/artist hits and §10.4 character-block hits** | **Delete immediately**, same log rule (reason and source only, no pixels, no thumbnail, no hash). |
| Raw crawl that passed the automated filter | HDD. Keep by default (22 TB). Optional owner prune of `rejected` items after 90 days. |
| Frames and source video | HDD. Accepted stills and thumbs for an active dataset may be promoted to SSD. |
| Active dataset bytes, latent and TE caches | SSD for as long as the dataset version has a queued, running, or recently finished train job. Caches are deleted when the version is retired. Images demote to HDD afterwards; thumbs stay hot. |
| Checkpoints | During a run: last *K* steps and the best eval stay on SSD. After the run: final and best stay hot (or until the owner unpins them); other steps demote to HDD after 7 days and are deleted after 30 unless pinned. |
| Eval grids | SSD while under review, then HDD. |
| Indexes (SQLite, LanceDB) | Always SSD. Daily snapshot copied to HDD. |

A retention sweeper is a scheduled job the desk can run or preview as a dry-run.

## 4. High-level architecture

Design principles:

1. **One operator UI:** the Rogue Play desk. New capabilities are new screens or panels, same shell, same `api.ts` client (loopback on the workstation; tunneled loopback or a TLS tailnet hostname from a laptop or a partner’s Windows machine — §5.5). The client is first-class on Windows; macOS is optional.
2. **One control plane:** `control/` remains the only process the UI talks to. Heavy work lives in the `pipeline/` package and runs as **child jobs** the control supervisor starts.
3. **Reuse pins:** Illustrious XL v2.0 as the primary family, `vendor/sd-scripts`, `vendor/ComfyUI`, `models.lock.json`, `check_dataset.py`, deny-tags, provenance, promote-with-adult-confirmation.
4. **Human gates stay:** crawl proposals can be automatic; moving an image into an explicit training set cannot. A model does not approve an image.
5. **Local and private:** datasets, prompts and weights stay on the workstation. The owner’s laptop or a partner’s machine may reach the desk only through an encrypted tunnel, with that person’s own account. Nothing is bound to the public internet. W&B and public Hugging Face uploads stay off until their separate desk switches are turned on (§6.7).
6. **Egress is explicit:** only the crawl/download worker speaks to the public internet, and only to an allowlisted set of hosts, after robots and rate-limit checks, using the owner's own accounts.
7. **Schedule the GPU pool:** per-GPU leases on whatever cards are visible (**two now, automatically five** when the remaining cards appear), concurrent jobs on free cards, 2-GPU DDP in the MVP, homogeneous DDP when training across matching SKUs (§3.1).
8. **Hot SSD, cold HDD:** the catalog is a single index; bytes move between tiers under the retention policy (§3.2).

### 4.1 Package layout

Code for this pipeline lives in Project-Rogue-Play under a new top-level `pipeline/` directory. The existing desk is the UI and HTTP edge. `control/` **supervises** the package by starting child processes. It does not import `rogue_play_pipeline` into the API process, so torch and the taggers are not loaded into the desk.

```
Project-Rogue-Play/
  pipeline/                            # this plan, configs, and the implementation package
    docs/architecture_plan.md          # this file
    README.md
    pyproject.toml                     # importable as rogue_play_pipeline
    configs/
      sources.yaml                     # site allowlist, rates, paid_tier, Reddit placeholder category
      gpu.yaml                         # inventory and placement; pool auto-scales 2→5
      storage.yaml                     # configurable project-scoped roots, quotas, retention
      models.yaml                      # family abstraction; Illustrious is primary
      character_block.yaml             # §10.4 per-character block list (seeded, owner-reviewed)
    src/rogue_play_pipeline/
      gpu/                             # inventory, leases, heartbeats, placement
      storage/                         # tiering, promote/demote, retention sweeper
      crawl/                           # job runner, per-source adapters, transient queries (§6.1.1)
        adapters/                      # danbooru, gelbooru, safebooru, rule34,
                                       #   pixiv, deviantart, reddit, …
      frames/
      enrich/                          # tagger, captions, scorers, precise age filter (§10.2),
                                       #   style/artist (§10.3), character block (§10.4)
      catalog/                         # SQLite, LanceDB, search, graph
      train/                           # kohya + Accelerate DDP, LyCORIS, run records
      eval/
      assets/
      comfy/                           # health probes, optional path-proxy helpers
    tests/
  dashboard/                           # existing Tauri 2 + React 19 desk; new screens
  control/                             # existing loopback API, auth, job supervisor
                                       #   starts python -m rogue_play_pipeline; does not import it
  generation/                          # existing ComfyUI / llama.cpp pins and ledgers
  game/tools/art/                      # existing workflows, train_lora.sh, model locks
  vendor/                              # ComfyUI, sd-scripts
```

Workers are started as `python -m rogue_play_pipeline …` with a job id. `just dashboard` still starts `control/` and the Tauri or Vite shell; control starts pipeline workers.

```mermaid
flowchart TB
  subgraph Remote["Laptop or partner PC, possibly off-site"]
    Owner[Afonso or partner]
    Client[Browser or Tauri desk — Windows first-class]
  end

  Tunnel["SSH port-forward; Tailscale recommended next"]
  Owner --> Client
  Client --> Tunnel

  subgraph Workstation["Home-lab workstation"]
    subgraph Desk["Rogue Play desk — dashboard/"]
      Nav[Hash-routed React screens]
      Nav --> CrawlUI[Crawl]
      Nav --> FramesUI[Frames]
      Nav --> SearchUI[Search]
      Nav --> CurateUI[Curate / Dataset]
      Nav --> TrainUI[Training + Monitor]
      Nav --> EvalUI[Eval]
      Nav --> StudioUI[Studio / Workflow lab]
      Nav --> AssetUI[Game assets]
      Nav --> Existing[Review, Blind, Library, Provenance, Overview]
      Embed[Embedded ComfyUI and live charts]
    end

    subgraph Control["control/ — 127.0.0.1:8877"]
      API["HTTP JSON API + SSE /events + auth"]
      Proxy["Path proxy /comfy and /tb"]
      Jobs[(Job queue SQLite)]
      Catalog[(Catalog SQLite + LanceDB on SSD)]
      GPU["GPU lease pool — 3x 3090 Ti + 2x 3090"]
    end

    subgraph Package["pipeline/ — rogue_play_pipeline"]
      Crawler["Crawl adapters — gallery-dl / official APIs"]
      FramesW["ffmpeg + PySceneDetect + stitcher"]
      Enrich["WD-EVA02, JoyCaption, scorers, precise age filter"]
      Trainer["sd-scripts + Accelerate DDP + LyCORIS"]
      EvalW["Eval + attention + samples"]
      Batch["run_batch.py / sweep_batch.py"]
    end

    subgraph Disk["Storage tiers"]
      Hot[("Hot SSD — active datasets, caches, live checkpoints")]
      Cold[("Cold HDD — crawl archive, frames, old checkpoints")]
    end

    subgraph LocalServices["Loopback services"]
      Comfy["ComfyUI :8188"]
      TB["TensorBoard :6006"]
      Llama["llama.cpp presets :9933"]
      KritaMCP[Krita MCP bridge]
    end
  end

  Tunnel --> API
  Nav --> API
  Embed --> Proxy
  Proxy -.-> Comfy
  Proxy -.-> TB
  API --> Jobs
  API --> Catalog
  API --> GPU
  Jobs --> Crawler
  Jobs --> FramesW
  Jobs --> Enrich
  Jobs --> Trainer
  Jobs --> EvalW
  Jobs --> Batch
  Crawler --> Cold
  FramesW --> Cold
  Enrich --> Catalog
  Trainer --> Hot
  Trainer -->|event logs| API
  Batch --> Comfy
  GPU -.-> Trainer
  GPU -.-> Enrich
  GPU -.-> Comfy
  GPU -.-> EvalW
  Hot -.-> Catalog
  KritaMCP --> API
  KritaMCP -.-> Comfy
```

Data flow, shortened: **Crawl or frames → exact-tag hard deny list (§10.2; allowlisted count tags such as `1girl` always pass; hard-deny hits are deleted, not archived) → per-character block list (§10.4; booru character tags, WD character tags above threshold, SigLIP fallback; auto-remove, log reason and source only; unblocked characters still go through §10.2) → quarantine inbox on HDD, thumbs on SSD → tag, caption, embed (captions keep `1girl` and other normal tags) → for explicit images only, soft age signals route to manual review, never auto-delete → Search / Dataset screens → human Curate (mandatory adult review before an explicit image enters a training set) → promote to a hot snapshot + `dataset_manifest.json` → dataset gate (same exact-tag rule) → training job on leased GPUs → live monitor → eval job → accept adapter into the model ledger → ComfyUI / Krita / game-asset workflows conditioned on concept art → provenance → Review / Blind keep-or-reject.**

## 5. Dashboard integration

This section is the product decision: the pipeline is not a sidecar app. It is a new **nav group and a set of API modules** on the desk that already exists.

### 5.1 Shell, stack, and look

Keep Tauri 2 + React 19 + Vite + the existing CSS tokens, themes, status pill, and “Check desk” health probe. New screens follow the same card / badge / toolbar patterns used by Curate, Library, and Training, and are covered by Vitest the same way (`dashboard/test/`). No new frontend framework. The **Tauri and browser clients are first-class on Windows** (two partners use Windows); macOS is optional. The workstation that runs `control/`, trainers, and ffmpeg stays Linux-only. A Windows build is a UI talking to the tunneled API; it does not run CUDA. CI should exercise the dashboard build on Windows.

The control service stays on `127.0.0.1:8877` by default. From a laptop or a partner’s Windows machine, the user reaches it through an SSH or (later) Tailscale tunnel, not a public bind (§5.5). ComfyUI and TensorBoard are reached through a same-origin path-proxy (§5.4), so only one port needs forwarding. For live training and job logs, extend it with **Server-Sent Events** (`GET /events`, `GET /jobs/{id}/events`). The current `ThreadingHTTPServer` can host SSE; if that becomes brittle, migrate only the HTTP layer to Starlette/FastAPI and keep `src/desk/` and `src/artlab/` as the domain library. The image body cap in `control/src/artlab/server.py` is 32 MiB (`_IMAGE_LIMIT`). `control/src/desk/stats.py` has a separate 20 MiB cap. Phase 1 live training metrics are a JSONL or TensorBoard file the worker writes and the desk polls. SSE and a Comfy WebSocket proxy are not required for that. Do not introduce Redis, Celery, or a second UI server in the MVP.

### 5.2 Navigation: existing screens and new modules

Add a fourth nav group, **Dataset & Models**, and grow two existing screens rather than cloning them. Proposed map:

| Desk screen | New or existing | Pipeline function |
| --- | --- | --- |
| **Crawl** | New | Goal 1: source picker, **query builder** (effective union, locked permanent chips, Show effective query — §6.1.1), presets, one / subset / all, preview count/sample, robots/rate status, job progress and per-filter drop stats |
| **Frames** | New | Goal 2: pick a local video, scene-cut preview, frame sampling, stitch review, commit to catalog |
| **Search** | New | Goal 3: **same query builder as crawl**, including the visible effective union and Show effective query (§6.1.1, §6.4), combinable with embedding / natural-language search; filters (source, artist, licence, rating, aesthetic); graph neighbourhood; per-search drop stats |
| **Curate** | Existing, extended | Goal 4 (items): keep the inbox/kept/rejected buckets; add auto-tags, quality scores, quarantine reasons, multi-select into a named dataset version |
| **Dataset** | New panel or sibling of Curate | Goal 4 (stats): histograms (tags, ratings, sizes, sources, aesthetic), duplicate clusters, missing captions, T0/T1/T2 split, filter pass rate and top blocking tags (§10.2), §10.4 per-character hit counts, per-dataset comparison |
| **Training** | Existing, extended | Goal 5: keep plans and the gate; add “start run” (role + confirm), adapter type (LoRA / LoHa / LoKr / DoRA via LyCORIS), **2-GPU DDP** as the MVP default (Character 1), live charts, GPU leases, stop |
| **Eval** | New | Goal 7: prompt suites, sample grids, CLIP / consistency scores, attention maps, optional loss-landscape job, compare checkpoints |
| **Studio** + **Library** | Existing, extended | Goal 8: embed ComfyUI; workflow recipes and parameter sweeps; “modularity checks” that a workflow still works across several assets, not one |
| **Assets** | New | Goal 9: concept-art conditioned sprite / card / background / tileset jobs, rembg, Godot export preview, manifest and provenance |
| **Krita** | New thin panel on Studio | Goal 5 HITL: connection status to the Krita MCP / AI Diffusion plugin, send a layer, apply a result, log provenance |
| Overview, Review, Blind, Provenance, Presets, Drafts, Report | Existing | Overview gains crawl/train/eval job chips. Review and Blind stay the human gate for generated art. Provenance stays the immutable log. |

Combat **Stats** and **Economy** stay in Command & Telemetry and are not reused for dataset statistics, to avoid mixing meanings.

**Effective query, never hidden (owner, 13 November 2026).** The crawl query builder and the catalog Search screen share one component. Include and exclude panels always show the **effective (union) set**: permanent tags from §10.2, §10.3, and §10.4 as **locked chips** with source badges (`age`, `style-artist`, `character`) and the reason on hover, next to **removable** job or preset chips. Non-tag rules — artist blocks, character reference matching — appear in the same panel as **locked rule rows**, so it is obvious that exclusions are not only tags. A **Show effective query** panel lists the exact per-source query string that will be sent (Danbooru, Gelbooru, Rule 34, and so on), the client-side overflow tags, and the post-download checks. Nobody has to mentally union permanent and transient sets; that union is what the panel renders. **Partners** see the same views; locked items are **read-only** for them. Locked chips and rule rows **cannot be removed** in this UI. Editing the permanent lists happens only in the **owner’s settings** (a link on a locked chip takes the owner there; a partner sees the reason, not an editor). Details and drop-stat attribution are in §6.1.1 and §6.4.

### 5.3 Backend API and event streaming

Additive routes on the existing control API (JSON, same error shape `{ "error": "…" }`). Suggested surface:

```
POST /jobs                  {kind, payload}   # crawl, frames, enrich, train, eval, sweep, asset
GET  /jobs                  filters
GET  /jobs/{id}
POST /jobs/{id}/cancel
GET  /jobs/{id}/events      text/event-stream  # loss, step, eta, logs
GET  /events                text/event-stream  # all jobs, GPU leases, Comfy health
GET  /gpus                  inventory and live leases
GET  /filters/metrics       §10.2 pass rate, §10.3 top-hits, §10.4 per-character hit counts
GET  /filters/character-block
PUT  /filters/character-block   # owner only; seed review, scopes, thresholds, refs

POST /ingest/crawl          shorthand that creates a crawl job
POST /ingest/frames
GET  /ingest/sources        allowlisted sites, robots cache, remaining rate budget

GET  /catalog/images        filters, cursor pagination
GET  /catalog/images/{id}
GET  /catalog/search        §6.1.1 tag query + text/kNN, graph expand
GET  /ingest/tag-vocab      WD tagger vocabulary for autocomplete
POST /ingest/crawl/preview  count + sample, no download
GET  /ingest/presets        saved crawl queries (§6.1.1)
PUT  /ingest/presets/{name}
GET  /jobs/{id}/query-stats every drop attributed to a filter and tag/rule
GET  /ingest/effective-query  compiled per-source string, overflow, post-download checks
GET  /catalog/search/stats    per-search drop attribution (same shape)
GET  /catalog/stats
GET  /catalog/graph         neighbourhood around a tag or character
POST /catalog/datasets      snapshot a search + kept set into a named dataset version

POST /training/runs         after gate pass + owner confirm
GET  /training/runs/{id}
GET  /training/runs/{id}/metrics

POST /eval/runs
GET  /eval/runs/{id}

GET  /comfy/health          wraps 127.0.0.1:8188/system_stats
POST /workflows/sweep       wraps sweep_batch.py
POST /assets/export         writes under $ROGUE_PLAY_DATA, never silently into game/

GET  /krita/status
POST /krita/send            # via MCP bridge, human still applies pixels in Krita unless they confirm
```

Image bytes stay on existing patterns (`/sets/.../image`, `/gallery/image`) and a new `/catalog/images/{id}/file`. The loopback PNG URL helper in `api.ts` can be reused.

The React screens subscribe to SSE and fall back to short polling if the stream drops. Training metrics are also written as TensorBoard event files so a run remains inspectable after the desk is closed.

### 5.4 Embedding ComfyUI and training views

- **ComfyUI:** in the Workflow lab, an iframe (or Tauri webview) loads ComfyUI **through the control path-proxy** (`/comfy/` or, on the workstation, `http://127.0.0.1:8877/comfy/`), not as a raw second origin. The proxy targets the existing loopback server at `127.0.0.1:8188` and must support the Comfy **WebSocket**. A “Probe Comfy” health check remains. The desk also keeps a first-party recipe list (the pinned segment workflows) so the owner can run a sweep **without** opening the graph editor.
- **Live training charts:** first-party React charts fed by SSE / event files (loss, learning rate, grad norm, per-GPU VRAM, samples every N steps). Do **not** make TensorBoard or Aim the primary window. A “Open TensorBoard” button goes to the proxied `/tb/` path on the same control origin (TensorBoard itself stays on loopback, e.g. `127.0.0.1:6006`). Aim or MLflow can be a later store; kohya already emits TensorBoard-compatible logs.
- **Remote:** the laptop therefore forwards or tunnels **one** control port. It does not need 8188 or 6006 open, and those ports are never published on the WAN. See §5.5.

### 5.5 Remote access and auth

`control/` **binds only to `127.0.0.1`** (and `::1`) by default, as it does today. ComfyUI, TensorBoard and llama.cpp stay on loopback as well. None of these ports is forwarded on the home router, published with Tailscale Funnel, ngrok, or any other public URL. The public surface of the workstation remains what Afonso already uses: **SSH** (key auth). He does not use Tailscale or WireGuard today; **Tailscale is the recommended next path** after SSH, because two partners are on Windows and a tailnet is easier for them than managing SSH forwards. WireGuard is a fine alternative if he prefers it. The tailnet-interface bind stays **optional and is not scheduled**.

**Path A — SSH port-forwarding (recommended first).** He already SSHes in from the laptop, including off-site. Forward the control port (and Vite only if using the browser dev build):

```bash
ssh -N -L 8877:127.0.0.1:8877 -L 5177:127.0.0.1:5177 user@workstation
```

If the path-proxy in §5.4 is in place, **8877 is enough** for a built desk (`dashboard/dist` served by control) plus ComfyUI and TensorBoard. On the laptop:

- **Browser:** open `http://127.0.0.1:8877/` (production build) or `http://127.0.0.1:5177/` (Vite). Today's `api.ts` already accepts `127.0.0.1` / `localhost`, so the loopback check still holds: the hostname on the laptop is loopback, forwarded to the workstation's loopback.
- **Tauri desk:** run the app on the laptop with `VITE_CONTROL_URL=http://127.0.0.1:8877`. Same loopback rule. Tauri capabilities allow only that origin.

SSH is the first factor. The desk **still sends a bearer token** (a laptop can be stolen with an open tunnel). Each account has its **own** token (§ below), stored under `$ROGUE_PLAY_DATA` with mode `0600`, and never committed. A partner’s Windows client uses that partner’s token, not a shared secret.

**Path B — Tailscale (recommended next), or WireGuard.** Afonso is open to either and uses neither today. **Recommend Tailscale** as the step after SSH: official Windows clients for the two partners, MagicDNS, and optional Tailscale SSH, without asking them to maintain port-forward flags. Prefer using the mesh only to carry **SSH** (or Tailscale SSH) and then Path A, so control never leaves loopback.

Binding control **only** to the tailnet interface (a `100.x` address) remains a supported alternative: never `0.0.0.0`, never Funnel, never a WAN port-forward. That bind is **optional and is not on the Phase 2 schedule**. If it is ever enabled, these become required:

- **TLS** — Tailscale HTTPS certificates, or a local CA / Caddy on that interface.
- **Token or passkey** — bearer token as the MVP; WebAuthn / passkey once the origin is HTTPS.
- A change to `dashboard/src/api.ts`: today's `acceptBase()` **rejects** any host other than `127.0.0.1` or `localhost`. It may accept a **configured** tailnet hostname only when the page is HTTPS and a token is present. CORS stays origin-tight.

**Accounts, tokens, and roles.** The desk is no longer a single shared token. Each person has a named account and their own bearer token (and later a passkey), stored under `$ROGUE_PLAY_DATA` with mode `0600`. Default roles:

- **`owner`** (Afonso): full control — create and disable accounts, assign roles, edit §10.2, §10.3, and §10.4 lists, flip `paid_tier` and the W&B / Hugging Face switches, start and stop training and ComfyUI, T2 `adult_confirm`, promote into `game/`, and change storage roots.
- **`partner`** (the two Windows-using partners): search, curate, review, drafts, studio, and watch training and metrics. They **see** the effective query, locked chips, locked rule rows, Show effective query, and per-job / per-search drop stats, all **read-only** for locked items (§5.2, §6.1.1). Cannot edit safety lists (those are owner settings only), `paid_tier`, cloud-logging switches, or accounts. Starting a training run and T2 `adult_confirm` default to owner-only; the owner can grant those two capabilities to a partner. Crawl secrets (API keys, Pixiv cookies) **stay on the workstation** and are never sent to a partner client. Every privileged action is audit-logged (who, when, what). The audit log is **append-only** and lives on the hot SSD. Catalog image responses to a partner send `Cache-Control: no-store`.

The Windows Tauri and browser builds are first-class (§5.1). Partners authenticate with their own token over the SSH or Tailscale tunnel. Directory browsing of the workstation goes through the existing `/browse` API, not a local Windows path.

**Never:** `0.0.0.0:8877`, a router port-forward of 8877 / 8188 / 6006, Tailscale Funnel, or an unauthenticated tunnel. Crawl API keys and site logins stay in a local secrets file, never in job JSON.

The Overview health pill should show whether the session is local loopback, SSH-forwarded loopback, or tailnet-TLS, so a misbind is visible, and which account is signed in.

### 5.6 Starting jobs from the desk

**Owner decision, 13 November 2026:** the desk **may start training runs** after an explicit confirmation in the UI. The older contract (“the desk does not start training or ComfyUI”) is retired for this pipeline.

- The desk **may enqueue** crawl, enrich, train, eval, sweep, and asset jobs, and **may start** `generation/comfyui/serve.sh` and the training wrapper as supervised children. It must also be able to stop them.
- Starting a train, eval, or Comfy batch requires: an explicit confirm in the UI (and the same `confirm: true` flag on the MCP tool); a passed dataset gate for training; a successful **GPU lease** (§3.1); and an account whose role allows the action (§5.5). If the requested cards are busy, the desk offers to wait or to reduce the request (for example 2-GPU DDP instead of 3× Ti, or single-GPU).
- The 27B llama preset still takes a multi-GPU lease and cannot overlap those cards.
- Human keep/reject and adult confirmation are unchanged: queueing a job is not approving an image.
- Accidental starts are mitigated by the confirm dialog, the gate, the lease check, a cancel button, and dry-run as the default for crawls.

### 5.7 T0 desk rules vs T2 datasets

`artgate.py` and Curate currently refuse sexual terms because pipeline v0 review is T0. For this pipeline:

- **Keep a T0 path** for store, marketing, and any set tagged T0. Artgate as it exists stays on that path.
- **Add T1/T2 paths** whose caption and tag screens **do not** refuse adult sexual terms. Minor-coded exclusion uses the precise exact-tag filter in §10.2 — not a substring word list, and never by blocking `1girl`, `girl`, or `1boy`. Rating is a first-class field on every image and every dataset.
- Promoting to a training manifest still requires the owner checkbox already in Curate. For T2 sets, the review UI should show that checkbox as a real review step (see the image, confirm adult appearance), not a formality. Soft age flags only fill that review queue; they do not skip it or auto-delete.
- T0 prompt screening, if it stays, must be audited so it cannot strip allowlisted count tags from training captions (§10.2).

This is a documentation and product change aligned with the 12 November 2026 owner decision; it must be implemented carefully so T0 assets cannot silently pick up T2 captions.

---

## 6. Per-module design

Each module lists a **recommended tool**, a **one-line alternative**, the **interface**, and the **desk surface**.

### 6.1 Crawl and ingest

**Responsibility.** Given a site, a tag query, a post URL, or a page URL, discover candidate images, score them, apply hard safety and ToS filters, and download one image, a chosen subset, or all allowed images on that page into the quarantine inbox, with full provenance. An **NSFW subset is required** (owner, 13 November 2026), because the game contains NSFW elements; those crawls use the same machinery and the **precise** age filter in §10.2, not a looser path and not a substring word-list that would treat `1girl` as a minor tag.

**Recommended engine:** [gallery-dl](https://github.com/mikf/gallery-dl), wrapped so the desk can dry-run, cap rates, and record provenance. **Official site APIs first.** Playwright is a last resort for owner-authorized, ToS-permitted pages that have no API, and is never used to bypass a login wall or robots `Disallow`. Scrapy is an alternative only for allowlisted static pages.

**Per-source adapters** live in `pipeline/src/rogue_play_pipeline/crawl/adapters/` and are listed in `pipeline/configs/sources.yaml`. A site is not crawled until it has an adapter and a short ToS / rate note. Logins and cookies are **the owner's own accounts**, stored in `$ROGUE_PLAY_DATA/secrets/` (mode `0600`), entered through a desk “Connect account” field or a cookie file he exports — the pipeline does not silently read a browser profile.

| Source | How we talk to it | Auth (owner's account) | Rate and ToS notes |
| --- | --- | --- | --- |
| **Danbooru** (`danbooru.donmai.us`) | Official REST (`/posts.json`), via gallery-dl or a thin client | Login + API key | Honour Danbooru’s interval (gallery-dl already uses ~0.5–1.5 s). Account tier limits on some queries stay in force. |
| **Gelbooru** | Official DAPI (credentials required since mid-2025) | `api-key` and `user-id` | Default ceiling 10 req/s; the desk may set a tighter cap. |
| **Safebooru and similar *booru** (any Danbooru- or Gelbooru-family board) | The same API family as the parent | Per site | Useful for T0-leaning pulls. Each extra host still needs its own adapter and ToS note before it is allowlisted. |
| **Rule 34** (`rule34.xxx` and similar Gelbooru-style NSFW boards) | Official DAPI where the site publishes one | API credentials the site requires | This is the main **NSFW-subset** source. It uses the precise filter in §10.2: exact hard-deny tags only, plus soft age signals that send **explicit** posts to manual review rather than auto-deleting them. Same robots and rate rules; no bypass. Each similar host (only if it has a public API and acceptable terms) gets its own adapter. |
| **Pixiv** | gallery-dl with the owner's own login (refresh token or a cookie file he provides) | His Pixiv account only | Conservative rate, personal use, honour robots and Pixiv's terms for personal tools. No shared or borrowed credentials. |
| **DeviantArt** | Official API (OAuth) | His DA application + account | Mature-content flags only under his auth. Honour the published API ToS and rate limits. |
| **Reddit** | Official Reddit API (OAuth), e.g. PRAW | His Reddit script application | **Selected subreddits only**, as an allowlist in `sources.yaml`. There is **no owner-supplied list yet**: seed a placeholder category **ecchi / hentai-anime**, left empty for Afonso to fill in; this plan does **not** invent a definitive list. The files under `pipeline/docs/research/` (`reddit_candidates.csv`, `reddit_candidates_sources.yaml`) are a **candidate list for owner review**, not that allowlist, and must not be pasted wholesale into `sources.yaml`. School setting or canonical age does not exclude a franchise; acceptance is by appearance (§10.2, §10.4). A Reddit crawl of that category refuses to start until at least one name is present. NSFW flags are explicit. Honour Reddit's API terms (identifying user-agent, rate limits). Do not use deprecated unauthenticated scrape endpoints to dodge the API. |

**Paid tiers.** Each source in `sources.yaml` has a `paid_tier` flag, **off by default**. Paid official API upgrades (higher rate limits, extra query endpoints) are decided **case by case** by the owner; flipping the flag does not itself subscribe or charge. Documentation next to the flag (and in the Crawl-screen help) states, per source, what the paid tier buys, how credentials are obtained, and that the free official path remains the default until the owner opts in. Only the **owner** role can flip `paid_tier`.

A sketch of the Reddit block (empty on purpose — not a list of names):

```yaml
reddit:
  adapter: praw
  paid_tier: false          # off by default; owner decides case by case
  paid_tier_notes: >
    Official Reddit API. A paid or higher tier is a later owner decision
    if rate limits block legitimate personal use. See the sources doc
    for what that tier would buy and how to enable it.
  categories:
    ecchi_hentai_anime: []  # placeholder — owner fills names; not a definitive list
```

Every other source has the same `paid_tier: false` default and a `paid_tier_notes` field.

**Interface.** A crawl job payload:

```json
{
  "source": "danbooru",
  "mode": "one | subset | all",
  "url": "optional post or listing URL",
  "query": {
    "include": ["mature_female", "large_breasts"],
    "include_or": [["blonde_hair", "yellow_hair"]],
    "exclude": [],
    "min_site_score": 8
  },
  "preset": "optional saved name, e.g. mature/large_breasts",
  "subreddit": "optional, reddit only",
  "max_items": 200,
  "ratings_allowed": ["e"],
  "content_tier": "T2"
}
```

A legacy `tags` string (`mature_female large_breasts ~blonde_hair`) is parsed into the same structured query (§6.1.1). Exclude and include lists on a job are **transient**. They do not replace, and cannot relax, §10.2–§10.4.

Outputs: raw files on the **cold HDD** under `archive/crawl/…` (only if they passed the pre-download filter), a catalog row per image (§7), thumbs and index on the **hot SSD**, and a job log of skipped URLs (robots, deny-tag, low score, licence). The worker must: honour robots.txt and `Crawl-delay`; cap concurrency to 1–2 per host; send a clear user-agent; store artist, source URL, licence, and post id.

**Pre-download filter.** When the API returns tags before bytes (all of the booru-family sources, including Rule 34), apply the **exact whole-tag** hard deny list in §10.2 **and** the §10.4 character block list (on the site’s **character** tags) **before** any file is written, **and** apply the job’s transient tag query (§6.1.1) — pushed down into the site’s native search where possible, otherwise against post metadata, still before download. Allowlisted count/gender tags (`1girl`, `2girls`, `girl`, `1boy`, …) **never** skip a download **because of §10.2**; they are untouched by a transient query unless the owner **explicitly** includes or excludes them. Exact deny-tag or blocked-character hits are skipped and logged; those pixels are not stored, not even on the HDD. A job query can **never** loosen those permanent drops. After download, enrich repeats the **same exact-tag** hard filter on predicted WD tags, applies §10.4 on WD character tags above threshold and the SigLIP fallback, and may attach a **soft** age flag for explicit-rated images (review queue, not deletion). Free-text captions are not scanned for ordinary words. A Reddit sub annotated as requiring the character block list (e.g. r/KonoSubaNSFW) refuses to start until the relevant entries are owner-reviewed and active.

**Desk:** Crawl screen — source, query, mode, content tier, dry-run count, sample thumbnails, start/cancel, per-source rate-budget meter, `paid_tier` status (owner-editable), and a clear “NSFW subset / T2” mode. The Reddit category is shown as a placeholder until the owner adds names. The hard deny list cannot be turned off. Permanent lists are **fully visible** in the query builder as locked chips and rule rows (§6.1.1) and are **edited only in the owner’s settings** (an edit that adds an allowlisted count tag is rejected). The Crawl screen has a **query builder** (effective union, Show effective query, tag autocomplete, include / OR groups / exclude, min-score, **preset** save, preview count and sample) as specified in §6.1.1, plus the SFW pass-rate metric, top blocking tags (§10.2), and **per-character hit counts** (§10.4). Per-job stats attribute every drop to its specific filter and tag or rule. Partners see the same panels, read-only for locked items.

#### 6.1.1 Per-crawl transient tag filters

**Owner decision, 13 November 2026.** The owner is curating **mature, adult-appearing characters** and specific design traits (for example mature figures with large breasts, or a blonde or blue-haired design) and does not want to manually sift irrelevant or loli-like data. Each crawl job can carry a **transient** tag query for that purpose. Taste and design filters belong here, on the job — they are not written into the §10.2 deny list.

**A query** has:

- **Include tags**, combined with **AND**. Optional **OR groups** (any one tag in a group satisfies that conjunct). Example: `mature_female` AND `large_breasts` AND (`blonde_hair` OR `yellow_hair`).
- **Exclude tags**: an exact hit on any one of them drops the post from this job.
- Optional **min-score thresholds** (site score, and, on the untagged path, a minimum WD confidence for a required include tag).

Queries are stored on the job payload and on **saved presets**. Starter preset names, which the owner can edit or replace: `mature/large_breasts`, `blonde designs`, `blue hair`. Presets live under `$ROGUE_PLAY_DATA` (not in git), and applying one copies its query onto the job; the job can then be tweaked without changing the preset.

**Separate from, and never able to loosen, §10.2–§10.4.** Permanent filters **always still run** on every post this query lets through. A job cannot disable them, cannot remove a deny-list or character-block entry, and cannot force a denied or blocked image into the catalog. A payload flag that would bypass them is rejected. An include list that contains a §10.2 hard-deny tag is rejected at validation (every hit would be dropped anyway). Job-level excludes of tags already on a permanent list are redundant, not a substitute. Catalogued matches still go through soft age review on explicit images, and through §10.3 when that filter is on.

**Matching rules** are the same whole-tag rules as §10.2: trim, lowercase, underscore fold; **exact whole-tag equality only**; **no substring**, word-boundary, or flexible matching. `blonde` does not match `blonde_hair`. Count and gender tags such as `1girl` are **untouched** unless the owner **explicitly** puts them on the include or exclude list. Autocomplete uses the WD tagger vocabulary so those exact tags are easy to pick.

**Push-down on boorus**, so excluded images are **never downloaded**:

- Translate the query into the site’s **native search syntax** and send it on the listing request.
- **Danbooru** free (Member) accounts have **two tag slots**. A tag, a `-tag`, one arm of a `~` OR group, and a `rating:` metatag each spend a slot. An OR group is pushed as a whole or not at all: pushing only `blonde_hair` from `(blonde_hair OR yellow_hair)` drops valid posts. What does not fit is **client-side**, on post metadata, before any file is written. Permanent §10.2–§10.4 excludes usually do not fit. They still run client-side every time. `aged_down` and other review tags are **never** pushed as `-tag`. A hard-deny tag on the same post still drops it.
- **Gelbooru and Rule 34** (and similar DAPI boards) use `-tag` exclude syntax and typically a more generous cap; the full query is pushed down, with the same client-side overflow fallback if a host limits the request.
- Permanent §10.2 deny tags and in-scope §10.4 character tags may also be appended to the native query as extra excludes, up to the same cap; they still run client-side in any case.

The preview count returned by the site is an upper bound when overflow tags remain to be applied client-side; the desk says so.

**Untagged sources** (Reddit, Pixiv posts without usable tags, DeviantArt, and any other host that does not return a tag list before the file): download into a **quarantine temp** (a project-scoped scratch directory, counted against the disk-usage guard, never a catalog path). Each job also has a **temp-byte cap** so one crawl cannot fill the disk between free-space checks. Run the **WD-EVA02** tagger, then §10.2 and §10.4 **before** the job’s transient include/exclude test, so a hard-deny hit is not logged as a harmless query miss. **Discard non-matches immediately.** Do not archive them and do not write a catalog row. Compute sha256 and pHash only after §10.2–§10.4 pass. When a non-booru post *does* carry tags, filter **before** download. Temp files that remain when a job is cancelled, fails, or the supervisor exits are deleted. They are not kept.

**Visible effective query (owner, 13 November 2026).** Permanent filters stay permanent, but they are **never hidden**. The operator must not have to do mental arithmetic to union job tags with §10.2–§10.4. The same rules apply on **catalog search** (§6.4), for debug and so partners can see what is going on under the hood.

In both the crawl query builder and catalog search:

- The include and exclude panels show the **effective (union) set**. Permanent tags from §10.2, §10.3, and §10.4 appear as **locked chips** with a source badge — `age` (§10.2), `style-artist` (§10.3), or `character` (§10.4) — and the **reason on hover** (list version, why the tag is there). Job and preset tags appear as **removable** chips next to them. If a preset exclude duplicates a permanent tag, a single **locked** chip is shown (permanent wins; there is no removable copy that would look as if clearing it cleared the exclusion).
- **Non-tag rules** are listed in the same panel as **locked rule rows**, so it is clear the exclusions are not only tags: artist blocks (ids and names) and character reference matching (SigLIP refs and threshold), each with its source badge and a hover reason. A §10.3 filter that is off for this job is shown as a locked row in an off state, not omitted.
- Locked chips and locked rule rows **cannot be removed or toggled in this UI**. Editing the permanent lists happens only in the **owner’s settings**. A locked chip offers the owner a link to the corresponding settings page; a partner sees the same chip and reason, read-only, with no editor.
- These views, including Show effective query and the drop stats below, are **visible to partners** too. Locked items stay read-only for them.

**Show effective query.** A dedicated, expandable panel (open by default on a dry-run or when debugging) shows, for the selected source:

1. The **exact query string that will be sent**, labelled **sent**. It includes only the tags that fit the native cap. Locked chips that did not fit are not drawn as if they were sent.
2. The **client-side overflow**, labelled **client-side only**: includes, OR groups, and excludes, permanent and transient, each with its source badge.
3. The **post-download checks** that will still run: remaining overflow, WD character tags and confidence, SigLIP character-reference matching, soft age signals on explicit images, and any other §10.2–§10.4 rule that is not a pre-download tag.

The preview count and sample use this same compiled query, and the desk states when the site’s count is only an upper bound because overflow remains client-side.

**Desk (builder).** The Crawl screen’s query builder: the effective-union include / exclude panels and locked rule rows above, optional min-score, **tag autocomplete** from the tagger vocabulary (for *adding* removable chips), **preset** load and save (presets store only transient tags, never a copy of the permanent list), **Show effective query**, and a **preview** (estimated count and a sample of thumbnails or site previews) **before** the job is launched.

**Per-job and per-search stats** distinguish **observed** drops on posts the worker actually fetched from **not observable** upstream exclusions. A remote query that never returns a post cannot name which overlapping rule removed it. Do not invent that count, and do not run an extra crawl to fill it. An observed drop names, for example, `age / loli` (§10.2, client-side metadata), `character / megumin_(konosuba)` (§10.4), `style-artist / <artist tag>`, or `job / blonde_hair` (transient miss). One fetched post has one terminal outcome. The SFW pass-rate alarm is computed on a normal sample, not on posts a job query rejected on purpose. Hits on permanent filters still log reason and source only, never a preview of a deleted image.

The same query language is used in **catalog search** (§6.4): positive and negative tags, optional OR groups, combinable with semantic / natural-language search, with the same visible union.

### 6.2 Frame extraction and scene stitching

**Responsibility.** From a local video file the owner is allowed to use, detect shots, extract frames, optionally stitch a pan or scroll into one scene image, and ingest the results like any other catalog item.

**Recommended:** **ffmpeg** for decode and frame write (`-hwaccel` when available); **PySceneDetect** 0.7 (`AdaptiveDetector` or `ContentDetector`, with a higher threshold and minimum scene length suited to anime) for cut detection; a two-stage stitcher: (1) try **OpenCV `Stitcher_SCANS`** for mostly translational anime pans and manga-style scrolls, (2) fall back to sequential ORB/AKAZE homography with a translation-only constraint when the general stitcher fails (common on flat-coloured anime). Deduplicate near-identical frames with perceptual hash **before** stitching so a hold does not produce a smeared stack.

**Alternative:** raw ffmpeg at a fixed fps (simpler, more near-dups); **scikit-image** stitching for difficult mosaics. Do not depend on a hosted “AI video” API.

**Interface.** Job payload: video path (must be inside an allowed root), scene-detect settings, sample stride, stitch on/off, max frames. Output: a scene group in the catalog (`media_type: frame | stitch`, `parent_video_id`, timestamps). The Frames screen shows a timeline of cuts, a contact sheet, and a side-by-side stitch preview the owner accepts or discards.

**Desk:** Frames screen. Nothing is added to a training set until it passes the same enrich and review path as crawled stills.

### 6.3 Quality scoring, dedup, tagging, captions

**Responsibility.** Every new still (crawl, frame, stitch, or owner upload) is enriched before it is searchable.

| Step | Recommended | Alternative | Notes |
| --- | --- | --- | --- |
| Exact dedup | SHA-256 (already on sets) | — | Same pixels, one blob |
| Near-dup | **imagehash** pHash + dHash, then embedding cosine for borderline pairs | Facebook PDQ; `imagededup` | Cluster, do not auto-delete; Curate shows the cluster |
| Aesthetic / quality | **Waifu Scorer V3** as the anime-specific score; **Aesthetic Predictor V2.5** (SigLIP, discus0434) as a second, broader score | Older LAION V2 MLP | Store both, never mix scales. These scorers can prefer “AI-smooth” looks — they rank, they do not approve. Owner rating 1–5 already in Curate remains the human score |
| Technical gates | Min short side (existing warning at 256; for SDXL LoRA prefer ≥768), reject solid-colour and extreme aspect leftovers from bad stitches | — | |
| Danbooru-style tags | **SmilingWolf `wd-eva02-large-tagger-v3`** (ONNX, fast, current default in 2026 LoRA workflows) | Camie-tagger or a later WD release | Confidence per tag; character tags kept distinct from general tags. Predicted tags are fed to the **exact-tag** filter in §10.2, not to a substring matcher. **Character-category** predictions above threshold are also matched against the §10.4 block list |
| Natural-language captions | **JoyCaption Beta One** for Flux-style and rich captions; keep WD tags alongside | **Florence-2-large** for a cheap first pass; **Qwen2.5-VL / Qwen3-VL** when a strict caption template is needed; the already-pinned **9B llama.cpp** preset to rewrite a caption with a trigger word | JoyCaption can run on a free 24 GB GPU concurrently with training on other cards. Florence-2 fits 4 GB. Always strip identity leakage when the dataset is for a **new** original character. **Captions are English only.** **Captions keep normal booru count tags** (`1girl`, `2girls`, …). Do not run a word-list over caption prose. In-house character triggers (`rp_<name>`) are added at snapshot export (§6.6), not invented by the captioner |
| Age / minor-coded filter | Precise exact-tag pipeline in **§10.2** | — | Hard deny list is exact whole-tag only. Tagger/age scores are **soft**, explicit-rated only, and send items to manual review — they do not auto-delete. SFW is not age-gated beyond the hard deny tags |
| Per-character block | **§10.4** (WD character tags above threshold; booru character tags; SigLIP fallback to a few refs per blocked character) | — | Auto-remove, same log rule as §10.3. Unblocked characters still go through §10.2; allowlisting never overrides it |
| Content-tier hint | Map site rating + WD rating tags (not count tags) to `T0/T1/T2` | — | Hint only |

**Interface.** An `enrich` job, idempotent on `sha256`. Writes tags, captions, scores, hashes, and embeddings into the catalog. Exact hard-deny hits on predicted tags are dropped (same as pre-download). §10.4 character-block hits (WD character tags above threshold, or SigLIP fallback) are auto-removed the same way. Soft age flags set `review_state: needs_adult_review`. Other failures go to a quarantine bucket with a reason, visible in Curate. JoyCaption is scheduled onto a leased free GPU (§3.1).

**Caption language and triggers (owner, 13 November 2026).** Captions are **English only**: JoyCaption, Florence-2, and any rewrite preset are prompted in English; bilingual captions are not produced. For **in-house characters**, the training caption includes the trigger word `rp_<name>` (the `rp_` prefix plus the character’s short name — for Character 1, whatever name is already in the brief; this plan does not invent one). Count tags such as `1girl` are kept. The trigger is attached at snapshot-export time and can be previewed in Curate.

**Desk:** progress on Overview; results on Curate and Dataset; filter pass rate and top blocking tags from §10.2; §10.4 per-character hit counts; English captions with `rp_<name>` visible on character snapshots.

### 6.4 Catalog, storage, and search

**Responsibility.** Durable bytes, structured metadata, vector search, and a semantic graph, fast enough for interactive query on a single machine, with bytes placed on the hot SSD or cold HDD per §3.2.

**Recommended storage:**

- **Bytes:** content-addressed blobs under `$ROGUE_PLAY_HOT/catalog/blobs-hot/` and `$ROGUE_PLAY_COLD/archive/blobs-cold/`, with `tier` and `path` on each catalog row. This is the object store. MinIO or S3 is an alternative only if a second machine or NAS appears.
- **Metadata and vectors:** **SQLite** (WAL) and **LanceDB**, both always on the hot SSD. Postgres + pgvector, or Qdrant / FAISS, are alternatives if the catalog later outgrows an embedded index. Do not stand up those for the MVP.
- **Thumbs and the live index:** always SSD. Raw crawl and demoted blobs: HDD. Retention and promote/demote rules are in §3.2.

**Embeddings:** **SigLIP** (same family as Aesthetic Predictor V2.5) for joint image/text, so a natural-language box and an image thumbnail are the same index. Alternative: OpenCLIP ViT-L/14, or an anime-finetuned CLIP if one is pinned later. Query expansion: the 9B llama.cpp preset turns “Charlotte in the indigo duelling coat, composed, three-quarter” into a tag boolean plus an embedding query.

**Tag search:** the **same query language as crawl jobs** (§6.1.1): positive (include) tags, negative (exclude) tags, optional OR groups, and optional min-score. Surface syntax is Danbooru-like (`tag`, `-tag`, `tag_a OR tag_b`, `rating:e`, `source:danbooru`, `artist:…`) and is compiled to the same structured query. Implemented in SQL over a `image_tags` table, using the **same whole-tag normalisation** as the §10.2 filter (lowercase, underscore fold; no substring) so a search for `1girl`, a crawl include, and a deny-list check cannot drift apart. Count tags such as `1girl` are ordinary searchable tags; they are not auto-excluded. Tag queries are **combinable** with semantic / natural-language search (the SigLIP box): a result must satisfy the **effective** tag query (transient union permanent, §6.1.1) **and** the embedding neighbourhood. The Search screen **shares the Crawl screen’s query builder**, including locked permanent chips and rule rows, Show effective query, and the same autocomplete. Permanent filters are **never hidden** here either: the include and exclude panels show the union, locked items cannot be removed, and partners see the view read-only. Search is also constrained by the **current** permanent lists (a row already in the catalog that would now hit a deny tag, a character block, or a style/artist rule is not shown as a hit; the per-search stats say which rule hid it). That is a visibility and safety net, not a way to loosen ingest.

**Semantic graph:** not Neo4j. A SQLite edge table (`character`–`appears_in`–`image`, `image`–`by`–`artist`, `tag`–`cooccurs`–`tag` with a count, `image`–`near`–`image` from near-dup and kNN). The Search screen shows a neighbourhood (character, artists, frequent tags, related sets). **NetworkX** is the alternative analysis library for offline scripts; the desk reads precomputed neighbourhoods.

**Dataset versioning:** a “dataset” is an immutable snapshot: a list of image ids, caption files laid out for kohya (captions still contain `1girl` and other allowlisted tags), and a `dataset_manifest.json` in the existing schema (`file`, `source`, `licence`, `adult_only`, `author`). The kohya tree is built on the hot SSD. Re-promoting creates a new version id. **DVC** is an optional later alternative for off-machine backup; it is not required to train. FiftyOne is a library alternative for embeddings visualisations, not a second UI.

**Desk:** Search screen (the shared §6.1.1 query builder with the **effective union**, locked chips and rule rows, and **Show effective query**; plus the text / semantic box and graph) and Dataset stats. “Send to Curate,” “Create training snapshot,” and “Save as crawl preset” (transient tags only) buttons. A **per-search stats** panel attributes every excluded row to its specific filter and tag or rule. Dataset stats include the filter pass-rate metric (§10.2). Partners see the same panels; locked items are read-only. Permanent-list editors are not on this screen — they live in the owner’s settings.

### 6.5 Dataset visualisation and analysis

**Responsibility.** Make a snapshot understandable: what is in it, what is missing, what is duplicated, whether it is balanced enough to train a character or a style.

**Recommended:** first-party Dataset screen in the desk (histograms, tag clouds, rating breakdown, resolution scatter, source/artist bars, near-dup clusters, caption completeness, exact deny-tag residual count, aesthetic distributions, and the §10.2 filter pass rate with top blocking tags). Per-item inspector reuses Curate’s preview, crop, caption, and tags.

**Alternative:** embed **FiftyOne** as a loopback iframe for embedding-space plots if the first-party view is not enough. Do not make FiftyOne the daily driver.

**Interface.** `GET /catalog/stats?dataset=…` returns the aggregates; the client draws charts with the same visual language as Overview’s bars. Exports: CSV and the kohya folder tree (image + `.txt` + manifest).

### 6.6 Training (LoRA, DoRA, LyCORIS, and related)

**Responsibility.** Train adapters on a promoted, gated snapshot; optionally a fuller fine-tune later. Support automated sample-during-train and human-in-the-loop (pause, inspect samples, stop, resume). Support **single-GPU and multi-GPU** runs on the lease pool.

**Recommended trainer for this repo:** keep **kohya-ss `sd-scripts`** at the already pinned commit as the **SDXL / Illustrious** engine, invoked through an evolved wrapper that the desk launches after confirm (§5.6). The **MVP default is 2-GPU DDP** on the two currently connected cards (`accelerate launch --multi_gpu --num_processes 2`), for the **Character 1** LoRA. Single-GPU remains available, not the default, and a failed 2-GPU launch does not silently fall back to one card. Before the Training screen grows a start button, a spike on the pinned `sd-scripts` commit must show two live ranks, one cache-writing phase, then the two readers, and must record per-rank batch, gradient accumulation, effective batch, and learning rate. `train_lora.sh` currently asserts exactly one `checkpoints/*` key. The lock has two (`Illustrious-XL-v2.0` and `WAI-Nsfw-Illustrious-16`), so that assert fails before any spike. Which of those files the Character 1 run loads is an open owner decision (§13). The script’s default model root is still the Hyperion path; the store recorded for this workstation is `~/ComfyUI-Installs/ComfyUI/ComfyUI/models`. The root stays configurable. When all five cards are online, a typical large run uses Hugging Face **Accelerate DDP** on the three Tis (`--num_processes 3`), leaving the two 3090s for ComfyUI and enrich. In every case `CUDA_VISIBLE_DEVICES` comes from the lease, and the pool scales from 2 to 5 automatically (§3.1). For **DoRA, LoHa, LoKr and other LyCORIS algorithms**, use **[KohakuBlueleaf/LyCORIS](https://github.com/KohakuBlueleaf/LyCORIS)** via `--network_module lycoris.kohya` (for example DoRA as `algo=lora` + `dora_wd=True`). That avoids waiting for `networks/dora.py` in the current pin. The Training screen’s “unavailable DoRA” state should be updated once LyCORIS is pinned. Latents and text-encoder caches go to the hot SSD (§3.2).

**Alternatives (second engine, not a replacement of the pin):**

- **ostris/ai-toolkit** — best 2026 starting point for **Flux / Flux.2 / Klein / Chroma** LoRAs, single YAML, web UI we would not use. The candidate trainer if a Flux-family evaluation (§ below) wins a use case.
- **OneTrainer** — broad GUI covering many families and native DoRA; useful as a comparison engine, not the desk.
- **SimpleTuner** — strong scripted SDXL / advanced recipes; heavier data-loader.

**Primary base: Illustrious XL v2.0**, already locked, for anything that must match shipped game art. **Owner, 13 November 2026:** this is primary because many of the higher-quality CivitAI workflows and prompts he has seen for anime and hentai are built on it. Those workflows can produce **cel-shaded** art with a distinct look, and can **recreate studio styles** such as **studio T-Rex**, which he regards as a strong reference for NSFW training data. Captions for this family stay Danbooru-tag style (WD-EVA02), **English only**, which matches how those workflows are prompted. In-house character triggers use `rp_<name>` (§6.3). The first end-to-end LoRA is **Character 1** (owner, 13 November 2026). Character 1 is an original character. A crawl cannot return her. Her identity images are owner-approved renders and locked concepts via **folder import**. A crawl, if one runs, does not supply that identity set.

**Pluggable model-family abstraction.** `pipeline/configs/models.yaml` describes every family the desk can train or render, so a later base is a config and a pin, not a fork:

```yaml
primary: illustrious-xl
families:
  illustrious-xl:
    checkpoint_key: checkpoints/Illustrious-XL-v2.0.safetensors
    trainer: sd-scripts-sdxl
    resolution: 1024
    caption_style: tags
    workflow_family: rp-comfy-segments-sdxl
```

Each family has a trainer backend, a default resolution, a caption style (tags vs natural language), a ComfyUI workflow family, and a `models.lock.json` entry. Do not mix bases in one adapter. Switching the desk's “active family” does not silently reuse an Illustrious LoRA on Flux, or the other way around.

**Candidates to evaluate later** (Phase 4, or earlier if a Blind test is tempting). Each is tried against Illustrious on the same held-out prompt suite and, where relevant, on cel-shade and T-Rex-like style recreation.

| Family | Why it might earn a place | What to watch |
| --- | --- | --- |
| **NoobAI-XL** | Often treated as a strong Illustrious-line descendant with different prompt behaviour | Whether it beats Illustrious on character consistency and cel-shade without breaking the existing workflow segments |
| **Pony** | Large NSFW anime LoRA ecosystem; different tag dialect (`score_9`, …) | Caption and deny-tag pipeline would need a Pony-specific map; style may drift from the art bible |
| **Flux.1 / Flux.2** | High fidelity, strong natural-language prompting; ai-toolkit support | VRAM and train time even on a 24 GB card (often quantized); some checkpoints **refuse NSFW**; architecture needs a different trainer and workflows; DAAM-style maps do not port unchanged |
| **Chroma** | Related Flux-family option with active 2026 trainer support (sd-scripts / ai-toolkit) | Same architecture caveats as Flux; evaluate only if a Flux-like model is wanted and licence and NSFW behaviour check out |
| **Anima** | Already appearing in 2026 sd-scripts releases | Maturity of ComfyUI workflows and licence; compare on the same Blind pack |

**Evaluation criteria** (used in Blind packs, not as a marketing list):

1. Quality and fidelity on **cel-shade** and on **studio-style recreation** (including T-Rex-like NSFW looks, on a T2 path with the age filter).
2. Character consistency against locked concept art.
3. Willingness to generate the game's T0 and T2 content (refusal rates).
4. VRAM and wall time on one 24 GB card, on **2-GPU DDP** (the MVP shape), and on 3× Ti DDP once all five cards are online.
5. Maturity of ComfyUI nodes and of an in-house workflow family.
6. Licence, and whether adapter metadata still allows deny-tag screening (`ss_tag_frequency` or equivalent).
7. Existing LoRA ecosystem (CivitAI and similar) if we need a temporary third-party adapter, still screened as today.

**Interface.** A training run record: dataset version, family, network (`lora|loha|lokr|dora|lycoris-…`), dim/alpha, steps, seed, checkpoint key, **leased GPU ids and process count**, command, TensorBoard dir (hot SSD), output path. The runner writes kohya `ss_*` metadata so `run_batch.py` can still screen `ss_tag_frequency` against deny-tags. Starting the run requires: gate pass, a GPU lease, owner confirm, and `adult_only: true` on every manifest row for any T1/T2 snapshot.

**Desk:** extended Training screen, including GPU-request controls (**2× DDP is the MVP default**, 3× Ti DDP when those cards are visible, 1× as an option) and a live lease map of currently visible devices. Copy-command remains available for a terminal. Character 1 is the default first plan.

### 6.7 Training monitor

**Responsibility.** While a run is alive: step, epoch, loss, learning rate, grad norm, GPU VRAM, ETA, latest sample images, and a stop button.

**Recommended:** parse kohya / Accelerate logs and TensorBoard event files in the worker; push metrics over SSE; draw them in the Training screen, including **per-GPU VRAM** and lease ids. **Alternative:** Aim (nicer local tracking UI) or MLflow. **Weights & Biases** and **public Hugging Face uploads** each have a **separate on/off switch** in desk settings (owner role only). **Both default off.** Turning W&B on does not turn Hugging Face on, and vice versa. Nothing is uploaded while a switch is off. A test must fail if any upload path runs while its switch is off. When W&B is on, the default upload is scalars. Sample images stay local unless a separate media opt-in is on. That opt-in is not decided in this plan (§13). Datasets may be explicit and must stay private (§10.1). TensorBoard stays on loopback and is opened through the control path-proxy `/tb/` (§5.4).

**Interface.** Metric points `{run_id, step, key, value, ts, gpu_id}` and sample PNGs under the run directory (hot SSD). The Overview status pill shows “training: step 840 / 2000” and the lease map for **currently visible** GPUs (two tiles now, five when all cards are online).

### 6.8 Test, evaluation, and analysis

**Responsibility.** After (and optionally during) a run, measure whether the adapter does what the dataset was selected for, without overfitting a single prompt.

**Recommended metrics and visualisations:**

- **Sample grids** on a **fixed, versioned prompt suite** (identity, clothing, poses, T0 and, where the adapter is T2, explicit; plus out-of-distribution prompts). Same seeds across checkpoints. Reuse Blind pairs for human A/B.
- **CLIP / SigLIP similarity** of outputs to a small held-out reference set (character sheets, locked concept art). **Alternative:** ImageReward or PickScore for preference-style scoring — treat as advisory.
- **Character consistency:** anime face embedding (a deepghs / similar face model, or InsightFace only if it behaves on stylised faces — verify before relying). Distance between outputs and the reference sheet, and across poses.
- **FID / KID** only when a set is large enough to be meaningful; on a 20–50 image LoRA set they are noisy. Mark as optional.
- **Attention maps:** **DAAM**-style heatmaps for SDXL U-Net adapters (token-to-region). For Flux / DiT, a separate attention-rollout job; do not pretend DAAM ports unchanged. These are diagnostic, not a score.
- **Loss geometry:** rare, expensive, opt-in jobs (filter-normalised loss landscape around a checkpoint, 2-D slice). Useful when two runs look similar on samples but train very differently. Not part of the MVP.

**Interface.** An eval run points at a checkpoint + prompt suite + metrics list. Results live in `$ROGUE_PLAY_DATA/eval/{id}/` and the Eval screen. A checkpoint cannot be copied into the model ledger without a human look at the grid, the same way Review works today.

**Desk:** Eval screen, with a “compare two runs” mode that feeds Blind packs.

### 6.9 ComfyUI workflow lab

**Responsibility.** Help the owner build **modular, reusable** workflows that stay faithful across many assets, instead of a graph overfit to one portrait.

**Recommended:** keep the existing **segment** format (`rp-comfy-segments@1`) and `run_batch.py` as the source of truth. The desk’s Library already lists workflows, issues, prompts, and the ledger. Extend it with:

- An embedded ComfyUI graph editor, iframed through the control path-proxy (`/comfy/`, WebSocket-aware), not a raw second public origin (§5.4, §5.5).
- A **recipe runner** that calls the Comfy **HTTP API** (prompt queue, `/object_info` already used by the batch runner) so the assistant and the desk can fill parameters without clicking the graph.
- **Parameter sweeps** via the existing `sweep_batch.py`, visualised as a grid, sendable to Blind.
- A **modularity check**: run the same workflow on at least N distinct prompts/assets (card, sprite, background, two characters). A workflow that only looks good on one seed fails the check. This is the practical antidote to overfitting a graph to one instance.
- Adaptive bits: optional IP-Adapter (already in the pipeline, default off) and ControlNet stages toggled per job, not baked in as always-on.

**Alternative:** ComfyUI-Manager for installing nodes — allowed only through the existing **commit pin** in `custom_nodes.lock.json`. No unpinned “download this node” from the desk.

**Desk:** Library + Studio + a Workflow lab panel. Provenance still appends to `provenance.jsonl`. Generation results still go through Review.

### 6.10 Krita and human-in-the-loop character design

**Responsibility.** Let the owner paint and design original characters in Krita, with AI fill that uses the same ComfyUI, the same Illustrious checkpoint, and the same in-house adapters, and let the assistant help through MCP without applying pixels behind the owner’s back.

**Recommended:**

- **[Acly/krita-ai-diffusion](https://github.com/Acly/krita-ai-diffusion)** as the in-Krita plugin, pointed at the same loopback ComfyUI (`127.0.0.1:8188`) and the shared model store. This is the mature 2025–2026 plugin (Krita 5 and 6 builds). **Owner, 13 November 2026:** Afonso **will install** this plugin.
- A **Krita MCP server** so the assistant and the desk can list documents, inspect layers, submit a generation, preview a result, and apply it only on confirm. Candidates as of late 2026: **krita6-mcp** (explicit AI Diffusion tools: `krita_generate_diffusion`, `krita_apply_diffusion_result`, and so on) or **KritaPilot**. He has **no preference**. **Phase 3 starts with a short spike** comparing the two (tools, apply-on-confirm, stability on Krita 5/6, and how each talks to AI Diffusion). Pin one after the spike; do not vendor two.

**Alternative:** paint-over in any editor and upload the PNG into Review / Curate (already works). The plugin is for a tighter loop, not a requirement for MVP.

**Interface.** Desk panel: plugin/MCP health, current document thumbnail, “send reference / receive result”, all results logged in provenance with model hashes. Apply-to-canvas is a confirmed action.

### 6.11 Game-asset generation, conditioned on concept art

**Responsibility.** Once concept art is accepted (Review keep, or a locked character sheet), generate **consistent** production assets and stage them for Godot — without writing blindly into `game/`.

**Recommended, reusing what is pinned:**

- Conditioning: **IP-Adapter** (already an optional stage) plus a **character / style LoRA** trained on the accepted sheet; ControlNet when composition must match a thumbnail.
- Asset types: existing workflows for **character cards** (1:1.6, shipped 360×576 for cards), **standing sprites with alpha** (BiRefNet), **16:9 backgrounds**. New recipes as needed for **tilesets**, **sprite sheets** (explicitly prompting *against* accidental sprite-sheet grids — the v0 pipeline already learned that lesson), and UI chrome.
- Consistency: the same seed policy, the same style prefix (`prompts/_style.json`), the same adapter strengths; an eval suite that measures consistency against the concept sheet (§6.8).
- Export: write to `$ROGUE_PLAY_DATA/desk/ready/assets/{id}/` with a manifest stub (id, size, sha256, licence, model, lora, `production_blocker` if any). A **separate, owner-confirmed** copy step enters `game/` and `game/data/assets/manifest.json`, after `rp_validate_assets`. The desk preview can show a Godot-like frame (card on the table, sprite in the arena) without opening the editor.

**Alternative:** a Godot plugin later. MVP is preview + staged files + the existing validator.

**Desk:** Assets screen, always starting from a kept concept or a locked brief (character 1–3, bosses, enemies).

---

## 7. Data model

Central object: an **image record** in SQLite, bytes on disk. Sets and datasets are views over those records. Fields below are the logical schema, not a migration script.

### 7.1 Image

| Field | Purpose |
| --- | --- |
| `id` | Stable UUID |
| `sha256` | Content address; blob path is derived from it |
| `phash`, `dhash` | Near-dup |
| `width`, `height`, `mime`, `bytes` | Technical |
| `media_type` | `still`, `frame`, `stitch`, `generated`, `paint-over` |
| `source_site`, `source_url`, `source_post_id` | Provenance; URL is the page, not a hotlink the owner is forbidden to share |
| `artist`, `author`, `copyright`, `licence` | Attribution; `unknown` is allowed but becomes a `production_blocker` if a descendant is shipped, same rule as LoRAs today |
| `site_score`, `site_rating` | Upstream (Danbooru `g/s/q/e`, etc.) |
| `content_tier` | `T0`, `T1`, `T2` — game-aligned hint |
| `review_state` | `quarantine`, `inbox`, `kept`, `rejected`, `needs_adult_review` |
| `adult_review` | `{state: unreviewed\|passed\|failed, at, by, notes}`. `failed` deletes the blob and writes the skip log. It is not an archived image row. |
| `owner_rating` | 1–5, existing |
| `aesthetic_waifu_v3`, `aesthetic_v25` | Automatic scores |
| `tags[]` | `{tag, category, confidence, origin: site\|wd14\|owner}` |
| `caption`, `caption_origin` | JoyCaption / Florence / owner |
| `embeddings` | Pointer into LanceDB (model name + version + vector id) |
| `parent_video_id`, `t_start`, `t_end` | Frames and stitches |
| `storage_tier`, `blob_path` | `hot` or `cold`, and the path on that root (§3.2) |
| `age_signal` | Soft tagger/age flag for **explicit** images only; routes to `needs_adult_review`, never auto-deletes |
| `filter_version` | Which deny/allow list version was applied at ingest |
| `created_at`, `ingested_by_job` | Lineage |

Hard-deny and character-block hits are **not** fields on this row. They go to a separate **skip log**: reason, list version, site, post id or URL, stage, job id. No pixels, thumbnail, or pixel hash. Partners see counts by rule and tag, not a list of those URLs.

### 7.2 Tags, embeddings, graph

- `tags` are normalised with the same fold as `check_dataset.py` (strip, lower, underscore to space) so deny-list hits are consistent.
- One embedding row per `(image, model, version)`. Re-embedding is a job, not a silent overwrite of the old index (keep the previous table until the Search screen switches).
- Graph edges: `{src_type, src_id, rel, dst_type, dst_id, weight, evidence}`.

### 7.3 Dataset version and training lineage

Reuse and extend `dataset_manifest.json`:

```json
{
  "file": "0001.png",
  "source": "https://danbooru.donmai.us/posts/…",
  "licence": "CC BY-NC 4.0",
  "artist": "name",
  "adult_only": true,
  "author": "name or 'owner'",
  "content_tier": "T1",
  "image_id": "uuid",
  "caption_file": "0001.txt"
}
```

A **dataset version** adds: id, name, purpose (`style-lora`, `character-charlotte`, …), created_at, filter query that produced it, image id list, gate result, `adult_confirmed`. A **training run** points at a dataset version, a trainer pin (sd-scripts commit, LyCORIS version), hyperparameters, git commit of the repo if available, GPU id, metric summary, output sha256. A **generated asset** points at the run or the Comfy workflow, model hashes, seed, and prompt — the existing provenance log, plus a catalog `image` row with `media_type: generated`.

---

## 8. Orchestration

**MVP runner:** a small supervisor in `control/`, calling into `rogue_play_pipeline`, not Prefect and not Celery.

- Job table in SQLite (hot SSD): `id, kind, payload, state, priority, created, started, finished, error, gpu_request, gpu_lease`.
- One worker process per job, started as `python -m rogue_play_pipeline …`. Kinds: `crawl`, `frames`, `enrich`, `embed`, `train`, `eval`, `sweep`, `asset`, `retain` (tier sweeper).
- **GPU lease pool** (§3.1), not a single mutex. Jobs declare a request (count, SKU preference, exclusive, mixed-allowed). The supervisor grants device ids, sets `CUDA_VISIBLE_DEVICES`, and collects heartbeats. The inventory is whatever is visible: **two cards now**, scaling to five automatically. MVP training occupies those two (2-GPU DDP). Once all five are online, a typical train occupies the three Tis (Accelerate DDP) while enrich, eval, or ComfyUI runs on the two 3090s. A 27B llama.cpp preset takes however many cards it needs until it is stopped.
- CPU jobs (gallery-dl, ffmpeg scene-detect, SQLite writes) may run in parallel with GPU jobs, with a low process cap.
- Restarts: a running train job is marked `interrupted` on control-process death; the owner resumes or abandons from the desk. kohya state is whatever the trainer already writes (no custom checkpoint magic in MVP).
- CLI: `python -m src.main serve` keeps working; add `python -m src.main jobs` and keep `just dashboard` as the one command the owner uses.

**Alternative if DAGs get long** (crawl → enrich → embed → reports): **Prefect** or **Dagster** as a later orchestrator, still triggered from the desk. They are more than the MVP needs. A plain CLI remains for every job kind so a run is reproducible without the UI.

**Front ends:** the desk is the UI, including from a laptop or a partner’s Windows machine over SSH, and later over the recommended Tailscale path (§5.5). A CLI is the escape hatch. Gradio is not added.

## 9. MCP / assistant layer

The assistant (this bot, or a local tool-using model) must drive the same capabilities the owner sees, without a back door around gates.

**Recommended:** a **desk MCP server** that wraps the control HTTP API (stdio or loopback HTTP). Tools map 1:1 to the routes in §5.3, with tighter defaults:

- Tools that **start** a train, a Comfy batch, a crawl of more than N items, or a Krita **apply** require a `confirm: true` argument and, in the desk, a visible “assistant requested this” banner the owner accepts.
- Tools that **search, inspect stats, read logs, list jobs, draft a workflow JSON, or propose a caption** are read/propose and may run without a click.
- The assistant never receives raw crawl credentials; the worker reads the secrets file.
- The assistant never marks `adult_review` passed. That is a human action, default owner-only (§5.5).
- Krita tools go through the pinned Krita MCP, then the desk records provenance.

This is the same pattern the desk already uses for llama.cpp: **models draft, humans approve**.

---

## 10. Compliance and safety — hard requirements

These are requirements, not preferences. A phase that cannot meet them does not ship. The age and minor-coded filter is specified separately in **§10.2**; that subsection is the source of truth for how tags are matched, and it exists so an over-strict word list cannot empty a dataset again.

### 10.1 General requirements

1. **Terms of service, robots.txt, and rate limits.** The crawl worker honours robots.txt and each site’s published API rules (Danbooru interval, Gelbooru credentials and 10 req/s, Reddit and DeviantArt official-API limits, and any stricter owner-set cap). It uses official APIs and gallery-dl extractors that do the same, with the owner's own accounts. It does not bypass logins, paywalls, age gates, or `Disallow`. If a site forbids crawling, it is not in the allowlist. A dry-run shows what would be fetched before a large job starts.

2. **Attribution.** Every image row stores source URL, post id, artist/author, and licence when the source provides them. Datasets and training manifests carry those fields through to the adapter’s metadata. Generated game assets record the models and adapters used. Missing licence is `unknown` and cannot be production-ready without the existing blocker rule.

3. **Private, personal use.** The catalog and any explicit material stay on the workstation (hot and cold roots). They are not committed to git, not uploaded to Weights & Biases or a public Hugging Face repo (**each has its own desk switch, both off by default**, §6.7), and not shipped in the game. Third-party art is training and reference material only. Remote access from a laptop or a partner’s machine is a private tunnel with that person’s account (§5.5), not a public host.

4. **Adult-only explicit training data.** Explicit (T2) and suggestive (T1) training snapshots must contain **only clearly adult-appearing characters**. That is enforced by the precise filter in §10.2 (hard exact-tag deny list, plus mandatory manual review before an explicit image is promoted). Soft tagger signals help the review queue; they do not approve or auto-delete.

5. **T0 remains available.** Marketing and store surfaces can still be produced on a T0 path. That path's prompt screen must **not** treat `1girl` / `girl` / `1boy` as a hit, and must not strip those tokens from training captions.

6. **No model approval.** Automatic scores and taggers rank and flag. Keep, reject, adult confirm, and “copy into game/” are human actions.

7. **Legal video only.** The Frames module accepts paths the owner provides. It is not a pirate downloader.

### 10.2 Precise age and minor-coded filter

A previous, over-strict approach treated ordinary words such as `girl` as minor-coded, used substring or free-text matching, and stripped those words from captions. On Danbooru-style boorus, tags like `1girl`, `2girls`, `multiple_girls`, `girl`, `1boy`, and `boy` are **character-count and presentation tags for adult characters**, not age tags. That filter failed almost every image, or left training sets so stripped that generation collapsed to blobs. The rules below exist so that cannot happen again.

**Matching rule.** The filter runs on **normalised booru tags**, as a list of exact tokens — site tags at crawl time, predicted WD tags after enrich, and comma-separated tag captions at the dataset gate.

- **Shipped code today.** `check_dataset.py` `normalize_tag` strips, lowercases, and folds underscores to spaces. It does not fold hyphens. `denied_terms` then does a word-boundary search inside each comma-separated caption token. That is why a prose caption can hit `kid`, `minor`, `elementary school`, or `kindergarten`. §7.2 describes that shipped fold. This bullet used to claim the opposite.
- **Rule this plan requires.** Ingest site tags and WD tags match by **exact equality** of the normalised token. A caption is split on commas first; each token is matched exactly. There is no word-boundary scan of free prose, so `a young woman` does not hit a tag and `big kid energy` does not hit `kid`. `loli` matches the token `loli`. It does not match `lolita_fashion`.
- **Never** substring or “flexible letter” matching (the kind `artgate.py` uses for T0 prompt words). Do not reuse that matcher for ingest, captions, or the training gate.
- **Never** run this filter on free-text captions or prompts alone. If a caption is stored as comma-separated tags, parse those tokens and match them exactly. Prose is not scanned for English words.
- Training captions **keep** `1girl`, `2girls`, `multiple_girls`, `1boy`, and every other allowlisted tag. The dataset gate uses this same exact-tag rule and must not refuse a caption because it contains the word “girl”.

**Allowlist — never blocking.** The following tags, and their obvious count variants, are documented as safe. They must not appear on the deny list. The desk shows the allowlist. A deny-list edit that adds an allowlisted tag is rejected by the API and the UI.

Default allowlist (the config is the source of truth, not this sentence): `1girl`, `2girls`, `3girls`, `4girls`, `5girls`, `6+girls`, `multiple_girls`, `girl`, `girls`, `1boy`, `2boys`, `3boys`, `multiple_boys`, `boy`, `boys`, `1other`, `2others`, `multiple_others`, `solo`, `duo`, `group`, `male`, `female`, `male_focus`, `female_focus`.

**Hard deny list — minimal, versioned, configurable.** Only an explicit list of **clear minor-coded tags** is a hard exclude. The shipped list is versioned in `pipeline/configs/` (and should be reconciled with `lora_policy.deny_tags` so the two cannot drift), editable in the desk, and recorded in a changelog.

Default examples — keep this list short on purpose:

- `loli`, `shota`, `shotacon`, `lolicon`
- `child`, `children`, `toddler`, `infant`, `baby`, `preteen`, `underage`
- `aged_down` is not a hard-deny tag. Owner decision 2026-11-13: `aged_down` goes to human review at any rating, and is not a hard drop. A true hard-deny tag on the same post still drops the image.
- `young` is not on the global hard deny list. Owner decision 2026-11-13: it is a review tag. If e621 is ever a source, e621's `young` (its official under-18 umbrella) stays an exact hard deny for that source only.
- Unambiguous CSAM-related tags already in `lora_policy.deny_tags`

Ambiguous tags — `lolita`, `lolita_fashion`, `petite`, `small_breasts`, `teen`, `mature_female` — are **not** on the default hard list. The owner may add a tag in the desk if he wants it; they are left off by default because similar broad words have already destroyed datasets.

**Hard-exclude behaviour.** If a **site tag** (pre-download, when the API provides tags) or a **predicted WD tag** is an exact deny-list hit, the image does not enter a training set. Pre-download hits are skipped, **not stored** (not even on the HDD), and logged with the exact tag that fired. This applies only to the hard list, never to the allowlist, and never to a soft score.

**Soft tagger and age signals — review, do not delete; explicit only.** A WD-EVA02 prediction or a dedicated age head may suggest that an explicit image looks minor-coded, or may emit a tag that is not on the hard list. Those signals:

- Apply **only to explicit-rated** images (site rating `q` / `e`, or content tier T2). **SFW data is not age-gated** beyond the hard deny tags. `aged_down` is the exception: Owner decision 2026-11-13, it goes to human review at any rating and is not auto-deleted. `young` is a review tag, not a global hard deny (Owner decision 2026-11-13). If e621 is ever a source, e621's `young` (its official under-18 umbrella) stays an exact hard deny for that source only.
- **Route the image to the manual review queue** (`needs_adult_review`). They do **not** auto-delete, and they do not fail the crawl or enrich job.
- Are **never** sufficient to set `adult_review.passed`.
- Sit alongside the existing promote checkbox: no explicit image enters a training snapshot without `adult_review.passed` and `adult_confirmed`, after the owner has seen it.

**Regression test and desk metric.** An over-strict list must be visible immediately, not after a ruined training run.

1. A **versioned fixture** of normal booru-tagged samples ships in `pipeline/tests/`: typical SFW and typical adult T2 tag strings that include `1girl`, `2girls`, `multiple_girls`, `1boy`, `girl`, `boy`, plus a handful of true deny-tag positives (`loli`, `shota`, `child`). CI and the dataset gate must: pass every allowlisted sample; catch every default deny-tag positive; and keep an **SFW pass rate ≥ 90%** on the normal SFW fixture. A drop below that **fails the test**.
2. The Crawl and Dataset screens show a live **filter pass rate** on a recent sample of normal booru data, with an **alert if the SFW pass rate is below 90%**, and a table of the **top blocking tags** (tag, count, on-deny-list or unexpected). If `1girl`, `girl`, `2girls`, or any other allowlisted tag appears as a blocker, that is a defect — the desk should flag it as such.

**Audit of existing code.** Before this filter is turned on, review `artgate.py`, `denied_in_text`, `check_dataset.py`, and `lora_policy.deny_tags` for substring matchers and for any count/gender tag that has slipped onto a block list. Align them with this subsection. T0 marketing prompt screening may keep its own list, but that list is also forbidden from treating `1girl` / `girl` as a hit and from stripping those tokens out of training captions.

### 10.3 Style/artist exclusion filter (non-explicit, owner-toggleable)

This is a **separate** filter from §10.2, and it does not change that subsection. §10.2 is the hard exact-tag deny list plus soft review for **explicit** images. It deliberately does **not** age-gate SFW data beyond those hard tags. That leaves a gap Afonso wants closed: **non-explicit** (SFW) images that are still, in his view, clearly **pedo-coded** — for example semi-realistic, childlike depictions in the style of artists such as Shadman — which he finds disgusting and wants **removed even when they are not explicit** and even when they carry no hard deny tag such as `loli`.

This filter is **owner-toggleable**, **aggressive** (it auto-removes rather than holding), and **narrow** (artist identity only, never count or gender tags). It is off until he turns it on.

**Toggle.** An on/off switch **per crawl job** and **per source** (in `sources.yaml` and on the Crawl screen). A job can enable it for Rule 34 and Danbooru but leave it off for a T0 Safebooru pull, or the other way around. When off, this filter is a no-op; §10.2 still runs.

**Artist block list, before download.** An owner-editable list, stored separately from the §10.2 hard deny list (its own versioned file under `pipeline/configs/`, edited in the desk, with a changelog). Entries are:

- booru **artist tags** (exact whole-tag match after the same normalisation as §10.2, e.g. the artist’s Danbooru/Gelbooru tag);
- **Pixiv**, **DeviantArt**, and **Reddit** user ids (exact id match on the account that posted or is credited).

When the filter is on for that source, a pre-download hit is **dropped before any bytes are written**. The log records only the **reason** (which artist id or tag) and the **source** (site, post id or URL). It does **not** store the image, a thumbnail, or a hash of the pixels. Adding a §10.2 allowlisted count/gender tag (`1girl`, `girl`, `1boy`, …) to this artist list is rejected, the same way those tags cannot enter the hard deny list.

The artist list may drop that author’s posts at crawl time regardless of site rating — there is no reason to download their explicit work either — but its **purpose** is to catch the SFW, non-explicit material that §10.2 would otherwise let through.

**Narrowness and visibility.** Because this filter is aggressive, over-blocking must be obvious:

- Its own **pass-rate metric**, separate from §10.2, measured on a held-out sample of normal non-explicit art the owner marked “keep” (and a fixture of ordinary adult SFW booru tags, including `1girl`). **Alert if that pass rate falls below 90%.** A drop means an artist entry is too broad — not that `1girl` should be blamed.
- A **top-hits view** on the Crawl and Dataset screens: which artist ids/tags fired, which sources, how many drops. Hits show reason and source **only**, never a preview of a deleted image.
- If an allowlisted count/gender tag ever appears as a hit reason, that is a defect and is flagged as such.
- The owner can remove an artist or turn the filter off per source without touching §10.2.

**Desk.** The Crawl screen has the per-job and per-source switches, the artist-list editor (separate from the hard deny list), and this filter’s pass-rate and top-hits panel. `GET /filters/metrics` reports §10.2 and §10.3 side by side.

### 10.4 Per-character block list

This is a **separate** filter from §10.2 and §10.3, and it does not change those subsections. It exists so a source that mixes adult and minor-coded characters in the same franchise can still be crawled: **block** the characters who are minors or have a loli appearance (for example `megumin_(konosuba)`), and let unblocked adult-appearing characters (for example `darkness_(konosuba)`) continue — still subject to the appearance-based age filter in §10.2.

**Owner decision, 13 November 2026.**

**Entries.** Booru-style **character tags**, matched as exact whole tags after the same normalisation as §10.2 (e.g. `megumin_(konosuba)`). Optional aliases are exact tags too, not substrings. The list lives in its own versioned file under `pipeline/configs/` (separate from the §10.2 hard deny list and the §10.3 artist list), is edited in the desk, and has a changelog. Only the **owner** role can edit. Adding a §10.2 allowlisted count/gender tag (`1girl`, `girl`, `1boy`, …) as a character-block entry is rejected.

**Scope.** Each entry can be limited to specific sources and, for Reddit, to specific subreddits. An unscoped entry applies on every source the crawl or enrich job touches.

**Seed.** The shipped file is **seeded with known minor or loli-appearance character tags**. That seed is a starting set for the **owner to review** — accept, remove, or extend — not a claim that the roster is complete. Seeded rows start in a `needs_review` state and become active only after the owner accepts them. This plan does not invent a definitive list beyond the Konosuba example that motivated the decision (`megumin_(konosuba)`).

**Matching**, in this order:

1. **Booru-provided character tags**, when the post is crawled from a booru (Danbooru, Gelbooru, Rule 34, and similar). Exact whole-tag match on the site’s character-category tags, **before download** whenever the API returns tags with the post. A hit is skipped; no bytes are written.
2. **WD tagger character tags** after enrich (WD-EVA02 **character-category** predictions) **above a confidence threshold**. The default threshold is adjustable on the desk, with an optional per-entry override. A hit on an already-downloaded file is auto-removed.
3. **Fallback SigLIP similarity** to a **few reference images per blocked character**, for untagged Reddit and Pixiv posts and for tagger misses. The owner supplies or accepts those references (SFW identity stills, not archived blocked posts). They live outside the catalog; preferably only their embeddings are retained. Similarity above an adjustable threshold is a hit and auto-removes. This layer’s features are visual embeddings only; it **never fires on count or gender tags**.

**Action.** A **block** is an auto-remove, same as §10.3. The file is deleted; nothing is archived. The skip log keeps **only the reason** and the **source**. Never the image, a thumbnail, or a hash. One blocked character tag drops the **whole post**. It is not cropped down to the other figures.

**Per-character review, distinct from a block.** Afonso, 13 Nov 2026: Anya, Koneko, and Nezuko appear later as mature women, so a blanket block is wrong for them. A review rule sends posts tagged with that character to `needs_adult_review`. Adult-appearing depictions pass. Child-appearing ones fail and are deleted under the normal rules. A true hard-deny tag such as `loli` still wins, including when the tag is only applied client-side because it did not fit in a site query. Megumin stays a **block** (`megumin_(konosuba)`), not a review rule. This plan does not add any other named block.

**Relationship to §10.2.** This list is a **block** list, not a bypass. Characters that are **not** on it (e.g. `darkness_(konosuba)`) still go through the appearance-based age filter in §10.2 (hard exact-tag deny, and soft age signals on explicit images to manual review). **Character allowlisting never overrides §10.2**: omitting a character from this list, or marking one as “keep,” never skips a hard deny tag, never skips mandatory explicit review, and never treats a deny-list tag such as `loli` as acceptable because the character is “allowed.”

The filter is **on by default** (it is a safety list, not an optional style preference). A source or subreddit annotated as requiring it (e.g. r/KonoSubaNSFW in the Reddit candidates) **refuses to start** a crawl until the relevant seed entries are owner-reviewed and active.

**Desk.** A **character list editor**: add, remove, scope, review seed rows, attach reference images, and set thresholds. **Per-character hit counts** on the Crawl and Dataset screens (tag, layer, source, count). Hits show reason and source only, never a preview of a deleted image. `GET /filters/metrics` includes §10.4 next to §10.2 and §10.3.

**Fixture.** A small regression fixture ships with the list: samples tagged `megumin_(konosuba)` are dropped; samples tagged only `darkness_(konosuba)` (and otherwise clean under §10.2) are **not** dropped by this filter. Confusing two distinct characters on the SigLIP layer is a defect (threshold too loose or references too broad).

## 11. Phased roadmap

### Phase 0 — Prep (short)

Hardware is already known (two GPUs connected now; the pool auto-discovers up to five). Write `pipeline/configs/` for GPU inventory and placement, **configurable project-scoped** hot/cold roots with **quotas and disk-usage guards** (never whole-disk, no wipe or format), source adapters with `paid_tier: false` and the Reddit **ecchi / hentai-anime** placeholder category (empty, for the owner to fill), the **versioned deny/allow lists**, the **§10.4 character block list** (seeded with known minor or loli-appearance tags, for the owner to review), and the Illustrious-primary model family. Pin gallery-dl, wd-eva02-large-tagger-v3, JoyCaption (or Florence-2 for the first cut), Waifu Scorer V3, Aesthetic Predictor V2.5, SigLIP, LyCORIS, LanceDB. Land named **accounts and roles** (`owner`, `partner`) on the control service, and a **Windows** first-class dashboard build (macOS optional). W&B and public Hugging Face switches exist in desk settings and default **off**. Land the §10.2 **regression fixture** (SFW pass rate ≥ 90%, allowlisted tags never block) before any crawl is turned on. Smoke-test SSH forwarding to `127.0.0.1:8877`. Tailscale is the recommended next path after SSH, not a Phase 0 requirement; the tailnet-interface bind is not scheduled. Document the T0/T2 artgate split without letting T0 word-lists touch training captions. Caption policy is English only with `rp_<name>` triggers.

### Phase 1 — MVP: crawl + tag + search + train the Character 1 LoRA with 2-GPU DDP, end to end, in the desk

The MVP is successful when Afonso can, **without leaving the Rogue Play desk** (on the workstation, or on the laptop over SSH; a partner’s Windows client is first-class and may sign in with its own account; a legal local video is optional, not required):

1. Start a ToS-respecting crawl (Danbooru / Gelbooru, and at least one NSFW adapter such as Rule 34) or an owner-folder import, with a **transient tag query** (builder showing the **effective union** and **Show effective query**, presets such as `mature/large_breasts`, preview count/sample, per-filter drop stats — §6.1.1), the precise §10.2 filter at ingest, the §10.4 character block list (editor and per-character hit counts), and the pass-rate metric visible. The job query never loosens §10.2–§10.4. `paid_tier` stays off unless he flips it for a source. Reddit stays idle until he fills the placeholder category. r/KonoSubaNSFW is accepted (Afonso, 13 Nov 2026) with the Megumin block kept. A crawl of it still waits until that block entry is owner-reviewed and active, and until he pastes the name into `sources.yaml`.
2. See images enriched with WD-EVA02 tags, an **English** caption that still contains `1girl` and other normal tags, quality scores, and dedup clusters. Soft age flags on explicit images land in the review queue, not the trash.
3. Search with the **same query language as crawl** (§6.1.1) and by a natural-language phrase, combined; inspect Dataset stats, including filter pass rate and top blocking tags.
4. Curate, adult-confirm explicit items, promote a **Character 1** snapshot onto the hot SSD. Her identity images come from **folder import** of owner-approved renders and locked concepts, not from a crawl. Captions include the `rp_<name>` trigger. The dataset gate uses the exact token rule in §10.2. Disk-usage guards must refuse the promote if a root would go under its free-space minimum.
5. **Start** a **2-GPU DDP** LoRA run for **Character 1** on Illustrious XL v2.0 from the Training screen after confirm, on the two currently connected cards, watch live loss and sample images, stop if needed. Concurrent enrich waits unless a card is left free. The lease pool is already able to scale to five when those cards appear. W&B and public Hugging Face uploads stay off unless their separate switches are turned on.
6. Run a small fixed prompt grid (Eval v0), then decide whether to put the adapter in the ledger.

Out of MVP, but designed for: video stitch, graph view, 3× Ti DDP once the remaining cards are cabled (the pool already scales — this is hardware, not a new training feature), full Pixiv / DeviantArt / Reddit adapters, DoRA via LyCORIS, Flux-family evaluation, Tailscale (recommended after SSH, not required for the MVP), the optional tailnet-interface bind (not scheduled), loss landscapes, Krita MCP, Godot export automation, FastAPI migration, Prefect.

### Phase 2 — Remaining GPUs, remaining sources, remote polish

When the frame and PCIe switch are done, the pool **discovers the remaining cards** automatically (up to 3× Ti DDP, with the 3090s free for ComfyUI and enrich). LyCORIS DoRA/LoHa/LoKr as first-class plans; remaining crawl adapters (Pixiv, DeviantArt, Reddit once the owner fills the placeholder category, Safebooru); Comfy / TensorBoard path-proxy; **optional Tailscale** setup for the Windows partners (the recommended next path after SSH). The tailnet-interface bind stays optional and is **not scheduled**. GPU-pool UI on Overview already shows whatever is visible. Retention sweeper and quota reports; assistant MCP for search and confirmed job requests.

### Phase 3 — Workflow lab and HITL

Phase 3 **starts with a short spike** comparing **krita6-mcp** and **KritaPilot**, then pins one. Acly’s AI Diffusion will already be installed by Afonso. Embedded ComfyUI through the path-proxy, sweep grids into Blind, modularity checks, paint-over provenance.

### Phase 4 — Game assets, evaluation depth, and other model families

Assets screen conditioned on accepted concept art; staged Godot export; character-consistency metrics; DAAM-style maps; optional loss-landscape jobs; Pony, Flux.1, Chroma, and Anima can be evaluated against the §6.6 criteria. **NoobAI-XL** and **FLUX.2 [dev]** stay out of the ledger and out of `game/` under the existing `excluded_models` row (owner decision 2026-10-14). An evaluation checkout is not permission to train on them. Nothing here replaces Illustrious as primary unless a later owner decision says so.

### Phase 5 — Scale and optional extras

If the catalog outgrows SQLite + LanceDB: Postgres/pgvector or Qdrant, Prefect. A rented GPU is optional and is not required given five local 24 GB cards. Privacy, ToS, and the §10.2 filter rules do not relax.

## 12. Risks

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Over-strict age filter emptying a dataset or stripping `1girl` from captions | This has already happened: almost everything failed, or generation degraded to blobs | Exact whole-tag matching only; allowlist of count/gender tags; minimal versioned deny list; no caption word-lists; CI fixture and a desk pass-rate alert at < 90% SFW (§10.2) |
| Under-strict filter on Rule 34-style sources letting minor-coded tags through | Unacceptable | Exact hard deny list at pre-download and on predicted tags; soft age signals on explicit images go to review; mandatory manual review before any explicit training snapshot |
| Character block misses an untagged Megumin, or SigLIP confuses an unblocked adult (e.g. Darkness) | A minor-coded character enters the catalog, or a mature character is auto-removed | Three matching layers; adjustable thresholds; owner-reviewed seed and refs; per-character hit counts; fixture that drops `megumin_(konosuba)` and keeps a clean `darkness_(konosuba)`; §10.2 still applies to every unblocked character |
| ToS or robots violations | Legal and account-ban risk; against §10 | Allowlist, official APIs, owner's own logins, gallery-dl intervals, dry-run, no bypass tools |
| Artgate T0 rules blocking legitimate T2 dataset work, or a careless retune weakening the hard deny list | Either stalls the pipeline or creates a safety hole | Split T0 prompt screening from the §10.2 tag filter; tests for both; `1girl` never blocked |
| A crawl job’s tags are treated as a way to loosen §10.2–§10.4, or untagged-path discards are archived | Safety hole, or a disk full of rejected Reddit/Pixiv files | Transient queries are job-scoped only; validation rejects any bypass; permanent filters always run on matches; non-matches are deleted from temp immediately and never archived; stats split query drops from permanent drops (§6.1.1) |
| GPU contention or OOM across the visible pool (two cards now, five later) | Mixed SKUs and concurrent jobs; MVP DDP uses the two connected 3090 Tis | Lease pool auto-scales 2→5; homogeneous DDP when SKUs match; exclusive leases; mixed pair allowed with a warning; 27B preset takes a multi-card lease |
| Mixed 3090 + 3090 Ti DDP slower or unstable | Wasted runs; only once the 3090s join (the MVP pair is 2× Ti) | Prefer matching SKUs when enough of one kind are present; mixed allowed with an explicit flag and a warning |
| SSD filling up, including disks that also hold non-project files | Training caches stall, or other workstation data is crowded out | Project-scoped subdirectories only (never whole-disk, no wipe or format); configurable roots; quotas and free-space guards that refuse a job rather than fill a shared disk; retention sweeper; demote old checkpoints; never archive hard-deny drops to “free space” |
| Remote bind exposed to the WAN, or a partner token shared or stolen | The catalog includes explicit data; partners are on Windows clients | Loopback default; SSH first, Tailscale recommended next; no Funnel, no router forward; per-account tokens plus TLS off-loopback; roles and an audit log; crawl secrets never leave the workstation (§5.5) |
| Aesthetic scorers biased toward AI-smooth images | Style LoRA could drift | Two scorers, owner ratings, Blind reviews, do not auto-delete low scores |
| Stitcher artefacts on anime pans | Bad training images | Owner accepts stitches; pHash pre-filter; translation-only fallback |
| Accidental training starts from the desk | Overwriting a good run, saturating GPUs | Confirm dialog, gate, lease check, role check, cancel, dry-run default for crawls |
| Windows client drift, or a partner over-privileged | Partners cannot use the desk, or a partner can flip safety / paid / cloud switches | First-class Windows Tauri and browser builds with CI; default `partner` role is read-and-curate, not admin; owner grants start-training and T2 confirm explicitly |
| Scope creep (Flux, Prefect, cloud, FiftyOne, loss landscapes, tailnet bind) | MVP never lands | Phase 1 freeze: Illustrious **Character 1** LoRA, **2-GPU DDP**, English captions with `rp_<name>`, local, first-party charts, SSH forward; Tailscale and the tailnet bind stay out of the freeze |
| Control stdlib server, SSE, and Comfy WebSocket proxy | Implementation friction | Isolated HTTP-layer migration to Starlette if needed; domain code stays |
| Unpinned Comfy nodes or trainers | Irreproducible art | Same lockfile discipline as v0 |
| Licence and attribution gaps | Cannot ship descendants | Manifest fields required; unknown licence = production blocker |
| MCP applying Krita pixels unattended | Unwanted edits | Apply is a confirmed tool; banner in the desk |

## 13. Open owner decisions

The 13 November 2026 decisions in the list at the top are settled. The review round the same day did **not** close everything. The items below are **not** decided. Each states the options and who proposed them. This plan does not pick.

1. **Promote-time adult appearance check for every T1 and T2 image.** Today the written rule requires that check for explicit images. Claude, Gemini, Composer, and Kimi propose it for every image that enters a T1 or T2 snapshot, including SFW rows, with no new auto-delete. Not decided.
2. **Where the §10.3 switch lives.** The section text puts a per-job and per-source switch on the Crawl screen. Claude, Codex, Composer, and Grok propose owner settings only, with the Crawl screen showing a locked row that can read OFF. Not decided.
3. **§10.4 layer 3 (SigLIP).** The section text auto-deletes on similarity. Claude, Grok, Composer, and Kimi propose sending those hits to review, or deferring the layer until an untagged source is actually in use. Layers 1 and 2 stay as written. Not decided.
4. **How narrow Phase 1 is.** Reviewers describe a first loop of folder import, tag captions, the dataset gate, a 2-GPU DDP spike, and a fixed eval grid, and they list JoyCaption, LanceDB, natural-language search, aesthetic scorers, partner accounts, Windows CI, and the Comfy WebSocket proxy as deferrable. Codex and Kimi say that loop must not be called "MVP done" if Windows clients, partner accounts, or the visible-filter UI are dropped. Owner decisions 7 and 19 stay as written. Not decided.
5. **Training-data licence risk.** Claude proposes a per-source `training_use` flag (allowed / forbidden / unclear) before an adapter ships. Kimi proposes a risk row for training a paid game's adapters on other artists' work, and a choice about a legal review before 1.0. Not decided. The existing rule that unknown licence is a `production_blocker` stays.
6. **Character 1 set shape.** Kimi proposes a target image count and a yes or no on kohya regularisation images, because a set made only of renders from the same base model can copy that model's artefacts. Not decided. Folder import as the identity source is already stated in §6.6.
7. **Pass-rate alarm details.** The plan already alerts below 90% SFW. Claude, Grok, Composer, and Kimi ask for the sample source, the count, and the cadence. Grok asks not to write a higher target, such as 98%, until the owner picks the number. Not decided.
8. **Which checkpoint the Character 1 run loads.** The lock contains `Illustrious-XL-v2.0` and `WAI-Nsfw-Illustrious-16`. Gemini and Kimi note that `train_lora.sh` asserts one checkpoint key and will not start. This plan does not choose the file.
9. Removed by the owner (2026-11-14). §10.3 is an exact artist-identity list; nothing in it is scored.
10. **Two-card lease versus the written five-card placement rules.** Claude, Grok, and Mistral propose a static two-card lock until the other cards are cabled. Owner decision 1 still says the pool scales to five. Not decided.
11. **Partner SSH account shape.** Claude and Gemini propose a no-shell account limited to forwarding port 8877. The plan does not choose that against a normal login.

Operational leftovers that are not new choices:

- The Reddit category in `sources.yaml` stays empty until names are pasted. The files under `pipeline/docs/research/` are a candidate list. Their key is `research_candidates`. A loader must refuse to treat that file as `sources.yaml`.
- The §10.4 block seed is still for the owner to review. Megumin remains a block. Anya, Koneko, and Nezuko are review rules (§10.4). This plan does not invent further names.
- Partner grants for starting training or T2 `adult_confirm` stay as the defaults in §5.5 until use shows otherwise.

## 14. Review reconciliation

| Proposal | Reviewer(s) | Status |
| --- | --- | --- |
| One normaliser; do not copy the lock's school terms or unconditional `aged down` onto ingest | Cursor, Grok, Gemini, Kimi, Codex, Composer, Mistral | Applied. §10.2 states the shipped fold and the exact-token rule. `young` and `aged_down` are review tags by owner decision, not by this table. |
| `control/` starts workers and does not import the package; Phase 1 polls a metrics file | Cursor, Mistral, Kimi | Applied (§4.1, §5.1). |
| Danbooru two-tag cap: client-side permanent filters are mandatory; Show effective query splits sent from client-side; stats do not invent unobserved drops; never push `-aged_down` | Cursor, Gemini, Codex, Kimi | Applied (§6.1.1). |
| Skip log instead of deny fields on the image row; partners see counts | Cursor, Codex, Kimi | Applied (§7.1). |
| Delete on `adult_review: failed`; re-screen deletes on a list change | Claude, Composer, Kimi | Applied (§3.2, §7.1). |
| Hard-deny tag beats a review tag, including on push-down | Mistral, and the aged_down owner note | Applied (§6.1.1, §10.2, §10.4). |
| One blocked character drops the whole post | Gemini, Grok | Applied (§10.4). |
| Character 1 identity set is folder import | Claude, Grok, Kimi, Composer | Applied (§6.6, §11). |
| DDP spike records per-rank batch, grad accumulation, effective batch, and learning rate; no silent one-card fallback | Cursor, Codex, Kimi | Applied as a requirement (§6.6). Which checkpoint file is open (§13.8). |
| Research file key is `research_candidates`; a loader must refuse a paste into `sources.yaml` | Mistral | Applied (research YAML, README, §13). |
| Per-crawl temp cap; append-only audit log; `no-store` on partner image routes; test that uploads stay off while W&B/HF are off | Mistral, Gemini | Applied as requirements (§5.5, §6.1.1, §6.7). |
| Stale `pipeline/architecture_plan.md` path; false `check_dataset.py` fold | Cursor, Kimi, Mistral | Applied. |
| Anya, Koneko, and Nezuko are review rules, not blocks. Megumin stays a block | Afonso, 13 Nov 2026 | Applied (§10.4 and the research files). Not a review proposal. |
| Promote-time appearance check for every T1/T2 image | Claude, Gemini, Composer, Kimi | Open for owner (§13.1). |
| §10.3 switch only in owner settings | Claude, Codex, Composer, Grok | Open for owner (§13.2). |
| Defer or soften §10.4 layer 3 auto-delete | Claude, Grok, Composer, Kimi | Open for owner (§13.3). |
| Narrow Phase 1 and the deferral list, without redefining MVP | All seven; Codex and Kimi on the MVP label | Open for owner (§13.4). |
| Licence / training-use risk row | Claude, Kimi | Open for owner (§13.5). |
| Regularisation images and Character 1 set size | Kimi | Open for owner (§13.6). |
| Pass-rate sample, cadence, and any target above the 90% alarm | Claude, Grok, Composer, Kimi | Open for owner (§13.7). |
| 98% written into the plan now | Claude (example); Grok asked not to | Declined until the owner picks a number. |
| Auto-merge `lora_policy.deny_tags` into the ingest list | Raised as a risk, rejected by Cursor, Grok, Kimi | Declined. It would put `young` back and would hard-drop `aged_down`. |
| Blanket character blocks for Anya, Koneko, or Nezuko | Earlier notes in this PR | Declined. Afonso, 13 Nov 2026: each appears later as a mature woman. |

---

*End of design draft. Open choices are in §13. They are not decided here.*
