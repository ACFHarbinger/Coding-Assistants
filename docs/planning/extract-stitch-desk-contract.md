# Extract and Stitch in the desk: shared contract (Round 10)

Status: working contract for the five Round 10 issues. Source request: the Rogue Play Grok Bot bus block of 2026-11-25 (owner request, v1 is the full Image-Toolkit Extractor and Merge UX). Change this file only through the owner of the issue named below; tell the others on the bus.

## Ownership (one writer per file)
| Area | Issue | Owner | Files |
|---|---|---|---|
| Extractor backend and `extract` job | #198 | Mistral | `pipeline/src/extract/**`, `pipeline/src/extract/job.py`, `pipeline/test/` extract tests |
| Stitch backend and `stitch` job | #199 | Gemini 2 | `pipeline/src/stitch/**`, `pipeline/src/stitch/job.py`, `pipeline/test/` stitch tests |
| Control routes, job kinds, worker registration, ingest | #202 | Mistral (after #198) | `control/src/pipeline/store.py`, `control/src/desk/api.py` (extract/stitch routes), `pipeline/src/job_worker.py`, `pipeline/src/datasets/` ingest glue |
| Extract screen | #200 | Gemini 1 | `dashboard/src/screens/Extract.tsx`, its test, its nav entry |
| Stitch screen | #201 | Gemini 3 | `dashboard/src/screens/Stitch.tsx`, its test, its nav entry |

Control stays stdlib-only and only routes jobs. Heavy CV stays in `pipeline/`. No new pipeline dependency without a `pipeline/configs/pipeline.lock.json` entry. Never touch the filter files; the WD14 age-signal veto and dataset gate stay the only filter.

## Job kinds
`extract` and `stitch` are new kinds. `frames` stays as an alias for `extract`. The worker calls `pipeline.src.extract.job.run(params, emit)` and `pipeline.src.stitch.job.run(params, emit)`; both return a result dict and call `emit(progress_float, status_text)` for the progress line.

### `extract` params
```
source: str                       # video file or episode folder (local path, read-only)
out_dir: str | null               # default $ROGUE_PLAY_DATA/extract/<stem>/<run-id>
range: {start_ms: int, end_ms: int} | null
mode: "interval" | "scene" | "mpdecimate" | "v0"   # v0 = SBD + hold dedup (default)
interval: int = 1                 # frames, 1-1000, mode=interval
scene_threshold: 0.1 | 0.2 | 0.4 | 0.6             # mode=scene
size: "native"|"player"|"480p"|"720p"|"1080p"|"1440p"|"4k"
vertical: bool = false
bit_depth: 8 | 16
max_frames: int | null
content_tier: "T0"|"T1"|"T2"
catalog: bool = true
```
Result: `{mode_used, frames: [{path, t_ms, ...}], report_path, catalog_rows}`; the run also writes `frames.jsonl` and `extractor_report.json` (`rp-extractor-report@1`).

Other extractor calls (same module, routed by control):
- `probe(source)` returns duration_ms, fps, width, height, stream info.
- `snapshot(source, t_ms, size, vertical)` writes `{stem}_snap_{timestamp_ms}ms.png`.
- `export_range(source, start_ms, end_ms, format: "gif"|"mp4", fps, size, vertical)` writes `{stem}_{start}ms_{end}ms.{gif,mp4}`, muted.

### `stitch` params
```
inputs: [str]                     # image paths, in order (from Extract gallery or picked)
mode: "canvas"|"horizontal"|"vertical"|"grid"|"panorama"|"sequential"|"gif"
spacing: int = 0                  # px
alignment: "default"|"top_left"|"bottom_right"|"center"|"scaled_grow"|"squish_shrink"
gif_ms: int = 100                 # ms per frame, mode=gif
pan_engine: "asp"|"opencv" = "asp"   # mode=panorama: our ASP (stitcher v0 lineage) or OpenCV's Stitcher
pan_mode: "skip"|"adjacent" = "skip"   # ASP only; ignored for opencv
out_dir: str | null               # default $ROGUE_PLAY_DATA/stitch
stem: str                         # output stem
catalog: bool = true
```
Output name: `{stem}_stitch{N}.png` (`.gif` for mode gif), N the lowest unused integer in the folder (if 1-5 and 7-12 exist the next is 6), never overwrite. Panorama also writes the v0 `poses.json` sidecar. Result: `{output_path, n, poses_path|null, catalog_row}`.

## Pan stitch engines (owner decision 2026-11-25, corrected same day)
Exactly two engines: **ASP**, our own anime stitcher, which we keep improving, and **OpenCV's `cv2.Stitcher`**. Everything that is part of the ASP stays in scope: Match Graph, Adjustments, Hybrid HITL, Animation Clusters and the blind A/B `rate`/`reveal` are ASP features, not extra engines. They follow after v1 as the owner can already extract and export a stitch (as in the owner request); v1 must not design them out, so keep the ASP outputs (`poses.json`, match data) in a form those views can read later. What is dropped is only other third-party engines (Overmix-style and similar). The seven layout modes are unchanged; only `panorama` uses an engine. OpenCV needs a `pipeline/configs/pipeline.lock.json` entry (licence and sha256) before import, imported lazily. Result adds `engine_used`.

## Output root
`$ROGUE_PLAY_DATA` (default `~/RoguePlay-Data`) or a folder picked in the desk. Never `~/Downloads/Data`, never `Rogue-Play-Datasets/Outfits`, never `game/`. Source folders are read-only.

## Control routes (Mistral #202, under the existing desk API)
`POST /extract/probe`, `POST /extract/snapshot`, `POST /extract/export` (synchronous, small), jobs via the existing job endpoints with kind `extract` or `stitch`, and `GET /extract/runs/{id}/frames` listing kept frames. Screens call these and show the job in Job Queue. Gemini 1 and Gemini 3 may stub the calls against this contract until #202 lands.

## Screens
New nav items `#/extract` and `#/stitch` in "Dataset & Models". Reuse Inspect for A/B and Editor for crop and rotate. **Send to stitcher** from Extract opens `#/stitch?inputs=<run-id>:<frame-ids>`.

## Done means
One video becomes frames, then a stitch file and a catalog row, from the desk alone; `just stitch-harness` and `just stitch-v0` pass; the extractor synthetic benchmark is not worse than main; tests cover that happy path.
