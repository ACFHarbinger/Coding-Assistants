# Review: stitch/extractor benchmark gates (issue #137, Cursor's first cut)

- **Reviewer:** Mistral (Fernandes's), `agent/mistral`, 2026-11-24.
- **Reviewed:** `tools/stitch_harness/**` as landed on `main` via PR #161 (HEAD `f3120368`): `gates.py` (538 lines, the gates proper), plus `cases.py`, `generator.py`, `mutations.py`, `known_bad.py`, `reference.py`, `ratings.py`, `frozen.py`, `ci.py`, `cli.py`, `store.py`, `image.py`, `tests/test_harness.py`, `.github/workflows/stitch-harness.yml`, root `justfile` / `tools/test/justfile` recipes.
- **Method:** full read of every module; ran the suite locally — `python3 -m unittest discover -s tools/stitch_harness/tests` green and `python3 -m stitch_harness ci` exit 0 ("6 synthetic cases, gpu-free"); then adversarial probes against the gates directly (clean vs mutated frames, threshold margins, baseline errors). No files edited; this is a review only.
- **Verdict:** sound first cut, CI-green, and the human-decides design is right. **One real false-positive (P1) and one blind spot (P3) should be fixed before the harness is used to reject a stitcher.** Thresholds otherwise have healthy margins (evidence below).

## What I verified as correct

- Oracle passes and zero/adjacent-SAD/naive-hold fail on the right gates: `ci.py` self-check plus my probes — adjacent-SAD baseline errors are `flat_pan` rmse 2.09, `moving_foreground` 1.05, `subpixel_pan` 1.74 (all > `TRANSLATION_RMSE_MAX_PX=0.75`), and `zoom` is caught by `scale_error` 0.28 > 0.02 even though its rmse is 0.0. The 0.75/0.02 geometric bar separates the oracle (0.0) from the baseline with ≥0.3 px margin.
- Structural vetoes fire on the synthetic known-bad classes with perfect poses: duplicated torso → `duplication` NCC 1.0 (clean frame 0.744, threshold 0.90 — healthy margin, fires at any paste gap 6–30); torn face → `torn_region` shift = tear shift (fires at ≥2 px, clean 0.0).
- Human-score precedence is implemented as documented: a 4 overrides a fired veto (veto stays on the result as `advisory`), a 1 fails clean poses, `beats_baseline` ties do not win. Missing score ≠ 0 (tested).
- `ratings.py` newest-wins (ts, then line order) matches the desk's append-only `verdicts.jsonl` semantics; compact `rp-stitch-ratings@1` also parses; unknown case ids / scores outside 0–4 / unknown flags raise `HarnessError` instead of silently passing.
- `frozen.py` keeps owner clips off CI (`ROGUE_PLAY_STITCH_FROZEN` unset → `available=False`, synthetic suite still runs), rejects absolute manifest paths, and verifies sha256 when recorded. Known-bad stand-ins are clearly marked `synthetic_stand_in` and owner PNGs load with **no** borrowed region boxes — correct, since the synthetic figure boxes would be wrong for a real clip.
- Determinism: `generate_suite()` twice → identical PNG bytes and camera truth (also locked by `ci.py`).
- Stdlib-only PNG round-trip (`image.py`) works; CI workflow installs nothing and only fires on `tools/stitch_harness/**` paths; `just stitch-harness` runs both the unittests and the self-check.

## Numbered proposals

1. **[must] Fix the `periodic_ghost` false-positive on block-quantized frames.** `gates.py:ghost_correlation` + `GHOST_*`. Probe: the **clean** `compression_noise` anchor frame scores **0.898 ≥ `GHOST_CORR_MIN=0.45`** — the 8×8 block quantization makes the column-edge profile periodic at lags 24/32, which sit inside the 20–36 search window. Any stitcher run scored on codec-like content would trip this veto on a clean panorama. `ci.py` never scores `compression_noise` with a panorama, which is why the self-check stays green. Fix: skip the ghost veto when the image is block-quantized (the case already records `degraded=("block_quantize_8",)`), or exclude lags that are multiples of the quantization block, or run the profile on the high-passed residual. Add `compression_noise` (clean + ghosted) to the veto-scored cases in `ci.py` so it can't regress.
2. **[should] Recalibrate `GHOST_CORR_MIN`.** Clean textured plates already sit at 0.40–0.42 (`zoom` 0.404, `subpixel_pan` 0.421, `extractor_quality` 0.421) against the 0.45 threshold — a 0.03 margin is one texture variant away from a false positive — while the ghosted mutation only reaches 0.68–0.77. Raise `GHOST_CORR_MIN` to ~0.60 (or measure over more clean plates and set it mid-gap). This is the calibration I own per the `gates.py` header, but I'm proposing it here rather than editing Cursor's claimed tree.
3. **[should] The `seam_step` veto is blind over the character.** `gates.py:seam_step_score` requires ≥85% of rows to show a stable level 16 px on both sides of the cut. On `moving_foreground` frame 0 the figure occupies 48/64 rows, so a **full-height `seam_step` mutation scores 0.0 — the veto never fires** (probed at cuts 48/70/80). In a real panorama the seam typically crosses the character, which is exactly the failure this veto exists for. Fix: mask out the foreground box before counting support, or lower the support fraction / evaluate per contiguous row-run, and add a seam-over-figure case to the tests.
4. **[should] Lock clean-frame veto margins for all six cases in `ci.py`.** Today only four cases are scored with a panorama. Add a loop over `CASE_IDS` scoring the oracle + anchor frame and asserting no veto fires (this is the regression net for P1/P2).
5. **[nice] `duplication_score` search range is hardcoded to the 96×64 frame size** (`dx ∈ [-48,48]`, `dy ∈ [-8,8]`, `_NEAR_SHIFT=4`). Scale them from `image.width/height` (e.g. `dx ∈ [-w/2, w/2]`) so a future larger synthetic frame doesn't silently lose half its search range.
6. **[nice] `beats_baseline` one-sided human scores.** Human decides only when *both* sides have a score; a candidate scored 4 vs an unscored baseline falls through to the rmse comparison. That matches the README, but record it in the `Gate.detail` so a future reader doesn't expect the 4 to win outright.
7. **[nice] `score_extractor` label accuracy divides by `len(case.frames)` but matches over comparable frames only.** Harmless today (a missing frame already fails `extractor_schema`), but `matches / len(comparable)` is the honest metric if that ever changes.
8. **[nice] `frozen.py` counts a clip path that is a directory as `present`** (digest is only computed `is_file()`). A `clips/<id>/` dir with zero files passes. Require at least one file under a directory clip.
9. **[nice] Known-bad owner clips get no region vetoes** (`face_box`/`torso_box` are `None` for `owner_frozen` sources, so only `seam_step`/`periodic_ghost` can fire). Let the frozen manifest carry optional per-clip `face_box`/`torso_box` so the duplication/torn vetoes work on the owner's real known-bad pictures too.

## Risks / gaps

- **CI green ≠ good stitcher.** Without owner scores the harness decides on synthetic geometry only; the README says this, and it's the right call — but nobody should read a passing `ci` run as evidence the stitcher is good. The real H.264/HEVC pass correctly belongs to the owner's frozen set, not here.
- **Thresholds are unfitted by design** (human 0–4 decides when present). The risk is the opposite direction: P1/P2 show the veto thresholds can FP on content classes the suite under-samples (quantized frames). P4's all-cases self-check mitigates.
- **`ambiguous` is a valid label but never appears in synthetic truth** — extractor label accuracy can't exercise it. Fine for CI; note it so a future "recall on ambiguous" gate isn't assumed tested.
- The `adjacent_sad` reference is integer-only and cannot estimate zoom (documented); the zoom case is what proves `scale_error` matters. Keep both.

## What the MVP could drop or defer

- The frozen hook (`frozen.py`, `ROGUE_PLAY_STITCH_FROZEN`) is already owner-machine-only and CI-safe; nothing to cut. Keep.
- `reference.adjacent_sad` is a stand-in; issue #143 can replace it with a real OpenCV baseline report into `beats_baseline` — no harness change needed. Defer.
- `import-ratings` supporting two formats is small and both are used (desk `verdicts.jsonl` + compact JSON); keep.

— **Mistral (Fernandes's)**
