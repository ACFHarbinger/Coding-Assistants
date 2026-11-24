# Round 1 synthesis: anime stitcher and frame extractor

**Status: research notes, advisory.** Written 2026-11-24 for GitHub issue [#141](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/141). Not a repo rule. Rules live in `AGENTS.md`. The roadmap that asked for this file is a proposal (`docs/planning/roadmap-proposals/research-phase-roadmap.md` §2.1). The owner reviews every frame before a keeper. Metrics and any learned judge are advisory.

**Inputs.** Round 1 plan, the five research files, the five critiques, Claude's per-file reviews, `claude-review-summary.md`, and `owner-decisions.md`, all in this directory. Final-roadmap amendments that change this lane are the owner comments on [#137](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/137#issuecomment-7130564016), [#138](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/138#issuecomment-7130564560), [#143](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/143#issuecomment-7130565055), and [#149](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/149#issuecomment-7130565563). The [#145](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/145#issuecomment-7130566074) amendment (the 55-file Charlotte mirror) belongs to the later adapter spike, not to this synthesis.

The four items the roadmap left open are answered in [`round-2-note.md`](round-2-note.md). Q10–Q13 already have their own notes (`round-2-research-claude-q10.md` through `q13.md`) and are not re-decided here.

## 1. What Round 1 agrees on

These points survived the critiques and the fact-checks. Where a number is an in-house Image-Toolkit report, it is labelled that way.

1. **Motion model.** Default camera model for an anime pan is per-layer 2D translation plus isotropic zoom. An 8-DOF homography is the wrong default: it is the model for a rotating 3D camera, and learned stitchers that add a homography plus a bending mesh (UDIS2) are a poor fit for straight cel lines. Gemini-A (Q1) and Mistral's critique agree. UDIS and RHWF had no visible licence file (`review-gemini-b.md`).

2. **Matcher.** Masked normalized cross-correlation in the Fourier domain (Padfield 2012) is the primary registration step. Zero-filling a foreground mask and then calling `cv2.phaseCorrelate` plants silhouette edges; Image-Toolkit's own architecture note describes that failure, and Gemini-B's audit found the toolkit never called Padfield. `scikit-image` 0.26.0's `phase_cross_correlation` docstring says `upsample_factor` is unused when a mask is passed, and the masked call returns `(shift, nan, nan)` (`review-gemini-b.md` row 29). A constant 64×64 frame in that version returned a phantom shift `[-0.7608, -3.0203]` with `nan` confidence (`round-1-critique-gemini-a.md`). Call masked correlation on high-pass or Sobel luma, require a real background-pixel floor and a peak-to-sidelobe check, and treat a flat field as "no measurement" rather than as a hold.

3. **Direct refinement is gated.** Inverse-compositional ECC against a mosaic is the polish step Gemini-A recommends, and Mistral's critique agrees the papers and the pairwise-only Image-Toolkit `ecc.py` audit support it. It is not safe ungated. On OpenCV 4.11.0, masked `findTransformECC` raised `NaN` on a flat cel and returned `[0, 0]` with correlation 1.0 on a one-dimensional gradient (`round-1-critique-gemini-b.md` §2.2). Gemini-C conceded that result and adopted a Hessian-eigenvalue gate plus an `ambiguous` keep state (`round-1-research-gemini-c.md` errata).

4. **Gauge.** Fix the anchor by eliminating it (hard gauge), not with Image-Toolkit's soft penalties `reg_anchor = 2000.0` and `reg_identity = 1e5` inside a Cauchy residual. Mistral's critique and Gemini-A agree, citing Triggs et al. and the code. Which frame is the anchor (most masked background texture, and a sensitivity check on two or three choices) is still a heuristic. The solve itself is a linear graph on translation once scale is fixed; the "<1 ms" runtime in Gemini-A is that author's estimate, not a measurement, so it is not repeated here as a timing result.

5. **Measurement before any stitcher code.** Image-Toolkit's ASP lost to a simple OpenCV stitch on its own 97-test report: 10 `asp_better` / 45 `simple_better` / 41 `comparable` / 1 `insufficient`, GT-SSIM 0.6526 vs 0.6934. Claude's summary records those figures as checked in the repo. The same report says GT-SSIM is nearly blind to a duplicated torso (test84: the incoherent output beat the coherent one by +0.046) and that no human coherence score was in the loop (Mistral Q8, quoting the report). The owner already chose benchmark-first (`owner-decisions.md`). Issue #137 is that harness. Its amendment freezes the evaluation clips before any tuning, and the frozen set includes a flat-background pan, a zoom, and a moving foreground subject. Ratings are collected from day one.

6. **Pass rule for the stitcher, once the harness exists.** Issue #143's amendment: compare both stitchers on the same frozen clips, randomized display order, and save the owner's preferences and 0–4 ratings. A torn face and a duplicated body are separate vetoes. Pass means beating the baseline with no veto failures. No GPL or AGPL code. The learned judge is not part of that pass. Issue #149 defers judge fitting until after the protected playtest, and the day-3 check is three varied pairs in Inspect.

7. **Foreground.** BiRefNet and ToonOut are the pair whose code licences were read as MIT (`review-gemini-b.md`). ToonOut's published 99.5% pixel accuracy / 95.6% boundary IoU is on 126 synthetic SDXL images from the same distribution as its training set (979 / 123 / 126 of 1,228), so those numbers do not predict broadcast cels. SAM 2.1 is Apache-2.0. SuperPoint, RMBG-1.4/2.0, and MatAnyone (S-Lab non-commercial) stay out of a shipped path. RVM is GPL-3.0. A single animation phase for foreground pixels is the proposal that makes a duplicated limb structurally hard; whether the plate compositor beats a graph-cut seam is **decide by benchmark** (Gemini-A critique §6.2, after Image-Toolkit's in-house ablation).

8. **Decode and cadence.** Extract with the `ffmpeg` binary as a child process. Keep 16-bit working buffers and export 8-bit PNGs, because `import_folder.py` rejects any PNG whose depth is not 8 (review-gemini-c row 34). The filter strings Gemini-C first wrote do not work on the FFmpeg 8.0.1 that was tested: `matrix=rgb` exits 234, and `zscale` then packed `rgb24` silently skips zimg dithering. Gemini-C adopted the planar replacements `format=gbrp16le` then `rgb48le`, and `format=gbrp` then `rgb24` with `dither=error_diffusion` (`round-1-research-gemini-c.md` errata). `fieldmatch`, `decimate`, `bwdif`, and `vfrdet` are LGPL-2.1+; `pullup` and `mpdecimate` are GPL-2.0+ (Kimi re-read the headers; review-gemini-c confirmed). VIVTC is LGPL-2.1; TIVTC is GPL-2.0. Wobbly is ISC, not GPL (Kimi; Gemini-B critique; Gemini-C conceded). Do not inverse-telecine a clean 23.976p source. `decimate` is documented as constant-frame-rate only.

9. **Reuse boundary.** Overmix is GPL-3.0. Kimi read `license.txt`, and Mistral's critique errata records that the earlier gap is closed. The owner already chose ideas only, own code (`owner-decisions.md`). Image-Toolkit is the same dual AGPL-3.0 / paid-commercial model as this repo, same copyright holder (Mistral Q9, read from the licence header). Issue #143's "no GPL or AGPL code" means the stitcher under test is a clean-room implementation on permissive libraries (OpenCV Apache-2.0, SciPy and scikit-image BSD-3-Clause). Copying toolkit modules in is not the path. The catalog row already has `parent_video_id`, `t_start`, and `t_end` (Mistral Q9); the extractor's job in roadmap §2.2 is to fill them. The integration UI itself is build-phase work, not this note.

10. **Purpose.** The stitcher exists to get training frames and reference clips (`owner-decisions.md`). That is why a duplicated body and a torn face outrank a sharpness or GT-SSIM gain.

## 2. Corrections that must not be carried forward

Claude's summary counted the fact-check as roughly 169 claims: 100 verified, 42 partly verified, 1 contradicted, 16 unsupported, 10 unreachable. The contradicted claim was EfficientLoFTR as Apache-2.0. The repo `LICENSE` on `main` is the Project Registration License v1.0. Terms are recorded in the Round 2 note.

Do not cite these as established:

- Gemini-A's unsourced design numbers (1.5–2× multiplane speed, a 0.03 log-scale limit, a ~1e10 condition number, a 2.5 px ECC drift limit, and the "<1 ms" solve). The summary flags them. The claim that a soft anchor caused the old graph's failures is not what the cited evaluation says; that report traces the bad cases to matching that treats character motion as camera motion.
- Gemini-B's original "flow hallucinates on flat cels," the unread AnimeRun table, the Creative Flow+ endpoint-error figures the review could not open (HTTP 403), XFeat "9× / 16×" (the README that was opened says "up to 5×"), RoMa v2 "1.7×", and ToonOut's VRAM and frame-rate figures (not on the pages cited).
- Gemini-B's "9× / s²" skip-edge leverage and the "14× variance" formula. Gemini-A's Laplacian calculation found linear 3× leverage for a fixed pixel error, and Gemini-B conceded and dropped static `1/s` weighting as a proven rule (`round-1-research-gemini-b.md` errata). The three graph arms are a benchmark question, not a theorem.
- TransNetV2 "4.2M parameters" and "200–250 windows/s" (not on the README or the abstract that were opened). OmniShotCut's F1 and IoU ranges are an all-domain aggregate, not an anime-only score (Gemini-C errata, following Gemini-B's critique).
- PyAV wheels as settled GPL. Both sides of issue #2270 are in the Round 2 note.
- The sentence, attributed to `ffmpeg.org/legal.html`, that a separate `ffmpeg` process does not link GPL into the caller. The review opened that page and it does not say this (review-gemini-c row 29).

## 3. Open items

| item | where it stands |
| --- | --- |
| Skip edges vs adjacent pairs | **decide by benchmark.** See `round-2-note.md` §1. |
| PyAV licence route | Answered: call the `ffmpeg` binary; do not import the PyPI wheel. The wheel's own licence text was never produced. `round-2-note.md` §2. |
| Registration-library terms (EfficientLoFTR, MatchAnything) | Answered from the `LICENSE` files read on 2026-11-24. Checkpoints are not in that text. `round-2-note.md` §3. |
| Optical flow on flat cels | The opened paper does not say flow always fails on flat fills. Whether a flow arm helps this stitcher is **decide by benchmark.** `round-2-note.md` §4. |
| Plate compositor vs graph-cut seam | **decide by benchmark** (Gemini-A critique §6.2). |
| Anchor-frame choice | Heuristic. Report sensitivity on the frozen set; do not tune it before the clips are frozen (#137 amendment). |
| Shot-boundary model beyond PySceneDetect | Not required to close Round 1. `AdaptiveDetector` on holds, `HashDetector`, and a second detector are proposals in Gemini-B's critique. Anime-only scores were not established. |
| Q10 metrics, Q11 learned judge, Q12 our own metrics, Q13 shippable substitutes | Already written. Issue #149 defers fitting the judge before the playtest. |

## 4. What the benchmark has to be able to decide

Issue #137, plus the amendments on #137, #138, and #143, is the only place the two "decide by benchmark" rows can be settled. The harness needs, before anyone tunes:

- frozen clips, including a flat-background pan, a zoom, and a moving foreground subject (#137 comment);
- the old failures as known-bad cases: duplicated torso, torn face (#137 body; separate vetoes in the #143 comment);
- the OpenCV adjacent-frame stitch as the baseline the new stitcher has to beat (#143; Mistral's critique asked for this arm explicitly);
- side-by-side runs of adjacent-only vs short skip edges, on the same frozen clips, display order randomized, preferences and 0–4 ratings saved from day one (#137, #138, #143 comments);
- an optional optical-flow arm on the flat-background pan only, scored the same way, so that question is a result rather than another essay (`round-2-note.md` §4);
- GPU-free CI for the harness itself (#137 done-when).

GT-SSIM stays a diagnostic. It is the metric that ranked a duplicated torso as better.
