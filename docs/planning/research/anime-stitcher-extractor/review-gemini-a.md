# Review: round-1-research-gemini-a.md (hostile fact-check)

- Reviewer: Claude (Fernandes's), 2026-11-24
- Target: `docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-a.md`
- Method: 35 claims checked against live pages (arXiv, GitHub raw files, scikit-image docs, OUP, Optica, search snippets) and the read-only Image-Toolkit files.
- Totals: VERIFIED 22, PARTLY 7, UNSUPPORTED 3, UNREACHABLE 3.

## Claim table

| # | Claim | Source checked | Verdict | Note |
|---|---|---|---|---|
| 1 | OpenCV is Apache-2.0 | raw `LICENSE` on 4.x | VERIFIED | Text is Apache 2.0. The "pre-4.5.0 was BSD-3" note was not re-checked. |
| 2 | SciPy is BSD-3-Clause | raw `LICENSE.txt` | VERIFIED | Three-clause BSD-style text. The file does not name it "BSD-3-Clause", and the fetch did not confirm that bundled components are all permissive. |
| 3 | scikit-image is BSD-3-Clause | raw `LICENSE.txt` | VERIFIED | Project-wide is BSD-3. The file also holds BSD-2 and MIT sections for some files; the table does not say so. |
| 4 | Overmix is GPL-3.0 | repo page | PARTLY | The repo page shows a "GPL-3.0 license" badge and a `license.txt` entry. The licence file itself was not shown, so "read from licence text" is not met. The GPLv3 text linked is the generic GNU one, not Overmix's file. |
| 5 | Overmix features (sub-pixel, 10-bit YUV, 16-bit with dithering, cyclic animation) | repo README | VERIFIED | The wording matches. |
| 6 | `SCANS` mode uses AffineBestOf2Nearest, AffineBasedEstimator, BundleAdjusterAffinePartial, AffineWarper, NoExposureCompensator | `stitcher.cpp` on 4.x | VERIFIED | Exact match. |
| 7 | 97-test benchmark: 45 simple_better / 10 asp_better / 41 comparable / 1 insufficient | ASP Critical Evaluation (local) | VERIFIED | Matches line 246 and the table at lines 62-67. |
| 8 | GT-SSIM 0.6934 vs 0.6526; seam_visibility 4.21 vs 25.77 (6.1x) | same | VERIFIED | Matches. |
| 9 | test77 BA ratio 26.976; 30,640-line pipeline | same | VERIFIED | Matches. |
| 10 | §9.2 quote "No skip edges, no 6-DOF, no BA drama" | same | VERIFIED | Present at line 219. |
| 11 | `bundle_adjust.py`: `reg_anchor=2000.0` and `reg_identity=1e5` as residual terms; 718 lines; 256 points per edge | local file | VERIFIED | Lines 247-258. The file also has a GNC Geman-McClure stage with `loss="linear"` around lines 425-441, so "inside a Cauchy-wrapped residual" is true only for some paths (`loss="cauchy"` at lines 476 and 495). |
| 12 | "Direct inspection reveals why ASP's pose graph blew up": soft gauge plus ungated skip edges | Critical Evaluation §§1, 4 | UNSUPPORTED | The evaluation blames matching/BA misplacing frames when character motion is mistaken for camera pan. It gives no gauge diagnosis. The soft gauge is real, but its causal role is a hypothesis. Edited. |
| 13 | ASP `test07` failure caused by ungated low-overlap skip edges | Critical Evaluation line 84 | UNSUPPORTED | It says the failure "originates at matching/BA (tx swings 300->0 px)". Skip edges are not named. Edited. |
| 14 | `ecc.py` (153 lines): pairwise ECC with a single mask `bg_masks[i-1]`, `tx_i_new = M_prev - tx_rel`, drift clamp | local file | VERIFIED | Matches lines 61-130. |
| 15 | `synthetic.py` (391 lines): integer pans, high-frequency grid background | local file | VERIFIED | The docstring says camera positions are integer pixels. A grid with 32 px spacing is present. |
| 16 | ASP_ARCHITECTURE §3.7.2 zero-fills the foreground, then `cv2.phaseCorrelate` | local doc | VERIFIED | Matches. |
| 17 | Overmix classes (RecursiveAligner, LinearAligner, AnimationSeparator, SumPlane, Mitchell) | local comparison note | VERIFIED | Matches. This is a secondary source, not Overmix code. |
| 18 | ToonOut, arXiv:2509.06839 | arXiv | VERIFIED | Title and date (8 Sep 2025) match. The abstract adds 1,228 images and public weights and dataset, which the file does not mention. |
| 19 | LayerAnimate, 2501.08295 (Jan 2025) | arXiv | VERIFIED | Matches. |
| 20 | See-through, 2602.03749 (Feb 2026) | arXiv | VERIFIED | Matches. |
| 21 | Workflow-Aware Layer Decomposition, 2603.14925 (Mar 2026) | arXiv | VERIFIED | Matches. |
| 22 | Kasten et al., ACM TOG SIGGRAPH Asia 2021, 2109.11418 | arXiv | PARTLY | The arXiv page shows no venue. The TOG claim comes from outside knowledge. The label was widened. |
| 23 | Barron: alpha=2 L2, 1 pseudo-Huber, 0 Cauchy, -2 Geman-McClure; CVPR 2019 | arXiv abstract | PARTLY | Venue verified. The alpha mapping is not on the abstract page. It is the standard mapping, but this was not read. |
| 24 | Yang et al. GNC, RA-L 2020, "70-80% outliers" | arXiv | VERIFIED | The abstract says "robust to 70-80% of outliers". |
| 25 | skimage masks implement Padfield; `upsample_factor` is combined with masks only in "older releases" | stable docs | PARTLY | Padfield (TIP 2012) is cited. The docs say `upsample_factor` is not used when masks are given, with no "older release" qualifier. The gap list claimed this was unchecked. Edited. |
| 26 | MIST (Chalfoun 2017, Sci. Rep. 7:4988): (4r)^2 window, centroid error under 2% FOV | search snippet and abstract; Nature page redirected to login | VERIFIED | Taken from the abstract via search. The full text was not read. |
| 27 | Preibisch 2009: phase correlation, global least squares, iterative link dropping | OUP abstract | VERIFIED | Bibliographic data and description match. |
| 28 | Wood et al. 1997, pp. 243-250: "stacked multiplane sheets moving at distinct speeds" | search; Brown link | PARTLY | The authors and pages are right. The Brown URL 404'd (fixed). The abstract describes a multiperspective panorama of a 3D scene, with no multiplane claim. |
| 29 | Szeliski tutorial, FnT vol 2 no 1 pp 1-104 | search; UWisc link | PARTLY | The citation is right. The cited UWisc PDF 404'd (replaced). The motion hierarchy was not re-read. |
| 30 | Padfield: "extensions to rotation/scale" | search snippet | PARTLY | The abstract mentions improving Fourier-Mellin. Rotation/scale extension is from the 2010 CVPR paper. |
| 31 | Guizar-Sicairos 2008 bibliographic data | Optica | VERIFIED | Title, authors and pages match. |
| 32 | "1.5 x 1.5 pixel neighbourhood" | Optica | UNREACHABLE | The abstract does not state it. The full text is paywalled. |
| 33 | Brown and Lowe: Huber-like robust BA loss | UW PDF returned a login page; search | UNREACHABLE | Not confirmed. The DOI is real. |
| 34 | Triggs 2000, Wang & Adelson 1994, Evangelidis 2008, Baker & Matthews 2004 quotes | DOI redirects to paywalled pages | UNREACHABLE | The DOIs resolve, but the quoted content was not readable. |
| 35 | Unsourced numerics: multiplane speed 1.5x-2x, log-scale breakdown above 0.03, solve under 1 ms for N<=500, kappa about 1e10, ECC drift 2.5 px, 15% overlap | none cited | UNSUPPORTED | These are design guesses. They carry `high` confidence and `peer-reviewed` evidence tags on the claim blocks they sit in. |

## Strongest findings
1. The central justification for Option B (the soft gauge "blew up" ASP) is not what the source evaluation says. It blames matching and BA misplacement from character motion. The recommendation is still reasonable on first principles, but the causal story should be a hypothesis to test on synthetic data.
2. The Image-Toolkit numbers, line references, ecc.py behaviour and §9.2 quote all check out. The local audit is the most reliable part of the file.
3. The masked-NCC choice is well supported. skimage's docs confirm Padfield for masks, and the file's sub-pixel caveat is stronger than it knew: sub-pixel upsampling is not used with masks at all.

## Weak or unsupported
- The causal "why ASP failed" statements (#12, #13), now qualified.
- The unsourced numeric thresholds (#35) under blocks tagged `high` confidence.
- Claim 1.2.1 attributes multiplane layers to Wood et al., but the abstract describes multiperspective panoramas of a 3D scene.
- Claims 2.1.1, 2.3.1 and 2.5.1 are tagged "peer-reviewed study" and `high`. The design inferences in those blocks (Fourier-Mellin need, GNC fit, ECC guardrails) are the author's reasoning, not paper results.
- The synthetic-benchmark outcome comparisons (Option A vs B) rest on no data, and none is claimed.
- Disagreement is kept: both sides of the §9.2 vs source-design skip-edge tension are shown.

## Licence verdicts

| Tool | Verdict | Note |
|---|---|---|
| OpenCV 4.x | Apache-2.0, permissive, commercial OK | Read from the licence file. |
| SciPy | BSD-3-style, commercial OK | Read from the licence file. Bundled third-party parts not audited. |
| scikit-image | BSD-3-Clause (project-wide), commercial OK | The file also contains BSD-2 and MIT sections. |
| Overmix | GPL-3.0 per repo page, NOT usable in a closed commercial binary | The licence file text itself was not read. The file's claim that copyleft "prevents" use is imprecise: GPL permits commercial use with source disclosure. "Concepts are not copyright-restricted" is a legal opinion, and patents were not checked. Needs legal sign-off. |
| ToonOut and others | Not checked | The file correctly defers these. The abstract says weights are public, but their licence is not stated. |

## Edits made to round-1-research-gemini-a.md

1. Brown link: `.../Wood-MPF-1997/` became `.../Wood-MPF-1997/main.htm` (the old URL 404'd).
2. Szeliski link: old text `[Official Microsoft Research / Foundations & Trends PDF via UWisc mirror](https://pages.cs.wisc.edu/~dyer/cs534/papers/szeliski-stitching.pdf)` (404) became `[Microsoft Research publication page](https://www.microsoft.com/en-us/research/publication/image-alignment-and-stitching-a-tutorial/) / [Now Publishers record](https://nowpublishers.com/article/Details/CGV-009)`. Both URLs came from search results and were not opened by me.
3. Claim 1.1.3: "which explains why it beat ASP's 6-DOF pipeline" became "which plausibly (inference, not tested) explains why it beat...".
4. Claim 1.2.3 evidence: appended "(the arXiv page names no venue; TOG/SIGGRAPH Asia publication not confirmed from that page)".
5. Executive item 3: "reveals *why* ASP's pose graph blew up" became "shows a *possible contributing factor* to ASP's pose-graph failures (the Critical Evaluation attributes the catastrophic cases mainly to matching/BA misplacing frames when character motion is mistaken for camera pan, not to gauge handling)".
6. §2.4 table: "can corrupt BA (ASP `test07` failure)" became "... (Critical Evaluation traces the ASP `test07` failure to matching/BA misplacement, not specifically to skip edges)".
7. Claim 2.2.2 heading: "MUST be fixed" became "should (recommendation) be fixed".
8. Claim 2.1.1 caveat: "not combined directly with the masked code path in older releases" became "current scikit-image docs state `upsample_factor` is "not used if any of `reference_mask` or `moving_mask` is not None"".
9. Gap item 4: replaced "could not inspect the exact 2026 release's branch" with a statement that the stable docs say `upsample_factor` is unused with masks, so the open point is only the code path when both are passed.

## Open items for the owner
- Decide whether the Option B rationale needs a synthetic ground-truth test before it is treated as a finding.
- Obtain legal review of Overmix's `license.txt` and of the "algorithm ideas are free to reimplement" position.
- Someone with journal access should confirm the quoted content of Triggs, Wang & Adelson, Evangelidis, Baker & Matthews, Brown & Lowe (Huber), and the Guizar-Sicairos 1.5 x 1.5 detail.
- Design thresholds (2.5 px, 50%/15% overlap, 0.03 log-scale, `|j-i|<=3`) should be relabelled as tunable defaults, or benchmarked.
- Source design doc is still absent, so the quoted source-design text could not be checked.
