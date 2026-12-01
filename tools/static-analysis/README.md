# Dashboard static analysis and sanitizers

Layers L0 (clang-tidy / clazy, ratcheted) and L6 (ASan + UBSan) of
[the verification-suite roadmap](../../../docs/planning/roadmaps/verification-suite-roadmap-2026-12.md),
for the native Qt 6 dashboard only.

| File | Purpose |
| --- | --- |
| `dashboard/.clang-tidy` | Curated low-noise clang-tidy check set; the excluded checks and why are listed in its header. |
| `run_static_analysis.py` | Runner: clang-tidy + clazy over `compile_commands.json`, compared with the baseline. Python stdlib only. |
| `baseline.txt` | Known findings. Only findings not in it fail. |
| `excluded_units.txt` | Units the analysers skip, each with a reason; printed on every run. |
| `lsan.supp` | LeakSanitizer suppressions for third-party leaks (used by the `asan` test preset). |

All build trees live under `dashboard/build/` (gitignored by `dashboard/.gitignore`).

## Static analysis (L0)

```bash
cd dashboard
cmake --preset static-analysis          # debug + CMAKE_EXPORT_COMPILE_COMMANDS=ON, tree build/static-analysis
cmake --build --preset static-analysis  # -j4; moc/uic output must exist before analysis
python3 tools/static-analysis/run_static_analysis.py          # -j4 by default
python3 tools/static-analysis/run_static_analysis.py --update-baseline   # after fixing findings
```

Options: `--tools clang-tidy` or `--tools clazy` to run one analyser,
`--filter screens/review` to analyse only matching units (never with
`--update-baseline`), `--clazy-checks level0,level1`, `--require-tools`
(exit 2 instead of skipping a missing analyser), `-j N`.

Exit codes: `0` no new findings (also when no analyser is found: it prints
`SKIP` and checks nothing), `1` new findings (each printed with
`file:line:col`), `2` setup error or a compiler error. Any `error:` /
`fatal error:` line from either analyser, or an analyser that exits non-zero
without one, counts as a compiler error.

### How findings are keyed

`tool | repo-relative path | check | sha1(whitespace-normalised source line)[:12]`.
Line numbers are not in the key, so code moving up or down does not create a
"new" finding; editing the flagged line does. The comparison is a multiset:
two identical findings on identical lines in one file count twice. A header
finding reported once per including unit is de-duplicated by
`(file, line, column, check)` first. Output and the baseline are sorted, so a
rerun on the same tree is byte-identical.

Only files under `dashboard/{app,core,screens,test,testutil}/` count. Units
under the build tree (moc, qrc, autogen) are skipped.

`clang-diagnostic-error` (the analyser could not parse a file) is never
baselined: the runner exits 2 and lists the units. Baselining parse errors
would hide every real finding in those files.

Units clang cannot parse are listed in `excluded_units.txt` with the reason
and skipped (the runner prints them every run). Today that is the three units
that include more than one of the byte-identical `json_lite.hpp` copies: GCC
merges identical files under `#pragma once`, clang does not, so clang sees
redefinitions. Their headers are still analysed through other units.

The baseline records the analyser versions (`# version ...`). A different
version prints a warning, since new or fixed counts may then come from the
tool rather than the code.

### Toolchain

The runner looks for each analyser in this order: `--clang-tidy` / `--clazy`,
`$CLANG_TIDY` / `$CLAZY_STANDALONE`, `PATH` (`clang-tidy`, `clang-tidy-21`
..., `clazy-standalone`), then `~/.local/opt/clang-tools-*/root/usr/...`.

The overseer PCs have neither on `PATH`. Without root, unpack the Ubuntu
packages the same way the Qt WebEngine dev files are unpacked (they reuse the
installed `libllvm21` / `libclang-cpp21` runtime):

```bash
mkdir -p ~/.local/opt/clang-tools-21/debs && cd ~/.local/opt/clang-tools-21/debs
apt-get download clang-tidy-21 libclang-common-21-dev clazy
for f in *.deb; do dpkg -x "$f" ../root; done
```

`libclang-common-21-dev` supplies clang's builtin headers (`stddef.h` and so
on); without it every unit fails with `'stddef.h' file not found`. For
clazy the runner sets `LD_LIBRARY_PATH` to the folder holding
`ClazyPlugin.so` and passes `-resource-dir` to the unpacked headers.

The runner writes a filtered copy of `compile_commands.json` to
`<build>/static-analysis-db/`, dropping moc/autogen units and GCC-only flags
that clang rejects (`GCC_ONLY_FLAGS` in the script). The build itself is not
changed.

## Sanitizers (L6)

`RP_SANITIZE` in `dashboard/CMakeLists.txt` is empty (off) by default. The
`asan` preset sets it to `address;undefined`:

```bash
cd dashboard
cmake --preset asan
cmake --build --preset asan             # -j4, tree build/asan
ctest --preset asan                     # offscreen, -j4, ASan/UBSan/LSan options set by the preset
```

The test preset sets `QT_QPA_PLATFORM=offscreen`,
`ASAN_OPTIONS=detect_leaks=1:halt_on_error=1:...`,
`UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1` and
`LSAN_OPTIONS=suppressions=tools/static-analysis/lsan.supp`. The WebEngine
tests keep their own `QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox --disable-gpu`
from `screens/research/CMakeLists.txt`.

Sanitizer failures are findings to fix in the code. Add a `lsan.supp` line
only for a leak whose stack is entirely third-party, with a comment.

### Status (2026-12-01, GCC 15.2, Qt 6 system packages, local WebEngine unpack)

`ctest --preset asan`: 94 of 96 pass (two consecutive runs).

- **The five WebEngine tests** (`dashboard_gui_smoke`, `research_gui_smoke_test`,
  `bench_gui_smoke_test`, `bench_web_smoke_test`, `bench_web_lab_smoke_test`) pass
  with a per-test exception, set in `dashboard/CMakeLists.txt` only when
  `RP_SANITIZE` includes `address` (overseer's call, 2026-12-01). Creating a
  `QWebEngineProfile` makes ASan report a sized `new-delete-type-mismatch` inside
  `libQt6WebEngineCore.so.6` (Chromium), which no suppression can cover.
  - For these five tests only, `ASAN_OPTIONS` gains `new_delete_type_mismatch=0`;
    every other test keeps the check.
  - `VK_DRIVER_FILES` points at no driver, because Chromium probes and then unloads
    every Vulkan driver, and a driver's one-time init leaks a block LSan can no
    longer name.
  - Their remaining leaks are allocated inside WebEngine, libudev, CUDA, Vulkan and
    Qt's font cache, and are listed with reasons in `lsan.supp`.
- `atlas_building_gui_smoke`, `atlas_graph_3d_gui_smoke`: 600 bytes in 3
  indirect leaks allocated by `QQuick3DViewport::setupOffscreenRenderer`,
  reached from `AtlasWidget::open_building_viewer` /
  `AtlasWidget::open_3d_graph_window` (`screens/atlas/shell/atlas_screen.cpp`).
  These are not suppressed: the owner may be a Quick 3D window the dashboard
  or the test never deletes. They are the two remaining failures.
