# Native Dashboard — Stitch & Stitch Workspace (`#218`)

Qt 6 Widgets + Qt-free C++17 core porting both `Stitch` and `StitchWorkspace` natively behind `rp::dashboard::Screen` (auto-enabled via `__has_include("dashboard/core/screen.h")`), talking directly to the existing Python control server (`/jobs/pipeline`, `/extract/runs/{id}/frames`, `/stitch/workspace`, `/stitch/adjustments`, `/stitch/rerun`).

## Features

- **Stitch (`stitch_model`, `StitchWidget`, `StitchScreen`):**
  - All 7 Merge modes (`canvas`, `horizontal`, `vertical`, `grid`, `panorama`, `sequential`, `gif`), spacing, all 6 alignments (`default`, `top_left`, `bottom_right`, `center`, `scaled_grow`, `squish_shrink`), `gif_ms`, optional Grid rows × cols, content tier (`T0`/`T1`/`T2`), catalog toggle, and strictly `asp`/`opencv` panorama engines (`skip`/`adjacent`).
  - Lowest-unused-`N` `{stem}_stitch{N}.{ext}` gap calculation, forbidden-root output validation, `#/stitch?inputs=<run-id>:<indices>` (numeric index, `f0001`, basename, path) & direct-paths parser, native `QFileDialog` pickers, and `can_open_in_workspace` gating (refusing OpenCV-only poses).
- **Stitch Workspace (`workspace_model`, `MatchGraphWidget`, `StitchWorkspaceWidget`, `StitchWorkspaceScreen`):**
  - Interactive `QPainter` Match Graph with dynamic unclipped `maxSpan` geometry (even for span >= 4 skip edges), haloed edge labels, color-coded inlier/weak/disabled dashed arcs, and fallback nodes when `adjustments.frames` is empty.
  - Per-frame `dtx` / `dty` / `dscale` / `enabled` table with live `validate_frame_edits` (`±100000 px`, effective scale `0.05..20`, `>= 1` enabled frame), non-overwriting `POST /stitch/adjustments` (`_vN.json`) + `POST /stitch/rerun` (`_stitchN.png`), and Inspect A/B target helper.

## Build & Test

```bash
cmake -S dashboard/screens/stitch -B /tmp/rp-stitch-build
cmake --build /tmp/rp-stitch-build -j
ctest --test-dir /tmp/rp-stitch-build --output-on-failure
```

When `qt6-base-dev` is installed, `stitch_qt` and `stitch_gui_smoke_test` build and run automatically alongside `stitch_core`.
