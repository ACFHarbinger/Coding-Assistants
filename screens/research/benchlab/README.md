# Bench Lab (Research → Bench Lab)

Native Qt tabs **Compare**, **Annotate** and **Inspect**, plus web tabs **Analytics** and
**Lab**. The web tabs host `dashboard/web/benchlab/*.html` in a Qt WebEngine view. The
control server serves those pages at `/benchlab/`, and their data comes from
`/research/bench/*`. The view adds the dashboard's bearer header to requests that go to
the control server's own origin, and to no other origin.

## Qt WebEngine (optional)

CMake looks for `Qt6::WebEngineWidgets`. If it is not found, the web tabs show a notice
instead of the page. Two ways to get it:

- **With root:** `sudo apt install qt6-webengine-dev`.
- **Without root:** if the runtime libraries are already installed, unpack the dev
  packages and point the build at them:

```bash
P=$HOME/.local/opt/qt6-webengine-dev; mkdir -p $P/debs && cd $P/debs
apt-get download qt6-webengine-dev qt6-webchannel-dev qt6-positioning-dev qt6-webengine-dev-tools
for d in *.deb; do dpkg-deb -x $d $P/root; done
cd $P/root/usr/lib/x86_64-linux-gnu && for f in /usr/lib/x86_64-linux-gnu/libQt6{WebEngine,WebChannel,Positioning}*.so.6*; do ln -sf $f .; done
cmake --preset debug   # RP_QT_WEBENGINE_CMAKE_DIR defaults to $P/root/usr/lib/x86_64-linux-gnu/cmake
```

## Tests

- `bench_core_tests`: the Qt-free model.
- `bench_gui_smoke_test`: the native tabs, offscreen.
- `bench_web_smoke_test [analytics.html|lab.html]`: the web pages in a real WebEngine view
  against a fake control server.
  - ctest runs it offscreen with `--disable-gpu`, so the 3D panels use their 2D fallback.
  - SwiftShader WebGL crashes the GPU thread on the offscreen platform.
  - To exercise the 3D path, run it on Xvfb (`QT_QPA_PLATFORM=xcb`) with
    `QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader"`.
- For an external screenshot, set `RP_BENCH_HOLD_MS` and run `import -window root` on
  Xvfb. A screenshot of the web view cannot come from `QWidget::grab`.

## Data contracts

| What | Schema / location |
|---|---|
| Benchmark run | `run_meta.json`, schema `rp-benchmark-run@1` (`pipeline/benchmark`) |
| Annotations | `annotations.json`, schema `rp-bench-annotations@1`, one per run |
| Training run | folder under `ROGUE_PLAY_TRAINING_RUNS` with `metrics.jsonl`, plus optional `meta.json`, `landscape.json` (`rp-landscape@1`) and `trajectory.json`. See `control/src/dashboard/bench_training.py`, and run `python -m src.dashboard.bench_training --demo <dir>` for a synthetic example. |
