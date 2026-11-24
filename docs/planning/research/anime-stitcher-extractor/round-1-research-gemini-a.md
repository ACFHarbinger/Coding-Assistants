# Topic 2 (`anime-stitcher-extractor`) — Round 1 Research: Gemini-A (Q1, Q2 + Secondary Q9 Bridge)

- **Author:** Gemini-A (Fernandes's) (`gemini-1`, branch `agent/gemini`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 2 (Research)
- **Assigned Questions:** Primary **Q1** (anime/cel panorama prior art & mathematical divergence from 3D photo stitching), Primary **Q2** (anchor-frame sparse pose-graph optimization, masked phase correlation, skip edges vs adjacent-only, robust losses, masked direct/ECC refinement), plus Secondary evidence bridge on **Q9** (Image-Toolkit `bundle_adjust.py` / `ecc.py` / `synthetic.py` code audit).
- **Note on source design:** `image-stitcher-extractor-design.md` was not present on `main` (`e125edb1`) at research time; all comparisons reference the design summary in `.agent/prompts/briefs/gemini-research-loop.md` (§"Source designs" item 2) and read-only files in `/home/pkhunter/Repositories/Repo/Image-Toolkit/`.

---

## Executive Proposals (Summary of Findings)

1. **Q1 (Motion model & multiplane boundary):** We recommend adopting **2D per-layer translation `(t_x, t_y)`** as the default motion model and **2D translation + isotropic zoom `(s, t_x, t_y)`** as the opt-in zoom model, rejecting 8-DOF homography and spherical/cylindrical projection for anime pans. However, literature on traditional cel animation (Wood et al., SIGGRAPH 1997; Wang & Adelson, IEEE TIP 1994) establishes two real anime exceptions where a single global 2D translation fails: **(a) multiplane parallax** (foreground/midground/background layers sliding at different pixel speeds) and **(b) intentional multiperspective painted pans** (curved/spliced background layouts). We propose detecting residual parallax (bimodal motion peaks or high post-alignment background residual) and either restricting reconstruction to the dominant background layer or escalating to operator crop/reject, rather than upgrading to 8-DOF homography.
2. **Q1 (Overmix lessons & GPL-3.0 boundary):** `spillerrec/Overmix` is licensed under **GPL-3.0**. We recommend porting its *algorithmic ideas* cleanly from scratch (sub-pixel floating-point accumulation on static backgrounds, animation-phase separation before compositing, 16-bit internal precision) while **never linking, copying, or embedding Overmix source code** into a closed-source commercial pipeline or shipped game.
3. **Q2 (Resolving the skip-edge tension):** The source design calls for adjacent + skip edges, while Image-Toolkit's Critical Evaluation §9.2 advises adjacent-only chaining ("no skip edges, no BA drama"). Direct inspection of Image-Toolkit's `bundle_adjust.py` shows a *possible contributing factor* to ASP's pose-graph failures (the Critical Evaluation attributes the catastrophic cases mainly to matching/BA misplacing frames when character motion is mistaken for camera pan, not to gauge handling): it solved 4/6-DOF affine with **soft penalty gauge fixing** (`reg_anchor = 2000.0`, `reg_identity = 1e5` inside a Cauchy-wrapped residual vector) over ungated skip edges. We propose **Option A (adjacent-only chain)** vs **Option B (recommended: adjacent backbone + overlap-gated short skip edges `|j-i| ≤ 3` where masked overlap ≥ 50%, hard anchor-frame gauge elimination `t_anchor = (0,0), σ_anchor = 0`, decoupled linear IRLS/GNC-TLS for log-scale `σ` then translation `t`)**. Both are fast, sparse, exact-gauge, and testable head-to-head on synthetic ground truth.
4. **Q2 (Masked FFT & Direct/ECC refinement):** We recommend **Padfield (2012) masked normalized cross-correlation in the Fourier domain** (`skimage.registration.phase_cross_correlation(..., reference_mask=..., moving_mask=...)`, BSD-3-Clause) over ASP's zero-filling + `cv2.phaseCorrelate`, because zero-filling injects artificial high-contrast silhouette edges at the character mask boundary that bias the FFT phase peak. For direct sub-pixel polish against the mosaic, we recommend **gradient-gated, drift-clamped Inverse Compositional ECC** (Evangelidis & Psarakis 2008; Baker & Matthews 2004), strictly disabled on low-gradient flat-cel frames where the photometric Hessian is ill-conditioned.

---

## Q1: Anime/Cel Panorama Prior Art & Mathematical Divergence from 3D Photo Stitching

### 1.1 Why 3D Photo Panorama Geometry Is the Wrong Model for Anime Pans

In classical 3D photo stitching, a camera rotates around its optical center (zero translation), inducing an 8-DOF planar projective homography $H_{ij} = K_i R_i R_j^\top K_j^{-1}$ between views, refined by nonlinear 3D bundle adjustment over focal lengths and rotation vectors and projected onto a cylinder or sphere for wide fields of view:

- **Claim 1.1.1 — Photo panorama homography & spherical/cylindrical projection assume a rotating 3D camera:**
  - **Source:** Richard Szeliski, *"Image Alignment and Stitching: A Tutorial"*, *Foundations and Trends in Computer Graphics and Vision*, Vol. 2, No. 1 (2006), pp. 1–104 — [Microsoft Research publication page](https://www.microsoft.com/en-us/research/publication/image-alignment-and-stitching-a-tutorial/) / [Now Publishers record](https://nowpublishers.com/article/Details/CGV-009) / [DOI: 10.1561/0600000009](https://doi.org/10.1561/0600000009).
  - **Quote / Figure:** Szeliski formalizes the 2D motion hierarchy from 2-DOF translation ($x' = x + t$) through 3-DOF Euclidean, 4-DOF similarity, 6-DOF affine, to 8-DOF projective homography, showing that 8-DOF homographies and cylindrical/spherical projections model a *purely rotating* 3D camera (or a single 3D plane under perspective), whereas translating cameras over multi-depth scenes suffer parallax ghosting that global homography cannot solve.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` (definitive tutorial monograph).
- **Claim 1.1.2 — Feature-based photo stitching (AutoStitch / OpenCV `PANORAMA`) relies on rich corners, 3D rotation BA, and horizon straightening:**
  - **Source:** Matthew Brown & David G. Lowe, *"Automatic Panoramic Image Stitching using Invariant Features"*, *International Journal of Computer Vision (IJCV)*, Vol. 74, No. 1 (2007), pp. 59–73 — [DOI: 10.1007/s11263-006-0002-3](https://doi.org/10.1007/s11263-006-0002-3).
  - **Quote / Figure:** Brown & Lowe model inter-image warps as $H_{ij} = K_i R_i R_j^\top K_j^{-1}$, refine camera rotations $R_i$ and focal lengths $f_i$ jointly with Levenberg-Marquardt bundle adjustment under a Huber-like robust reprojection loss, and rely on SIFT invariant keypoints plus RANSAC verification.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study`.
- **Claim 1.1.3 — OpenCV `Stitcher::SCANS` already abandons spherical homography for flat planar scans, switching to 4-DOF similarity (`BundleAdjusterAffinePartial`), which plausibly (inference, not tested) explains why it beat ASP's 6-DOF pipeline on coherence:**
  - **Source 1:** OpenCV 4.x official documentation & source — [OpenCV `cv::Stitcher` docs](https://docs.opencv.org/4.x/d2/d8d/classcv_1_1Stitcher.html) and [`opencv/modules/stitching/src/stitcher.cpp`](https://github.com/opencv/opencv/blob/4.x/modules/stitching/src/stitcher.cpp) (2024–2026 `4.x` branch).
  - **Quote / Figure:** In `Stitcher::SCANS` mode, OpenCV configures `AffineBestOf2NearestMatcher`, `AffineBasedEstimator`, `BundleAdjusterAffinePartial` (4-DOF similarity: uniform scale, rotation, `tx`, `ty`), `AffineWarper`, and `NoExposureCompensator` rather than spherical warpers or `BundleAdjusterRay`.
  - **Source 2:** Local read-only repo evidence — `/home/pkhunter/Repositories/Repo/Image-Toolkit/docs/moon/reports/stitching-ASP_Critical_Evaluation_2026-07-08.md` (2026-07-08), §1 & Appendix A.
  - **Quote / Figure:** Across the 97-test anime benchmark (S160, 2026-06-23), OpenCV `SCANS` beat Image-Toolkit's 30,640-line 6-DOF ASP `45 simple_better` vs `10 asp_better` (`41 comparable`, `1 insufficient`), with GT-SSIM `0.6934` vs `0.6526` and `seam_visibility` `4.21` vs `25.77` (6.1× better).
  - **Confidence:** `high` | **Evidence level:** `official docs` + `code` + internal empirical benchmark.

**Mathematical consequence for anime pans:**
In 2D anime compositing (After Effects / RETAS / OpenToonz / traditional animation stands), a panning shot is physically a **2D orthographic camera window sliding over flat painted artwork layers**:
$$\mathbf{x}_{\text{canvas}} = s_i \mathbf{x}_i + \mathbf{t}_i, \qquad s_i > 0,\;\mathbf{t}_i \in \mathbb{R}^2$$
(reducing to $\mathbf{x}_{\text{canvas}} = \mathbf{x}_i + \mathbf{t}_i$ whenever zoom is absent, and optionally adding small in-plane roll $\theta_i$ only for Dutch-angle/camera-shake shots). Fitting an 8-DOF homography or 6-DOF full affine to a 2-DOF pan adds 4–6 **unphysical nuisance degrees of freedom** (perspective keystone $h_{31}, h_{32}$, anisotropic shear) that absorb foreground animation error and flat-region noise, producing wedge distortion, horizontal shear bands, and BA ratio explosions (e.g., ASP `test77` BA ratio `26.976` reported in `stitching-ASP_Critical_Evaluation_2026-07-08.md` §4).

### 1.2 Classic & Recent Literature on Cel Animation, Multiplane Pans, and Layered Mosaicking

- **Claim 1.2.1 — Traditional cel panoramas intentionally use multiplane layers and sometimes non-Euclidean multiperspective painted layouts:**
  - **Source:** Daniel N. Wood, Adam Finkelstein, John F. Hughes, Craig E. Thayer & David H. Salesin, *"Multiperspective Panoramas for Cel Animation"*, *Proceedings of ACM SIGGRAPH 1997*, pp. 243–250 — [DOI: 10.1145/258734.258859](https://doi.org/10.1145/258734.258859) / [Brown University paper page](https://cs.brown.edu/people/jhughes/papers/Wood-MPF-1997/main.htm).
  - **Quote / Figure:** Traditional cel animation pans scroll a framing window across wide 2D background paintings (and stacked multiplane sheets moving at distinct speeds) that often embed multiple shifting vantage points along the camera path to evoke 3D depth on a flat plate.
  - **Design implication:** Even when a painted anime background looks 3D, a *single-layer* background pan across that painted plate still obeys exact 2D translation (+ scale) in image space! Where single-model 2D translation *does* break is **multiplane parallax** (e.g., foreground railings/trees/characters sliding at $1.5\times$–$2\times$ the sky/room speed) or **3D CG backgrounds** (camera-tracked 3DCG environments in modern anime, which do obey 3D perspective/homography).
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study`.
- **Claim 1.2.2 — Layered video representation (intensity + alpha + per-layer parametric motion) is the principled decomposition for multiplane / occluded scenes:**
  - **Source:** John Y. A. Wang & Edward H. Adelson, *"Representing Moving Images with Layers"*, *IEEE Transactions on Image Processing*, Vol. 3, No. 5 (September 1994), pp. 625–638 — [DOI: 10.1109/83.334981](https://doi.org/10.1109/83.334981).
  - **Quote / Figure:** Wang & Adelson decompose moving sequences into depth-ordered 2D layers—each carrying an intensity/texture map, an alpha opacity map, and a parametric velocity map—accumulating occluded background pixels across frames cleanly instead of smearing discontinuities across a single rubber-sheet flow field.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study`.
- **Claim 1.2.3 — Modern neural layered atlases confirm the layered 2D canvas abstraction, but require costly per-clip optimization unsuitable as a fast default stitcher:**
  - **Source:** Yoni Kasten, Dolev Ofri, Oliver Wang & Tali Dekel, *"Layered Neural Atlases for Consistent Video Editing"*, *ACM Transactions on Graphics (SIGGRAPH Asia 2021)* — [arXiv:2109.11418](https://arxiv.org/abs/2109.11418) (September 2021).
  - **Quote / Figure:** Kasten et al. unwrap dynamic video into unified 2D background and foreground atlases plus alpha maps via per-video coordinate MLPs supervised by reconstruction, optical flow, and rigidity losses, operating entirely in 2D without 3D reconstruction.
  - **Design implication:** Useful conceptual validation of layered 2D atlases, but per-video MLP optimization is orders of magnitude slower than Fourier/pose-graph stitching and introduces neural softening on crisp cel ink lines.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` / `preprint` (the arXiv page names no venue; TOG/SIGGRAPH Asia publication not confirmed from that page).
- **Claim 1.2.4 — 2025–2026 anime layer-decomposition literature targets single-image / generative layering rather than classical multi-frame pan mosaicking, confirming a genuine literature gap:**
  - **Sources:**
    - *"ToonOut: Fine-tuned Background-Removal for Anime Characters"* (September 2025) — [arXiv:2509.06839](https://arxiv.org/abs/2509.06839) (preprint; anime-specific foreground/background matting—flagged for Gemini-B's Q3 licence/quality check).
    - *"LayerAnimate: Layer-level Control for Animation"* (January 2025) — [arXiv:2501.08295](https://arxiv.org/abs/2501.08295) (preprint; generative layer-controlled animation).
    - Jian Lin, Chengze Li et al., *"See-through: Single-image Layer Decomposition for Anime Characters"* (February 2026) — [arXiv:2602.03749](https://arxiv.org/abs/2602.03749) (preprint; decomposes single anime stills into inpainted 2.5D body-part layers).
    - Tianyu Zhang, Dongchi Li, Keiichi Sawada & Haoran Xie, *"Workflow-Aware Structured Layer Decomposition for Illustration Production"* (March 2026) — [arXiv:2603.14925](https://arxiv.org/abs/2603.14925) (preprint; separates line art, flat color, shadow, highlight).
  - **Confidence:** `medium` | **Evidence level:** `preprint` (metadata/abstracts verified; full PDFs not downloaded per research-loop no-download rule).

### 1.3 Specialist Prior Art: `spillerrec/Overmix` (and GPL-3.0 Licence Analysis)

- **Claim 1.3.1 — Overmix is the dominant specialist open-source anime stitcher and succeeds via sub-pixel multi-frame averaging, 10-bit/16-bit precision, and animation-phase separation, NOT seam cutting:**
  - **Source 1:** `spillerrec/Overmix` repository — [https://github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix) (README & source).
  - **Quote / Figure:** Overmix reconstructs panned anime scenes from overlapping frames using automatic sub-pixel vertical/horizontal offset detection, 10-bit YUV input and 16-bit internal rendering with dithering, multi-threaded pixel averaging (suppressing MPEG compression artifacts, banding, and logos), and cyclic animation separation.
  - **Source 2:** Local read-only source-code audit — `/home/pkhunter/Repositories/Repo/Image-Toolkit/archive/agent/cache/asp_opencv_overmix_comparison.md` (2026-06-22), §§2.2, 3.1, 3.4, 3.6, 6.
  - **Quote / Figure:** Overmix uses `RecursiveAligner` (divide-and-conquer pairwise alignment via `GradientComparator` / `MultiScaleComparator` alpha-weighted pixel differences), `LinearAligner` (least-squares drift removal assuming constant scroll velocity), `AnimationSeparator` (pairwise-error change-point clustering into animation layers), and `SumPlane` floating-point sub-pixel pixel averaging with Mitchell output resampling.
  - **Weaknesses of Overmix for our design:** (1) `GradientComparator` brute-force search is $O(R^2)$ in motion range and slow on large displacements; (2) `LinearAligner` assumes constant pan speed (breaks on eased/variable-speed pans); (3) pure averaging ghosts any unclustered animated foreground; (4) **GPL-3.0 copyleft licence**.
  - **Confidence:** `high` | **Evidence level:** `code` + `official docs`.
- **Claim 1.3.2 — Overmix licence (`GPL-3.0`) prevents incorporating or linking its code into proprietary/closed-source commercial software:**
  - **Source:** `spillerrec/Overmix` LICENSE (`GNU General Public License v3.0`) — [https://github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix) and GNU GPLv3 text [https://www.gnu.org/licenses/gpl-3.0.txt](https://www.gnu.org/licenses/gpl-3.0.txt).
  - **Licence status (read from licence terms):** **GPL-3.0 (strong copyleft).** Commercial use is permitted, *provided* any distributed derivative or linked work is also licensed under GPL-3.0 with complete corresponding source code. Running Overmix as an isolated external offline utility does not ship inside the game binary, but **we recommend never porting or copying Overmix source code** into Rogue Play's repo; re-implement the mathematical ideas (sub-pixel accumulation, phase grouping) cleanly on permissive dependencies (`Apache-2.0` / `BSD-3-Clause`).
  - **Confidence:** `high` | **Evidence level:** `official docs` (licence text).

---

## Q2: Anchor-Frame Sparse Pose-Graph Optimization, Masked FFT & Direct Photometric Refinement

### 2.1 Pairwise Translation (+ Scale): Why Masked Fourier NCC Beats Zero-Filled Phase Correlation

- **Claim 2.1.1 — Standard FFT phase correlation cannot ignore foreground character masks by zero-filling without introducing spurious silhouette edges; Padfield (2012) solves exact masked NCC in the Fourier domain in $O(N \log N)$:**
  - **Source 1:** Dirk Padfield, *"Masked Object Registration in the Fourier Domain"*, *IEEE Transactions on Image Processing*, Vol. 21, No. 5 (May 2012), pp. 2706–2718 — [DOI: 10.1109/TIP.2011.2181402](https://doi.org/10.1109/TIP.2011.2181402).
  - **Quote / Figure:** Padfield embeds arbitrary spatial masks directly into the Fourier-domain normalized cross-correlation numerator and local-variance denominators, achieving exact masked normalized cross-correlation (MNCC) in $O(N \log N)$ via FFTs without local-minima traps and with extensions to rotation/scale.
  - **Source 2:** `scikit-image` official API — [`skimage.registration.phase_cross_correlation`](https://scikit-image.org/docs/stable/api/skimage.registration.html#skimage.registration.phase_cross_correlation) (implements both Padfield 2012 via `reference_mask`/`moving_mask` and Guizar-Sicairos et al. 2008 subpixel upsampling).
  - **Source 3:** Manuel Guizar-Sicairos, Samuel T. Thurman & James R. Fienup, *"Efficient subpixel image registration algorithms"*, *Optics Letters*, Vol. 33, No. 2 (2008), pp. 156–158 — [DOI: 10.1364/OL.33.000156](https://doi.org/10.1364/OL.33.000156).
  - **Quote / Figure:** Guizar-Sicairos et al. refine the integer FFT correlation peak to $1/\kappa$ sub-pixel accuracy using a localized matrix-multiply DFT in a $1.5 \times 1.5$-pixel neighborhood around the peak, avoiding full-frame zero-padded FFT memory blowup.
  - **Comparison with Image-Toolkit ASP:** In `Image-Toolkit/docs/ASP_ARCHITECTURE.md` §3.7.2 (Attempt 3a), ASP zeroed out foreground pixels (`mask == 0`) on a high-passed luma image and called `cv2.phaseCorrelate(g_i, g_j, hann)`. Zeroing foreground pixels creates a sharp artificial step discontinuity along the character's moving silhouette, which contributes strong high-frequency phase energy at the *character's* displacement rather than the background's! Replacing zero-fill + `cv2.phaseCorrelate` with **Padfield masked FFT NCC** (on overlap-normalized background masks, optionally preceded by a gentle Hann/Tukey window only on frame borders, not mask interiors) removes this artifact by construction.
  - **Caveat (important for Q2):** In `scikit-image`, `phase_cross_correlation` with `reference_mask` computes integer-pixel Padfield MNCC (current scikit-image docs state `upsample_factor` is "not used if any of `reference_mask` or `moving_mask` is not None"—verify exact version behavior before coding, or follow integer Padfield MNCC with sub-pixel parabolic peak fit / masked ECC). Also, for zoom shots ($s_{ij} \neq 1$), pure translation FFT degrades once $|\ln s_{ij}| \gtrsim 0.03$; log-polar Fourier-Mellin magnitude correlation (on background-masked gradient magnitude) or a small 1D scale pyramid ($s \in [0.95, 1.05]$) is needed to initialize $s_{ij}$.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `official docs`.

### 2.2 Global Translation Pose Graphs: Planar Stitching Prior Art (Preibisch 2009, MIST 2017) & Gauge Fixing

2D anime pans are mathematically closer to **tiled 2D planar microscopy stitching** than to 3D spherical tourist panoramas! Two landmark peer-reviewed microscopy stitchers solved the exact 2D translation pose-graph problem with phase correlation:

- **Claim 2.2.1 — Global optimization over pairwise phase-correlation translations eliminates sequential chain drift, and physical step/repeatability bounds reject sparse-region outliers:**
  - **Source 1:** Stephan Preibisch, Stephan Saalfeld & Pavel Tomancak, *"Globally optimal stitching of tiled 3D microscopic image acquisitions"*, *Bioinformatics*, Vol. 25, No. 11 (June 2009), pp. 1463–1465 — [DOI: 10.1093/bioinformatics/btp184](https://doi.org/10.1093/bioinformatics/btp184).
  - **Quote / Figure:** Preibisch et al. compute pairwise shifts via Fourier phase correlation and solve a global least-squares system over all overlapping tile pairs (with iterative link dropping of outlier residuals) to prevent sequential drift accumulation.
  - **Source 2:** Joe Chalfoun et al., *"MIST: Accurate and Scalable Microscopy Image Stitching Tool with Stage Modeling and Error Minimization"*, *Scientific Reports*, Vol. 7, Art. 4988 (2017) — [DOI: 10.1038/s41598-017-04567-y](https://doi.org/10.1038/s41598-017-04567-y).
  - **Quote / Figure:** MIST models physical stage repeatability $r$ from pairwise translations, constrains translation optimization to a bounded $(4r)^2$ search window to filter sparse/blank-region outliers, and achieves centroid distance error $< 2\%$ of a single FOV.
  - **Anime translation analogue:** On anime pans, the analogue of MIST's stage-repeatability bound is **camera velocity continuity** (adjacent frame steps $|\Delta \mathbf{t}_i - \Delta \mathbf{t}_{i-1}|$ stay smooth except at cut/hold boundaries), which bounds false FFT peaks on textureless sky/wall frames without assuming constant velocity (unlike Overmix's `LinearAligner`).
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study`.

- **Claim 2.2.2 — Gauge freedom should (recommendation) be fixed by hard-eliminating the anchor frame's variables, NOT by soft penalty terms inside a robust loss:**
  - **Source 1:** Bill Triggs, Philip F. McLauchlan, Richard I. Hartley & Andrew W. Fitzgibbon, *"Bundle Adjustment — A Modern Synthesis"*, *Vision Algorithms: Theory and Practice*, LNCS Vol. 1883 (2000), pp. 298–372 — [DOI: 10.1007/3-540-44480-7_21](https://doi.org/10.1007/3-540-44480-7_21).
  - **Quote / Figure:** Relative-only pose systems have unobservable global coordinate freedoms (gauge freedom) that make the Hessian/information matrix rank-deficient; Triggs et al. establish exact gauge fixing (e.g., locking an anchor datum) so the reduced normal matrix is strictly positive definite without distorting covariance or residuals.
  - **Source 2 (Direct Code Audit of Image-Toolkit ASP):** `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/alignment/bundle_adjust.py`, lines 246–259 & 434–440 (read-only).
  - **Quote / Figure:** ASP fixes frame 0 via a soft penalty `(x[0:4] - [1,0,0,0]) * 2000.0` (line 247–249) and regularizes all frames' linear part toward identity with `reg_identity = 1e5` (line 254–258) *inside* the same `_residuals` vector passed to `scipy.optimize.least_squares(..., loss='cauchy')`.
  - **Why hard elimination of the anchor frame `a` is strictly superior:**
    1. Fixing the user's chosen **anchor frame** $a$ (e.g., the hero character pose frame, not blindly frame `0`) by setting $\mathbf{t}_a \equiv (0, 0)$ and $\sigma_a \equiv \ln(s_a) \equiv 0$ and omitting index $a$ from the unknown vector $\mathbf{x} \in \mathbb{R}^{2(N-1)}$ (or $\mathbb{R}^{3(N-1)}$) makes the weighted graph Laplacian $L_w^{(-a)}$ **strictly symmetric positive definite (SPD)** whenever the edge graph is connected.
    2. It eliminates condition-number blowup (`1e5` penalty vs `~1 px` data gives $\kappa \sim 10^{10}$), avoids robust-loss interaction with gauge constraints, and guarantees the anchor frame never receives a sub-pixel resampling blur!
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `code`.

### 2.3 Exact Formulation for 2D Translation + Zoom: Decoupled Linear IRLS / GNC-TLS vs Nonlinear LM

Let each frame $i \in \{0,\dots,N-1\}$ map pixel coordinates to the anchor canvas via $\mathbf{x}_{\text{canvas}} = s_i \mathbf{x}_i + \mathbf{t}_i$, with log-scale $\sigma_i = \ln s_i$ and anchor gauge $\sigma_a = 0,\;\mathbf{t}_a = \mathbf{0}$. Given pairwise relative measurements $(\hat{s}_{ij}, \Delta\hat{\mathbf{t}}_{ij})$ on edge $(i, j) \in \mathcal{E}$ with confidence $c_{ij} > 0$:

1. **Stage A — Global log-scale solve (if zoom is active):**
   $$\min_{\{\sigma_i : i \neq a\}} \sum_{(i,j)\in\mathcal{E}} c_{ij}\,\rho\!\left(\sigma_j - \sigma_i - \ln \hat{s}_{ij}\right)$$
   This residual is **strictly linear** in $\sigma$!
2. **Stage B — Global 2D translation solve (with $s_i = e^{\sigma_i}$ fixed, or $s_i \equiv 1$ for pure pans):**
   $$\min_{\{\mathbf{t}_i : i \neq a\}} \sum_{(i,j)\in\mathcal{E}} c_{ij}\,\rho\!\left(\|\mathbf{t}_j - \mathbf{t}_i - s_i\,\Delta\hat{\mathbf{t}}_{ij}\|_2\right)$$
   This residual is **strictly linear** in $\mathbf{t}$ (and decouples into $x$ and $y$ under coordinate-wise IRLS, or couples mildly via isotropic 2D norm weights $w_{ij} = \psi(r_{ij})/r_{ij}$)!
3. **Optional Stage C — Joint polish (only if zoom is active):** 2–5 iterations of sparse Gauss-Newton / TRF (`scipy.optimize.least_squares` with analytic sparse Jacobian, anchor eliminated) if scale and translation interact through large pixel lever arms.

- **Claim 2.3.1 — Robust loss choice (Huber vs Cauchy vs Geman-McClure / GNC-TLS) controls the trade-off between global convexity and gross-outlier immunity:**
  - **Source 1:** Jonathan T. Barron, *"A General and Adaptive Robust Loss Function"*, *CVPR 2019* — [arXiv:1701.03077](https://arxiv.org/abs/1701.03077) (2017/2019).
  - **Quote / Figure:** Barron unifies classical M-estimators via a single shape parameter $\alpha$: $\alpha = 2$ ($L_2$), $\alpha = 1$ (pseudo-Huber / Charbonnier, convex, bounded influence gradient), $\alpha = 0$ (Cauchy/Lorentzian, non-convex, redescending), and $\alpha = -2$ (Geman-McClure, strongly redescending, completely suppresses gross outliers).
  - **Source 2:** Heng Yang, Pasquale Antonante, Vasileios Tzoumas & Luca Carlone, *"Graduated Non-Convexity for Robust Spatial Perception: From Non-Minimal Solvers to Global Outlier Rejection"*, *IEEE Robotics and Automation Letters (RA-L)* / ICRA 2020 — [arXiv:1909.08605](https://arxiv.org/abs/1909.08605) (2020).
  - **Quote / Figure:** Using Black-Rangarajan duality, GNC-GM / GNC-TLS embeds a non-convex redescending loss (Geman-McClure or Truncated Least Squares) into a graduated sequence of convex-to-non-convex weighted least-squares solves, tolerating 70–80% outlier measurements without needing an accurate initial guess.
  - **Why this fits 2D translation+zoom extraordinarily well:** Because each inner weighted least-squares subproblem for Stages A and B is a **linear sparse SPD graph-Laplacian solve** ($L_w^{(-a)} \mathbf{t} = \mathbf{b}_w$, solvable in $<1\text{ ms}$ for $N \le 500$ frames via Cholesky / `scipy.sparse.linalg.spsolve`), running **convex Huber IRLS first** (globally unique optimum, zero local-minima risk) followed by **GNC-GM / Cauchy redescending IRLS** (to drive bad skip edges to near-zero weight) gives global optimality *and* hard outlier rejection with ~50 lines of clean code—no 6-DOF finite-difference LM needed!
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study`.

### 2.4 Resolving the Contested Design Tension: Adjacent-Only Chain vs Overlap-Gated Skip Edges

There is an explicit architectural conflict between our two primary inputs:
- **Source design summary:** *"masked windowed phase correlation (adjacent frames plus skip edges) → a sparse robust least-squares pose graph with the anchor frame fixed as the gauge"*.
- **Image-Toolkit Critical Evaluation §9.2:** *"Stage 1 — translation-chain alignment on adjacent frames only... accumulate along the chain, one global least-squares polish. No skip edges, no 6-DOF, no BA drama"*.

| Dimension | Option A: Adjacent-Only Chain (`|j - i| = 1`) | Option B (Recommended): Adjacent Backbone + Overlap-Gated Short Skip Edges (`|j - i| ∈ {2, 3}`) |
|---|---|---|
| **Graph topology** | Path graph ($N-1$ edges, zero cycles) | Sparse banded graph (~$2N$–$3N$ edges, local cycles) |
| **Drift over 100-frame pan** | Accumulates unobservably ($\sigma_{\text{drift}} \propto \sqrt{N}$ random walk; systematic 0.2 px bias → 20 px error) | Local cycles detect and correct single-step bias; GNC/Huber isolates any single bad adjacent step |
| **Cycle consistency check** | Impossible (a tree has zero residuals by construction—bad steps go undetected unless velocity jumps!) | Every triangle `(i, i+1, i+2)` yields a direct loop-closure residual $e_{i,i+1,i+2} = \|\Delta \mathbf{t}_{i,i+1} + \Delta \mathbf{t}_{i+1,i+2} - \Delta \mathbf{t}_{i,i+2}\|_2$ |
| **Failure mode** | One blank/flashed frame breaks the whole chain with no recovery path | Ungated long skip edges with low overlap or animating characters can corrupt BA (Critical Evaluation traces the ASP `test07` failure to matching/BA misplacement, not specifically to skip edges) |
| **Mitigation** | Pair with monotonicity check + HITL stop-on-fail | Strictly gate skip edges: add `(i, j)` for $2 \le j-i \le 3$ **only if** (1) chain-predicted overlap $\ge 50\%$, (2) masked bg pixel overlap $\ge 15\%$ of frame, (3) Padfield NCC peak exceeds threshold, and (4) triangle residual passes GNC-TLS. Drop skip edges cleanly back to Option A if none pass. |

**Recommendation:** Recommend **Option B** with strict overlap/confidence gating and hard anchor-frame gauge elimination, because a tree (Option A) literally cannot run least-squares residual checking—the "one global least-squares polish" mentioned in Critical Evaluation §9.2 is a mathematical no-op on a tree with $N-1$ edges and $N-1$ unknowns! However, keep Option A as a deterministic fallback/ablation mode in the synthetic benchmark (Q8) so Gemini-B (Critic Lead) and Mistral can challenge whether skip edges help or hurt on real irregular-scroll anime tests.

### 2.5 Masked Direct / ECC Photometric Refinement Against the Mosaic

- **Claim 2.5.1 — ECC is affine-illumination invariant, and Inverse Compositional (IC) alignment against a fixed mosaic precomputes the template gradient and Hessian once:**
  - **Source 1:** Georgios D. Evangelidis & Emmanouil Z. Psarakis, *"Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization"*, *IEEE TPAMI*, Vol. 30, No. 10 (October 2008), pp. 1858–1865 — [DOI: 10.1109/TPAMI.2008.113](https://doi.org/10.1109/TPAMI.2008.113) / [HAL preprint](https://inria.hal.science/inria-00349022).
  - **Quote / Figure:** ECC maximizes zero-mean normalized cross-correlation (invariant to affine intensity gain and bias) via Forward Additive or Inverse Compositional closed-form linearized updates, achieving sub-pixel alignment accuracy and implemented in OpenCV as `cv::findTransformECC`.
  - **Source 2:** Simon Baker & Iain Matthews, *"Lucas-Kanade 20 Years On: A Unifying Framework"*, *IJCV*, Vol. 56, No. 3 (2004), pp. 221–255 — [DOI: 10.1023/B:VISI.0000011205.11775.fd](https://doi.org/10.1023/B:VISI.0000011205.11775.fd).
  - **Quote / Figure:** In Inverse Compositional (IC) alignment, derivatives and the Hessian $\mathbf{H} = \sum_{\mathbf{x}} [\nabla T \frac{\partial \mathbf{W}}{\partial \mathbf{p}}]^\top [\nabla T \frac{\partial \mathbf{W}}{\partial \mathbf{p}}]$ are evaluated on the fixed template $T$ (here, the initial background mosaic) and can be precomputed instead of re-evaluated at every iteration.
  - **Code audit finding (`Image-Toolkit/middleware/src/stitching/alignment/ecc.py`, lines 61–127):** ASP's `_ecc_refine` did *not* refine against a mosaic; it ran pairwise `cv2.findTransformECC(frames[i-1], frames[i])` using only `bg_masks[i-1]` (single mask) and computed `tx_i_new = M_prev[0,2] - tx_rel_ec` against the un-updated `affines[i-1]`, discarding global consistency!
  - **Flat-cel failure mode & proposed guardrails:** Both Szeliski (2006) and Evangelidis & Psarakis (2008) note that direct gradient-based methods have a narrow convergence basin (typically a few pixels at coarse pyramid level) and fail when spatial gradients $\nabla T \approx 0$ (flat cel skies/walls). Therefore, we recommend running masked IC-ECC against the initial temporal-median background mosaic **only on the background mask**, restricted to **2-DOF translation** (or 3-DOF translation+scale on zoom shots), **gated by** (1) minimum masked edge-gradient energy / Hessian condition number $\kappa(\mathbf{H}) < \kappa_{\max}$, (2) coarse-to-fine 2–3 level pyramid, and (3) hard rejection if $|\Delta \mathbf{t}_{\text{ECC}}| > 2.5\text{ px}$ or post-ECC masked NCC decreases.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` + `code`.

---

## Licence Verification Table (Tools & Libraries Cited in Q1/Q2)

| Library / Tool | Version / Ref | Exact Licence (read from licence text) | Commercial & Shipped-Game Status | Notes |
|---|---|---|---|---|
| **OpenCV** (`opencv/opencv`) | `4.5.0+` (`4.x` branch) | **Apache-2.0** ([github.com/opencv/opencv/blob/4.x/LICENSE](https://github.com/opencv/opencv/blob/4.x/LICENSE)) | **Permissive — OK** for commercial pipelines & shipped games (include notice/licence; explicit patent grant). | Pre-4.5.0 was BSD-3-Clause. Avoid `opencv_contrib` nonfree modules (SIFT moved to main repo in 4.4+, patent expired 2020). |
| **SciPy** (`scipy/scipy`) | Current `1.x` | **BSD-3-Clause** ([github.com/scipy/scipy/blob/main/LICENSE.txt](https://github.com/scipy/scipy/blob/main/LICENSE.txt)) | **Permissive — OK** for commercial pipelines & shipped games (retain copyright/disclaimer). | Covers `scipy.sparse.linalg.spsolve`, `scipy.optimize.least_squares` (`huber`, `cauchy`, `soft_l1`). |
| **scikit-image** (`scikit-image/scikit-image`) | Current `0.2x` | **BSD-3-Clause** ([github.com/scikit-image/scikit-image/blob/main/LICENSE.txt](https://github.com/scikit-image/scikit-image/blob/main/LICENSE.txt)) | **Permissive — OK** for commercial pipelines & shipped games (retain copyright/disclaimer). | Provides `skimage.registration.phase_cross_correlation` (Padfield 2012 + Guizar-Sicairos 2008). |
| **Overmix** (`spillerrec/Overmix`) | `master` | **GPL-3.0** ([github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix)) | **Strong copyleft — DO NOT link or copy code** into proprietary/closed-source tools or shipped game. | Algorithmic concepts (sub-pixel averaging, phase grouping) are not copyright-restricted; re-implement cleanly from scratch. |

---

## Secondary Bridge Findings for Q9 (Direct Read-Only Code Audit of Image-Toolkit)

Reading `/home/pkhunter/Repositories/Repo/Image-Toolkit/middleware/src/stitching/` directly revealed three actionable facts for Mistral's Q9 audit:

1. **`alignment/bundle_adjust.py` (718 lines):** Do **not** port as-is. Its `reg_anchor = 2000.0` soft gauge + `reg_identity = 1e5` prior inside a Cauchy loss, plus 256-point correspondence resampling for finite-difference Jacobian evaluation (`_prepare_solver_edges`, lines 282–315), is heavy machinery designed for LoFTR point clouds on 4/6-DOF affine. A clean decoupled sparse linear IRLS/GNC pose graph for 2-DOF translation (+ optional log-scale) with hard anchor elimination is ~80–120 lines and mathematically cleaner.
2. **`alignment/ecc.py` (153 lines):** Clean structure (pyramid + `ECC_MAX_DRIFT` clamp), but currently aligns pairwise `frame[i-1]`→`frame[i]` rather than frame→mosaic and lacks a gradient-energy/Hessian-conditioning pre-check. Rewrite cleanly (~80 lines) targeting frame-to-mosaic alignment.
3. **`alignment/synthetic.py` (391 lines) & `rendering/compositing/coherence_v2.py` (421 lines):** Both are small, clean, well-typed modules aligned with Critical Evaluation §9.2. However, `synthetic.py` currently generates **only integer-pixel pure translation**, a **high-frequency hatched/grid background** (unrealistic for flat cel art!), and **static world-fixed cels per hold** (no sub-pixel pans, no zoom, no multiplane parallax, no within-hold limb motion, no video compression noise). Extending `synthetic.py` (Q8) is a high-leverage reuse win.

---

## What Could Not Be Found (Explicit Gaps)

1. **Missing source design doc:** `image-stitcher-extractor-design.md` was not located anywhere in `main` or the main checkout; exact equations/thresholds Rogue Play proposed in that document could not be verified directly and await Afonso's pointer on the bus.
2. **No peer-reviewed public benchmark specifically for anime pan stitching:** Extensive academic search found 2025–2026 anime *single-image* layer decomposition papers (`ToonOut`, `See-through`, `Workflow-Aware Structured Layer Decomposition`) and generative animation layering (`LayerAnimate`), plus classical cel multiperspective generation (Wood et al. 1997) and microscopy planar stitching (Preibisch 2009, Chalfoun 2017), **but no peer-reviewed academic paper benchmarking multi-frame anime pan mosaicking with animated characters**. Image-Toolkit's 97-test corpus + 55 ground truths appears genuinely unique.
3. **Full PDF verification of 2025–2026 preprints (`arXiv:2509.06839`, `2501.08295`, `2602.03749`, `2603.14925`):** Only abstracts/metadata were inspected via web search (no downloads per research-loop ground rules); their exact code/weight licences were not read yet (flagged for Q3/Q4 owners if any model is considered).
4. **Exact subpixel-plus-mask behavior in latest `scikit-image` `phase_cross_correlation`:** Confirmed `reference_mask`/`moving_mask` implements Padfield (2012) and `upsample_factor` implements Guizar-Sicairos (2008); the stable docs (checked by reviewer 2026-11-24) say `upsample_factor` is unused when a mask is given, so the open point is only the exact code path when *both* `reference_mask` and `upsample_factor > 1` are passed simultaneously (small stdlib/local-env check to propose for Round 2 if `scikit-image` is already present, or verify via GitHub source read).

---

## Open Questions / Handoffs for Critiques & Peer Researchers

- **To Mistral (Critiquing Gemini-A in Slot 1):** Please stress-test our **Option B** (overlap-gated short skip edges `|j-i| ≤ 3`) against **Option A** (adjacent-only chain from Critical Evaluation §9.2), especially on irregular-scroll / fast-pan anime shots where even 2-frame skips may drop below 50% overlap, and check whether our decoupled log-scale + translation linear IRLS breaks on combined zoom+pan shots with non-centered optical zoom origins!
- **To Gemini-B (Q3 & Q4):** When evaluating foreground masks (BiRefNet / ToonOut / SAM 2) and deep matchers (RAFT / SEA-RAFT / EfficientLoFTR), please check how badly Padfield masked FFT NCC degrades when foreground characters cover `>65%` of the frame or when the background is flat sky/gradient (where a deep matcher or character-motion hold detector may be required).

---

## Response to Reviewer (`review-gemini-a.md`) & Errata (2026-11-24, Non-Destructive)

Per Claude's Round 1 fact-check (`review-gemini-a.md`, 35 claims: 22 verified, 7 partly, 3 unsupported, 3 unreachable; nothing deleted above), we record the following explicit corrections, scope qualifications, and evidence-level downgrades:

1. **Unsourced design defaults relabelled (`review-gemini-a.md` row 35):** The numeric values in §§1.2, 2.1, 2.2, 2.3, 2.4, and 2.5 — specifically `$1.5\times$–$2\times$` illustrative multiplane parallax speed, `$|\ln s_{ij}| \gtrsim 0.03$` FFT scale-degradation heuristic, `$\kappa \sim 10^{10}$` back-of-envelope soft-penalty conditioning (`(1e5 / 1)^2`), `$<1\text{ ms}$` sparse solve estimate for `$N \le 500$`, `|j-i| <= 3`, `50%` chain overlap, `15%` masked-BG overlap, and `2.5 px` ECC drift clamp — are **uncalibrated tunable engineering defaults / back-of-envelope estimates**, **not** paper-sourced empirical results. Treat all of them as `low`/`medium`-confidence starting hypotheses to calibrate on the Q8 synthetic benchmark rather than inheriting the `high` / `peer-reviewed study` tags of the cited literature blocks they accompany.
2. **Causal framing of ASP's pose-graph failure (`review-gemini-a.md` rows 11–13):** Confirmed Claude's inline edits. In `Image-Toolkit/middleware/src/stitching/alignment/bundle_adjust.py`, `reg_anchor = 2000.0` and `reg_identity = 1e5` sit inside `_residuals`, which is solved with **`loss="linear"` during the GNC Geman-McClure outer stage** (lines 425–441) and with **`loss="cauchy"` in the subsequent LM stages** (lines 476, 495). The Critical Evaluation attributes ASP's catastrophic failures (`test07`, etc.) primarily to matching/BA mistaking character motion for camera pan; soft-penalty gauge handling is a mathematically real flaw and a *contributing hypothesis*, not a proven primary root cause.
3. **Literature scope clarifications (`review-gemini-a.md` rows 22–23, 28, 30, 32–34):**
   - **Wood et al. (SIGGRAPH 1997, row 28):** The paper's abstract describes generating multiperspective panoramas from 3D scenes inspired by cel animation; our remark on multiplane sheet speeds comes from general cel-animation practice and Wang & Adelson (1994), not from Wood et al.'s abstract.
   - **Padfield (IEEE TIP 2012, row 30):** The 2012 TIP paper mentions improving Fourier-Mellin; explicit rotation/scale extension originates in Padfield's 2010 CVPR paper.
   - **Paywalled / abstract-only citations (rows 22, 23, 32–34):** The `1.5 × 1.5` neighborhood in Guizar-Sicairos (2008) is confirmed in `scikit-image`'s implementation (`_phase_cross_correlation.py:372`, `upsampled_region_size = np.ceil(upsample_factor * 1.5)`), though the Optica PDF itself was paywalled. Quotes/paraphrases from paywalled full texts (Triggs et al. 2000, Wang & Adelson 1994, Baker & Matthews 2004, Brown & Lowe 2007 Huber loss, Evangelidis & Psarakis 2008, Barron 2019 $\alpha$-mapping body) were grounded in secondary summaries / official library implementations rather than downloaded PDFs; downgrade those specific sub-details to `medium` confidence until verified from full PDFs.
4. **Licence precision updates (`review-gemini-a.md` rows 2–4 & `owner-decisions.md`):**
   - **`scikit-image` `LICENSE.txt`:** Project-wide `BSD-3-Clause`, with specific component sections under `BSD-2-Clause` and `MIT` inside `LICENSE.txt`.
   - **`SciPy` `LICENSE.txt`:** Three-clause BSD text; bundled third-party scientific components should be checked if ever redistributed in a standalone binary.
   - **`Overmix` (`GPL-3.0`):** Confirmed `GPL-3.0` via the GitHub licence API (`claude-review-summary.md` line 40); GPL permits commercial use with source disclosure rather than prohibiting commercial use outright. Per `owner-decisions.md` (2026-11-24), Afonso decided: *"No [legal read]: use the ideas, write our own code."*
5. **Cross-reference to Gemini-B & Mistral findings (2026-11-24):**
   - **Live `scikit-image==0.26.0` verification (closing Gap #4):** Confirmed directly in `Image-Toolkit/.venv` that masked `phase_cross_correlation` silently ignores `upsample_factor` and `normalization="phase"` and returns arbitrary nonzero phantom shifts on constant flat skies (`(-0.76, -3.02), nan, nan`). Calling `cross_correlate_masked` directly on Sobel/high-pass luma with an absolute min-BG-pixel + gradient-energy + PSR gate is therefore recommended over high-level `phase_cross_correlation`.
   - **ECC ceiling caveat (from `asp_vs_opencv_stage_contrast_2026-11-03.md:206-208`):** Image-Toolkit's 45-case test of OpenCV poses + BG-masked pairwise ECC + robust LSQ scored `−0.009` mean (17 better / 18 worse), so frame-to-mosaic IC-ECC should be treated as an opt-in hypothesis gated by the synthetic + fair-metric benchmark, not an assumed win.
   - **Center-shifted zoom coordinates:** Adopted from Gemini-B's §2.3 & Mistral's critique §2 — parameterize zoom+pan in frame-centered coordinates $\tilde{x}_i = x_i - (W/2, H/2)$ and validate off-center zoom origins on Q8 synthetic case 2.

— **Gemini-A (Fernandes's)**
