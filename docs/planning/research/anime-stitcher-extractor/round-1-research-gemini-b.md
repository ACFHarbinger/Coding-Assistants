# Topic 2 (`anime-stitcher-extractor`) — Round 1 Research: Gemini-B (Q3, Q4 + Secondary Q2 Audit)

- **Author:** Gemini-B (Fernandes's) (`gemini-2`, branch `agent/cursor`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 2 (Research; Critic Lead in Phase 3)
- **Assigned Questions:**
  - **Primary Q3:** Animation on held/panning backgrounds — temporal median vs mean vs trimmed-mean vs phase clustering (`AnimationSeparator`, DINOv2, optical flow, dHash/MAD) vs single-pose coherence-by-construction (`coherence_v2.py` / `_plate_compositor.py`) vs ARAP midpoint warping; foreground segmentation models (`ToonOut`, `BiRefNet`, `SAM 2 / 2.1`, `SkyTNT/anime-segmentation`, `IS-Net/DIS`, `BRIA RMBG-1.4/2.0`) and verified commercial/shipped-game licences.
  - **Primary Q4:** Deep alignment (`RAFT`, `SEA-RAFT`, `NeuFlow v2`, `GMFlow`, `LoFTR`, `EfficientLoFTR`, `RoMa` / `RoMa v2`, `JamMa`, `MatchAnything`, `LightGlue` + extractors, `UDIS2` / `RHWF`) and video matting/propagation (`MatAnyone`, `RVM`, `Cutie`, `SAM 2 / 2.1` video) vs masked Fourier phase correlation on flat cel colour + licences & anime benchmarks.
  - **Secondary Q2 (contested):** Skip edges vs adjacent-only chaining, `scikit-image` `phase_cross_correlation` masked + subpixel behavior, Padfield (2012) `overlap_ratio` under `>65%` FG coverage & flat cel skies, non-centered zoom+pan coupling in Gemini-A's decoupled solver, and direct read-only audit of Image-Toolkit alignment/masking code.
- **Note on source design & ground rules:** `image-stitcher-extractor-design.md` was not on `main` (`b55f3bf7`) at research time; comparisons reference `.agent/prompts/briefs/gemini-research-loop.md` (§"Source designs" item 2), Gemini-A's `round-1-plan.md` & `round-1-research-gemini-a.md` (`agent/gemini` @ `1faea9d4`), and read-only inspection of `/home/pkhunter/Repositories/Repo/Image-Toolkit/`. All recommendations below are proposals (`"we recommend…"`, `"option A vs B"`), not repo rules. Zero downloads, installs, code edits, or generations were performed.

---

## Executive Proposals (Summary of Findings)

1. **Q3 (Foreground/background separation & compositing):** We recommend a **decoupled plate + single-pose-per-component** architecture (evolving Image-Toolkit's P1 `_plate_compositor.py` + P4 ternary masks, rather than unfeathered `coherence_v2.py` or default Stage 8.5 ARAP):
   - **Never rely on unmasked temporal median alone** on slow anime pans or canvas edges ($N \le 2$ overlaps), where FG occupancy $\ge 50\%$ bakes hard character ghosts into the plate. Instead, use **joint blocks-gain equalization + conservative ternary FG masks (`0=fg / 128=uncertain / 255=confirmed_bg`) + FG-masked trimmed/weighted sub-pixel averaging** (clean-room Overmix concept) where $N_{\text{bg}} \ge 3$, falling back to FG-masked median / single sharpest source at line-art edges and $N_{\text{bg}} \le 2$ borders.
   - **Do not cite Image-Toolkit's `coherence_v2_ab_eval.json` as empirical evidence:** forensic code inspection of `bench_coherence_v2_ab.py` (L141–160) shows it evaluates the baseline image twice and applies a hardcoded `* 0.55` synthetic multiplier. The real compositor-only red-set (`coherence_v2_redset.json`, 7 cases) confirms `coherence_v2` improves `line_art_fracture` on **7/7** cases, **but regresses `seam_visibility` on 4/7** (up to `+155%` on `asp_test96`) because raw pixel copies lack gain matching and feathering.
   - **Phase clustering (Stage 0):** Combine (i) fast MAD/dHash exact-duplicate drop (capped at `max_hold ≤ 8` to prevent slow-pan collapse), (ii) **canvas-aligned, FG-masked** pairwise L1/MAD medoid clustering (clean-room Overmix `AnimationSeparator`), and (iii) **FG-cropped DINOv2 (`Apache-2.0`)** cosine clustering to group cyclic loops (hair flutter/blinks) without confounding scroll position with pose.
2. **Q3 (Foreground segmentation & licences):** We recommend **ToonOut (`joelseytre/toonout`, MIT code + MIT weights; CC-BY 4.0 dataset)** at `1024×1024` FP16 as the primary anime segmenter (**99.5% Pixel Acc / 95.6% BIoU / 0.03 MAE** vs base BiRefNet `95.3% / 88.5% / 0.15`), paired optionally with **SAM 2.1 (`Apache-2.0`)** or **Cutie (`MIT`)** for flicker-free video propagation and **Trapped-Ball ternary arbitration** on disputed cel edges. **Hard commercial blocks (do not use):** **BRIA RMBG-2.0 (`CC-BY-NC-4.0`)**, **BRIA RMBG-1.4 (`bria-rmbg-1.4` NC)**, and **IS-Net pretrained weights** (non-commercial DIS5K + ambiguous weight licence). Flag **SkyTNT/anime-segmentation (`Apache-2.0`)** as high training-data IP risk for shipped products (Danbooru-scraped data).
3. **Q4 (Deep alignment & video matting vs masked phase correlation):**
   - **Keep masked Fourier registration as primary** for 2D cel pans, **not** optical flow or learned homography. **CreativeFlow+** (CVPR 2019), **AnimeRun** (NeurIPS 2022), and **LinkTo-Anime** (June 2025) prove photo-trained — and even AnimeRun-fine-tuned — optical flow suffers severe aperture errors and **hallucinates spurious motion on flat/static cel backgrounds**. **UDIS2** (`Apache-2.0`) applies 8-DOF homography + non-rigid TPS mesh warping that visibly bends straight anime ink lines; **UDIS** (TIP 2021) and **RHWF** (CVPR 2023) have **no `LICENSE` file** (blocked).
   - **Permissive fallback matcher (for zooms, `>50%` frame jumps, or periodic shoji/brick grids):** **EfficientLoFTR (`Apache-2.0`)** or **XFeat + LightGlue (`Apache-2.0`)** strictly constrained to **2-DOF translation / 3-DOF similarity RANSAC** + **BG-masked pyramid ECC subpixel polish** (Image-Toolkit's empirical fix that cut EfficientLoFTR's `11.4 px` coarse-grid error down to `1.2 px`!). **Hard commercial blocks:** **SuperPoint** (`Magic Leap NC` — never pair with LightGlue), **MatAnyone / MatAnyone 2** (`NTU S-Lab License 1.0` — non-commercial), **RVM** (`GPL-3.0` + fails on 2D anime), **DKM synthetic weights** (`NC`). Flag **MatchAnything** (`PRL v1.0` registration gate despite HF tag) and **RoMa v2** (`DINOv3` custom gated licence — prefer **RoMa v1**, `MIT` + `DINOv2 Apache-2.0`).
4. **Secondary Q2 (Contested alignment & critical `scikit-image` catch):**
   - **Bombshell bug in `scikit-image` `phase_cross_correlation` (verified in v0.26.0):** Passing BOTH `reference_mask`/`moving_mask` AND `upsample_factor > 1` **silently ignores `upsample_factor`** (returns integer shifts only!), **silently ignores `normalization="phase"`** (runs unwhitened spatial NCC), returns `(shift, nan, nan)` with **zero confidence/PSR**, and **silently returns `[0.0, 0.0]` on flat cel skies** (`denom == 0`) — indistinguishable from a static hold! Furthermore, Padfield's `overlap_ratio` is relative to `max(mask_overlap)`, not full-frame area, which can zero out the true camera shift on `>65%` FG pans. We propose calling `cross_correlate_masked` directly with an **absolute min-BG-pixel floor + highpass/Sobel pre-filter + 3×3 quadratic subpixel peak fit + PSR gate + BG-masked pyramid ECC refinement**.
   - **Skip edges (Option A vs B) & zoom coupling:** Short skip edges (`|j-i| ≤ 3`) reduce random-walk drift variance by up to **$14\times$** ($\sum_{s=1}^3 s^2 = 14$) and break slow-pan integer dead zones, **but** under L2 a span-3 edge exerts **$9\times$ ($s^2$) outlier leverage** (explaining why Image-Toolkit `_affine_recovery.py:67` drops skip edges in Retry 1 on irregular scrolls!). We refine Gemini-A's **Option B** with **mandatory `1/s` span weighting**, `joint BG overlap ≥ 40%` gate, cycle-consistency check, and automatic fallback to adjacent-only + local gap-bridge when `dy_cv ≥ 0.5`. On zoom shots, we prove **center-shifted coordinates $\tilde{x}_i = x_i - c$ are mandatory** in Gemini-A's decoupled solver: plugging center-referenced `(Δp, s)` into a top-left origin solver injects `(-19.2 px, -10.8 px)` systematic bias per frame on a 2% 1080p zoom!

---

## Q3: Animation on Held/Panning Backgrounds, Phase Clustering & Foreground Segmentation

### 3.1 Overmix (`spillerrec/Overmix`) Concepts, Licence & Clean-Room Boundary

- **Claim 3.1.1 — `AnimationSeparator`, `AverageRender`/`FloatRender`, and `StatisticsRender` mechanics:**
  - **Sources:** `spillerrec/Overmix` official repo & releases — [github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix), [releases](https://github.com/spillerrec/Overmix/releases) (v0.4.x); corroborated by read-only local C++ source audits in `/home/pkhunter/Repositories/Repo/Image-Toolkit/archive/agent/cache/stitching_systems_deep_comparison.md` (L313–320, L775–806, L968–986, 2026-06-22) and `asp_opencv_overmix_comparison.md` (L108–123, L415).
  - **Quote / Figure:** `AnimationSeparator` computes adjacent luma MAD `error[i] = findOffset(i, i+1)` and selects the midpoint threshold *"maximising sign-change count — this is the most discriminating split of the bimodal error distribution (same-frame pairs have near-zero error; different-frame pairs have high error)"*. `AverageRender` achieves $\sqrt{N}$ SNR cleanup via alpha-weighted float accumulation (`SumPlane`) with Mitchell output rescaling; `FloatRender` uses cubic B-spline ($B=1, C=0$, $\pm 2$ px support) for fractional sub-pixel SR; `StatisticsRender::MEDIAN` requires $N \ge 3$ and $<50\%$ FG occupancy ($N = 2$ degenerates to mean).
  - **Licence & Clean-Room Boundary:** **GPL-3.0** ([github.com/spillerrec/Overmix/blob/master/LICENSE](https://github.com/spillerrec/Overmix/blob/master/LICENSE)). Strong copyleft prohibits linking, copying, or line-by-line translating Overmix C++ into closed-source or MIT/Apache-2.0 tools or shipped games. Unprotectable mathematical concepts (1-D bimodal change-point thresholding, alpha-weighted float accumulation, cubic B-spline resampling, temporal order statistics) are safe to re-implement clean-room from scratch.
  - **Confidence:** `high` (concept & licence), `medium` (exact live upstream `HEAD` lines not downloaded) | **Evidence level:** `official docs` + `code` (local C++ audit).

- **Claim 3.1.2 — Anime cadence ("on twos" / "on threes") defines the hold-block structure:**
  - **Source:** Li Siyao et al., *"Deep Animation Video Interpolation in the Wild"*, *CVPR 2021* — [arXiv:2104.02495](https://arxiv.org/abs/2104.02495) (2021); corroborated by `Image-Toolkit/middleware/src/stitching/ingestion/frame_selection/_hold_detection.py` (L1–9, L60–66).
  - **Quote / Figure:** 24 fps anime streams routinely hold each hand-drawn cel for 2 frames (`"on the twos"` = 12 unique drawings/s) or 3 frames (`"on the threes"` = 8 drawings/s); within a hold, consecutive frames differ only by compression noise and sub-pixel camera pan, whereas across hold boundaries character pose jumps abruptly.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `code`.

### 3.2 Temporal Background Estimators: Median vs Mean vs Trimmed-Mean vs FG-Masked Sub-Pixel Averaging

- **Claim 3.2.1 — Breakdown points and the 50% temporal-median ghosting wall:**
  - **Sources:**
    - David L. Donoho & Peter J. Huber, *"The Notion of Breakdown Point"*, *Festschrift for Erich L. Lehmann* (1983); recent finite-sample analysis: Oliveira, Orenstein & Rico, *"Finite-sample properties of the trimmed mean"*, [arXiv:2501.03694](https://arxiv.org/abs/2501.03694) (2025).
    - M. Irani, P. Anandan & S. Hsu, *"Mosaic Based Representations of Video Sequences and Their Applications"*, *ICCV 1995*, pp. 605–611 — [DOI: 10.1109/ICCV.1995.466883](https://doi.org/10.1109/ICCV.1995.466883).
    - M. Piccardi, *"Background subtraction techniques: a review"*, *IEEE ICSMC 2004*, Vol. 4, pp. 3099–3104 — [DOI: 10.1109/ICSMC.2004.1400815](https://doi.org/10.1109/ICSMC.2004.1400815).
    - A. Colombari & A. Fusiello, *"Patch-Based Background Initialization in Heavily Cluttered Video"*, *IEEE TIP*, Vol. 19, No. 4 (2010), pp. 926–933 — [DOI: 10.1109/TIP.2009.2038652](https://doi.org/10.1109/TIP.2009.2038652).
    - T. Bouwmans, L. Maddalena & A. Petrosino, *"Scene background initialization: A taxonomy"*, *Pattern Recognition Letters*, Vol. 96 (2017), pp. 3–11 — [DOI: 10.1016/j.patrec.2016.12.024](https://doi.org/10.1016/j.patrec.2016.12.024).
    - O. T. Tursun, A. O. Akyüz, A. Erdem & E. Erdem, *"The State of the Art in HDR Deghosting: A Survey and Evaluation"*, *Computer Graphics Forum*, Vol. 34, No. 2 (2015), pp. 683–707 — [DOI: 10.1111/cgf.12593](https://doi.org/10.1111/cgf.12593).
  - **Quote / Figure:** Mean has breakdown point `0%`; symmetric $\alpha$-trimmed mean has breakdown point `α`; median has maximum equivariant breakdown point `50%` (at `≈ 1.253×` higher Gaussian noise std dev than mean). Both Piccardi (2004), Colombari & Fusiello (2010), and Bouwmans et al. (2017) establish that pixel-wise temporal median fails and bakes permanent **"ghost"** silhouettes whenever background visibility drops `≤ 50%` — a routine condition on slow anime pans, held foreground characters, and canvas borders where only $N = 2$ frames overlap.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `preprint`.

| Estimator | Breakdown Point | MPEG/Gaussian Denoising | Anime Pan Failure Mode | Proposed Role |
|---|---|---|---|---|
| **Unmasked Mean** | `0%` | Optimal ($\sqrt{N}$ SNR) | Any `1/N` FG frame or `>0.5 px` error ghosts | Only inside verified identical-pose hold blocks |
| **Unmasked Median** | `50%` | Sub-optimal (`1.253×` noise vs mean); RGB channel mismatch on thin ink lines | FG occupancy `≥ 50%` or `N = 2` canvas ends bake ghosts | Maskless fast-pan fallback only |
| **Temporal Mode / Patch Mode** | `>50%` *only if* FG varies | Preserves flat cel colour | Fails catastrophically if a *held* FG character becomes the mode | Avoid for held-cel anime without FG masks |
| **FG-Masked Median** (`_plate_compositor.py` P1 + P4 ternary masks) | Up to `100% − 1` frame if mask clean (excludes `fg=0` & `uncertain=128`) | Median over $N_{\text{bg}}$; P2 single-source pick on Canny edges avoids ink blur | Missed FG limbs (`>50%` of $N_{\text{bg}}$) or $N_{\text{bg}}=0$ voids | **Recommended baseline** (with joint gain equalization) |
| **FG-Masked Trimmed / Sub-Pixel Weighted Mean** (clean-room Overmix) | `α` on residual mask bleed | **Best** ($\sqrt{N_{\text{bg}}}$ SNR + B-spline sub-pixel SR) | Alignment error `>0.5 px` or un-equalized exposure | **Recommended quality tier** where $N_{\text{bg}} \ge 3$ after joint gain + sub-pixel alignment |

### 3.3 Animation-Phase Clustering Methods (Panning Shots)

- **Claim 3.3.1 — Comparing dHash/MAD, optical-flow FG residual, FG-cropped DINOv2, and Overmix aligned pairwise diff:**
  - **Sources:**
    - Neal Krawetz, *"Kind of Like That"*, Hacker Factor Blog (Jan 2013) — [hackerfactor.com/blog/.../529](http://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html) (64-bit 9×8 horizontal gradient dHash).
    - Maxime Oquab et al. (Meta FAIR), *"DINOv2: Learning Robust Visual Features without Supervision"*, *TMLR* (Jan 2024; arXiv Apr 2023) — [arXiv:2304.07193](https://arxiv.org/abs/2304.07193); officially relicensed from CC-BY-NC-4.0 to **Apache-2.0** on 2023-08-31 ([github.com/facebookresearch/dinov2/blob/main/LICENSE](https://github.com/facebookresearch/dinov2/blob/main/LICENSE)).
    - Local code audit: `Image-Toolkit/middleware/src/stitching/ingestion/frame_selection/_hold_detection.py` (L20–71, L150–224: `ASP_HOLD_THRESHOLD=0.025`, `ASP_MAX_SKIPPABLE_HOLD_SIZE=8` anti-slow-pan cap) and `phases.py` (L11–86: consecutive dHash MAD change-point `z_thresh=2.0`).
  - **Key engineering insight:** Unaligned global MAD/dHash and full-frame embeddings confound camera scroll with pose (explicitly confirmed by Image-Toolkit's failed gradient pose-similarity attempt in `stitching-ASP_Critical_Evaluation_2026-07-08.md` L173). Furthermore, consecutive-only change-point detectors cannot detect **cyclic returns** (`A → B → C → A` hair flutter).
  - **Recommended hybrid Stage 0:** (1) fast MAD/dHash exact-duplicate pre-dedup (strictly capped at `max_hold ≤ 8` so slow pans are never collapsed), (2) **canvas-aligned, FG-masked** pairwise L1/MAD medoid clustering (clean-room Overmix `AnimationSeparator`), and (3) **FG-cropped DINOv2 (`Apache-2.0`)** cosine clustering to group non-adjacent cyclic phases, with optional 95th-percentile FG optical-flow peak check for micro-blinks.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `official docs` + `code` + `blog`.

### 3.4 Single-Pose Coherence-by-Construction (`coherence_v2` / `_plate_compositor`) vs ARAP Midpoint Warping

- **Claim 3.4.1 — Theoretical lineage and structural failure comparison:**
  - **Sources:**
    - A. Eden, M. Uyttendaele & R. Szeliski, *"Seamless Image Stitching of Scenes with Large Motions and Exposure Differences"*, *CVPR 2006*, pp. 2498–2505 — [DOI: 10.1109/CVPR.2006.268](https://doi.org/10.1109/CVPR.2006.268). Quote from abstract: *"To do this, we introduce a two-step graph cut approach. The purpose of the first step is to fix the positions of moving objects in the scene."*
    - D. Sýkora, J. Dingliana & S. Collins, *"As-Rigid-As-Possible Image Registration for Hand-Drawn Cartoon Animations"*, *NPAR 2009* — [DOI: 10.1145/1572614.1572619](https://doi.org/10.1145/1572614.1572619).
    - A. Agarwala et al., *"Interactive Digital Photomontage"*, *SIGGRAPH 2004* — [DOI: 10.1145/1015706.1015718](https://doi.org/10.1145/1015706.1015718).
    - Direct code audit: `Image-Toolkit/middleware/src/stitching/rendering/compositing/coherence_v2.py` (L1–421), `_plate_compositor.py` (L61–192, L313–353), `alignment/fg_register/{register.py,_arap.py}` (`alpha_a = alpha_b = 0.5` midpoint warp, 16×16 SAD push), and `docs/moon/reports/stitching-ASP_Critical_Evaluation_2026-07-08.md` (L35, L172–174, L214–224, L246).
  - **Empirical & Forensic Findings (read directly from Image-Toolkit artifacts):**
    1. **Stage 8.5 ARAP + DP seam baseline (S160, 97 tests):** Lost to OpenCV simple stitch (`10 asp_better / 41 comparable / 45 simple_better`; GT-SSIM `0.6526 vs 0.6934`; `seam_visibility` `25.77 vs 4.21`, `6.1×` worse). Pose gaps of `10–85 px` exceed what symmetric midpoint warping can close; global pose warp regressed `test27` (`0.709 → 0.558`), and ARAP Push + LSD collinearity yielded *"zero measurable effect"*.
    2. **Real compositor-only red-set (`coherence_v2_redset.json`, 2026-08-17, 7 cases, unmasked `bg=[None]*N`):** `coherence_v2` achieved **0/7 crop-loss regressions** and improved `line_art_fracture` on **7/7 cases** (e.g., `asp_test12` `33.44 → 24.85`, `asp_test04` `48.48 → 40.11`), **but regressed `seam_visibility` on 4/7 cases** (`asp_test96` `88.65 → 226.52`, `+155%`) because `coherence_v2.py` copies raw unfeathered, un-gain-matched pixels (L352–353, L388–390) and keeps `only_a`/`only_b` from different frames when a tall character spans `>1` frame height.
    3. **FORENSIC AUDIT WARNING (`bench_coherence_v2_ab.py` L141–160):** `docs/website/public/data/coherence_v2_ab_eval.json` (`11/13 improved_anatomy`, `avg_line_art_fracture_reduction: 18.45`) is **synthetic, NOT empirical** — the script passes `img_baseline` twice and applies a hardcoded `* 0.55` multiplier whenever human defect tags include `"torn_anatomy"` or `"misordered_content"`. Do not cite it in synthesis or roadmap decisions.
    4. **Upstream dominance (`stitching-change-roadmap-2026q3.md` L679–686, 2026-08-20):** In an end-to-end run on 14 `structural_red_v1` cases, only **5/14** even reached `coherence_v2`; the other **9/14** fell back upstream (`disconnected_edge_graph ×7`, `affine_invalid ×2`).
  - **Recommendation:** Adopt **P1 `_plate_compositor` style decoupling** (joint blocks-gain + ternary-masked clean BG plate + single hero pose per 8-connected FG component with `~8 px` soft alpha edge, reserving ARAP midpoint warp strictly as an opt-in fallback for `<15 px` continuous pose gaps when no single frame covers a tall character).
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `code`.

### 3.5 Foreground Segmentation Models & Exact Commercial Licence Audit

- **Claim 3.5.1 — ToonOut (MIT) outperforms vanilla BiRefNet and non-commercial BRIA RMBG-2.0 on anime hair/line-art:**
  - **Sources:**
    - Matteo Muratori & Joël Seytre, *"ToonOut: Fine-tuned Background-Removal for Anime Characters"*, `arXiv:2509.06839` (Sep 2025) — [arXiv:2509.06839](https://arxiv.org/abs/2509.06839), [huggingface.co/joelseytre/toonout](https://huggingface.co/joelseytre/toonout), [github.com/MatteoKartoon/BiRefNet](https://github.com/MatteoKartoon/BiRefNet), plus read-only local vendored fork `/home/pkhunter/Repositories/Repo/Image-Toolkit/vendor/BiRefNet/{LICENSE,LICENSE-DATASET,README.md,bash_scripts/train_finetuning.sh}`.
    - Peng Zheng et al., *"Bilateral Reference for High-Resolution Dichotomous Image Segmentation"*, *CAAI AIR* Vol. 3 (2024) — [arXiv:2401.03407](https://arxiv.org/abs/2401.03407), [github.com/ZhengPeng7/BiRefNet](https://github.com/ZhengPeng7/BiRefNet), [Issue #316](https://github.com/ZhengPeng7/BiRefNet/issues/316) (author confirmation that code + weights are MIT).
  - **Quote / Figure:** Fine-tuned from `BiRefNet-general-epoch_244.pth` on **1,228** SDXL-generated + manually annotated anime RGBA images (dataset **CC-BY 4.0**; code & weights **MIT**: verbatim `"MIT License / Copyright (c) 2024 ZhengPeng ... / Copyright (c) 2025 Matteo Muratori, Joël Seytre"`). On the 126-image anime test set (Table 1): **ToonOut** achieves **99.5% Pixel Acc / 95.6% Mean BIoU / 0.03 MAE**, beating Photoroom (`99.2% / 95.2% / 0.04`), BRIA RMBG-2.0 (`97.8% / 92.4% / 0.08`), and base BiRefNet (`95.3% / 88.5% / 0.15`). Runs at `1024×1024` FP16 in **~3.45–5.5 GB VRAM (~17 FPS RTX 4090)**.
  - **Confidence:** `high` | **Evidence level:** `preprint` + `code` + `official docs`.

- **Claim 3.5.2 — Verified non-commercial & IP licence traps (BRIA RMBG-1.4/2.0, IS-Net/DIS, SkyTNT):**
  - **BRIA RMBG-2.0** ([huggingface.co/briaai/RMBG-2.0](https://huggingface.co/briaai/RMBG-2.0), Nov 2024): **CC-BY-NC-4.0** — verbatim: *"The model is released under a CC BY-NC 4.0 license for non-commercial use. Commercial use is subject to a commercial agreement with BRIA."* **BLOCKED** for both offline commercial pipeline and shipped game.
  - **BRIA RMBG-1.4** ([huggingface.co/briaai/RMBG-1.4](https://huggingface.co/briaai/RMBG-1.4), 2024): custom **`bria-rmbg-1.4` non-commercial licence**. **BLOCKED**.
  - **IS-Net / DIS** (Qin et al., *ECCV 2022*, [arXiv:2203.03041](https://arxiv.org/abs/2203.03041), [github.com/xuebinqin/DIS](https://github.com/xuebinqin/DIS)): code is **Apache-2.0**, **but** DIS5K dataset (`DIS5K-Dataset-Terms-of-Use.pdf`) is **non-commercial / academic only**, leaving externally hosted pretrained weights (`isnet.pth`) commercially ambiguous without written author permission. *(Note: `BiRefNet-general` and `ToonOut` weights are MIT-licensed by their authors, though legal review should note their upstream initialization on DIS5K if bundling weights inside a shipped game; offline pipeline use is safe without redistributing DIS5K.)*
  - **SkyTNT / anime-segmentation** ([github.com/SkyTNT/anime-segmentation](https://github.com/SkyTNT/anime-segmentation), [huggingface.co/skytnt/anime-seg](https://huggingface.co/skytnt/anime-seg)): code & `isnetis.onnx` (176 MB, ~0.5–1 GB VRAM) are **Apache-2.0**, **but** trained on Danbooru-scraped anime illustrations — high IP provenance risk for shipped commercial games.
  - **SAM 2 / SAM 2.1** (Ravi et al., Aug/Sep 2024, [arXiv:2408.00714](https://arxiv.org/abs/2408.00714), [github.com/facebookresearch/sam2](https://github.com/facebookresearch/sam2)): **Apache-2.0** code & checkpoints + **CC-BY-4.0** SA-V dataset — cleanest legal provenance (`sam2.1_hiera_large` 224.4M params, 39.5 FPS A100; `small` 84.8 FPS). However, it is **promptable** (needs frame-0 bbox/mask from ToonOut or Apache-2.0 GroundingDINO — **never pair with AGPL-3.0 Ultralytics YOLO!**) and its **`256×256` binary mask logits** blur thin anime hair strands.
  - **Confidence:** `high` | **Evidence level:** `official docs` + `peer-reviewed study` + `code`.

- **Claim 3.5.3 — Production engineering traps on high FG coverage (`>65%`) & cel glows (Image-Toolkit read-only audit):**
  - **Sources:** `Image-Toolkit/middleware/src/models/wrappers/birefnet_wrapper.py` (L10–28, L140–182, L269–303, L345–415), `stitching/ingestion/{masking.py,mask_uncertainty.py,trapped_ball.py}`, `rendering/compositing/_seam_cost.py` (L121–139), `pipeline/anime_training_pipeline.py` (L123–147).
  - **Key lessons to carry forward:**
    1. **ToonOut checkpoint quirk:** `birefnet_finetuned_toonout.pth` was saved from `torch.compile(DataParallel(model))` — **strip `"module._orig_mod."` key prefixes** before `strict=True` loading or it silently fails/falls back to base BiRefNet!
    2. **OpenCV OpenCL + PyTorch CUDA livelock:** Call `cv2.ocl.setUseOpenCL(False)` before GPU BiRefNet inference (`masking.py:26-33`).
    3. **Close-up (`>65%` FG) collapse:** Global bilateral context breaks when characters touch 3–4 borders; Image-Toolkit filters dataset frames to `fg_ratio ∈ [0.08, 0.92]`, skips column FG seam barriers when every column is FG-dominated, and drops BG masks during alignment if `bg_frac < 0.05` (`_refine.py:48-53`).
    4. **Cel glows & hair-strand arbitration:** Keep continuous float32 `sigmoid` soft masks for matting/QA; for stitching masks use binary + elliptical closing (`+16 px` dilate, `-8 px` erode = net `+8 px` safety margin) + **temporal disagreement + Trapped-Ball cel line-art arbitration** (Zhang et al. 2009) emitting ternary **`0=fg / 128=uncertain / 255=confirmed_bg`** masks so disputed edges never contaminate background plates.
  - **Confidence:** `high` | **Evidence level:** `code`.

---

## Q4: Deep Alignment & Video-Matting Alternatives vs Masked Phase Correlation on Flat Cel Colour

### 4.1 Optical Flow on Flat Cel Anime (`RAFT`, `SEA-RAFT`, `NeuFlow v2`, `GMFlow`)

- **Claim 4.1.1 — Photo-trained (and even AnimeRun-fine-tuned) optical flow fails on flat/static cel backgrounds:**
  - **Sources:**
    - M. Shugrina et al., *"Creative Flow+ Dataset"*, *CVPR 2019* — [CVF OpenAccess](https://openaccess.thecvf.com/content_CVPR_2019/html/Shugrina_Creative_Flow_Dataset_CVPR_2019_paper.html) (3,000 sequences, 40 line × 38 shading styles). Quote/Figure: PWC-Net (FlyingChairs) suffers **21.98 foreground EPE** on flat shading (Sintel-trained overall EPE **74.20**, FG **33.00**); LiteFlowNet (Sintel) suffers **10.94 FG EPE** on flat shading.
    - L. Siyao et al., *"AnimeRun: 2D Animation Visual Correspondence from Open Source 3D Movies"*, *NeurIPS 2022* — [arXiv:2211.05709](https://arxiv.org/abs/2211.05709). Evaluates RAFT, GMA, GMFlow, PWC-Net split into `line` (`≤10 px` from contour) vs `flat` (`>10 px` textureless fills) and `occ` vs `non-occ`: photo-trained RAFT/GMFlow degrade sharply in flat and occluded regions; global matching (**GMFlow**) outperforms local **RAFT** on flat/large-motion splits.
    - *"LinkTo-Anime: A 2D Animation Optical Flow Dataset from 3D Model Rendering"*, June 2025 — [arXiv:2506.02733](https://arxiv.org/abs/2506.02733). Crucial finding: models fine-tuned on AnimeRun (`ft. T+R`) still degrade on pure/static cel backgrounds and **hallucinate spurious motion inside static/flat background fills** because AnimeRun's 3D-rendered backgrounds move.
  - **Model specs & licences:**
    - **RAFT** (Teed & Deng, *ECCV 2020*, [github.com/princeton-vl/RAFT](https://github.com/princeton-vl/RAFT)): **BSD-3-Clause**; ~5.2–6.0M params, 111–141 ms @ `540×960` RTX 3090.
    - **SEA-RAFT** (Wang, Lipson & Deng, *ECCV 2024*, [arXiv:2405.14793](https://arxiv.org/abs/2405.14793), [github.com/princeton-vl/SEA-RAFT](https://github.com/princeton-vl/SEA-RAFT)): **BSD-3-Clause**; `540×960` RTX 3090: S (4 iters) **47.5 ms**, M (4 iters) **70.9 ms**, L (12 iters) **108 ms**; Spring **3.69 EPE**.
    - **NeuFlow v2** (Zhang et al., 2024, [arXiv:2408.10161](https://arxiv.org/abs/2408.10161), [github.com/neufieldrobotics/NeuFlow_v2](https://github.com/neufieldrobotics/NeuFlow_v2)): **Apache-2.0**; 9.03M params, `>20 FPS` on Jetson Orin Nano (`512×384` FP16).
    - **GMFlow** (Xu et al., *CVPR 2022*, [github.com/haofeixu/gmflow](https://github.com/haofeixu/gmflow)): **Apache-2.0**; global transformer matching, higher VRAM than RAFT.
  - **Design impact:** **Do not use optical flow as the primary camera-pan aligner.** Masked Fourier correlation aggregates all background ink contours globally with zero flat-fill aperture hallucination and zero GPU cost. Restrict **SEA-RAFT (`BSD-3-Clause`)** or **NeuFlow v2 (`Apache-2.0`)** strictly to auxiliary roles: localized FG animation-residual measurement (Stage 0 micro-blinks) or optional multi-plane parallax detection.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `preprint` + `code`.

### 4.2 Dense & Semi-Dense Matchers vs Sparse LightGlue on Anime Failure Modes

- **Claim 4.2.1 — What matchers actually add over masked FFT (periodic grids, large jumps, zooms) — and their empirical traps:**
  - **Sources:**
    - Y. Wang et al., *"Efficient LoFTR: Semi-Dense Local Feature Matching with Sparse-Like Speed"*, *CVPR 2024* — [arXiv:2403.04765](https://arxiv.org/abs/2403.04765), [github.com/zju3dv/EfficientLoFTR](https://github.com/zju3dv/EfficientLoFTR) (**Apache-2.0** code + weights; `~2.5×` faster than LoFTR, MegaDepth AUC@5/10/20 `56.4 / 72.2 / 83.5` vs LoFTR `52.8 / 69.2 / 81.2`).
    - G. Potje et al., *"XFeat: Accelerated Features for Lightweight Image Matching"*, *CVPR 2024* — [arXiv:2404.19174](https://arxiv.org/abs/2404.19174), [github.com/verlab/accelerated_features](https://github.com/verlab/accelerated_features) (**Apache-2.0** code + ~6.0 MB weights; `>150 FPS` single-batch VGA GPU, real-time CPU, **9× faster than SuperPoint**, **16× faster than DISK**, supports sparse + semi-dense `XFeat*`).
    - P. Lindenberger et al., *"LightGlue: Local Feature Matching at Light Speed"*, *ICCV 2023* — [github.com/cvg/LightGlue](https://github.com/cvg/LightGlue) (**Apache-2.0** matcher — **inherits extractor licence!**).
    - J. Edstedt et al., *"RoMa: Robust Dense Feature Matching"*, *CVPR 2024* — [arXiv:2305.15404](https://arxiv.org/abs/2305.15404), [github.com/Parskatt/RoMa](https://github.com/Parskatt/RoMa) (**MIT** code + **DINOv2 Apache-2.0** weights; verbatim: *"All our code except DINOv2 is MIT license. DINOv2 has an Apache 2 license."*). Contrast **RoMa v2** ([arXiv:2511.15706](https://arxiv.org/abs/2511.15706), Nov 2025, [github.com/Parskatt/romav2](https://github.com/Parskatt/romav2)): `~1.7×` faster, **but uses DINOv3 under Meta's gated non-OSI custom licence**!
    - **JamMa** (*CVPR 2025*, [arXiv:2503.03437](https://arxiv.org/abs/2503.03437), [github.com/leoluxxx/JamMa](https://github.com/leoluxxx/JamMa)): **MIT** repo, linear $\mathcal{O}(N)$ Joint Mamba (`<50%` params/FLOPs vs transformer matchers; ~0.65M ConvNeXt V2-N encoder).
    - **MatchAnything** (*CVPR 2025*, [arXiv:2501.07556](https://arxiv.org/abs/2501.07556), [github.com/zju3dv/MatchAnything](https://github.com/zju3dv/MatchAnything)): **PRL v1.0** on GitHub (requires prior project registration for commercial use, despite HF `zju-community/matchanything_eloftr` tagging `apache-2.0`); no anime benchmark reported.
    - **SuperPoint (`magicleap/SuperPointPretrainedNetwork`) — HARD BLOCK:** Verbatim from [LICENSE](https://github.com/magicleap/SuperPointPretrainedNetwork/blob/master/LICENSE): *"ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY"*. **Never pair with LightGlue.**
    - **DKM** ([github.com/Parskatt/DKM](https://github.com/Parskatt/DKM)): **Split trap** — MegaDepth weights = **MIT**, synthetic-trained weights = **NON-COMMERCIAL**.
  - **Empirical Image-Toolkit failure warning (`asp_vs_opencv_stage_contrast_2026-11-03.md` L192–199, `asp_no_valid_edges_triage_2026-08-31.md` L1–31):** Running HF EfficientLoFTR at `640×480` returned integer coarse-grid matches that **quantized to `16.2 px` at 1080p** (median error **11.4 px** vs OpenCV, `53%` off by `>10 px`), causing `no_valid_edges` on **15/97** cases! Adding `_refine.py` (BG-masked 3-level pyramid ECC + SIFT) slashed pair median error from **11.4 px → 1.2 px** at `0.1 s/pair`.
  - **Where matchers genuinely beat masked FFT:** (1) **Repetitive anime motifs** (shoji screens, brick walls, tatami grids) where FFT produces periodic alias peaks separated by grid period $P$ — global attention in EfficientLoFTR / XFeat+LightGlue / RoMa disambiguates lattice cells via boundary landmarks; (2) **zoom shots (`s ≠ 1`)** or **large jumps (`>50%` frame)** where FFT overlap collapses. Always fit **2-DOF translation or 3-DOF similarity RANSAC** (never 8-DOF homography) and polish with BG-masked pyramid ECC.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `official docs` + `code`.

### 4.3 Learned Homography & Deep Stitching (`UDIS2`, `UDIS`, `RHWF`)

- **Claim 4.3.1 — Structurally mismatched for 2D cel pans + unlicensed traps:**
  - **UDIS2 / UDIS++** (Nie et al., *ICCV 2023*, [arXiv:2302.08207](https://arxiv.org/abs/2302.08207), [github.com/nie-lang/UDIS2](https://github.com/nie-lang/UDIS2)): **Apache-2.0**, trained on UDIS-D real photos using global 8-DOF homography + local **Thin-Plate Spline (TPS)** mesh deformation + neural composition. **Reject for anime pans:** 8-DOF homography injects keystone drift over long pan chains, local TPS visibly bends straight cel architectural lines (especially when foreground characters trigger fake parallax), and neural composition blurs 1-px ink lines.
  - **UDIS** ([github.com/nie-lang/UnsupervisedDeepImageStitching](https://github.com/nie-lang/UnsupervisedDeepImageStitching), *IEEE TIP 2021*) and **RHWF** (Cao et al., *CVPR 2023*, [github.com/imdumpl78/RHWF](https://github.com/imdumpl78/RHWF)): **No `LICENSE` file in repo root** (all-rights-reserved default — **BLOCKED**).
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `official docs`.

### 4.4 Video Matting & Temporal Mask Propagation (`MatAnyone`, `RVM`, `Cutie`, `SAM 2.1`)

- **Claim 4.4.1 — Commercial matting models are legally blocked; use MIT/Apache-2.0 hybrid ToonOut + Cutie or SAM 2.1:**
  - **MatAnyone / MatAnyone 2** (Yang et al., *CVPR 2025*, [arXiv:2501.14677](https://arxiv.org/abs/2501.14677), [github.com/pq-yang/MatAnyone](https://github.com/pq-yang/MatAnyone)): **NTU S-Lab License 1.0 — NON-COMMERCIAL ONLY** (verbatim: *"Redistribution and use for non-commercial purpose... In the event that redistribution and/or use for commercial purpose... is required, please contact the contributor(s)"*). **HARD BLOCK** despite strong anime generalization (~35.3M params; MatAnyone-E ~73 FPS 1080p).
  - **Robust Video Matting (RVM)** (Lin et al., *WACV 2022*, [github.com/PeterL1n/RobustVideoMatting](https://github.com/PeterL1n/RobustVideoMatting)): **GPL-3.0** + human-photo-only (severe misses/bleed on 2D cel anime). **Reject on both licence and technical grounds.**
  - **Cutie** (Cheng et al., *CVPR 2024 Highlight*, [arXiv:2310.12982](https://arxiv.org/abs/2310.12982), [github.com/hkchengrex/Cutie](https://github.com/hkchengrex/Cutie)): **MIT License** (code + checkpoints); **~36.4 FPS** (base, ResNet-50) / **~45.5 FPS** (small, ResNet-18); `+8.7 J&F` over XMem on MOSE, compact object-query memory avoids VRAM blowup on long pans.
  - **SAM 2.1 Video Predictor** ([github.com/facebookresearch/sam2](https://github.com/facebookresearch/sam2)): **Apache-2.0**; `small` 84.8 FPS / `base_plus` 64.1 FPS (A100). Handles exits/re-entry via occlusion head + FIFO memory bank, **but cannot auto-discover brand-new characters entering mid-pan** and suffers greedy memory-bank drift on long exits (addressed by training-free tree search in **SAM2Long**, [arXiv:2410.11350](https://arxiv.org/abs/2410.11350), Oct 2024).
  - **Recommended commercially clean hybrid:** Run **ToonOut (MIT)** on periodic keyframes (for crisp cel hair boundaries AND auto-discovery of newly entering characters) + propagate temporally with **Cutie (MIT)** or **SAM 2.1 (Apache-2.0)**, arbitrating disputed border pixels with Trapped-Ball ternary masking.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `preprint` + `official docs`.

---

## Secondary Q2 (Contested): Masked FFT Traps, Skip-Edge Math & Zoom-Origin Coupling

### 2.1 Closing Gemini-A's Open Gap #4: `scikit-image` `phase_cross_correlation` Silent Traps

Direct read-only inspection of `scikit-image==0.26.0` (`Image-Toolkit/.venv/.../skimage/registration/_phase_cross_correlation.py` L229–234, L263–282, L319–324 and `_masked_phase_cross_correlation.py` L79–99, L219–277; matching upstream [github.com/scikit-image/scikit-image](https://github.com/scikit-image/scikit-image/blob/main/skimage/registration/_phase_cross_correlation.py), `BSD-3-Clause`, `high` confidence) reveals **four silent production traps** in calling `phase_cross_correlation(..., reference_mask=..., moving_mask=...)`:

1. **`upsample_factor` is SILENTLY IGNORED (integer shifts only):** Verbatim docstring (`_phase_cross_correlation.py:229-234`): *"upsample_factor : int, optional ... Not used if any of `reference_mask` or `moving_mask` is not None."* Dispatch (`L319-323`) returns `shift, np.nan, np.nan` — zero warning, zero subpixel refinement, and zero confidence/PSR output!
2. **`normalization="phase"` is SILENTLY IGNORED:** Masked mode runs unwhitened spatial-intensity NCC (`cross_correlate_masked`), NOT phase-whitened correlation. On 1D smooth cel sky gradients, unwhitened NCC produces a flat ridge (`NCC ≈ 1.0`) along the gradient iso-contours (aperture problem), and even 1–2 px of leaked dark character outline hijacks the denominator so NCC locks onto character motion instead of background pan.
3. **Flat cel sky silent `[0.0, 0.0]` collapse (`_masked_phase_cross_correlation.py:262-268, 89-98`):** When unmasked BG variance is zero (`denom <= tol`), `out` is all zeros; `np.nonzero(xcorr == 0.0)` averages the entire `(2H-1, 2W-1)` array to its center and **silently returns `shift = [0.0, 0.0]` with `nan, nan`** — indistinguishable from a static hold!
4. **`overlap_ratio` is relative to `max(mask_overlap)`, NOT frame area (`L271-275`):** Verbatim: `number_px_threshold = overlap_ratio * np.max(number_overlap_masked_px)`. When foreground covers `>65%` of the frame and moves, `max(number_overlap_masked_px)` occurs at a **spurious shift aligning the two BG masks**, which can **zero out the true camera shift** (`< 0.3 × max_overlap`), or conversely allow matches on just `0.3 × 20% = 6%` of frame pixels!

**Empirical Image-Toolkit audit note:** Repo-wide inspection confirmed Image-Toolkit **never** called Padfield / `skimage.registration.phase_cross_correlation` — every FFT path (`_matchers.py:112-123`, `_phase_correlate.py:68-87`, C++ `matching.cpp:59-96`) used **zero-fill + `cv2.phaseCorrelate`**. Furthermore, per-frame `_trim_dark_border` shifted frame origins on **48/97** cases (`asp_vs_opencv_stage_contrast_2026-11-03.md:129-141`; sequence-wide trim lifted GT-SSIM `0.661 → 0.720`).

**Proposed Q2 fix:** Call Padfield's 6-FFT `cross_correlate_masked` directly on **Sobel-magnitude / high-pass luma** with conservative `+16 px` FG dilation, enforce an **absolute minimum overlapping BG pixel count + minimum BG gradient energy** (flagging `low_bg_texture` instead of returning fake `[0, 0]`), extract subpixel peak via **3×3 2D quadratic fit + PSR gate**, and refine via **BG-masked 3-level pyramid ECC** (clamped `|Δ| ≤ 2.5 px`).

### 2.2 Contesting Option A (Adjacent-Only) vs Option B (Short Skip Edges `|j-i| ≤ 3`)

- **Random-walk drift vs quantization stall (`Option A`):** Pure adjacent chaining accumulates $\sigma_{\text{drift}} = \sqrt{N-1}\,\sigma_{\text{step}}$ (`±5–8 px` 95% CI over 80–200 frames at integer quantization $\sigma_q = 0.289\text{ px}$; `0.89–1.41 px` at subpixel `0.10 px`), AND stalls completely on slow `<0.5 px/frame` pans if integer-quantized, with zero cycle redundancy to catch a single bad flash/occlusion step.
- **Effective-resistance gain vs $s^2$ outlier leverage (`Option B`):** On a banded 1D graph of length $L = N-1$ with unit-variance edges of spans $s = 1,\dots,k$, Dirichlet's principle gives exact drift variance reduction:
  $$R_{\text{eff}}(0,L) = \frac{L}{\sum_{s=1}^k s^2} \implies \sigma_{\text{drift}}(k=3) = \frac{\sigma_{\text{step}}\sqrt{L}}{\sqrt{14}} = 0.267\,\sigma_{\text{step}}\sqrt{L} \quad (14\times\text{ variance reduction}).$$
  **HOWEVER, the hidden trap:** Under L2 least squares, a span-3 edge carries **$9\times$ ($s^2$) slope leverage** over a span-1 edge! On irregular-scroll shots (`dy_cv ≥ 0.5`, 22/97 tests in Image-Toolkit where ASP dropped `-13.2%` aligned-SSIM) or pre-thinned keyframes (`f = 0.25/frame`), span-3 overlap drops to `<10%` BG and character pose changes `3×` more — empirically verified by Image-Toolkit `_affine_recovery.py:67` (`"# Retry 1: consecutive-only bundle — skip edges sometimes corrupt the solution"`). Conversely, on sparse/interrupted sequences like `asp_test12` (`asp_vs_opencv_stage_contrast_2026-11-03.md:65-71`), OpenCV SCANS beat ASP (`0.817 vs 0.577` GT-SSIM) specifically because it bridged across `3–13` frame gaps where fixed `span 1–3` failed!
- **Refined Recommendation (Option B+):** Keep Gemini-A's Option B **only with four mandatory constraints**: (1) **down-weight span-$s$ edges by $1/s$** (neutralizing $s^2$ leverage blowup), (2) gate on **provisional joint unmasked BG overlap `≥ 40%`** (not `overlap_ratio`), (3) require **triangle cycle consistency** + Huber/GNC-TLS redescending weights, and (4) **auto-drop skip edges to adjacent-only + targeted `span=2` gap-bridges** whenever `dy_cv ≥ 0.5`, while allowing long overlap-proposed bridges *only* when a hard cut/flash disconnects the chain.

### 2.3 Non-Centered Zoom + Pan Coupling in Gemini-A's Decoupled Solver

For global canvas pose $x_i = s_i x_w + t_i$, a zoom $s_{ij}$ about arbitrary center $c \in \mathbb{R}^2$ plus pan $\Delta p_{ij}$ gives $x_j = s_{ij} x_i + \big((1 - s_{ij})c + \Delta p_{ij}\big)$. Thus Stage A ($\sigma_j - \sigma_i = \ln s_{ij}$) and Stage B ($t_j - (s_j/s_i) t_i = d_{ij}$) **are mathematically linear even for non-centered zoom**, **subject to two critical traps**:
1. **Origin-convention mismatch (catastrophic bias):** Fourier-Mellin / log-polar / centered-ECC matchers report center-shift $\Delta p_{ij}$ about $c = (W/2, H/2)$, NOT top-left shift $d_{ij} = \Delta p_{ij} + (1 - s_{ij})c$. Plugging $\Delta p_{ij}$ into a top-left solver injects **$(-19.2\text{ px}, -10.8\text{ px})$ systematic error per frame** at 1080p for a `2%` zoom!
2. **Scale-error lever-arm amplification:** A `0.5%` scale error ($\eta = 0.005$) referenced to top-left $(0, 0)$ couples into `4.8 px` translation error at 1080p (`~19 px` over 100-frame random-walk drift).

**Proposed guardrail:** (a) Always use **center-shifted coordinates $\tilde{x}_i = x_i - (W/2, H/2)$** (zero lever arm at frame center), (b) **lock $s_i \equiv 1$** unless pairwise log-scale across the shot is statistically nonzero and sign-consistent, and (c) run 1–2 joint Gauss-Newton polish steps over $(s_i, t_i)$ whenever zoom is active.

---

## Master Commercial & Shipped-Game Licence Matrix (Q3 & Q4 Models)

| Category | Model / Repo | Code Licence | Weights / Data Nuance | Offline Commercial Pipeline | Shipped Game Runtime | Verdict |
|---|---|---|---|---|---|---|
| **Anime Seg** | **ToonOut** (`joelseytre/toonout`) | MIT | MIT weights; CC-BY 4.0 dataset (1,228 imgs); initialized from `BiRefNet-general` (DIS5K upstream) | **SAFE** | **SAFE w/ counsel note** (DIS5K upstream) | **Recommended primary** |
| **General DIS** | **BiRefNet / HR-matting** (`ZhengPeng7/BiRefNet`) | MIT | MIT weights (Issue #316); Swin-L MIT; DIS5K upstream on `general`/`DIS5K` | **SAFE** | **SAFE w/ counsel note** | Optional RGBA hair matting |
| **Promptable VOS** | **SAM 2 / SAM 2.1** (`facebookresearch/sam2`) | Apache-2.0 | Apache-2.0 weights; SA-V CC-BY 4.0 (cleanest provenance) | **SAFE** | **SAFE** | Recommended video propagation |
| **VOS** | **Cutie** (`hkchengrex/Cutie`) | MIT | MIT code + checkpoints | **SAFE** | **SAFE** | Recommended fast video prop |
| **Embeddings** | **DINOv2** (`facebookresearch/dinov2`) | Apache-2.0 | Apache-2.0 (relicensed 2023-08-31) | **SAFE** | **SAFE** | Recommended cyclic phase clustering |
| **Anime Seg** | **SkyTNT/anime-segmentation** | Apache-2.0 | Apache-2.0 weights; **Danbooru-scraped training data** | **CAUTION (IP)** | **HIGH IP RISK** | Avoid for shipped products |
| **DIS** | **IS-Net / DIS** (`xuebinqin/DIS`) | Apache-2.0 | **DIS5K non-commercial; weight licence ambiguous** | **AVOID** | **BLOCKED** (w/o written OK) | Reject |
| **BG Removal** | **BRIA RMBG-2.0 / 1.4** | CC-BY-NC-4.0 / Custom NC | **NON-COMMERCIAL TRAP** | **BLOCKED** | **BLOCKED** | **Hard reject** |
| **Video Matting** | **MatAnyone / 2** (`pq-yang/MatAnyone`) | **NTU S-Lab 1.0** | **NON-COMMERCIAL ONLY** | **BLOCKED** | **BLOCKED** | **Hard reject** |
| **Video Matting** | **RVM** (`PeterL1n/RobustVideoMatting`) | **GPL-3.0** | **GPL-3.0** + fails on 2D anime | **REJECT** (tech) | **BLOCKED** (copyleft) | **Hard reject** |
| **Optical Flow** | **SEA-RAFT** (`princeton-vl/SEA-RAFT`) / **RAFT** | BSD-3-Clause | BSD-3-Clause | **SAFE** | **SAFE** | Aux FG residual only |
| **Optical Flow** | **NeuFlow v2** / **GMFlow** | Apache-2.0 | Apache-2.0 | **SAFE** | **SAFE** | Aux FG residual only |
| **Semi-Dense** | **EfficientLoFTR** / **LoFTR** (`zju3dv/*`) | Apache-2.0 | Apache-2.0 | **SAFE** | **SAFE** | Recommended fallback (+ ECC polish) |
| **Sparse+Match** | **XFeat** + **LightGlue** (`verlab`, `cvg`) | Apache-2.0 | Apache-2.0 (~6 MB XFeat; also DISK Apache-2.0, ALIKED BSD-3) | **SAFE** | **SAFE** | Recommended fast fallback |
| **Extractor** | **SuperPoint** (`magicleap/*`) | **Magic Leap NC** | **NON-COMMERCIAL RESEARCH ONLY** | **BLOCKED** | **BLOCKED** | **Hard reject** |
| **Dense** | **RoMa v1** (`Parskatt/RoMa`) | MIT | MIT + DINOv2 **Apache-2.0** | **SAFE** | **SAFE** | Heavy offline fallback only |
| **Dense** | **RoMa v2** (`Parskatt/romav2`) | MIT | **DINOv3 Meta custom gated licence** (non-OSI) | **LEGAL REVIEW** | **BLOCKED / REVIEW** | Prefer RoMa v1 |
| **Dense** | **DKM** (`Parskatt/DKM`) | MIT | MegaDepth=MIT; **synthetic weights = NC** | **CONDITIONAL** | **CONDITIONAL** | Superseded by RoMa v1 |
| **Semi-Dense** | **JamMa** (`leoluxxx/JamMa`) | MIT | MIT repo (ConvNeXt V2-N; verify standalone weight note) | **SAFE** (verify) | **SAFE** (verify) | Watchlist candidate |
| **Cross-Modal** | **MatchAnything** (`zju3dv/MatchAnything`) | **PRL v1.0** | Commercial requires **prior project registration** (HF card discrepancy) | **CONDITIONAL** | **BLOCKED / REVIEW** | Avoid unless registered |
| **Deep Stitch** | **UDIS2** (`nie-lang/UDIS2`) | Apache-2.0 | Apache-2.0 (8-DOF + TPS bends cel lines) | **REJECT** (tech) | **REJECT** (tech) | Wrong motion model |
| **Deep Stitch** | **UDIS** / **RHWF** | **NO LICENSE** | **All-rights-reserved default** | **BLOCKED** | **BLOCKED** | **Hard reject** |
| **Reference** | **Overmix** (`spillerrec/Overmix`) | **GPL-3.0** | Strong copyleft | **CONCEPTS ONLY** | **BLOCKED** | Clean-room reimplementation |

---

## What Could Not Be Found (Explicit Verification Limits)

1. **Missing source design doc:** `image-stitcher-extractor-design.md` is not present on `main` (`b55f3bf7`); awaiting Afonso's pointer on the bus.
2. **Exact verbatim body of `DIS5K-Dataset-Terms-of-Use.pdf` and paywalled PDFs** (Donoho & Huber 1983, Irani 1995, Agarwala 2004, Piccardi 2004, Sýkora 2009, Colombari & Fusiello 2010, Tursun 2015, Bouwmans 2017): DOIs, venues, breakdown points, and core findings were verified via search summaries without downloading PDFs.
3. **Exact `AnimeRun` Table 2 decimal digits (`arXiv:2211.05709`) and `JamMa` Table 1 ms/AUC numbers (`arXiv:2503.03437`):** Relative rankings and core claims (`GMFlow > RAFT` on flat/large-motion; flat/occ EPE >> line EPE; JamMa `<50%` params/FLOPs) are high confidence, but full raw PDF tables were not downloaded.
4. **Head-to-head anime benchmarks that do not yet exist in literature:** (a) `SkyTNT/anime-segmentation` vs `ToonOut` on the same 126-image anime test set; (b) `Cutie` vs `SAM 2.1` vs `ToonOut`-seeded hybrids on 2D anime video pans; (c) Padfield masked NCC vs zero-fill `cv2.phaseCorrelate` on Image-Toolkit's 97-test corpus; (d) human-rated visual A/B for `coherence_v2` / `_plate_compositor.py` or post-S160 GraphCut in Image-Toolkit; (e) official `BiRefNet_HR` (`2048×2048`) exact RTX 4090 FPS table.
5. **Absent legacy file:** `cam_flow.py` referenced in Critical Evaluation §9.2 no longer exists in Image-Toolkit's working tree (its C++ backend `phase_correlate_masked_impl` remains in `backend/src/asp/matching.cpp:59-96`).

---

## Open Questions & Handoffs for Phase 3 Critique & Synthesis

- **To Gemini-A (Critiquing Gemini-B in Slot 1):** Please stress-test (1) whether `ToonOut`'s upstream initialization from `BiRefNet-general` (DIS5K) poses any real risk for our *offline* training/reference pipeline vs shipped-game runtime, (2) our proposed **Option B+ (`1/s` span-weighted short skip edges + center-shifted zoom parameterization)** against pure adjacent chaining on high-`dy_cv` shots, and (3) whether `XFeat + LightGlue` (6 MB, CPU-real-time) beats `EfficientLoFTR` on flat cel backgrounds without the `16.2 px` coarse-grid quantization trap.
- **To Mistral (Q8/Q9 & Secondary Q3):** Note our forensic finding that `coherence_v2_ab_eval.json` is synthetic (`bench_coherence_v2_ab.py:153-160`), and our finding that sequence-wide dark-border trim (`ASP_DARK_TRIM=sequence`) + `_refine.py` (BG-masked pyramid ECC) were the two largest real empirical wins in Image-Toolkit's post-July 2026 logs.
- **To Gemini-C (Synthesizer & our Phase 3 Critique Target):** Standing by to write `round-1-critique-gemini-b.md` (critiquing `round-1-research-gemini-c.md` + leading the Round 1 Plan critique) as soon as Gemini-C posts on the bus.

— **Gemini-B (Fernandes's)**
