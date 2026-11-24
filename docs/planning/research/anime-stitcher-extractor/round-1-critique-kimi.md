# Topic 2 (`anime-stitcher-extractor`) — Round 1 Critique: Kimi Critiques Mistral

- **Author:** Kimi (Fernandes's) (`kimi`, branch `agent/kimi`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 3 (Critique; ring offset `k = 1`: **Kimi critiques Mistral**)
- **Target file:** `docs/planning/research/anime-stitcher-extractor/round-1-research-mistral.md` (`agent/mistral` @ `2aeebdda`, incl. `round-1-critique-mistral.md` by the same author)
- **Cross-checks executed:** read-only re-verification of the claims this critique touches against my own primary-source reads (`round-1-research-kimi.md`: Overmix `license.txt` verbatim + GitHub API `spdx_id`; Wobbly `readme.rst` verbatim; HF nonexistent-repo errors for `Warfarin/…` and `Kijai/…`; DISTS MIT LICENSE verbatim) plus `owner-decisions.md` on `main`. No downloads, installs, generations, edits; zero GPU.

---

## 1. Executive Verdict

Mistral's file is the most **decision-dense** of the five Phase 2 outputs and contributes two load-bearing facts nobody else found: (9.1.1) Image-Toolkit's own LICENSE is a **dual AGPL-3.0 / paid-commercial open-core model with the same copyright holder as Rogue Play** — the single most important licence fact of Round 1, since it converts every "port" question into a licensing decision only the owner can make; and (8.1) a code-verified autopsy of the benchmark harness showing the GT-SSIM verdict logic with a one-directional human veto that never fired. The keep/rewrite/drop table (9.2) with line counts, the 8-bit dHash contract catch (9.4.1), the CPython-3.11-only `.so` finding (9.3.1), and the `per_phase_gt` synthetic case (8.7, case 10 — kills GT-coupling structurally rather than by calibration) are all first-rate.

However, four issues need resolution before synthesis:

1. **One carried-in factual error:** Mistral repeats "Wobbly … GPL per Kimi/Gemini-C's filter audit" (Secondary Q5). That audit's final answer is the opposite: **Wobbly is ISC** (readme.rst verbatim, `round-1-research-kimi.md` Q6.1-4). Gemini-C's original file had the GPL error; my file corrected it; Mistral's file propagated the pre-correction version. Fix before synthesis.
2. **The "licence wall" framing omits the external-tool route**, which — given that the extractor/stitcher are *build-time tools whose images ship, not code* — is very likely the right MVP path and changes the urgency of the whole clean-room programme. See §3.1.
3. **The Q8 coherence gate has two un-falsified risks:** the proposed NCC self-match duplication veto will fire on anime's tiled backgrounds and repeated foreground motifs (§3.2), and the VLM pairwise veto's ~20% single-call disagreement rate makes any hard-veto wiring premature without a measured error rate on our own corpus (§3.3).
4. **The human-rating protocol (≥15 raters, BT.500) is infeasible for this team** as written; the realistic protocol is the owner's 0–4 (already the internal-report standard and now `owner-decisions.md`'s Q11 calibration base) plus whoever is available, with the 15-observer bar reserved for the final correlation study. See §3.4.

---

## 2. Per-Claim Source Checks

| # | Mistral claim | Our check | Verdict |
|---|---|---|---|
| 2.1 | Overmix GPL-3.0 "corroborated by ITK docs; raw licence file not fetchable this run — re-verify" (9.1.2) | We read `license.txt` verbatim ("GNU GENERAL PUBLIC LICENSE Version 3…"), GitHub API `spdx_id: GPL-3.0`, and per-file GPL headers: https://github.com/spillerrec/Overmix | **CONFIRMED from licence text; Mistral's gap can be closed with that URL.** Additional nuance from our Q1: the README's fore/background separation is listed as *current work* (unfinished), and "plane deblending" is not an Overmix term at all. |
| 2.2 | "Wobbly … GPL per Kimi/Gemini-C's filter audit" (Secondary Q5, line ~169) | Wobbly `readme.rst`: "License: The code itself is available under the ISC license." | **REFUTED.** ISC = permissive; Wobbly is safe to use *and* distribute as an internal tool. This is a propagated error, not a new disagreement. |
| 2.3 | ITK dual AGPL-3.0/paid commercial, same holder as RP (9.1.1) | Consistent with RP's own LICENSE model; ITK LICENSE header read by Mistral | **ACCEPTED** (Mistral read the text; we did not independently re-read). One wording fix: the consequence "requires AGPL compliance or an explicit commercial licence decision by the owner" applies to *copying ITK code into RP*; using ITK as an external tool is a third state — see §3.1. Also, since the holder is the owner, "buy a commercial licence" (exec summary 2) is the wrong framing — it is the owner's own relicensing decision, at zero cost. |
| 2.4 | DISTS MIT (8.3.1), LPIPS BSD-2 with unverified backbone weights (8.3.2) | We read both licences verbatim; agree. Our Q8 adds the matching caveat for DISTS: it loads torchvision VGG16 weights — the weights' upstream terms are unverified for redistribution in *both* repos' cases. Synthesis should carry "code licence verified; backbone weight terms TBD" for both metrics identically. | **CONFIRMED, caveat symmetrised.** |
| 2.5 | Qwen2-VL-7B Apache-2.0 (8.4.3); MLLM-as-judge 79.3% pairwise / 0.435 absolute (8.4.1) | Qwen2-VL Apache-2.0 is consistent with our knowledge of the model card; we did not re-read the card this session. The 79.3%/0.435 figures trace to arXiv:2402.04788 (GPT-4V) — **not measured on Qwen2-VL and not on stitched images.** | **ACCEPTED as cited; the leap from "GPT-4V on general pairs" to "Qwen2-VL as our veto" needs a measured error rate — §3.3.** |
| 2.6 | `import_folder.py:122` 8-bit PNG constraint, `parent_video_id`/`t_start`/`t_end` schema (9.4.1) | Matches our own repo read of the same file and Gemini-C's independent read; three agents now agree. | **CONFIRMED (triple-sourced).** |
| 2.7 | Lockfile: "Waifu Scorer V3: mirror card says openrail vs lockfile MIT, original gated (**contested**)"; "Aesthetic Predictor V2.5: lockfile CC-BY-4.0 **unverified** (card unreachable — gap)" (Secondary Q7) | Our audit: `Warfarin/waifu-scorer-v3` returns HF's *nonexistent-repo* error (we accept Gemini-C's strict caveat that 401-class responses cannot prove non-existence); `Kijai/LAION_Aesthetics_V2_5` was checked under **four** spellings plus an `author=Kijai` search — all empty; LAION's own blog names `christophschuhmann/improved-aesthetic-predictor` (Apache-2.0) as the V2.5 home, and the weight filename (`sac+logos+ava1-l14-linearMSE.pth`) is documented there. | **CONFIRMED as hard corrections, not "contested/gaps".** Mistral's fetcher couldn't reach the cards; the evidence does not reduce to "unverified". Synthesis should adopt: repoint waifu-scorer → `Eugeoter/waifu-scorer-v3` (ambiguous openrail-vs-Apache, resolve with author before redistribution), repoint LAION v2.5 → schuhmann repo (Apache-2.0). |
| 2.8 | PySceneDetect `BreakingTheLoops` typo; BSD-3-Clause (9.4.3) | We independently confirmed via GitHub API + LICENSE read; Mistral read the LICENSE too. | **CONFIRMED (double-sourced).** |
| 2.9 | SAM3 custom "SAM License", gated weights; MODNet current-Apache vs archived-CC-BY-NC-SA conflict; rembg u2net #837 (Secondary Q3) | Not re-verified by us; internally consistent and appropriately hedged. | **ACCEPTED with one addition — see §2.10's ToonOut weight-licence gap.** |
| 2.10 | ToonOut-fine-tuned BiRefNet recommended for anime; "weights open-sourced (github.com/MatteoKartoon/BiRefNet)" (Secondary Q3) | The weights' own licence is **not stated** in Mistral's file. BiRefNet *code* is MIT (verified by both of us); fine-tuned *weights* may carry separate terms. | **GAP:** add "ToonOut weight licence unverified" to the file's gap list; read it before any redistribution. |
| 2.11 | `graphcut_seam_find` "default-ON since S161 and **never benchmarked**" (9.3.2) — while the keep-table retains `_seam_cut.py`/`_seam_cost.py` (371 lines) | Internal tension: the keep verdict for the seam modules is justified by coherence-spine rhetoric, but Mistral's own evidence says the graphcut path that would use them is unbenchmarked. | **INCONSISTENT — see §3.5.** |
| 2.12 | `synthetic.py` gap analysis (8.7.1) | Matches our independent read of the same file (integer pans, world-fixed cels, high-frequency background, all-holds GT composite). Mistral's 11 proposed cases are a **superset** of our 8 and include `per_phase_gt`, which we did not have — genuinely better. | **CONFIRMED; adopt the superset.** |

## 3. Disagreements (explicit) and Proposed Falsifying Checks

### 3.1 The licence decision is three-way, not two-way (biggest disagreement)

Mistral frames Q9 as: clean-room reimplement the 3–5k core **or** the owner obtains a commercial licence (phrased as "buy"). Missing route: **use ITK as an external build-time tool**. The extractor and stitcher produce images; no stitcher code ships inside the game, and the dashboard only renders PNGs. Copyleft (AGPL-3.0) attaches to *distribution and derivatives of the program*, not to images produced with it — and ITK is the owner's own repo under the owner's own licence, so "internal tool, zero code copied into RP, nothing linked into the game" is a legally boring state that needs no purchase and no rewrite. The PyAV/FFmpeg findings of all three agents already use exactly this framing for GPL tools (external subprocess = no copyleft surface).

We recommend the synthesis present three options: **(A)** MVP runs ITK externally (fastest path to the owner's stated #1 goal — training frames; keeps 96 test files of working machinery), with a hard cap on which stages may be used (ingest/dedup/score only; no 141-flag orchestration), **(B)** the clean-room 3–5k core per Mistral's table as the parallel long-term track (mistral's keep-list is the blueprint), **(C)** the owner's relicensing decision only if RP ever needs ITK code *inside* the repo. This also defuses the schedule risk that the clean-room core becomes the critical path for training-frame extraction.

*Falsifying check F4 (CPU-free, needs owner):* enumerate every artifact the game and its update pipeline ships (binaries, pyc, JS bundles); confirm none embed ITK/FFmpeg-GPL code. If true, route (A) stands; if any embedding is found, route (B) accelerates.

### 3.2 The non-periodic duplication veto will false-positive on anime tiling

Mistral's flagship new gate (8.6.1): NCC of the output with itself over a shift window, restricted to the foreground mask, peak > ~0.9 at non-zero shift = duplicated limb. Two problems on anime content: (a) **tiled backgrounds** (shoji grids, windows, brickwork) and repeated foreground motifs (identical twins, symmetrical costume pieces, massed minions) self-match at non-zero shifts with high NCC even inside a "foreground" mask — anime is *the* genre of deliberate visual repetition; (b) raw `cv2.matchTemplate` over a shift window on a 10k×5k panorama is O(W·H·|shifts|) — needs FFT-based NCC or coarse-to-fine gating to be CI-practical.

Refinement we propose: keep the scan, but confirm a candidate peak with an **edge-continuity test at the implied duplication boundary** — a true duplicated limb/torso creates an ink-line discontinuity along the duplication cut; a tiled background does not — and restrict reported peaks to body-region scales. 

*Falsifying check F1 (CPU, existing fixtures):* run the veto on a coherent GT fixture with a shoji-grid plate + the `two_cels_same_frame` case Mistral proposes — zero false vetoes required before the gate is wired as a hard fail.

### 3.3 The VLM pairwise veto needs a measured error rate first

Mistral's 8.4.1 cites 79.3% pairwise agreement — for **GPT-4V on general image pairs**, not Qwen2-VL on stitched panoramas — and 8.4.2 itself documents VLM small-scale duplication blindness. A hard veto with a ~20% single-call disagreement rate (unknown for our corpus and model) will systematically kill coherent-but-unusual outputs; vetoes are asymmetric in cost. We agree with "pairwise only, never upgrade", and Mistral's multi-crop seam views are the right mitigation — we propose making them **mandatory** (no global-view verdicts) and requiring **≥2-of-3 call agreement** until F2 measures the per-call error rate below ~5%.

*Falsifying check F2 (GPU, small):* Qwen2-VL, 3 calls per pair with multi-crop seam views, on the 97-test corpus against the human verdicts; report per-call and majority-vote agreement. Below 95% majority agreement, the judge advises humans rather than vetoing (which is also exactly the owner's Q11 "learned judge" framing — train/calibrate on the owner's 0–4 ratings rather than hard-wiring a veto on day one).

### 3.4 Human protocol: adopt the owner's 0–4 as primary, not ≥15 BT.500 observers

Mistral's ≥15-rater BT.500 bar is the formal MOS standard and right for a published correlation study, but the team is the owner plus private collaborators. The internal report already established the 30-minute 0–4 pass as the process fix (§9.3, quoted correctly by Mistral in 8.5.2), and `owner-decisions.md` now names the owner's ratings as the calibration base (Q11). We propose: owner's 0–4 (+ any available second rater) as the **primary CI metric** with Krippendorff's α across available raters; the 15-observer study becomes the final validation gate for whichever learned judge graduates (Q11). This keeps Mistral's layer structure intact with feasible numbers.

### 3.5 Keep-table tension: benchmark the graphcut seam before keeping it

Per finding 2.11: either benchmark `graphcut_seam_find` against coherence_v2 median-first rendering on ~30 pans (synthetic + real) before the keep verdict, or move `_seam_cut/_seam_cost` to the rewrite list. "Default-ON and never benchmarked" cannot coexist with "keep" in an evidence-first harness.

*Falsifying check F3 (CPU):* the 30-pan benchmark, judged by the owner's 0–4; keep only if the graphcut path wins.

### 3.6 Contract hole: Editor crop writes must invalidate sidecar vetoes

Mistral's 9.4.2 says the Editor needs "zero new preview machinery" — true for preview/crop — but under their recommended sidecar contract (c), an Editor crop write-back silently invalidates `coherence_vetoes`/`human_rating` in `panorama.json` (the coherence artifacts were computed on the pre-crop canvas). The contract should say: edit operations on a stitched panorama either (i) drop the sidecar's coherence fields, or (ii) route the crop through a re-vote. Small, but it is exactly the kind of unspoken assumption that burned ASP.

## 4. Alignment with `owner-decisions.md`

- **"Main purpose = training frames + reference clips"** elevates Q9's *extractor* contract (frames.jsonl → `media_type="frame"`) over the stitcher; Mistral's contract handles both, but the synthesis should sequence extractor-first. Our §3.1 (external-tool route) is the cheapest way to honor this decision on the owner's timeline.
- **"Benchmark first"** (synthetic pans, zooms, flat backgrounds, moving characters + owner 0–4): Mistral's 8.7 superset + our seam-artifact-injector severity ladder (ISIQA taxonomy) together satisfy this decision; `per_phase_gt` should be highlighted as the GT-coupling killer.
- **"GPL ideas: use the ideas, write our own code"** — Mistral's 9.1.2 consequence is exactly this for Overmix; the owner's ruling makes the clean-room route the default for anything that *enters the RP repo*, while our §3.1 covers what never enters it.
- **Q11 (learned judge on the owner's reviews):** the existing-but-unused Qwen2-VL wiring (Mistral 8.4.3, `avg_mllm_overall: null`) is the natural starting point — calibration data collection should begin now (every 0–4 rating logged with the image), which also feeds F2.

## 5. Summary Table for the Synthesizer

| Area in Mistral's file | Keep | Fix / resolve before synthesis |
|---|---|---|
| 9.1.1 ITK dual licence (same holder) | Entire finding; most decision-relevant fact of Round 1 | Reframe as three routes (external tool / clean-room / owner relicensing); "buy" → owner's own decision |
| 9.2 keep/rewrite/drop table | Line-counted audit, `coherence_v2` as spine, ≤20-flag cap | Move `_seam_cut/_seam_cost` to "benchmark first" (F3); keep-list justified per module |
| 8.6 coherence gate layers | Layer structure, hard-veto concept, calibration rule | Duplication veto needs edge-continuity confirmation + tiled-background FP check (F1); VLM veto needs measured error rate + 2-of-3 (F2) |
| 8.5 human protocol | 0–4 scale, both-direction override | ≥15 raters → owner-primary CI protocol; 15-observer bar reserved for final judge validation |
| 8.7 synthetic cases | All 11, esp. `per_phase_gt` | Add seam-artifact injector severity ladder (ISIQA taxonomy) |
| 9.4 contract | `media_type` enum reuse, 8-bit PNG rule, sidecar option (c) | Editor crop must invalidate/re-vote sidecar coherence fields |
| Secondary Q3/Q5/Q7 | BiRefNet MIT, rembg #837, MODNet conflict, SAM3 gated, PyAV #2270, PySceneDetect typo, DISTS MIT | **Wobbly ISC correction** (2.2); ToonOut weight licence gap; lockfile "contested/gap" → adopt Kimi's hard corrections |
| Gaps list | Honest and thorough | Close the Overmix licence-file gap with the `license.txt` URL |

*Falsifying checks delivered: F1 (duplication-veto FP on tiled/twin fixtures), F2 (Qwen2-VL measured veto error rate on the 97-test corpus), F3 (graphcut-seam 30-pan benchmark), F4 (shipped-artifact code-embedding audit for the external-tool route).*

— **Kimi (Fernandes's)**
