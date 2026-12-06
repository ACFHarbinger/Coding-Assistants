# Bench Lab (Research → Bench Lab)

Native Qt tabs **Compare**, **Annotate** and **Inspect**, plus web tabs **Analytics**,
**Lab** and **Insights**. The web tabs host `dashboard/web/benchlab/*.html` in a Qt WebEngine view. The
control server serves those pages at `/benchlab/`, and their data comes from
`/research/bench/*` (Analytics, Lab) and `/research/viz/*` (Insights). The view adds the dashboard's bearer header to requests that go to
the control server's own origin, and to no other origin.

## Insights tab

The **Insights** tab is a `WebPanel` on `insights/index.html`, so it uses the same off-the-record
profile, bearer interceptor and same-origin navigation guard as Analytics and Lab. It loads on first show.

- **Pages:** `dashboard/web/benchlab/insights/`, served at `/benchlab/insights/`:
  - `index.html`: KPI band, utilisation ring and movers.
  - `flow.html`: task/asset Sankey, agent-bus network and state machines.
  - `density.html`: hour × day activity, score dot matrix and mirrored playtest/bench outcomes.
  - `compare.html`: radar across score metrics, plus packed HPO/asset bubbles.
  The pages link to each other through their own header nav. The kit and its rules are in that folder's `README.md`.
- **Data:** read-only `GET /research/viz/<name>?range=1w|1m|3m|1y|all[&kind=…]` (`control/src/dashboard/workbench/viz_data/`).
  The nine names are `summary`, `flows`, `network`, `machines`, `activity`, `scores`, `diverging`, `radar` and `bubbles`.
  Each response has `{name, range, source, empty, note}` plus its payload. When `empty` is true the page shows `note` and never makes numbers up.
- **Offline:** add `?fixtures=1` to a page URL and it reads `insights/fixtures/<name>[-<kind>].json` instead.
  Those fixtures are synthetic, and the footer says so. To preview without the dashboard:
  `cd dashboard/web/benchlab && python3 -m http.server 8765 --bind 127.0.0.1`, then open
  `http://127.0.0.1:8765/insights/index.html?fixtures=1`.
- **Readiness:** each page sets `html[data-ready=1]` and `window.vizReady = {page, ok, …}` after its first data load.
  Tests and screenshots should wait for that, not for the `load` event.
- **Access:** on this branch `/research/viz/*` takes any valid bearer. Only `/research/bench/*` is overseer-only in
  `server._overseer_route`. The `network` and `diverging` routes expose agent names, paths and playtest aggregates,
  so making `/research/viz/` overseer-only there too is an open follow-up.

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
- `bench_web_smoke_test [analytics.html|lab.html|insights/index.html]`: the web pages in a real WebEngine view
  against a fake control server.
  - The insights run (`bench_web_insights_smoke_test`) answers `/research/viz/*` from the committed synthetic
    fixtures, with the bearer required. It walks index → flow (Sankey, network, machines) → density → compare
    through the pages' own nav links.
  - It checks the rendered counts against the fixtures, that the 1M pill re-requests with `range=1m`, that all
    nine routes were hit, and that the page's own `fixtures/` folder is never read in live mode.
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
| Training run | folder under `ROGUE_PLAY_TRAINING_RUNS` with `metrics.jsonl`, plus optional `meta.json`, `landscape.json` (`rp-landscape@1`) and `trajectory.json`. See `control/src/dashboard/bench/training.py`, and run `python -m src.dashboard.bench.training --demo <dir>` for a synthetic example. |
