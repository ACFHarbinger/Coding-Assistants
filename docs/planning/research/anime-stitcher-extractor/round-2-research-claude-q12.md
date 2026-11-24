# Topic 2 (`anime-stitcher-extractor`) - Round 2 research: Claude, Q12 (designing our own metrics)

Date: 2026-11-24. Status: research notes and design proposals, advisory. Nothing here is a repo rule; the owner's eye stays the authority. Research only: pages read with `curl`/`pdftotext`/web search, nothing downloaded into the repo, installed or run. Protected filter files and AGENTS.md were not touched and no deny list is quoted.

Inputs read first: `owner-decisions.md` (incl. the Q12 addendum), `round-1-plan.md` (claim format), `claude-review-summary.md`, Mistral Q8 (old stitcher metric inversions, synthetic cases, veto layer), Claude Q10 and Q11, `docs/planning/verdict-score.md`, `docs/planning/clip-lessons.md`, `game/tools/art/comfyui/clip_metrics.py`, `clip_arm_energy.py`, `frame_metrics.py`, `dashboard/src/inspect/metrics.ts`, and the owner's verdict log (read-only).

Labelling rule: **Claim N** entries are sourced (URL, title, date, a quote or figure of at most two sentences read on that page, confidence, evidence level, design or sample, licence). Anything labelled **Claude design inference** is my own reasoning and is not sourced. "Local evidence" entries are repo files read in this session.

---

## 1. Summary

1. **Nothing off the shelf measures our four objectives.** No anime-specific, human-validated quality metric for limb connectivity, ghost residue, line-art continuity or identity was found (section 9). The literature gives generic building blocks (point tracking, optical flow, DINO embeddings, self-similarity search, background-model ghost handling, motion smoothness measures) whose behaviour on flat cels is documented as weak in two respects (Claims 9, 10).
2. **Failure taxonomy (section 3):** 13 failure types in four groups, each with a pixel/time signature. The owner's notes already name 9 of them in his own words.
3. **Validation must be honest about n.** The log has 38 distinct clip files (28 reject, 7 maybe, 3 keep) and zero 0-4 scores. An AUC from 3 keeps cannot rank metrics. The plan is: synthetic known-bad injection ("metric mutation testing"), known-good perturbation, owner reason-tags as multi-label ground truth, bootstrap intervals, grouped cross-validation, and gMAD-style selection of the few pairs worth the owner's time (section 5).
4. **Build first (section 7):** non-periodic duplication scan, hand-arm coupling (limb rigidity), vacated-region ghost residue, effect-vs-body travel ratio, identity plus second-figure check. Two metrics already exist in the repo (arm-region energy band, stipple ratio) and need recalibration, not invention.
5. **Combination (section 8):** a small set of near-zero-false-positive detectors act as vetoes that demote and flag but never delete; everything else is advisory and feeds the learned judge as features; the owner's 0-4 score recalibrates thresholds and weights, never the reverse.
6. **Licence picture:** the useful building blocks are permissive (OpenCV Apache-2.0, RAFT BSD-3, TAPIR Apache-2.0, DINOv2 Apache-2.0, VBench Apache-2.0, scikit-learn and SciPy BSD). Not usable in a shipped path: OpenPose (non-commercial research only), CoTracker (CC BY-NC), the Bizarre Pose Estimator (AGPL-3.0), SIQE's MATLAB repo (no licence file). Weights licences for DWPose, Anime2Sketch and CCIP were not resolved.

---

## 2. Local evidence (what the repo and the log say)

- **Local 1 - the owner's rejections are specific and repeatable.** Source: `docs/planning/clip-lessons.md` (generated from the take records and verdict log, read 2026-11-24). Verbatim owner notes include: "the hand moves without the arm, so for a moment it appears her hand has been cut off and is floating in the air"; "it leaves a sort of electro-magnetic field looking blur (with the same shape as her arm) where her arm was"; "the movement makes the character look like a point cloud"; "Arm movement too stiff and unatural"; "barely any movement at all"; "the knife looks like its floating"; "the knife literally clips through the skin of her hand"; "a random new character spawns in"; "her hand still moves far less than the slash visual effects indicate". Confidence high (own reading). Evidence: project data, one rater.
- **Local 2 - label sizes.** Source: `/home/pkhunter/RoguePlay-Data/media/verdicts.jsonl`, read by script 2026-11-24, last line per (root, path): 164 lines, 126 distinct files; clips 38 (28 reject, 7 maybe, 3 keep); concepts 83; ui 5. **No line carries a `score` field** (0 of 164). Confidence high. Implication: the verdict-score feature (`docs/planning/verdict-score.md`: optional integer 0-4, advisory, latest line wins) has produced no labels yet.
- **Local 3 - what exists.** `clip_metrics.py` has: flicker (mean CIELAB between sampled frames), drift vs the locked still, smear cells, `texture_energy` (stipple fraction: pixel is a local extremum along both axes with amplitude >= 12 grey levels) compared as a ratio to the still's own value (gate proposal 1.7; calibrated on n=6 takes: owner-rejected fun-slash fast takes read 2.31, clean 20-step 1.50), a motion floor (0.7), action drift band 9-14 (n=4 action takes), a prop probe (extent and edge energy in a box, review trigger only), and `MotionTrack` (travel, loop gap, hold). `clip_arm_energy.py` has per-region step median/p95/max, `f0max`, `std`, `jerkR` from joint-file boxes; the idle hint is arm_R >= 16.0 and arm_L >= 3.0, torso >= 7.0, and arm_R p95_step <= 42.0, max_step <= 50.0, torso jerk_ratio <= 1.52, calibrated on one keeper (arm_R 20.33 / p95 32.29 / max 37.32) against one stiff reject (max_step 83.20). `frame_metrics.py` has colour drift, `soft_cells` (lost detail vs the lock), `smeared`. `dashboard/src/inspect/metrics.ts` implements MAE, PSNR, a uniform-window SSIM, GMSD, CIE76 deltaE, changed-pixel percentage, Sobel edges, diff heatmap, pixel readout. Confidence high. Evidence: source reading.
- **Local 4 - the repo already learned that geometry cannot see contact.** Source: `clip_metrics.py` module docstring: "Hand/prop contact was tried and skipped: a connected-components check on the fist+dagger box reads fully connected (cohesion 1.00) on every measured-cut take, including the ones the owner read as floating or clipping." Consequence (Claude design inference): a "connected-limb" check by mask connectivity alone is already known to fail; the signature must be motion-based (rigidity over time) rather than static connectivity.
- **Local 5 - the old stitcher's metric inversion.** Source: `round-1-research-mistral.md` section 8.1, quoting the Image-Toolkit report: GT-SSIM "is nearly blind to the difference between 'coherent image' and 'duplicated torso collage' (test84: incoherent ASP beats coherent simple by +0.046)" and "There has never been a human-rated coherence score in the loop"; 97 tests, 10 asp_better / 45 simple_better / 41 comparable / 1 insufficient; the human veto was one-directional and never fired. Confidence high for what Mistral recorded (reviewed earlier); I did not re-open the Image-Toolkit report. `line_art_fracture_score` is reported there with Spearman rho +0.320 (p = 0.0014) against human deltas.

---

## 3. (a) Failure taxonomy: owner's words to measurable signatures

Method (Claude design inference, with the evidence used in Claims 1-8): for each rejection note, (1) name the failure in the owner's wording and assign a stable tag; (2) state what is physically different in the pixels (space) and over time (frames); (3) pick the smallest reference the detector needs (locked still, first frame, reference clip, none); (4) write down the benign look-alike that will cause false positives; (5) build a 5-10 item known-bad set by injecting the fault into a known-good item. The tags below extend the reason tags the dashboard already stores (`awkward`, `aimless`, `point-cloud`, `floating-prop`, `clipping`, `too-still`, `identity`, `distortion`).

| ID | Failure (owner's words) | Observable signature | Reference needed | Benign look-alike |
| --- | --- | --- | --- | --- |
| S1 | Duplicated limb or torso in a stitch | A foreground patch has a second near-copy at a non-zero offset in the same output (self-similarity peak above threshold inside the body mask, off the diagonal) | none (single image) | Symmetric clothing, twin hair buns, repeated hatch patterns |
| S2 | Ghosting | Doubled, low-contrast copies of edges along the pan axis; high variance across aligned frames over static background | aligned frame stack | Motion blur drawn into the cel; film grain |
| S3 | Torn face / line fracture | Ink-line endpoints and short components cluster at a seam; face region fails continuity or detector confidence drops | none | Hair gaps, deliberate line breaks |
| S4 | Seam step | Step in luminance or colour across the seam path larger than the gradient parallel to it | none | Real edge crossing the seam |
| E1 | Extracted frame smeared or soft | Edge width grows, lost-detail cells vs a sharp reference; low local gradient on contour pixels | sharp reference or own contour stats | Intentional depth-of-field blur |
| E2 | Subtitles / overlays in a training frame | High-contrast glyph-like blobs at the same screen position across many frames | frame sequence | Static signage, HUD in the source art |
| E3 | Off-model (not the character) | Embedding distance of the body crop from the character's reference set exceeds the intra-character spread | reference set | Extreme pose, back view |
| C1 | "Hand moves without the arm", "elbow dislocates", "stiff unnatural arm" | Along the shoulder-elbow-wrist chain, tracked points stop behaving as a connected kinematic chain: segment lengths vary, or the hand's displacement is not matched by forearm displacement | first frame plus joints | Foreshortening, drawn smear frames |
| C2 | "Arm-shaped blur ghost" | In the region the arm vacated, residual pixels differ from clean background statistics and the residue shape matches the old arm silhouette | first frame, background estimate | Cast shadow; hair or cloth sweeping through |
| C3 | "Point cloud" texture noise | Stipple fraction in the body region well above the still's own; temporal high-frequency energy in flat fills | locked still | Screentone or hatching in the art |
| C4 | Identity drift / "random new character spawns in" | Body-crop embedding leaves the neighbourhood of the locked still; or a second person-sized foreground blob appears | locked still | Large pose change |
| C5 | "Floating prop", "clips through skin", prop length change | Prop extent or template match drifts; prop-hand distance not constant while the hand holds it; prop overlaps hand skin region | first frame, prop template | Prop swung quickly (motion blur) |
| C6 | "Barely any movement" / "too stiff" | Region motion energy outside the band: below the floor (too still) or step peaks and jerk above the ceiling (stiff, pumping) | none or keeper band | Intentional hold |
| A1 | "Her hand moves far less than the slash visual effects indicate" | Hand path length divided by effect arc length falls below a ratio; peak timing of hand and effect disagree | effect geometry | Effect meant as a trail |
| X1 | "Aimless", "makes no sense", "not attacking" | Intent. No pixel signature; leave to owner and a pairwise VLM advisory (Q8, Q11) | none | n/a |

`X1` is deliberately unmeasured: `clip_metrics.py` already states "nothing in a 2D diff can say whether the motion 'reads as an attack'".

---

## 4. Sourced claims (detectors, measures, domain evidence)

### 4.1 Stitching artefact measures

- **Claim 1 - ISIQA/SIQE: the stitched-image quality dataset and metric to learn the scope from.**
  - Source: https://pavancm.github.io/stitched-qa/ | "Quality Assessment of Stitched Images" project page | page read 2026-11-24 (paper IEEE TIP 2019 per Q8) | "a dataset containing 264 panoramic images obtained using various stitching algorithms ... around 25 human opinion scores for each image."
  - Confidence high. Evidence: peer-reviewed study, ratings on head-mounted display, 264 images.
  - Licence: GitHub repo `pavancm/Stitched-Image-Quality-Evaluator` reports no licence (GitHub API `license: null`, read 2026-11-24). No licence file = all rights reserved by default: idea-only; reimplement from the paper if wanted.
- **Claim 2 - Content-aware stitched metric: ghosting and structure inconsistency are the main stitching errors, and one detector uses the local variance of an optical-flow field.**
  - Source: https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w35/Yang_A_Content-Aware_Metric_ICCV_2017_paper.pdf | "A Content-Aware Metric for Stitched Panoramic Image Quality Assessment" | ICCV 2017 Workshops | "a quality assessment metric specifically designed for stitched images, where ghosting and structure inconsistency are the most common visual distortions." Geometric error: "we compute the local variance of optical flow field energy between the distorted and reference images."
  - Confidence high. Evidence: peer-reviewed workshop paper; study size not extracted. Needs a reference image, so it fits the synthetic benchmark (known GT), not real stitches.
  - Licence: paper only; no code read.
- **Claim 3 - generic metrics give conflicting or reversed rankings on stitched pairs.**
  - Source: https://arxiv.org/abs/2404.13905 | "SI-FID" | 2024-04-22 (v-date on page) | caption read in the PDF: "Human scores are averaged from 14 participants, who consistently preferred one result, whereas common metrics (MSE, PSNR, SSIM, NIQE, BRISQUE) often produce conflicting or reversed rankings." Abstract: SI-FID "improves rank correlation with human subjective scores by over 25%".
  - Confidence high for the quote; the 25% figure's baseline was not extracted. Evidence: preprint; one illustrative figure, 14 raters. This is the same direction as our own GT-SSIM inversion (Local 5).
  - Licence: paper only.
- **Claim 4 - DISTS is built to tolerate texture resampling, which is why it can miss a duplicate.**
  - Source: https://arxiv.org/abs/2004.07728 | "Image Quality Assessment: Unifying Structure and Texture Similarity" | 2020-04-16 | "the first full-reference image quality model with explicit tolerance to texture resampling."
  - Inference (Claude design inference): a duplicated flat-shaded limb is a resampled patch of the same statistics, so a DISTS-style score is the wrong tool for S1; keep it diagnostic (consistent with Mistral Q8).
  - Confidence high (quote) / medium (inference). Evidence: peer-reviewed (TPAMI per Q8; not re-verified on the page).
  - Licence: repo `dingkeyan93/DISTS` LICENSE read: "MIT License Copyright (c) 2020 Keyan Ding". Commercial use allowed, keep notice. Weights licence not separately read.
- **Claim 5 - copy-move detection exists but covers exact paste-in-same-image cases.**
  - Source: https://www.cosy.sbg.ac.at/~uhl/mmsec/LukFriSPIE06_v9.pdf | Lukas, Fridrich, Goljan, SPIE 2006 (related-work paragraph) | read 2026-11-24 | "The copy-move detection method [5] is limited to one particular case of forgeries, when a certain part of the image was copied and pasted somewhere else in the same image."
  - Relevance (Claude design inference): our S1 duplicate is a near-copy from another animation phase, so it is deformed and re-coloured by blending. Block matching on exact copies is the wrong match; use deformation-tolerant patch correspondence with a mask, and calibrate on the synthetic benchmark.
  - Confidence high (quote), medium (relevance). Evidence: secondary description in a peer-reviewed paper; I did not read the original Fridrich paper.
  - Licence: papers; no code read.
- **Claim 6 - PatchMatch gives fast approximate nearest-neighbour patch correspondences, usable as the engine of a self-similarity search.**
  - Source: https://gfx.cs.princeton.edu/pubs/Barnes_2009_PAR/patchmatch.pdf | "PatchMatch: A Randomized Correspondence Algorithm for Structural Image Editing" | SIGGRAPH 2009 | "a new randomized algorithm for quickly finding approximate nearest-neighbor matches between image patches."
  - Confidence high. Evidence: peer-reviewed. Whether PatchMatch is accurate inside flat cel regions was not found.
  - Licence: no code read. Any patent position of the algorithm was **not checked**; an OpenCV `matchTemplate` or FFT cross-correlation implementation avoids the question for a first version (Claude design inference).

### 4.2 Ghost residue, temporal and motion measures

- **Claim 7 - "ghost" has an established meaning in background modelling, with a standard remedy: treat ghost pixels differently from moving ones in the background update.**
  - Source: https://aimagelab-legacy.ing.unimore.it/imagelab/pubblicazioni/pami_sakbot.pdf | Cucchiara, Grana, Piccardi, Prati, "Detecting Moving Objects, Ghosts and Shadows in Video Streams" | IEEE TPAMI 2003 | "If the background model is neither accurate nor reactive, background subtraction causes the detection of false objects, often referred to as 'ghosts'."
  - Relevance (Claude design inference): their ghosts are stale background, ours are residue the generator leaves where the arm was. The transferable idea is the object-level test: compare a candidate region against what the background there should be, and ask whether it is a moving object or residue.
  - Confidence high (quote), medium (transfer). Evidence: peer-reviewed. No source found that measures generated-video residue (section 9).
  - Licence: paper only.
- **Claim 8 - VBench decomposes video quality into separately measured dimensions using existing models, and says a static video can score well on the temporal ones.**
  - Source: https://arxiv.org/abs/2311.17982 | "VBench: Comprehensive Benchmark Suite for Video Generative Models" | 2023-11-29 | "Since a completely static video can score well in the aforementioned temporal quality dimensions, it is important to also evaluate the degree of dynamics." Methods read in the PDF: subject consistency = "DINO feature similarity across frames"; temporal flickering = "mean absolute difference across frames" on static frames; dynamic degree via RAFT.
  - Confidence high. Evidence: peer-reviewed (CVPR 2024 per my memory, unverified on the page); the paper reports per-dimension correlation with human preference (Spearman) over T2V models on photorealistic content. Human annotators were assigned 60 samples each (PDF supplement).
  - Local mirror: our floor and ceiling idle gate is the same two-sided idea (static scores well on consistency, so it needs a motion floor).
  - Licence: repo `Vchitect/VBench` LICENSE read: Apache License 2.0 (GitHub API: Apache-2.0, last push 2026-08-21). Its README lists IQA-PyTorch among its dependencies, which is PolyForm Noncommercial (Q10): do not import the whole package, reuse only the idea.
- **Claim 9 - on cartoons, flow inside flat regions is the weak spot.**
  - Source: https://arxiv.org/abs/2211.05709 | "AnimeRun: 2D Animation Visual Correspondence from Open Source 3D Movies" | 2022-11-10 | "the average errors for 'flat' regions are about 1.5 times larger than the corresponding EPEs for areas marked as 'line', which applies in all compared methods." (flat = beyond 10 px from contour lines, per the paper's evaluation setup.)
  - Confidence high. Evidence: peer-reviewed (NeurIPS Datasets and Benchmarks 2022 per Q8); benchmark of several flow and matching methods on a synthetic 3D-render dataset, not hand-drawn.
  - Licence: paper; the dataset licence was not read.
- **Claim 10 - animation interpolation work treats flat colour pieces as the unit and notes low frame rate and large non-linear motion.**
  - Source: https://arxiv.org/abs/2104.02495 | "Deep Animation Video Interpolation in the Wild" (AnimeInterp) | 2021-04-06 | "cartoons comprise lines and smooth color pieces. The smooth areas lack textures and make it difficult to estimate accurate motions." It adds that "cartoon videos are usually produced at low frame rate" and its Segment-Guided Matching "exploit[s] global matching among color pieces".
  - Confidence high. Evidence: peer-reviewed (CVPR 2021 per Q8; not re-verified). Design inference from this claim: segment-level (colour piece) tracking is an invariance suited to flat shading.
  - Licence: paper; code licence not read.
- **Claim 11 - RAFT flow: BSD-3 code.**
  - Source: https://raw.githubusercontent.com/princeton-vl/RAFT/master/LICENSE | LICENSE | read 2026-11-24 | "BSD 3-Clause License Copyright (c) 2020, princeton-vl". Commercial use allowed, keep notice. Pretrained-weight licence not read; training-data terms (FlyingChairs and others) were not checked.
  - Confidence high (licence). OpenCV's Farneback and Lucas-Kanade need no weights: OpenCV LICENSE header read, "Apache License Version 2.0, January 2004".
- **Claim 12 - TAPIR tracks any queried point and is Apache-2.0 (code and the published HF weights tag).**
  - Source: https://arxiv.org/abs/2306.08637 | "TAPIR: Tracking Any Point with per-frame Initialization and temporal Refinement" | 2023-06-14 | "a novel model for Tracking Any Point (TAP) that effectively tracks any queried point on any physical surface throughout a video sequence." The abstract reports "an approximate 20% absolute average Jaccard (AJ) improvement on DAVIS".
  - Confidence high. Evidence: peer-reviewed (ICCV 2023 per my memory). Tested on natural video; behaviour on flat cels is **not documented in anything I read**: points seeded on flat fill have no texture to lock to, so seed on line crossings and corners (Claude design inference).
  - Licence: repo `google-deepmind/tapnet` LICENSE read: Apache License 2.0; HF `google/tapnet` card tag: apache-2.0 (API read 2026-11-24). Commercial use allowed; the weights' training data (synthetic Kubric/real video) terms were not read.
- **Claim 13 - CoTracker: tracks points jointly, but its licence blocks a product path.**
  - Source: https://arxiv.org/abs/2307.07635 | "CoTracker: It is Better to Track Together" | 2023-07-14 | "tracks a large number of 2D points in long video sequences ... jointly, accounting for their dependencies." README (read): "The majority of CoTracker is licensed under CC-BY-NC".
  - Confidence high. Licence: `LICENSE.md` read, "Attribution-NonCommercial 4.0 International"; NonCommercial there means "not primarily intended for or directed towards commercial advantage or monetary compensation". Purpose-based grey area applies as in `owner-decisions.md`; we do not need it because TAPIR and OpenCV cover the job. Treat as research-only reference.
- **Claim 14 - a movement smoothness literature exists that separates smoothness from amplitude and duration.**
  - Source: https://doi.org/10.1186/s12984-015-0090-9 (abstract read via the Europe PMC REST API, query DOI:10.1186/s12984-015-0090-9; full text at https://pmc.ncbi.nlm.nih.gov/articles/PMC4674971 not readable by script) | Balasubramanian et al., "On the analysis of movement smoothness" | J NeuroEng Rehabil, 2015 | abstract: "this paper presents the first step towards a unified framework for the analysis of smoothness of arbitrary movements and using various data ... followed by a review of existing methods for quantifying the smoothness of discrete movements."
  - Confidence medium: I read the abstract through the Europe PMC API, not the full text; the claim that spectral arc length and log dimensionless jerk are the better measures comes from a web-search summary and is not verified. Evidence: peer-reviewed review of human reaching data, not animation.
  - Use (Claude design inference): our `jerkR` is a plain ratio; a dimensionless smoothness index on the wrist speed profile is the principled upgrade, to be checked against the 7 stiff vs keeper takes before trusting it.
  - Licence: paper only.

### 4.3 Identity, pose and masks

- **Claim 15 - DINO-family features are the identity measure DreamBooth chose.**
  - Source: https://arxiv.org/abs/2208.12242 | "DreamBooth" | 2022-08-25 | DINO "is our preferred metric, since, by construction and in contrast to supervised networks, DINO is not trained to ignore differences between subjects of the same class."
  - Confidence high (quote), low for anime. Evidence: peer-reviewed (CVPR 2023). Our drift check against the locked still is within one character, so the same-class argument matters less than sensitivity to costume and face changes, which is unknown for cels (Claude design inference).
  - Licence: DINOv2 repo LICENSE read: Apache License 2.0; HF `facebook/dinov2-base` tag apache-2.0. Same README says its X-ray DINO weights are "FAIR Noncommercial Research License" (do not confuse). Commercial use OK for DINOv2.
- **Claim 16 - human pose estimators trained on photographs degrade sharply on artificial scenes.**
  - Source: https://openaccess.thecvf.com/content/CVPR2023/papers/Ju_Human-Art_A_Versatile_Human-Centric_Dataset_Bridging_Natural_and_Artificial_Scenes_CVPR_2023_paper.pdf | "Human-Art" | CVPR 2023 | "the average precision of such models can be as high as 63.2% and 79.8% on natural scenes but drops significantly to 12.6% and 28.7% on the sculpture scene."
  - Confidence high for the figures as quoted; they are for sculptures, not anime, so cartoon performance is not given by this quote. Evidence: peer-reviewed benchmark paper; dataset has 50k images with over 123k person instances across 5 natural and 15 artificial scenarios.
  - Licence: paper; dataset licence not read.
- **Claim 17 - illustrated-character pose estimation is a studied but thin area, and the strongest public repo is AGPL.**
  - Source: https://arxiv.org/abs/2108.01819 | "Transfer Learning for Pose Estimation of Illustrated Characters" (Chen, Zwicker) | 2021-08-04 | "little work has been done for illustrations." The paper "upgrade[s] and expand[s] an existing illustrated pose estimation dataset".
  - Confidence high. Evidence: peer-reviewed (WACV 2022). Licence: GitHub API for `ShuhongChen/bizarre-pose-estimator` reports AGPL-3.0 (read 2026-11-24): idea-only for a shipped tool, copyleft network clause; weights not read.
- **Claim 18 - pose-estimator licences split the field.**
  - Sources and licence text read: OpenPose LICENSE (https://raw.githubusercontent.com/CMU-Perceptual-Computing-Lab/openpose/master/LICENSE): "ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" and "for noncommercial research purposes"; derivatives become Licensor-owned. DWPose LICENSE (https://raw.githubusercontent.com/IDEA-Research/DWPose/onnx/LICENSE): "Apache License Version 2.0, January 2004". SAM 2 LICENSE: Apache License 2.0.
  - Confidence high (licence headers), nothing on accuracy read. DWPose weights licence and training data were **not read**; the repo's own joints come from hand-placed `rp-still-joints@1` on the locked still, so the first limb checks do not need a pose estimator at all (Local 3).
  - Verdict: OpenPose no (non-commercial research only); DWPose code usable, weights unresolved; SAM 2 code usable.

### 4.4 Flat-shaded invariances (evidence already in Q10, carried)

- **Claim 19 - SSIM is unstable on near-flat dark regions.** Carried from Q10 Claim 1: https://arxiv.org/abs/2006.13846, "Understanding SSIM" (2020-06-24), "the third row compares a black image to a nearly-black (2/255) image ... MSSIM values are low". Not re-opened this session. Confidence high (as read in Q10). Our `metrics.ts` header already documents this trap.
- **Claim 20 - random anime patches are often monochromatic.** Carried from Q10 Claim 16: https://arxiv.org/abs/2403.01598 (APISR), "If we randomly crop a patch from an anime image, there is a high probability that it is a monochromatic area signifying a lack of information." Not re-opened this session. Confidence medium. Implication: weight or mask patch statistics by edge density.
- **Claim 21 - multi-scale structure measures exist because the right scale depends on viewing conditions.**
  - Source: https://www.cns.nyu.edu/pub/eero/wang03b.pdf | "Multi-Scale Structural Similarity for Image Quality Assessment" | Asilomar 2003 | "a multi-scale structural similarity method, which supplies more flexibility than previous single-scale methods in incorporating the variations of viewing conditions."
  - Confidence high. Evidence: peer-reviewed conference paper; photographs. For us: takes are 480x640, stills 864x1152, so scale must be explicit (the repo already resizes the still to the take size).
  - Licence: paper.

---

## 5. (b) Validating a home-made metric honestly

### 5.1 Sourced support

- **Claim 22 - AUC equals the probability that a random positive outranks a random negative, and its sampling variability can be sized.**
  - Source: https://pubmed.ncbi.nlm.nih.gov/7063747/ (Europe PMC record) | Hanley, McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve" | Radiology 1982 | "the area represents the probability that a randomly chosen diseased subject is (correctly) rated or ranked with greater suspicion than a randomly chosen non-diseased subject." The same abstract says the AUC "is the same quantity that is estimated by the already well-studied nonparametric Wilcoxon statistic" and gives "rapid closed-form expressions for the approximate magnitude of the sampling variability".
  - Confidence high. Evidence: peer-reviewed methodology paper. Consequence (Claude design inference): with 3 keeps the AUC has 3 x 28 = 84 pairs; report the pair counts and an interval, never a bare AUC.
  - Licence: paper.
- **Claim 23 - gMAD: compare metrics with few samples by choosing the pairs where they disagree most.**
  - Source: Europe PMC REST API record (query TITLE:"Maximum differentiation" AND AUTH:"Wang Z") of Ma et al., "Group Maximum Differentiation Competition: Model Comparison with Few Samples" | IEEE TPAMI 2020 | "gMAD maximizes the chances of falsifying a 'defender' model using the rest models as 'attackers'." Original idea: Wang and Simoncelli, "Maximum differentiation (MAD) competition", J Vision 2008: stimuli are "computer-synthesized so as to optimally distinguish the models."
  - Confidence high (abstracts read via Europe PMC; full texts not read). Evidence: peer-reviewed. Use: when two of our candidate metrics disagree, show the owner only the pairs where they disagree most, so a few judgments discriminate.
  - Licence: papers.
- **Claim 24 - grouped cross-validation and bootstrap intervals are available in permissively licensed libraries.**
  - Sources: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html | "GroupKFold" | read 2026-11-24 | "Each group will appear exactly once in the test set across all folds." https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html | "Compute a two-sided bootstrap confidence interval of a statistic."
  - Confidence high. Licence text read: scikit-learn "BSD 3-Clause License Copyright (c) 2007-2026", SciPy BSD-style header ("Copyright (c) 2001-2002 Enthought, Inc. 2003, SciPy Developers. All rights reserved."). Commercial use allowed. Use grouping by character and prompt so seeds of one prompt never straddle train and test.
- **Claim 25 - Goodhart's law has distinct variants, one of which is exactly selection on a noisy proxy.**
  - Source: https://arxiv.org/abs/1803.04585 | Manheim, Garrabrant, "Categorizing Variants of Goodhart's Law" | 2018-03-13 | the four variants are Regressional, Extremal, Causal and Adversarial; for regressional, "When selecting for a proxy measure, you select not only for the true goal, but also for the difference between the proxy and the goal."
  - Confidence high. Evidence: preprint, conceptual. Maps to us: best-of-n selection by a metric (regressional); pushing a clip to the edge of a threshold (extremal); changing the generator or prompt to satisfy the metric (causal).
- **Claim 26 - optimising a learned proxy too hard hurts the true objective, measured.**
  - Source: https://arxiv.org/abs/2210.10760 | Gao, Schulman, Hilton, "Scaling Laws for Reward Model Overoptimization" | 2022-10-19 | "optimizing its value too much can hinder ground truth performance, in accordance with Goodhart's law."
  - Confidence high. Evidence: preprint; synthetic setup with a fixed gold reward model standing in for humans (its stated design). Applies to metrics as proxies as much as to reward models.
- **Claim 27 - confidence calibration: a one-parameter rescaling fixes much miscalibration.**
  - Source: https://arxiv.org/abs/1706.04599 | Guo et al., "On Calibration of Modern Neural Networks" | 2017-06-14 | "temperature scaling - a single-parameter variant of Platt Scaling - is surprisingly effective at calibrating predictions."
  - Confidence high (for neural classifiers on large image and text sets); applying it to our metrics with a few dozen labels is Claude design inference. Prefer a monotone map such as isotonic or a rank-to-percentile map, fitted on the known-good and known-bad sets rather than on the 3 keeps.

### 5.2 Validation protocol (Claude design inference, unless a Claim is cited)

1. **Metric mutation testing.** Build known-bad items by injecting each taxonomy fault into a known-good clip or still at three severities, using only CPU ops on the keeper (`measured-cut_blade-ready_idle-alert_seed7_fast`) and the roster montage keeps: (C1) cut the hand patch loose and move it 10-40 px relative to the forearm; (C2) blend the first-frame arm region into frames 20-80% at 20-60% alpha; (C3) add a 2-3 px stipple lattice at several amplitudes; (C4) paste a second figure or hue-shift the outfit; (C5) scale or shift the prop; (S1) paste a displaced copy of a limb into a stitched output; (S4) add a luminance step across a seam. A metric passes only if it rises monotonically with severity and stays quiet on **benign perturbations**: re-encode, 1-px jitter, small gain change, a different seed of the same prompt.
2. **Known-good set.** The keepers (3 clip files, 17 concept keeps) plus benign perturbations of them. Report false-veto rate on this set with n explicit.
3. **Owner labels as multi-label ground truth.** The 28 rejects already carry reason tags in the take records. Score each detector against its own tag only (point-cloud: 2 takes; stiff: 1; too-still: 1; floating-prop: 2). Tiny n, so the output is a table of raw counts, not a correlation.
4. **Rank correlation and AUC with the right uncertainty.** Spearman over (metric, owner verdict as ordinal) and AUC for reject versus keep-or-maybe with a bootstrap interval (Claim 24) and pair counts (Claim 22). Do not select among more than about five metrics on these numbers; selection on n=38 is regressional Goodhart (Claim 25).
5. **gMAD-style disagreement pairs** (Claim 23): when two metrics disagree, put that pair in front of the owner. Each rating is then worth more than a random one, and the owner's new 0-4 field gets filled where it matters.
6. **Ablation.** For any composite, drop each term and report the change in agreement and in false-veto rate; keep a term only if removing it hurts on the mutation set. This is the check the old stitcher never had: it kept GT-SSIM as a gate, so a dominant term was never tested against humans.
7. **Calibration.** Convert every metric to a percentile within the known-good distribution and a severity percentile within the mutation set. Veto thresholds are set at the level where the known-good set has zero hits; advisory bands come from the keeper plus the 0-4 scores when they exist. Re-fit on new owner scores only, with a frozen untouched final set of owner-rated items (suggest the last 20-30%), as Q11 proposes.
8. **Test-retest.** Q11 counted 7 of 24 re-reviewed files with changed verdicts. Ask the owner to flag a deliberate re-rating so agreement ceilings can be measured instead of guessed.
9. **Goodhart controls** (Claims 25, 26): metrics are used to demote, flag and rank, never as an optimisation target for the generator or the prompt; best-of-n over seeds is fine for triage but the owner's 0-4 on the chosen item is the real measurement; rotate a hidden owner-only set; record metric-vs-score correlation each milestone and retire a metric whose correlation falls; keep an adversarial section where a detector's own known weaknesses (flat-region flow, contact) are listed on its card.
10. **The cautionary tale applied.** The Image-Toolkit stitcher failed in three ways that map to rules here: a reference-based metric (GT-SSIM) ranked above the human; the veto was one-directional and conditional on ratings that did not exist; and the metrics could not see the dominant failure (duplication, Local 5, Claim 3, Claim 4). Rules: (i) every detector has a named target failure and a mutation test proving it can see it; (ii) vetoes are two-directional with the owner's verdict always winning; (iii) no reference-based score in a gate unless its GT is single-pose per phase (Mistral's `per_phase_gt`); (iv) a gate that has never fired on a real item is treated as untested.

---

## 6. (c) Design principles for flat-shaded anime (evidence and inference)

| principle | evidence | design consequence (Claude design inference where not a Claim) |
| --- | --- | --- |
| Flat interiors carry no signal for pixel-wise correspondence | Claims 9, 10: flow error in flat regions about 1.5x line regions; colour pieces lack texture | Evaluate flow and tracking on contour pixels and corners; track colour-piece centroids and bounding boxes for flat parts; treat interior flow as unreliable |
| Edges and contours carry the identity of a cel | Claim 10 (lines and smooth colour pieces); `metrics.ts` already offers Sobel and GMSD | Compare line maps (ink mask, distance transform) rather than raw colour; use colour only for palette checks in Lab |
| Colour is quantised, so exact palette checks are meaningful | `frame_metrics.py` already uses 27x36 CIELAB cells | Count pixels off the character's palette (a few k-means centres from the locked still) as a cheap drift and bleed detector; recolour shows as off-palette mass |
| Most random patches are empty | Claim 20 | Mask measurements to the body region (joint boxes, or a matte) and weight by edge density; report per-region numbers, not whole-frame means |
| Scale must be explicit | Claim 21; stills 864x1152 vs takes 480x640 | Measure at one fixed working size per metric, and report at two scales for line metrics (the line width differs per scale) |
| Animation on twos or threes: adjacent frames may be identical | Claim 10 (low frame rate); the repo samples 12 fps | Compare frames at the clip's own hold step, not strictly t and t+1; otherwise motion-energy medians read zero on a hold and the step series becomes spiky |
| Invariance to harmless change | Claim 4 (tolerance can hide a defect) | Be invariant to compression and sub-pixel jitter, not to displacement of a limb: test both in the mutation set |
| Mean hides local failure | `soft_cells` and `smeared` already use cell flags | Use the maximum or a high percentile over regions and frames, with the region named |
| Self-referenced baselines | `texture_energy` ratio to the still's own value works across resolutions | Normalise each metric to the character's own locked still and keeper where possible, instead of an absolute threshold |

Disagreement kept: Claim 4 argues perceptual tolerance is a feature in IQA, while here it is a flaw for duplicate detection; and Claim 9 says flow is weak in flat areas while Claim 2 uses flow variance as a stitching error cue. Both are right for different regions; the design above uses flow only near lines.

---

## 7. (d) Shortlist: 12 candidate metrics, ranked by value and effort

Ranking logic (Claude design inference): value = how many owner rejections or objectives it covers, times how directly it matches his wording; effort = new code and unknowns. "Plug-in" names where it lives. None is a gate until it passes sections 5.2 steps 1-2.

| Rank | Metric | Catches | Inputs | Algorithm sketch | Expected false positives | Plug-in |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | M1 Arm-region motion band (exists) plus smoothness index | C6 too still or stiff; "arm too stiff" | video frames, joints file | Keep per-region step series; add a dimensionless smoothness index of the wrist speed profile (Claim 14) next to `jerkR`; recalibrate floor and ceiling on every new keep and 0-4 score | Holds; clips with intentional bursts | `clip_arm_energy.py`; mirror in Inspect as a plotted step series |
| 2 | M2 Texture-noise ratio (exists) plus temporal HF energy | C3 point cloud | frames, locked still, body box | Keep stipple ratio gate (1.7); add per-frame high-frequency energy in flat-fill pixels (frame minus 3x3 median) and its variance over time | Screentone, hatching; rain or particles | `clip_metrics.py` `texture_energy`; Inspect heatmap of stipple mask |
| 3 | M3 Non-periodic duplication scan | S1 duplicated limb or torso; also "second figure" in clips | one output image plus body mask | Slide a mask-limited patch correlation (FFT cross-correlation or PatchMatch, Claims 5, 6) across the foreground and look for a second peak at a non-zero offset above a calibrated NCC; localise at seams | Symmetric clothing, repeated hair; flat fills (use edge-weighted NCC) | benchmark harness (new `coherence` module); Inspect "duplicate peaks" overlay |
| 4 | M4 Hand-forearm coupling (limb rigidity) | C1 hand without arm, dislocated elbow, stiff arm | frames, joints file (shoulder, elbow, wrist) | Seed 6-12 tracks along the chain (on line crossings, Claims 9, 12; OpenCV LK first, TAPIR if needed); per frame compute segment length ratios and the hand-vs-forearm displacement ratio; flag frames where ratio leaves the first-frame range by more than the keeper's own range | Foreshortening; drawn smear; tracks that jump on flat fill | new `clip_limb.py` beside `clip_arm_energy.py`; Inspect plots the tracks and ratio per frame |
| 5 | M5 Vacated-region ghost residue | C2 arm-shaped blur ghost | frames, first frame (or median of end frames) as clean background, arm mask from joints box or matte | For each frame, mask = region the arm occupied in frame 0 minus the arm's current mask; measure residual colour and edge energy there against a background estimate from frames where it is clear; flag residue shape overlap with the vacated silhouette (Claim 7 idea) | Cast shadow, drifting hair or cloth, legitimate cloth fold | new `clip_ghost.py`; Inspect diff heatmap restricted to the vacated mask |
| 6 | M6 Identity and second-figure check | C4 drift, "new character spawns"; E3 off-model | body crop per sample frame, locked still or reference set | DINOv2 embedding distance to the still and its own sample spread (Claims 8, 15); plus count of person-sized foreground blobs against the still's count | Big pose change; costume cut-outs; a held prop crossing the crop | `clip_metrics.py` `score_sampled`; later in the extractor for E3 |
| 7 | M7 Effect-vs-body travel ratio | A1 hand moves less than the slash | frames or rig output, effect arc (known: we render the effect, Claude design inference), hand track | Hand path length from M4 tracks divided by the effect's arc length; plus peak-time alignment of hand speed and effect progress; compare against the keeper `roster-strike` ratios | Effects meant as trails; effect longer than the swing by design | attack beat checks next to `MotionTrack`; Inspect shows both paths on one frame |
| 8 | M8 Seam step and line-fracture (clean-room) | S3, S4 | stitch output, seam mask | Mistral's design: adjacent-row luminance discontinuity across the seam normalised by the gradient parallel to it; ink-line endpoint density near seams; reference ITK rho +0.320 only as prior | Real edges across seams; hair gaps | benchmark harness; Inspect seam overlay |
| 9 | M9 Prop continuity | C5 floating or clipping prop, length drift | frames, first-frame prop template or the repo's `PropProbe` | Extend the extent series with template matching (OpenCV `matchTemplate`) and prop-to-wrist distance variation while holding; do not claim contact (Local 4) | Blur on fast swings; scale change from camera | `clip_metrics.py` `probe_prop` |
| 10 | M10 Extraction sharpness and subtitle persistence | E1, E2 | frame sequence from the extractor | Contour-pixel gradient width and `soft_cells` vs the sequence's sharpest frames; subtitle = glyph-like high-contrast edge clusters at a fixed screen position across more than N frames | Static HUD or signage in source | extractor QA; Inspect pixel readout |
| 11 | M11 Palette and bleed | recolour, bleed, "colour patch" | frame, locked still | Fraction of pixels off the character's k-means palette in Lab, per cell | Lighting changes in scene | `frame_metrics.py` `colour_patches` complement |
| 12 | M12 Face presence and torn face | S3 faces; C4 | crop around the head | Run an anime face detector on the head crop; flag score drop or a second face | Detector failure on profile views; the lbpcascade_animeface README read, its LICENSE file returned 404 so its licence is unknown | later; low priority |

**Top five to build first** (value over effort, after the two existing metrics are recalibrated): M3 duplication scan, M4 hand-forearm coupling, M5 ghost residue, M7 effect-vs-body ratio, M6 identity plus second figure. M3 and M6 are cheap and decide benchmarks; M4, M5, M7 cover the owner's most repeated complaints (arm and hand, ghost, hand versus effect) and are the ones nothing in the repo covers.

---

## 8. (e) How they combine

**Tiers (Claude design inference):**

1. **Vetoes** (hard fail from the automatic queue, with a visible reason): only detectors that (a) have a physical definition, (b) pass the mutation test, and (c) show zero hits on the known-good set. Candidates: M3 duplicate peak, stipple ratio above gate (M2), second-figure count (M6), a frame count or decode error. A veto **demotes and flags**: the item is hidden from the default review queue, kept on disk, listed in a "vetoed" view, and a random 10% of vetoed items go to the owner so false vetoes are measured. The owner's keep or score always overrides a veto, in both directions (this fixes the old one-directional rule).
2. **Advisory scores** shown beside the clip in Review and Inspect: M1 band, M4 coupling, M5 residue, M7 ratio, M8, M9, M10. Each prints its value, its percentile within known-good, and the failure name; none is summed into one number that hides which failed.
3. **Inputs to the learned judge** (Q11): all tier 2 values and tier 1 flags as features of a small model (ordinal or pairwise on frozen features), with conformal abstention. The judge may lower rank or flag; it may not raise an item above an owner decision or a veto.

**Calibration by owner signals:** the 0-4 score (0 unusable, 1 poor, 2 acceptable with visible faults, 3 good, 4 excellent) is the first numeric label. It calibrates: (i) advisory bands: choose each band so the 3-4 items fall inside; (ii) vetoes: no veto may hit a 3-4 item, and a veto hit on a 2 triggers a review of that threshold; (iii) the judge's weights, by the grouped cross-validation of Claim 24; (iv) the monthly retirement check of Goodhart controls. Reviews and notes calibrate in the other direction: a note saying a metric "missed" it is a labelled false negative for that taxonomy tag and is added to the mutation set. Before enough scores exist (the log has none), only the keep/maybe/reject triplet and reason tags are used and thresholds stay "proposed".

**Plug-in summary:** per-clip numbers go to a `metrics.json` next to the take (the Q10 contract), `clip_metrics.py` prints them, `dashboard/src/inspect/metrics.ts` stays the pixel-level pair view (it has no temporal or limb metrics today; limb and ghost numbers are computed in Python and displayed, not recomputed in the browser), and the benchmark harness runs the mutation set on every change.

---

## 9. What could not be found

- Any validated metric (peer-reviewed or preprint, with human ratings) for limb connectivity, ghost residue or line-art continuity on anime or cel animation. The anime IQA search returned only a Hugging Face rating dataset whose labelling method was not documented in what I read, plus photo-domain and AI-image IQA sets (AGIQA, KonIQ).
- Any study of generated-video residue ghosts or "hand without arm" failures; Claim 7's ghosts are a different phenomenon.
- Behaviour of TAPIR, CoTracker, RAFT or OpenCV flow on flat cels (Claims 9, 10 give indirect evidence only).
- The original Fridrich et al. copy-move paper; PatchMatch code licence and patent position.
- Weights licences for DWPose, RAFT, DINOv2 beyond the HF tags, Anime2Sketch (MIT code; weights on Google Drive, licence unread), and CCIP (HF `deepghs/ccip` tag `openrail`; the file list from the HF API shows only the README and checkpoints, no licence text).
- Anime face detector licence (lbpcascade_animeface LICENSE returned 404).
- A subtitle-detection source (not searched); an OpenPose commercial licence price (the licence text refers to commercial licensing elsewhere, not read).
- A reference for the "motion sweet spot" beyond our own n; any guidance for choosing a smoothness index on animation.
- Full text of the smoothness paper; the claim that SPARC and log dimensionless jerk are the better measures came from a search summary and is unverified.

---

## 10. Disagreements and tensions kept

- **Learned vs hand metrics.** Hand metrics are transparent and cheap, but Claims 3 and 4 show generic ones invert; learned embeddings (Claim 15) carry semantics but are untested on cels. Both sides lack validation on our domain.
- **Flow vs masks.** Flow-based limb and ghost metrics (Claim 2 style) are standard, but Claim 9 shows interiors fail; contour-only tracking trades coverage for reliability.
- **Pose estimator vs eyeballed joints.** Estimators drop sharply on artificial scenes (Claim 16, sculptures) and the strongest illustration estimator is AGPL (Claim 17); the repo's hand-placed lock joints are exact for the still but only approximate for frames that move away from it (`clip_arm_energy.py` caveat).
- **Vetoes vs owner authority.** A veto saves review time but can hide a keeper; hence demote-not-delete and a 10% audit sample.
- **How strict the "known-good zero hits" rule is.** With 3 keeps it is almost no constraint; with mutation-set benign perturbations added it becomes real. Evidence needed, not argument.
- **Ranking by value over effort** is my judgment; M4 may prove harder than estimated if tracks do not hold on flat cels, which would promote M7 and M6.

---

## 11. Licence verdict table (this question only)

| item | licence read from text | code | weights | verdict for a shipped commercial tool or its development pipeline |
| --- | --- | --- | --- | --- |
| OpenCV | Apache-2.0 (header read) | yes | n/a | usable |
| scikit-learn, SciPy | BSD-3 / BSD-style (headers read) | yes | n/a | usable |
| RAFT | BSD-3 (read) | yes | not read | code usable; weights need a read |
| TAPIR (tapnet) | Apache-2.0 (read); HF tag apache-2.0 | yes | tag only | usable; read data terms before shipping weights |
| CoTracker | CC BY-NC 4.0 (text read, mixed parts) | yes | n/a | research reference only |
| DINOv2 | Apache-2.0 (read); HF tag apache-2.0 | yes | yes | usable |
| VBench | Apache-2.0 (read) | yes | n/a | usable code; avoid its IQA-PyTorch dependency |
| DISTS | MIT (read) | yes | not read | diagnostic use OK |
| SAM 2 | Apache-2.0 (read) | yes | not read | code usable |
| DWPose | Apache-2.0 (header read) | yes | **unread** | code usable; weights unresolved |
| OpenPose | non-commercial research only (read) | yes | n/a | not usable |
| Bizarre Pose Estimator | AGPL-3.0 (GitHub API) | yes | unread | idea-only |
| SIQE repo | none (GitHub API null) | yes | n/a | idea-only |
| Anime2Sketch | MIT (header read) | yes | unread | code usable; weights unresolved |
| CCIP | openrail tag, no licence text | n/a | **no text** | not cleared |

---

## 12. Self-check (random 10 sourced claims re-opened)

Re-opened on 2026-11-24 by a second fetch of each source and a text match of the quoted phrase or licence line.

| claim | check | result |
| --- | --- | --- |
| 2 | "ghosting and structure inconsistency are the most" and "local variance of optical flow field" both present in the ICCV 2017 PDF | confirmed |
| 3 | "often produce conflicting or reversed rankings" in SI-FID PDF | confirmed |
| 4 | "explicit tolerance to texture resampling" on the DISTS arXiv page | confirmed |
| 9 | "about 1.5 times larger" in the AnimeRun PDF | confirmed |
| 11 | "BSD 3-Clause License" at the RAFT LICENSE URL | confirmed |
| 15 | "is not trained to ignore" in the DreamBooth PDF | confirmed |
| 18 | "NONCOMMERCIAL RESEARCH USE ONLY" in the OpenPose LICENSE | confirmed |
| 21 | "supplies more flexibility than previous single-scale methods" in the MS-SSIM PDF | confirmed |
| 22 | Wilcoxon sentence present in the Europe PMC abstract record | confirmed |
| 24 | "Each group will appear exactly once in the test set" on the GroupKFold page | confirmed |

Not re-opened: Claims 19 and 20 (carried from Q10), Claims 1, 7, 8, 12, 13, 14, 16, 17, 23, 25-27 were read once this session. Limits of this check: it matches quoted wording only; it does not re-judge interpretation. Two caveats found while writing: the Human-Art figures are for sculptures (stated in Claim 16, not cartoons), and the smoothness-measure ranking is unverified (stated in Claim 14).
