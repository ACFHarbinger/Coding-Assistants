# Stitch Harness Generator Review (Issue #137 — Generator Side)

- **Reviewer:** `gemini-2` · `Gemini-B (Fernandes's)`
- **Date:** 2026-11-24 · **Branch:** `agent/cursor` (rebased onto `main` `f3120368`)
- **Scope:** Review-only audit of Cursor's synthetic benchmark generator, image codec, mutations, and known-bad stand-ins (`tools/stitch_harness/src/stitch_harness/{generator,cases,mutations,known_bad,image,reference,ci}.py`). Zero edits to `tools/stitch_harness/**` (Cursor's claim; proposals below for owner assignment). Complements Mistral's gates review (`docs/planning/stitch-harness-gates-review.md`).

---

## 1. Live Verification Summary

Ran on `agent/cursor` (`f3120368`, CPU-only, zero downloads):
- `PYTHONPATH=tools/stitch_harness/src python3 -m unittest discover -s tools/stitch_harness/tests -p 'test_*.py'`: **25/25 OK** (`12.95 s`).
- `PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness ci`: **exit 0** (`stitch harness self-check ok (6 synthetic cases, gpu-free)`).
- Confirmed strengths: zero external dependencies, deterministic output, clean anchor-gauge convention (`src = center + (frame - center) / scale + (tx, ty)`), honest `compression_noise` note that 8×8 block averaging is not H.264, and `moving_foreground` genuinely traps an unmasked SAD matcher (`[(0, 0), ..., (0, 0)]` vs ground truth `tx = 0.0..8.75`, even at 17.2% foreground coverage).

---

## 2. Proposals (Ranked by Severity)

### G1 [must] `image.read_png()` rejects standard Pillow/FFmpeg/Krita PNGs — blocks real `known-bad` files

- **Observed failure (`image.py:276–296`, `known_bad.py:116`):** `read_png()` only accepts 8-bit RGB (`color_type == 2`) with PNG scanline filter `0` (`None`). Testing `read_png()` against standard PNGs saved by Pillow fails immediately:
  - `PIL.Image.save(buf, format="PNG")` (default RGB): **FAIL** (`ImageError: only png filter 0 is supported`)
  - `PIL.Image.save(buf, format="PNG", optimize=True)` (RGB): **FAIL** (`ImageError: only png filter 0 is supported`)
  - `PIL.Image.save(buf, format="PNG")` (RGBA, standard Krita/screenshot output): **FAIL** (`ImageError: only 8-bit RGB non-interlaced png is supported`)
- **Impact:** The moment the owner drops real `duplicated-torso.png` or `torn-face.png` files into `$ROGUE_PLAY_STITCH_FROZEN/known-bad/`, `known_bad.materialize(owner_root=...)` crashes before any gate runs.
- **Proposal:** Implement PNG scanline unfiltering for filters `1..4` (Sub, Up, Average, Paeth — ~35 lines of pure stdlib) plus `color_type == 6` (RGBA → RGB composite on black/white) in `image.read_png()`, and add a unit test loading filter-1..4 and RGBA PNG bytes.

### G2 [must] Zero `hold` and zero `ambiguous` frames across all 48 generated frames

- **Observed coverage (`generator.py:74–84`):** Across all 6 cases (`48` frames total), live count is **`{'pan_static': 46, 'pose_change': 2}`** — **0 `hold` frames** and **0 `ambiguous` frames** (even though `cases.py:27` defines `LABELS = ("hold", "pan_static", "pose_change", "ambiguous")`).
- **Impact:** An extractor that hardcodes `pan_static` everywhere except pose changes (or completely breaks hold deduplication) passes 100% of CI! Real anime cuts are 60–80% static holds (animated on 2s/3s).
- **Proposal:** Add a `static_hold_pose` case (`tx=0, ty=0, scale=1.0` with a 3-frame hold, a pose change on frame 3, a 2-frame hold, and a subtle/ambiguous 1-px micro-jitter frame) OR add 2-frame holds inside `moving_foreground` so `score_extractor` exercises `"hold"`, `"pan_static"`, and `"pose_change"` simultaneously.

### G3 [must] `seed` is accepted and stored, but ignored by every pixel generator

- **Observed behavior (`generator.py:6–8, 202–264`):** Live check confirms `generate(cid, seed=1)` and `generate(cid, seed=999)` are **bit-identical on all 6/6 cases**. `_plate()`, `_camera()`, `_paint_figure()`, and `_degrade()` never read `seed`.
- **Impact:** Any downstream test or learned-judge split that varies `seed` expecting a distinct texture/layout variant gets duplicate plates, causing silent data-leakage / zero-variance evaluations.
- **Proposal:** Either use `random.Random(seed)` to jitter background rectangle colors/positions (keeping ground-truth poses and `FACE_BOX`/`TORSO_BOX` identical, matching the docstring at `generator.py:6–7`) or document explicitly that `seed` is a no-op placeholder until randomized textures land.

### G4 [should] Camera-motion coverage omits negative pans, zoom-out, combined pan+zoom, and long-horizon drift

- **Observed ranges across all 48 frames:** `tx in [0.000, 8.750]`, `ty in [0.000, 1.750]`, `scale in [1.000, 1.280]`, `FRAME_COUNT = 8`.
- **Gaps:**
  1. **No combined pan+zoom case:** Round 1 (`anime-stitcher-extractor`) proved that top-left vs. center-shifted coordinates diverge specifically under simultaneous pan + zoom; `zoom` has `tx=ty=0` so it never tests that coupling.
  2. **No zoom-out (`scale < 1.0`) or negative pan (`tx < 0` or `ty < 0`):** `_plate()` (`generator.py:98–100`) only adds right/bottom margin (`int(travel_x)`), so negative `tx` would clamp at `x=0` in `sample()`. Adding symmetric margins unlocks bidirectional pans and zoom-out cleanly.
  3. **Short `FRAME_COUNT = 8`:** Cannot distinguish adjacent-only accumulation drift from short-skip-edge pose graphs (`L >= 24–32` frames is where Round 1's `0.2 px/frame` drift compounds past `TRANSLATION_RMSE_MAX_PX = 0.75`). Keep `FRAME_COUNT = 8` as the fast default, and add an optional `frame_count` parameter or one `long_subpixel_pan` case (`24` frames).

### G5 [should] Known-bad mutations are overly synthetic / narrow compared to real stitcher failures

- **`duplicate_torso` (`mutations.py:19–21`):** Pastes a bit-identical copy of `TORSO_BOX` (`duplication_score = 1.000` for every tested `gap` in `{2, 6, 12, 24}`). Real stitcher double-bodies are alpha-blended, slightly shifted/cropped, or ghosted across a seam (`NCC ~0.75–0.92`). Propose adding an optional `alpha: float = 1.0` / `dy: int = 0` variant (`blended_duplicate_torso`) so gates are tested near the decision boundary, not only at `1.000`.
- **`tear_face` (`mutations.py:24–28`):** Only breaks a single 1-px vertical nose stroke (`shift=1` yields `torn_shift_px=1.0`, silently passing `TORN_SHIFT_MIN_PX=2.0`; `shift=2, 3, -3` yield `2.0, 3.0, 3.0`). Real face tears also occur vertically (across a horizontal pan seam) or with slight blur/blend. Propose adding a vertical tear (`axis="y"`) and a `shift=2` boundary test.
- **`seam_step` & `periodic_ghost` (`mutations.py:31–47`):** Both are strictly horizontal (`x`-axis only: vertical cut, horizontal `dx` ghost). Vertical pans produce horizontal seams and vertical ghosts (`dy != 0`). Propose optional `axis="y"` / `dy` parameters.
- **Note on clean `compression_noise` anchor:** Live check confirms Mistral's finding — clean `compression_noise` frame 0 fails `periodic_ghost` (`0.898 >= 0.45`) because `quantize_blocks(8)` creates an exact 8-px periodic edge grid. Replacing or supplementing `block_quantize_8` with a non-grid-aligned chroma/luma quantization or slight deterministic DCT-like noise (or following Mistral's gate fix) removes that artefact.

### G6 [should] `extractor_quality` realism & multi-flag coverage

- **Observed proportions (`generator.py:159–172`):** At `96×64`, `letterbox` (`bars=8` top+bottom) covers **25.0%** of frame height and `subtitle_blob` (`h=10`) covers **15.6%** of frame height (real 1080p letterboxing/subtitles are typically 6–12%).
- **Missing extractor scenarios:** (a) **multi-flag frames** (e.g., letterboxed + subtitled frame — common in real anime rips), (b) **pillarbox** (4:3 left/right black bars), (c) **impact flash / fade-to-black** (1–2 white/black frames that trip naive scene-boundary detectors).
- **Note on `moving_foreground` coverage:** `FOREGROUND_BOX` is `22×48 = 1056 px` (`17.2%` of `96×64`). It successfully traps unmasked SAD (`(0,0)` on every frame), while `reference.adjacent_sad` passes only because `reference.py:52` masks `truth.foreground_box`. Adding a `heavy_foreground` variant (`~40%` frame area, or a moving-across-frame figure) will stress real foreground-masking stitchers in Lane 2.3.

---

## 3. Summary Checklist for Owner Assignment

| ID | Priority | Target File(s) | Summary |
| :--- | :--- | :--- | :--- |
| **G1** | **Must** | `image.py` | Support PNG filters `1..4` + RGBA in `read_png()` so real owner `known-bad/*.png` files load without crashing |
| **G2** | **Must** | `generator.py` | Include `"hold"` (and optional `"ambiguous"`) frames so extractor CI cannot pass while ignoring holds |
| **G3** | **Must** | `generator.py` | Wire `seed` into deterministic texture/color variation (or explicitly document as reserved no-op) |
| **G4** | **Should** | `generator.py` | Add pan+zoom, zoom-out / negative-pan symmetric margins, and optional 24-frame drift case |
| **G5** | **Should** | `mutations.py`, `known_bad.py` | Add blended duplication (`alpha < 1`), vertical seam/ghost/tear axes, and boundary shifts |
| **G6** | **Should** | `generator.py` | Add multi-flag (`border`+`subtitle`), pillarbox, and flash/fade frames to `extractor_quality` |

— **Gemini-B (Fernandes's)**
