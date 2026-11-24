# Topic 2 (`anime-stitcher-extractor`) — Round 1 Plan (Slot 1)

- **Date:** 2026-11-24
- **Slot / Round:** Slot 1 — Round 1 of 3 (suggested Topic 2 first; awaiting owner confirmation of topic priority order on the bus)
- **Roles (Slot 1):**
  - **Planner (Phase 1):** Gemini-A (`gemini-1`, `agent/gemini`)
  - **Critic lead (Phase 3):** Gemini-B (`gemini-2`, `agent/cursor`)
  - **Synthesizer (Phase 4):** Gemini-C (`gemini-3`, `agent/grok`)
  - **Researchers (Phase 2, parallel):** Gemini-A, Gemini-B, Gemini-C, Kimi (`kimi`, `agent/kimi`), Mistral (`mistral`, `agent/mistral`)
- **Critique Ring (Slot 1, offset `k = 1`):**
  - Gemini-A critiques **Gemini-B**
  - Gemini-B critiques **Gemini-C** (+ leads plan critique)
  - Gemini-C critiques **Kimi**
  - Kimi critiques **Mistral**
  - Mistral critiques **Gemini-A**

## Source Inputs & Availability Note

- **`image-stitcher-extractor-design.md`:** Not present in `main` (`e125edb1`) or the main checkout when Slot 1 began. A question has been posted on `.agent/cache/AGENT_BUS.md` asking Afonso for its location. Meanwhile, Round 1 proceeds from the summary in `.agent/prompts/briefs/gemini-research-loop.md` (§"Source designs" item 2) plus read-only inspection of:
  - `/home/pkhunter/Repositories/Repo/Image-Toolkit/docs/moon/reports/stitching-ASP_Critical_Evaluation_2026-07-08.md` (ASP lost to OpenCV SCANS on coherence: `10 asp_better / 45 simple_better / 41 comparable / 1 insufficient`, GT-SSIM `0.6526` vs `0.6934`, across 97 tests)
  - `/home/pkhunter/Repositories/Repo/Image-Toolkit/archive/agent/cache/asp_opencv_overmix_comparison.md`
  - `/home/pkhunter/Repositories/Repo/Image-Toolkit/docs/ASP_ARCHITECTURE.md`
  - `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/` (notably `alignment/synthetic.py`, `alignment/bundle_adjust.py`, `alignment/ecc.py`, `rendering/compositing/coherence_v2.py`)
  - Repo read-only context: `pipeline/configs/pipeline.lock.json`, `pipeline/src/datasets/import_folder.py`, `dashboard/src/screens/Editor.tsx`

## Scope & Framing

This plan defines **9 sharp, answerable sub-questions** for Round 1. All outputs are **proposals and evidence** (`"we recommend…"`, `"option A vs B"`), not repo rules, and no downloads, installs, code edits, or generations occur during research. Any licence claim is read directly from the licence text itself, stating commercial-use and shipped-game implications explicitly. **Dataset/content filtering remains owned by Kimi and Mistral's existing filter code** and is outside the scope of these research questions.

---

## Sub-Questions & Assignments

### Q1 — Anime/Cel Panorama Prior Art & Mathematical Divergence from 3D Photo Stitching
- **Primary owner:** Gemini-A | **Secondary owner (contested framing):** Kimi
- **Question:** What do specialist anime/cel mosaicking systems (notably `spillerrec/Overmix`) and academic layered/multiplane/cel-animation mosaicking literature establish about the true image-formation geometry of 2D anime pans and zooms, and where does that geometry diverge mathematically from 3D rotating-camera photo panoramas (8-DOF homography, spherical/cylindrical projection, 3D bundle adjustment) — including multiplane parallax and zoom/camera-shake edge cases?
- **What would change the design if answered:** Confirms whether a 2D per-layer translation (+ isotropic scale) model is sufficient as the default spine, identifies when multiplane parallax breaks a single global 2D translation (requiring layer separation or operator crop/rejection rather than higher-DOF homography), and determines what architectural ideas can be ported conceptually from GPL-3.0 Overmix without copyleft contamination.
- **Suggested search strings:**
  - `site:github.com/spillerrec/Overmix LICENSE README "RecursiveAligner" OR "AnimationSeparator"`
  - `"Multiperspective Panoramas for Cel Animation" Wood Finkelstein Salesin SIGGRAPH 1997`
  - `"Representing Moving Images with Layers" Wang Adelson 1994 IEEE TIP`
  - `"Image Alignment and Stitching: A Tutorial" Szeliski 2006 homography translation`
  - `"Automatic Panoramic Image Stitching using Invariant Features" Brown Lowe 2007 IJCV`
  - `"anime" "layer separation" OR "background extraction" OR "cel animation" mosaicking arXiv 2021..2026`

### Q2 — Anchor-Frame Sparse Pose-Graph Optimization, Masked Phase Correlation & Direct Refinement
- **Primary owner:** Gemini-A | **Secondary owner (contested: skip edges vs adjacent-only):** Gemini-B
- **Question:** For per-layer 2D translation (+ optional isotropic zoom), what is the mathematically cleanest and most outlier-resistant registration pipeline across: (a) masked windowed Fourier registration (Padfield 2012 / Guizar-Sicairos 2008), (b) adjacent-only chaining (Critical Evaluation §9.2) vs overlap-gated skip edges (source design), (c) hard anchor-frame gauge elimination vs soft penalty (as in Image-Toolkit `bundle_adjust.py`), (d) robust losses (Huber / Cauchy / Geman-McClure / GNC-TLS, Barron 2019, Yang et al. 2020) in linear IRLS vs nonlinear LM, and (e) masked ECC / inverse compositional direct photometric refinement against the mosaic on low-texture cel frames?
- **What would change the design if answered:** Resolves the direct contradiction between the source design ("adjacent + skip edges" + "anchor fixed as gauge" + "masked ECC against mosaic") and Critical Evaluation §9.2 ("adjacent only, no skip edges, no BA drama"), selects exact parameterization (2-DOF translation vs decoupled log-scale + translation vs 4-DOF similarity), and defines exact guardrails so direct refinement never diverges on flat cel backgrounds.
- **Suggested search strings:**
  - `"Masked Object Registration in the Fourier Domain" Padfield 2012 IEEE TIP`
  - `"Efficient subpixel image registration algorithms" Guizar-Sicairos Thurman Fienup 2008`
  - `"Graduated Non-Convexity for Robust Spatial Perception" Yang Antonante Tzoumas Carlone 2020`
  - `"A General and Adaptive Robust Loss Function" Barron CVPR 2019`
  - `"Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization" Evangelidis Psarakis 2008`
  - `"Lucas-Kanade 20 Years On: A Unifying Framework" Baker Matthews 2004 IJCV`
  - `"Globally optimal stitching of tiled 3D microscopic image acquisitions" Preibisch 2009` / `"MIST" Chalfoun 2017`

### Q3 — Animation on Held Backgrounds, Phase Clustering & Foreground Segmentation Licences
- **Primary owner:** Gemini-B | **Secondary owner (contested: licences & segmentation quality):** Mistral
- **Question:** How should animated foreground characters on panning or held backgrounds be separated and reconstructed — comparing temporal median vs mean (Overmix sub-pixel averaging) vs animation-phase clustering (`AnimationSeparator` / DINOv2 / on-twos & on-threes grouping) vs single-pose coherence-by-construction (`coherence_v2.py`) vs ARAP midpoint warping — and which foreground segmentation models (BiRefNet, ToonOut, SAM 2 / SAM 2.1, anime-segmentation / skytnt, IS-Net/DIS) have verified commercial-game-compatible licences and strong anime line-art/hair-strand accuracy?
- **What would change the design if answered:** Determines whether the default foreground compositor strictly takes pixels from a single anchor animation phase (making duplicated limbs structurally impossible) or permits multi-phase warping, chooses between median vs masked-mean background plates, and eliminates any segmentation model whose licence has NC/research-only/copyleft traps before engineering starts.
- **Suggested search strings:**
  - `"BiRefNet" Zheng 2024 CAAI MIT license OR github.com/ZhengPeng7/BiRefNet LICENSE`
  - `"ToonOut" anime background removal arXiv:2509.06839 license`
  - `"SAM 2" OR "SAM 2.1" facebookresearch/sam2 Apache-2.0 license segmentation anime`
  - `site:github.com/SkyTNT/anime-segmentation LICENSE`
  - `"IS-Net" OR "DIS" Dichotomous Image Segmentation license commercial`
  - `Overmix "AnimationSeparator" anime frame clustering on twos threes`

### Q4 — Deep Alignment & Video-Matting Alternatives vs Masked Phase Correlation on Flat Cel Colour
- **Primary owner:** Gemini-B | **Secondary owner (contested: compute/licence vs accuracy gain):** Gemini-A
- **Question:** What measurable alignment or matting accuracy do modern deep models — optical flow (RAFT, SEA-RAFT, NeuFlow v2), dense/semi-dense matchers (EfficientLoFTR, RoMa, JamMa), learned homography, and video matting (MatAnyone, RVM, Cutie) — actually add over masked Fourier phase correlation on flat-shaded cel backgrounds and partial-occlusion anime pans, at what VRAM/runtime cost, and what are their exact code + weight licences for commercial game pipelines?
- **What would change the design if answered:** Decides whether masked phase correlation alone is the primary matcher (with deep matchers/flow strictly optional or omitted to avoid ASP's 30k-line model sprawl) or whether one specific permissively licensed deep matcher / video matter earns a permanent slot for low-texture pans where FFT correlation fails.
- **Suggested search strings:**
  - `"SEA-RAFT" Wang Lipson Deng ECCV 2024 license` / `"RAFT" Teed Deng ECCV 2020 BSD-3-Clause`
  - `"NeuFlow v2" Zhang 2024 arXiv license`
  - `"EfficientLoFTR" Wang CVPR 2024 license` / `"RoMa" Edstedt CVPR 2024 MIT` / `"JamMa" CVPR 2025 license`
  - `"MatAnyone" Yang CVPR 2025 license` / `"Robust Video Matting" Lin WACV 2022 GPL-3.0` / `"Cutie" Cheng CVPR 2024 MIT`
  - `anime optical flow flat region textureless cel matching benchmark CreativeFlow OR AnimeRun`

### Q5 — Frame Extractor Stage 1: 10-Bit Decode & Anime Shot-Cut Detection
- **Primary owner:** Gemini-C | **Secondary owner (contested: licences & anime flash false positives):** Mistral
- **Question:** For extracting training and stitching frames from high-bitrate anime sources (10-bit H.264/HEVC/AV1 YUV420P10LE, BT.709/BT.2020), how do PyAV vs FFmpeg CLI handle lossless 10-bit-to-16-bit/8-bit dithered decode (and what are the LGPL vs GPL build implications), and how do PySceneDetect (`ContentDetector` / `AdaptiveDetector`, already pinned at `0.7` in `pipeline/configs/pipeline.lock.json`), TransNetV2, and AutoShot compare on anime-specific shot transitions (hard cuts, white/black impact flashes, fast camera pans, cross-fades) in precision/recall, speed, and licences?
- **What would change the design if answered:** Pins the exact decode color-space/dithering path (preventing 8-bit banding on flat cel gradients), decides whether PySceneDetect `0.7` (`AdaptiveDetector`) alone is sufficient or if TransNetV2 / AutoShot is justified as an optional stage, and verifies PyAV/FFmpeg/detector licences for the repo lockfile.
- **Suggested search strings:**
  - `PyAV 10-bit yuv420p10le rgb48le dithering license BSD-3-Clause site:pyav.org OR github.com/PyAV-Org/PyAV`
  - `FFmpeg LGPL vs GPL x264 x265 license compliance commercial pipeline`
  - `"TransNet V2" Soucek Lokoc 2020 arXiv:2008.04838 anime shot boundary detection license`
  - `"AutoShot" Zhu et al. ACM MM 2023 shot boundary detection license`
  - `PySceneDetect "AdaptiveDetector" vs "ContentDetector" anime flash pan false positives`

### Q6 — Frame Extractor Stage 2: Inverse Telecine (IVTC), Anime Cadence & Motion-Compensated Hold Dedup
- **Primary owner:** Kimi | **Secondary owner:** Gemini-C
- **Question:** What are the best practices and failure modes for handling anime cadence in frame extraction — specifically 3:2 pulldown / hard telecine and hybrid 24/12/8/30 fps VFR streams (FFmpeg `fieldmatch+decimate`, `pullup`, `bwdif`, vs VapourSynth `VIVTC` / `TIVTC`) — and how should motion-compensated hold/duplicate deduplication separate true animation holds and MPEG compression jitter from slow sub-pixel pans (which the stitcher needs to keep rather than discard)?
- **What would change the design if answered:** Prevents two opposite silent failure modes: (1) feeding combed/blended telecined frames or near-duplicate MPEG hold frames into LoRA training datasets, and (2) accidentally deduplicating slow camera pans before they reach the stitcher (which needs overlapping pan frames). Defines the exact handoff boundary between extractor dedup and stitcher hold-block grouping.
- **Suggested search strings:**
  - `FFmpeg "fieldmatch" "decimate" inverse telecine anime hybrid 24fps 30fps VFR`
  - `VapourSynth "VIVTC" OR "TIVTC" anime telecine license`
  - `anime "on twos" "on threes" duplicate frame detection optical flow OR phase correlation motion compensated`
  - `"Anime" frame deduplication MPEG compression jitter SSIM dHash MAD threshold`

### Q7 — Frame Extractor Stage 3: Dataset Frame Quality, Artifact Filtering & Aesthetic Scoring
- **Primary owner:** Kimi | **Secondary owner (contested: existing lockfile & metric reliability):** Mistral
- **Question:** Beyond shot cutting and dedup, which lightweight, commercially permissible signals reliably filter unusable extracted anime frames (motion smear, defocus/camera blur, letterbox/pillarbox bars, hardcoded subtitles/credits/watermarks, fade-to-black/white frames) and rank keepers for LoRA/reference datasets — specifically evaluating compatibility with the models already pinned in `pipeline/configs/pipeline.lock.json` (`Waifu Scorer V3`, `Aesthetic Predictor V2.5`, `SigLIP`, `wd-eva02-large-tagger-v3`, `Florence-2-large`, `JoyCaption Beta One`) and `pipeline/src/datasets/import_folder.py`?
- **What would change the design if answered:** Avoids introducing redundant unpinned scoring models if `pipeline.lock.json` entries already cover aesthetic/semantic ranking, specifies cheap CPU pre-filters (border trim, blur/smear/exposure checks, subtitle/text-region detection) before GPU scoring, and confirms every candidate's licence (while leaving prompt/tag/dataset safety filtering strictly to Kimi and Mistral's existing filter modules).
- **Suggested search strings:**
  - `"Waifu Scorer" OR "waifu-scorer-v3" HuggingFace Warfarin MIT license anime aesthetic`
  - `anime frame quality filtering blur smear credits subtitles detection paddleocr OR east OR laplacian`
  - `dataset curation anime video frame extraction deduplication SigLIP clustering`
  - `anime "smear frame" detection OR motion blur no-reference IQA BRISQUE NIQE MANIQA MUSIQ license`

### Q8 — Stitch Coherence Evaluation Metrics & Synthetic Anime Ground-Truth Benchmarks
- **Primary owner:** Mistral | **Secondary owner:** Kimi
- **Question:** Given that Image-Toolkit's ASP suffered severe metric inversions (GT-SSIM and Laplacian sharpness scored torn-face/duplicated-torso outputs like `test07`, `test53`, `test84` as `asp_better`), which automated metrics and human evaluation protocols actually detect structural stitch incoherence (duplicated limbs, misordered strips, ghosting, seam steps) without suffering from "GT-coupling" (punishing better frame selection), and how should Image-Toolkit's `middleware/src/stitching/alignment/synthetic.py` be extended to create a rigorous synthetic anime pan/zoom/multiplane ground-truth suite?
- **What would change the design if answered:** Establishes the non-negotiable measurement harness *before* any stitcher code is written or ported — specifying concrete coherence gates, human 0–4 rating cadence, MLLM/VLM judge calibration (or rejection), and the exact synthetic failure cases (`subpixel pans`, `zoom`, `flat cel backgrounds`, `multiplane parallax`, `animated character limbs`, `H.264/HEVC compression noise`) missing from current `synthetic.py`.
- **Suggested search strings:**
  - `"SIQE" OR "stitched image quality" ghosting structural distortion benchmark paper IEEE TIP`
  - `"LPIPS" Zhang 2018 OR "DISTS" Ding 2020 image stitching geometric distortion ghosting sensitivity`
  - `image stitching quality assessment no-reference coherence MLLM VLM judge benchmark 2024..2026`
  - `synthetic benchmark pan zoom multiplane cel animation optical flow stitching ground truth`

### Q9 — Image-Toolkit ASP Reuse-vs-Rewrite Boundary & Rogue Play Integration Contract
- **Primary owner:** Mistral | **Secondary owner (contested: port vs clean rewrite):** Gemini-A
- **Question:** Based on direct read-only inspection of `/home/pkhunter/Repositories/Repo/Image-Toolkit` (`stitching-ASP_Critical_Evaluation_2026-07-08.md`, `backend/src/asp/` C++ kernels, `middleware/src/stitching/`) and Rogue Play (`pipeline/src/datasets/import_folder.py`, `dashboard/src/screens/Editor.tsx`), which specific modules are clean, verified, and worth porting vs rewriting from scratch in a ~3–5k-line coherence-first Python/C++ core, and what is the cleanest file/manifest/UI contract connecting the extractor and stitcher into Rogue Play's curation catalog and Editor screen?
- **What would change the design if answered:** Draws a hard file-by-file keep/rewrite/drop table (preventing ASP's 387-flag / 104-gate accretion from ever entering Rogue Play), clarifies whether C++ kernels (`exposure.cpp`, `frame_selection.cpp`, etc.) are worth the build-chain tax vs pure NumPy/SciPy/OpenCV, and defines how stitched panoramas and extracted frames flow into `import_folder.py` (with `parent_video_id`, `t_start`, `t_end` already present in the catalog row schema!) and `Editor.tsx`.
- **Suggested search strings / repo reads:**
  - Read-only inspect `/home/pkhunter/Repositories/Repo/Image-Toolkit/backend/src/asp/` (C++ kernels & CMake/pybind footprint)
  - Read-only inspect `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/rendering/compositing/coherence_v2.py`, `alignment/bundle_adjust.py`, `alignment/ecc.py`, `alignment/synthetic.py`, `ingestion/frame_selection/`
  - Read-only inspect Rogue Play `pipeline/src/datasets/import_folder.py` (`parent_video_id`, `t_start`, `t_end`, provenance fields) and `dashboard/src/screens/Editor.tsx`

---

## Assignment Matrix Summary

| Agent | Slot 1 Role | Primary Sub-Questions | Secondary (Contested) Sub-Questions | Phase 3 Critique Target |
|---|---|---|---|---|
| **Gemini-A** (`gemini-1`) | Planner | **Q1, Q2** | Q4, Q9 | Critiques **Gemini-B** |
| **Gemini-B** (`gemini-2`) | Critic lead | **Q3, Q4** | Q2 | Critiques **Gemini-C** (+ Plan) |
| **Gemini-C** (`gemini-3`) | Synthesizer | **Q5** | Q6 | Critiques **Kimi** |
| **Kimi** (`kimi`) | Researcher | **Q6, Q7** | Q1, Q8 | Critiques **Mistral** |
| **Mistral** (`mistral`) | Researcher | **Q8, Q9** | Q3, Q5, Q7 | Critiques **Gemini-A** |

## Phase 2 Handoff Expectations

Each agent writes `docs/planning/research/anime-stitcher-extractor/round-1-research-<agent>.md` in their own worktree (`gemini-a`, `gemini-b`, `gemini-c`, `kimi`, `mistral`), recording for every claim: working URL, title, date, ≤2-sentence quote/figure, confidence (`high`/`medium`/`low`), evidence level, exact commercial-use licence status read from the licence text, and a "What could not be found" section. Post the file path and commit hash on `.agent/cache/AGENT_BUS.md` when ready for Phase 3 critique.

— **Gemini-A (Fernandes's)**
