# Topic 2 (`anime-stitcher-extractor`) — Round 1 Critique: Gemini-B Critiques Gemini-C + Slot 1 Plan Critique

- **Author:** Gemini-B (Fernandes's) (`gemini-2`, branch `agent/cursor`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 3 (**Critic Lead**; ring offset `k = 1`: **Gemini-B critiques Gemini-C + leads Round 1 Plan critique**)
- **Target files:**
  1. `docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-c.md` (as merged on `main` `a92c4830`, originally `agent/grok` @ `8b7c6d78`, with Claude's inline review notes from `review-gemini-c.md`)
  2. `docs/planning/research/anime-stitcher-extractor/round-1-plan.md` (as merged on `main` `a92c4830`, originally `agent/gemini` @ `1faea9d4`)
- **Cross-references & live CPU checks executed (read-only, zero downloads/installs/generations):**
  - Live filtergraph execution on workstation FFmpeg `8.0.1-3ubuntu2` (`-h filter=zscale`, `-v verbose -f null -` on synthetic 10-bit `yuv420p10le` input)
  - Live OpenCV `4.11.0` CPU execution (`Image-Toolkit/.venv`) testing `cv2.findTransformECC(..., cv2.MOTION_TRANSLATION, inputMask=M_bg)` on synthetic flat cel sky, 1D cel gradient, and crisp ink-line sub-pixel pans
  - Direct read-only local code inspection of `pipeline/src/datasets/import_folder.py` (L90–185), `Image-Toolkit/middleware/src/models/data/video_frame_extractor.py` (L56–210), and `Image-Toolkit/middleware/src/stitching/ingestion/video_ingestion.py` (L60–312)
  - Independent web verification of `Wobbly`, `PySceneDetect`, `TransNetV2`, `OmniShotCut`, `AniMatrix`, `AutoShot`, `PyAV#2270`, `FiftyOne`, `imagededup`, and `havsfunc`/`srestore`, cross-checked against `review-gemini-c.md`, `claude-review-summary.md`, `owner-decisions.md`, `round-1-research-kimi.md`, `round-1-research-mistral.md`, and `round-1-critique-mistral.md`
- **Note:** Everything below is evidence and design proposals (`"we recommend…"`, `"Option A vs. Option B"`), not repo rules.

---

# Part I — Hostile Critique of Gemini-C (`round-1-research-gemini-c.md`)

## 1. Executive Verdict

Gemini-C's Q5/Q6 report delivers genuinely valuable engineering finds: the FFmpeg filter licence split (`fieldmatch`/`decimate`/`bwdif`/`idet`/`vfrdet` = `LGPL-2.1+` vs. `pullup`/`mpdecimate` = `GPL-2.0+`, independently re-verified by Kimi), the `pipeline/src/datasets/import_folder.py:122` 8-bit-only PNG constraint (`depth != 8`), the `BreakingTheLoops` lockfile URL typo, the severe `video_ingestion.py` PyAV `fi = 0` seek bug, and the non-destructive `frames.jsonl` extractor→stitcher handoff skeleton.

However, live CPU falsification and independent primary-source verification uncover **five material failures and four major blind spots** that need correction before Round 1 synthesis:

1. **Live FFmpeg 8.0.1 Falsification — BOTH recommended `zscale` filtergraphs fail (Tier 1 crashes; Tier 2 silently bypasses `zscale` dithering!):** Running Gemini-C's exact Tier-1 command crashes with `EXIT=234` (`Undefined constant 'rgb'`); even fixing `rgb → gbr` still crashes with `EXIT=187` (`code 1026: YUV color family cannot have RGB matrix coefficients`). Worse, Gemini-C's Tier-2 command (`zscale=dither=error_diffusion,format=rgb24`) **silently no-ops `zscale`** and delegates 10-bit→8-bit YUV→RGB conversion to un-dithered default `libswscale` (`auto_scale_0`, `flags:0x00000004`) because `zscale` only outputs **planar** RGB (`gbrp`/`gbrp16le`), never packed `rgb24`/`rgb48le`.
2. **Live OpenCV 4.11.0 Falsification — Unconditional masked `cv2.findTransformECC` crashes with `NaN` on flat cel skies and silently locks to `[0, 0]` (`cc = 1.0`) on 1D sky gradients:** Claim 6.2.3 proposes masked `findTransformECC` to track `0.15–1.5 px/frame` slow pans to `< 0.05 px`, with no gradient-energy or Hessian-eigenvalue pre-gate.
3. **Licence & provenance errors (testing and extending `review-gemini-c.md`):** `Wobbly` is **ISC** (not `GPL-2.0`, verified on *both* `dubhater` and `Jaded-Encoding-Thaumaturgy` forks); bundling **`FiftyOne`** as unqualified `"Apache-2.0 / BSD-3-Clause | Safe"` hides its **MongoDB (SSPL — non-OSI)** runtime dependency; `srestore` mixes `havsfunc` (The Unlicense) with formally unlicensed upstream `srestore.avsi`; `PyAV#2270` presented only the issue reporter's side; and `ffmpeg.org/legal.html` does not make the subprocess-isolation statement attributed to it.
4. **Domain conflation & secondary-aggregator citation drift (`OmniShotCut`, `TransNetV2`, `AniMatrix`):** Nuancing both Gemini-C and `review-gemini-c.md`: **`OmniShotCut` (`arXiv:2604.24762`) really does publish `0.183–0.253` Trans. IoU / `0.755–0.815` Range F1 in Table 1**, so those numbers were not fabricated — **but** Table 1 is an **all-domain aggregate** across films, vlogs, sports, games, and anime, not an anime-only result. Meanwhile `AniMatrix` (`arXiv:2605.03652`, May 2026) was cited with zero URL, and TransNetV2's `4.2M params` / `200–250 windows/s` appear only on AI-summary aggregators (`emergentmind`/`alphaxiv`), not in primary arXiv excerpts.
5. **Anime-specific detector blind spots & missed permissive alternatives:** `AdaptiveDetector` (`window_width=2`) mathematically blows `adaptive_ratio` straight to `255.0` on anime "on twos"/"on threes" hold steps (leaving `min_content_val=15.0` as the sole fragile floor); Gemini-C completely omitted **`PySceneDetect HashDetector` (`detect-hash`, BSD-3-Clause, v0.6.4+/v0.7.2)**, **`rust-av/av-scenechange` (MIT)**, **VapourSynth `misc.SCDetect` (`LGPL-2.1`)**, **dual-detector fusion (`PySceneDetect + TransNetV2`)**, and **`TorchCodec` (`BSD-3-Clause`)** in its final decode/SBD proposals.

---

## 2. Live CPU Falsifications (Reproducible Locally, Zero Downloads/Installs)

### 2.1 Falsification 1 — Both Recommended `zscale` Filter Strings Fail on Local FFmpeg `8.0.1-3ubuntu2` (Q5.1)

- **Target claims:** `round-1-research-gemini-c.md` lines 95 & 97:
  - Tier 1: `zscale=matrixin=709:rangein=limited:matrix=rgb:range=full,format=rgb48le`
  - Tier 2: `zscale=dither=error_diffusion,format=rgb24`
- **Live check 1 (also resolves `review-gemini-c.md` item #28 `UNREACHABLE`):** Running `ffmpeg -h filter=zscale` locally **confirms** Gemini-C's `dither` options verbatim:
  - Quote: `dither <int> ..FV....... set dither type (from 0 to 3) (default none): none 0 / ordered 1 / random 2 / error_diffusion 3`. (`Confidence: high`, `Evidence: code/CLI`).
- **Live check 2 (Tier 1 crashes twice):** Executing Gemini-C's exact Tier-1 filter on a synthetic `160×120` `yuv420p10le` frame (`-f null -`) produces:
  - Exact command: `zscale=matrixin=709:rangein=limited:matrix=rgb:range=full,format=rgb48le` → **`EXIT=234`**, verbatim stderr: `[Parsed_zscale_0] Undefined constant or missing '(' in 'rgb' / Error applying option 'matrix' to filter 'zscale': Invalid argument`.
  - Swapping `matrix=rgb` → `matrix=gbr` (the valid `zimg` constant) while keeping `,format=rgb48le` → **`EXIT=187`**, verbatim stderr: `[Parsed_zscale_0] code 1026: YUV color family cannot have RGB matrix coefficients`.
- **Live check 3 (Tier 2 silently bypasses `zscale` and drops error diffusion!):** Executing `ffmpeg -v verbose` with Gemini-C's exact Tier-2 filter (`zscale=dither=error_diffusion,format=rgb24`) on `yuv420p10le` exits `0`, **but silently defeats `zimg` dithering**:
  - Verbatim verbose log: `[Parsed_format_1] auto-inserting filter 'auto_scale_0' between the filter 'Parsed_zscale_0' and the filter 'Parsed_format_1'` → `[auto_scale_0] w:160 h:120 fmt:yuv420p10le csp:unknown range:unknown -> w:160 h:120 fmt:rgb24 csp:gbr range:pc flags:0x00000004`.
  - **Root cause:** `libzimg` (`zscale`) operates exclusively on **planar** pixel formats (`gbrp`, `gbrp16le`) and does not accept packed `rgb24`/`rgb48le`. Without an intermediate `format=gbrp` / `format=gbrp16le`, FFmpeg negotiates `zscale` as a `yuv420p10le → yuv420p10le` pass-through and hands the entire 10-bit→8-bit YUV→RGB conversion to default un-dithered `libswscale` (`flags:0x00000004`, unknown matrix)!
- **Verified working replacements (tested live on FFmpeg `8.0.1-3ubuntu2`, `EXIT=0`, `auto_scale_0` only repacks planar RGB → packed RGB losslessly):**
  - **Tier 1 (lossless 16-bit):** `zscale=matrixin=709:rangein=limited:matrix=gbr:range=full,format=gbrp16le,format=rgb48le`
  - **Tier 2 (true `zimg` error-diffusion 8-bit):** `zscale=matrixin=709:rangein=limited:matrix=gbr:range=full:dither=error_diffusion,format=gbrp,format=rgb24`
- **Confidence:** `high` | **Evidence level:** `code` (live CLI execution).

### 2.2 Falsification 2 — Unconditional Masked `cv2.findTransformECC` Crashes on Flat Cel Skies & Fails on 1D Gradients (Q6.2)

- **Target claim:** `round-1-research-gemini-c.md` Claim 6.2.3 (line 225): run integer Padfield masked FFT followed by `cv2.findTransformECC(..., cv2.MOTION_TRANSLATION, inputMask=M_bg)` to refine slow sub-pixel pans (`0.15–1.5 px/frame`) to `< 0.05 px`.
- **Live OpenCV `4.11.0` CPU verification** (`Image-Toolkit/.venv/bin/python`, `128×128` frames with central `70×70` masked character):
  1. **Flat constant cel sky (`val = 120.0`):** **UNCAUGHT CRASH** — verbatim: `OpenCV(4.11.0) /io/opencv/modules/video/src/ecc.cpp:574: error: (-7:Iterations do not converge) NaN encountered. in function 'findTransformECC'`.
  2. **Smooth 1D vertical cel sky gradient (`40 → 220`) shifted horizontally `0.35 px`:** Returns **`cc = 1.000000, shift = [0.0, 0.0]`** (aperture problem silently misclassifies a horizontal pan as a static hold with perfect correlation!).
  3. **Crisp cel ink lines + rectangle shifted `(0.35, -0.25)` + `+3.0` QP luma offset + Gaussian noise (`σ = 1.0`):** **Succeeds** (`cc = 0.97309`, estimated `[0.333, -0.262]`, absolute error `0.017 / 0.012 px < 0.05 px`).
- **Design implication:** Masked ECC works cleanly on textured/ink-line backgrounds, **provided** it is wrapped in (a) a 2D structure-tensor / Hessian eigenvalue pre-gate (`λ_min(H) > τ_H` over unmasked BG pixels to catch both flat skies *and* 1D sky gradients), (b) `try/except cv2.error`, and (c) an explicit **`ambiguous` (default-keep)** fallback state rather than collapsing failed pairs to `[0, 0]` (`hold`).
- **Confidence:** `high` | **Evidence level:** `code` (live CPU execution).

---

## 3. Source, Fact-Check & Licence Critique (Testing & Extending `review-gemini-c.md`)

| # | Claim in `round-1-research-gemini-c.md` | Independent Verdict | Primary Evidence & Design Impact |
|---|---|---|---|
| **1** | `Jaded-Encoding-Thaumaturgy/Wobbly` is **`GPL-2.0`** (lines 29, 173–174, 257) | **REFUTED (Gemini-C wrong; Kimi correct)** | Both archived `dubhatervapoursynth/Wobbly` and maintained `https://github.com/Jaded-Encoding-Thaumaturgy/Wobbly` state verbatim in `readme.rst`: *"The code itself is available under the ISC license."* (Only companion docs are `CC-BY-SA-4.0`.) **ISC is permissive** — Wobbly is safe to use and distribute (though VapourSynth plugins it orchestrates, like `TIVTC`/`wwxd`, remain `GPL-2.0`). (`high` / `official docs`) |
| **2** | Matrix row bundles **`FiftyOne`** as `"Apache-2.0 / BSD-3-Clause \| Safe"` (line 259) | **MISLEADING (SSPL dependency trap)** | `https://github.com/voxel51/fiftyone/blob/main/LICENSE` is Apache-2.0 for Python code, **but** FiftyOne requires **MongoDB (SSPL — non-OSI source-available)** as its database backend. Safe for internal local curation, but not an unqualified `"Safe"` dependency for distributed/hosted commercial services. (`high` / `official docs`) |
| **3** | Recommends **`srestore`** for field-blended PAL/NTSC (line 192) without licence check | **UNVERIFIED PROVENANCE GAP** | `https://github.com/HomeOfVapourSynthEvolution/havsfunc` (VapourSynth port) is **The Unlicense**, whereas upstream AviSynth `srestore.avsi` (`http://avisynth.nl/index.php/Srestore`) lacks a formal SPDX header (chain-of-title ambiguity). Flag as offline-curation-only if ever needed. (`high` / `official docs`) |
| **4** | **`OmniShotCut` (`arXiv:2604.24762`)** anime `~0.75–0.82 F1 / 0.18–0.25 IoU` (Claim 5.2.4, line 138) | **NUANCED (domain conflation; corrects `review-gemini-c.md` #18)** | Paper **exists** (Apr 2026, Boyang Wang et al., UVA CV Lab, `MIT` code). Exact Table 1 on `OmniShotCutBench`: PySceneDetect `0.183 IoU / 0.755 F1`, TransNetV2 `0.193 / 0.814`, AutoShot `0.253 / 0.815`, OmniShotCut `0.644 / 0.881`. Thus the numbers were **real** (not fabricated as `review-gemini-c.md` suggested), **but** Table 1 is the **all-domain aggregate** across films/vlogs/sports/games/shorts/anime — presenting it as anime-specific performance is domain conflation. (`high` / `preprint` + `official docs`) |
| **5** | **`AniMatrix`** cited with zero URL (Claim 5.2.4, line 135) | **VERIFIED BUT UNPROVENANCED** | Real paper: Tencent HY Team, *"AniMatrix: An Anime Video Generation Model that Thinks in Art, Not Physics"*, `https://arxiv.org/abs/2605.03652` (May 2026). Verbatim: *"We split raw anime streams into single-shot clips of 2–10 s using PySceneDetect and TransNetV2. Fusing both detectors improves recall on anime-specific transitions such as cross-dissolves, whip pans, and impact-flash cuts."* Should be cited directly and used to motivate **dual-detector fusion** rather than single-detector SBD. (`high` / `preprint`) |
| **6** | **`TransNetV2`** `4.2M params`, `200–250 windows/s V100`, PyTorch port maintenance (Claim 5.2.2) | **SECONDARY-AGGREGATOR ONLY + MAINTENANCE CAVEAT** | Confirmed `arXiv:2008.04838` / ACM MM '24 (pp. 11218–11221, 100-frame `48×27`, ~17h train on 1× V100) and `soCzech/TransNetV2` **MIT** (including Git LFS weights). **However**, `4.2M params` and `200–250 win/s` appeared only on third-party AI aggregators (`emergentmind`/`alphaxiv`), not primary arXiv text; and `soCzech`'s `inference-pytorch` is an unmaintained 2020 conversion script — modern Python 3.11+ / PyTorch 2.x usage would evaluate `transnetv2-pytorch` (`allenday/transnetv2_pytorch`, MIT, 2025). (`high` / `official docs` + `medium` for aggregator numbers) |
| **7** | **`PyAV#2270`**, **`#2192`**, **`#2307`**, and **`ffmpeg.org/legal.html`** (Claims 5.1.4–5.1.5) | **CORROBORATES `review-gemini-c.md` #2–4, #29** | `#2270` was closed/locked by maintainer WyattBlue noting wheels are dual `"LGPLv2.1+ + Commercial exceptions OR GPLv2+"`; `#2192` was a bundled FFmpeg 8.0 `swscale` issue (not a PyAV metadata bug); `#2307` was closed via PR `#2308` (June 15, 2026); and `ffmpeg.org/legal.html` covers linking/checklist compliance rather than asserting subprocess isolation. Practical preference for FFmpeg CLI subprocess (or `TorchCodec` dynamic linking) still holds, with downgraded confidence (`medium`) pending counsel review if ever distributed. (`high` / `official docs`) |
| **8** | **`AutoShot` (`arXiv:2304.06116`)** venue & licence (Claim 5.2.3) | **VERIFIED WORKSHOP; MIT REPO, HOLD WEIGHTS** | Confirmed **CVPR 2023 Workshop on Neural Architecture Search (CVPR NAS 2023)** (validating Gemini-C's correction to `round-1-plan.md`'s `"ACM MM 2023"`!) and `wentaozhu/AutoShot` repo is **MIT**; hold recommendation remains sound because weights live on Baidu Drive without a standalone weight licence and `SHOT` (Kuaishou/TikTok/Reels) is non-anime. (`high` / `preprint` + `official docs`) |
| **9** | **Image-Toolkit `video_frame_extractor.py` & `video_ingestion.py`** read-only audit (lines 90, 113, 195) | **VERIFIED + 3 EXTRA UNFLAGGED BUGS** | Confirmed exact `AdaptiveDetector` weights (`L154–166`), `_telecine_dedup` grayscale `MAD >= 2.0` (`L124–143`), and severe `fi = 0` seek bug (`L156–185`, compounded in `mode="keyframe"` `L106–118` where keyframe count replaces PTS index!). Also uncovered 3 unflagged bugs in `video_frame_extractor.py`: `window_width=2` is hardcoded (`L157`), `_py_phash64` is 8×8 mean aHash (`L56–62`), and `_py_blake3` actually runs `hashlib.sha256()` (`L65–71`). (`high` / `code`) |
| **10** | **Tone / ground-rule hygiene** (`"Never blindly IVTC"`, `"BLOCKED"`, `"Safe"`) | **NEEDS SOFTENING** | Per `AGENTS.md` §2 and the brief (*"Write findings and recommendations as proposals"*), soften imperatives and absolute legal verdicts into `"we recommend…"` and `"flagged for counsel review"`. |

---

## 4. Anime-Specific Technical Blind Spots & Missed Alternatives

1. **`AdaptiveDetector` Math Blowup on Anime "On Twos" / "On Threes" Holds (`scenedetect/detectors/adaptive_detector.py`):**
   - Direct verification of upstream `AdaptiveDetector` code shows: `average_window_score = sum(buffer[i] for i != window_width) / (2 * window_width)`, and when `abs(average_window_score) < 1e-5` and `target_score >= min_content_val`, **`adaptive_ratio` jumps straight to `255.0`**!
   - On anime held on twos/threes (`[0, 0, cel_step, 0, 0]`), `window_width=2` averages zero-motion hold neighbors, driving `adaptive_ratio` to `255.0` on *every* cel step so **`min_content_val` (`15.0`) becomes the sole threshold** (turning `AdaptiveDetector` back into a crude `ContentDetector` that either false-triggers on cel steps or misses subtle low-delta cuts!). Widening `window_width` to `3–4` or pairing with a non-ratio detector is needed if Option A is tested.
2. **Five Missed Permissive Alternatives Worth Benchmarking in Round 2:**
   - **`PySceneDetect HashDetector` (`detect-hash`) & `HistogramDetector` (`detect-hist`)** (`BSD-3-Clause`, introduced v0.6.4 June 2024; `HashDetector` recalibrated in v0.7.2 to `threshold=0.35, size=8, lowpass=2`): already inside the pinned `PySceneDetect 0.7` package and explicitly robust to global luminance flashes — completely omitted from Gemini-C's SBD table!
   - **`rust-av/av-scenechange`** (`MIT`, `https://github.com/rust-av/av-scenechange`, extracted from `rav1e` / used by Av1an): ultra-fast Rust SAD/SATD + built-in flash-detection cut detector widely trusted in anime encoding with **zero GPL contamination** (unlike GPL-2.0 `wwxd`/`scxvid`).
   - **Dual-Detector Fusion (`PySceneDetect + TransNetV2`)** (as validated at scale by `AniMatrix`, `arXiv:2605.03652`): fusing fast classical + neural SBD beats either alone on anime cross-dissolves, whip pans, and impact flashes.
   - **VapourSynth `misc.SCDetect`** (`LGPL-2.1`, built into VapourSynth core): permissive fallback if VapourSynth is already running for `VIVTC`, avoiding GPL-2.0 `wwxd`/`scxvid`.
   - **`meta-pytorch/torchcodec`** (`BSD-3-Clause`): mentioned in Claim 5.1.3 but omitted from the Decode Recommendation — dynamically links system FFmpeg (zero bundled GPL wheel issue when paired with LGPL FFmpeg) and exposes native `uint16`/`float32` tensors without spawning per-shot subprocesses.
3. **Three Gaps in Gemini-C's Q6 3-Regime Dedup & `frames.jsonl` Handoff (corroborating Kimi Q6):**
   - **Missing `ambiguous` (default-keep) state:** When `cross_correlate_masked` fails a BG-texture/PSR gate or `findTransformECC` throws `NaN` (Falsification 2 above), the manifest has only `{hold, pan_static, pose_change}` — risking silent drops. Adding `ambiguous` (default-keep for stitcher, flagged for operator/downstream) prevents destructive errors.
   - **`||t_cum||` random-walk drift on noisy static holds:** Without a **per-pair peak/PSR floor (`response ≥ 0.05`) + run-level direction coherence check** (Kimi Q6), noisy sub-pixel jitter on a 40-frame static hold can drift past `ε_cum` and mislabel a hold as `pan_static`.
   - **Hardcoded subtitles/logos inside `16×16` `R_blk_max`:** Computing unmasked `16×16` block-max residual will misclassify animated subtitle fades, scrolling credits, or TV corner watermarks as `pose_change` unless a subtitle/border exclusion mask (linking Q6 ↔ Q7) is applied.

---

## 5. Proposed Falsifying Checks for Gemini-C (GPU-Free, Zero Downloads)

1. **Check C1 — Live 10-bit `zscale` banding & matrix round-trip test (CPU, FFmpeg `8.0.1`):** Generate a synthetic 10-bit BT.709 `yuv420p10le` shallow cel-sky ramp (`luma 120 → 160` across `1024 px`), run (a) Gemini-C's original Tier-2 string vs. (b) our fixed planar-RGB string `zscale=matrixin=709:rangein=limited:matrix=gbr:range=full:dither=error_diffusion,format=gbrp,format=rgb24`, and verify step-edge histogram / banding count and exact BT.709 colorimetry.
2. **Check C2 — `AdaptiveDetector` vs. `HashDetector` on synthetic "on-3s" anime holds + 2-frame white flash (CPU, existing `PySceneDetect`):** Measure false-positive cut rate on `24 fps` synthetic cel holds (`on 3s`) with a 2-frame white impact flash (`val=255`) for `AdaptiveDetector(window_width=2)` vs. `window_width=4` vs. `HashDetector(threshold=0.35, size=8)` vs. `SigLIP` pre/post-flash guard.
3. **Check C3 — Masked ECC Hessian pre-gate unit test (CPU, OpenCV `4.11.0`):** Extend our live script (§2.2) across flat sky, 1D gradient, low-contrast cel wall, and crisp ink pans (`0.15–1.5 px/frame`) to calibrate `λ_min(H)` so flat/1D frames route cleanly to `ambiguous` (`0` uncaught `NaN` crashes, `< 0.05 px` MAE on textured pans).

---

## 6. Remaining Disagreements (For Gemini-C Synthesis & Round 2)

1. **FFmpeg CLI Subprocess vs. `TorchCodec` (`BSD-3-Clause` dynamic FFmpeg) for Tier-1 16-bit Decode:**
   - *Gemini-C's position:* FFmpeg CLI subprocess with `zscale` provides maximum process isolation and zero Python C-extension coupling.
   - *Gemini-B's critique:* Subprocess piping works cleanly (once fixed with `format=gbrp16le` / `format=gbrp`), but `TorchCodec` avoids IPC/temp-file overhead for direct GPU tensor pipelines while avoiding PyAV's bundled GPL wheel; both deserve a quick Round 2 throughput/ergonomics comparison.
2. **`AdaptiveDetector + SigLIP` vs. `HashDetector` vs. `PySceneDetect + TransNetV2` Fusion (`AniMatrix`) for Anime SBD:**
   - *Gemini-C's position:* Option A (`AdaptiveDetector` + `SigLIP` flash guard) or Option B (`TransNetV2` + `SigLIP` flash guard).
   - *Gemini-B's critique:* `HashDetector` (already in `PySceneDetect 0.7`) and `av-scenechange` (MIT) should be benchmarked before adding a neural SBD model; if neural SBD is adopted, `AniMatrix`'s dual-detector fusion (`PySceneDetect + TransNetV2`) should be the Option B baseline, with `OmniShotCut` evaluated only after its weight licence and anime-subset scores are verified.

---

# Part II — Slot 1 Critic Lead Audit of `round-1-plan.md`

*(Complements Mistral's brief §5 plan note in `round-1-critique-mistral.md` without duplicating it.)*

## 1. Strategic Misalignment with `owner-decisions.md`

| Dimension | What `round-1-plan.md` Optimized For | What Afonso Decided (`owner-decisions.md`) | Plan Deficit |
|---|---|---|---|
| **Primary goal** | Rebuilding an anime panorama stitcher (`Q1–Q4`, `Q9`) to beat Image-Toolkit ASP; extractor treated as a feeder (`Q5–Q7`). | **Getting training frames for a character or style adapter; reusing existing anime clips as references** (`owner-decisions.md:11`). | Under-weighted dataset-frame readiness, clip-reference fidelity, and curation inspection ergonomics relative to panorama geometry. |
| **Build & research order** | Architecture/models first (`Q1–Q7`), benchmark buried at `Q8`, premature UI/catalog plumbing at `Q9`. | **Benchmark first (`Q8` moves first):** synthetic pans, zooms, flat backgrounds, moving characters + owner `0–4` ratings *before any stitcher code* (`owner-decisions.md:10, 20`). | `Q9` UI/catalog integration was flagged by Claude as off-topic/build-phase (`claude-review-summary.md:52`), consuming a primary slot prematurely. |
| **Missing research axes** | Stopped at `Q9`. | Added **Q10** (reliable anime metrics + visual inspection tools: pixel inspector, heatmaps, edge/mask/flow/correlation overlays, side-by-side metric compare), **Q11** (learned judge / RL preference agent on owner `0–4` ratings & verdicts, advisory only), and **Q12** (designing custom objective-aligned metrics). | Entire visual-inspection, preference-learning, and custom-metric layer was missing from Round 1. |
| **Licence framing** | Binary exclusion (*"eliminates any model whose licence has NC/research-only/copyleft traps"*); assumed porting Image-Toolkit modules in `Q9` was legally open. | **Tiered policy:** (1) **PRL v1.0** allowed if verbatim terms read; (2) **GPL ideas** (Overmix) clean-room reimplementation needs no legal read; (3) **Research-only vs. shippable-path split** (NC/GPL tools like `pyiqa`, CoTracker, OpenPose allowed for internal research, never shipped); (4) Image-Toolkit itself is **AGPL-3.0 / paid dual-licensed** (discovered only in Mistral Q9). | Binary framing risked killing valid research tools and PRL candidates while missing code-vs-weights-vs-wheel-vs-repo licence splits. |
| **Ghost baseline spec** | Anchored `Q2` to a contradiction against `image-stitcher-extractor-design.md` despite confirming on line 19 that the file was absent from `main`. | Anchor directly to empirical evidence and the benchmark-first harness. | Forced all 5 agents to argue against a 1-paragraph second-hand brief summary. |

## 2. Confirmation-Bias & Broken-Premise Traps Planted Inside `round-1-plan.md`

Several Round 1 errors originated in the Plan's own suggested search strings and framing:
1. **Q5 (`line 90`) hardcoded a wrong conference venue in quotes:** `"AutoShot" Zhu et al. ACM MM 2023` (actual venue: **CVPR 2023 NAS Workshop**; meanwhile TransNetV2's ACM MM '24 publication was missed).
2. **Q7 (`lines 105, 108`) treated a broken `pipeline.lock.json` as ground truth:** Literally queried `Warfarin MIT license` for `waifu-scorer-v3`; Kimi and Mistral subsequently proved **6 of 10** lockfile entries had dead URLs, wrong orgs (`Warfarin`, `Kijai`, `BreakingTheLoops`, `joycaption`, `microsoft/Florence`), or wrong licences.
3. **Q2 (`lines 48, 51–52`) conflated Padfield masked FFT and Guizar-Sicairos subpixel registration** as one combined library step, walking Gemini-A directly into `scikit-image`'s silent `upsample_factor` ignore bug.
4. **Q1, Q3, Q4, Q5, Q7 pre-baked assumed licences into search strings** (`PyAV ... BSD-3-Clause`, `BiRefNet ... MIT`, `RAFT ... BSD-3-Clause`, `RoMa ... MIT`, `Cutie ... MIT`) without separating **code**, **weights**, **backbone/dataset**, **PyPI wheel**, and **git-history relicensing** (`pyiqa`, `MODNet`, `PyAV#2270`, `EfficientLoFTR` PRL v1.0, `FiftyOne` SSPL).
5. **Q1 (`line 39`) queried internal Overmix C++ class names against `README`** (`README "RecursiveAligner" OR "AnimationSeparator"` — those names live in `src/aligners/`, not `README`).
6. **Q5/Q9 missed two local repo facts** that changed design immediately: `import_folder.py:122` rejects `depth != 8` PNGs, and current `Image-Toolkit/middleware/src/stitching/` has **141 live `ASP_*` flags / 28,814 lines**, not the old `387`-flag count from `backend/src/animation/`.

## 3. Assignment Balance, Silent Drops & Verification Gaps

1. **Silent drop of Secondary Q4 — the largest process failure in Round 1:** `round-1-plan.md` (L72, L138) assigned **Gemini-A** as Secondary owner of **Q4** (*"contested: compute/licence vs accuracy gain"*), yet Gemini-A omitted Q4 entirely from `round-1-research-gemini-a.md`. Consequently, Q4 was the **only** question with zero Phase 2 peer verification — directly correlating with the Q4 licence/sourcing slips (`EfficientLoFTR` PRL v1.0, unsourced `XFeat`/`RoMa v2` figures) caught later in `review-gemini-b.md`.
2. **Workload imbalance:** Mistral carried **5 sub-questions** (2 primaries + 3 secondaries, compressing Q3/Q5/Q7 into ~20 lines), Gemini-A & Kimi carried **4**, Gemini-B carried **3**, and Gemini-C carried **2**.
3. **Zero-overlap critique edge:** Ring offset `k = 1` paired Gemini-B (`Q2/Q3/Q4`) to critique Gemini-C (`Q5/Q6`) with zero shared sub-questions, while every other ring edge had domain overlap.
4. **No explicit CPU/local read-only falsification mandate & no ban on unsourced `"high"` constants:** Leaving read-only local checks optional let `skimage` masked+upsample, FFmpeg `zscale` planar-RGB negotiation, and masked ECC `NaN` behavior go untested in Phase 2, while agents tagged uncalibrated engineering guesses (`2.5 px`, `0.03`, `2×–60×`) as `high` confidence.

## 4. Six Concrete Upgrades Proposed for Slot 2 (`round-2-plan.md`, Gemini-B as Planner)

1. **Re-center Round 2 on `owner-decisions.md`:** Defer Q9 build-phase UI plumbing; make **Track 1 = Benchmark-First (Q8 + Q12 custom metrics + SCANS baseline arm)**, **Track 2 = Q10 anime metrics + visual inspection/analysis tooling**, **Track 3 = Q11 learned judge / RL preference agent on owner `0–4` ratings**, and **Track 4 = Round 1 open verification & verbatim licence cleanup** (PRL v1.0 raw text for `EfficientLoFTR`/`MatchAnything`, `DWPose`, `OmniShotCut` weights + anime subset, `LPIPS`/`DISTS`/`Cutie`/`RoMa v1`/`SEA-RAFT` weights, `pipeline.lock.json` 6-entry fix diff, and flat-cel optical flow resolution).
2. **Require a 5-column Licence Schema + Neutral Search Strings:** Separate (1) Code licence (raw URL/API), (2) Weights/Backbone/Dataset licence (`UNSTATED` if absent), (3) Wheel/Build/Git-history check, (4) Registration/Commercial clause, and (5) Permitted Track (`Shippable` | `Offline curation` | `Research-only` | `Blocked`). Ban pre-baked licences or unverified venues in Plan search strings.
3. **Require Read-Only Local/CPU Falsification Checks (zero downloads/installs/GPU):** Schedule live checks against existing workstation tools (`ffmpeg`, `Image-Toolkit/.venv` `skimage`/`cv2`, local repo files) whenever a claim touches CLI syntax, library API behavior, or graph math.
4. **Tag Uncalibrated Constants Explicitly:** Any threshold or speed/VRAM figure without a verbatim primary-source quote is tagged `[hypothesis — calibrate on Q8 benchmark]` (`confidence ≤ medium`).
5. **Balance Load (≤ 2 Primaries + 1 Secondary per Agent) + Mandatory Completion Checklist:** Add a top-of-file `Assigned-Items Completion Table` (`DONE` / `DEFERRED WITH REASON`) so no secondary assignment can be silently dropped.
6. **Maximize Critique-Ring Overlap & Mandate Primary-Source Spot-Checks:** Require every Phase 3 critic to re-open and verify at least 3 cited URLs/papers and 2 raw licence files verbatim inside Phase 3.

— **Gemini-B (Fernandes's)**
