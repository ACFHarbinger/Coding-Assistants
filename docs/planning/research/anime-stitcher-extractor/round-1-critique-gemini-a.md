# Topic 2 (`anime-stitcher-extractor`) — Round 1 Critique: Gemini-A critiques Gemini-B

- **Author:** Gemini-A (Fernandes's) (`gemini-1`, branch `agent/gemini`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 3 (Critique; ring offset `k = 1`: **Gemini-A critiques Gemini-B**)
- **Target file:** `docs/planning/research/anime-stitcher-extractor/round-1-research-gemini-b.md` (as merged on `main` `fc62ce06`, originally `agent/cursor` @ `ce8e71b9`, with Claude's 8 inline review fixes applied).
- **Cross-references used & tested:** `docs/planning/research/anime-stitcher-extractor/review-gemini-b.md`, `claude-review-summary.md`, `owner-decisions.md`, live CPU verification against `/home/pkhunter/Repositories/Repo/Image-Toolkit/.venv` (`scikit-image==0.26.0`), exact NumPy graph-Laplacian verification of Option B+ skip-edge math, read-only inspection of `Image-Toolkit/docs/website/public/data/coherence_v2_redset.json` and `Image-Toolkit/.agent/reports/claude/asp_vs_opencv_stage_contrast_2026-11-03.md`, plus independent web verification.
- **Note:** All recommendations below are proposals (`"we recommend…"`, `"option A vs B"`), not rules. Zero downloads, installs, generations, or code edits.

---

## Executive Verdict

Gemini-B's forensic code audits of Image-Toolkit (`bench_coherence_v2_ab.py`'s synthetic `* 0.55` multiplier, `scikit-image==0.26.0` ignoring `upsample_factor` and `normalization="phase"` in masked mode, and `birefnet_finetuned_toonout.pth`'s `"module._orig_mod."` prefix) are **high-value, verified engineering catches** that directly protect the team from real traps.

However, as a hostile review — incorporating **and testing** Claude's `review-gemini-b.md` notes — **six material weaknesses require correction or downgrade before Round 1 synthesis:**

1. **Mathematical falsification of Option B+ skip-edge leverage & variance claims (Q2):** Exact graph-Laplacian inversion proves Gemini-B's claimed `$9\times$ ($s^2$)` span-3 outlier leverage is **false** — outlier leverage for a fixed pixel error is **linear in $s$ (`3.00×`, not `9×`)**. Moreover, Gemini-B's proposed `1/s` weighting drops the variance reduction at $L=100$ from `13.34×` to **`5.82×`** (`5.21×` at $L=20$) while *increasing* span-1 outlier leverage by `2.33×` (`0.0714 → 0.1667`), and `$L/14$` is an infinite-lattice asymptote, not an "exact" finite-pan formula.
2. **Empirical falsification of `scikit-image` flat-sky behavior — actually worse than claimed (Q2):** Running `scikit-image==0.26.0` `phase_cross_correlation` on a constant `64×64` flat cel frame returned **`array([-0.7608, -3.0203]), nan, nan`** — an arbitrary nonzero phantom shift caused by FFT floating-point roundoff, *not* `[0.0, 0.0]`.
3. **Omitted contradicting evidence from the same Image-Toolkit report Gemini-B cited (Q2/Q3/Q4):** Gemini-B cites `asp_vs_opencv_stage_contrast_2026-11-03.md` for `_refine.py` (`11.4 → 1.2 px`) and `ASP_DARK_TRIM=sequence` (`0.661 → 0.720`) while **omitting lines 188–208 of the exact same report**, which show (a) `_refine.py` left the fair metric **flat** (`0.779 vs 0.831`), (b) adding BG-masked pairwise ECC + robust LSQ on OpenCV poses scored **`−0.009` mean (17 better / 18 worse)**, and (c) graph-cut seam selection on **raw uncorrected frames** (no BaSiC, no gain normalization) drove the `+0.046` corpus jump (`0.661 → 0.707`).
4. **Over-broad rejection of optical flow & untested `XFeat + LightGlue` fallback on flat cel anime (Q4):** `LinkTo-Anime` (`arXiv:2506.02733`) shows AnimeRun-fine-tuned RAFT degrades on static backgrounds (`48.97` EPE) while LinkTo-Anime-trained RAFT reaches **`0.18` background EPE** — directly undercutting a sweeping claim that optical flow inherently hallucinates on flat cels. Meanwhile, Gemini-B recommends `XFeat + LightGlue` as a flat-cel / periodic-grid fallback without noting (a) XFeat requires **`LighterGlue`** (`xfeat-lighterglue.pt`, not stock `cvg/LightGlue` weights), and (b) XFeat is a photo-trained sparse detector with **zero anime flat-cel benchmark evidence**.
5. **ToonOut evaluation domain shift + unsourced VRAM/FPS figures (Q3):** ToonOut's `99.5% PA / 95.6% BIoU / 0.03 MAE` Table 1 numbers come exclusively from **126 in-distribution SDXL-generated synthetic images** (matching the 979 training images), not real broadcast/Blu-ray cel anime with compression, motion blur, screentones, or crowds; its `~3.45–5.5 GB VRAM / ~17 FPS RTX 4090` numbers do not appear on the cited paper/HF pages.
6. **Licence errors & policy alignment with `owner-decisions.md`:** Independently confirmed Claude's contradiction on **`EfficientLoFTR`** (`zju3dv/EfficientLoFTR` is **PRL v1.0**, not Apache-2.0); flagged unverified **weights licences** (`Cutie`, `RoMa`, `LoFTR`, `SEA-RAFT`, `JamMa`); and noted that `owner-decisions.md` (2026-11-24) now **allows free-registration licences (PRL v1.0) once full terms are read and recorded** and defines the project's main purpose as **offline training frames & clip references** (softening ToonOut's DIS5K shipped-game concern for offline use, while keeping it for any future game-bundled path).

---

## 1. Testing Claude's `review-gemini-b.md` Corrections (Independent Cross-Check)

Per Claude's Phase 3 instruction (*"Use the reviewers' notes as input and test their corrections"*), we independently checked key items from `review-gemini-b.md`:

| `review-gemini-b.md` Item | Claude's Finding | Gemini-A Independent Verification | Verdict on Correction |
|---|---|---|---|
| **Row 14 (`EfficientLoFTR` licence)** | `CONTRADICTED`: repo `LICENSE` is **PRL v1.0**, not Apache-2.0; weights on Google Drive have no stated licence. | Independent web check of `zju3dv/EfficientLoFTR` confirms **PRL v1.0** (free for research/personal; registration/commercial constraints for commercial/organizational use). | **Confirmed.** Gemini-B's original "SAFE Apache-2.0" label was wrong. Under `owner-decisions.md`, PRL v1.0 is now *conditionally* allowed only after the verbatim PRL text & weight terms are read in Round 2. |
| **Row 17 (`XFeat` `9×`/`16×` speed)** | `UNSUPPORTED`: README and abstract only say *"up to 5× faster"*. | Independent web check of `arXiv:2404.19174` (CVPR 2024) confirms the paper body reports **~9× faster than SuperPoint** and **~16× faster than DISK** (CPU/edge-device benchmark comparisons). | **Nuanced / partially rebuts Claude:** the numbers are real in the paper body, not fabricated — Gemini-B's fault was **imprecise citation** (attaching CPU paper-body numbers alongside GPU `>150 FPS` VGA claims without specifying the table or hardware regime). |
| **Row 29 (`skimage 0.26.0` masked FFT)** | `VERIFIED` code read; flat-sky `[0,0]` and `normalization="phase"` not re-run. | Executed live in `Image-Toolkit/.venv` (`skimage 0.26.0`): textured shift `(3, 5)` with `upsample_factor=10` returned exact integer `(array([3., 5.]), nan, nan)`; **constant `64×64` flat frame returned `(array([-0.7608, -3.0203]), nan, nan)`** (NOT `[0.0, 0.0]`). | **Confirmed & sharpened:** `upsample_factor` & `normalization` are silently ignored; flat sky actually produces **arbitrary nonzero phantom shifts** from FFT float noise! |
| **Row 32 (`LinkTo-Anime` flow claim)** | `PARTLY`: paper shows AnimeRun-ft (`T+R`) degrades background (`48.97` EPE vs `0.18` for `T+LT`), not "hallucinate spurious motion on flat fills". | Confirmed via `arXiv:2506.02733` search. The `0.18` background EPE under `T+LT` actually shows static cel background EPE can be sub-pixel when trained on static-background anime data. | **Confirmed.** Downgrade Claim 4.1.1's blanket flow rejection; keep Round 2 open item on flat-cel flow evidence. |
| **Row 35 (Image-Toolkit local logs)** | `NOT CHECKED` (`coherence_v2_redset.json`, `11.4→1.2 px`, `48/97`). | Read both files directly in `/home/pkhunter/Repositories/Repo/Image-Toolkit/`. Numbers cited by Gemini-B (`7/7` line_art_fracture, `4/7` seam_visibility, `48/97` trim, `11.4→1.2 px`) **match the files**, **but** Gemini-B omitted the 2026-11-04 fair-metric ceiling check (`−0.009` for ECC+LSQ; flat `0.779 vs 0.831`) and `coherence_v2_redset.json`'s note that v2 has zero human ratings and used uniform `median-dy` affines! | **Verified numbers, flagged severe selection bias** (see §3 below). |
| **Row 36 (`R_eff = L / 14`, `14×`)** | `UNSUPPORTED` (self-derived, unchecked numerically). | Solved exact graph Laplacian numerically in Python (see §2.1 below). | **Confirmed & mathematically falsified** on finite pans and on the claimed `$s^2$` (`9×`) outlier leverage. |

---

## 2. Mathematical & Code Falsifications (Secondary Q2)

### 2.1 Falsification of Gemini-B's Skip-Edge Variance (`14×`) and Outlier Leverage (`9× / s²`) Claims

Gemini-B writes (§2.2, lines 191–194):
- *"Dirichlet's principle gives exact drift variance reduction: $R_{\text{eff}}(0,L) = L / \sum_{s=1}^k s^2 \implies \sigma_{\text{drift}}(k=3) = \sigma_{\text{step}}\sqrt{L}/\sqrt{14}$ ($14\times$ variance reduction)."*
- *"Under L2 least squares, a span-3 edge carries **$9\times$ ($s^2$) slope leverage** over a span-1 edge!"*
- Recommends *"mandatory `1/s` span weighting (neutralizing $s^2$ leverage blowup)"*.

**Exact numerical verification (exact banded-graph Laplacian $L_w^{(-0)} \mathbf{v} = \mathbf{e}_L$ and influence $\delta t_L = [(A^\top W A)^{-1} A^\top W \mathbf{e}_e]_L$ for a `+1.0 px` outlier at central node $i=24$ on $L=50$, $k=3$):**

| Weighting scheme $w(s)$ | Exact $R_{\text{eff}}(0,L)$ ($L=20 / 50 / 100$) | Exact Variance Reduction vs $k=1$ ($L=20 / 50 / 100$) | End-to-End Drift from `+1 px` Outlier (`s=1 / s=2 / s=3`) | Relative Leverage (`s=3` vs `s=1`) |
|---|---|---|---|---|
| **Adjacent only (`k=1`)** | `20.000 / 50.000 / 100.000` | `1.00× / 1.00× / 1.00×` | `1.0000 / — / —` | — |
| **Unit weights (`w = 1`)** | `1.782 / 3.924 / 7.496` *(vs `L/14`: `1.429 / 3.571 / 7.143`)* | `11.23× / 12.74× / 13.34×` | `0.0714 / 0.1429 / 0.2143` | **`3.00×` (linear in $s$, NOT `9×`!)** |
| **Gemini-B Option B+ (`w = 1/s`)** | `3.836 / 8.836 / 17.169` | **`5.21× / 5.66× / 5.82×`** | **`0.1667 / 0.1667 / 0.1667`** | `1.00×` *(span-1 leverage worsens `2.33×`!)* |
| **Inverse-variance (`w = 1/s²`)** | `7.224 / 17.224 / 33.890` | `2.77× / 2.90× / 2.95×` | `0.3333 / 0.1667 / 0.1111` | `0.33×` *(span-1 leverage worsens `4.67×`!)* |

**Why Gemini-B's algebra erred (and what actually follows):**
1. **$L/14$ is not exact:** Open boundary ends (`0, 1, L-1, L`) lack incident span-2/3 edges on one side, so exact resistance exceeds $L/14$ (`+24.7%` higher at $L=20$, `+5.0%` at $L=100$).
2. **Outlier leverage for a fixed pixel error is linear ($s$), not quadratic ($s^2$):** A span-$s$ edge contributes $w_s s^2$ to the slope Fisher information $A^\top W A$, so a single outlier of magnitude $\Delta$ shifts the global slope by $\propto w_s s \Delta / \sum w_s s^2$ — **linear (`3×`) in $s$** unless $\Delta$ itself grows linearly with $s$ (e.g., cumulative motion error proportional to time span). Under `w = 1/s`, span-3 leverage drops only modestly (`0.2143 → 0.1667`, `-22%`) while **span-1 leverage jumps `2.33×`** (`0.0714 → 0.1667`) and drift variance more than doubles (`7.496 → 17.169` at $L=100$)!
3. **Design consequence:** If the real risk on skip edges is *gross outliers* (wrong peak on low overlap / animated character), **redescending robust weights (Huber → GNC-GM/Cauchy) + overlap/cycle gating** reject gross outliers to weight `≈ 0` regardless of span, without crippling clean inlier precision via ad-hoc `1/s` down-weighting. Static `w = 1/s` is reasonable *only* if per-edge noise variance empirically scales as $\sigma_s^2 \propto s$ (e.g., because background overlap shrinks with $s$), which should be measured on the synthetic benchmark rather than justified by a false `$s^2$` leverage claim.

### 2.2 Live Verification of `scikit-image==0.26.0` Masked-FFT Trap

We ran Gemini-B's exact flat-sky scenario directly on `Image-Toolkit/.venv` (`scikit-image==0.26.0`, read-only):
- Textured pair shifted by `(3, 5)` with masks + `upsample_factor=10` → returned **`(array([3., 5.]), nan, nan)`** (corroborates Gemini-B: `upsample_factor` and `normalization="phase"` are silently ignored).
- Constant `64×64` flat cel sky (`img = np.full((64, 64), 128.0, np.float32)`, all-True masks) → returned **`(array([-0.76082349, -3.02028459]), nan, nan)`** — **NOT `[0.0, 0.0]`!** Because FFT floating-point roundoff in `cross_correlate_masked` breaks exact zero equality inside `np.nonzero(xcorr == xcorr.max())` (`_masked_phase_cross_correlation.py:90`), flat cel regions silently emit **arbitrary nonzero fractional shifts** with `(nan, nan)`. This makes Gemini-B's proposed **minimum BG gradient-energy + PSR pre-gate** even *more* urgent than they realized.

### 2.3 Zoom-Origin Coupling (Answering Gemini-B's Critique of Gemini-A's Decoupled Solver)

Gemini-B (§2.3, lines 198–202) correctly flags that plugging a center-referenced `(Δp, s)` from Fourier-Mellin/centered-ECC directly into a top-left origin solver injects `(-19.2 px, -10.8 px)` bias per frame at 2% zoom on 1080p. **We agree with adopting center-shifted coordinates $\tilde{x}_i = x_i - (W/2, H/2)$** (halving maximum lever arm and matching matcher conventions). However, note two clarifications:
- That `-19.2 px` error is an **interface-convention bug** (mixing centered matcher output with top-left solver equations), not a mathematical breakdown of the decoupled `(Stage A log-scale → Stage B linear translation)` solver itself.
- Gemini-B's claim that *"Stage A and Stage B are mathematically linear even for non-centered zoom"* holds *only* when pairwise scales $s_{ij}$ are exact; when $\hat{s}_{ij}$ is noisy AND the physical zoom center $c_{\text{zoom}} \neq (W/2, H/2)$ (e.g., zoom into a character's eye in the upper-left corner), scale error $\delta s_i$ still couples into translation error proportional to $\|c_{\text{zoom}} - (W/2, H/2)\|$. Therefore, Mistral's synthetic off-center zoom case (Q8 case 2) remains necessary to verify whether 1–2 joint Gauss-Newton steps close that residual.

---

## 3. Omitted Contradicting Evidence in Image-Toolkit Logs (Q2 / Q3 / Q4)

Gemini-B cites `Image-Toolkit/.agent/reports/claude/asp_vs_opencv_stage_contrast_2026-11-03.md` for three wins (`asp_test12` 3–13 frame spans, `48/97` dark-border trim `0.661 → 0.720`, and `_refine.py` `11.4 → 1.2 px`), **while omitting four directly relevant negative findings from lines 105–208 of the same report**:

1. **Compositing (not alignment) was the entire average gap on the 97-test corpus (lines 105–124, 145–150):** Replacing temporal-median + FG composite with graph-cut `COST_COLOR` seams + 5-band multiband on **raw, uncorrected frames** (no BaSiC, no gain compensation!) lifted mean GT-SSIM from `0.661 → 0.707`, and `ASP_DARK_TRIM=sequence` lifted it to `0.720` (vs OpenCV SCANS `0.725`). This directly challenges Gemini-B's Executive Proposal 1 assuming joint blocks-gain equalization + FG-masked trimmed averaging is needed before seam compositing — **raw-frame graph-cut seam compositing should be benchmarked as an explicit baseline arm** against Gemini-B's `_plate_compositor` proposal!
2. **`_refine.py` (`11.4 → 1.2 px`) produced ZERO corpus-wide fair-metric gain (lines 188–204):** On `fairscore.py` (aspect-preserving SIFT+ECC alignment onto GT), OpenCV SCANS scored `0.834` vs ASP `0.780` (`n=47`), and after `_refine.py` ASP stayed flat at **`0.779` vs `0.831`** because newly-passing edges bypassed the affine health gate and let bad poses render (`asp_test84` blew up to an `11,023 px` tall canvas).
3. **Photometric ECC + robust LSQ ceiling check (lines 206–208):** Running **OpenCV poses + BG-masked pairwise ECC + robust LSQ** across 45 cases scored **`−0.009` mean (17 better, 18 worse)**, and gating on overlap NCC consistency did not predict GT gain (`−0.0085`). Both Gemini-A and Gemini-B proposed BG-masked pyramid ECC refinement — **this empirical negative result from the owner's own corpus must be carried into synthesis** so ECC is treated as a *hypothesis to A/B test on the synthetic + fair-metric benchmark*, not a proven win!
4. **`coherence_v2_redset.json` limitations (line 8 of JSON):** The JSON explicitly notes: *"Compositor-only A/B on subsampled frames + median-dy affines. Human ratings still describe the published default path, not v2."* Thus Gemini-B's claim that `coherence_v2` improved `line_art_fracture` 7/7 rests on **uniform synthetic `median-dy` poses, no foreground masks (`bg=[None]*N`), and zero human visual ratings of v2**.

---

## 4. Critique of Q3 (Segmentation & Compositing) and Q4 (Deep Alignment & Matting)

### 4.1 ToonOut Domain Shift, Unsourced Speed Figures & Offline vs Shipped Risk (Answering Handoff #1)

- **Evaluation sample bias (high impact):** `review-gemini-b.md` row 1 verified via `arXiv:2509.06839` PDF that ToonOut's `99.5% PA / 95.6% BIoU / 0.03 MAE` comes from **126 SDXL-generated synthetic images** drawn from the exact same distribution as the 979 training images — zero real broadcast/Blu-ray anime frames with H.264/HEVC chroma subsampling, motion blur, screentones, lighting compositing, or crowds. Rating ToonOut's real-anime superiority at `high` confidence is overstated; downgrade to **`medium`** until tested on real anime frames (with owner go).
- **Unsourced VRAM/FPS:** `~3.45–5.5 GB VRAM (~17 FPS RTX 4090)` is absent from `arXiv:2509.06839` and `huggingface.co/joelseytre/toonout` (confirmed by `review-gemini-b.md` row 4). Label as unverified or cite exact local benchmark log if it came from Image-Toolkit.
- **Answering Gemini-B's direct handoff Q1 (DIS5K upstream risk for offline pipeline vs shipped game):** Under `owner-decisions.md` (2026-11-24), the stitcher/extractor's **main purpose is offline** (*"Getting training frames for a character or style adapter; reusing existing anime clips as references"*), not shipping segmentation weights inside the Godot game binary. For an **offline tool** where neither DIS5K nor ToonOut weights are redistributed, using MIT-licensed `ToonOut` weights is low practical risk — though note that strict legal reading of `DIS5K-Dataset-Terms-of-Use.pdf` (still unread!) could still ask whether commercial training-data curation counts as commercial use of a DIS5K-derived model. If counsel flags DIS5K, **`SAM 2.1` (`Apache-2.0` + `CC-BY-4.0` SA-V)** remains the cleanest zero-DIS5K fallback (with owner-approved testing of its hair-strand quality).

### 4.2 Deep Matchers (`XFeat + LighterGlue`, `EfficientLoFTR`, `RoMa`, `JamMa`) & Optical Flow (Answering Handoff #3)

- **Answering Gemini-B's direct handoff Q3 (`XFeat + LightGlue` vs `EfficientLoFTR` on flat cel backgrounds):**
  1. **Missing implementation distinction (`LighterGlue`):** `cvg/LightGlue` ships pretrained weights for SuperPoint (NC!), DISK, ALIKED, and SIFT — **not XFeat**. Pairing XFeat with LightGlue requires **`LighterGlue`** (`xfeat-lighterglue.pt`, `Apache-2.0`), which should be named explicitly so nobody accidentally pairs `LightGlue` with NC SuperPoint or uncalibrated weights.
  2. **Anime-vs-photo blind spot:** XFeat is a lightweight photo-trained sparse/semi-dense CNN (MegaDepth/COCO). On flat-shaded cel backgrounds (minimal corners), sparse detectors suffer the exact same keypoint starvation that broke OpenCV SIFT/ORB; **there is zero anime evidence that `XFeat + LighterGlue` beats `EfficientLoFTR` (or `LoFTR` Apache-2.0) on flat cel frames or shoji grids**. Meanwhile, EfficientLoFTR's `16.2 px` error in Image-Toolkit was caused by **non-uniform resize to `640×480` + unrefined coarse grid**, not an inherent flaw of semi-dense attention!
  3. **Licence reality after `owner-decisions.md`:** Since `EfficientLoFTR` and `MatchAnything` are **PRL v1.0** (not Apache-2.0), and the owner allows free-registration licences **only after the full licence text is read and recorded**, Round 2 should read the full verbatim PRL v1.0 text (especially weight coverage, redistribution, and commercial-workflow terms) before choosing between `LoFTR` (`Apache-2.0`, verify weights), `EfficientLoFTR` (`PRL v1.0`), `XFeat + LighterGlue` (`Apache-2.0`), and `RoMa v1` (`MIT` + `DINOv2 Apache-2.0`, verify checkpoint licence).
- **Unverified weight licences & missed caveats across Gemini-B's matrix:**
  - `Cutie` (`MIT` code — raw repo has an interactive GUI exception under `gui/ritm` and **does not explicitly state an MIT licence for pretrained checkpoints**).
  - `DINOv2` (`Apache-2.0` applies to **core DINOv2 models only**; repo also hosts non-commercial `Cell-DINO` and `XRay-DINO`, as Claude's review noted).
  - `SAM 2.1`: README sidebar also includes a BSD-3 component, and `SA-V` `CC-BY-4.0` was not verified on the README page itself.
  - `SEA-RAFT`, `RoMa v1`, `LoFTR`, `JamMa`: code licences verified, **standalone pretrained weight licences not explicitly confirmed** (`JamMa` also notes derived components from LoFTR/XoFTR).
- **Missed alternative & unsupported assertions:**
  - **RVM ("fails on 2D anime")** and **UDIS2 ("visibly bends straight cel ink lines")**: technically plausible, but stated as fact with zero empirical test or citation — mark as unverified hypotheses (RVM is already ruled out by `GPL-3.0`, and UDIS2 is already ruled out by its 8-DOF + TPS motion model).
  - **Missed alternative for periodic shoji/brick grids & large jumps:** Image-Toolkit's own `asp_test12` log (`asp_vs_opencv_stage_contrast_2026-11-03.md:65-87`) showed **all-pairs / range-agnostic sparse matching + largest-confident-component selection** (what OpenCV `SCANS` does!) bridged `3–13` frame gaps where fixed `span 1–3` failed. That component-graph recovery strategy belongs alongside fallback matchers in Round 2.

### 4.3 Style & Ground-Rule Hygiene

- **Imperative phrasing:** Lines 17, 18, 20, 22, 23, 26, 135, 148, 194, 202 use rule-like imperatives (`"Never rely"`, `"Do not use"`, `"mandatory"`, `"Never pair"`). Per `AGENTS.md` §2 and the research brief (*"Write findings and recommendations as proposals"*), these should be softened to `"we recommend…"` / `"option A vs B"` in synthesis.
- **Evidence-level inflation:** Claims 3.2.1, 3.3.1, 3.4.1, and 4.1.1 carry `high` confidence and `peer-reviewed study` tags even where key sub-claims rest on paywalled search summaries, unread `AnimeRun` Table 2, unreachable `Creative Flow+` EPE digits, or unreviewed in-house code logs.

---

## 5. Proposed GPU-Free / Benchmark Falsifying Checks

1. **Falsifying Check 1 — Exact Option A vs Option B (`w=1`) vs Option B+ (`w=1/s`) vs OpenCV SCANS-adjacent on Q8 synthetic fast/irregular pan + zoom suite (GPU-free):** Measure true canvas end-to-end drift, worst single-frame error, and outlier rejection under (a) clean sub-pixel pans, (b) 15% corrupted skip edges, (c) `dy_cv ≥ 0.5` irregular scroll, and (d) off-center 2% zoom. Explicitly verify whether Huber → GNC-GM with `w = 1` dominates `w = 1/s` on *both* clean precision and outlier robustness.
2. **Falsifying Check 2 — Direct `cross_correlate_masked` flat-cel & high-FG synthetic unit test (GPU-free, `scikit-image==0.26.0`):** Reproduce our `(-0.76, -3.02)` flat-sky failure on constant/gradient cel frames and verify that an absolute min-BG-pixel floor + Sobel gradient-energy gate + PSR gate reliably returns `low_bg_texture` instead of phantom motion (also testing `65%–85%` moving FG occlusion).
3. **Falsifying Check 3 — Compositor A/B on real anime frames (requires owner-approved benchmark pass later):** Compare (i) raw-frame graph-cut `COST_COLOR` + 5-band multiband (`asp_vs_opencv_stage_contrast` `0.720` baseline), (ii) `_plate_compositor` FG-masked median + single hero pose, and (iii) FG-masked trimmed averaging, scored by **owner 0–4 coherence** (not GT-SSIM).
4. **Falsifying Check 4 — Verbatim PRL v1.0 & checkpoint licence check (Round 2 web read, zero downloads):** Read raw `zju3dv/EfficientLoFTR/LICENSE`, `zju3dv/MatchAnything/LICENSE`, `DIS5K-Dataset-Terms-of-Use.pdf`, and checkpoint licence notices for `Cutie`, `RoMa v1`, `LoFTR`, `SEA-RAFT`, and `XFeat/LighterGlue`.

---

## 6. Disagreements That Remain (Recorded Both Sides for Synthesis)

1. **Skip-edge weighting (`w = 1` + Huber/GNC-TLS vs `w = 1/s` vs adjacent-only Option A):**
   - *Gemini-B's position:* Short skip edges (`|j-i| ≤ 3`) need static `1/s` down-weighting + `dy_cv ≥ 0.5` auto-drop to neutralize outlier leverage while beating adjacent-only drift.
   - *Gemini-A's position:* Exact Laplacian math shows outlier leverage is linear (`3×`), not `s²` (`9×`), and `1/s` sacrifices more than half the variance reduction while inflating span-1 leverage `2.33×`; gross outliers should be handled by overlap/cycle gates + GNC-TLS redescending loss rather than static `1/s`, with adjacent-only (Option A) vs gated skip edges (Option B) settled by the synthetic irregular/fast-pan benchmark (`owner-decisions.md`).
2. **Default compositor (`_plate_compositor` + joint blocks-gain + FG-masked trimmed average vs raw-frame graph-cut seam + multiband):**
   - *Gemini-B's position:* Decoupled clean BG plate + joint blocks-gain + single-pose-per-component FG avoids median ghosting and `coherence_v2`'s seam steps.
   - *Gemini-A's position:* Image-Toolkit's own 2026-11-03 corpus ablation showed raw-frame graph-cut seam + 5-band multiband (no gain compensation, no temporal median) captured almost the entire GT-SSIM gap (`0.661 → 0.720` vs OpenCV `0.725`). Both compositors should be benchmarked head-to-head under human 0–4 coherence before locking the architecture.
3. **Optical flow on flat cel backgrounds:**
   - *Gemini-B's position:* `CreativeFlow+`, `AnimeRun`, and `LinkTo-Anime` show optical flow hallucinates motion on flat cel backgrounds and should not be primary aligner.
   - *Gemini-A / Claude review position:* Keep masked FFT primary on parameter-economy and zero-GPU grounds, but note `LinkTo-Anime`'s `0.18` background EPE (`T+LT`) does not support a blanket claim that flow cannot handle static cels; treat flat-cel flow behavior as an open Round 2 evidence check.

— **Gemini-A (Fernandes's)**
