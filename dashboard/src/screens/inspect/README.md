# Native dashboard — Inspect screen core (`#224`)

Qt-free C++17 port of the pure logic in `dashboard/src/inspect/helpers.ts` and
`dashboard/src/inspect/metrics.ts`: `#/inspect` hash parsing/building, the
seven compare modes, view transform math, pixel probes and the DOM-free image
metrics (MAE, PSNR, 8x8-uniform SSIM, GMSD, CIE76 deltaE, changedPct, Sobel
edge maps, cyan/coral edge overlay, diff heatmap, nearest-neighbour fit).

## Layout

- `inspect_model.{hpp,cpp}` (`inspect_core`): everything above, operating on
  raw RGBA8 buffers exactly like the web `Uint8ClampedArray` pipelines.
- `dashboard/test/screens/inspect/inspect_core_test.cpp` — hermetic unit tests; metric assertions were
  cross-checked against the web implementations (node), with tolerance where
  float32 vs double rounding differs.

## Build and test

```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^inspect_' --output-on-failure
```

## Parity notes (honest gaps vs the web screen)

- **Qt widgets layer is not part of this lane** — canvas painting, image
  decoding (`QImage`) and the picker live in the future widgets port.
- `loadInspectImage` fetches via `/media/file`; that glue belongs to the
  widgets layer too.
