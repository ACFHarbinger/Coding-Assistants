# Review of round-1-research-gemini-c.md (Topic 2, anime-stitcher-extractor)

- Reviewer: Claude (Fernandes's), hostile fact-check, 2026-11-24
- Reviewed file: `docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-c.md`
- Method: 34 claims opened at their cited source (WebFetch only, no downloads). Licence text read from raw `LICENSE` / source headers where reachable. Local claims checked against the checkout and `ffmpeg -version`.
- Verdict key: VERIFIED, PARTLY, UNSUPPORTED (page does not say it), UNREACHABLE.

## Claim table

| # | Claim | Source | Verdict | Note |
|---|---|---|---|---|
| 1 | PyAV #2270 title is verbatim as quoted | github.com/PyAV-Org/PyAV/issues/2270 | VERIFIED | Title matches. |
| 2 | PyPI wheels are effectively GPL-2.0+ (`--enable-gpl`, x264, x265) | same | PARTLY | Issue body names `--enable-gpl` and x264 only; x265 appears later in the thread. Maintainer disputes it: wheels are "LGPLv2.1 or later + Commercial exceptions OR GPLv2 or later"; build-deps enables GPL "but that's what we test with, not what we ship with". Closed 1 Jun 2026, locked 28 Oct 2026. The file presented only the reporter's side. |
| 3 | av==16.0.0 colour-metadata change makes 10-bit HDR to rgb48le dark/purple (#2192) | issues/2192 | PARTLY | Closed. Maintainer: reformatter code identical 15.1.0 to 16.0.0; real cause was bundled FFmpeg 8.0 swscale; not reproducible on main; dark/purple is expected since 17.0.0 (metadata passed, no tone-mapping). Edited in file. |
| 4 | `reformat()` lacks sws flags (#2307/#1617) | issues/2307 | PARTLY | Real issue, but closed as completed via PR #2308 (15 Jun 2026). Note added. |
| 5 | TransNetV2 code is MIT, "Copyright (c) 2020 Tomáš Souček" | raw LICENSE | VERIFIED | |
| 6 | TransNetV2 weights are MIT | repo page | PARTLY | README shows only a repo-level MIT licence; no separate weights licence. "MIT weights" is inference. |
| 7 | F1 77.9 / 96.2 / 93.9; TransNet v1 73.5/92.9/94.3; ResNet baseline 76.1/89.3/92.8 | TransNetV2 README | VERIFIED | Table matches. Design: re-evaluation table in README, no sample sizes stated. |
| 8 | 4.2M params; 200-250 windows/s on V100 | README / arXiv abs | UNSUPPORTED | Neither page states these. May be in the paper PDF (not opened). |
| 9 | Peer-reviewed in ACM MM '24, DOI 10.1145/3664647.3685517 | doi.org / dl.acm.org | UNREACHABLE | ACM returned 403. Researchr search result lists the paper at MM 2024, pp. 11218-11221 (4 pages, short paper). DOI string itself not confirmed. Evidence label relaxed in file. |
| 10 | PySceneDetect is BSD-3-Clause, "Copyright (C) 2014, Brandon Castellano" | raw LICENSE | VERIFIED | |
| 11 | v0.7.0 May 3, 2026; v0.7.3 Nov 8, 2026 | releases page | PARTLY | Page shows tag `v0.7` (03 May) and v0.7.3 (08 Nov); no "v0.7.0" label, years not shown. Not edited. |
| 12 | Lockfile pins BreakingTheLoops URL (lines 106-116) | local `pipeline.lock.json` | VERIFIED | Lines 108 and 114 (the `license_url` also carries the typo; the file mentions only `source`). |
| 13 | AutoShot SHOT: 853 videos, 11,606 annotations, 2,716 test boundaries / 200 videos | arXiv 2304.06116 | VERIFIED | |
| 14 | AutoShot +4.2 SHOT, +1.1 ClipShots, +0.9 BBC, +1.2 RAI | arXiv abs + GitHub README | PARTLY | +4.2 vs TransNetV2 is in the abstract; the other three are in the README, phrased as gains over "previous state-of-the-art", not necessarily TransNetV2. |
| 15 | AutoShot venue "CVPR 2023 NAS Workshop" | arXiv comments | PARTLY | Comments say "in CVPR 2023"; "NAS Workshop" not confirmed. |
| 16 | AutoShot LICENSE conflicting (placeholder vs MIT); weights on Baidu Netdisk | GitHub page | PARTLY | Page now shows MIT sidebar + LICENSE file; conflict not reproduced, licence text not readable. Weights on Baidu verified (dataset on Google Drive/Baidu). Hold recommendation stays reasonable. Note added. |
| 17 | OmniShotCut: arXiv:2604.24762, Apr 2026, MIT code, paper CC BY-NC-ND 4.0, OmniShotCutBench | arXiv + GitHub | VERIFIED | Submitted 27 Apr 2026; CC BY-NC-ND icon; repo MIT. |
| 18 | OmniShotCutBench includes anime; older models score ~0.75-0.82 F1, 0.18-0.25 IoU | arXiv + GitHub | UNSUPPORTED | Abstract does not mention anime; README lists anime as a source type but gives no numbers. Figures not found. File itself admits per-domain cells unretrieved yet still prints these ranges. |
| 19 | wwxd: "The license is the same as Xvid's, i.e. GPL2"; ~6x faster than scxvid | wwxd README | VERIFIED | README says "possibly about six times". Raw README URL 404, GitHub page used. |
| 20 | vf_fieldmatch.c LGPL-2.1+, ported from VIVTC | raw source | VERIFIED | Header LGPL 2.1+, credits Mellbin/Bœsch, mentions VIVTC. Absent from LICENSE.md GPL list. |
| 21 | vf_bwdif.c, vf_decimate.c, vf_vfrdet.c LGPL-2.1+ | raw sources | VERIFIED | |
| 22 | vf_pullup.c and vf_mpdecimate.c GPL-2.0+ | LICENSE.md + raw headers | VERIFIED | Both in LICENSE.md GPL list; headers GPL v2 or later. vf_idet.c, vf_scdet.c, vf_zscale.c headers not opened; not in the GPL list, so LGPL is inferred. |
| 23 | zimg is WTFPL, no `--enable-gpl` needed | raw COPYING | VERIFIED (licence) / not checked (FFmpeg gating) | COPYING is WTFPL v2. LICENSE.md does not mention zimg. |
| 24 | libplacebo LGPL-2.1+ | GitHub README | VERIFIED | "LGPLv2.1 (or later)". |
| 25 | vivtc LGPL-2.1; tivtc GPL-2.0; mode 4 / mode 5 hybrid=2 mkvOut | GitHub pages | VERIFIED | Sidebar labels, licence text not read. tivtc README matches the two-pass modes. Wobbly GPL-2.0 not opened. |
| 26 | FFmpeg doc quotes: decimate CFR-only; "Advanced IVTC ... fallback on yadif" example | ffmpeg-filters.html | VERIFIED | Both in the fieldmatch section; command matches. |
| 27 | `sws_dither` options and `accurate_rnd`/`full_chroma_int`/`full_chroma_inp` | ffmpeg-scaler.html | VERIFIED | Default is `auto`. |
| 28 | zscale `dither` accepts none/ordered/random/error_diffusion, default none | ffmpeg-filters.html | UNREACHABLE | Page truncated by the fetcher before the zscale section (four attempts). Owner should spot-check. |
| 29 | FFmpeg legal guide says a separate `ffmpeg` process does not link GPL/LGPL into the caller | ffmpeg.org/legal.html | UNSUPPORTED | Page covers linking and the LGPL checklist only; no statement about subprocess invocation. Inference, now flagged in file. |
| 30 | libvidstab relicensed GPL to LGPL-2.1+ after v1.1.2, FFmpeg still gates behind `--enable-gpl` | vid.stab README + LICENSE.md | VERIFIED | vid.stab README says so; LICENSE.md lists it as needing `--enable-gpl`. Cited source (legal.html) does not mention it. |
| 31 | scikit-image: upsample_factor "Not used if any of reference_mask or moving_mask is not None." | skimage docs | VERIFIED | |
| 32 | Carlini et al. quote; "2x-60x copies" of static holds; §7.1 duplicate frequency | arXiv 2301.13188 | PARTLY | Quote verbatim. Venue not on arXiv page (USENIX Security 2023 not confirmed). "2x-60x copies" has no source and is the researcher's estimate. §7.1 not opened. |
| 33 | AnimeInterp ATD-12K 12,000 triplets, CVPR 2021 | arXiv 2104.02495 | VERIFIED | "24 fps with 12 fps on-twos" detail not checked. |
| 34 | `import_folder.py` rejects non-8-bit PNGs (L122); LICENSE dual AGPL + commercial; local ffmpeg 8.0.1-3ubuntu2 with libzimg/libplacebo/`--enable-gpl` | local files | VERIFIED | Line 122 `depth != 8`; LICENSE headed "DUAL OPEN-CORE LICENSING MODEL"; `ffmpeg -version` matches. |

Counts (34 rows): VERIFIED 20, PARTLY 9, UNSUPPORTED 3, UNREACHABLE 2.

## Strongest findings

1. The PyAV "GPL wheel trap" is presented as settled fact in the summary, the licence matrix and the conclusion, but #2270 is a closed, locked user report and the maintainer states the shipped wheels are dual "LGPL + commercial exceptions OR GPL" and that GPL flags are for testing. The file kept only one side. The practical recommendation (CLI subprocess) survives either way. Confidence downgraded to medium and both sides recorded.
2. The #2192 explanation was wrong: not a PyAV colour-metadata change but a bundled FFmpeg 8.0 swscale bug (fixed or not reproducible on main), plus expected non-tone-mapped output after 17.0.0. This weakens the argument for avoiding PyAV on HDR grounds; the "route HDR through libplacebo/zscale tonemap" advice remains sound.
3. The FFmpeg filter licence reversal (fieldmatch, decimate, bwdif, vfrdet LGPL-2.1+; pullup, mpdecimate GPL-2.0+) is correct and read from source headers and LICENSE.md. The CFR-only decimate warning and fieldmatch example are verbatim. These are the file's most load-bearing licence claims and they hold.

## Weak or unsupported claims

- TransNetV2 "4.2M params, 200-250 windows/s on V100" (not on README or arXiv abstract).
- "ACM MM '24" peer-review label: DOI unreachable; likely a 4-page short paper; label was `peer-reviewed study`.
- OmniShotCut `~0.75-0.82` F1 / `0.18-0.25` IoU and the anime-in-benchmark claim.
- "AniMatrix" has no link; unverifiable as cited.
- "2x-60x copies" of holds; Carlini §7.1 and the USENIX venue.
- FFmpeg legal.html cited for subprocess isolation (it does not say that).
- PySceneDetect benchmark and flash behaviour ("Issue #35") were not checked; the file itself says exact cells were not retrieved.
- Several confidence labels are `high` while evidence is a single README or an inference.
- Wording: "Never blindly IVTC", "BLOCKED", "Safe" in the licence matrix read as rules; the file's header says they are proposals. "Safe" and "BLOCKED" are legal conclusions the reviewer cannot confirm and need owner or counsel sign-off.
- Weaker internal consistency: the AutoShot licence is "ambiguous" in the file but MIT on the page now; the matrix rates PyAV source "Safe" while the same row requires a custom LGPL-only FFmpeg build.

## Licence verdicts (commercial use, read from licence text or header)

| Component | Verified licence | Commercial status |
|---|---|---|
| FFmpeg default build (fieldmatch, decimate, bwdif, vfrdet; idet/scdet/zscale presumed) | LGPL-2.1+ (headers read for first four) | OK if built without `--enable-gpl`/`--enable-nonfree`, per legal.html checklist; source and dynamic-linking obligations apply |
| FFmpeg `vf_pullup`, `vf_mpdecimate`, libx264/x265 builds, libvidstab | GPL-2.0+ (headers/LICENSE.md) | Makes the whole FFmpeg binary GPL; avoid in a shipped tool |
| Local system FFmpeg 8.0.1 | `--enable-gpl`, x264, x265, vidstab | GPL build; fine for private dev use only, not for redistribution |
| PyAV source | BSD-3-Clause (not re-read this session) | OK |
| PyAV PyPI wheels | Disputed: reporter says GPL; maintainer says LGPL or GPL with commercial exceptions | Unresolved; owner should inspect the wheel build or avoid |
| PySceneDetect | BSD-3-Clause (read) | OK (optional `-b pyav` backend inherits PyAV question) |
| TransNetV2 code | MIT (read) | OK; weights licence not separately stated |
| AutoShot | MIT shown on GitHub sidebar, text unread; weights on Baidu, licence unknown | Do not ship until LICENSE and weights terms are read |
| OmniShotCut | Repo MIT; paper CC BY-NC-ND 4.0; weights licence unstated (HF cards not opened) | Hold |
| zimg | WTFPL v2 (read) | OK |
| libplacebo | LGPL-2.1+ (README) | OK with LGPL obligations |
| VapourSynth vivtc | LGPL-2.1 (sidebar) | OK; text unread |
| TIVTC, wwxd | GPL-2.0 (tivtc sidebar; wwxd README "GPL2") | Not for a shipped tool; offline curation only |
| Wobbly, Overmix, scxvid, VapourSynth core | Not opened | Unverified |

## Edits made to the reviewed file (old text -> new text)

1. Summary, PyAV bullet. Old: `making the wheel effectively **GPL-2.0+**. Because` New: `making the wheel effectively **GPL-2.0+** *(reviewer note: this is the issue reporter's claim; the maintainer disputes it, see Claim 5.1.5)*. Because`
2. Claim 5.1.4. Old: `and av==16.0.0 introduced a color-metadata change causing 10-bit BT.2020/PQ HDR frames converted to rgb48le to render dark/purple without tone-mapping (#2192).` New: `av==16.0.0 was reported to render ... dark/purple (#2192; reviewer correction: issue is closed; maintainer traced the 16.0.0 corruption to the bundled FFmpeg 8.0 swscale build ... remaining dark/purple look is expected because PyAV >=17.0.0 passes BT.2020/PQ metadata to swscale, which does not tone-map)`. Also added a reviewer note that #2307 is closed via PR #2308.
3. Claim 5.1.5. Added a reviewer note (maintainer's rebuttal, x265 not in issue body, legal.html does not discuss subprocess invocation, libvidstab claim sourced from vid.stab). Confidence changed: old `high`, new `medium`.
4. Claim 5.2.2 (TransNetV2). Added reviewer note (README does not state params or speed; DOI unreachable; short paper). Old: `**Confidence:** high | **Evidence level:** peer-reviewed study & code.` New: `high (F1 figures, MIT repo licence) / medium (speed, params, weight licence) | short peer-reviewed paper, preprint & code`.
5. Claim 5.2.3 (AutoShot). Inserted a reviewer note before "We recommend holding AutoShot out of pipeline.lock.json": GitHub now shows MIT, weights on Baidu, venue only partly confirmed. Recommendation left unchanged.
6. Claim 5.2.4 (OmniShotCut). Added reviewer note (anime and figures not on cited pages; AniMatrix unlinked). Confidence old: `high ... / medium ...` new: `medium / low`, original text retained after the new rating.

No conclusions were rewritten and no content was deleted.

## Open items for the owner

1. Decide whether PyAV is acceptable at all: inspect the actual wheel's FFmpeg build config and the pyav-ffmpeg 8.1.x commercial-exception terms, or stay with the FFmpeg CLI subprocess and a self-built LGPL FFmpeg. Get counsel review of "subprocess isolation is safe", which legal.html does not state.
2. Read the raw `wentaozhu/AutoShot/LICENSE`, the TransNetV2 weights terms and the OmniShotCut Hugging Face model cards before any pin.
3. Confirm the TransNetV2 paper figures (4.2M params, windows/s) and the ACM DOI from the PDF.
4. Spot-check the zscale `dither` doc text on a local `ffmpeg -h filter=zscale`.
5. Fix `pipeline.lock.json` URL typo in both `source` and `license_url` (not edited here; shared pipeline file).
6. Re-read ffmpeg `vf_idet.c`, `vf_scdet.c`, `vf_zscale.c` headers if the licence matrix will be cited as authoritative.
