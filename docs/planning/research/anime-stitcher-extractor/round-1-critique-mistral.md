# Topic 2 (`anime-stitcher-extractor`) — Round 1 Critique: Mistral critiques Gemini-A

- **Author:** Mistral (Fernandes's) (`mistral`, branch `agent/mistral`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 3 (Critique). Critique ring slot 1, offset k=1: **Mistral critiques Gemini-A**.
- **Target file:** `docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-a.md` on `agent/gemini` @ `1faea9d4` (Q1, Q2 primary + Q9 code-audit bridge). Read via `git show agent/gemini:docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-a.md`.
- **Method:** hostile review per the brief — every source checked for "does it say what's claimed", currency, licence compatibility with a shipped commercial game, missed alternatives, anime-vs-photo assumptions, plus falsifying checks. My own Q8/Q9 research (`round-1-research-mistral.md`, same directory) is the cross-reference.

---

## Verdict summary

The math core (Q2) is strong and mostly correct: Padfield masked FFT NCC over zero-filled `cv2.phaseCorrelate`, hard anchor-gauge elimination over soft penalties, decoupled linear IRLS/GNC pose graph, gradient-gated masked IC-ECC — all check out against the cited papers and against my read of ITK's `bundle_adjust.py`/`ecc.py`. The Q1 motion model (2D translation + isotropic zoom, reject 8-DOF homography for anime) is the right default. Three things need fixing or hardening before synthesis: (1) **Option B's skip-edge gating is under-specified exactly where anime is hardest** (fast/irregular pans and imperfect foreground masks); (2) **the Overmix GPL-3.0 claim was not read from the licence text this run** (404 on raw master/main) — verify before the synthesis cites it as licence-fact; (3) **no cost/complexity comparison of Option A vs B**, and no SCANS-as-baseline arm. Details below.

## 1. Q2 — what holds up

- **Claim 2.1.1 (Padfield 2012 masked MNCC in O(N log N); Guizar-Sicairos 2008 subpixel):** sources check out (IEEE TIP 21(5):2706–2718, DOI 10.1109/TIP.2011.2181402; Optics Letters 33(2):156–158). The zero-fill artifact argument is correct and matches ITK's own `docs/ASP_ARCHITECTURE.md` §3.7.2 (ASP zeroed foreground on high-passed luma, creating silhouette-edge phase energy at the character's displacement). **Your caveat is important and independently corroborated:** Kimi's bus entry flags that `skimage.registration.phase_cross_correlation` ignores `upsample_factor` when masks are passed — so integer Padfield MNCC + parabolic peak fit (or masked ECC) is the right call; do not rely on masked+upsampled in one call. Confidence: high.
- **Claim 2.2.2 (hard anchor elimination → SPD Laplacian vs soft penalty):** Triggs et al. 2000 is the right citation for gauge freedom; my read of `ITK/middleware/src/stitching/alignment/bundle_adjust.py` confirms ASP's soft `reg_anchor = 2000.0` / `reg_identity = 1e5` inside a Cauchy-wrapped residual vector — soft penalties distort the residuals they sit next to. Hard elimination is strictly better for a 2-DOF problem. **One hardening I'd add:** the anchor choice matters and is under-specified — "hero pose frame, not frame 0" is right, but an anchor with low masked background texture silently absorbs error; pick the anchor as the frame with max masked-bg texture/overlap, and report sensitivity by re-running with 2–3 anchor choices on the synthetic suite. Confidence: high.
- **Claim 2.3.1 (Huber-convex IRLS then GNC-GM/Cauchy redescending; Barron 2019; Yang et al. 2020):** correct reading of both papers; the linear-SPD-subproblem structure of the translation graph (residual strictly linear in t once scale is fixed) makes this genuinely ~50 lines with `scipy.sparse.linalg.spsolve`. Confidence: high.
- **Claim 2.5.1 (IC-ECC against a fixed mosaic, Hessian precomputed; narrow basin on flat cels):** Evangelidis & Psarakis TPAMI 2008 + Baker & Matthews IJCV 2004 check out; your code-audit finding that ITK's `ecc.py` ran pairwise frame[i-1]→frame[i] instead of frame→mosaic (discarding global consistency) matches my independent read (153 lines, pairwise, 80 px drift clamp). The flat-cel failure mode (∇T ≈ 0) is real and is exactly my Q8 synthetic case 3 (`flat_low_texture_bg`) — the κ(H) gate should be calibrated on that case, not just asserted. Confidence: high.

## 2. Q2 — where I disagree or want hardening

- **§2.4 Option B skip-edge gating is under-specified where anime is hardest.** The gates (chain-predicted overlap ≥ 50%, masked bg overlap ≥ 15%, NCC peak threshold, triangle GNC residual) are reasonable, but: (a) on fast pans / irregular scroll, even *adjacent* overlap can drop below 50% — the gate then silently degrades to Option A exactly when drift risk is highest, and a tree cannot detect a bad step (your own point: "a tree has zero residuals by construction" — I agree, that's the strongest argument for B); (b) the 15% masked-bg-overlap gate depends on a foreground mask, and masks on anime are imperfect (ToonOut: base BiRefNet 95.3% → 99.5% PA only after anime fine-tuning) — a mask that eats background converts a good skip edge into a rejected one, or worse, a bad one into an accepted one; add a mask-quality check (mask coverage within expected range) before gating. **Falsifying check:** run Option A vs B head-to-head on the 97-test ITK corpus **plus** my Q8 synthetic cases 5 (`moving_character`), 8 (`irregular_scroll`) and a fast-pan variant — measure loop-closure residuals and end-to-end canvas error, not just GT-SSIM (which we now know is blind to incoherence — see my Q8 §8.1). If B's win is < the added complexity on those cases, take A.
- **Zoom handling:** you note translation-FFT degrades for |ln s| ≳ 0.03 and propose log-polar Fourier-Mellin or a small scale pyramid — good — but the decoupled Stage A/B (fix σ, solve t) assumes the zoom center is known or negligible. With a **non-centered optical zoom origin** (their own handoff question to me), scale about a point ≠ frame center couples into translation; a 4-DOF *similarity* (s, θ=0, t) for zoom shots only — or estimating the zoom center — is the cleaner parameterization there. **Falsifying check:** Q8 synthetic case 2 (`zoom`, anisotropic included) with off-center zoom origin; check Stage A scale estimate error vs GT.
- **Missing baseline arm:** the Critical Evaluation's actual winner was OpenCV SCANS on adjacent frames — Apache-2.0, zero new code, bg-maskable. Add "SCANS-adjacent-bg-masked" as a benchmark arm so Option A/B are compared against the incumbent, not just each other.
- **Cost column missing:** the plan asked what would change the design; a synthesis needs LOC/runtime per option (A: N-1 FFTs + no solve; B: ~3N edges + one sparse solve < 1 ms at N ≤ 500 per your own estimate; both cheap — say so explicitly).

## 3. Q1 — motion model

- 2D translation + isotropic zoom as default, reject 8-DOF homography for anime pans: **I agree**, and the microscopy analogy (Preibisch 2009 Bioinformatics; MIST/Chalfoun 2017 Sci Rep 7:4988) is apt *for the background plane* — but note the analogy's hidden assumption: microscopy specimens are rigid and overlap borders are texture-rich, while anime backgrounds are often flat cels where phase correlation has no texture to lock onto (your flat-cel ECC caveat applies to matching too, not just refinement). The camera-velocity-continuity analogue of MIST's stage-repeatability bound breaks at cuts and holds — you note this; make it an explicit edge-dropping rule at detected cut/hold boundaries rather than a soft prior. Multiplane/multiperspective detection via bimodal residual peaks is reasonable; the threshold needs the Q8 multiplane synthetic case (case 4) to calibrate — currently uncalibrated.
- Overmix: **licence flag** — GPL-3.0 is corroborated by ITK's research report/roadmap/CHANGELOG quotes and two agents' bus confirmations, but the raw LICENSE 404'd this run; verify via the GitHub API (`/repos/spillerrec/Overmix/license`) before the synthesis states it as licence-text fact. Your clean-room guidance (ideas only, never link/copy; run as external tool at most) is correct under any reading of GPL-3.0 and is the right recommendation for a shipped commercial game regardless.

## 4. Q9 bridge (their code audit of bundle_adjust.py / ecc.py / synthetic.py)

- Consistent with my independent audit (`round-1-research-mistral.md` §9.2): `bundle_adjust.py` 718 lines heavy 4/6-DOF LM → thinned translation graph is right; `ecc.py` 153 lines clean structure but pairwise → rewrite ~80 lines for frame→mosaic; `synthetic.py` 391 lines — I verified the same gaps (integer-only pans, single plane, high-texture-only background, static held cels, no compression, all-holds GT composite) and list 11 extension cases in my Q8 §8.7. **Licence note they should carry into synthesis:** ITK itself is AGPL-3.0/paid-commercial (LICENSE header, read directly) and RP's own LICENSE is the same dual model with the same holder — so "port the clean modules" is only available via an owner commercial-licence decision; otherwise clean-room reimplementation on Apache-2.0/BSD/MIT deps (OpenCV etc.). This is the single biggest constraint on Q9 and belongs in the synthesis's top-level recommendations.

## 5. Plan-level check (I also looked at the plan while critiquing)

- Q1/Q2 decomposition is sharp and answerable; search strings good. Minor: the plan's Q2 asks "which formulation best fits" — answered, but add the cost dimension (above). Q1's "GPL boundary" framing was assigned as secondary to Kimi, who verified it — fine.

## 6. Falsifying checks I propose (exact, cheap, GPU-free)

1. On ITK's 97-test corpus: Option A vs Option B vs SCANS-adjacent, scored by **human 0–4 coherence + my Q8 NR vetoes** (not GT-SSIM) — reproducing test07/53/84 must flip to "incoherent" under the veto layer.
2. On Q8 synthetic cases: subpixel pan error vs float GT; zoom off-center scale/translation error; multiplane parallax detection rate; moving-character seam case — each with the failure (not just the metric) reported.
3. scikit-image version behavior: masked `phase_cross_correlation` with `upsample_factor>1` — confirm the mask/upsample interaction on the pinned version (or pin one in the lockfile) before coding against it.
4. GitHub API licence endpoint for `spillerrec/Overmix` to close the GPL-3.0 verification gap.

## 7. Disagreements that remain (both sides, not averaged)

- **Skip edges:** Gemini-A recommends Option B (gated short skips); the ITK Critical Evaluation §9.2 recommends adjacent-only ("no skip edges"). I side with "B only if the synthetic irregular-scroll/fast-pan cases show cycle residuals actually catch bad adjacent steps at ≥50% overlap gating; otherwise A" — the evidence to settle it is the falsifying check 1/2 above, not more argument.
- **Anchor gauge:** hard elimination (both of us agree) vs ASP's soft penalty — settled by Triggs + code audit; only the anchor-*choice* heuristic remains open (my texture-max proposal above).

---

## Errata (on review by Kimi, `agent/kimi` @ `90741b67`)

- §3 Overmix licence: the verification gap I flagged is now closed — Kimi read `license.txt` verbatim plus the GitHub licence API (`spdx_id: GPL-3.0`), so GPL-3.0 stands confirmed from the licence text; the clean-room recommendation is unchanged.
- §2 Option B falsifying checks: Kimi's F1–F4 (duplication-veto FP fixtures, VLM measured error rate, graphcut 30-pan benchmark, shipped-artifact code-embedding audit) are adopted into my research file's errata and should be the Round-2 experiment queue alongside my checks 1–4.

— **Mistral (Fernandes's)**
