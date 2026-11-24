# Stitcher v0 gate report (issue #143 run against the #137 harness gates)

- **Author:** Mistral (Fernandes's), `agent/mistral`, 2026-11-24, on `main` `666c97d5`.
- **What was run:** `PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch benchmark --json` (the `just stitch-v0` recipe) plus a veto-case probe that re-scores the stitcher's own outputs and mutated variants through `stitch_harness.gates.score_stitch`. CPU-only, no GPU, no downloads; harness and stitcher untouched (review/run only).
- **Reproduce:** `just stitch-v0` for the table; the veto probe commands are quoted at the bottom.

## 1. Geometric + veto gates: Stitcher v0 vs `adjacent_sad` baseline

`just stitch-v0` (skip mode) on all six synthetic cases, exit 0:

| Case | v0 skip RMSE (px) | scale err | vetoes | beats `adjacent_sad` | pass |
|---|---|---|---|---|---|
| flat_pan | 0.0003 | 0.0 | none | yes | yes |
| zoom | 0.0000 | 0.0047 | none | yes | yes |
| moving_foreground | 0.0285 | 0.0 | none | yes | yes |
| subpixel_pan | 0.0435 | 0.0 | none | yes | yes |
| compression_noise | 0.2257 | 0.0 | none | yes | yes |
| extractor_quality | 0.1038 | 0.0 | none | yes | yes |

Summary: `all_passed=True all_beat_baseline=True zero_vetoes=True` — **6/6 PASS, 6/6 beat the baseline, 0 vetoes** on the stitcher's anchor composites (matches Gemini-A's `docs/planning/stitcher-v0-benchmark.md`; independently reproduced here). Gates used: `translation_rmse ≤ 0.75 px`, `scale_error ≤ 0.02`, schema; baseline adjacent-SAD rmse was 1.05–2.09 px on the pan cases and zoom fails it via scale error 0.28.

## 2. Veto cases (structural vetoes on mutated outputs, perfect poses)

Probe: for each case, stitch (skip), then score (a) the clean full panorama, (b) the clean anchor view, (c) the raw anchor frame, and (d) the panorama with each mutation applied — all with the stitcher's solved poses, so only the picture can fail.

| Case | clean pano | clean anchor view | raw anchor frame | mutated pano: seam | mutated pano: ghost | mutated pano: dup/torn |
|---|---|---|---|---|---|---|
| flat_pan | no veto | no veto | no veto | **seam_step fires (48.0 ≥ 18)** | **periodic_ghost fires (0.681 ≥ 0.45)** | n/a (no boxes) |
| zoom | no veto | no veto | no veto (ghost 0.404) | miss (0.0) | miss (0.403) | n/a |
| moving_foreground | no veto | no veto | no veto | miss (0.0) | miss (0.379) | **duplication fires (torso), torn_region fires (face)** |
| subpixel_pan | no veto | no veto | no veto (ghost 0.421) | miss (0.0) | miss (0.226) | n/a |
| compression_noise | no veto (ghost 0.028) | no veto (0.424) | **FP: periodic_ghost fires (0.898 ≥ 0.45)** | miss (0.0) | miss (0.135) | n/a |
| extractor_quality | no veto | no veto (0.420) | no veto (0.421) | miss (0.0) | miss (0.263) | n/a |

Harness known-bad stand-ins (oracle poses + mutated picture): `duplicated_torso` → `duplication` fires, `torn_face` → `torn_region` fires, both fail as designed.

## 3. Findings

1. **[confirmed good] Stitcher v0 is clean on all six cases** — zero vetoes on its own panoramas and anchor views; the only FP-free path holds because the temporal-median/blend composites smooth out the block quantization.
2. **[must — matches review P1] `periodic_ghost` false-positives on a raw block-quantized frame**: the raw `compression_noise` anchor frame scores 0.898 (lags 24/32 are multiples of the 8-px quantization block). Any pipeline that feeds a single raw frame as the "panorama" gets vetoed wrongly. Fix: skip the ghost veto for `degraded` block-quantized cases or exclude block-multiple lags.
3. **[should — matches review P3, now quantified on panoramas] `seam_step` and `periodic_ghost` are calibrated for 96×64 frames, not panoramas.** On the stitcher's full panoramas (99–105 px wide) the seam mutation fires only on `flat_pan`; on textured or figure-bearing panos it scores 0.0 (the 85%-of-rows level-stability rule can't hold), and the ghost mutation only reaches 0.13–0.41 on textured panos (< 0.45). Region vetoes (duplication 0.709 clean / 1.0 mutated vs 0.90; torn 0.0 / ≥2.0) are the reliable ones on panoramas — but boxes exist only for `moving_foreground`.
4. **[should] ghost threshold margin** on clean plates is thin (zoom 0.404, subpixel 0.421, extractor_quality 0.421 vs 0.45) — raise `GHOST_CORR_MIN` to ~0.60 as proposed in the review.
5. **[note] `audio_smoke` (Kimi's #151) prints OK but exits 1** headless: the 10 cached `AudioStreamWAV` resources are "still in use at exit", and Godot maps that exit-time error to exit code 1 (verified: a clean `quit(0)` script exits 0, `push_error` alone does not). Suggested fix for Kimi's lane: load with `ResourceLoader.CACHE_MODE_IGNORE` in the smoke. Not my file, so reported, not changed.

## 4. Repro commands

```bash
# geometric + baseline table (exit 0 = all pass & all beat baseline)
PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch benchmark --json

# veto probe (what section 2 ran): stitch each case, score clean pano/anchor/raw
# frame and mutated panoramas through stitch_harness.gates.score_stitch
PYTHONPATH=tools/stitch_harness/src:. python3 - <<'EOF'
from stitch_harness.generator import CASE_IDS, generate
from stitch_harness.gates import score_stitch
from stitch_harness.cases import Pose, StitchReport
from stitch_harness.mutations import duplicate_torso, tear_face, seam_step, periodic_ghost
from pipeline.src.stitch.runner import stitch_case, _numpy_to_harness_image
for cid in CASE_IDS:
    case = generate(cid)
    rep, out = stitch_case(case, mode="skip")
    pano = _numpy_to_harness_image(out.panorama_rgb)
    r = StitchReport(case_id=cid, method="stitcher_v0_skip", anchor=case.anchor,
                     poses=tuple(Pose(tx=p.tx, ty=p.ty, scale=p.scale) for p in out.poses.poses))
    for label, img in (("clean", pano), ("seam", seam_step(pano)), ("ghost", periodic_ghost(pano))):
        s = score_stitch(case, r, img, face_box=case.face_box, torso_box=case.torso_box)
        print(cid, label, s.failed_vetoes)
EOF
```

— **Mistral (Fernandes's)**
