# Review of round-1-research-mistral.md (hostile fact-check)

Reviewer: Claude (Fernandes's), 2026-11-24. Scope: Q8 metrics and benchmark design, Q9 Image-Toolkit (ITK) reuse table, secondary licence claims. Repo claims were checked in `/home/pkhunter/Repositories/Repo/Image-Toolkit` and Rogue Play; web claims via GitHub licence API, arXiv HTML, publisher pages. The file mentions no filter deny list; none is restated here.

## Claim table (32 claims)

| # | Claim | Source checked | Verdict | Note |
|---|---|---|---|---|
| 1 | synthetic.py = 391 lines | `wc -l` | VERIFIED | |
| 2 | Critical Eval numbers: 10/45/41/1, 97 tests, GT-SSIM 0.6526 vs 0.6934, seam 25.77 vs 4.21 (6.1x), dy_cv>=0.5 = -13.2%, ghosting_siqe 36.21 vs 72.34 | Critical Evaluation report lines 246, 160 | VERIFIED | Report lists order 10/41/45/1; file's order is just reordered. |
| 3 | 387 flags / 104 gates | report lines 19, 139, 244 | VERIFIED (as report figures) | 387 and 30,640 lines refer to the old `backend/src/animation/` layout; the file discloses this in its gap 9. |
| 4 | middleware/src/stitching = 28,814 lines, 141 ASP_ flags | `cat *.py \| wc -l`, grep | VERIFIED | 28,814 exact; 141 unique `ASP_*` tokens (143 across all of middleware/src). |
| 5 | "96 test files / 20,077 lines" | find test*.py matching "stitch" | PARTLY | I count 91 files / 20,455 lines with a path filter. Scope definition differs; not material. |
| 6 | `_gt_verdict` logic, 1.03 margin, human veto one-directional and never fired | bench_anime_stitch.py 697-725, 2235-2262 | VERIFIED | `avg_mllm_overall: null` also in report line 131. |
| 7 | fair_gt.py quote "30 px crop ... doubled collar", version 2 | fair_gt.py lines 4-5, 19 | VERIFIED | |
| 8 | line_art_fracture docstring rho +0.320, p 0.0014, 97 cases | anime_metrics.py 13, 93-94 | VERIFIED | Internal docstring, not peer-reviewed; the file labels it as internal. |
| 9 | C++ 4,322 lines, 39 pybind defs, 372-line CMakeLists, CMake 3.18, C++17, OpenCV 4.6, FetchContent, OpenMP, .so 2.39 MB cp311 | wc, grep CMakeLists, ls | VERIFIED | Per-file counts (520, 537, ...) also match. |
| 10 | RP venv Python 3.12/3.14 | .venv/bin/python3.12, pycache names | VERIFIED | |
| 11 | ITK/LICENSE 758 lines, dual AGPL-3.0 / paid, "Copyright (c) 2026 ACFHarbinger"; RP LICENSE same model | head of both LICENSE files | VERIFIED | Both carry the same copyright holder. |
| 12 | RP `db.py:38` MEDIA_TYPES, migrate.py columns, import_folder.py:122 8-bit constraint, 561 lines; Editor.tsx 186 lines | sed/wc | VERIFIED | |
| 13 | Lockfile PySceneDetect URL typo `BreakingTheLoops`; sha256 null | pipeline.lock.json 106-115 | VERIFIED | Lines match exactly. |
| 14 | Overmix GPL-3.0 | GitHub licence API (spdx GPL-3.0); ITK report line 378 | VERIFIED | File called this unread; reviewer read it. Edit made. |
| 15 | DISTS repo MIT | licence API | VERIFIED | |
| 16 | DISTS abstract quote | arXiv 2004.07728 | PARTLY | Abstract says "translation and dilation", not "scaling". Fixed. Four authors and TPAMI 2021 correct. |
| 17 | LPIPS BSD-2-Clause | licence API | VERIFIED | Backbone-weight caveat is honestly flagged. |
| 18 | pyiqa PolyForm Noncommercial 1.0.0 | licence text via API | VERIFIED | API reports NOASSERTION/Other; the text is PolyForm NC 1.0.0. |
| 19 | SIQE repo has no LICENSE | repo page | VERIFIED (UI-level) | No licence in sidebar; README says reusable if cited, so "all-rights-reserved de facto" is a legal inference, not a read fact. |
| 20 | ISIQA 264 images / 6600 ratings; SIQE uses a Gaussian mixture model | project page; IEEE page unreachable | PARTLY | Project page: 264 images, 26 scenes, ~25 scores/image (6600 is inferred arithmetic); describes steerable-pyramid statistical features; GMM not mentioned there. IEEE TIP page not readable. |
| 21 | MLLM-as-Judge: ~70% agreement, 79.3% pair, Pearson 0.435 | arXiv HTML v3 | PARTLY | Quotes and 79.3% verified. 0.435 is the best score with a "Vision Exp" setting, and the paper elsewhere says 78%, so "much weaker" is fair but the text is internally inconsistent in the source. |
| 22 | SI-FID quote "inconsistent and even conflicting results ..." | arXiv 2404.13905 PDF text | UNSUPPORTED | Phrase absent. Actual text: "often produce conflicting or reversed rankings"; 14 participants, 160 images; NIQE/BRISQUE also compared. Replaced. |
| 23 | RDIStitcher: "Traditional metrics like PSNR or SSIM often fail to capture ..." | arXiv 2411.10309 HTML | UNSUPPORTED (quote) | Phrase not found; SIQS-Q / MICQS-Q / Qwen-VL-Max verified; PSNR/SSIM used as consistency metrics. Also the file says "v2 Nov 2024"; v2 is 7 Mar 2025 (v1 15 Nov 2024). Not edited (unsure of source wording). |
| 24 | CountQA quote | arXiv 2508.06585 | UNSUPPORTED (quote) | Phrases absent; abstract says "critical lack in ... object counting" and "performance declining as object counts rise". Replaced. HoloCount (2607.06420, 7 Jul 2026) and LinkTo-Anime (2506.02733, 395 sequences) exist. |
| 25 | PyAV #2270 "GPL wheel" | GitHub issue | PARTLY | Issue and flags exist (opened 2026-06-01). Omitted: maintainer says GPL is what they test with, not ship; issue closed, locked 2026-10-28. File asserted high-confidence GPL taint. Edited. |
| 26 | pyav-ffmpeg bundles FFmpeg 9.0.2 + x264/x265 | pyav-ffmpeg README | VERIFIED | README has no licence statement. |
| 27 | ITU BT.500 "At least 15 observers" | PDF text | VERIFIED | Same paragraph allows fewer for exploratory studies; added. |
| 28 | BiRefNet MIT (c) 2024 ZhengPeng; SAM2 Apache-2.0; SAM3 "SAM License" | licence API | VERIFIED | SAM3 is NOASSERTION/"SAM License", last updated 2025-11-19; commercial reading not verified (file admits). |
| 29 | Qwen2-VL-7B-Instruct Apache-2.0, arXiv 2409.12191 | HF model card | VERIFIED | |
| 30 | ToonOut 1,228 images, 95.3% to 99.5% pixel accuracy | arXiv 2509.06839 | VERIFIED | Self-reported on the authors' own dataset; preprint. |
| 31 | rembg #837 | issue | PARTLY | Maintainer said upstream U-2-Net is Apache-2.0 but provenance unconfirmed; file omitted that. Edited. |
| 32 | PySceneDetect BSD-3-Clause (c) 2014 Castellano; MANIQA Apache-2.0 | raw LICENSE, API | VERIFIED | |

Tally over the 32 rows: VERIFIED 23, PARTLY 6 (#5, 16, 20, 21, 25, 31), UNSUPPORTED 3 (#22, 23, 24). Additional UNREACHABLE: the Sci Rep 2025 quote in 8.2.3 (Nature page redirects to a login handshake) and the IEEE TIP page (unreadable). Heading says 24 claims; it is 32.

## Strongest findings
- Code-audit statements are accurate: every repo number checked (391, 28,814, 141 flags, 4,322 C++ lines, 39 exports, 372-line CMake, .so size and Python tag, 758-line LICENSE, 104 gates, Critical Evaluation figures, one-directional veto code) matched.
- Honest gaps list is genuine; Critical Evaluation figures are properly labelled as an internal report.
- Licence wall (AGPL-3.0/paid dual, same holder) is read from licence text.

## Weak / unsupported
- Three literature quotes (SI-FID, CountQA, RDIStitcher "Traditional metrics ...") were not in the cited papers; two were replaced. They are secondary support, not load-bearing for the veto design.
- PyAV GPL taint was stated as settled; the maintainer disputes it. The recommendation (FFmpeg CLI / LGPL build) still stands but the confidence should be medium.
- The "Confidence: high" on 8.2.1 mixes a verified peer-reviewed paper with unread IEEE text.
- SIQE "all-rights-reserved de facto" is inference; README grants reuse with citation, so a licence ask to the authors is cheap.
- No sample sizes given for the "human 0-4 ratings by >=15 raters": design is a proposal, but the BT.500 15-observer rule is for TV-quality tests, not necessarily for a 97-case coherence rating; the SI-FID study itself used 14.
- Disagreement preserved: the Critical Evaluation (SSIM nearly blind) and the file agree; no opposing view on VLM judging was sought beyond MLLM-as-Judge.

## Licence verdicts (read from licence text/API by reviewer)
ITK AGPL-3.0/paid dual: confirmed, clean-room only. Overmix GPL-3.0: confirmed. DISTS MIT, LPIPS BSD-2-Clause, BiRefNet MIT, SAM2 Apache-2.0, MANIQA Apache-2.0, PySceneDetect BSD-3-Clause, Qwen2-VL-7B Apache-2.0: confirmed. pyiqa PolyForm Noncommercial 1.0.0: confirmed, do not ship. SAM3 custom SAM License: confirmed custom; commercial terms unread. SIQE: no licence file found. PyAV wheel: disputed.

## Edits made to the reviewed file
1. Old: `(e.g., translation and scaling)` New: `(e.g., translation and dilation)`.
2. Old: SI-FID quote `"commonly used objective indicators always produce inconsistent and even conflicting results with subjective indicators", with a comparison of "Classical full-reference (FR) metrics ... (LPIPS, FID)" on stitched test sets;` New: Fig. 1 caption quote "often produce conflicting or reversed rankings", 14 participants, 160-image subset.
3. Old: CountQA quote `"current MLLMs can enumerate small quantities ... breaks down dramatically ..."` New: abstract wording "critical lack in a fundamental cognitive skill: object counting" / "performance declining as object counts rise" (best of 15 models 42.9%).
4. Old: `quote: "At least 15 observers should be used."` New: same plus "(the same paragraph allows fewer than 15 for exploratory studies)".
5. Old: `**Shipping the PyPI wheel inside a closed-source game makes the binary a GPL work.**` New: counter-view from maintainer plus conditional "If the PyPI wheel really bundles GPL x264 ...".
6. Old: `rembg issue #837 documents no model-specific licence/provenance for u2net.onnx -> treat as not cleared.` New: adds maintainer statement (MIT covers source only; upstream U-2-Net Apache-2.0; provenance unconfirmed).
7. Old: `Gap (honest): the raw LICENSE file 404'd` New: prefixed with `Review update ...: GitHub licence API for spillerrec/Overmix reports spdx_id GPL-3.0, which confirms the claim.`

## Open items
- Fix RDIStitcher quote and the "v2 Nov 2024" date (v2 is 7 Mar 2025) after reading the paper text.
- Read IEEE TIP and Sci Rep pages (paywall/redirect) to confirm 6,600 ratings and the GMM wording.
- Reconcile test-file count (96/20,077 vs reviewer 91/20,455).
- Resolve PyAV shipped-wheel contents by inspecting an actual wheel (out of scope here, no downloads).
- Ask SIQE authors for a licence if the metric is wanted.
