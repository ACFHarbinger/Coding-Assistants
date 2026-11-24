# Topic 2 (`anime-stitcher-extractor`) - Round 2 research: Claude, Q10 (metrics beyond SSIM/LPIPS/DISTS, and visualization/analysis tools)

Date: 2026-11-24. Status: research notes, advisory. Nothing here is a repo rule; owner proposals are guidelines. No downloads, installs or code runs against external services. Pages were read with `curl`/WebFetch/WebSearch and `pdftotext`; where a figure comes from a web-search summary only (not a page I opened), it is marked "search snippet only". The protected filter files were not touched and no deny list is quoted.

Inputs read first: `owner-decisions.md` (registration licences allowed if terms are read and recorded; benchmark first; purpose = training frames for a character/style adapter), `round-1-plan.md`, `claude-review-summary.md`, Mistral Q8 (its position: human 0-4 ratings primary; SSIM/LPIPS/DISTS diagnostic only; DISTS tolerates misalignment; SI-FID reports reversed rankings). Dashboard facts (read only): `dashboard/package.json` has only `react`, `react-dom`, `@tauri-apps/api` as runtime dependencies. `Review.tsx` (1250 lines) has a viewer with Fit / 1:1 / `+`/`-` / Ctrl+wheel zoom, a "Compare with another clip" select for videos, verdicts and notes. `Editor.tsx` (186 lines) shows one `<img>` preview with natural dimensions and crop presets. Neither has a pixel readout, a diff view or a layered overlay.

Claim format: **Claim N** - statement. Source URL | title | date | quote or figure (<= 2 sentences, read on that page) | confidence | evidence level | design/sample | licence (read from licence text) and commercial implication.

---

## 1. Summary (top findings)

1. No anime-specific, validated line-art or flat-colour *quality* metric with human-correlation evidence was found. What exists is (a) generic metrics with documented blind spots that matter on flat shading (SSIM, FVD, tOF-with-flow), and (b) task-specific distances used by anime papers (Chamfer distance on binarised lines in AnimeInbet), which are measurements, not validated quality scores. Recommendation: use them as *diagnostic readouts next to the owner's 0-4 rating*, never as a gate.
2. Cheap, explainable metrics that suit flat cels and can be computed in-house with BSD/MIT libraries: GMSD (gradient magnitude), CIEDE2000 colour difference (scikit-image), Chamfer distance between binarised line maps, and difference heatmaps. FLIP (BSD-3) is the one ready-made *error-map* generator found, but it is designed for rendered images, not anime.
3. For identity: DINO-style self-supervised embeddings are what DreamBooth chose over CLIP-I, with a stated reason; DINOv2 code and weights are Apache-2.0 (text read). A purpose-built anime character embedding (CCIP, via `imgutils`) exists, but its weights carry only a Hugging Face `openrail` tag and no licence file in the repo, so it is **not cleared** until the RAIL text is read.
4. Tool verdicts: embeddable and commercial-safe (all read from licence text): pixelmatch (ISC), odiff (MIT), react-compare-slider (MIT), img-comparison-slider (MIT), OpenSeadragon (BSD-3), napari (BSD-3), FiftyOne (Apache-2.0), Rerun (MIT or Apache-2.0), ImageMagick (own permissive licence). Not embeddable in a closed tool: tev (GPL-3.0), Fiji distribution (GPL-3.0 in its repo licence file). ImageJ core is public domain per its licence file. pyiqa/IQA-PyTorch is PolyForm Noncommercial (text read) - confirmed unusable.
5. Recommended Inspect view v1: hand-built canvas viewer (no new heavy dependency) with pixel readout, linked zoom, swipe/blink compare, and a layer list fed by PNG stage outputs plus a JSON metrics file written by the pipeline. Section 6.

---

## 2. (a) Metrics and their failure modes

### 2.1 Structure, edges, gradients

- **Claim 1 - SSIM misbehaves on flat dark and near-flat regions.**
  - Source: https://arxiv.org/abs/2006.13846 | "Understanding SSIM" (Nilsson, Akenine-Moller) | 2020-06-24 | "the third row compares a black image to a nearly-black (2/255) image ... MSSIM values are low, indicating that the images are not similar, when, in fact, it is difficult to see any difference between the two." The abstract also says SSIM "can generate results ... that are unexpected, sometimes undefined, and nonintuitive."
  - Relevance (my inference, not stated by the paper): flat black ink fills and flat dark hair are exactly this regime.
  - Confidence: high for the quote; medium for the anime inference. Evidence: preprint (full text read via pdftotext). Design: analytic plus synthetic test images, no human study read.
  - Licence: not software; n/a.
- **Claim 2 - GMSD (gradient magnitude similarity deviation) is a cheap full-reference edge-based metric.**
  - Source: https://arxiv.org/abs/1308.3052 | "Gradient Magnitude Similarity Deviation: A Highly Efficient Perceptual Image Quality Index" | 2013-08-14 | "the pixel-wise gradient magnitude similarity (GMS) ... combined with a novel pooling strategy the standard deviation of the GMS map can predict accurately perceptual image quality." It also says GMSD is "much faster than most state-of-the-art IQA methods".
  - Confidence: high for existence/definition; low for anime performance (abstract read only; no anime evaluation found). Evidence: peer-reviewed (IEEE TIP, journal not re-verified on the page; arXiv abstract read). Design: not read.
  - Licence: the algorithm is a formula; no code licence read. Could be reimplemented in about 10 lines; I did not verify a reference-code licence.
- **Claim 3 - Edge-F-score style evaluation exists for learned edge maps (HED), measured against human-drawn natural-image contours, not anime.**
  - Source: https://arxiv.org/abs/1504.06375 | "Holistically-Nested Edge Detection" | 2015-04-24 | "We significantly advance the state-of-the-art on the BSD500 dataset (ODS F-score of .782)".
  - Consequence: ODS F-score on BSDS is a tolerance-matched precision/recall of edge pixels; it needs a reference edge map. For our case the "reference" would be a ground-truth line map from the synthetic benchmark. HED weights are trained on photographs; behaviour on cel line art was not found in any source I opened.
  - Confidence: high (figure), low (anime fit). Evidence: peer-reviewed (ICCV 2015 per my knowledge; not re-verified on the page); read as arXiv abstract.
  - Licence: not checked (original HED Caffe model licence unread).
- **Claim 4 - AnimeInbet evaluates line-art output with Chamfer distance on binarised lines, and argues pixel-based interpolation blurs line structure.**
  - Source: https://arxiv.org/abs/2309.16643 | "Deep Geometrized Cartoon Line Inbetweening" (ICCV 2023) | 2023-09-28 | Text read via pdftotext: Table 2 caption "Quantitative evaluations ... using Chamfer Distance (reported in units of x10^-5, with lower values indicating better performance)"; formula "CD(It, ItGT) = 1/(HW) sum_d (It DT(ItGT) + ItGT DT(It))", where It and ItGT are "predicted binary lines".
  - Meaning: CD here is a distance-transform symmetric distance between two binary line maps, so it penalises missing and spurious line pixels by distance, and is tolerant to 1-2 px jitter. It was used to compare methods on a synthetic 3D-rendered line dataset (MixamoLine240), not validated against human ratings in what I read.
  - Confidence: high (quote/formula), medium (interpretation of the formula). Evidence: peer-reviewed conference paper. Design: benchmark on a rendered dataset; I did not extract sample sizes beyond the dataset name.
  - Licence (search snippet only, **not read from licence text**): the search tool reported the dataset as CC BY-NC-SA 4.0 and the code as non-commercial. Treat the AnimeInbet code and data as unusable until the LICENSE files are read. The CD formula itself is a standard distance-transform metric and can be reimplemented with SciPy `distance_transform_edt` (SciPy BSD-3 per Round 1 summary).
- **Claim 5 - Colour difference for flat fills: CIEDE2000 is available in scikit-image.**
  - Source: https://scikit-image.org/docs/stable/api/skimage.color.html | skimage.color API | page read 2026-11-24 | "deltaE_ciede2000 ... Color difference as given by the CIEDE 2000 standard."
  - Use: per-region mean delta-E between a flat fill in an extracted frame and the same fill in the reference palette; a palette/histogram distance (for example comparing k-means palettes) is my suggestion, **no validation study found** for anime.
  - Confidence: high (function exists), low (palette-distance usefulness untested). Evidence: official docs.
  - Licence: scikit-image BSD-3 (per the Round 1 review summary; its licence text was not re-read here). Commercial OK.
- **Claim 6 - FLIP produces per-pixel error maps with a reference implementation (BSD-3, pip wheel under 0.5 MB).**
  - Source: https://github.com/NVlabs/flip (README) | "FLIP: A Tool for Visualizing and Communicating Errors in Rendered Images (v1.7)" | README read 2026-11-24; repo last push 2026-10-13 | quote: title line above; README notes "since v1.6, the Python version of FLIP can now be installed via `pip install flip-evaluator`". PyPI JSON: `flip-evaluator` 1.7 uploaded 2025-11-07, wheels about 0.2-0.4 MB, no declared dependencies.
  - Limits: designed for rendered images viewed at a given pixels-per-degree; no anime evidence found. Useful as a ready heatmap generator, not as a quality score for line art.
  - Confidence: high (facts), low (fit to anime). Evidence: README + PyPI metadata.
  - Licence (read from `LICENSE`): "BSD 3-Clause License Copyright (c) 2020-2025, NVIDIA CORPORATION & AFFILIATES" with the usual redistribution conditions. Commercial use allowed, keep notice. GitHub's API reported "NOASSERTION" because of the file layout; the text itself is BSD-3.

### 2.2 Temporal consistency for animation/video

- **Claim 7 - Warping error is the standard flow-based temporal-stability measure, but it depends on an optical-flow estimate and an occlusion mask.**
  - Source: https://arxiv.org/abs/1808.00449 | "Learning Blind Video Temporal Consistency" (Lai et al., ECCV 2018) | 2018-08-01 | text read: "We measure the temporal stability of a video based on the flow warping error between two frames"; the method uses a visibility mask "calculated from the warping error between input frames".
  - Failure mode (my inference): on flat cels the flow field inside a flat region is unconstrained, so warping error there reports nothing; that matches the open Round 1 disagreement on optical flow for flat cels. No source I opened measures this on anime.
  - Confidence: high (definition), low (anime failure inference). Evidence: peer-reviewed. Design: evaluated on photo/video tasks with a user study (size not extracted).
  - Licence: paper; n/a.
- **Claim 8 - tOF and tLP (TecoGAN) compare the motion/perceptual change of the output against the reference's own change, which avoids rewarding blur.**
  - Source: https://arxiv.org/abs/1811.09393 | "Learning Temporal Coherence via Self-Supervision for GAN-based Video Generation" | 2018-11-23 (ACM TOG 39(4), 2020) | text: "tOF = || OF(b_{t-1}, b_t) - OF(g_{t-1}, g_t) ||_1" and tLP uses LPIPS on consecutive frames; "traditional temporal metrics ... can be easily deceived by very blurry results"; OF is "the Farneback [2003] algorithm".
  - Limits: needs a *reference video*; uses classical Farneback flow, so inherits Claim 7's flat-region weakness; reported on Vid4 natural video (500 images per the table caption), not anime.
  - Confidence: high. Evidence: peer-reviewed (TOG), with user study confirming rankings per the abstract (the abstract I read says "A series of user studies confirm the rankings"; study size not extracted).
  - Licence: paper; n/a. (Metric code licence not read.)
- **Claim 9 - FVD is biased toward per-frame quality, so it is a weak check of motion.**
  - Source: https://arxiv.org/abs/2404.12391 | "On the Content Bias in Frechet Video Distance" | 2024-04-18 | "the FVD increases only slightly with large temporal corruption" and FVD "bias towards the quality of individual frames".
  - Disagreement kept: the same paper reports that FVD with features from "recent large-scale self-supervised video models is less biased toward image quality", so FVD is not useless, only the original feature extractor is.
  - Original definition: https://arxiv.org/abs/1812.01717 | "Towards Accurate Generative Models of Video: A New Metric & Challenges" | 2018-12-03 | "we propose Frechet Video Distance (FVD), a new metric for generative models of video". FVD compares *distributions* of many videos, so it is unsuited to scoring one stitched clip or one extraction.
  - Confidence: high. Evidence: preprints (CVPR 2024 venue for the content-bias paper is from my memory, not verified on the page). Design: controlled corruption study; sampling counts not extracted.
  - Licence: papers; n/a.
- **Claim 10 - Video-generation metrics were not tested on hand-drawn limited animation (on-model "boil" or held frames) in anything I opened.** Reported under "What could not be found".

### 2.3 Identity and feature similarity

- **Claim 11 - DreamBooth prefers DINO over CLIP-I for subject identity, with a reason.**
  - Source: https://arxiv.org/abs/2208.12242 | "DreamBooth" | 2022-08-25 | text read: CLIP-I "is not constructed to distinguish between different subjects that could have highly similar text descriptions (e.g. two different yellow clocks)"; DINO is "our preferred metric ... DINO is not trained to ignore differences between subjects of the same class."
  - Failure mode for anime (inference): all characters share a class ("anime girl"), and CLIP-style semantic embeddings are likely to treat two different characters in one art style as close; DINO's per-subject sensitivity is generic, not anime-trained. Both untested on anime in what I read.
  - Confidence: high (quote), low (anime). Evidence: peer-reviewed (CVPR 2023). Design: not extracted.
  - Licence: paper; n/a.
- **Claim 12 - DINOv2 code and weights are Apache-2.0; commercial use OK.**
  - Source: https://raw.githubusercontent.com/facebookresearch/dinov2/main/README.md | README | repo last push 2026-11-05 | "DINOv2 code and model weights are released under the Apache License 2.0." The model card says "License: Apache License 2.0".
  - Warning: the same README states the separate X-ray DINO weights are under "FAIR Noncommercial Research License"; do not mix them up. DINOv3 has a custom licence (Round 1 summary), unread here.
  - Confidence: high. Evidence: README plus licence file (Apache-2.0 header text read via the GitHub licence API).
- **Claim 13 - OpenAI CLIP code is MIT; the licence file does not separately address weights.**
  - Source: https://github.com/openai/CLIP/blob/main/LICENSE (text read via GitHub licence API) | "MIT License Copyright (c) 2021 OpenAI Permission is hereby granted, free of charge ...". I did not read a weights-specific licence.
  - Confidence: high for code, low for weights. Evidence: licence file.
- **Claim 14 - DreamSim is an MIT-coded learned perceptual metric that targets mid-level layout/pose/semantics, not line-level detail.**
  - Source: https://arxiv.org/abs/2306.09344 | "DreamSim" | 2023-06-15 | "popular perceptual metrics fall short" on its data; its metric "focuses heavily on foreground objects and semantic content while also being sensitive to color and layout." Code licence: "MIT License Copyright (c) 2023 Shobhita Sundaram..." (GitHub licence API; last push 2025-11-24).
  - Limits: trained on synthetic image pairs from text-to-image models; no anime evaluation found. Weights licence not read.
  - Confidence: high (quotes), low (fit). Evidence: peer-reviewed (NeurIPS 2023, from memory; unverified on page).
- **Claim 15 - CCIP (imgutils) is a purpose-built anime character-identity embedding, single-character images only; weights licence is unresolved.**
  - Source: https://huggingface.co/deepghs/ccip/raw/main/README.md | model card | HF `lastModified` 2024-09-09 | "CCIP(Contrastive Anime Character Image Pre-Training) is a model to calculuate the visual similarity between anime characters in two images. (limited to images containing only a single anime character)". Training data listed in card metadata: datasets `deepghs/character_similarity` and `deepghs/character_index`.
  - Licence: the card's front matter says `license: openrail`; the repo file list (from the HF API) contains only the README and checkpoint files, **no licence text file**. Library `imgutils`: "MIT License Copyright (c) 2023 DeepGHS" (GitHub licence API), latest release v0.19.0 on 2025-09-10, last push 2025-10-11 (slower maintenance than others here), PyPI wheel 0.5 MB with 69 declared dependencies.
  - Verdict: library OK for commercial use (MIT); weights NOT cleared because I could not read an OpenRAIL text attached to them (OpenRAIL licences normally add use-based restrictions; I did not read this one). Owner rule applies: read the terms first. Also unknown: whether the training images (scraped community art) raise provenance questions for a shipped game; not investigated.
  - Confidence: high (model card quote), medium (licence reading). Evidence: model card/README.
- **Claim 16 - Random anime crops are often near-monochromatic, so crop-based or patch-based metrics see "empty" regions.**
  - Source: https://arxiv.org/abs/2403.01598 | APISR (anime super-resolution) | 2024-03 | text read: "If we randomly crop a patch from an anime image, there is a high probability that it is a monochromatic area signifying a lack of information."
  - Implication: any patch-statistics metric (LPIPS tiles, patch FID, no-reference IQA like HyperIQA/BRISQUE which that paper compares) is dominated by flat regions; weight by edge density or compute on line/mask regions.
  - Confidence: medium (one paper, claim is an observation not a measurement I read the numbers for). Evidence: peer-reviewed or preprint (venue unverified).
- **Claim 17 - pyiqa / IQA-PyTorch (the common "all metrics in one package") is PolyForm Noncommercial; confirmed from the licence text.**
  - Source: https://github.com/chaofengc/IQA-PyTorch/blob/main/LICENSE (GitHub licence API; v0.1.16 released 2026-07-08) | "IQA-PyTorch Copyright (c) 2022 Chaofeng Chen Required Notice ... # PolyForm Noncommercial License 1.0.0".
  - Verdict: must not ship in the game or a commercial product pipeline; for offline research-only analysis it still raises the question of whether a commercial company's internal use counts as noncommercial, which I did not resolve - avoid. Re-implement individual metrics from their papers or use their own permissive reference code.
  - Confidence: high. Evidence: licence text.

---

## 3. (b) Visualization and analysis tools

Rows give: licence read from text | latest release or last push (GitHub API/PyPI/npm, read 2026-11-24) | footprint | fit with Tauri + React.

- **Claim 18 - pixelmatch (JS): ISC, v8.0.0 released 2026-10-06; tiny; runs in the browser on raw typed arrays.**
  - Source: https://github.com/mapbox/pixelmatch (README) | "A small, simple and fast JavaScript pixel-level image comparison library ... It's just a few hundred lines of code, has no dependencies" - note npm lists one dependency (`pngjs`, for the CLI). npm unpacked size 36,795 bytes.
  - Licence (text read): "ISC License Copyright (c) 2025, Mapbox ... Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted". Commercial OK with notice.
  - Fit: excellent for a diff overlay in a canvas (anti-aliased pixel detection and a perceptual colour difference named in README: Oklab-based and HyAB per the README). Caveat: it is a pass/fail pixel counter with a threshold, not a quality score; on anime the anti-aliasing detector may hide real 1-px line shifts (inference).
  - Confidence: high. Evidence: README, licence file, npm metadata.
- **Claim 19 - odiff: MIT, v4.5.0 released 2026-07-23 (last push 2026-10-13); native binary (Zig, SIMD); npm package is 41,950 bytes of wrapper.**
  - Source: https://github.com/dmtrKovalenko/odiff (README) | "The fastest* (one-thread) pixel-by-pixel image difference tool in the world." and "Originally written in OCaml, currently in Zig with SIMD optimizations for SSE2, AVX2, AVX512, and NEON."
  - Licence (text read): "MIT License Copyright (c) 2021 Dmitriy Kovalenko". Commercial OK.
  - Fit: a CLI sidecar for Tauri (`externalBin`) producing a diff PNG; "fastest" is the author's own claim, not independently verified.
  - Confidence: high (facts), low (speed claim). Evidence: README, npm.
- **Claim 20 - ImageMagick `compare`: free for commercial use under its own licence; metrics are built in.**
  - Source: https://raw.githubusercontent.com/ImageMagick/ImageMagick/main/LICENSE | ImageMagick License | release 7.1.2-36 on 2026-11-16 | "It allows you to: freely download and use ImageMagick software, in whole or in part, for personal, company internal, or commercial purposes". It requires "clear attribution to ImageMagick Studio LLC for any distributions that include ImageMagick software" and does not require you to publish source.
  - Not verified: the exact list of `compare -metric` options (the compare documentation page redirected and returned no text in my fetch).
  - Fit: external subprocess or already in many pipelines; fine for batch diff PNGs. Footprint is a system install, not an npm package.
  - Confidence: high (licence), low (metric list). Evidence: licence text.
- **Claim 21 - react-compare-slider: MIT, v4.0.0 (2026-03-20), no dependencies, 154,693 bytes unpacked; drop-in for swipe compare.**
  - Source: https://github.com/nerdyman/react-compare-slider (README) | "Supports responsive images and any other React components (`picture`, `video`, `canvas`, ..." (list cut at that point in my read; the sentence continues).
  - Licence (text read): "Copyright 2019 nerdyman Permission is hereby granted, free of charge ..." (MIT). Commercial OK.
  - Fit: good in principle; **peer-dependency range with React 19 not checked.** Does it sync zoom/pan across the two sides? Not found in what I read; plan custom zoom.
  - Confidence: high (licence/size), medium (fit). Evidence: README, npm, licence file.
- **Claim 22 - img-comparison-slider: MIT web component, v8.0.7 (2026-01-29), 52,272 bytes unpacked, no dependencies.**
  - Source: https://github.com/sneas/img-comparison-slider (licence text "MIT License Copyright (c) 2019 Dmytro Snisarenko ..."). README phrases did not match my search, so I only claim what npm metadata shows.
  - Fit: framework-neutral alternative to Claim 21.
  - Confidence: medium. Evidence: npm metadata plus licence file.
- **Claim 23 - OpenSeadragon: BSD-3-Clause, v6.1.1 (2026-09-09), 5.8 MB unpacked, pure JavaScript zoomable image viewer.**
  - Source: https://github.com/openseadragon/openseadragon (README) | "An open-source, web-based viewer for zoomable images, implemented in pure JavaScript." Licence text: "Copyright (C) 2009 CodePlex Foundation Copyright (C) 2010-2025 OpenSeadragon contributors Redistribution and use in source and binary forms ..." (BSD-3 style).
  - Fit: strong for huge stitched panoramas (tiled deep zoom, multiple linked viewers are a known pattern but I did not verify it in the docs). Overkill for single frames; 5.8 MB unpacked is large relative to the rest.
  - Confidence: high (facts), medium (fit). Evidence: README/npm/licence.
- **Claim 24 - napari: BSD-3-Clause, v0.10.0 (2026-10-30), a Python Qt multi-dimensional viewer with layers; heavy.**
  - Source: https://github.com/napari/napari (README) | "multi-dimensional image viewer for python". PyPI: wheel 3.8 MB, `requires_dist` lists 127 entries (includes optional extras, so the true install is smaller but still pulls Qt and scientific Python).
  - Licence (text read): "BSD 3-Clause License Copyright (c) 2018, Napari ...". Commercial OK.
  - Fit: a separate desktop app, not embeddable in a Tauri WebView. Its layer model (image, labels, points, vectors, per-layer opacity and blending) is the right mental model for the Inspect view and is useful as a *developer-side* tool in the Python environment. (Layer types come from my background knowledge; the README text I read confirms only the one-line description.)
  - Confidence: high (licence/versions), medium (capabilities). Evidence: README, PyPI, licence.
- **Claim 25 - FiftyOne: Apache-2.0, v1.22.1 (2026-09-29), 24 MB wheel; dataset/model evaluation app with a browser UI.**
  - Source: https://github.com/voxel51/fiftyone (README) | "The open-source tool for building high-quality datasets and computer vision models" and "visualize and label your data, evaluate your models". PyPI: wheel 24.0 MB, 52 declared dependencies.
  - Licence (text read): standard Apache License 2.0 header. Commercial OK, keep notices. README steers enterprise users toward a paid platform; the open-source core is Apache.
  - Fit: strong for browsing thousands of benchmark outputs with per-sample fields, but it runs a Python server plus MongoDB-backed app (MongoDB dependency from my background knowledge, not read here), and does not give a swipe compare. Use as optional dev tool, not embedded.
  - Confidence: high (licence/size), medium (architecture). Evidence: README, PyPI, licence.
- **Claim 26 - Rerun: MIT or Apache-2.0 (dual), 0.43.2 (2026-11-13); 175 MB Linux wheel; includes a web viewer package.**
  - Source: https://github.com/rerun-io/rerun (README) | "Rerun is built to help you understand and improve complex processes that include rich multimodal data, like 2D, 3D, text, time series, tensors, etc." PyPI `rerun-sdk` wheel for manylinux x86_64 about 175.0 MB; npm `@rerun-io/web-viewer-react` 0.43.2 (MIT, 13,139 bytes unpacked wrapper, published 2026-11-13).
  - Licence (text read): `LICENSE-APACHE` (Apache 2.0) and `LICENSE-MIT` ("Permission is hereby granted, free of charge ... to use, copy, modify, merge, publish, distribute, sublicense, and/or sell"). Commercial OK.
  - Fit: strong for time-scrubbing intermediate outputs (images, tensors, scalar plots per frame); frequent breaking releases (every ~2-3 weeks per the version list I saw) and the large wheel make it a dev tool, not a bundled dashboard dependency. Whether its web viewer can open in a Tauri WebView and whether it offers a swipe compare: **not verified**.
  - Confidence: high (licence/size), low (embedding). Evidence: README, PyPI/npm metadata, licence files.
- **Claim 27 - tev is a good standalone image-compare viewer but GPL-3.0, so it cannot be embedded in a closed tool.**
  - Source: https://github.com/Tom94/tev (README) | "tev - The EDR Viewer ... High dynamic range (HDR) image viewer for people who care about colors." v2.14.0 released 2026-08-23. Licence text read: "GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007".
  - Fit: fine as a separate developer-run application (running a GPL tool does not infect your own code); not as a linked or bundled component. Whether it offers difference modes and metric readouts: the README line I read did not list them; from background knowledge it does, **unverified**.
  - Confidence: high (licence), low (features). Evidence: README, licence text.
- **Claim 28 - ImageJ core is public domain; the Fiji distribution's repo carries GPL-3.0 and bundles many plugins with their own licences.**
  - Sources: https://github.com/imagej/ImageJ/blob/main/LICENSE.txt | "ImageJ was developed at the National Institutes of Health by an employee of the Federal Government ... this software is not subject to copyright protection and is in the public domain." https://github.com/fiji/fiji/blob/main/LICENSE.txt | "GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007". https://imagej.net/software/fiji/ | "Fiji is an image processing package - a 'batteries-included' distribution of ImageJ2, bundling a lot of plugins".
  - Fit: Fiji is the best off-the-shelf pixel inspector, line profiles, histograms and LUT-based heatmaps, run as a separate Java app by the owner. Not embeddable in Tauri. Release dates were not retrieved (GitHub API returned an error for these two repos).
  - Confidence: high (licence text), low (maintenance dates: not found). Evidence: licence text, official docs.
- **Claim 29 - scikit-image registration exposes masked phase correlation and two flow methods that are directly visualisable.**
  - Source: https://scikit-image.org/docs/stable/api/skimage.registration.html | skimage.registration | page read 2026-11-24 | signature shows `phase_cross_correlation(reference_image, moving_image, *, upsample_factor=1, space='real', disambiguate=False, reference_mask=None, moving_mask=None, overlap_ratio=0.3, normalization='phase')` and lists `optical_flow_ilk` and `optical_flow_tvl1`.
  - Use: these are the intermediate outputs to dump (shift, error, mask, flow field). I could not read whether the correlation *surface* itself is returned; the pipeline would have to compute it (FFT code) to export it as an image. OpenCV `phaseCorrelate` documentation page returned no readable text, so its "response" output is **not verified**.
  - Confidence: high (signature), low (surface export). Evidence: official docs.

---

## 4. Licence verdict table (this question only)

| item | licence read from text | code | weights/data | verdict for a shipped commercial game and its tooling |
| --- | --- | --- | --- | --- |
| pixelmatch | ISC (text read) | yes | n/a | usable, embed |
| odiff | MIT (text read) | yes | n/a | usable, sidecar |
| react-compare-slider | MIT (text read) | yes | n/a | usable, embed |
| img-comparison-slider | MIT (text read) | yes | n/a | usable, embed |
| OpenSeadragon | BSD-3 style (text read) | yes | n/a | usable, embed (5.8 MB) |
| napari | BSD-3 (text read) | yes | n/a | usable as dev tool |
| FiftyOne | Apache-2.0 (text read) | yes | n/a | usable as dev tool |
| Rerun | MIT/Apache-2.0 (text read) | yes | n/a | usable; dev tool |
| ImageMagick | ImageMagick License (text read; commercial use stated) | yes | n/a | usable with attribution |
| FLIP | BSD-3 (text read) | yes | n/a | usable |
| DINOv2 | Apache-2.0 (README and model card read) | yes | yes | usable |
| CLIP | MIT code (text read); weights not separately read | yes | unread | code usable; weights need a read |
| DreamSim | MIT code (text read) | yes | unread | code usable; weights need a read |
| imgutils + CCIP | MIT library (text read); weights `openrail` tag only, no text | yes | **no text** | library usable; CCIP weights NOT cleared |
| tev | GPL-3.0 (text read) | yes | n/a | external viewer only |
| Fiji (repo) | GPL-3.0 (text read) | yes | n/a | external only; ImageJ core public domain |
| pyiqa / IQA-PyTorch | PolyForm Noncommercial 1.0.0 (text read) | yes | n/a | not usable |
| AnimeInbet | not read (search snippet says non-commercial) | ? | ? | unusable until read |

---

## 5. Disagreements and open tensions (both sides kept)

- Learned metrics vs simple metrics: DreamSim/CLIP/DINO capture semantics and identity but are not trained on flat cels (Claims 11, 14); GMSD/Chamfer/CIEDE2000 are transparent and fit flat art but have no anime human-correlation evidence found (Claims 2, 4, 5). Both sides lack a validating study; the owner's 0-4 ratings are the only local ground truth (Mistral Q8, Round 1 summary).
- FVD: biased toward frame quality (Claim 9) yet a self-supervised-feature variant reduces the bias; either way it needs many videos, so it is not a per-clip tool.
- Flow-based temporal metrics (Claims 7-8): standard in the literature, but their reliance on flow on flat regions is an unresolved risk here; Gemini-B's anti-flow position (Round 1 summary) and the literature's use of flow are both unproven on anime.
- pixelmatch/odiff pass-fail diffs vs perceptual heatmaps (FLIP): the first are deterministic and cheap, the second are closer to human visibility but are tuned for rendered images.
- Reuse vs build: napari/FiftyOne/Rerun give a lot for free but add large Python or WASM footprints and do not integrate with the Tauri Review screen; a small custom canvas viewer costs build time but fits the existing stack.

## 6. (c) Minimal design proposal: dashboard "Inspect" view (not code)

Principle: the pipeline writes *named stage images and a metrics JSON*; the dashboard only displays them. This keeps all heavy analysis in Python and keeps the dashboard's dependency list nearly unchanged (it currently has only React and the Tauri API).

Data contract (proposal): per run a folder with `stages/<NN>-<name>.png` (input frame, mask, edge map, flow rendered to colour plus raw float as 16-bit or `.npy`, phase-correlation surface rendered to PNG with the peak coordinates in JSON, alignment overlay, diff heatmap) and `metrics.json` (per image pair: name, value, direction "lower is better", and which pair it refers to). Reuse the existing Review verdict model so a rating can be stored beside the metrics.

Feature order:
1. **Single-image viewer with pixel readout** (the Review viewer already has zoom 1:1/Fit): on hover show x,y, RGBA and hex, and CIELAB; click to pin; nearest-neighbour rendering at zoom above 100% (`image-rendering: pixelated`). Built from: a hidden `<canvas>` and `getImageData`; no library.
2. **Compare two images**: swipe slider, side-by-side and blink (toggle) with *linked* pan/zoom. Built from: a custom shared transform; react-compare-slider (MIT) only if its zoom behaviour is acceptable (unverified), else about 100 lines of custom code.
3. **Layer list for intermediates**: toggle visibility and opacity of stage PNGs over the base frame (mask, edges, alignment overlay), napari's layer model as the template.
4. **Diff and heatmap**: a computed diff layer with a colour ramp and a threshold slider. Browser-side with pixelmatch (ISC) for a quick overlay, or pipeline-side with FLIP/ImageMagick/odiff for the saved artefact. Mark clearly that colour = size of difference, not "quality".
5. **Metrics panel** beside the viewer: a table of the numbers from `metrics.json` for the two selected images, with the owner's 0-4 rating field next to it, so the owner can see when a metric disagrees with their eye.
6. **Later**: histogram/palette view, line-profile through the pixel inspector, CCIP/DINO identity score column (only after licences are cleared), and a gallery over many runs (FiftyOne as a *separate* optional tool rather than an embedded one).

What not to build first: video flow viewers, correlation-surface 3D plots, or an embedded Rerun.

## 7. What could not be found

- Any peer-reviewed or preprint study that validates a line-art, flat-colour or hair-strand quality metric against human ratings on anime.
- Any evaluation of warping error, tOF or FVD on hand-drawn limited animation, or on how flow behaves inside flat cels.
- The CCIP weights' licence text; the waifuc "limitations of CCIP" section (the page loaded but I did not extract the limitations text).
- The AnimeInbet code and dataset licence texts (only a search snippet).
- Release dates for ImageJ and Fiji; the ImageMagick `compare` documentation page; the OpenCV `phaseCorrelate` documentation (fetch returned no usable text).
- Whether react-compare-slider supports React 19 and linked zoom; whether Rerun's web viewer works inside Tauri; tev's metric/diff feature list from its README.
- Weights licences for CLIP and DreamSim; the HED model licence; a GMSD reference-code licence.
- A colour-wheel convention reference for flow visualisation (Middlebury) was not opened.

## 8. Self-check

Re-opened 10 claims (1, 4, 7, 9, 12, 15, 17, 19, 24, 26) on 2026-11-24 and re-matched the quoted text or figure against the source:

| claim | check | result |
| --- | --- | --- |
| 1 | "nearly-black (2/255)" text present in Understanding SSIM full text | confirmed |
| 4 | "binary lines" and "Chamfer Distance (reported" in AnimeInbet text | confirmed |
| 7 | "flow warping error between two frames" in Lai et al. text | confirmed |
| 9 | "increases only slightly with large temporal corruption" on arXiv page | confirmed |
| 12 | "code and model weights are released under the Apache License 2.0" in DINOv2 README | confirmed |
| 15 | CCIP card quote present; HF API still shows a licence tag only, no licence file | confirmed |
| 17 | PolyForm Noncommercial License 1.0.0 header in LICENSE | confirmed |
| 19 | "Zig with SIMD optimizations" in odiff README; release v4.5.0, 2026-07-23 | confirmed |
| 24 | napari 0.10.0 on PyPI, 127 requires_dist entries | confirmed |
| 26 | npm @rerun-io/web-viewer-react MIT, 13,139 bytes unpacked | confirmed |

Two wording fixes were made after the check: removed an unverified sample-size figure from Claim 11 and softened the React 19 wording in Claim 21. Claims marked "from memory" or "search snippet only" were not re-opened.
