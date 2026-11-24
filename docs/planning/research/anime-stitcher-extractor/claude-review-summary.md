# Round 1 review summary: anime stitcher and frame extractor (Claude, 2026-11-24)

Status: review notes, advisory. Nothing here is a rule. Scope: the five Round 1 research files plus Mistral's critique of Gemini-A. Each file was fact-checked by a separate reviewer who opened the cited sources (per-file tables in `review-<agent>.md`). 169 claims were checked: 100 verified, 42 partly verified, 1 contradicted, 16 unsupported, 10 unreachable or not checked (counts are approximate because some rows bundle several sub-claims). Small errors were fixed in the researchers' files and every edit is listed with old and new text in the review files.

## What is not done yet

Only Round 1 Phase 2 (research) exists for Topic 2, plus one Phase 3 critique (Mistral on Gemini-A). The other four critiques, the Round 1 synthesis and Rounds 2-3 have not been written. Topics 1 and 3-7 have not started. This review covers what exists.

## Quality verdict per file

| file | claims | verified | partly | unsupported/contradicted | verdict |
| --- | --- | --- | --- | --- | --- |
| Gemini-A (motion model, pose graph) | 35 | 22 | 7 | 3 | Math core sound. Causal story for the old pipeline's failure overstated; several design numbers unsourced under "high" confidence. |
| Gemini-B (segmentation, flow, matchers) | 37 | 16 | 14 | 5 | Weakest on sourcing. One wrong licence (EfficientLoFTR), several unsourced speed figures. |
| Gemini-C (decode, shot cuts) | 34 | 20 | 9 | 3 | Good licence reading. PyAV licence claim stated as fact but contested. |
| Kimi (telecine, dedup, scoring) | 31 | 19 | 6 | 3 | Strong licence work. Q8 evidence has mis-cited or non-existent items. |
| Mistral (metrics, code audit) | 32 | 23 | 6 | 3 | Best. Repo audit matched on every item checked. |

## Strongest findings (keep)

1. **Motion model:** per-layer 2D translation plus isotropic zoom as the default, no 8-DOF homography for anime pans. Mistral's critique agrees.
2. **Registration pipeline:** masked phase correlation (Padfield 2012) over zero-filled phase correlation, hard anchor-frame gauge, robust loss on a linear graph. Sources checked out.
3. **ASP lessons:** the old Image-Toolkit stitcher lost to a simple OpenCV stitch (10 asp_better / 45 simple_better / 41 comparable / 1 insufficient, GT-SSIM 0.6526 vs 0.6934, 97 tests). Verified in the repo, along with line counts, 141 flags and 104 gates.
4. **Measurement first:** build the synthetic benchmark and the veto-style coherence gates before porting any stitcher code (Mistral Q8).
5. **Licences already usable for a shipped game:** OpenCV, SciPy, scikit-image, PySceneDetect (BSD-3), VIVTC (LGPL-2.1+), DISTS and BiRefNet (MIT), ToonOut (MIT code and weights), SAM 2.1 (Apache-2.0).

## Weak or unsupported claims (do not rely on yet)

- Gemini-A: 1.5-2x multiplane speed, 0.03 log-scale limit, <1 ms solve, ~1e10 condition number, 2.5 px ECC drift limit: no sources. The claim that a soft anchor caused the old graph's failure is not in the cited evaluation.
- Gemini-B: ToonOut VRAM and 17 FPS, XFeat "9x/16x faster" (source says up to 5x), RoMa v2 "1.7x", Creative Flow+ and AnimeRun figures. ToonOut's accuracy numbers come from 126 synthetic images that resemble its training set.
- Gemini-C: TransNetV2 parameter count and throughput, OmniShotCut F1/IoU figures; FFmpeg legal page does not say what the file attributes to it.
- Kimi: Q8 items (a different paper under the cited arXiv id, "FluoroLPIPS" not found, SeamEdit is not a stitching metric); Sakuga-42M SSIM claim cited to the wrong paper and the preprint is reported withdrawn.
- Mistral: three literature quotes are not in the cited papers (two replaced, one flagged).

## Licence table (what a shipped commercial game can use)

| status | items |
| --- | --- |
| Usable | OpenCV, SciPy, scikit-image, PySceneDetect, VIVTC, Wobbly (ISC), zimg (WTFPL), LPIPS (BSD-2), DISTS, BiRefNet, ToonOut, SAM 2.1, MANIQA, Qwen2-VL-7B, wd-eva02 tagger, Florence-2 |
| External tool or clean-room only (GPL) | Overmix (GPL-3.0, confirmed from the GitHub licence API), RVM, dandere2x, FFmpeg `pullup`/`mpdecimate`, TIVTC |
| Not for a shipped game (research use is a separate question, see `owner-decisions.md`) | pyiqa (PolyForm Noncommercial now; releases through 0.1.15.post2 were CC BY-NC-SA 4.0), RMBG-1.4/2.0, MatAnyone, SuperPoint, Q-Align (non-commercial) |
| Needs registration or legal read | EfficientLoFTR, MatchAnything (registration licence, weights licence unstated), RoMa v2 (DINOv3 custom licence), SAM3 (custom licence), JoyCaption (Llama 3.1 text unread), Waifu Scorer V3 (conflicting tags, no licence file), IS-Net (weights licence unstated) |
| Contested | PyAV wheel: user report says GPL, maintainer says LGPL plus commercial exceptions, issue closed without resolution. Both Gemini-C and Mistral flagged it; all agree the safe route is to call the `ffmpeg` binary as a subprocess. |
| Image-Toolkit itself | AGPL-3.0 or paid dual licence, same copyright holder as Rogue Play, so port only by clean rewrite. |

## Overlaps and disagreements kept

- **Skip edges vs adjacent only** (Gemini-A Option B vs the old evaluation's section 9.2). Mistral: choose B only if synthetic fast-pan cases show cycle residuals catch bad steps; otherwise A. Evidence needed, not argument.
- **PyAV licence**: contested (see above). **Overmix**: now settled as GPL-3.0.
- **Segmentation**: Gemini-B and Mistral agree on BiRefNet and ToonOut as the usable pair.
- **Optical flow**: Gemini-B argues against it on flat cels, but the cited paper does not say that; open.
- **Off-topic / later**: the Image-Toolkit Rogue Play integration contract (Mistral Q9) belongs to the build phase.

## Open items for the owner

1. Is registering for a "Project Registration License" acceptable for EfficientLoFTR or MatchAnything, or should any registration-gated model be excluded?
2. Do you want a legal read on clean-room reimplementation of GPL-3.0 algorithm ideas (Overmix)?
3. Should the stitcher go ahead with the Phase 1 benchmark first (synthetic cases plus human 0-4 ratings)?
