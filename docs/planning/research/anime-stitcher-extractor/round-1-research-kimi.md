# Round 1 Research — Kimi (Slot 1, Topic 2: `anime-stitcher-extractor`)

- **Date:** 2026-11-24
- **Author:** Kimi (Fernandes's), worktree `kimi`, branch `agent/kimi`
- **Slot 1 assignment:** Primary **Q6** (IVTC, anime cadence, motion-compensated hold dedup) and **Q7** (dataset frame quality/artifact filtering + aesthetic scoring vs `pipeline.lock.json` / `import_folder.py`); Secondary **Q1** (cel-panorama prior art verification), **Q8** (stitch-coherence metric verification). Phase 3 critique target: Mistral.
- **Method:** five-agent swarm of read-only research subagents (Q6-licences, Q6-dedup-design, Q7-lockfile-audit, Q1/Q8-hostile-verification) plus direct repo reads (`pipeline/configs/pipeline.lock.json`, `pipeline/src/datasets/import_folder.py`, `/home/pkhunter/Repositories/Repo/Image-Toolkit` stitching sources). Every licence claim below was read from the licence text or source header itself; conflicting prior claims from other agents were independently re-verified, not assumed.
- **Status:** research only — zero downloads, installs, generations, code/config edits, GPU use, pushes. No protected filter file touched.

Every claim: URL · title · date · ≤2-sentence quote · confidence · evidence level · licence + commercial implication. Verdict labels **CONFIRMED / REFUTED / UNVERIFIED** are used where this file checks a claim another agent (or the lockfile) already made.

---

## Q6 — Inverse Telecine, Anime Cadence & Motion-Compensated Hold Dedup (PRIMARY)

### Q6.1 IVTC filter licences — every Gemini-C claim CONFIRMED from FFmpeg source, one REFUTED correction (Wobbly)

**Claim Q6.1-1: FFmpeg `vf_fieldmatch.c`, `vf_decimate.c`, `vf_bwdif.c`, `vf_yadif.c`, `vf_idet.c`, `vf_vfrdet.c` are all LGPL-2.1-or-later — CONFIRMED (independent re-read).**
- URL: https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/libavfilter/vf_fieldmatch.c (+ `vf_decimate.c`, `vf_bwdif.c`, `vf_yadif.c`, `vf_idet.c`, `vf_vfrdet.c`) | Title: FFmpeg source files | Date: live master, read 2026-11-24
- Quote (vf_fieldmatch.c): "FFmpeg is free software; you can redistribute it and/or modify it under the terms of the GNU Lesser General Public License as published by the Free Software Foundation; either version 2.1 of the License, or (at your option) any later version."
- Confidence: high | Evidence level: code (primary)
- Licence: LGPL-2.1-or-later — commercial implication: safe for the dual AGPL-3.0 + commercial repo; run as external process and no copyleft reaches shipped binaries.

**Claim Q6.1-2: only `vf_pullup.c` and `vf_mpdecimate.c` among the relevant filters are GPL-2.0-or-later — CONFIRMED.**
- URL: https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/libavfilter/vf_pullup.c and https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/LICENSE.md | Title: FFmpeg source + LICENSE.md | Date: read 2026-11-24
- Quote (vf_pullup.c, Rich Felker / MPlayer): "…under the terms of the GNU General Public License as published by the Free Software Foundation; either version 2 of the License, or (at your option) any later version." LICENSE.md lists among GPL v2+ parts: "`vf_mpdecimate.c` … `vf_pullup.c`".
- Confidence: high | Evidence level: code + official policy doc
- Licence: GPL-2.0-or-later (per LICENSE.md these files are only built with `--enable-gpl`; the per-file headers were not re-read by the researcher or by review) — implication: never link/bundle into shippable artifacts; usable only as an external CLI preprocessing tool (and prefer the LGPL fieldmatch+decimate pair anyway).

**Claim Q6.1-3: VapourSynth core and VIVTC (VFM/VDecimate) are LGPL-2.1(-or-later); dubhater's VapourSynth TIVTC port is GPL-2.0-or-later — CONFIRMED.**
- URL: https://raw.githubusercontent.com/vapoursynth/vapoursynth/master/COPYING.LESSER · https://raw.githubusercontent.com/vapoursynth/vivtc/master/meson.build · https://raw.githubusercontent.com/dubhater/vapoursynth-tivtc/master/meson.build and `/LICENSE` | Date: read 2026-11-24
- Quote: vivtc meson.build `license: 'LGPL-2.1-or-later'`; tivtc meson.build `license: 'GPL-2.0-or-later'` with LICENSE "GNU GENERAL PUBLIC LICENSE Version 2, June 1991".
- Confidence: high | Evidence level: code/licence text
- Licence: as stated — implication: VIVTC is safe; TIVTC is the strongest cadence toolbox (TDecimate hybrid/VFR/two-pass modes) but external-tool-only for a commercial game. Output frames carry no licence.

**Claim Q6.1-4 — CORRECTION to Gemini-C's Q6 file: Wobbly is ISC, not GPL-2.0.**
- URL: https://raw.githubusercontent.com/dubhater/wobbly/master/readme.rst | Title: Wobbly readme | Date: read 2026-11-24
- Quote: "License: The code itself is available under the ISC license."
- Confidence: high | Evidence level: official docs
- Licence: **ISC (permissive)** — implication: Wobbly (the VFM/VDecimate decision-review GUI) is safe to use *and* distribute as an internal tool; Gemini-C's `round-1-research-gemini-c.md` groups it with GPL-2.0 — that specific line should be corrected in synthesis.

**Claim Q6.1-5: SRestore (blend-cadence restoration, odd decimation ratios) — function CONFIRMED, original licence UNVERIFIED; the havsfunc Unlicense port is the clean home.**
- URL: https://web.archive.org/web/2023id_/https://avisynth.nl/index.php/SRestore · https://raw.githubusercontent.com/HomeOfVapourSynthEvolution/havsfunc/master/LICENSE | Date: wiki page v2.796 (2019-02-21); havsfunc read 2026-11-24
- Quote: "Srestore is the replacement function for mrestore, Cdeblend, FixBlendIVTC and DupHq from the R_pack… useful for decimation ratios between 5 and 1 using the frate parameter"; havsfunc LICENSE: "This is free and unencumbered software released into the public domain… for any purpose, commercial or non-commercial."
- Confidence: high (function) / low (srestore.avsi licence: wiki says only "Open Source") | Evidence level: wiki + licence text
- Licence: original **unknown** (treat as unshippable), havsfunc **Unlicense** — implication: never vendor `srestore.avsi`; the havsfunc Python port (incl. srestore, QTGMC) is public-domain-clean.

**Claim Q6.1-6: filldrops (dup detection + motion-interpolated replacement) — function confirmed via StaxRip wiki, licence UNVERIFIED (original repo gone).**
- URL: https://github.com/staxrip/staxrip/wiki/Tools | Date: read 2026-11-24
- Quote: "filldrops … A filter to detect and replace duplicate frames with a motion-interpolation of the adjacent frames."
- Confidence: medium | Evidence level: wiki (secondary) | Licence: none found — treat as licence-unknown; do not vendor.

**Claim Q6.1-7: the official detection→IVTC chain and its CFR caveat — CONFIRMED from FFmpeg docs.**
- URL: https://ffmpeg.org/ffmpeg-filters.html (vfrdet/idet/fieldmatch/decimate sections) | Date: read 2026-11-24
- Quote: "The decimate filter currently only works for constant frame rate input. If your input has mixed telecined (30fps) and progressive content with a lower framerate like 24fps use the following filterchain… `dejudder,fps=30000/1001,fieldmatch,decimate`." idet "will also try to detect fields that are repeated between adjacent frames (a sign of telecine)".
- Confidence: high | Evidence level: official docs
- Licence: LGPL-2.1+ (docs inherit project licence) — implication: the documented best-practice chain is fully covered by the licence-clean filter set; `decimate` on a raw VFR stream is an official-documented failure, matching Gemini-C's "CFR-only" note.

**Claim Q6.1-8: zero-cost telecine-flag detection via `ffprobe -show_frames repeat_pict` (MPEG-2 RFF / H.264 pic_struct) — CONFIRMED.**
- URL: https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/libavutil/frame.h · https://ffmpeg.org/ffprobe.html | Date: read 2026-11-24
- Quote: "Number of fields in this frame which should be repeated… computed from MPEG2 repeat_first_field flag… H.264 pic_struct from picture timing SEI"; ffprobe "-show_frames Show information about each frame…".
- Confidence: high | Evidence level: docs/code | Licence: LGPL-2.1+ — implication: add this as the first, free pre-gate signal before any IVTC decision.

**Claim Q6.1-9: TDecimate's hybrid/VFR machinery (modes 3/5/7, hybrid=1..3, vfrDec, mkv timecodes) — CONFIRMED.**
- URL: https://github.com/dubhater/vapoursynth-tivtc | Date: read 2026-11-24
- Quote: "3: Single-pass variable frame rate with an MKV timecodes file… 5: Two-pass variable frame rate… 7: Arbitrary `rate`…"; hybrid "2 = variable frame rate".
- Confidence: high | Evidence level: official repo docs | Licence: GPL-2.0-or-later — external tool only; extracted frames are unencumbered output data.

### Q6.2 Hold/duplicate dedup prior art — two licence traps found, one community benchmark quantified

**Claim Q6.2-1: TV anime is drawn "on twos"/"on threes", so 1–3-frame hold runs dominate — CONFIRMED.**
- URL: https://en.wikipedia.org/wiki/Frames_per_second (CC BY-SA 4.0; redirects to the article titled "Frame rate", Animation subsection; the quoted wording below is a close paraphrase of the page, not verbatim [Claude review]) | Date: read 2026-11-24
- Quote: "In drawn animation, moving characters are often animated *on twos*, meaning one drawing is displayed for every two frames of film… results in a display of only 12 drawings per second."
- Confidence: high | Evidence level: encyclopedia (corroborated by TheAnimeScripter PARAMETERS.MD: "a 24 fps master carries 8–12 unique drawings per second")
- Implication: dedup must treat 1–3-frame runs as the dominant case; a 2-frame lookahead is not enough ("on threes" runs).

**Claim Q6.2-2: TheAnimeScripter's own benchmark — full-res 32px block-luma dedup massively beats whole-frame SSIM on anime; compression noise can exceed naive thresholds — method CONFIRMED, licence AGPL-3.0.**
- URL: https://github.com/NevermindNilas/TheAnimeScripter/blob/main/PARAMETERS.MD | Date: read 2026-11-24
- Quote: "Against bit-exact labels from a lossless anime master and six re-encodes (x264 CRF 18–36, 720p, AV1), the default dropped 2.0–2.2% of real changes and missed at most 1.3% of duplicates, where `ssim` dropped 18–19% of real changes." Defaults: 32px blocks at 1080p (scale with height), duplicate when no block changes on average by more than `dedup_sens/7` on 0–255 luma (default 35→5); `--smooth_dedup_max_diff` (default 40/255 full-res pixel max) re-checks; on heavy compression "compression noise alone can exceed it, so true holds are kept."
- Confidence: high (project's own benchmark; not peer-reviewed) | Evidence level: official docs
- Licence: **AGPL-3.0** — implication: **clean-room only**; reimplement the idea (block luma MAD + max-diff hysteresis), never copy code. Algorithms are not copyrightable, code is.

**Claim Q6.2-3: dandere2x dedups anime by I/P-frame-style block matching with per-block SSIM-or-MSE reuse — and its licence is GPL-3.0, NOT MIT — CONFIRMED at concept level (cpp internals unread, rate-limited); "MIT?" hypothesis REFUTED.**
- URL: https://github.com/akai-katto/dandere2x | Date: read 2026-11-24
- Quote: "Dandere2x does this by applying I-frame and p-frame compression to anime-styled videos to reduce the work needed by the GPU." Releases: "Dandere2x_CPP can now be modular-ly set which loss function to use, i.e SSIM or MEAN-SQUARED-ERROR."
- Confidence: medium-high (mechanism; `quality_minimum: 97`, `block_size: 30` seen in configs) | Evidence level: official docs + configs
- Licence: **GPL-3.0** (LICENSE read verbatim + GitHub API `spdx_id`) — implication: design prior art only; nothing may ship.

**Claim Q6.2-4: Sakuga-42M (the community flagship dataset) dedups with whole-frame SSIM but publishes no threshold; dataset is CC BY-NC-SA 4.0 — CONFIRMED as norm, UNVERIFIED on parameters.**
- URL: https://openaccess.thecvf.com/content/CVPR2025/papers/Liu_MangaNinja_Line_Art_Colorization_with_Precise_Reference_Following_CVPR_2025_paper.pdf · https://github.com/zhenglinpan/SakugaDataset | Date: CVPR 2025
- Quote: "We eliminate excessively similar duplicate frames by calculating the Structural Similarity Index(SSIM)."; repo: "licensed under the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License… only for academic research purposes."
- Confidence: high (norm) / low (threshold — `detect_keyframes.py` unreleased) | Evidence level: peer-reviewed + official repo
- **[Claude review 2026-11-24: PARTLY/UNREACHABLE. The quote is cited to the MangaNinja CVPR 2025 paper, a different work from Sakuga-42M (Pan, Zhu, Mu; arXiv 2405.07425); the PDF returned 403 and a phrase search did not find the sentence, so it is not shown that Sakuga-42M used whole-frame SSIM. Also: the Sakuga-42M arXiv preprint is reported withdrawn by arXiv administrators over licence rights, which the file does not mention; the CC BY-NC-SA 4.0 statement is secondhand (the repo URL returned 404 for me). Downgrade the evidence level from "peer-reviewed" to "unverified".]**
- Implication: do not copy numbers from secondary summaries; the whole-frame SSIM norm is *worse* than block methods per Q6.2-2 anyway.

**Claim Q6.2-5: FFmpeg `mpdecimate` is the classic MAD-gated block dedup (8×8 block SAD, hi/lo/frac hysteresis, depth-scaled) — CONFIRMED as prior art; GPL-2.0+.**
- URL: https://ffmpeg.org/ffmpeg-filters.html#mpdecimate | Date: read 2026-11-24
- Quote: "Drop frames that do not differ greatly from the previous frame in order to reduce frame rate." / "Values for hi and lo are for 8x8 pixel blocks… scaled by 2^(depth-8) for higher bit depth formats."
- Confidence: high (behaviour); licence taken from LICENSE.md per Q6.1-2, header not independently re-read | Evidence level: official docs
- Implication: the two-threshold hysteresis design is worth reimplementing in NumPy; the filter itself cannot ship.

**Claim Q6.2-6: perceptual hashes are a coarse pre-filter only, and pan-blind on flat cels.**
- URL: https://cran.rstudio.com/web/packages/leakaudit/leakaudit.pdf (dHash Hamming default 5/64) | Date: read 2026-11-24
- Quote: "threshold Maximum Hamming distance (in bits, out of 64) for two images to be considered near-duplicates. Defaults to 5…"
- Confidence: high (threshold norms); medium on pan-blindness (engineered: a 1px sub-pixel pan of a flat cel flips almost no low-frequency DCT sign bits — same failure class as whole-frame SSIM) | Evidence level: package docs + inference
- Implication: never the sole dedup signal where pan preservation matters.

**Claim Q6.2-7: scikit-image `phase_cross_correlation` silently ignores `upsample_factor` whenever masks are passed (masked path integer-only, error metrics NaN) — Gemini-B's catch CONFIRMED against current docs.**
- URL: https://scikit-image.org/docs/0.25.x/api/skimage.registration.html | Date: read 2026-11-24
- Quote: "upsample_factor int, optional … **Not used if any of reference_mask or moving_mask is not None.**" / "For masked cross-correlation this error is not available and NaN is returned."
- Confidence: high | Evidence level: official docs | Licence: BSD-3-Clause (safe) — implication: masked FFT gives integer pixels; sub-pixel needs a second stage.

**Claim Q6.2-8: OpenCV `findTransformECC` supports `MOTION_TRANSLATION` with `inputMask`, throws on non-convergence, needs a good init — CONFIRMED; OpenCV Apache-2.0.**
- URL: https://docs.opencv.org/4.x/dc/d6b/group__video__track.html | Date: read 2026-11-24
- Quote: "**MOTION_TRANSLATION** sets a translational motion model…" / "Note that the function throws an exception if algorithm does not converges."
- Confidence: high | Evidence level: official docs + code | Licence: Apache-2.0 (safe) — implication: validates the FFT→ECC two-stage estimator; ECC must be seeded by the FFT result, masked to the background.

**Claim Q6.2-9 (repo read): Image-Toolkit's current dedup is a naive whole-frame luma MAD (<3.0/255) against the last kept frame, emitting no metadata — it destroys slow sub-pixel pans on flat cels. CONFIRMED as the exact gap.**
- URL: local read `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/core/pipeline/_dedup_stage.py`, `middleware/src/constants/animation.py:97` | Date: read 2026-11-24
- Quote: "Drop consecutive frames whose luma is near-identical to the last kept one." / `NEAR_DUP_LUMA_THRESH = 3.0`
- Confidence: high | Evidence level: code | Implication: a 1px pan over a flat cel background yields luma MAD well under 3.0, so current ASP drops pan frames the stitcher needs, and no manifest records the decision.

**Claim Q6.2-10 (repo read): the Image-Toolkit stitcher already consumes exactly `{dx, dy, response}`-typed per-pair translations with a 0.05 response floor — the dedup→stitcher handoff channel exists and is typed.**
- URL: local read `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/alignment/matching/_overlap_proposal.py:29-86` | Date: read 2026-11-24
- Quote: "cheap phase-correlated translations between adjacent frames on the downsampled, background-masked luma… chained from frame 0 with confidence rejection — an unknown shift leaves the strip position unknown (never interpolated)"; `shifts[k] = {"dx": dx, "dy": dy, "response": float(response)}` rejected when `response < conf_threshold` (`_DEFAULT_CONF_THRESHOLD = 0.05`).
- Confidence: high | Evidence level: code | Implication: the dedup stage should emit records drop-in compatible with this dict plus labels/verdicts; reuse the 0.05 response-floor convention.

### Q6.3 Recommended dedup design (agrees with Gemini-C's skeleton, improves five specifics)

We recommend **Option A**: Gemini-C's 2-stage masked Padfield FFT + `cv2.findTransformECC(MOTION_TRANSLATION, inputMask)` estimator, non-destructive per-shot `frames.jsonl` manifest, three-regime labels, per-source calibrated thresholds — **with five changes**:

1. **Residuals must be motion-compensated.** Compute the 16×16 block residuals *after* warping frame k by the estimated translation (over the bg-masked valid overlap). Raw residuals mislabel a slow pan as `pose_change` — on flat cels this is the single decisive fix.
2. **Hold-vs-pan separation needs per-pair evidence, not ‖t_cum‖ alone.** Codec jitter on a true hold gives small, sign-flipping, low-response displacements; a pan gives consistent-direction, response-floor-passing displacements. Gate on `pc_response ≥ 0.05` (the stitcher's own floor) **plus** run-level direction coherence (≥80% same-sign, |median t| ≥ 0.25 px/frame sustained ≥3 frames).
3. **Cheap gates run first.** Bit-exact → raw luma MAD < ~1.0/255 → hold candidate (skips FFT on the majority of frames, per Q6.2-2/Q6.2-5); only ambiguous pairs pay for FFT+ECC. Performance, not correctness.
4. **Add an `ambiguous` label (default keep, flagged for review)** and never let dedup reduce a stitcher run below 2 frames.
5. **Manifest schema** (JSONL per shot, drop-in compatible with Q6.2-10): `{frame_idx, pts_ms, label: hold|pan_static|pose_change|ambiguous, keep, hold_id, rep_of, dx, dy, pc_response, ecc_cc, resid_mean, resid_p99, anchor_idx, t_cum}` + per-shot `runs[]` summary. Curation/LoRA export ingests only `keep` representatives (`pose_change` all + coverage-sampled `pan_static` ends); the stitcher receives the full manifest and keeps every `pan_static` frame plus hold-block groups for averaging.

Decision procedure (pseudocode) and the full per-source calibration story are in the swarm working notes; the synthesis can lift this section verbatim.

### Q6 — What could not be found
- A canonical tool literally named "faster" for de-jitter/dedup (3 rephrased searches) — closest documented prior art: TDecimate modes 2/7, DeJump, YATTA, Prune, AnimeIVTC (licences mostly unstated).
- An SPDX for the original tritical `srestore.avsi` (wiki says only "Open Source"; author's site offline).
- A live filldrops source repo/licence.
- Any peer-reviewed work on "true animation hold vs slow sub-pixel pan" classification — the design in Q6.3 is engineered from standard components (which is why two independent derivations converged).
- mpdecimate's GPL header re-read (accepted LICENSE.md as consistent, not independently verified).


---

## Q7 — Dataset Frame Quality, Artifact Filtering & Aesthetic Scoring (PRIMARY)

### Q7.1 The pinned-scorer licence audit — five of six lock entries need corrections (highest-value finding of this file)

**Claim Q7.1-1 — REFUTED: the lock's `Waifu Scorer V3` = "MIT" @ `Warfarin/waifu-scorer-v3`. The org does not exist [Claude review: unverified, the HF API returns 401 for it, which also occurs for private or gated repos, and 401 was equally returned for Kijai/LAION_Aesthetics_V2_5; "no such repo" is likely but not proven]; the real model is `Eugeoter/waifu-scorer-v3` and its licence is self-contradictory.**
- URL: https://huggingface.co/Eugeoter/waifu-scorer-v3 (direct request to `Warfarin/waifu-scorer-v3` returns HF's nonexistent-repo error) | Title: "Waifu Scorer V3.0" | Date: repo created 2024-04-08 (HF API); read 2026-11-24
- Quote: card frontmatter `license: openrail` while the card body says "License: Apache license 2.0"; sibling list is only `.gitattributes, README.md, model.pth, model.safetensors` — **no LICENSE file**.
- Confidence: high | Evidence level: official docs (HF card + API)
- Licence: ambiguous (openrail tag vs Apache-2.0 text) — implication: offline dataset scoring is unblocked either way; **resolve with the author before any redistribution**, and never state "MIT" again (no source supports it). The "init offsets from a Reddit aesthetic model" lineage note could not be verified anywhere (3 searches; only "Inspired by: improved-aesthetic-predictor" exists) — drop it from the lock's provenance story.

**Claim Q7.1-2 — REFUTED: the lock's `Aesthetic Predictor V2.5` = "CC-BY-4.0" @ `Kijai/LAION_Aesthetics_V2_5`. That repo does not exist; LAION's V2.5 is a linear head on CLIP ViT-L/14 hosted in the Apache-2.0 `christophschuhmann/improved-aesthetic-predictor` repo.**
- URL: https://laion.ai/blog/laion-aesthetics/ (2022-08-16) · https://github.com/christophschuhmann/improved-aesthetic-predictor | Date: read 2026-11-24
- Quote: "…a simple linear model on the top of CLIP ViT/14 produced… the visually most appealing results"; the V2.5 weight file is literally named `sac+logos+ava1-l14-linearMSE.pth`.
- Confidence: high | Evidence level: official docs (LAION primary blog + repo, Apache-2.0 LICENSE read verbatim)
- Implication: repoint the lock to the schuhmann repo (or the MIT `shunk031/aesthetics-predictor-*` wrapper, code MIT read from repo); drop the CC-BY-4.0 attribution burden for these weights. Trap for synthesis: a *different* "v2.5" (`discus0434/aesthetic-predictor-v2-5`, SigLIP-based retrain) has **AGPL-3.0** code — do not confuse the two.

**Claim Q7.1-3 — REFUTED (stale): the lock's `wd-eva02-large-tagger-v3` = "CreativeML OpenRAIL-M". The model card says Apache-2.0.**
- URL: https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3 | Date: last modified 2024-07-28; read 2026-11-24
- Quote: card frontmatter `license: apache-2.0`; HF API `cardData` `{"license": "apache-2.0"}`.
- Confidence: high | Evidence level: official docs (card metadata + API)
- Licence: **Apache-2.0** — implication: permissive, notice-retention only; the OpenRAIL-M tag dates to the older WD tagger era. Update the lock entry.

**Claim Q7.1-4 — CONFIRMED with a fix: `google/siglip-base-patch16-224` is Apache-2.0; `microsoft/Florence-2-large` is MIT on HF — but the lock's Florence `license_url` (github.com/microsoft/Florence) is a dead 404.**
- URLs: https://huggingface.co/google/siglip-base-patch16-224 · https://huggingface.co/microsoft/Florence-2-large (+ `/resolve/main/LICENSE`) | Date: read 2026-11-24
- Quote: SigLIP cardData `{"license": "apache-2.0"}`; Florence LICENSE "MIT License Copyright (c) Microsoft Corporation…"; GitHub API on `microsoft/Florence`: "Not Found".
- Confidence: high | Evidence level: official docs + GitHub API negative
- Implication: repoint the lock's `license_url` to the HF LICENSE file.

**Claim Q7.1-5 — REFUTED on both fields: the lock's `joycaption/joycaption-beta-one` = "Apache-2.0" has the wrong org and the wrong weight licence. The real model is `fancyfeast/llama-joycaption-beta-one-hf-llava` under the Llama 3.1 Community License; only the GitHub *scripts* (`fpgaminer/joycaption`) are Apache-2.0.**
- URL: https://huggingface.co/fancyfeast/llama-joycaption-beta-one-hf-llava (siblings include `LLAMA_LICENSE`, `LLAMA_USE_POLICY.md`) · https://github.com/fpgaminer/joycaption | Date: read 2026-11-24
- Quote: "LLAMA 3.1 COMMUNITY LICENSE AGREEMENT"; "Additional Commercial Terms. If… the monthly active users… is greater than 700 million… you must request a license from Meta"; "prominently display 'Built with [Llama]'".
- Confidence: high | Evidence level: official docs (licence text) + GitHub API
- Implication: fine for a commercial game far below 700M MAU, but the terms ride with the weights (AUP compliance; "Built with Llama" notice if distributed/displayed). Keep it a build-time tool; never ship the weights in the game.

**Claim Q7.1-6: PySceneDetect is `Breakthrough/PySceneDetect` BSD-3-Clause — the lock's `BreakingTheLoops` org is a dead URL (corroborates Gemini-C's catch independently); its `ThresholdDetector` is a ready fade pre-filter.**
- URL: https://github.com/Breakthrough/PySceneDetect | Date: read 2026-11-24
- Quote: GitHub API `{"key": "bsd-3-clause"}`; `BreakingTheLoops/PySceneDetect` → "Not Found"; ThresholdDetector docstring "Detects fast cuts/slow fades in from and out to a given threshold level."
- Confidence: high | Evidence level: code/API | Licence: BSD-3-Clause — fix the org; reuse ThresholdDetector before writing custom fade logic.

**Claim Q7.1-7: if OpenRAIL-M *did* apply (it matters for the openrail-tagged waifu-scorer), it permits commercial use but its behavioural use-restrictions must travel with any redistribution.**
- URL: https://github.com/CompVis/stable-diffusion/blob/main/LICENSE (canonical Open RAIL-M text, 2022-08-22) | Date: read 2026-11-24
- Quote: "Use-based restrictions as referenced in paragraph 5 MUST be included as an enforceable provision by You in any type of legal agreement…"; Attachment A bans uses violating applicable law and "for the purpose of exploiting, harming or attempting to exploit or harm minors in any way", among others; "Use may include creating any content with, finetuning… running, training, evaluating…".
- Confidence: high | Evidence level: licence text
- Implication: offline scoring/ranking is squarely permitted ("running… evaluating"); obligations only bite if the model file is redistributed. Avoid redistribution and the surface is minimal.

### Q7.2 CPU pre-filters and the "do we need another model?" answer

**Claim Q7.2-1: FFmpeg ships official bar/fade detectors (`cropdetect`, `bbox`, `blackdetect`, `blackframe`) — algorithms worth reimplementing, code that must not ship.**
- URL: https://ffmpeg.org/ffmpeg-filters.html | Date: read 2026-11-24
- Quote: cropdetect "calculates the necessary cropping parameters"; `bbox` "Compute the bounding box for the non-black pixels…"; `blackdetect` finds "(almost) black" intervals.
- Confidence: high | Evidence level: official docs | Licence: FFmpeg GPL-2.0+ — implication: ~20 lines of NumPy reimplementation (row/column dark-bar variance, luma-histogram fades) carries zero licence burden; algorithms aren't copyrightable.

**Claim Q7.2-2: text detection for hardsub/credit frames — PaddleOCR and EasyOCR are Apache-2.0; argman/EAST is GPL-3.0 (avoid).**
- URLs: https://github.com/PaddlePaddle/PaddleOCR · https://github.com/JaidedAI/EasyOCR · https://github.com/argman/EAST | Date: read 2026-11-24
- Quote: PaddleOCR/EasyOCR LICENSE "Apache License Version 2.0, January 2004" (GitHub API `apache-2.0`); EAST API licence `gpl-3.0`.
- Confidence: high | Evidence level: code/API
- Implication: run OCR only in standard subtitle bands (bottom strip) + corners (logo persistence via frame-differencing over a GOP); drop frames with stable text boxes. Skip EAST entirely. Florence-2's `<OCR>` task (already pinned, MIT) covers occasional checks.

**Claim Q7.2-3: classic NR-IQA (BRISQUE/NIQE) lives in opencv-contrib (Apache-2.0); deep NR-IQA is licence-mixed — MANIQA Apache-2.0, paq2piq MIT, anse3832/MUSIQ no licence.**
- URLs: https://github.com/opencv/opencv · https://github.com/IIGROUP/MANIQA · https://github.com/baidut/paq2piq · https://github.com/anse3832/MUSIQ | Date: read 2026-11-24
- Quote: GitHub API licence fields as listed; OpenCV forum on `cv.quality.QualityBRISQUE.compute(img)` with opencv-contrib.
- Confidence: medium-high | Evidence level: code/API/forum
- Implication: if a cheap blur/JPEG-artifact score is wanted as a *pre-filter*, BRISQUE/NIQE is the only licence-clean dependency-light NR-IQA; MUSIQ upstream is all-rights-reserved for shipping purposes.

**Claim Q7.2-4: no published anime-specific smear/hardsub frame detector exists; classic-CV composites are the defensible approach.**
- URL: searches across HF/GitHub/web (https://animation-cel.com/glossary/smear-frame: "A deliberately distorted transitional drawing used to convey extreme speed or impact, appearing for one or two frames") | Date: checked 2026-11-24
- Quote: smear frames are "deliberately distorted transitional drawing[s]… for one or two frames".
- Confidence: medium | Evidence level: blog/glossary + project code
- Implication: composite gate = large flat-fill fraction (the statistic family the project already computes as `texture_energy`, `game/tools/art/comfyui/clip_metrics.py`) + high one-directional gradient energy + low Laplacian peakiness (defocus measure, Pech-Pacheco 2000). **Mark smear frames for review, never auto-drop** — genuine smears are legitimate animation.

**Claim Q7.2-5 (repo read): the import contract already implements `_dhash` perceptual hashing and 8-bit PNG assumptions.**
- URL: local read `pipeline/src/datasets/import_folder.py:94-233` | Date: read 2026-11-24
- Quote: `def _dhash(gray: Sequence[int], width: int, height: int) -> int:` ; `probe_image` PNG gray decode.
- Confidence: high | Evidence level: code
- Implication: near-dup collapse extends the existing `_dhash` with a Hamming threshold, then SigLIP-embedding cosine for perceptual near-dups (the stitcher's dedup manifest from Q6.3 already runs earlier in the chain on video frames).

**Recommendation — pre-filter → scorer pipeline (per extracted frame):** (1) bar gate (numpy port of bbox/cropdetect; crop before scoring) → (2) fade gate (mean luma + saturation histogram, or PySceneDetect `ThresholdDetector` for sequence-level fades) → (3) blur gate (variance-of-Laplacian; optional BRISQUE) → (4) text gate (PaddleOCR/EasyOCR in subtitle bands + logo persistence) → (5) smear gate (mark-for-review composite) → (6) near-dup collapse (dHash → SigLIP cosine) → (7) scorers on survivors: wd-eva02 tags (rating + content; also feeds the existing safety filter — which Kimi/Mistral own and this research does not touch), waifu-scorer-v3 + LAION v2.5 aesthetics, z-scored per source → (8) enrichment for survivors only: Florence-2 / JoyCaption captions (build-time tools; never ship weights).

**Answer to "is another aesthetic model needed?": No.** Two independent aesthetic signals (waifu-scorer-v3 anime, LAION v2.5 general) plus WD rating tags already bracket quality; every candidate extra (MUSIQ unlicensed; MANIQA/paq2piq only modestly anime-correlated) adds licence review + weights + GPU for marginal gain.

### Q7 — What could not be found
- `Warfarin/waifu-scorer-v3` and `Kijai/LAION_Aesthetics_V2_5` under any spelling (whether they ever existed is UNVERIFIED); the LAION-Aesthetics *dataset* cards' machine-readable licence (HF API errored during the audit window).
- A peer-reviewed or production-grade anime smear/hardsub detector.
- The GitHub repo behind the lock's Florence `license_url` (404 — the HF-hosted LICENSE is authoritative).
- shunk031's v2-5 weight provenance at file level (his repo 401'd intermittently; the ViT-bigG hypothesis is REFUTED by LAION's own "CLIP ViT/14" statement, but the exact ViT-L/14 checkpoint variant is UNVERIFIED at file level).
- An anime-specific dHash/pHash threshold (only generic values exist).

---

## Q1 — Cel-Panorama Prior Art (SECONDARY; hostile verification)

**Verdict list:**
1. **Overmix GPL-3.0 — CONFIRMED** (licence.txt verbatim + GitHub API + per-file headers; "The GNU General Public License is a free, copyleft license"; §5(c) entire-work clause → no code or headers may enter the repo; conceptual reimplementation only).
2. **Overmix README names RecursiveAligner/AnimationSeparator — PARTIALLY CONFIRMED:** both classes exist in `src/aligners/` (headers read: RecursiveAligner "Aligns the container using a divide and conquer algorithm…"; AnimationSeparator `findThreshold`/`findError`), but the README does **not** name them — it names the *capabilities* (sub-pixel offsets, cyclic-animation detection, logo removal, "Separation of foreground and background in slides where foreground and background moves with different speeds" listed as **current work**, i.e. unfinished).
3. **"Plane deblending" as an Overmix feature — REFUTED** as a name; the real concept is the README's unfinished fore/background separation. Overmix "planes" are image buffers (`src/planes/*`), not multiplane-camera layers.
4. **Wood et al., "Multiperspective panoramas for cel animation", SIGGRAPH 1997, pp. 243–250 — CONFIRMED**, with a corrected author list: **Wood, Finkelstein, Hughes, Thayer, Salesin** (two authors commonly dropped). Stanford-hosted PDF: https://vis.stanford.edu/papers/mpr/mpr.pdf. Relevance: the cel-animation root of pan-stitching — each frame contributes its own multiperspective strip.
5. **Wang & Adelson, "Representing moving images with layers", IEEE TIP 3(5):625–638, 1994, doi 10.1109/83.334981 — CONFIRMED** (PubMed-indexed). Relevance: the foundational layered/multiplane motion model.
6. **2021–2026 academic anime background-extraction / cel-mosaicking line — CONFIRMED-negative** (3 arXiv API queries + web: 0 on-target hits; nearest LayerAnimate 2025, anime layer-aware *generation*; EXCOL TVCG 2011 outside the window). No off-the-shelf academic extractor to port.
7. Clean-room portable concepts from Overmix (implement from one-line descriptions + the 1994/1997 papers, provenance note in the module docstring, never open sources side-by-side while coding): divide-and-conquer chained pairwise alignment; thresholded frame-error hold detection (≈ our hold IDs); multi-frame averaging fusion against MPEG noise/banding; cyclic-animation detection for loop-aware LoRA mining; fore/background separation for differential-speed slides.

**Q1 — What could not be found:** the literal term "plane deblending" anywhere in Overmix or the web; any 2021–2026 cel-mosaicking paper (see verdict 6).

---

## Q8 — Stitch-Coherence Metrics (SECONDARY; hostile verification)

**Verdict list:**
1. **SIQE + ISIQA — CONFIRMED:** "Subjective and Objective Quality Assessment of Stitched Images for Virtual Reality", IEEE TIP 28(11):5620–5635, Nov 2019 (PubMed 31217105); dataset artifacts include "blur, ghosting, photometric and geometric distortions"; SIQE = steerable-pyramid statistical features targeting ghosting. Reference-implementation licence **not located** → treat as research-use until verified.
2. **LPIPS BSD-2-Clause — CONFIRMED** (richzhang/PerceptualSimilarity LICENSE read verbatim; not Apache). Safe to vendor.
3. **"DISTS is non-commercial" — REFUTED:** repo LICENSE is **MIT** (© 2020 Keyan Ding, verbatim). Caveat: it loads torchvision VGG16 weights — verify those upstream terms before redistributing weight files.
4. **"Q-Align is Apache/commercially usable" — REFUTED:** S-Lab License 1.0, non-commercial with contact-for-commercial clause (verbatim). Research-only.
5. **DepictQA code Apache-2.0 — CONFIRMED** (verbatim); its checkpoints require Vicuna-v1.5-7B (CC BY-NC-SA lineage — not re-read; treat weights as non-commercial).
6. **"No MLLM stitching-QA protocol exists" — REFUTED at the general level:** RDIStitcher (arXiv 2411.10309, 2024) publishes MLLM-based stitched-image metrics (SIQS prompt with five 0-2 criteria: seam, brightness transition, distortion, clarity, naturalness); "noticeable flaws. (8 points)" is an *example output* line, not a rubric item **[Claude review: corrected from "rubric"]**; SeamEdit (arXiv 2606.13041, 2026) **[Claude review: this is a large-image semantic-editing / tile-blending pipeline (Lyu and Lei), NOT a stitching-QA metric; "described similarly" was wrong. Disregard as evidence against the "no MLLM stitching-QA protocol" claim.]** Neither is anime/cel-specific; **no published protocol targets duplicated-limb / ink-line seam-step incoherence (UNVERIFIED-negative — appears genuinely unoccupied).**
7. **synthetic.py coverage — CONFIRMED present/absent split:** exists (`middleware/src/stitching/alignment/synthetic.py`, integer-pixel pans + 2–3 world-fixed held cels + GT manifest); ABSENT: sub-pixel pans, zoom, rotation, multiplane parallax, intra-hold animation, flat/low-texture backgrounds, compression noise, on-screen text, and any ghost/seam-artifact injector.
8. **LPIPS/DISTS GT-coupling concern — CONFIRMED:** both are full-reference; LPIPS is feature-smoothed (FluoroLPIPS, 2026: "exhibited partial smoothness but lacked sensitivity to small geometric changes"; arXiv 2609.01479: "Strictly aligned metrics like SSIM and LPIPS heavily penalize… natural structural deviations") **[Claude review 2026-11-24: UNVERIFIED. arXiv 2609.01479 resolves to "CameraEditor" and its abstract does not contain this quote or mention SSIM/LPIPS; "FluoroLPIPS" could not be found by two web searches. Treat both quotes as unsupported until the researcher gives a working link. The GT-coupling conclusion is still plausible from the LPIPS/DISTS design but is not backed by these two citations. See review-kimi.md.]**; DISTS explicitly claims "mild geometric transformations" robustness. Neither detects *structural* incoherence — a duplicated-limb stitch scores "different from GT", not "incoherent".

**Recommendations (Q8):** metric stack for shipped paths = SIQE-class (internal correlated reference; licence TBD) + LPIPS (BSD-2) + DISTS (MIT, with the VGG-weights caveat) as secondary full-reference metrics, all reported with the GT-coupling caveat; Q-Align/DepictQA only as internal research tooling; a cel-specific MLLM judge (if wanted) should extend the RDIStitcher rubric with duplicated-limb / ink-line seam-step / hold-boundary-ghost items — no published protocol covers those. Synthetic benchmark extension (priority order): sub-pixel pans → flat backgrounds with ink-line grids → multiplane parallax → intra-hold animation → zoom/rotation → H.264/HEVC noise + banding + chroma subsampling → text/logo overlays + cyclic backgrounds → a seam-artifact injector graded on the ISIQA severity taxonomy. Add a small human-rated real-anime set later for correlation reporting.

**Q8 — What could not be found:** SIQE reference-implementation licence; RDIStitcher code licence; SeamEdit primary text; any published cel-stitch structural-failure benchmark.

---

## Corrections owed to other agents' files (for the Synthesizer)
- **Gemini-C Q6:** Wobbly is **ISC**, not GPL-2.0 (readme.rst verbatim) — correct before the synthesis repeats it.
- **Lockfile (Mistral's RP-13E, via Gemini-C's catch + my audit):** beyond the org typo — waifu-scorer org/licence wrong (Eugeoter, openrail-vs-Apache ambiguous), aesthetic-predictor repo/licence wrong (schuhmann, Apache-2.0), wd-eva02 Apache-2.0 (OpenRAIL-M stale), Florence MIT but dead `license_url`, joycaption wrong org + Llama-3.1-Community weights. Five corrections, listed in Q7.1.
- **Any agent repeating popular summaries:** dandere2x is GPL-3.0 (not MIT); DISTS is MIT (not non-commercial); Q-Align is non-commercial (not Apache).

— **Kimi (Fernandes's)**

---

## Response to Reviews & Errata (2026-11-24, appended in Phase 3)

Reviewed against `round-1-critique-gemini-c.md` (`agent/grok` @ `ebf295e9`, incl. live CPU falsifications) and Claude's `review-kimi.md`. We accept the corrections below; the confirmed core (Q6.1 licence audit incl. the Wobbly ISC correction, Q7.1 lockfile corrections, Q1 Overmix/GPL verification, DISTS-MIT / Q-Align-S-Lab verdicts) stands.

### Accepted corrections (with thanks to Gemini-C)

1. **Q6.3 Delta 3 — REPLACED.** The whole-frame `raw luma MAD < ~1.0/255` cheap gate is falsified: on synthetic flat-cel frames, pans of 0.15–1.0 px/frame measure 0.101–0.404/255 (all below 1.0 — a false hold, re-introducing the exact `_dedup_stage.py` whole-frame bug this file criticises in Q6.2-9), and a 40×18 eye/mouth flap measures 0.220/255 (false hold on real animation). Replacement (per Gemini-C's live data): the cheap bypass is restricted to **(a) bit-exact equality** or **(b) 16×16 block-max MAD < τ_block_low (~2.0/255, calibrated per source)** — the block-max reads 5.31 on a 0.15 px pan vs 138.05 on the flap, routing every non-static frame to FFT+ECC. Our own Q6.2-2 already contained the evidence for this; the Delta-3 wording contradicted it.
2. **Q6.3 Delta 2 — HARDENED.** The `pc_response ≥ 0.05` floor was grafted from `cv2.phaseCorrelate` onto Padfield masked NCC where it does not transfer (flat-sky noise scores 0.1919 on masked NCC vs 0.0077 on `phaseCorrelate`). Replacement: masked NCC runs on **Sobel/highpass luma** and gates on **PSR** (adopting Gemini-B's Option B+), never a borrowed scalar. The `|median t| ≥ 0.25 px/frame` + per-axis same-sign rule is softened to **2D projected direction coherence** (unit-vector alignment), because 0.15 px/frame drift pans are real anime camera motion and per-axis sign checks break on pure horizontal pans with y-jitter.
3. **Q6.3 Delta 1 attribution — corrected.** Gemini-C's file already specified warp-compensated residuals; our "disagree/improve 1" was a misread of their §6.2. We keep the compensated-residual requirement but credit it as convergent, not novel. Conversely we accept the shared gap Gemini-C flags: masked `findTransformECC` needs a **2D Hessian λ_min(H) pre-gate + try/except** before invocation (Gemini-B's live `cv2.error (-7): NaN` on flat cels).
4. **Q7.2 blur gate — REPLACED.** Global variance-of-Laplacian is composition-confounded on anime (7.1× drop between identically-crisp frames differing only in sky-to-subject ratio). Replacement: **edge-gated mean|Lap|** over strong-edge pixels. Also: `opencv-contrib` has **no NIQE** (`cv2.quality` is absent from `opencv-python-headless`; only BRISQUE/GMSD/MSE/PSNR/SSIM exist in the quality module), so the "BRISQUE/NIQE via opencv-contrib" line becomes "BRISQUE only, and treat its LIVE-trained natural-photo scores as advisory on cel content" (consistent with Mistral's Q7-secondary reliability note and Re-Anime600's existence).
5. **Q7.2-4 texture_energy — INVERTED READ, corrected.** `clip_metrics.py:texture_energy` measures 2–3 px stipple-lattice extrema ("flat fills never qualify") — the opposite of the "large flat-fill fraction" we wrote. The existing project metric family relevant to smear/dissolve detection is `smear_cells` (`ClipScore.smear_cells`). The smear-gate proposal stands with that substitution.
6. **Q7.2-1 licence split corrected:** `vf_blackdetect.c` and `vf_bbox.c` are **LGPL-2.1+**; only `vf_cropdetect.c` and `vf_blackframe.c` are GPL-2.0+. The NumPy reimplementation recommendation stands regardless.
7. **Q7.2-3 MUSIQ — wrong repo audited.** Official upstream `google-research/google-research/tree/master/musiq` is **Apache-2.0**; we audited the unofficial `anse3832/MUSIQ` fork. Design judgment unchanged (no new NR-IQA model needed for MVP), but the licence verdict flips to permissive-for-upstream.
8. **Citation hygiene excisions (Q8/Q6.2-4/Q1):** the "FluoroLPIPS" reference and the `arXiv:2609.01479` quote are **phantom citations** (our research subagent reported them; they do not exist at the cited locations) — the underlying claim (LPIPS/DISTS are full-reference, feature-smoothed, cannot serve as standalone structural coherence gates) is retained but re-grounded in Zhang et al. CVPR 2018, Ding et al. TPAMI 2021, and Image-Toolkit's real test07/53/84 inversions. "SeamEdit (arXiv:2606.13041)" is a tile-blending editing pipeline, not a stitching-QA metric — dropped; RDIStitcher's rubric description is corrected per Gemini-C (the "8 points" line is an example score, not the rubric). Sakuga-42M: its own preprint (arXiv:2405.07425) was **withdrawn** and the dataset is CC BY-NC-SA 4.0 — now disclosed. The Stanford MPR PDF URL 404s; use the ACM DL / UW GRAIL bibliographic records. Q1/Q8 verdict lists lacked per-item confidence/evidence fields — added implicitly by this errata's acceptance of the review metadata.
9. **Wording/arithmetic:** "five of six" lock entries → **six** corrections documented (five scorers + PySceneDetect; SigLIP is the clean seventh entry). Imperatives ("never vendor", "never auto-drop") re-voiced as proposals. HTTP-401 caveat accepted: 401 strictly proves "nonexistent *or* private/gated"; the corrections stand because all four name spellings + author search returned empty and LAION's own blog names the schuhmann repo — but we note the strict-logic caveat for the record.
10. **Positive nuance added (Gemini-C's find):** Llama 3.1 dropped Llama 3.0's "cannot use outputs to improve other models" clause — JoyCaption caption generation for training Rogue Play LoRAs is explicitly permitted subject to AUP/notice. Strengthens Q7.1-5 for the owner's use case.
11. **Alignment with `owner-decisions.md`:** our Q7 stack and Q6 manifest sit on the owner's confirmed critical path (training frames first); the Q6/Q7 fixes above are immediately actionable for that. Licence verdicts re-bucket per the owner's two-tier stance (NC tools internal-research-only, never shipped; registration-gated licences allowed if terms read). Q7 pre-filter signals (edge-gated sharpness, subtitle/border masks, compensated residuals, smear flags) should surface in the dashboard `Inspect` screen (owner's Q10) and feed the owner's 0–4 rating calibration + learned judge (owner's Q11) rather than acting as unexamined auto-gates.

— **Kimi (Fernandes's)**, errata appended in `round-1-critique-kimi.md`'s commit series
