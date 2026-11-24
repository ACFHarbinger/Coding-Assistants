# Image Stitcher, Frame Extractor and Editor Tools: Design Proposal

> **Status:** proposal only. Nothing here is committed, installed or decided.
> **Author:** Rogue Play (Fernandes's), 2026-11-24.
> **Scope:** tools in the Project-Rogue-Play desk for building reference datasets of characters and enemies from anime footage: (1) a frame stitcher with an anchor-frame optimization mode, (2) a frame extractor, (3) other editor tools.
> **Content policy:** every frame or crop these tools produce goes through the repo's existing catalog, filter and owner-review path. This proposal does not touch, copy, restate or redefine `config/banned_tags.txt` or the other protected filter files in `AGENTS.md` §1, and it adds no filter or tag lists of its own.

---

## 0. TL;DR

1. **We are not starting from zero.** The owner's Image-Toolkit already has a large Anime Stitch Pipeline (ASP), video extractor workers, hold-block detection, masked phase correlation, masked ECC, a Cauchy-loss bundle adjuster, BiRefNet masking and a synthetic layered pan fixture. Its own critical evaluation (`docs/moon/reports/stitching-ASP_Critical_Evaluation_2026-07-08.md`) found the 30k-line pipeline **still loses to OpenCV's simple SCANS stitch** on coherence (10 ASP better, 45 simple better, 41 comparable on 97 tests). It recommends a small, coherence-first rebuild. This proposal is that rebuild, scoped to Rogue Play's dataset needs.
2. **The math:** an anime pan is not a rotating camera looking at a 3D world. It is a compositing camera sliding over **flat painted layers**. The right motion model is per-layer **2D translation**, plus a scale term for zooms. A single global homography is the photo-panorama model. On anime it is both over-parameterized (drift and fake perspective on flat colour) and under-modeled (it can't express multiplane layers that slide at different speeds).
3. **Recommended algorithm (default "cel mode"):** shot-cut, then hold-block grouping in motion-compensated space. Next, masked, windowed **phase correlation** on adjacent frames plus a few skip edges. Then a **sparse robust least-squares pose graph** with the **anchor frame fixed as the gauge**, and a **masked ECC / direct photometric refinement** against the evolving mosaic. Render the background as a per-pixel temporal median or mean of aligned frames (Overmix's "frames are samples" idea). Take the foreground **only from the anchor's animation-phase group**, so a body part can never be built from two poses.
4. **Extractor:** frame-accurate decode (PyAV/ffmpeg, 10-bit kept). Then PySceneDetect cuts (TransNetV2 optional), telecine removal, hold dedup *after* compensating camera motion, and quality scoring (I-frame, sharpness, blockiness, aesthetic, character presence). Pans get a "Send to stitcher" button, and everything else lands in the dataset inbox with provenance.
5. **Architecture:** `control/` stays stdlib-only and only orchestrates. Heavy CV goes into `pipeline/` behind an optional `vision` extra and the existing job kinds (`frames` already exists; add `stitch` and `edit`). The UI goes into the React desk as new **Extract** and **Stitch** screens, and the existing **Editor** screen gets more tools.

---

## 1. What already exists (read before building anything)

### 1.1 Project-Rogue-Play (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/rogue-play`)

| Piece | Where | Relevance |
|---|---|---|
| React + Tauri desk | `dashboard/src/screens/` (`Editor.tsx`, `Dataset.tsx`, `Curate.tsx`, `Review.tsx`, `JobQueue.tsx`, ...) | Home for the new screens. `Editor.tsx` (186 lines) does crop, rotate and aspect presets on review/curation PNGs today. |
| Loopback control API | `control/` on `127.0.0.1:8877`, **Python stdlib only** (`control/src/artlab/png_edit.py` is a pure-stdlib PNG crop/rotate) | Must stay dependency-free, so it only routes jobs and serves previews. |
| Pipeline | `pipeline/` ("supervised by control/, never imported by it"); `job_worker.py` has `JOB_KINDS = (crawl, frames, enrich, embed, train, eval, sweep, asset, retain)`; `gpu/broker.py`, `gpu/pool.py` | Heavy CV lives here. A `frames` job kind already exists as a stub. |
| Dataset import | `pipeline/src/datasets/import_folder.py` (sha256, dHash, owner provenance, kohya export, dataset gate) | Extractor output enters here. pHash is a documented stub "until a pinned backend lands". |
| Tool and model lock | `pipeline/configs/pipeline.lock.json` (already pins PySceneDetect 0.7, WD EVA02 tagger v3, Florence-2, JoyCaption, Waifu Scorer V3, Aesthetic V2.5, SigLIP, LyCORIS, LanceDB) | Every new dependency needs a lock entry with licence and sha256. |
| Protected filter | `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py` and its test and CI owner check | Untouched. Tag drafts from these tools are filtered by the existing code. |

### 1.2 Image-Toolkit (`/home/pkhunter/Repositories/Repo/Image-Toolkit`)

Same owner and the same dual open-core licence, so code can move between repos.

- **ASP stitching** in `middleware/src/stitching/` plus C++ kernels in `backend/src/asp/` (`bundle_adjust.cpp`, `matching.cpp`, `seam.cpp`, `exposure.cpp`, `compositing.cpp`, `fg_register.cpp`, `frame_selection.cpp`). Pieces worth porting, according to the critical evaluation and the code:
  - `ingestion/frame_selection/_hold_detection.py`: on-twos/threes hold-block detection (FD-means; within-hold MAD ≈ 0.003–0.010, cross-hold ≈ 0.03–0.12).
  - `ingestion/frame_selection/_phase_correlate.py` and the masked high-pass phase correlation in the matcher cascade.
  - `alignment/ecc.py`: masked pyramid ECC sub-pixel refinement.
  - `alignment/bundle_adjust.py`: scipy `least_squares` with Cauchy loss (`f_scale` = 10 px), sparse Jacobian.
  - `rendering/rendering/_phase_clustering.py`: per-pixel temporal FFT animation detection and phase clustering.
  - `alignment/synthetic.py`: a procedural layered pan/hold fixture with ground truth (#1103). This is the backbone of a test harness.
  - `rendering/compositing/_graphcut.py`, `_multiband.py`, `_gain_compensation.py`.
  - Model wrappers: BiRefNet, LoFTR / Efficient LoFTR, ALIKED+LightGlue, RoMa, SAM-2.
  - The **97-test benchmark corpus with ground truth**, which the evaluation calls "irreplaceable".
- **Lessons recorded there that this design adopts.** A stitcher's first duty is never to produce an impossible image. Adjacent-frame translation chains are coherent by construction. Separate the animation (phase groups) before stitching. Human 0–4 coherence ratings are the primary metric. One change gets one benchmark, then is kept or reverted. The env-flag budget is about 20.
- **Video extraction** in `gui/src/helpers/video/` (`frame_extractor_worker.py`, `video_extractor_worker.py`, `gif_extractor_worker.py`, `extraction_pipeline.py` for cancellable ffmpeg with stderr in a temp file, `storyboard.py` for sprite-sheet scrubbing, and `video_thumbnailer.py::media_backend_spawn_guard()`). Contracts: `extractor.probe`, `extractor.snapshot`, `extractor.extract_range`, `extractor.cut_sheet` (`contracts/methods.toml`), plus `similarity.scan` (average-hash near-duplicates).
- **Hybrid Image Editor (HIE)** roadmap (`docs/moon/roadmaps/editor*.md`): a `FrameSequence` document model (a still is a one-frame sequence), `DocumentHistory` undo/redo, a cancellable `JobHandle`, BiRefNet matting, Real-ESRGAN, and a C++ DP seam router. Track 05 specifies a `Timeline = [ClipSegment(source, in_ms, out_ms)]` primitive for trim, remove and splice. We reuse that data model for frame ranges.
- Research note `docs/moon/research/2D Anime Frame Stitching.md` (364 lines) already surveys APAP, TPS, trapped-ball segmentation, shot detection and chroma recovery.

### 1.3 Project-Dark-Star (`/home/pkhunter/Repositories/Work/Project-Dark-Star`)

- `control/src/datasets/frames.py`: a bounded, safe ffmpeg still extractor (midpoint-of-slice seeks, 24 default and 40 cap, refuses URLs and symlinks, unlinks partial output on failure, CPU only). It's a good model for refusal and safety semantics.
- `control/src/datasets/tag.py` (WD tagger via onnxruntime, `draft_tags`), `caption.py` (`save_caption` with `_refuse_tags`), `diversity.py`, `adjust.py`, `promote.py`, `provenance.py`.
- Dashboard `screens/editor/DatasetEditor.tsx` (drag crop box, show-original toggle), `screens/curate/*` (CaptionEditor, DiversityReport, QualityWarnings, PromoteSet).
- Rule from its README: "the owner's rating is the only quality gate; automated scores are diagnostics."

---

## 2. Why anime frames are not photo panoramas (the math)

### 2.1 The photo-panorama model

A pinhole camera rotating about its optical centre with intrinsics $K$ and rotation $R_t$ sees a world point as $\tilde{\mathbf{x}}_t \sim K R_t \mathbf{X}$. Between two frames:

$$
\tilde{\mathbf{x}}_j \sim \underbrace{K R_j R_i^{\top} K^{-1}}_{H_{ij}} \tilde{\mathbf{x}}_i ,
$$

a homography with 3 rotational DOF (plus focal length). Brown & Lowe (AutoStitch) estimate $H_{ij}$ from SIFT matches with RANSAC, refine all $(R_t, f_t)$ jointly by bundle adjustment, project onto a cylinder or sphere, then apply gain compensation and multiband blending. If the camera *translates* by baseline $\mathbf{b}$, a point at depth $Z$ gains parallax $\propto f\,\lVert\mathbf{b}\rVert / Z$, which no single homography can absorb. That gap is what APAP, mesh warps and UDIS++ address.

### 2.2 The anime (cel / digital compositing) image formation model

An anime frame is a **composite of flat layers**: a background painting (BG), optional BOOK (foreground scenery) layers, and character cels. They are combined by a compositing camera (rostrum camera historically, After Effects or similar today):

$$
I_t(\mathbf{x}) = \mathcal{C}\Big( \{ \alpha_k \, L_k^{(h_k(t))}\!\big(A_{k,t}^{-1}\mathbf{x}\big) \}_{k=1}^{K} \Big) \;+\; P_t(\mathbf{x}) \;+\; \varepsilon_t(\mathbf{x}),
$$

where:

- $L_k^{(h)}$ is layer $k$'s artwork. For the BG it is one fixed painting. For a character cel, $h_k(t)$ is the **drawing index**, which changes every 2–3 video frames ("on twos/threes") and is constant within a *hold block*.
- $A_{k,t}$ is layer $k$'s 2D placement at time $t$. For a pan or tilt it is a **pure translation** $\mathbf{x} \mapsto \mathbf{x} + \mathbf{t}_{k,t}$. For a camera "truck" (zoom) it is a similarity $s_{k,t}\mathbf{x} + \mathbf{t}_{k,t}$. Rotation is rare and deliberate.
- $\mathcal{C}$ is "over" compositing, ordered by layer.
- $P_t$ is **post / screen-space effects**: lighting gradients, light leaks, particles, depth-of-field blur, vignette, and *screen-fixed* overlays such as subtitles, credits and broadcaster logos.
- $\varepsilon_t$ is **codec noise**: 8×8 or 16×16 DCT blocks aligned to the *screen* grid, 4:2:0 chroma subsampling, banding, and mosquito noise around line art.

Consequences that change the algorithm:

| Property | Photo panorama | Anime cel pan | Algorithmic consequence |
|---|---|---|---|
| Motion model | homography (rotation) + per-pixel parallax | **piecewise-constant 2D translation** per layer (2 DOF), occasionally similarity | Default to translation. A homography fit on flat colour adds 6 spurious DOF, which cause drift, keystone and "fake perspective". |
| Parallax | continuous with depth $1/Z$ | **multiplane**: discrete per-layer velocities $\mathbf{v}_k$ (BG slower than BOOK, characters held on camera) | A layered motion model: one global motion is wrong whenever $K>1$ layers move differently. |
| Scene rigidity | static world, moving people are outliers | characters change drawing per hold; *follow pans* keep the character **fixed in screen coordinates** while the BG slides | The foreground is **not** an outlier you can RANSAC away. In a follow pan it is the *dominant* screen-static signal and pulls unmasked estimators to zero shift. Mask it explicitly. |
| Texture | rich, multi-scale | flat fills + thin dark lines + gradients | Weak and repetitive keypoints (aperture problem; the structure tensor is rank-deficient in fills). Prefer **direct/Fourier** methods that use all edges at once. |
| Photometric | exposure/vignetting per shot | compositing light passes, flashes, colour keys per cut | ECC (invariant to affine brightness) or zero-mean NCC, plus a per-frame gain/bias. |
| Noise | sensor noise, independent per frame | codec noise, **screen-locked** block grid | Block edges are a fixed pattern in screen coordinates that biases correlation toward zero or multiples of the block size. Apply a window, suppress block-frequency peaks, deblock, and average many frames. |
| Temporal | one shot = one exposure | 23.976p, camera on 1s, drawings on 2s/3s, optional 3:2 telecine | Camera motion is smooth per frame while drawings step. Hold blocks are defined **after** motion compensation. |
| Geometry of the "world" | sphere / cylinder | an **infinite plane** (the BG sheet) | Canvas = a plain translated plane. No cylindrical/spherical projection, no wave correction. |

Exceptions to cover with an explicit mode: **3DCG backgrounds** (common in modern anime) have true perspective and parallax, so the homography/APAP mode applies to them. *Multiperspective panoramas* (Wood et al., SIGGRAPH '97) are background paintings drawn pre-warped so that a 2D sliding window *fakes* 3D motion. Reconstructing them by translation recovers exactly the painted sheet, which is what we want for reference.

### 2.3 Why direct / Fourier alignment beats SIFT here

For a translation $\mathbf{d}$, $I_j(\mathbf{x}) = I_i(\mathbf{x}-\mathbf{d})$ implies $\hat I_j(\boldsymbol\omega) = \hat I_i(\boldsymbol\omega)\,e^{-i\boldsymbol\omega^\top\mathbf{d}}$. The **normalized cross-power spectrum** (Kuglin & Hines 1975):

$$
R(\boldsymbol\omega) = \frac{\hat I_i(\boldsymbol\omega)\,\overline{\hat I_j(\boldsymbol\omega)}}{\big|\hat I_i(\boldsymbol\omega)\,\overline{\hat I_j(\boldsymbol\omega)}\big|} = e^{i\boldsymbol\omega^\top\mathbf{d}}
\quad\Longrightarrow\quad
r(\mathbf{x}) = \mathcal{F}^{-1}[R](\mathbf{x}) = \delta(\mathbf{x}-\mathbf{d}).
$$

Every line edge in the frame contributes phase. There is no keypoint detection, so flat fills don't hurt it, and spectrum whitening equalizes the faint BG texture against the dominant line art. Sub-pixel accuracy comes from fitting the peak's neighbourhood (Foroosh et al. 2002). Scale and rotation, for zooms, come from **Fourier–Mellin**: magnitude spectra resampled to log-polar turn $(s,\theta)$ into a translation (Reddy & Chatterji 1996). Practical notes: a Hann window kills the frame-border discontinuity, a high-pass on luma removes DC and gradients, and zeroing foreground and overlay masks before the FFT stops follow-pan characters from voting for $\mathbf{d}=0$. The peak ratio (first/second peak) is a confidence measure.

**ECC** (Evangelidis & Psarakis 2008) then maximizes the enhanced correlation coefficient

$$
\rho(\mathbf{p}) = \frac{\bar{\mathbf{i}}_r^{\top}\bar{\mathbf{i}}_w(\mathbf{p})}{\lVert\bar{\mathbf{i}}_r\rVert\,\lVert\bar{\mathbf{i}}_w(\mathbf{p})\rVert}
$$

(zero-mean vectors over the *masked* pixels). It is invariant to affine brightness change and converges by Gauss–Newton-like steps for translation, Euclidean, affine or homography warps. OpenCV's `findTransformECC` accepts an `inputMask` and a Gaussian pre-filter.

Keypoints and learned matchers (LoFTR, LightGlue, RoMa) stay as **fallbacks**: low phase-correlation confidence, 3DCG mode, or very large displacements between non-adjacent frames.

---

## 3. Stitcher: the optimization formulation

### 3.1 Inputs, unknowns and gauge

- A frame range $\mathcal{T} = \{s, \dots, e\}$ inside one shot (the extractor guarantees no cut inside it).
- An **anchor frame** $a \in \mathcal{T}$ picked by the user (default: the sharpest frame with the largest character mask).
- Masks per frame: foreground probability $m^{\text{fg}}_t(\mathbf{x}) \in [0,1]$ (BiRefNet / anime-seg / SAM-2 refine), a screen-fixed overlay mask $m^{\text{ov}}(\mathbf{x})$ (§3.6), and a letterbox/border mask. The background weight is $w_t(\mathbf{x}) = (1-m^{\text{fg}}_t)(1-m^{\text{ov}})\,m^{\text{border}}$.
- Unknowns per frame: the warp $W(\cdot;\boldsymbol\theta_t)$ from frame coordinates to canvas coordinates. One model per run, chosen by the user or by a model-selection test:

| Model | $\boldsymbol\theta_t$ | DOF | Use |
|---|---|---|---|
| translation | $(t_x,t_y)$ | 2 | **default "cel mode"**: pans, tilts, diagonal slides |
| translation + scale | $(s,t_x,t_y)$ | 3 | camera truck in or out |
| similarity | $(s,\phi,t_x,t_y)$ | 4 | rare rotation |
| affine | $A \in \mathbb{R}^{2\times3}$ | 6 | scanned or distorted sources (diagnostic) |
| homography | $H$, $h_{33}=1$ | 8 | **"3DCG mode" only**, opt-in |

- Per-frame photometric unknowns: gain and bias $(g_t, b_t)$, optionally per channel.
- Gauge fix: $\boldsymbol\theta_a \equiv \text{identity}$ and $(g_a,b_a) \equiv (1,0)$. Without it the objective is invariant to any global transform $G$ ($\boldsymbol\theta_t \to G\circ\boldsymbol\theta_t$) and the normal equations are singular. Fixing the anchor removes exactly those 2 / 3 / 4 / 6 / 8 null-space directions and makes the canvas *the anchor's* coordinate system.

The anchor plays four roles: (1) gauge, (2) photometric reference, (3) starting point of the bidirectional initialization chain, and (4) **source of the foreground pose**. The character is taken from the anchor's animation-phase group (§3.5).

### 3.2 Stage A: pairwise measurements (initialization)

Build an edge set $\mathcal{E}$:

- **Adjacent edges** $(t, t+1)$: small displacement, the same drawing or the next one. Coherent by construction, the reason the simple stitch wins.
- **Skip edges** $(t, t+k)$ for $k \in \{2,3,6,12\}$ while the overlap is ≥ 30–40%, preferring pairs *within the same hold block* or *phase group*. They act as loop closures that bound drift.

For each edge, compute the masked, windowed phase correlation $\Rightarrow \mathbf{d}_{ij}$ with confidence $c_{ij}$. Refine with masked ECC (translation or the run's model), initialized at $\mathbf{d}_{ij}$, giving $\mathbf{z}_{ij}$ and the inverse Hessian as covariance $\Sigma_{ij}$. Reject edges with low $c_{ij}$ or a failed ECC.

### 3.3 Stage B: global pose graph (robust least squares)

For the translation model the problem is **linear**:

$$
\min_{\{\mathbf{t}_t\}_{t\neq a}} \; \sum_{(i,j)\in\mathcal{E}} \rho\!\left( \big\lVert (\mathbf{t}_j - \mathbf{t}_i) - \mathbf{z}_{ij} \big\rVert^2_{\Sigma_{ij}^{-1}} \right)
\;+\; \mu \sum_{t} \big\lVert \mathbf{t}_{t+1} - 2\mathbf{t}_t + \mathbf{t}_{t-1} \big\rVert^2,
\qquad \mathbf{t}_a = \mathbf{0}.
$$

- $\rho$ is a robust loss (Huber, or Cauchy $\rho(r^2)=c^2\log(1+r^2/c^2)$ as ASP already uses), solved by IRLS. Each iteration solves the weighted graph-Laplacian system $L_w\,\mathbf{t} = \mathbf{b}_w$ with the anchor row and column removed, which is sparse, symmetric positive definite and Cholesky-friendly (`scipy.sparse.linalg.spsolve` / CHOLMOD). For $N \le$ a few thousand frames this takes milliseconds.
- The second-difference term encodes that **camera moves are smooth**: constant velocity or eased. A small $\mu$ regularizes frames with weak texture without overriding real measurements. A constant-velocity prior $\mathbf{t}_t \approx \mathbf{t}_a + (t-a)\mathbf{v}$ is a stronger alternative for perfectly linear slides.
- Drift intuition: an adjacent-only chain accumulates error like a random walk ($\sigma_{\text{end}} \approx \sqrt{N}\,\sigma$). Skip edges cap that.
- Non-linear models (scale, similarity, homography) use the same graph with residual $\mathbf{r}_{ij} = \log\!\big(Z_{ij}^{-1} T_i^{-1} T_j\big)$ on the Lie algebra (or corner-point residuals for $H$), solved with Levenberg–Marquardt: `scipy.optimize.least_squares(method="trf", loss="cauchy", jac_sparsity=...)` in Python, or the existing C++ `bundle_adjust.cpp` / Ceres at scale.
- **Validation (coherence gate, not a score).** Check monotonicity along the pan direction, a step bound $\lVert\mathbf{t}_{t+1}-\mathbf{t}_t\rVert \le \tau$, and post-solve edge residuals below a few px. **On failure, stop and show the user** the offending edges in the timeline (HITL). Never cascade into fallbacks silently.

### 3.4 Stage C: direct photometric refinement against the mosaic

Optional, the "sub-pixel discipline" pass. Jointly refine poses, gains and a latent background mosaic $M$:

$$
E(\boldsymbol\theta, g, b, M) = \sum_{t\in\mathcal{T}} \sum_{\mathbf{x}\in\Omega_t} w_t(\mathbf{x})\;\rho\Big( g_t\, I_t(\mathbf{x}) + b_t - M\big(W(\mathbf{x};\boldsymbol\theta_t)\big) \Big)
\;+\; \lambda \sum_t \lVert \boldsymbol\theta_t - \boldsymbol\theta_t^{(B)} \rVert^2_{\Lambda},
\quad \boldsymbol\theta_a = \mathrm{id},\; (g_a,b_a)=(1,0).
$$

Block-coordinate descent, in the spirit of Shum & Szeliski's global/local alignment and Irani's mosaic-based registration:

1. **M-step:** with poses fixed, $M(\mathbf{u}) = \operatorname{robust\ aggregate}_t \{ g_t I_t(W^{-1}(\mathbf{u})) + b_t \}$ over $w_t > 0$. Use the weighted median (removes residual movers and particles), the mean (√N codec-noise reduction, Overmix), or the mode / histogram peak (best for flat fills).
2. **θ-step:** with $M$ fixed, each frame is an independent small inverse-compositional Lucas–Kanade / ECC problem (Baker & Matthews 2004). Gauss–Newton with Jacobian $J = \nabla M \cdot \partial W/\partial\boldsymbol\theta$, damped (LM), coarse to fine on a pyramid. Frames are independent, so this parallelizes trivially, or runs batched on GPU with kornia.
3. **Gain step:** a closed-form weighted linear regression per frame, or the OpenCV-style joint block-gain solve already in ASP's `exposure.cpp`.

Use 2–4 outer iterations. The prior $\lambda$ keeps Stage C from wandering far from the graph solution, and Stage B's checks are re-run after it.

### 3.5 Stage D: animation phases and coherent rendering

- **Phase grouping.** Inside motion-compensated coordinates, frames whose foreground residual $\lVert (I_i - I_j)\circ W\rVert_{m^{\text{fg}}}$ is below the hold threshold belong to the same drawing. Cluster them (connected components over the hold graph, or the existing per-pixel temporal FFT phase clustering for cyclic animation, or DINOv2/SigLIP embeddings of the foreground crop). Within one phase group the character is a rigid flat layer, so classical stitching is exactly right.
- **Per-pixel labeling (photomontage MRF).** Pick a source frame label $f_{\mathbf{u}}$ per canvas pixel:

$$
\min_{f}\; \sum_{\mathbf{u}} D_{\mathbf{u}}(f_{\mathbf{u}}) + \sum_{(\mathbf{u},\mathbf{v})\in\mathcal{N}} V_{\mathbf{u}\mathbf{v}}(f_{\mathbf{u}}, f_{\mathbf{v}}),
$$

  - $D_{\mathbf{u}}(t) = \infty$ if $\mathbf{u}$ is not covered by frame $t$. A large cost if $\mathbf{u}$ is foreground in $t$ and $t \notin \text{phase}(a)$, which is the **single-pose rule**. Otherwise a small cost growing with distance from the frame centre (less lens/vignette edge) and with blockiness.
  - $V_{\mathbf{u}\mathbf{v}}(t,t') = \lVert I_t(\mathbf{u})-I_{t'}(\mathbf{u})\rVert + \lVert I_t(\mathbf{v})-I_{t'}(\mathbf{v})\rVert$ (Kwatra et al. 2003), so seams hide where frames agree. Solved by α-expansion graph cuts (Boykov–Veksler–Zabih; Agarwala et al. 2004 "Interactive Digital Photomontage").
- **Background pixels** don't take a single label at all. They take the M-step aggregate $M(\mathbf{u})$ (median / mean / mode), so there is no seam. **Foreground pixels** come from the anchor's phase group, averaged across that group's frames for √N denoising. Feather or multiband blending (Burt & Adelson 1983) is applied only at foreground↔background transitions; Poisson blending is the alternative for cel edges.
- Uncovered background behind the character, never seen in any frame, is left transparent by default. Optional inpainting is described in §5.

### 3.6 Anime-specific add-ons

- **Screen-fixed overlay detection.** In *screen* coordinates, a pixel that stays nearly constant across frames while the background moves is a subtitle, logo or credit: $\operatorname{Var}_t[I_t(\mathbf{x})]$ is small and differs from the motion-compensated stack. It becomes $m^{\text{ov}}$ (as in Overmix and `id-fa/stitch-candidates`).
- **Multiplane layers** (BG and BOOK sliding at different speeds). Generalize to $K$ layers, each with its own trajectory $\boldsymbol\theta_{k,t}$ and per-pixel ownership $\ell(\mathbf{u})$:

$$
E = \sum_t \sum_{\mathbf{x}} \rho\big( I_t(\mathbf{x}) - M_{\ell}(W(\mathbf{x};\boldsymbol\theta_{\ell,t})) \big) + \beta \sum_{\mathcal{N}} [\ell_{\mathbf{u}} \neq \ell_{\mathbf{v}}].
$$

  Alternate motion estimation per layer with Potts-regularized graph-cut labeling (Wang & Adelson 1994 layered motion). Initialize the second layer from the residual region of a single-layer fit (RANSAC on dense-flow vectors). In practice: v1 offers a **user-brushed "this is a separate layer" mask**, and v2 proposes layers automatically.
- **Follow pans.** If the foreground is static in screen coordinates (the residual is concentrated there), auto-flip the masking priority: the BG is the signal and the character comes from the anchor only.
- **Telecine / interlace:** handled upstream by the extractor (fieldmatch + decimate).
- **Bit depth:** decode 10-bit sources into 16-bit buffers, render in float, dither to 8-bit only on export (Overmix lesson: never align screenshots from a player).

### 3.7 Solver and library choices

| Step | Recommended | Alternatives |
|---|---|---|
| Phase correlation | `cv2.phaseCorrelate` (Hann window, sub-pixel) or `skimage.registration.phase_cross_correlation` (upsampled DFT, supports masks) | torch FFT batch for GPU |
| ECC / direct | `cv2.findTransformECC` with `inputMask` and pyramid; kornia `ImageRegistrator` for batched GPU | ASP `alignment/ecc.py` port |
| Pose graph | scipy sparse Cholesky + IRLS (translation); `scipy.optimize.least_squares(trf, cauchy, jac_sparsity)` (non-linear) | Ceres via the existing C++ `bundle_adjust.cpp`; GTSAM |
| Labeling | OpenCV `detail_GraphCutSeamFinder` for pairs; PyMaxflow / gco for multi-label α-expansion | ASP `_graphcut.py` |
| Blending | OpenCV `detail_MultiBandBlender`; feather | Poisson (`cv2.seamlessClone`) |
| Learned matchers (fallback) | LightGlue + ALIKED/DISK (Apache-2.0); Efficient LoFTR / LoFTR (Apache-2.0); RoMa (MIT) | avoid SuperPoint weights (non-commercial licence) |
| Learned stitching (research) | UDIS++ (ICCV 2023) for 3DCG parallax | APAP (Zaragoza et al. 2013) |

---

## 4. Frame extractor

### 4.1 Pipeline

1. **Probe:** container, codec, pixel format (detects 10-bit), fps, VFR, and per-frame `pict_type` and packet size (`ffprobe -show_frames`). Reuse Image-Toolkit's `extractor.probe` contract shape.
2. **Decode frame-accurately:** PyAV (exact `pts` → frame index, keeps `yuv420p10le`) or `ffmpeg -vf select='between(n,A,B)'` with `-vsync 0`. Avoid `-ss` alone on long GOPs: it seeks to keyframes. Random-access thumbnails come from decord (Apache-2.0, older) or torchcodec (BSD-3, maintained), with GPU decode optional.
3. **GIF / APNG / WebP:** coalesce frames (apply disposal methods and per-frame offsets, since GIF frames are deltas) and keep per-frame durations. Use Pillow `ImageSequence` with `seek` composition, or `ffmpeg -i in.gif` (which coalesces). Variable frame delays map to `duration_ms`, matching HIE's `Frame(source, duration_ms, metadata)`.
4. **Telecine / interlace:** detect combing (`idet`) and apply `fieldmatch,decimate` to recover 23.976p before anything else. Otherwise hold detection sees fake "new drawings".
5. **Shot cuts:** PySceneDetect `AdaptiveDetector` / `ContentDetector` plus `ThresholdDetector` for fades (already pinned in the lock). TransNetV2 (MIT) is an optional learned detector for dissolves. Anime-specific handling: white or colour flash frames (don't count a 1–2 frame flash as two cuts), smash cuts, and a minimum shot length.
6. **Camera-motion classification per shot:** global phase correlation on downscaled frames gives a trajectory. Classify static / pan / tilt / diagonal / zoom / shake / complex from velocity and scale statistics. Pans and tilts get a **"Send to stitcher"** action with the range pre-filled.
7. **Hold-block dedup (on 2s/3s):** compute differences **after compensating the camera motion**. Otherwise a pan makes every frame look new and a held drawing never dedups. Define $\Delta_{t} = \operatorname{MAD}\big(I_{t} , I_{t-1}\circ W_{t-1\to t}\big)$ on downscaled luma, separately for foreground and background masks. A new drawing means foreground $\Delta$ is above the threshold. Port `_hold_detection.py`. Fast fallbacks: `ffmpeg mpdecimate` (static shots only) and dHash/pHash Hamming.
8. **Representative frame per hold block:** pick the **least-compressed, sharpest** member. Prefer I-frames and larger packets (APISR's I-frame insight), then higher variance of Laplacian on line pixels, then lower blockiness.
9. **Quality scoring** (diagnostics shown in the UI, never a pass/fail gate):
   - sharpness: variance of Laplacian or Tenengrad on a line-art mask; smear and motion-blur flags (anime smear frames are intentional, so they are a tag, not a defect);
   - compression: blockiness (8×8 boundary energy), banding;
   - aesthetic: Waifu Scorer V3 / Aesthetic V2.5 (already in the lock);
   - subject: character mask area and position (anime-seg / BiRefNet), face presence and size (an anime face detector), occlusion by overlays;
   - diversity: SigLIP embedding (pinned) → k-medoids to pick *N diverse* frames per character or shot.
10. **Output:** PNG (16-bit when the source is 10-bit) into a dataset **inbox**, each with a provenance sidecar: source file sha256, frame index, pts, shot id, hold id, motion class and scores. The frames then go through `import_folder` → catalog → the existing filter → owner review. Nothing auto-promotes.

### 4.2 Modes in the UI

- **Single frame** (scrubber + snapshot), **range** (in/out marks, every frame or one per hold), **smart sample** (N best and diverse frames from a whole episode), and **shot list** (table of shots with thumbnails, motion class and "send to stitcher").
- Scrubbing uses sprite-sheet storyboards (port `storyboard.py`), never a live decode per scrub.
- Safety and refusal semantics follow Dark-Star `frames.py`: local regular files only, no URLs, no symlinks, bounded counts, and created files are unlinked on failure. Every ffmpeg fork is cancellable, with stderr written to a temp file (Image-Toolkit `extraction_pipeline.py`).

---

## 5. Other editor tools (prioritized)

| # | Tool | Approach | Reuse / model (licence) |
|---|---|---|---|
| 1 | **Background removal / matting** | anime-seg ISNet for a fast mask, BiRefNet for high quality, SAM-2 click-to-refine, trimap + alpha matting at hair edges | SkyTNT anime-segmentation (Apache-2.0), BiRefNet (MIT), SAM 2 (Apache-2.0); ASP wrappers |
| 2 | **Character crop helper** | detect characters and faces, propose crops at kohya bucket ratios (the existing aspect presets in `Editor.tsx`), multi-character split, padding rules | anime face/person detector (licence to be pinned); `Editor.tsx` presets |
| 3 | **Tag / caption helper** | WD EVA02 draft tags + JoyCaption/Florence-2 caption, trigger tag first; drafts pass through the **existing** filter code; owner edits | lock already pins these; Dark-Star `tag.py` / `caption.py` pattern |
| 4 | **Near-duplicate finder** | pHash (gives `import_folder` its missing pHash backend) + SigLIP cosine clusters; keep the best by quality score | Image-Toolkit `similarity.scan` |
| 5 | **Colour grading / "un-fry"** | presets mild / medium / strong: chroma compression in Lab or OKLab, levels/gamma, CLAHE on L only, gray-world or picked-neutral white balance, highlight roll-off; histogram matching to a reference still; a before/after split view | reproduces the mild un-fry pass we did by hand; numpy/OpenCV |
| 6 | **Palette check** | k-means palette in OKLab per character crop, ΔE2000 against the character lock's swatches, flagging hair, eye or outfit colour drift | new and small; matches our recurring drift problems |
| 7 | **Deblock / deband / line cleanup** | deblock + deband before upscaling; line darkening or thinning; flat-fill regions via trapped-ball segmentation; sketch extraction for line-only references | Image-Toolkit `trapped_ball.py`; Anime2Sketch (MIT) |
| 8 | **Upscaling** | Real-ESRGAN anime6B (BSD-3) as default; APISR (GPL-3.0, CVPR 2024, built for compressed anime) as a separate-process tool; downscale-then-upscale for "back to production resolution" | keep GPL tools out-of-process |
| 9 | **Overlay / subtitle removal** | mask from §3.6, then LaMa image inpainting; ProPainter for video | ProPainter is **S-Lab non-commercial**, so only for internal reference, never for shipped assets |
| 10 | **Layer export** | export stitch layers, masks and the BG plate as OpenRaster / PSD for Krita/GIMP, pairing with the planned editor-app bridges | new |
| 11 | **Contact sheet / turnaround board** | grid many crops of one character for model-sheet reference | new, small |

The tools share one non-destructive document: a still is a one-frame `FrameSequence`, edits are an ordered op list with undo (HIE `DocumentHistory` pattern), and export is the single destructive step.

---

## 6. Architecture in Rogue Play

```
dashboard/ (React + Tauri)                 control/ (stdlib only, :8877)           pipeline/ (heavy, optional extra "vision")
 ├─ screens/Extract.tsx  ── HTTP ──►  /extract/* routes ── enqueue ──►  job kind "frames"  → pipeline/src/vision/extract/
 ├─ screens/Stitch.tsx   ── HTTP ──►  /stitch/*  routes ── enqueue ──►  job kind "stitch"  → pipeline/src/vision/stitch/
 └─ screens/Editor.tsx   ── HTTP ──►  /edit/*    routes ── enqueue ──►  job kind "edit"    → pipeline/src/vision/edit/
                                       previews, manifests,                GPU via pipeline/src/gpu/broker.py
                                       progress, cancel                    outputs → $ROGUE_PLAY_DATA/vision/...
                                                                           frames → datasets inbox → import_folder → filter → review
```

- **Package:** `pipeline/src/vision/` with `io/` (probe, decode, gif), `shots/`, `holds/`, `align/` (phasecorr, ecc, posegraph, models), `render/` (aggregate, labeling, blend), `edit/` (matting, grade, palette, upscale adapters), `eval/` (synthetic fixtures, metrics, owner-rating hooks). Target size **≤ 3–5k lines**, per the ASP evaluation's complexity budget, with ≤ 20 tunables and no env-flag zoo.
- **Dependencies** go in an optional extra, so the base pipeline stays light: `numpy`, `opencv-python-headless`, `scipy`, `scenedetect`, `av`, `Pillow`, optionally `torch` + `kornia`, `onnxruntime`, `PyMaxflow`. Each gets a `pipeline.lock.json` entry with source, version, licence and sha256.
- **Data model (JSON manifests, content-addressed):**
  - `Source{sha256, path, fps, pix_fmt, duration}`
  - `Shot{source, in_frame, out_frame, motion_class, trajectory}`
  - `HoldBlock{shot, frames[], representative, phase_id}`
  - `FrameRef{source, index, pts}`, compatible with HIE `ClipSegment(source, in_ms, out_ms)`
  - `StitchProject{range, anchor, model, masks, edges[], solution{θ_t, g_t, b_t}, residuals, renders[], owner_verdict}`
  - `EditDoc{base, ops[]}`
- **UI for the stitcher:** a timeline with hold and phase colouring and the anchor picker. A canvas preview with per-frame outlines, an edge-residual heatmap, drag-to-nudge for a frame (HITL), a foreground/overlay mask brush, a "separate layer" brush, and render-mode toggles (median / mean / mode / anchor-only). The **Review** screen's keep / maybe / reject verdict and a 0–4 coherence rating are recorded per render.
- **Shared core decision** (see §9): the same package could later replace ASP's pipeline inside Image-Toolkit, so both apps share one small stitcher.

---

## 7. Evaluation (before any default changes)

1. **Synthetic ground truth:** port `alignment/synthetic.py` (layered pan/hold with known camera steps) and extend it with multiplane velocities, a follow pan, screen-fixed subtitles, zoom, and codec re-encoding at several CRF values. Metrics: trajectory RMSE in px and BG-plate PSNR/SSIM against the true plate.
2. **Real corpus:** the ASP 97-test corpus with ground truths, and the 5-test rapid subset (04/08/09/27/57) per change.
3. **Primary metric = owner's 0–4 coherence rating** (4 = keepable, 0 = incoherent), recorded in the desk. A hard coherence gate: any duplicated or misordered content loses, whatever the scores.
4. **Baselines:** OpenCV `Stitcher` SCANS, Overmix (run externally, GPL-3), `id-fa/stitch-candidates` `panorama_recon.py` (MIT), and the current ASP.
5. **Process:** one change, one benchmark, keep or revert. Agents report metric deltas plus side-by-side images; the owner decides quality.
6. **Extractor:** precision and recall of cuts on hand-labelled episodes; hold-dedup accuracy against hand-labelled 2s/3s; the owner's keep-rate on smart-sample output.

---

## 8. Phased plan

| Phase | Deliverable | Exit criterion |
|---|---|---|
| **P0 – decisions + harness** (≈1 wk) | settle §9; `pipeline/src/vision/` skeleton + lock entries; port the synthetic fixture; a desk rating widget for renders | fixtures run in CI (CPU), rating stored |
| **P1 – extractor v1** (≈2 wk) | probe, frame-accurate range decode, GIF coalesce, telecine fix, PySceneDetect cuts, motion classification, motion-compensated hold dedup, quality scores, inbox + provenance, **Extract** screen | cut F1 and hold accuracy on 2 labelled episodes; owner keep-rate reported |
| **P2 – stitcher v1 "cel mode"** (≈2–3 wk) | translation model, masked phase correlation, adjacent+skip edges, anchor-gauged robust pose graph, coherence gate + HITL nudge, median/mean BG + anchor-phase foreground, **Stitch** screen | ≥ simple stitch on owner coherence ratings over the rapid subset; zero "impossible images" |
| **P3 – refinement** (≈2 wk) | Stage C direct/ECC refinement, gains, trans+scale (zoom) model, Fourier–Mellin init, overlay detection, MRF labeling + multiband at fg/bg transitions | measured A/B per feature; keep or revert each |
| **P4 – layers + phases** (≈2–3 wk) | phase grouping, follow-pan auto mode, user-brushed then automatic multiplane layers, 16-bit pipeline | owner ratings on multiplane / follow-pan tests |
| **P5 – editor tools** (parallel from P1) | matting, crop helper, tag/caption helper (existing filter), near-dup/pHash, grading presets + palette check, deblock/deband, upscale adapters, layer export | each tool A/B'd on 20 owner-picked stills |
| **P6 – learned + 3DCG** (later, 5-GPU rig) | LightGlue/LoFTR/RoMa fallback, homography/APAP "3DCG mode", optional UDIS++; small learned models (e.g. a hold/phase classifier or overlay detector trained on our labels) | only if P2–P4 ratings show the gap |

Work split suggestion: the owner does range curation, anchor picks and verdicts. Agents do bounded, benchmarked implementation (this matches the ASP evaluation's §9.4). Gemini research loops can widen the literature sweep for P4/P6.

---

## 9. Open decisions for the owner

1. **Where the core lives:** (a) a new small package in Rogue Play `pipeline/src/vision/` (recommended for speed), (b) a shared standalone package that Image-Toolkit also adopts to replace its ASP pipeline (the evaluation's Option C), or (c) call Image-Toolkit as an external service through its contracts.
2. **Pipeline dependencies:** OK to add the optional `vision` extra (OpenCV, SciPy, PyAV, PySceneDetect, optionally torch/kornia) to a pipeline that is currently pyyaml-only, with lock entries?
3. **UI surface:** React desk screens (recommended, consistent with Rogue Play) or reuse Image-Toolkit's PySide stitch tab.
4. **Default motion model:** translation-only "cel mode" by default, with zoom and 3DCG as explicit opt-ins? Should a homography mode exist at all in v1?
5. **Licences of optional tools:** APISR and Overmix are GPL-3.0 (keep them out-of-process and never vendored). ProPainter is non-commercial (internal reference only, or skip it). SuperPoint weights are non-commercial (skip). Confirm.
6. **Source footage and rights:** these are reference datasets from commercial anime. Confirm the intended use (internal reference / style study versus training data for shipped assets) and how the `licence` provenance field should be set for extracted frames.
7. **Bit depth and format:** keep 16-bit PNG masters for stitches and 10-bit sources, with 8-bit exports for training?
8. **HITL stance:** stitcher v1 stops and asks on any gate failure (recommended) rather than falling back silently.
9. **Rating scale:** adopt the 0–4 coherence rating in the desk as the primary stitch metric.

---

## 10. References

**Classic stitching and alignment**
- M. Brown, D. Lowe. *Automatic Panoramic Image Stitching using Invariant Features.* IJCV 74(1), 2007. <https://link.springer.com/article/10.1007/s11263-006-0002-3>
- R. Szeliski. *Image Alignment and Stitching: A Tutorial.* Foundations and Trends in CG&V, 2006. <https://www.microsoft.com/en-us/research/publication/image-alignment-and-stitching-a-tutorial/>
- H.-Y. Shum, R. Szeliski. *Construction of Panoramic Image Mosaics with Global and Local Alignment.* IJCV 36(2), 2000.
- P. Burt, E. Adelson. *A Multiresolution Spline with Application to Image Mosaics.* ACM ToG 2(4), 1983.
- V. Kwatra et al. *Graphcut Textures.* SIGGRAPH 2003. A. Agarwala et al. *Interactive Digital Photomontage.* SIGGRAPH 2004.
- Y. Boykov, O. Veksler, R. Zabih. *Fast Approximate Energy Minimization via Graph Cuts.* PAMI 2001.
- C. Kuglin, D. Hines. *The Phase Correlation Image Alignment Method.* IEEE Conf. Cybernetics & Society, 1975. H. Foroosh, J. Zerubia, M. Berthod. *Extension of Phase Correlation to Subpixel Registration.* IEEE TIP 11(3), 2002. B. S. Reddy, B. N. Chatterji. *An FFT-based Technique for Translation, Rotation, and Scale-Invariant Image Registration.* IEEE TIP 5(8), 1996.
- G. Evangelidis, E. Psarakis. *Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization.* PAMI 30(10), 2008.
- S. Baker, I. Matthews. *Lucas–Kanade 20 Years On: A Unifying Framework.* IJCV 56, 2004.
- J. Wang, E. Adelson. *Representing Moving Images with Layers.* IEEE TIP 3(5), 1994.
- M. Traka, G. Tziritas. *Panoramic View Construction.* Signal Processing: Image Communication 18, 2003 (background mosaic + temporal median from video). <https://csd.uoc.gr/~tziritas/papers/panoramic.pdf>
- J. Zaragoza et al. *As-Projective-As-Possible Image Stitching with Moving DLT.* CVPR 2013. L. Nie et al. *Parallax-Tolerant Unsupervised Deep Image Stitching (UDIS++).* ICCV 2023. <https://github.com/nie-lang/UDIS2>

**Anime-specific**
- D. Wood, A. Finkelstein, J. Hughes, C. Thayer, D. Salesin. *Multiperspective Panoramas for Cel Animation.* SIGGRAPH 1997. <https://dl.acm.org/doi/10.1145/258734.258859>
- L. Siyao et al. *AnimeRun: 2D Animation Visual Correspondence from Open Source 3D Movies.* NeurIPS 2022 D&B. <https://lisiyao21.github.io/projects/AnimeRun>
- B. Wang et al. *APISR: Anime Production Inspired Real-World Anime Super-Resolution.* CVPR 2024 (I-frame selection, compression-aware SR). <https://github.com/Kiteretsu77/APISR>
- *Fast Sprite Decomposition from Animated Graphics.* arXiv 2408.03923 (2024). *LayerAnimate.* arXiv 2501.08295 (2025). *Generative Omnimatte.* arXiv 2411.16683 (2024).
- Overmix (GPL-3.0): multi-frame averaging, sub-pixel offsets, logo removal, animation separation. <https://github.com/spillerrec/Overmix> · design notes: <https://spillerrec.dk/2013/02/stitching-anime-screenshots-in-overdrive/>
- id-fa/stitch-candidates (MIT): `panorama_recon.py`, masked NCC + Gauss–Newton similarity, joint least squares, overlay detection, temporal median. <https://github.com/id-fa/stitch-candidates>
- ACFHarbinger/Anime-Stitch-Pipeline (the owner's ASP). <https://github.com/ACFHarbinger/Anime-Stitch-Pipeline>

**Libraries and models**
- OpenCV stitching / ECC / phaseCorrelate; kornia (Apache-2.0); scikit-image `phase_cross_correlation`; SciPy `least_squares`; Ceres Solver.
- PySceneDetect (BSD-3) <https://github.com/Breakthrough/PySceneDetect>; TransNetV2 (MIT) <https://github.com/soCzech/TransNetV2>; AutoShot <https://github.com/wentaozhu/AutoShot>.
- PyAV; decord (Apache-2.0); torchcodec (BSD-3); ffmpeg `fieldmatch`/`decimate`/`mpdecimate`/`select`.
- LoFTR (Apache-2.0), LightGlue (Apache-2.0), RoMa (MIT), Efficient LoFTR.
- BiRefNet (MIT); SkyTNT anime-segmentation (Apache-2.0) <https://github.com/SkyTNT/anime-segmentation>; SAM 2.
- Real-ESRGAN (BSD-3); APISR (GPL-3.0); ProPainter (S-Lab, non-commercial); Anime2Sketch (MIT).
