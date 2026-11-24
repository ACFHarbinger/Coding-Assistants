# Stitch and extractor benchmark harness

GPU-free synthetic harness for issue #137. It builds the cases a future stitcher and extractor are scored against. It does not implement either tool, and it does not change the Inspect screen.

Issue #137 assigns the **gates to Mistral** and the **generator to Gemini 2**. The thresholds and the pictures in this package are a first cut for CI. Both are open for their review before anyone treats a number here as a keeper bar.

The owner's eye stays the authority. When a 0–4 score is present it decides the case. Automated gates stay on the result as advisory flags. With no score, the provisional geometric gates and structural vetoes decide, so CI can run before anyone has rated the synthetic pairs.

## What CI runs

Six procedural cases, 96×64, 8 frames, seed 137:

| Case | Ground truth |
| --- | --- |
| `flat_pan` | Flat cel sky, one pole, one hill. Camera `tx` grows by 0.5 px per frame. |
| `zoom` | Isotropic zoom about the frame centre, scale `1.00` to `1.28`. |
| `moving_foreground` | Background pans 1.25 px per frame. A screen-fixed figure changes drawing at frames 3 and 6. |
| `subpixel_pan` | Textured plate. Camera step is `(1/3, 0.25)` px per frame. |
| `compression_noise` | 1 px per frame pan, then 8×8 block averaging. Poses are the pre-quantization camera. |
| `extractor_quality` | Same pan, with a blur, a letterbox and a subtitle blob on known frames. |

`flat_pan`, `zoom` and `moving_foreground` are the three kinds the final-roadmap amendment says to freeze before tuning. CI generates fresh copies of those geometries. The frozen copies of real clips are a separate hook, below.

Block averaging stands in for codec noise so CI does not need ffmpeg. A real H.264 or HEVC pass belongs on the owner's frozen set.

Sampling convention, also stored on every `gt.json`:

```
src = center + (frame - center) / scale + (tx, ty)
center = ((width - 1) / 2, (height - 1) / 2)
```

Frame 0 is the anchor and is identity `(tx=0, ty=0, scale=1)`. Increasing `tx` shifts painted content left. A foreground sprite is drawn after the camera sample, in frame coordinates, and does not follow `tx`.

## What stays on the owner's machine

Real frozen evaluation clips and the owner's ratings are not in this repository. Set `ROGUE_PLAY_STITCH_FROZEN` to a directory you keep locally:

```
$ROGUE_PLAY_STITCH_FROZEN/
  manifest.json
  clips/<id>/...
  known-bad/duplicated-torso.png
  known-bad/torn-face.png
  ratings/verdicts.jsonl
```

`manifest.json` uses schema `rp-frozen-eval@1`. An example is `examples/frozen-manifest.example.json`. Required clip kinds are `flat_background_pan`, `zoom` and `moving_foreground`. Record `frozen_on` when you freeze the set, and leave the files alone after that. Tuning comes after the freeze.

CI leaves the variable unset. `frozen-status` then reports the set unavailable, and the synthetic suite still runs.

```bash
PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness frozen-status
PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness frozen-status --root "$ROGUE_PLAY_STITCH_FROZEN"
```

## Known-bad placeholder

The old stitcher's duplicated torso and torn face are reproduced here as **synthetic stand-ins** (`source: synthetic_stand_in`). Nothing is copied from that stitcher's tree. Dropping a PNG into the frozen `known-bad/` directory makes `materialize()` load it. Region vetoes keep using boxes only for the synthetic figure; an owner clip needs its own boxes before those vetoes can run on it.

A known-bad picture fails its structural veto even when the reported camera poses match the ground truth. That is the failure a pose-only metric misses.

## Ratings

`import-ratings` reads a file. It does not open the desk.

1. Inspect's append-only verdict log (`verdicts.jsonl`), the shape `control/src/desk/media.py` writes: `path`, `verdict` (`keep` / `maybe` / `reject`), optional integer `score` from 0 to 4, `note`, `ts`. The newest row per case and side wins. A row with no score is kept and does not decide a gate.
2. Compact JSON, schema `rp-stitch-ratings@1`. See `examples/ratings.sample.json`.

The case id is the `case_id` field, or a path segment such as `stitch/flat_pan/candidate.png`. `side` is `candidate` or `baseline` (a path containing `baseline` selects that side).

Scores: 4 keepable, 3 acceptable, 2 uncertain, 1 poor, 0 incoherent. The human gate passes at 3 and 4. A tie does not beat the other side of a pair.

```bash
PYTHONPATH=tools/stitch_harness/src \
  python3 -m stitch_harness import-ratings --file examples/verdicts.sample.jsonl
```

## Gates

Provisional, for Mistral to calibrate. Defined in `src/stitch_harness/gates.py`.

Stitch report schema `rp-stitch-report@1`: one pose `{tx, ty, scale}` per frame, anchor gauge above.

- `translation_rmse` passes at or below 0.75 px.
- `scale_error` passes at or below 0.02.
- `duplication`, `torn_region`, `seam_step`, `periodic_ghost` are structural vetoes on an optional panorama. They need the anchor frame (or a mutated composite). A duplicated torso fails with perfect poses.

Calibrated 2026-11-24 (#162) on clean and mutated frames *and* stitcher panoramas: `seam_step` is a windowed per-row median level step (fires at >= 18, clean scores 0.0, cuts score 42+ on every case); `periodic_ghost` uses `GHOST_CORR_MIN = 0.55` and skips lags that are multiples of the quantization block on `block_quantize_<n>` cases, so a raw codec-quantized frame no longer false-fires. `ci` now scores every case's clean anchor through the vetoes as a self-check.

Extractor report schema `rp-extractor-report@1`: `parent_video_id`, and per frame `index`, `t_start`, `t_end`, `label` (`hold`, `pan_static`, `pose_change`, `ambiguous`), `hold_id`, `flags` (`blur`, `border`, `subtitle`).

- Labels must match on the synthetic set.
- Every `pose_change` frame must be kept.
- Every planted quality flag must be reported.

`beats_baseline` compares two `CaseScore`s. Owner scores decide when both sides have one. Otherwise a vetoed candidate does not beat a clean baseline, and lower camera error wins. `reference.adjacent_sad` is a pure-Python integer SAD chain used to exercise that comparison. It is a stand-in for an adjacent-frame baseline. It does not estimate zoom, and it is not OpenCV. Issue #143 can pass its own baseline report into `beats_baseline`.

## How to run

From the repository root. Python 3.11 or newer. No extra packages, no GPU, no model download.

```bash
just stitch-harness
```

The same two steps the CI job runs:

```bash
PYTHONPATH=tools/stitch_harness/src python3 -m unittest discover -s tools/stitch_harness/tests -v
PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness ci
```

Write the suite, then score a report:

```bash
PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness generate --out /tmp/synth
PYTHONPATH=tools/stitch_harness/src python3 -m stitch_harness score \
  --case flat_pan --report /tmp/stitch-report.json --panorama /tmp/panorama.png \
  --ratings /path/to/verdicts.jsonl
```

`score` exits 0 when the case passes and 1 when it fails. A stitch report uses schema `rp-stitch-report@1`. An extractor report uses schema `rp-extractor-report@1`.

## Layout

```
tools/stitch_harness/
  README.md
  pyproject.toml          # no third-party dependencies
  examples/               # sample rating files and a frozen-manifest example
  frozen/README.md        # the owner-machine hook, in words
  src/stitch_harness/
    generator.py          # synthetic cases
    mutations.py          # duplicated torso, torn face, seam, ghost, codec stand-in, blur, letterbox, subtitle
    gates.py              # provisional stitch and extractor gates
    ratings.py            # Inspect 0-4 import
    known_bad.py          # placeholder catalogue
    frozen.py             # ROGUE_PLAY_STITCH_FROZEN loader
    reference.py          # oracle, zero, adjacent SAD, naive hold extractor
    ci.py                 # self-check
    cli.py
  tests/test_harness.py
```

The GitHub Actions job is `.github/workflows/stitch-harness.yml`. It installs nothing and does not touch `game/` or `dashboard/`.

## Dependencies

The harness uses the Python standard library only (3.11+). No new package, so no extra licence to record. GPL and AGPL code is not imported or copied.
