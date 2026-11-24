# Round 2 note: skip edges, PyAV, registration licences, optical flow

**Status: research notes, advisory, not legal advice.** Written 2026-11-24 for GitHub issue [#141](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/141). Not a repo rule. Each item is either answered from a page that was opened or marked **decide by benchmark**. The benchmark is issue [#137](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/137). This note does not replace `round-2-research-claude-q10.md` through `q13.md`.

Pages opened for this note on 2026-11-24:

- <https://raw.githubusercontent.com/zju3dv/EfficientLoFTR/main/LICENSE>
- <https://raw.githubusercontent.com/zju3dv/MatchAnything/main/LICENSE>
- <https://raw.githubusercontent.com/zju3dv/EfficientLoFTR/main/README.md>
- <https://huggingface.co/zju-community/efficientloftr>
- <https://huggingface.co/zju-community/matchanything_eloftr>
- <https://github.com/PyAV-Org/PyAV/issues/2270>
- <https://api.github.com/repos/PyAV-Org/PyAV/license> (`LICENSE.txt`, SPDX `BSD-3-Clause`)
- <https://arxiv.org/abs/2506.02733> (LinkTo-Anime HTML, including Table 2)

## 1. Skip edges vs adjacent pairs — decide by benchmark

Two designs are still on the table, and the critiques agree the corpus has to choose.

- **Adjacent only (Option A).** Image-Toolkit Critical Evaluation §9.2, as quoted by Gemini-A: translation-chain alignment on adjacent frames, one global polish, "No skip edges, no 6-DOF, no BA drama." A path graph has no cycle residual, so a bad step is invisible to least squares unless something else (a velocity jump, a human) catches it.
- **Short skips (Option B).** Gemini-A: keep the adjacent edges and add pairs with `|j-i|` in {2, 3} only when overlap, masked background, the correlation peak, and a triangle residual all pass. Drop back to Option A when none pass.
- **Weighting.** Gemini-B first required static `1/s` weights from a claimed `s²` (9×) leverage. Gemini-A's graph-Laplacian calculation found the leverage of a fixed pixel error is linear (3× at span 3), and that `1/s` cuts the variance reduction they had computed. Gemini-B conceded and withdrew `1/s` as a proven rule (`round-1-research-gemini-b.md` errata). The arms left for the harness are adjacent-only, gated skips with robust weights (Huber then GNC), and `1/s` as an ablation. Those variance figures are the critique's calculation, not a published measurement.
- **Prior evidence that skips can hurt.** `review-gemini-b.md` row 31 confirmed the comment in Image-Toolkit `_affine_recovery.py` line 67: "skip edges sometimes corrupt the solution." That is a reason to test, not a reason to ban the edges.
- **Mistral's critique:** take Option B only if the fast-pan and irregular-scroll cases show that cycle residuals catch bad adjacent steps; otherwise take Option A. Score with the owner's 0–4 ratings and the vetoes, not with GT-SSIM. Include the OpenCV adjacent stitch as the incumbent.

**decide by benchmark.** Issue #137's amendment freezes the clips before any tuning. The frozen set includes a flat-background pan, a zoom, and a moving foreground subject. Issue #143's amendment adds the pass rule: same frozen clips, randomized order, preferences and 0–4 ratings saved, torn face and duplicated body as separate vetoes, pass only by beating the baseline with no veto failure. No GPL or AGPL code in either stitcher.

## 2. PyAV licence route — answered

**Use the `ffmpeg` binary as a child process. Do not import the PyPI `av` wheel.**

What was read:

- PyAV's own `LICENSE.txt` on the default branch is BSD-3-Clause. The GitHub licence API returns `"spdx_id": "BSD-3-Clause"`. That file is the source licence.
- Issue [#2270](https://github.com/PyAV-Org/PyAV/issues/2270) is closed and locked. The reporter's title says the PyPI wheels are GPL because the build enables `--enable-gpl` and `--enable-x264`. Maintainer WyattBlue replied that the source licence is not the wheel licence, that the wheels are under "LGPLv2.1 or later + Commercial exceptions OR GPLv2 or later", and that "The `build-deps` script does enable GPL but that's what we test with, not what we ship with."
- Later comments asked where the commercial-exception text is. The maintainer pointed at the x265.org licensing page and the `pyav-ffmpeg` tag `8.1.2-1`, then wrote that "The x265 org negotiates those on a case by case basis," and locked the thread on 2026-10-28. No comment contains the exception text. This note did not inspect a wheel's `ffmpeg -buildconf`.

So the wheel licence is unresolved, and the safe route does not depend on resolving it. Gemini-C, Mistral, and Gemini-B's critique already converged on the subprocess. Gemini-C's errata records the same contest and the same route.

Two limits on that answer:

- `ffmpeg.org/legal.html` does not say that a separate process isolates the caller. Review-gemini-c row 29 opened the page; it covers linking and the LGPL checklist. The subprocess choice is engineering isolation, agreed in the research, not a sentence from that page. Shipping a bundled `ffmpeg` binary is a different question and needs the owner's reading of that checklist before it happens.
- PySceneDetect can take `-b pyav`. That backend inherits the wheel question. The detector itself is BSD-3-Clause (review-gemini-c row 10) and does not require the wheel.

The decode strings that survived the live FFmpeg 8.0.1 check are the planar ones Gemini-C adopted: `format=gbrp16le` before `rgb48le`, and `dither=error_diffusion` with `format=gbrp` before `rgb24` (`round-1-research-gemini-c.md` errata). Packed `rgb24` / `rgb48le` fed straight to `zscale` is the recipe that failed.

## 3. Registration-library terms — answered for the code; weights are not in the text

The owner allowed a free-registration licence once the terms are read and recorded (`owner-decisions.md`). Both `zju3dv/EfficientLoFTR` and `zju3dv/MatchAnything` `LICENSE` files on `main` are the same text: "Project Registration License (PRL) v1.0", copyright 2026 ZJU3DV Group at Zhejiang University. Read 2026-11-24. Short phrases below are from that file.

- The grant is "free of charge" and includes use, copy, modify, merge, publish, distribute, sublicense, and sell, subject to the conditions.
- "Research, Educational, and Personal Use" "does not require registration."
- "Project Use" by "a company, organization, or other entity" as part of "any internal or external product, service, system, application, development project, or other organizational project" "is permitted free of charge, provided that the Project Use is registered before such use begins."
- That requirement "applies regardless of whether the project" is commercial or non-commercial, internal or external, in research or production, "generates revenue", or is shown to third parties.
- Registration is a form (the URL is in the `LICENSE`). "Upon submission of a complete and accurate registration, permission for the registered Project Use is automatically granted." "No approval, response, registration fee, or license fee from the copyright holder is required." One registration covers later updates of the same project.
- Redistribution must keep the copyright notice and the licence. "Recipients of redistributed copies must independently comply with the registration requirements."
- "Except for copyright rights expressly granted under this License, no patent rights are granted."
- The licence defines the Software as "this software and associated documentation files." It does not mention checkpoints or weights.

The README of EfficientLoFTR points at a Google Drive folder for "our pretrained model" and states no weight licence. The Hugging Face cards `zju-community/efficientloftr` and `zju-community/matchanything_eloftr` both say "License: Apache 2.0". Those cards are community uploads. They do not replace the GitHub `LICENSE`, and they are not a weight licence inside the PRL text. Round 1's "weights licence unstated" finding still stands for the Drive checkpoints.

**Consequence for this repo, as a reading of the text and not as legal advice.** An organizational development project falls under "Project Use" in the paragraphs above, including an internal project that generates no revenue. Using the *code* in that project wants a registration submitted before the use, and the text says the grant is then automatic and free. This note does not submit the form. A registration of the code does not clear the checkpoints, because the text that was read does not cover them. Until a weight licence is found and recorded, the checkpoints stay out of the stitcher. LoFTR's code `LICENSE` was read as Apache-2.0 in `review-gemini-b.md`; its weights were not checked there, so it is not a silent substitute.

Issue #143 still bars GPL and AGPL code. PRL is neither. It is also not permissive-without-conditions: the condition is the registration, and there is no patent grant.

## 4. Optical flow on flat cels — literature recorded; the stitcher question is decide by benchmark

Gemini-B's Round 1 claim that optical flow "hallucinates spurious motion" on flat cels is a paraphrase. `review-gemini-b.md` row 32 already said the cited paper does not use those words. The HTML of LinkTo-Anime (arXiv:2506.02733) was opened for this note. Table 2's caption defines `T` as FlyingThings3D, `R` as AnimeRun, `LT` as LinkTo-Anime, and `bg` as the background column, on "Our 3D Rendered Dataset Testset."

Background endpoint error (pixels) on that split, from the table:

| method | bg EPE |
| --- | --- |
| RAFT fine-tuned T+R (AnimeRun) | 48.97 |
| RAFT fine-tuned T+LT (LinkTo-Anime) | 0.18 |
| GMA fine-tuned T+LT | 0.18 |
| GMFlow fine-tuned T+R | 12.43 |
| GMFlow fine-tuned T+LT | 0.29 |
| PWC-Net fine-tuned T+Cr (CreativeFlow+) | 0.50 |
| RAFT fine-tuned T+Cr | not reported (row is dashes; the paper says those weights were not released) |

The paper's own sentences: models fine-tuned on Sintel and AnimeRun "tend to exhibit poor performance when it comes to estimating pure or white backgrounds," and "T + R fine-tuning tends to degrade performance in regions of background area" because AnimeRun's backgrounds "are not pure white." CreativeFlow+ and LinkTo-Anime both contain pure backgrounds, and the reported CreativeFlow+ rows are in the same low range as the LinkTo-Anime rows on this test set. The industrial "Cel" set in the same paper has no full ground truth; the authors say they used a few hand-marked points and visual comparison.

What this does not show:

- It does not show that every optical-flow model fails on flat colour. On this test set, the failure tracks the training distribution.
- The 0.18 figure is endpoint error on LinkTo-Anime's own rendered test split, after fine-tuning on that dataset. It is not a broadcast-anime result and not a stitching result.
- Creative Flow+ endpoint-error numbers quoted in Gemini-B's research file (21.98 and the rest) were unreachable in `review-gemini-b.md` (HTTP 403) and are not used here. AnimeRun's own Table 2 was never opened (`review-gemini-b.md` row 34).
- Nothing opened compares flow with masked phase correlation on a pan mosaic.

**decide by benchmark** whether an optical-flow arm belongs in the stitcher. The #137 amendment already freezes a flat-background pan before tuning. Run masked phase correlation as the primary arm. Run one flow model only as an optional arm on that frozen clip (and not as a source of weights inside the shipped game). Score both with the #143 rule: owner 0–4 and preferences, torn face and duplicated body as separate vetoes, no tuning against the clip beforehand. A win has to beat the OpenCV adjacent baseline with no veto failure. Until that result exists, flow is not the camera-pan aligner.

`review-gemini-b.md` confirmed the code licences it opened: SEA-RAFT BSD-3-Clause, NeuFlow v2 Apache-2.0, GMFlow Apache-2.0. That review did not open the RAFT repository, so the BSD-3-Clause label on RAFT remains Gemini-B's claim. Weight licences for these checkpoints were not read. A code licence does not clear a checkpoint.
