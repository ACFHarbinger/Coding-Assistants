# ASP Sidecar Schemas: `poses`, `match_graph`, and `adjustments` (#205)

**Status:** active backend contract for `pipeline/src/stitch/` (Round 11 Issue `#205`). Proposal/data note, not a repo rule.

Every ASP panorama run (`pan_engine="asp"`) writes three JSON sidecars alongside the output image so later ASP desk views (**Match Graph**, **Adjustments**, **Hybrid HITL**, **Animation Clusters**, and **blind A/B**) can inspect edges, override per-frame poses, and re-composite without re-running alignment.

## 1. Sidecar File Naming

- **Desk `stitch` job / `stitch merge` CLI** (shared output folder, e.g. `$ROGUE_PLAY_DATA/stitch`, never overwrites):
  - `{stem}_stitch{N}.png`
  - `{stem}_stitch{N}_poses.json` (`rp-stitch-poses@1`)
  - `{stem}_stitch{N}_match_graph.json` (`rp-stitch-match-graph@1`)
  - `{stem}_stitch{N}_adjustments.json` (`rp-stitch-adjustments@1`)
- **Single-directory `stitch run <frames_dir> --out <dir>` CLI:**
  - `panorama.png`, `poses.json`, `match_graph.json`, `adjustments.json`

## 2. `rp-stitch-match-graph@1` (`*_match_graph.json` / `match_graph.json`)

Captures the full pairwise alignment graph and the pose-graph IRLS solver's per-edge verdict:

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | `"rp-stitch-match-graph@1"` | Schema tag |
| `engine` / `method` / `pan_mode` | `str` | `"asp"`, `"stitcher_v0_skip"` or `"stitcher_v0_adjacent"`, `"skip"` or `"adjacent"` |
| `anchor` | `int` | Gauge-fixed anchor frame index |
| `output_path` / `poses_path` | `str \| null` | Linked panorama PNG and `poses.json` paths |
| `summary` | `object` | `{node_count, total_edges, adjacent_edges, skip_edges, valid_edges, inlier_edges, outlier_edges, mean_residual_px}` |
| `nodes[]` | `list[object]` | Per-frame `{index, path, is_anchor, tx, ty, scale}` |
| `edges[]` | `list[object]` | Per-pair `{src_index, dst_index, span, source ("adjacent"\|"skip"), ux, uy, rel_scale, ncc_peak, psr, overlap_pixels, huber_loss, used_zoom, valid, inlier, residual_px, weight_x, weight_y}` |

Notes for future UI consumers:
- `source == "adjacent"` when `span == 1`, `"skip"` when `span > 1` (`pan_mode="adjacent"` emits `skip_edges == 0`).
- `valid == false` means pairwise masked FFT NCC rejected the match before global solve (`inlier == false`, `residual_px == null`).
- `valid == true && inlier == false` marks an IRLS-downweighted outlier (`min(weight_x, weight_y) < 0.25`) with its exact `residual_px` for Match Graph highlighting and HITL review.

## 3. `rp-stitch-adjustments@1` (`*_adjustments.json` / `adjustments.json`)

Human-editable per-frame pose override file initialized with zero deltas (`dtx=0`, `dty=0`, `dscale=0`, `enabled=true`):

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | `"rp-stitch-adjustments@1"` | Schema tag |
| `engine` / `pan_mode` | `str` | `"asp"`, `"skip"` or `"adjacent"` |
| `anchor` | `int` | Preferred anchor frame index (if disabled, first enabled frame is promoted) |
| `stem` | `str` | Base output stem for non-overwriting re-runs (`{stem}_stitch{N}.png`) |
| `source_output_path` / `poses_path` / `match_graph_path` | `str \| null` | Provenance links to the source stitch |
| `re_run_hint` | `str` | Ready-to-run `apply-adjustments` CLI command |
| `frames[]` | `list[object]` | `{index, path, enabled, base_tx, base_ty, base_scale, dtx, dty, dscale, note}` |

Effective pose per enabled frame: `tx = base_tx + dtx`, `ty = base_ty + dty`, `scale = base_scale + dscale` (validated within `[0.05, 20.0]`; at least 1 frame must remain enabled).

## 4. Re-Run CLI (`apply-adjustments`)

```bash
python3 -m pipeline.src.stitch apply-adjustments <path/to/adjustments.json> \
    [--out-dir DIR] [--stem STEM] [--catalog]
```

- Validates the adjustments file and output-root guards (refuses `~/Downloads/Data`, `Rogue-Play-Datasets/Outfits`, and `game/`).
- Re-composites directly through `composite_full_panorama()` using the edited poses without re-running FFT alignment.
- Never overwrites the previous stitch: allocates the lowest unused `{stem}_stitch{N}.png`, writes `{stem}_stitch{N}_poses.json` (`adjusted: true`, recording `dtx`/`dty`/`dscale`) and `{stem}_stitch{N}_adjustments.json` (preserving `base_*` so iterative nudges stay relative to the original solve), and optionally writes a `media_type="stitch"` catalog row (`--catalog`).

## 5. End-to-End Real-Pan Check (2026-11-25, CPU-only)

Ran the full Extract → ASP Stitch → Edit Adjustments → Re-run CLI loop on CPU:

1. **Real-resolution anime pan (`game/art/concepts/cards/measured_cut-locked.jpg`, 864×1152 → 6-frame 480×480 vertical pan @ 48 px/frame, H.264 CRF 18 MP4 → `extract.job.run` → `stitch.job.run` `pan_engine="asp"`, `pan_mode="skip"`):**
   - **Real bug surfaced & fixed:** `pipeline/src/stitch/fft_align.py` previously capped default `max_shift_x`/`max_shift_y` at `12`/`10` px for `span=1` (tuned for 96×64 synthetic harness frames), causing real 480p pans (`48 px/frame`) to return `0/14` valid edges. Scaling the default search window proportionally with frame size (`min(w//3, max(12, 4*span+8, int(w*min(0.33, 0.15*span))))`) fixed real-resolution pans while keeping `just stitch-v0` 6/6 green (`all_passed`, `all_beat_baseline`, `zero_vetoes`).
   - **Measured result after fix:** `481×720` panorama (ground truth `480×720`), `12/14` valid edges (`5` adjacent + `9` skip; `12` inliers, `0` outliers), `mean_residual_px = 0.00017 px`, solved `ty = [0.0, 48.0, 96.0, 144.0, 192.0, 240.0]`, `tx = [0.0]*6`, `scale = [1.0]*6`.
   - **Adjustment re-run (`dty = +8.0` on frame 5, `enabled = false` on frame 2):** `apply-adjustments` exited `0`, wrote non-overwriting `measured_cut_pan_stitch2.png` at `481×728` (`+8 px` exact delta, `enabled_frames = 5/6`) plus updated `_poses.json` and `_adjustments.json`.
2. **Real in-repo video clip (`game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4`, 5 frames @ 480p via `extract.job.run` → `stitch.job.run` `pan_engine="asp"`, `pan_mode="skip"`):**
   - `855×481` panorama, `10/10` valid edges (`4` adjacent + `6` skip, `10` inliers, `0` outliers), `mean_residual_px = 0.0187 px`.
