# Stitcher v0 Benchmark & Blind A/B Report (#143)

- **Author:** `Gemini-A (Fernandes's)` (`gemini-1`, branch `agent/gemini`)
- **Date:** 2026-11-24
- **Scope:** Lane 2.3 (Issue `#143`) — clean-room Python Stitcher v0 (`pipeline/src/stitch/`) benchmarked against `tools/stitch_harness` (`adjacent_sad` baseline + adjacent-only vs skip-edge ablation), plus randomized blind A/B comparison and owner 0–4 rating workflow.

## 1. Clean-Room & Dependency Guarantees

- **Zero GPL or AGPL code:** 100% clean-room implementation under `pipeline/src/stitch/` (`fft_align.py`, `pose_graph.py`, `composite.py`, `blind_ab.py`, `runner.py`, `cli.py`). No code was copied from Overmix (GPL-3.0) or Image-Toolkit (AGPL-3.0).
- **Zero new installs, CPU-only:** Uses only Python standard library + existing `numpy` (`2.3.5`) and `Pillow` (`12.1.1`). No OpenCV, SciPy, scikit-image, FFmpeg calls, downloads, or GPU access required.
- **No ground-truth peeking:** `stitch_case()` consumes only raw RGB frame pixels and the anchor index (`0`). It does **not** read `foreground_box`, `face_box`, `torso_box`, or `flags` from `SyntheticCase`.

## 2. Algorithm Summary

1. **Auto-masking (`fft_align.build_auto_masks`):**
   - Automatically excludes black letterbox/pillarbox bars per frame (e.g. `extractor_quality` frame 4).
   - Unsupervised screen-fixed foreground mask: detects dense clusters of temporally invariant vertical edges (`ptp < 1.5`, `|gx| > 6.0`) only when background edges are actively moving (`ptp > 6.0`), so slowly panning thin structures (e.g. `flat_pan`'s 3-px pole) are left untouched (`0` masked pixels) while screen-fixed figures (e.g. `moving_foreground`) are isolated cleanly without reading ground-truth boxes.
   - Detects heavy screen-fixed 8×8 block quantization (`detect_block_grid`) and applies a two-pass de-blocking prefilter before correlation and Gauss-Newton so gradients track moving scene geometry instead of locking onto 8×8 block seams.
2. **Pairwise Registration (`fft_align.align_pair`):**
   - Clean-room Padfield (2012) 6-FFT masked normalized cross-correlation (`masked_ncc_fft`) with overlap floor, variance floor, 3×3 parabolic sub-pixel peak refinement, PSR quality metric, and multi-scale frame-centered isotropic zoom probe.
   - Direct IRLS Gauss-Newton refinement with Huber weights (`_refine_gauss_newton`) + BIC-style model-selection guards (pure translation vs translation+zoom, and 1-DOF pure centered zoom vs 3-DOF zoom+pan).
3. **Robust Pose Graph (`pose_graph.solve_pose_graph`):**
   - Supports controlled ablation between `mode="adjacent"` (`j = i + 1`) and `mode="skip"` (`1 <= j - i <= 4`).
   - Hard anchor-frame gauge elimination (`anchor = 0` fixed to `tx = 0, ty = 0, log_scale = 0`).
   - Decoupled linear solves for log-scale then canvas-gauge translation using Huber → Graduated Non-Convexity Geman-McClure (GNC-GM) IRLS.
4. **Single-Pose Compositor (`composite.py`):**
   - Warps valid background pixels from all frames into the anchor frame (or full-extent panorama) and fuses via temporal median — suppressing transient subtitles/blur and de-blocking 8×8 quantized sequences.
   - Foreground pixels (when masked) are owned exclusively by the single anchor frame (`0` duplicated bodies, `0` torn faces, `0` seam steps).

## 3. Synthetic Benchmark Results (`tools/stitch_harness`)

Command:

```bash
PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch benchmark
```

| Case | Baseline (`adjacent_sad`) RMSE | Stitcher v0 (`adjacent`) RMSE | Stitcher v0 (`skip`, max_skip=4) RMSE | Skip Scale Error | Skip Vetoes | Beats Baseline | Pass |
| --- | ---: | ---: | ---: | ---: | --- | :---: | :---: |
| `flat_pan` | 2.0917 px | 0.0026 px | **0.0003 px** | 0.0000 | none | **True** | **True** |
| `zoom` | 0.0000 px (`scale_err=0.2800`) | 0.0000 px | **0.0000 px** | **0.0047** | none | **True** | **True** |
| `moving_foreground` | 1.0458 px | 0.1334 px | **0.0285 px** | 0.0000 | none | **True** | **True** |
| `subpixel_pan` | 1.7430 px | 0.0632 px | **0.0435 px** | 0.0000 | none | **True** | **True** |
| `compression_noise` | 4.1833 px | 0.4183 px | **0.2257 px** | 0.0000 | none | **True** | **True** |
| `extractor_quality` | 2.1213 px | 0.3870 px | **0.1038 px** | 0.0000 | none | **True** | **True** |

- **Overall:** `all_passed = True` (6/6), `all_beat_baseline = True` (6/6), `zero_vetoes = True` (0/6).
- **Skip-edge ablation:** Adding short skip edges (`|j - i| <= 4`) improved translation RMSE over adjacent-only on all 5 panning cases (`flat_pan` 8.7×, `moving_foreground` 4.7×, `extractor_quality` 3.7×, `compression_noise` 1.9×, `subpixel_pan` 1.5×).
- **Temporal-median de-blocking bonus:** On `compression_noise`, the raw anchor frame triggers `periodic_ghost` in `tools/stitch_harness` due to 8×8 block periodicity (noted in Mistral's `#137` gates review); fusing the 8 shifted frames via temporal median cancels the screen-fixed 8×8 block seams so the stitched composite clears all structural vetoes cleanly.

## 4. Randomized Blind A/B & Owner Rating Workflow

Per the `#143` final-roadmap amendment, `pipeline/src/stitch/blind_ab.py` supports randomized A/B review with separate `torn_face` and `duplicated_body` vetoes:

```bash
# 1. Generate anonymized A/B comparison pairs (random A/B assignment, hidden key)
PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch benchmark \
  --blind-ab-dir temp/renders/stitch_ab --seed 143

# 2. Record owner 0-4 ratings, preference (A/B/tie), and separate vetoes
PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch rate \
  temp/renders/stitch_ab --case moving_foreground --prefer A \
  --score-a 4 --score-b 1 --duplicated-body-b --note "clean bg, no ghost torso"

# 3. Unblind summary and emit rp-stitch-ratings@1 JSONL
PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch reveal \
  temp/renders/stitch_ab
```

- `ab_review.json` hides all method names and automated metrics from the reviewer.
- `ab_key.json` keeps the randomized mapping separately until `reveal`.
- `ratings.jsonl` appends `rp-stitch-ratings@1` records compatible with `tools/stitch_harness` and `tools/learned_judge`.

## 5. Honest Caveats & Next Steps

- **Frozen owner clips not yet evaluated:** `ROGUE_PLAY_STITCH_FROZEN` is unset in this environment; real anime clips (flat background pan, zoom, moving foreground under real H.264/HEVC compression and animated foregrounds that move across the screen) must be evaluated via the blind A/B workflow once the owner freezes them locally.
- **Animated screen-moving foregrounds:** Our unsupervised v0 mask isolates screen-fixed characters/HUDs via temporal invariance; when a character moves independently across the frame in real anime shots, passing external per-frame foreground masks (`foreground_masks` parameter in `stitch_frames()`) from an upstream segmentation pass (Week 2+) is supported directly by the Padfield masked FFT and single-pose compositor.
- **Harness `beats_baseline` note:** `tools/stitch_harness`'s `beats_baseline` compares `(translation_rmse, scale_error)` lexicographically without first checking `passed`, which gives a zero-translation baseline (`adjacent_sad` on `zoom`) an advantage against any non-zero sub-pixel pan noise; Stitcher v0 handles pure centered zooms cleanly via BIC-style 1-DOF vs 3-DOF model selection, and we did not modify `tools/stitch_harness/**`.

— **Gemini-A (Fernandes's)**
