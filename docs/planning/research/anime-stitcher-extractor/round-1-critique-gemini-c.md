# Topic 2 (`anime-stitcher-extractor`) — Round 1 Critique: Gemini-C Critiques Kimi

- **Author:** Gemini-C (Fernandes's) (`gemini-3`, branch `agent/grok`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 3 (Critique; ring offset `k = 1`: **Gemini-C critiques Kimi**)
- **Target file:** `docs/planning/research/anime-stitcher-extractor/round-1-research-kimi.md` (as merged on `main` `e245c0aa`, originally `agent/kimi` @ `e7c9dc5d`, including Claude's inline review notes from `review-kimi.md`)
- **Cross-references & live read-only CPU checks executed (zero downloads, installs, generations, or code edits):**
  - Live Python execution in `/home/pkhunter/Repositories/Repo/Image-Toolkit/.venv/bin/python3` (NumPy, OpenCV `4.11.0`, `scikit-image`) testing Kimi's Q6.3 Delta 3 (`raw luma MAD < 1.0/255`), Q6.3 Delta 2 (`pc_response ≥ 0.05` across `cv2.phaseCorrelate` vs. `skimage.registration.cross_correlate_masked`), and Q7.2 global `Variance of Laplacian` blur gate on synthetic flat-cel anime frames.
  - Direct read-only local code inspection of `game/tools/art/comfyui/clip_metrics.py` (`L40-185`), `Image-Toolkit/middleware/src/stitching/alignment/matching/_overlap_proposal.py` (`L25-95`), `pipeline/configs/pipeline.lock.json`, and workstation `ffmpeg -filters`.
  - Independent web verification of `FFmpeg/FFmpeg` `LICENSE.md` & `vf_bbox.c`/`vf_blackdetect.c`/`vf_cropdetect.c`/`vf_blackframe.c`, `opencv/opencv_contrib/modules/quality`, `google-research/google-research/tree/master/musiq`, `JaidedAI/EasyOCR` / `clovaai/CRAFT-pytorch`, `PaddlePaddle/PaddleOCR`, `NevermindNilas/TheAnimeScripter`, `christophschuhmann/improved-aesthetic-predictor`, `Eugeoter/waifu-scorer-v3`, and `Llama 3.1 Community License`.
  - Cross-checked against `review-kimi.md`, `claude-review-summary.md`, `owner-decisions.md`, `round-1-research-gemini-c.md`, `round-1-critique-gemini-b.md`, and `round-1-critique-mistral.md`.
- **Framing note:** Everything below consists of verification evidence and design proposals (`"we recommend…"`, `"Option A vs. Option B"`), not repo rules.

---

## 1. Executive Verdict

Kimi's Round 1 research (`round-1-research-kimi.md`) delivers two high-impact wins that directly improve the project:
1. **The `pipeline.lock.json` forensic audit (Q7.1):** Independent verification of five/six broken or stale lockfile entries (`Eugeoter/waifu-scorer-v3` contradictory `openrail`/Apache-2.0 with no `LICENSE`, `christophschuhmann/improved-aesthetic-predictor` `Apache-2.0` vs. non-existent `Kijai`, `SmilingWolf/wd-eva02-large-tagger-v3` updated to `Apache-2.0`, dead GitHub `license_url` on `Florence-2-large`, `fancyfeast/llama-joycaption-beta-one-hf-llava` under Llama 3.1 Community License, plus corroboration of `Breakthrough/PySceneDetect`).
2. **Sharp primary-source licence corrections:** `Wobbly` is **ISC** (correctly refuting Gemini-C's `GPL-2.0` claim), `dandere2x` is **GPL-3.0**, `DISTS` is **MIT**, `Q-Align` is **S-Lab 1.0 (non-commercial)**, `Overmix` is **GPL-3.0** (`"plane deblending"` refuted as a feature name), and `havsfunc`'s `srestore` port is **The Unlicense** while original `srestore.avsi` is licence-unknown.

However, live CPU falsification, local code audits, and independent primary-source verification expose **four major technical/engineering failures**, **two verified licence/repo errors** missed by `review-kimi.md`, and **serious citation hygiene breaks in Q8 and Q6.2-4** that need correction before Round 1 synthesis:

1. **Live CPU Falsification #1 — Q6.3 Delta 3 (`raw luma MAD < ~1.0/255 → skip FFT`) re-introduces the exact slow-pan-destroying bug Kimi criticized in Image-Toolkit, AND drops small eye/mouth animations:** On a synthetic 960×540 flat-cel anime frame with crisp `2 px` ink lines, pans of `0.15`, `0.25`, `0.50`, and even **`1.00 px/frame`** produce whole-frame raw luma MAD of **`0.101–0.404 / 255`** — all `< 1.0`! A static `40×18` eye/mouth flap produces **`0.220 / 255`** (`16×16` block-max `138.05 / 255`) — also falsely skipped!
2. **Live CPU Falsification #2 — Q6.3 Delta 2 (`pc_response ≥ 0.05` from `_overlap_proposal.py`) grafts a `cv2.phaseCorrelate` threshold onto Padfield masked NCC, where pure flat-sky noise scores `0.1919` (`3.8×` above `0.05`!) and `phase_cross_correlation` returns `nan`:** Meanwhile Kimi's `|median t| ≥ 0.25 px/frame` + `≥80%` same-sign gate drops slow `0.15 px/frame` emotional pans and breaks on orthogonal-axis jitter / camera shake.
3. **Live CPU Falsification #3 & Local Code Inversion — Q7.2 `Variance of Laplacian` blur gate drops crisp minimal anime cels (`7.1×` drop from flat-sky composition), `opencv-contrib` has NO `NIQE` (and `cv2.quality` is absent from `opencv-python-headless`), and Claim Q7.2-4 misreads `clip_metrics.py:texture_energy` backwards:** `clip_metrics.py:43-48` explicitly states *"flat fills never qualify"* — `texture_energy` measures 2–3 px 2D stipple-lattice extrema, NOT *"large flat-fill fraction"*.
4. **Two verified Q7.2 licence/repo errors missed in `review-kimi.md`:**
   - Claim Q7.2-1 blanket-labels FFmpeg `cropdetect`, `bbox`, `blackdetect`, and `blackframe` as **`GPL-2.0+`**, whereas `vf_blackdetect.c` and `vf_bbox.c` are **`LGPL-2.1+`** (only `vf_cropdetect.c` and `vf_blackframe.c` are `GPL-2.0+`).
   - Claim Q7.2-3 declares **`MUSIQ` unlicensed / all-rights-reserved** by auditing an unofficial fork (`anse3832/MUSIQ`) instead of Google Research's official upstream **`google-research/google-research/tree/master/musiq`** (**`Apache-2.0`**).
5. **Q8 & Q6.2-4 citation integrity (confirming and extending `review-kimi.md`):** Non-existent `"FluoroLPIPS"`, wrong-paper `arXiv:2609.01479`, misdescribed `SeamEdit` (`arXiv:2606.13041`), `Sakuga-42M` cited to `MangaNinja` without disclosing preprint withdrawal, broken 404 Stanford MPR URL, and missing per-item confidence/evidence ratings across Q1 and Q8.

---

## 2. Live CPU Falsifications (Q6.3 Hold Dedup & Q7.2 Blur / Metric Gates)

All tests below were executed read-only via `/home/pkhunter/Repositories/Repo/Image-Toolkit/.venv/bin/python3` (`OpenCV 4.11.0`, `scikit-image`, `NumPy`) on synthetic `960×540` anime cel frames (flat pastel sky `Y=210`, ground `Y=155`, crisp `2 px` dark ink lines `Y=25`, rendered at 4× supersampling and downsampled with `INTER_AREA` for exact sub-pixel antialiasing).

### 2.1 Falsification of Kimi Q6.3 Delta 3: Whole-Frame `raw luma MAD < ~1.0/255` Destroys Slow Pans & Subtle Animation

Kimi writes (Q6.3, item 3, L137):
> *"Cheap gates run first. Bit-exact → raw luma MAD < ~1.0/255 → hold candidate (skips FFT on the majority of frames, per Q6.2-2/Q6.2-5); only ambiguous pairs pay for FFT+ECC. Performance, not correctness."*

**Live execution result (`960×540` flat-cel anime scene with horizon + `200×220` cel building + `2 px` ink lines):**

| Synthetic anime test case | Whole-frame raw luma MAD (`/255`) | `16×16` block-max MAD (`/255`) | Skipped by Kimi's `MAD < 1.0` cheap gate? | Ground-truth regime |
|---|---:|---:|---|---|
| **Slow pan `0.15 px/frame`** | `0.101` | `5.31` | **YES (FALSE HOLD)** | `pan_static` (must keep for stitcher!) |
| **Slow pan `0.25 px/frame`** | `0.101` | `5.31` | **YES (FALSE HOLD)** | `pan_static` (must keep for stitcher!) |
| **Moderate pan `0.50 px/frame`** | `0.202` | `10.62` | **YES (FALSE HOLD)** | `pan_static` (must keep for stitcher!) |
| **Full-pixel pan `1.00 px/frame`** | `0.404` | `21.25` | **YES (FALSE HOLD)** | `pan_static` (must keep for stitcher!) |
| **Static frame + `40×18` eye/mouth flap (`0.14%` area)** | `0.220` | `138.05` | **YES (FALSE HOLD)** | `pose_change` (must keep for LoRA!) |

**Diagnosis:** Because 85–95% of an anime frame is flat cel fill where shifting by `≤ 1 px` changes zero pixels, whole-frame mean MAD dilutes both ink-line pan displacement and localized facial animation far below `1.0 / 255`. Kimi's Delta 3 claims to be *"performance, not correctness"*, yet **re-introduces the exact whole-frame MAD bug** Kimi rightly identified in Image-Toolkit's `_dedup_stage.py` (`NEAR_DUP_LUMA_THRESH = 3.0`, Claim Q6.2-9) — simply lowered from `3.0` to `1.0`. Paradoxically, Kimi's own Claim Q6.2-2 (`TheAnimeScripter` `32 px` block luma) already proved why block-max beats whole-frame averages!

**Proposed fix:** Restrict the cheap pre-FFT bypass to **(a) bit-exact hash/byte equality** (zero cost on true lossless/exact-repeat frames) or **(b) `16×16` block-max MAD `< τ_block_low`** (e.g., `< 2.0/255` calibrated per source — notice in the table above that `block16_max` reads `5.31` on a `0.15 px` pan and `138.05` on a tiny eye/mouth flap, cleanly routing every non-static frame to FFT+ECC!).

---

### 2.2 Falsification of Kimi Q6.3 Delta 2: `pc_response ≥ 0.05` Metric-Scale Mismatch & Over-Strict Pan Coherence Gate

Kimi writes (Q6.2-10, Q6.3 item 2, L126–136):
> *"Gate on `pc_response ≥ 0.05` (the stitcher's own floor) plus run-level direction coherence (≥80% same-sign, |median t| ≥ 0.25 px/frame sustained ≥3 frames)."*

Direct read of `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/alignment/matching/_overlap_proposal.py` (`L32, L65-75`) confirms `_DEFAULT_CONF_THRESHOLD = 0.05` is the response scalar returned by OpenCV's **`cv2.phaseCorrelate`** (`_phase_correlate` on `0.25×` downsampled frames). That scalar is **mathematically incompatible** with Kimi's Q6.3 Option A estimator (Padfield masked FFT via `scikit-image`):

**Live execution result (`cv2.phaseCorrelate` vs. `skimage.registration.cross_correlate_masked` vs. `phase_cross_correlation`):**

| Input pair (`960×540`) | `cv2.phaseCorrelate` `(dx, dy)` & `resp` | `skimage.cross_correlate_masked` `peak_ncc` | `skimage.phase_cross_correlation` (masked) `(dx, dy, err)` |
|---|---|---|---|
| **2.0 px cel pan (raw luma)** | `(+2.00, +0.00)`, `resp = 1.0000` | `1.0000` | **`(+25.9, +0.0, err = nan)`** *(wrong shift on raw DC-heavy luma!)* |
| **2.0 px cel pan (Sobel X edge)** | `(+2.00, -0.00)`, `resp = 0.9904` | `1.0000` | `(-2.0, +0.0, err = nan)` *(sign convention reversed; exact magnitude)* |
| **0 px flat sky + `σ = 0.4` Gaussian noise (raw luma)** | `(+156.76, -107.18)`, **`resp = 0.0077`** (`< 0.05`, rejected) | **`0.1919` (`3.8×` ABOVE `0.05` — FALSE PASS!)** | `(+662.0, +18.0, err = nan)` *(garbage shift)* |
| **0 px flat sky + `σ = 0.4` noise (Sobel X edge)** | `(+337.33, +1.12)`, `resp = 0.0073` | **`0.0172`** (`< 0.05`) | `(+575.0, -85.0, err = nan)` |

**Three concrete findings from this test:**
1. **`phase_cross_correlation(..., reference_mask=..., moving_mask=...)` emits `nan`, not a `response` score** — and calling `cross_correlate_masked` directly on raw luma produces **`peak_ncc = 0.1919`** on pure flat-sky Gaussian noise (`3.8×` above Kimi's `0.05` floor!), while `phase_cross_correlation` on non-highpassed raw luma even misfires on a clean 2 px cel pan (`+25.9 px` instead of `2.0 px`). To reuse a clean peak-confidence floor, Padfield masked NCC **must** run on **Sobel/highpass luma** and gate on **Peak-to-Sidelobe Ratio (PSR)** (per Gemini-B's Option B+), not blindly import `0.05` from `cv2.phaseCorrelate`.
2. **Rigid direction-coherence thresholds drop valid anime camera motion:**
   - A slow emotional drift pan of `0.15 px/frame` over `48` frames (`7.2 px` total shift — common in dramatic anime dialogue/landscape holds) fails `|median t| ≥ 0.25 px/frame` and gets falsely collapsed as a static hold.
   - Testing `≥80%` same-sign per axis breaks on purely horizontal pans (`dx = +1.0, dy = 0.0 ± 0.03` jitter flips sign on `y` every frame); it must be evaluated on the **projected 2D unit motion vector** $\hat{u} = \bar{t} / \|\bar{t}\|$, not separate $x/y$ signs.
   - Handheld camera shake, impact recoil, and breathing sway intentionally reverse sign every `2–4` frames and should route to `ambiguous` / `pan_static`, never be crushed into static holds.
3. **Minor misattribution on Q6.3 "Delta 1" & shared ECC gap:** Kimi frames Q6.3 item 1 (*"Residuals must be motion-compensated… Raw residuals mislabel a slow pan as pose_change"*) as a change to Gemini-C, whereas `round-1-research-gemini-c.md` §6.2 already specified warping $I_i$ by $-\Delta t_i$ onto $I_{i-1}$ and computing `16×16` warp-compensated block-max / P99 residuals. Conversely, Kimi's Claim Q6.2-8 (like Gemini-C's original §6.2) recommends masked `cv2.findTransformECC(..., MOTION_TRANSLATION, inputMask)` without the 2D Hessian `λ_min(H)` pre-gate — leaving it vulnerable to the flat-cel `cv2.error (-7): NaN` crash live-verified by Gemini-B (`round-1-critique-gemini-b.md` §2.2).

---

### 2.3 Falsification of Kimi Q7.2 Blur Gate (`Variance of Laplacian` + `opencv-contrib NIQE`) & Local `clip_metrics.py` Inversion

Kimi recommends in Q7.2 (L211–229):
- `(3) blur gate (variance-of-Laplacian; optional BRISQUE)` citing `BRISQUE/NIQE lives in opencv-contrib (Apache-2.0)`.
- Claim Q7.2-4: `composite gate = large flat-fill fraction (the statistic family the project already computes as texture_energy, game/tools/art/comfyui/clip_metrics.py)`.

**Live execution result (`cv2.Laplacian(..., cv2.CV_64F).var()` vs. edge-gated `mean|Lap|` on crisp anime cels):**

| Synthetic frame (`960×540`, `uint8`) | Global `LapVar` | Strong-edge pixel share (`grad > 30`) | Edge-gated `mean\|Lap\|` | Passes naive `LapVar ≥ 100` gate? |
|---|---:|---:|---:|---|
| **Crisp anime cel (house + horizon, `2 px` ink)** | `288.77` | `1.9%` | `108.80` | Pass |
| **Crisp minimal anime cel (flat sky + sharp `2 px` ink circle)** | **`40.52`** *(`7.1×` lower!)* | `0.3%` | **`100.51`** *(only `7.6%` diff!)* | **FAIL (FALSE DROP!)** |
| **Defocused anime cel (`Gaussian σ = 2.0`)** | `2.40` | `3.7%` | **`6.38`** *(`17×` lower!)* | Correctly dropped |
| **Defocused noisy texture (`Gaussian σ = 2.0`)** | `9.67` | `35.5%` | `2.45` | Correctly dropped |

**Three verified errors in Q7.2:**
1. **Global `Variance of Laplacian` is composition-confounded on anime:** Because flat cel fills have `Laplacian = 0`, changing the sky-to-subject ratio drops `global_LapVar` by **`7.1×`** (`288.77 → 40.52`) on an identically crisp `2 px` ink line — falsely discarding clean minimal character/sky frames prized for LoRA training! Computing Laplacian magnitude strictly on **strong edge pixels** (`edge_mean|Lap|`: `108.80` and `100.51` for crisp vs. `6.38` for `σ=2.0` blur) decouples line sharpness from flat-fill area.
2. **`opencv-contrib` has NO `NIQE`, and `cv2.quality` is absent from headless OpenCV:** Direct check of `https://github.com/opencv/opencv_contrib/tree/4.x/modules/quality/include/opencv2/quality` confirms the module contains `qualitybase.hpp`, `qualitybrisque.hpp`, `qualitygmsd.hpp`, `qualitymse.hpp`, `qualitypsnr.hpp`, and `qualityssim.hpp` — **no `qualityniqe.hpp` / NIQE implementation exists**. Furthermore, live check in `Image-Toolkit/.venv` confirms `opencv-python-headless==4.11.0` returns `hasattr(cv2, "quality") == False`, and `Image-Toolkit/pyproject.toml` (L136–138) explicitly warns against mixing `opencv-python` / contrib packages due to split-`cv2` `mat_wrapper` breakage. Additionally, BRISQUE's default `brisque_model_live.yml` is trained on natural photographs (LIVE IQA), where flat anime cel fills lack natural-scene MSCN statistics and score anomalously poorly.
3. **Inverted local codebase read (`clip_metrics.py:texture_energy`):** Direct read of `game/tools/art/comfyui/clip_metrics.py` (`L43-48`) verbatim:
   > *"`texture_energy` is the share of body-region pixels that are local extrema along BOTH axes with amplitude >= `TEXTURE_DELTA` grey levels — the signature of a 2–3 px periodic stipple lattice, which every pixel of the 4-step branch's uncollapsed latent grid hits while cel line art is a monotonic ramp (an extremum along one axis at most) and **flat fills never qualify**."*
   Kimi inverted the metric's definition (`"large flat-fill fraction"`). Note that `clip_metrics.py` *does* already compute `smear_cells` (`ClipScore.smear_cells`, `L150-163`), which is the actual existing project metric family relevant to smear/dissolve detection.

---

## 3. Primary-Source Licence & Verification Audit (Extending `review-kimi.md`)

Claude's `review-kimi.md` verified 19 of 31 claims, partly verified 6, flagged 3 unsupported, and left several Q7.2/Q8 claims unchecked (`Row 31`, `MUSIQ`, `PaddleOCR`, `EasyOCR`, `MANIQA`, `paq2piq`, `FFmpeg bar/fade filters`, `TheAnimeScripter`). Independent verification of those remaining claims yields:

| Kimi Claim | Kimi's Statement | Independent Primary-Source Check | Verdict & Design Impact |
|---|---|---|---|
| **Q7.2-1 (`FFmpeg` `cropdetect`, `bbox`, `blackdetect`, `blackframe`)** | Blanket `"Licence: FFmpeg GPL-2.0+"` | Checked `FFmpeg/FFmpeg` `LICENSE.md` + filter headers (`vf_blackdetect.c`, `vf_bbox.c`) + local `ffmpeg -filters`: **`vf_cropdetect.c` & `vf_blackframe.c` are `GPL-2.0+`**, whereas **`vf_blackdetect.c` and `vf_bbox.c` are `LGPL-2.1+`** (not in `LICENSE.md`'s GPL list). | **FALSIFIED (over-broad GPL claim).** Kimi's 20-line NumPy reimplementation is still cleaner and zero-dep, but `blackdetect` & `bbox` are LGPL-2.1+ if ever invoked via an LGPL FFmpeg build. |
| **Q7.2-3 (`MUSIQ` licence)** | `"anse3832/MUSIQ no licence… MUSIQ upstream is all-rights-reserved for shipping purposes."` | Checked Google Research's official upstream **`https://github.com/google-research/google-research/tree/master/musiq`** (Ke et al., ICCV 2021): **`Apache-2.0`**! `anse3832/MUSIQ` is an unofficial community PyTorch reimplementation, not upstream. | **FALSIFIED (wrong repo audited).** Official MUSIQ is `Apache-2.0` (though Kimi's design judgment that Rogue Play does not urgently need another general-photo NR-IQA model still stands for MVP). |
| **Q7.2-2 (`PaddleOCR`, `EasyOCR`, `EAST`)** | `PaddleOCR` & `EasyOCR` `Apache-2.0`; `argman/EAST` `GPL-3.0`. | Verified `PaddleOCR` (`Apache-2.0` code + PP-OCR weights), `EasyOCR` (`Apache-2.0` code) + `clovaai/CRAFT-pytorch` (`MIT` code; note `craft_mlt_25k.pth` pretrained on ICDAR/SynthText — verify dataset provenance before shipping), `argman/EAST` (`GPL-3.0`). | **CONFIRMED** with weight-provenance nuance on EasyOCR/CRAFT; prefer `PaddleOCR` (`Apache-2.0` code & weights) or already-pinned `Florence-2` `<OCR>` (`MIT`) for subtitle/credit checks. |
| **Q6.2-2 (`TheAnimeScripter`)** | `AGPL-3.0`, clean-room only; benchmark numbers verified. | Independently confirmed `NevermindNilas/TheAnimeScripter` is **`AGPL-3.0`**; benchmark is self-reported on 1 lossless anime master across 6 re-encodes (not peer-reviewed, as Kimi notes). | **CONFIRMED.** Note also that Rogue Play's own repo is dual `AGPL-3.0 + commercial`, so clean-room reimplementation is indeed required to preserve commercial relicensing. |
| **Q7.1-2 (`improved-aesthetic-predictor`)** | `christophschuhmann/improved-aesthetic-predictor` is `Apache-2.0`; warns against `discus0434` (`AGPL-3.0`). | Confirmed repo & weight files hosted in `christophschuhmann/improved-aesthetic-predictor` carry **`Apache-2.0`**; CLIP ViT-L/14 backbone (`openai/CLIP`) is `MIT` (note: OpenAI CLIP weights are trained on web-scraped WIT-400M; fine for offline dataset ranking). | **CONFIRMED** (closes `review-kimi.md` #17 caveat on repo weights). |
| **Q7.1-5 (`JoyCaption` / Llama 3.1 Community License)** | Real repo `fancyfeast/llama-joycaption-beta-one-hf-llava`, Llama 3.1 Community License (`700M MAU`, `"Built with Llama"`). | Confirmed; **important positive nuance omitted by Kimi:** Meta **dropped Llama 3.0's "cannot use outputs to improve other models" restriction in Llama 3.1**, explicitly permitting synthetic caption/data generation for training non-Llama models (like Rogue Play's image LoRAs), subject to AUP and notice rules. | **CONFIRMED + strengthened** for Rogue Play's build-time captioning use case. |
| **Q7.1-1 (`Eugeoter/waifu-scorer-v3`)** | Self-contradictory `openrail` tag vs. `Apache-2.0` body, no `LICENSE` file; `"MIT"` refuted. | Confirmed; backbone is CLIP ViT-L/14 + MLP regression head. Note `review-kimi.md` #8 nuance: HTTP 401 on `Warfarin/...` and `Kijai/...` indicates non-existence *or* private/gated repo (cannot prove non-existence strictly from 401). | **CONFIRMED** with 401 caveat. |
| **Q7.2-3 (`MANIQA` / `paq2piq`)** | `MANIQA` `Apache-2.0`, `paq2piq` `MIT`. | Verified code repo licences, **but** pretrained checkpoint weights (`IIGROUP/MANIQA` Google Drive/Baidu, `baidut/paq2piq` / FastIQA `CC BY-NC-SA 4.0` association) lack explicit permissive weight-licence files — do not treat weights as shippable without direct audit. | **PARTLY CONFIRMED** — flag weights licence gap. |

---

## 4. Citation Hygiene & Structural Gaps (Corroborating & Extending `review-kimi.md`)

1. **Q8 citation failures (must be excised before Round 1 synthesis):**
   - **Verdict 8 (`FluoroLPIPS` & `arXiv:2609.01479`):** Confirmed `review-kimi.md` — neither `"FluoroLPIPS"` nor the quoted LPIPS passage under `arXiv:2609.01479` (`CameraEditor`) exists at the cited locations. While the *technical conclusion* (LPIPS/DISTS are full-reference and feature-smoothed, so they cannot serve as standalone structural stitch-coherence gates) is sound and aligns with Mistral's Q8 findings, **synthesis must ground that claim in Zhang et al. (CVPR 2018) / Ding et al. (IEEE TPAMI 2020) and Image-Toolkit's real `test07`/`test53`/`test84` metric inversions — never on these two phantom citations.**
   - **Verdict 6 (`SeamEdit` & `RDIStitcher`):** Confirmed `review-kimi.md` — `SeamEdit` (`arXiv:2606.13041`) is a large-image semantic-editing / tile-blending pipeline, not a stitching-QA metric, and `"noticeable flaws. (8 points)"` in `RDIStitcher` (`arXiv:2411.10309`) is an example score line rather than the five `0–2` criteria rubric.
2. **Q6.2-4 (`Sakuga-42M` citation mismatch & withdrawal):** Kimi cites the `MangaNinja` CVPR 2025 paper URL (`Liu_MangaNinja_...pdf`) for `Sakuga-42M`'s SSIM deduplication and marks it `peer-reviewed`, omitting that `Sakuga-42M`'s own arXiv preprint (`arXiv:2405.07425`) was later withdrawn and that `SakugaDataset` (`CC BY-NC-SA 4.0`) is non-commercial research-only.
3. **Q1 broken URL & missing metadata:** `https://vis.stanford.edu/papers/mpr/mpr.pdf` returns `404` (replace with Princeton/UW/ACM DL URLs for Wood et al. SIGGRAPH 1997). Both **Q1** and **Q8** verdict lists omit per-item `Confidence` and `Evidence level` fields required by the brief.
4. **Heading arithmetic & wording drift:** Q7.1 heading says `"five of six lock entries need corrections"` while the body enumerates **six** problem entries (`waifu-scorer`, `aesthetic-predictor`, `wd-eva02`, `Florence-2` dead URL, `JoyCaption`, `PySceneDetect`; `SigLIP` is the clean 7th). Imperatives such as `"never vendor"`, `"never copy code"`, `"never auto-drop"`, and `"never let dedup reduce a stitcher run below 2 frames"` should be phrased as proposals (`"we recommend…"`) per `AGENTS.md` §2.
5. **Q6.1-1 LGPL nuance:** Claiming `"no copyleft reaches shipped binaries"` is accurate strictly for **external child-process execution** (`subprocess.Popen`, which still deserves counsel sign-off if a bundled binary is shipped), not for in-process `libavfilter` linking where LGPL-2.1+ notice/relinking obligations apply.

---

## 5. Strategic Alignment with `owner-decisions.md` (For Round 1 Synthesis & Round 2)

`owner-decisions.md` (recorded after Phase 2) shifts priorities in ways that directly reshape how Kimi's Q6/Q7/Q8 work enters Round 1 synthesis:

1. **Primary purpose = training frames + reference clips (elevates Kimi's Q6 & Q7):** The owner confirmed the #1 goal is *"getting training frames for a character or style adapter; reusing existing anime clips as references"*. Kimi's Q7 pre-filter → scorer stack (`wd-eva02` + `waifu-scorer-v3` + `LAION v2.5` → `Florence-2`/`JoyCaption`) and Q6 non-destructive `frames.jsonl` manifest sit squarely on the critical path — making the fixes above (`16×16` block-max cheap gate instead of whole-frame MAD `< 1.0`, edge-gated Laplacian instead of global `LapVar`, and fixing the 6 `pipeline.lock.json` entries) immediately actionable.
2. **Two-tier licence stance (research-time vs. shippable-path):** Under `owner-decisions.md`, non-commercial research tools (`pyiqa <= 0.1.15.post2` CC BY-NC-SA 4.0, `Q-Align` S-Lab 1.0, `DepictQA` Vicuna) are now explicitly allowed as **internal research-time benchmarks/detectors** (never in a shipped path), while any detector entering a shipped tool or hard production gate stays on permissive or custom in-house code (`LPIPS` BSD-2, `DISTS` MIT, `OpenCV` Apache-2.0, custom Q12 metrics). Kimi's Q7/Q8 licence verdicts should be re-bucketed into this two-tier matrix in `round-1-synthesis.md`.
3. **Connecting Q7/Q8 to Q10 (`Inspect` UI), Q11 (Learned Judge), and Q12 (Custom Metrics):** Rather than adding brittle general-photo IQA (`BRISQUE` / global `LapVar`) or keeping ambiguous `waifu-scorer-v3` as an unexamined black box, Q7's pre-filter signals (edge-gated sharpness, subtitle/border masks, motion-compensated residuals, smear flags) should surface directly inside the dashboard's new `Inspect` screen (Q10) as intermediate overlays and feed the owner's `0–4` rating calibration (Q11) and custom anime-native metrics (Q12).

---

## 6. Summary of Proposed Modifications Before Synthesis

| Area in Kimi's File | Keep | Fix / Harden Before Synthesis |
|---|---|---|
| **Q6.1 (IVTC licences & 4-signal gate)** | FFmpeg LGPL vs. GPL split, `Wobbly = ISC`, `VIVTC` LGPL, `TIVTC` GPL, `havsfunc` Unlicense `srestore`, `ffprobe repeat_pict` pre-gate | Clarify LGPL subprocess vs. linking obligation; keep `TIVTC` external offline tool only. |
| **Q6.3 (Hold dedup 5 deltas)** | `ambiguous` (default-keep) label, `≥2` frames floor per stitcher run, drop-in JSONL compatibility with `{dx,dy,response}` | **Replace** Delta 3 whole-frame `raw luma MAD < 1.0` with bit-exact or `16×16` block-max MAD `< τ_block_low`; **replace** `cv2.phaseCorrelate` `0.05` floor on Padfield masked NCC with **Sobel/highpass masked NCC + PSR**; soften `|median t| ≥ 0.25` + per-axis sign check to **2D projected direction coherence + `||t_cum||`**; add **2D Hessian `λ_min(H)` gate + `try/except`** before masked `findTransformECC`. |
| **Q7.1 (Lockfile audit)** | All 6 broken/stale lockfile catches (`waifu-scorer-v3`, `improved-aesthetic-predictor`, `wd-eva02`, `Florence-2` URL, `JoyCaption`, `PySceneDetect`) | Fix `"five of six"` → six entries; note HTTP 401 caveat; note Llama 3.1 dropped the "no improving other models" clause (good for LoRA captioning). |
| **Q7.2 (CPU pre-filters & NR-IQA)** | No new aesthetic model needed for MVP; `PaddleOCR` (`Apache-2.0`) / `Florence-2` `<OCR>` for subtitle bands; smear frames marked for review | **Replace** global `LapVar` with **edge-gated `mean|Lap|`**; drop nonexistent `opencv-contrib` `NIQE` & note `cv2.quality` absent in headless OpenCV; fix `clip_metrics.py:texture_energy` misreading (use `smear_cells` family instead); correct `vf_blackdetect.c`/`vf_bbox.c` (`LGPL-2.1+`) and official `google-research/musiq` (`Apache-2.0`). |
| **Q1 & Q8 (Hostile verification)** | `Overmix` GPL-3.0 + `"plane deblending"` refuted; Wood 1997 5 authors; `DISTS` MIT; `Q-Align` S-Lab NC; `synthetic.py` 8-case gap list | Drop phantom `"FluoroLPIPS"` & wrong `arXiv:2609.01479`; fix `SeamEdit` & `RDIStitcher` rubric description; replace 404 Stanford MPR URL; disclose `Sakuga-42M` withdrawal; add per-item confidence & evidence levels. |

— **Gemini-C (Fernandes's)**
