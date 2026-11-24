# Review of round-1-research-kimi.md (anime-stitcher-extractor)

- Reviewer: Claude (Fernandes's), hostile fact-check, 2026-11-24
- Reviewed file: `docs/planning/research/anime-stitcher-extractor/round-1-research-kimi.md`
- Method: 31 claims opened at their cited source (WebFetch, HF/GitHub/arXiv APIs, raw GitHub files) and the lockfile read from `pipeline/configs/pipeline.lock.json`. No downloads or installs. Where a fetch returned 401/403/404/503 it is marked UNREACHABLE or PARTLY, not guessed.
- Totals: VERIFIED 19, PARTLY 6, UNSUPPORTED 3, UNREACHABLE 3.

## Verdict table

| # | Claim | Source checked | Verdict | Note |
|---|---|---|---|---|
| 1 | vf_fieldmatch.c is LGPL-2.1-or-later | raw FFmpeg vf_fieldmatch.c | VERIFIED | Header opens "...GNU Lesser General Public License as". Other five filters not individually re-opened. |
| 2 | vf_pullup.c / vf_mpdecimate.c are GPL v2+ | FFmpeg LICENSE.md | PARTLY | Both are listed as GPL parts. LICENSE.md adds they are used only with `--enable-gpl`. Per-file headers not re-read (file admits mpdecimate). Edit made. |
| 3 | Wobbly is ISC | dubhater/wobbly readme.rst | VERIFIED | "The code itself is available under the ISC license." Correction to Gemini-C is right. |
| 4 | VIVTC is LGPL-2.1-or-later | vivtc meson.build | VERIFIED | `license: 'LGPL-2.1-or-later'`. VapourSynth core COPYING.LESSER not re-opened. |
| 5 | TIVTC is GPL-2.0-or-later | tivtc meson.build | VERIFIED | `license: 'GPL-2.0-or-later'`. |
| 6 | TheAnimeScripter benchmark numbers | raw PARAMETERS.MD (GitHub blob page gave 503) | VERIFIED | 2.0-2.2%, 1.3%, ssim 18-19%, 32 px blocks, dedup_sens/7, smooth_dedup_max_diff 40, "8-12 unique drawings" all present. AGPL-3.0 licence line not re-opened. Design is the project's own benchmark, not peer review (file says so). |
| 7 | waifu-scorer-v3 is Eugeoter's; frontmatter openrail vs body Apache-2.0; no LICENSE file | HF API and raw README | VERIFIED | createdAt 2024-04-08, siblings .gitattributes, README.md, model.pth, model.safetensors. "Inspired by: improved-aesthetic-predictor" confirmed. |
| 8 | lock's `Warfarin/waifu-scorer-v3` does not exist | HF page and API | PARTLY | Both return 401. HF also returns 401 for private/gated repos, so non-existence is likely, not proven. Lock does list `Warfarin/...` + MIT (confirmed in lockfile). Edit made. |
| 9 | lock's `Kijai/LAION_Aesthetics_V2_5` does not exist | HF API | UNREACHABLE | 401, same caveat as #8. No file text states it. |
| 10 | wd-eva02-large-tagger-v3 is Apache-2.0 (lock says OpenRAIL-M) | HF API | VERIFIED | `apache-2.0`, lastModified 2024-07-28. Lockfile has "CreativeML OpenRAIL-M". |
| 11 | JoyCaption real repo `fancyfeast/llama-joycaption-beta-one-hf-llava`, Llama 3.1 Community licence, 700M MAU clause | HF API | PARTLY | Repo exists; siblings include LLAMA_LICENSE and LLAMA_USE_POLICY.md; cardData has no licence field. The 700M-MAU and "Built with" quotes were not re-read by me. Lockfile entry (org `joycaption`, Apache-2.0) confirmed as listed. |
| 12 | PySceneDetect is Breakthrough/..., BSD-3-Clause | GitHub API | VERIFIED | `BSD-3-Clause`. Lockfile uses `BreakingTheLoops` (confirmed). |
| 13 | DISTS is MIT | GitHub API (dingkeyan93/DISTS) | VERIFIED | MIT. VGG weights caveat is the researcher's own and sensible. |
| 14 | dandere2x is GPL-3.0 | GitHub API | VERIFIED | GPL-3.0. |
| 15 | Overmix is GPL-3.0 | GitHub API (spillerrec/Overmix) | VERIFIED | GPL-3.0. README/class names not re-opened. |
| 16 | Q-Align is non-commercial (S-Lab 1.0) | raw LICENSE | VERIFIED | "S-Lab License 1.0"; non-commercial, contact contributors for commercial use. |
| 17 | improved-aesthetic-predictor is Apache-2.0 | GitHub API | VERIFIED | Apache-2.0. Weights-file licence is separate from repo code; the file's "drop CC-BY burden for these weights" assumes the weights share the repo licence (not shown). |
| 18 | LAION blog: linear model on CLIP ViT/14, 2022-08-16 | laion.ai blog | VERIFIED | "a simple linear model on the top of CLIP ViT/14 produced in our subjective view". |
| 19 | skimage upsample_factor ignored with masks | scikit-image 0.25.x docs | VERIFIED | "Not used if any of reference_mask or moving_mask is not None." |
| 20 | Wood et al. SIGGRAPH 1997 pp. 243-250, five authors | web search (Princeton, Brown, UW pages) | VERIFIED | Authors and pages match. The cited Stanford PDF URL (vis.stanford.edu/papers/mpr/mpr.pdf) returned 404: broken link, see open items. |
| 21 | RDIStitcher (arXiv 2411.10309) has MLLM metrics with rubric "noticeable flaws. (8 points)" | arXiv abs and html | PARTLY | Paper and MLLM metrics exist (Xie et al., Nov 2024). The phrase is an example output line, not a rubric; rubric is five 0-2 criteria. Edit made. |
| 22 | SeamEdit (arXiv 2606.13041) "described similarly" (MLLM stitching QA) | arXiv abs | UNSUPPORTED | It is a large-image semantic-editing pipeline, not a QA protocol. Edit made. |
| 23 | arXiv 2609.01479 quote "Strictly aligned metrics like SSIM and LPIPS heavily penalize..." | arXiv abs | UNSUPPORTED | ID resolves to CameraEditor; abstract has no such text. Flag added. |
| 24 | FluoroLPIPS (2026) quote "partial smoothness but lacked sensitivity..." | two web searches | UNSUPPORTED | Nothing found. Possibly invented or misnamed. Flag added with 23. |
| 25 | Sakuga-42M dedups with whole-frame SSIM (quote from MangaNinja CVPR 2025 PDF) | CVF PDF | UNREACHABLE | 403. MangaNinja is a different paper from Sakuga-42M, and a phrase search did not find the sentence. Flag added. |
| 26 | Sakuga dataset licence CC BY-NC-SA 4.0 | github.com/zhenglinpan/SakugaDataset | PARTLY | Repo URL 404 for me; only secondary (Gigazine) reports the licence. Search also reports the arXiv preprint 2405.07425 was withdrawn over licence rights; file omits this. |
| 27 | Florence-2-large LICENSE is MIT | HF raw LICENSE | VERIFIED | "MIT License / Copyright (c) Microsoft Corporation." Lock's `license_url` github.com/microsoft/Florence not re-tested. |
| 28 | Wikipedia "on twos" quote | en.wikipedia Frame rate | PARTLY | Fact is right (12 drawings/s on twos). Quote is a paraphrase, page title is "Frame rate". Edit made. |
| 29 | TDecimate modes 3/5/7 and hybrid | tivtc README | VERIFIED | Wording matches closely (mode 3 "Single-pass variable frame rate with an MKV timecodes file", mode 5 "Two-pass variable frame rate", hybrid 2 = variable frame rate). |
| 30 | Lockfile statements (five or six entries wrong) | pipeline.lock.json | VERIFIED | Lock matches what the file says it contains (Warfarin/MIT, Kijai/CC-BY-4.0, wd OpenRAIL-M, Florence dead URL, joycaption/Apache-2.0, BreakingTheLoops). Note: SigLIP entry is correct, so "five of six need correction" counts Waifu, Aesthetic, wd, Florence (URL only), JoyCaption, PySceneDetect = six items with problems, including one URL-only; heading says "five of six" which is loose. |
| 31 | FFmpeg docs: decimate CFR-only, dejudder chain, mpdecimate 8x8 quote | ffmpeg-filters.html | UNREACHABLE | Page too large for the fetch window (592k chars); sections not read. Not checked at all. |

## Strongest findings (hold up)

1. Wobbly is ISC (verbatim readme). The correction to Gemini-C is sound.
2. The lockfile licence audit is mostly right where it could be checked: wd-eva02 is Apache-2.0 on the HF card (lock says OpenRAIL-M), waifu-scorer-v3 lives under Eugeoter with contradictory openrail/Apache text and no LICENSE file, PySceneDetect is Breakthrough/ BSD-3-Clause, Llama licence files sit with the real JoyCaption weights.
3. Licence corrections for popular claims: dandere2x GPL-3.0, DISTS MIT, Q-Align S-Lab non-commercial, Overmix GPL-3.0 all confirmed.
4. TheAnimeScripter benchmark numbers match the project's own doc exactly.
5. IVTC licence split (FFmpeg fieldmatch/decimate LGPL, pullup/mpdecimate GPL, VIVTC LGPL, TIVTC GPL) is confirmed from licence fields.

## Weak or unsupported claims

- Two Q8 citations (arXiv 2609.01479 quote, "FluoroLPIPS") are not findable. The conclusion that LPIPS/DISTS cannot detect structural incoherence is plausible but now rests on reasoning, not citations.
- SeamEdit is misdescribed; the "no published stitching-QA protocol targets cel artefacts" negative claim is unaffected, but one of its two counter-examples was wrong.
- Sakuga-42M SSIM claim is attributed to the wrong paper and could not be opened; the dataset's arXiv preprint withdrawal is not disclosed.
- "Warfarin/..." and "Kijai/..." non-existence is inferred from HTTP 401, which HF also gives for private repos.
- Evidence levels are sometimes generous: "peer-reviewed" for the Sakuga item; no study sample sizes are stated for the TheAnimeScripter benchmark (the file does say "not peer-reviewed"; the doc itself gives six re-encodes of one anime master, I did not see more).
- Per-claim confidence/evidence level is present throughout the Q6/Q7 claims, but Q1 and Q8 are verdict lists without per-item confidence or evidence level.
- Rule-versus-recommendation: "never vendor", "never copy code", "never ship the weights", "never state MIT again", "Mark smear frames... never auto-drop" and "never let dedup reduce a stitcher run below 2 frames" read as rules. They are advice from research and should be treated as recommendations until the owner adopts them in AGENTS.md. The file is otherwise labelled research, so this is a wording flag, not an edit.
- Internal inconsistency: Q7.1 heading says "five of six lock entries need corrections" while the body and the Corrections section count six problem entries (one URL-only).
- Q6.1-1 implication "no copyleft reaches shipped binaries" is oversimplified: LGPL obligations (notice, relinking for linked use) still apply if libavfilter is linked; the file's own scope (external process) makes it acceptable.
- The "Disagreements kept with both sides" bar: the file records corrections of other agents but not the opposing agent's reasoning (e.g. why Gemini-C grouped Wobbly with GPL). Minor.

## Licence verdicts (commercial use of a shipped adult game)

| Item | Licence (as verified) | Commercial status |
|---|---|---|
| FFmpeg fieldmatch (and per file claims for decimate/bwdif/yadif/idet/vfrdet) | LGPL-2.1+ (fieldmatch header read) | OK as external process; observe LGPL if linked. Others not individually re-read. |
| FFmpeg pullup, mpdecimate | GPL-2.0+ (LICENSE.md, `--enable-gpl` only) | External CLI only; do not link into shipped code. |
| VIVTC | LGPL-2.1-or-later (meson) | OK. |
| TIVTC | GPL-2.0-or-later (meson) | External tool only. |
| Wobbly | ISC (readme) | OK. |
| TheAnimeScripter | AGPL-3.0 (not re-opened by me) | Clean-room ideas only. |
| dandere2x | GPL-3.0 (API) | Do not ship code. |
| Overmix | GPL-3.0 (API) | Do not ship code. |
| PySceneDetect | BSD-3-Clause (API) | OK. |
| wd-eva02-large-tagger-v3 | Apache-2.0 (HF API) | OK; lockfile OpenRAIL-M is stale. |
| Waifu Scorer V3 (Eugeoter) | Ambiguous: `openrail` tag vs "Apache license 2.0" body; no LICENSE file | Unresolved. Ask author before redistributing; offline scoring only until then. |
| LAION improved-aesthetic-predictor (code) | Apache-2.0 (API) | Code OK; weights licence not read separately. |
| Florence-2-large | MIT (HF LICENSE) | OK. |
| JoyCaption weights | Llama 3.1 Community Licence (LLAMA_LICENSE present; text not read) | Probably OK for this scale; read the licence text before relying. |
| SigLIP base | Apache-2.0 per lock and researcher; I did not re-open | Not independently checked. |
| DISTS | MIT (API) | OK, check VGG weights. |
| Q-Align | S-Lab License 1.0 | Non-commercial; research only. |
| Sakuga-42M data | CC BY-NC-SA 4.0 reported secondhand; arXiv version reported withdrawn | Do not use for training a shipped game. |
| MUSIQ, SIQE implementation, BRISQUE, MANIQA, paq2piq, PaddleOCR, EasyOCR, EAST, LPIPS, DepictQA | Claimed by researcher; not re-opened here | Unchecked by review. |

## Edits made to the reviewed file (old text to new text)

1. Q8 verdict 8, after `arXiv 2609.01479: "Strictly aligned metrics like SSIM and LPIPS heavily penalize… natural structural deviations")`: appended a bold `[Claude review 2026-11-24: UNVERIFIED ...]` note (2609.01479 is CameraEditor; FluoroLPIPS not found).
2. Q8 verdict 6: old `publishes MLLM-based stitched-image metrics with a rubric ("noticeable flaws. (8 points)"); SeamEdit (arXiv 2606.13041, 2026) described similarly (secondary source).` became `publishes MLLM-based stitched-image metrics (SIQS prompt with five 0-2 criteria: seam, brightness transition, distortion, clarity, naturalness); "noticeable flaws. (8 points)" is an example output line, not a rubric item [corrected]; SeamEdit (arXiv 2606.13041, 2026) [it is a large-image semantic-editing / tile-blending pipeline, not a stitching-QA metric...]`.
3. Q6.2-4: after the Confidence line, added a bullet flagging the MangaNinja/Sakuga mismatch, the 403, the withdrawn arXiv preprint, the secondhand licence, and the downgrade of evidence level.
4. Q6.2-1 URL line: added that the page is titled "Frame rate" and the quote is a close paraphrase.
5. Q6.1-2 Licence line: added "(per LICENSE.md these files are only built with `--enable-gpl`; per-file headers not re-read)".
6. Q7.1-1 title: after "The org does not exist" added that this is unverified (HF 401 is also returned for private/gated repos).

## Open items for the owner

1. Ask Kimi for working links or removal for: arXiv 2609.01479 quote, "FluoroLPIPS", the Sakuga/MangaNinja SSIM quote, and the broken Stanford MPR PDF link (use Princeton PIXL or Brown pages instead).
2. Decide whether Waifu Scorer V3 is acceptable: contact the author for a clear licence, or choose another aesthetic scorer. Do not record it as MIT.
3. Have someone with GitHub/HF logins confirm `Warfarin/waifu-scorer-v3` and `Kijai/LAION_Aesthetics_V2_5` really do not exist (my fetches only got 401), then fix the lockfile (outside this review; lockfile belongs to Mistral).
4. Before pinning JoyCaption, read the LLAMA_LICENSE text and the use policy; the lock entry (org and Apache-2.0) is wrong either way.
5. Re-check the claims I could not open: FFmpeg docs quotes (decimate CFR-only, mpdecimate 8x8), per-file headers for pullup/mpdecimate, TheAnimeScripter's licence file, SigLIP card, and the Q8/Q7.2 licence list (MANIQA, paq2piq, LPIPS, PaddleOCR).
6. Sakuga-42M: treat as non-commercial and possibly withdrawn; confirm before any use in training.
