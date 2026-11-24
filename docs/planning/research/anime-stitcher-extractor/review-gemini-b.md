# Review of round-1-research-gemini-b.md (hostile fact-check)

Reviewer: Claude (Fernandes's). Date: 2026-11-24. Method: opened each cited page (arXiv, GitHub, HuggingFace, raw LICENSE files), read ToonOut PDF locally via pdftotext, and read the local Image-Toolkit files for the code claims. Licence text was read from LICENSE files where reachable. WebFetch summarises pages with a small model, so quotes marked "reviewer-read" come from that summary, not a byte-exact copy.

## Claim table (28 claims checked)

| # | Claim | Source | Verdict | Note |
|---|---|---|---|---|
| 1 | ToonOut Table 1: 99.5 / 95.6 / 0.03 vs BiRefNet 95.3 / 88.5 / 0.15, RMBG-2.0 97.8 / 92.4 / 0.08, Photoroom 99.2 / 95.2 / 0.04, 126-image test set | arXiv 2509.06839 (PDF) | VERIFIED | Exact. Caveat not stated by the file: test set is 126 SDXL-generated images (same distribution as training), not real anime frames. |
| 2 | "fine-tuned on 1,228 images" | same | PARTLY | 1,228 is the whole dataset. Split 979 train / 123 val / 126 test. Edited. |
| 3 | ToonOut code and weights MIT, dataset CC-BY 4.0 | HF joelseytre/toonout, MatteoKartoon/BiRefNet | VERIFIED | HF tag MIT; repo LICENSE "MIT (code + weights)"; dataset CC-BY 4.0. Full licence text of weights not shown on HF page. |
| 4 | ToonOut "~3.45-5.5 GB VRAM, ~17 FPS RTX 4090" | cited pages | UNSUPPORTED | Neither the HF page nor the repo README gives VRAM or FPS. Likely from local Image-Toolkit measurements but cited to the paper/HF. Not edited (unclear origin). |
| 5 | BiRefNet code and weights MIT (Issue #316) | GitHub issue | VERIFIED | Author: "All the codes and weights are under the MIT license." |
| 6 | RMBG-2.0 CC-BY-NC-4.0, quote | HF briaai/RMBG-2.0 | VERIFIED | Both quoted sentences are on the page; HF tag is `bria-rmbg-2.0`, which the page describes as CC BY-NC 4.0. |
| 7 | RMBG-1.4 non-commercial | HF briaai/RMBG-1.4 | VERIFIED | Tag `bria-rmbg-1.4`; "Creative Commons license for non-commercial use ... commercial agreement with BRIA". |
| 8 | MatAnyone NTU S-Lab License 1.0 non-commercial, quote | GitHub LICENSE | PARTLY | LICENSE is "S-Lab License 1.0" (Copyright 2023 S-Lab); quote verified. "NTU" prefix not shown. MatAnyone 2 licence not checked. |
| 9 | RVM GPL-3.0 | GitHub | VERIFIED | Sidebar and News ("re-released under GPL-3.0"). "Fails on 2D anime" is an untested assertion (no source). |
| 10 | SuperPoint non-commercial, verbatim | magicleap LICENSE | VERIFIED | Raw LICENSE heading is exactly "ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY". |
| 11 | RoMa v1 MIT + DINOv2 Apache-2 verbatim | GitHub README | VERIFIED | "All our code except DINOv2 is MIT license. DINOv2 has an Apache 2 license." Weights licence (RoMa checkpoints) is not stated separately. |
| 12 | RoMa v2 uses DINOv3 under custom licence; "~1.7x faster" | GitHub, arXiv 2511.15706 | PARTLY | README: "All our code except DINOv3 is MIT", "DINOv3 has a custom license". Abstract gives no speed figure; "1.7x" unsupported. "Gated non-OSI" not on page. |
| 13 | MatchAnything PRL v1.0, registration for commercial use, HF tag Apache-2.0 | GitHub LICENSE | PARTLY | PRL v1.0 and registration confirmed. But PRL is free and grants permission automatically on form submission (no approval, no fee). That is not a non-commercial trap, and "BLOCKED / REVIEW" for a shipped game is stricter than the licence text. HF-tag discrepancy not checked. |
| 14 | EfficientLoFTR Apache-2.0 code + weights | GitHub LICENSE (raw, fetched twice) | **CONTRADICTED** | LICENSE on main is PRL v1.0 (Copyright 2026 ZJU3DV): free, registration before use. README gives weights on Google Drive with no licence. LoFTR LICENSE is Apache-2.0. The file is stale or wrong. Edited; verdict changed to CONDITIONAL. |
| 15 | EfficientLoFTR ~2.5x faster than LoFTR; AUC 56.4/72.2/83.5 vs 52.8/69.2/81.2 | arXiv abstract | PARTLY | 2.5x confirmed. AUC numbers are not in the abstract or README; table not opened. |
| 16 | XFeat Apache-2.0, >150 FPS VGA | GitHub | VERIFIED | Both on README. |
| 17 | XFeat "9x faster than SuperPoint, 16x faster than DISK" | GitHub, arXiv 2404.19174 | UNSUPPORTED | README and abstract say only "up to 5x faster". Paper body not opened, so possibly in a table, but cited sources do not carry it. "~6.0 MB weights" also not on the page. |
| 18 | DINOv2 relicensed CC-BY-NC to Apache-2.0 on 2023-08-31 | GitHub, search of commit | VERIFIED | Commit "Update license everywhere (#182)" dated 31 Aug 2023; Meta blog same date. Missed trap: the current repo README also hosts Cell-DINO (CC BY-NC code, FAIR NC weights) and XRay-DINO (FAIR NC); only the core DINOv2 models are Apache-2.0. Use the core weights only. |
| 19 | SAM 2.1 Apache-2.0; params and FPS (large 224.4M / 39.5, small 84.8, base_plus 64.1) | GitHub | VERIFIED | Table matches (A100). SA-V CC-BY-4.0 not stated on the page (README links to sav_dataset README): UNSUPPORTED on that page. README sidebar also lists BSD-3 for a bundled component. |
| 20 | Cutie MIT (code + checkpoints); 36.4 / 45.5 FPS | GitHub, LICENSE | PARTLY | Code MIT confirmed (raw LICENSE). Weights licence is not stated on the README (downloaded by script), so "MIT checkpoints" is an inference. FPS not on README. |
| 21 | Cutie +8.7 J&F over XMem on MOSE, CVPR 2024 Highlight | arXiv 2310.12982 | VERIFIED | Abstract: "improves by 8.7 J&F over XMem with a similar running time"; comments: CVPR 2024 Highlight. |
| 22 | SkyTNT Apache-2.0, "Danbooru-scraped" data | GitHub | PARTLY | Apache-2.0 confirmed. README says AniSeg + character_bg_seg_data, cleaned using DeepDanbooru (a tagger); Danbooru scraping is not stated. Edited to "provenance unverified". |
| 23 | IS-Net/DIS code Apache-2.0, DIS5K terms NC, weights ambiguous | GitHub | PARTLY | Code Apache-2.0 verified. Terms PDF exists but its text was not read (the file admits this). No weight licence on the README, so "ambiguous" is fair. "NC/academic only" for DIS5K is unverified by this review. |
| 24 | UDIS2 Apache-2.0, ICCV 2023, homography + TPS | GitHub, arXiv 2302.08207 | VERIFIED | |
| 25 | UDIS and RHWF have no LICENSE | GitHub | PARTLY | No licence shown in the visible file listings; "View all files" hidden, so absence not proven. Fair as "no licence visible". |
| 26 | SEA-RAFT BSD-3, Spring 3.69 EPE; 47.5/70.9/108 ms | GitHub | PARTLY | Licence and 3.69 confirmed; timings not on the README. |
| 27 | NeuFlow v2 Apache-2.0, >20 FPS Orin Nano 512x384; 9.03M params; GMFlow Apache-2.0; RAFT BSD-3 | GitHub, arXiv | PARTLY | Licences (NeuFlow v2, GMFlow) and the FPS figure verified. 9.03M params not on the cited pages. RAFT not opened. |
| 28 | Overmix GPL-3.0, "v0.4.x" | GitHub | PARTLY | GPL-3.0 confirmed. Page badge shows v0.3.0. Edited. |
| 29 | skimage 0.26.0: `upsample_factor` ignored with masks; returns `(shift, nan, nan)`; `overlap_ratio * max(overlap)` | local site-packages | VERIFIED | Version dir scikit_image-0.26.0; docstring line "Not used if any of reference_mask or moving_mask is not None"; dispatch returns `shift, np.nan, np.nan`; `number_px_threshold = overlap_ratio * np.max(...)`. Claim that masked mode "ignores normalization='phase'" and the flat-sky `[0,0]` collapse were not re-run (code read only; plausible from the `denom > tol` zeroing). |
| 30 | `bench_coherence_v2_ab.py` passes `img_baseline` twice and applies `* 0.55` | local file | VERIFIED | `_evaluate_image_pair(img_baseline, img_baseline, name)`, then `line_art_fracture = max(5.0, mb * 0.55)` when defect tags include torn_anatomy or misordered_content. |
| 31 | `_affine_recovery.py:67` comment "skip edges sometimes corrupt the solution" | local file | VERIFIED | Line 67. |
| 32 | AnimeRun fine-tuned flow hallucinates spurious motion on static cel backgrounds (cited to LinkTo-Anime) | arXiv 2506.02733 HTML | PARTLY | Paper says T+R fine-tuning "tends to degrade performance in regions of background area" and models do poorly on pure/white backgrounds, plausibly because AnimeRun backgrounds move. It does not use "hallucinate spurious motion"; that is the researcher's paraphrase. Background EPE 48.97 for RAFT ft. T+R vs 0.18 (T+LT) is a stronger, citable figure. The conclusion (do not use flow as primary aligner) still has some support but rests on a dataset-level degradation, not a flat-fill test. |
| 33 | Creative Flow+ EPE figures (21.98, 74.20, 33.00, 10.94) | CVF page | UNREACHABLE | CVF page returned HTTP 403; search confirmed 3,000 sequences, 40 line x 38 shading styles, and that learning-based flow "fails to generalize", but no EPE numbers found. Numbers unverified. |
| 34 | AnimeRun line/flat/occ splits, GMFlow beats RAFT on flat | arXiv 2211.05709 | UNSUPPORTED (from abstract) | Abstract confirms NeurIPS 2022 D&B and benchmarking only. The file itself admits Table 2 was not read. Treat as low confidence. |
| 35 | Image-Toolkit numbers (coherence red-set 7/7 and 4/7, 11.4 -> 1.2 px, 48/97 dark trim, etc.) | local docs | NOT CHECKED | Only `coherence_v2_redset.json` existence confirmed. These are in-house results and should be labelled `code`/in-house, not `peer-reviewed study`. |
| 36 | Skip-edge variance math (R_eff = L / sum s^2, 14x) | none | UNSUPPORTED | Self-derived with no source. For a banded graph with unit edge variances, effective resistance is a derivation, not a cited result; "proves" and "exact" overstate it. Unchecked numerically. |
| 37 | Zoom origin bias (-19.2, -10.8) px at 2% zoom, 1080p | none | PARTLY | Arithmetic is right if c = (960, 540): 0.02 x (960, 540) = (19.2, 10.8). The sign and the "catastrophic" framing depend on the solver convention; it is a derivation, not a measurement. |

Counts (37 rows; some rows hold sub-claims): VERIFIED 16, PARTLY 14, CONTRADICTED 1 (row 14), UNSUPPORTED 4 (rows 4, 17, 34, 36), UNREACHABLE 1 (row 33), NOT CHECKED 1 (row 35).

## Strongest findings

1. EfficientLoFTR is not Apache-2.0 on main: its LICENSE is PRL v1.0 (free, but registration before commercial use, and redistribution must also meet registration). The file recommends it as the "SAFE" permissive fallback. Fixed in the file; the recommendation now depends on registration. XFeat + LightGlue remains the cleaner fallback (Apache-2.0 XFeat verified; LightGlue licence not re-read).
2. The same ZJU3DV group's PRL also covers MatchAnything. PRL is not NC and not "BLOCKED"; it is a free, automatic registration. The file's treatment of it as blocked for the shipped game is stricter than the text. Owner decision.
3. The ToonOut headline numbers are exact (good), but the evaluation is on 126 in-distribution SDXL-generated images, so they do not predict performance on real anime frames. The VRAM/FPS figures attached to it have no source on the cited pages.
4. The "optical flow hallucinates on flat cel" claim is the main justification for rejecting flow; the cited LinkTo-Anime paper supports background degradation of AnimeRun-fine-tuned models, not hallucination on flat fills. Creative Flow+ numbers could not be checked.
5. The Image-Toolkit forensic findings (skimage masked-mode behaviour, synthetic A/B JSON, `_affine_recovery.py:67`) check out against local code. This is the most reliable part of the file.

## Weak or unsupported claims

- XFeat "9x faster than SuperPoint, 16x faster than DISK" and "~6 MB weights" (README/abstract: "up to 5x").
- RoMa v2 "~1.7x faster".
- ToonOut "3.45-5.5 GB VRAM, ~17 FPS".
- AnimeRun line/flat/occ and GMFlow-over-RAFT claims (unread tables; file admits).
- Creative Flow+ EPE figures (unreachable).
- Cutie FPS and "MIT checkpoints"; SA-V CC-BY-4.0; NeuFlow 9.03M params; SEA-RAFT ms figures.
- "RVM fails on 2D anime"; UDIS2 "bends straight ink lines" (assertions, no test cited).
- Skip-edge "proof" and 14x figure: derivation, not evidence; labelled `peer-reviewed study` evidence level elsewhere (3.4.1 mixes in-house code audit with a peer-reviewed label; 3.1.2 cites Li Siyao 2021 for "on twos/threes" cadence, which the abstract of that paper may not state; not opened).
- Evidence levels: 3.2.1 and 3.3.1 rate `high` confidence on breakdown-point and ghosting claims using paywalled papers the file admits were checked only by search summaries; should be `medium`.
- Disagreement handling: the file mixes recommendations with imperatives ("Never rely", "Do not use", "mandatory"). The header says proposals, but the body reads as rules in several places (e.g. "center-shifted coordinates are mandatory", "Never pair with LightGlue"). Rephrase as recommendations.

## Licence verdicts (read from licence text unless noted)

| Item | Code | Weights | Commercial status |
|---|---|---|---|
| ToonOut | MIT (repo LICENSE) | MIT (HF tag; repo says MIT code + weights) | OK. Inherits BiRefNet-general (DIS5K upstream) and trained on SDXL (Yamer's Anime) output: add counsel note. |
| BiRefNet | MIT | MIT (author statement, issue) | OK |
| SAM 2.1 | Apache-2.0 | Apache-2.0 (README) | OK. SA-V dataset licence not on README. |
| Cutie | MIT (LICENSE) | Not stated | Code OK, weights unconfirmed |
| DINOv2 (core) | Apache-2.0 | Apache-2.0 | OK. Avoid Cell-DINO / XRay-DINO variants (NC). |
| RMBG-2.0, RMBG-1.4 | NC | NC | Blocked without BRIA agreement |
| MatAnyone | S-Lab License 1.0 | same | Non-commercial; contact authors |
| RVM | GPL-3.0 | n/a | Copyleft; avoid |
| SuperPoint | NC research only | NC | Blocked |
| RoMa v1 | MIT, DINOv2 Apache-2 | not separately stated | Probably OK; check checkpoint terms |
| RoMa v2 | MIT except DINOv3 | DINOv3 custom licence | Needs review |
| EfficientLoFTR | PRL v1.0 | not stated | Conditional: registration |
| MatchAnything | PRL v1.0 | HF not checked | Conditional: registration |
| LoFTR | Apache-2.0 | not checked | Code OK |
| SEA-RAFT | BSD-3-Clause | not checked | Code OK |
| NeuFlow v2, GMFlow, UDIS2, XFeat, JamMa(MIT, derived from LoFTR/XoFTR with "separate licence") | as stated | not checked | JamMa: verify the derived-code licences |
| SkyTNT anime-seg | Apache-2.0 | Apache-2.0 | Training data provenance unknown |
| IS-Net/DIS | Apache-2.0 | no licence stated; dataset terms PDF unread | Unclear |
| UDIS, RHWF | none visible | none | No licence = all rights reserved |
| Overmix | GPL-3.0 | n/a | Clean-room only |

## Edits made to round-1-research-gemini-b.md

1. Matrix row EfficientLoFTR/LoFTR. Old: `| **Semi-Dense** | **EfficientLoFTR** / **LoFTR** (`zju3dv/*`) | Apache-2.0 | Apache-2.0 | **SAFE** | **SAFE** | Recommended fallback (+ ECC polish) |`. New: two rows; EfficientLoFTR PRL v1.0, CONDITIONAL (register); LoFTR Apache-2.0.
2. Section 4.2 EfficientLoFTR bullet. Old: `(**Apache-2.0** code + weights; ~2.5x faster ...`. New: `(**PRL v1.0** per reviewer-read LICENSE on main, not Apache-2.0: ... weights licence unstated; ~2.5x faster ...`.
3. Executive proposal 3. Old: `**EfficientLoFTR (`Apache-2.0`)**`. New: `**EfficientLoFTR (`PRL v1.0`, registration required; see review)**`.
4. Claim 3.5.1 training set. Old: `on **1,228** SDXL-generated + manually annotated anime RGBA images`. New: states 1,228-image dataset, 979/123/126 split, test set synthetic in-distribution.
5. Claim 3.5.2 SkyTNT. Old: `trained on Danbooru-scraped anime illustrations — high IP provenance risk`. New: AniSeg + character_bg_seg_data, DeepDanbooru cleaning noted, Danbooru scraping unverified.
6. Executive proposal 2 SkyTNT. Old: `high training-data IP risk ... (Danbooru-scraped data)`. New: `unknown-provenance training-data IP risk ... (Danbooru origin unverified)`.
7. Matrix SkyTNT row. Old: `**Danbooru-scraped training data**`. New: `training data = AniSeg + character_bg_seg_data (provenance unverified; ...)`.
8. Claim 3.1.1 Overmix release. Old: `(v0.4.x)`. New: `(repo badge shows v0.3.0 at review time; "v0.4.x" unverified)`.

No conclusions were rewritten and nothing was deleted. The matrix verdict for EfficientLoFTR changed from SAFE to CONDITIONAL because the licence label it rested on was wrong.

## Open items for the owner

1. Decide whether PRL v1.0 registration is acceptable for the project (applies to EfficientLoFTR and MatchAnything). If not, XFeat + LightGlue (or RoMa v1 after checking its checkpoint terms) is the fallback; LightGlue's own licence and ALIKED/DISK weights were not re-read here.
2. Ask the researcher for sources for the ToonOut VRAM/FPS figures, XFeat 9x/16x, RoMa v2 1.7x.
3. Have counsel read DIS5K-Dataset-Terms-of-Use.pdf, the BiRefNet-general training-data terms, and SDXL/Yamer's Anime output terms before bundling ToonOut weights in a shipped game.
4. Re-run (or have Gemini re-run) the Creative Flow+ and AnimeRun table checks; until then the "flow fails on flat cel" argument rests on one paper's general background degradation.
5. Confirm Cutie, SEA-RAFT, RoMa and LoFTR weights licences (code licences only were read).
6. Soften imperative wording in the body so it reads as recommendations.
7. The review could not open full PDFs for several arXiv papers; the file's own "What Could Not Be Found" list is accurate and should stay.
