# Insights visual kit

Shared look and helpers for the Insights pages (`index.html`, `flow.html`, `density.html`,
`compare.html`) in this folder. The control server serves them at `/benchlab/insights/`
through `bench_static.py`. Everything is plain ES modules with no build step, no chart library
and no CDN. Pages import from `./viz-core.js` and link `./viz.css`.

The rules:

- Build DOM with `el()` / `svg()` (`text:` sets `textContent`). Never put data values in `innerHTML`.
- Every number on screen comes from a `/research/viz/*` response or a committed synthetic fixture.
  When `empty` is true, show `env.note` through `handleResult` / `emptyState`. Never invent numbers.
- Motion stays at or under 400 ms. Reduced motion (the OS setting or `?motion=0`) turns transitions off.
  Final values are written straight away, never counted up, so screenshots show the real numbers.

## Data modes

| URL | Loads |
| --- | --- |
| `index.html` | `GET /research/viz/<name>?range=<r>[&kind=<k>]` on the same origin (the embedding Qt view adds the bearer header) |
| `index.html?fixtures=1` | `./fixtures/<name>[-<kind>].json`, resolved next to `viz-core.js`. The range is ignored, and the footer says so |

The range lives in the hash, for example `#range=1m`. `all` is the default and is left out of the
hash. Links made with `withState()` carry both `?fixtures=1` and `#range=`.

Envelope (the contract): `{name, range, source, empty, note}` plus the payload. `checkEnvelope()`
checks the five keys and their types.

## Tokens (`viz.css`)

- **Colours:** `--bg --bg-2 --panel --panel-2 --line --text --text-2 --muted --faint`
  (`--faint` is for decoration only), the accents `--violet --magenta --blue --cyan --coral --pink --amber --mint`,
  and the deltas `--up --down`.
- **Gradients:** `--grad-violet --grad-blue --grad-coral --grad-amber --grad-mint`. Set `--accent-grad`
  on a tile, ranked bar or card to colour its accent bar.
- **Geometry:** `--radius` (14px), `--radius-sm`, `--radius-pill`, and spacing `--s1`…`--s6`.
- **Type scale:** `--fs-micro` (10px), `--fs-small`, `--fs-body`, `--fs-h2`, `--fs-h1`, `--fs-kpi` (40–64px), `--fs-kpi-sm`.
  `--track-micro` is `.3em`.
- **Motion:** `--dur` (320ms), `--ease`.
- **Classes:** `.micro` (spaced-caps label), `.num` (tabular figures), `.viz-page`, `.viz-header`,
  `.viz-body` (`.no-left` / `.no-right` / `.hero-only`), `.viz-col`, `.viz-hero`, `.viz-watermark`,
  `.viz-footer`, `.viz-panel`, `.viz-kpis`, `.viz-kpi`, `.viz-pills`, `.viz-ring`, `.viz-ranked`,
  `.viz-cards`, `a.viz-card`, `.viz-tip`, `svg.viz-chart`, `.viz-empty`, `.viz-error`, `.viz-loading`,
  `.viz-sr` (screen-reader only).

### Contrast

Text colours on `--panel` (#141936), worst case on `--panel-2`. Checked with the WCAG relative-luminance
formula:

| Colour | On `--panel` | On `--panel-2` |
| --- | --- | --- |
| `--text` | 14.6 | 13.4 |
| `--text-2` | 10.4 | 9.5 |
| `--muted` | 7.2 | 6.6 |
| `--up` | 12.1 | 11.1 |
| `--down` | 6.3 | 5.8 |
| `--cyan` | 11.0 | 10.0 |
| `--amber` | 9.8 | 8.9 |

White on the active blue pill is 4.88.

## `viz-core.js` exports

### DOM

| Export | Signature → return | Notes |
| --- | --- | --- |
| `el` | `el(tag, attrs?, ...children)` → Element | `"svg:rect"` makes an SVG element. In `attrs`: `text` sets textContent, `dataset` takes an object, `on<event>` takes a listener, and anything else is set with setAttribute. A `null`, `undefined` or `false` attribute or child is skipped |
| `svg` | `svg(tag, attrs?, ...children)` → SVGElement | `el("svg:"+tag, …)` |
| `clear` | `clear(node, ...children)` → node | Replaces the node's children |

### Motion and resize

| Export | Signature → return | Notes |
| --- | --- | --- |
| `prefersReducedMotion` | `()` → bool | True for the OS setting or `?motion=0`. Keeps `html.reduced-motion` in sync |
| `motionMs` | `(ms=320)` → number | Returns 0 under reduced motion, otherwise caps at 400 |
| `onResize` | `(node, fn, {debounce=80})` → disposer | Calls `fn({width,height})` once straight away, then again (debounced) whenever the size changes. Uses ResizeObserver |

### Scales and ticks

| Export | Signature → return | Notes |
| --- | --- | --- |
| `niceTicks` | `(lo, hi, count=5)` → number[] | Round steps of 1, 2, 5 × 10^k |
| `niceDomain` | `([lo,hi], count=5)` → [lo,hi] | Widens the domain to tick boundaries |
| `extent` | `(values)` → [min,max] | Finite values only. Returns `[0,1]` when there are none |
| `scaleLinear` | `([d0,d1], [r0,r1], {clamp, nice})` → f | `f.domain()`, `f.range()`, `f.invert(y)`, `f.ticks(n)` |
| `scaleSqrt` | `([d0,d1], [r0,r1])` → f | Use it for bubble radius, so area tracks value. Has `f.ticks(n)` |
| `scaleLog` | `([d0,d1], [r0,r1], {base=10})` → f | Non-positive values clamp to `d0`. `f.ticks()` returns powers of the base. Has `f.invert` |
| `scaleBand` | `(keys, [r0,r1], {paddingInner=.2, paddingOuter=.1})` → f | `f(key)` returns the band start, or NaN for an unknown key. Also `f.bandwidth()`, `f.step()`, `f.center(key)`, `f.domain()` |

### Formatting (en-US)

A non-finite value prints as an em dash (`—`).

| Export | Example |
| --- | --- |
| `fmtInt(v)` | `1234.6` → `1,235` |
| `fmtNum(v, digits?)` | Default digits are 0 when \|v\| ≥ 100, 1 when ≥ 10, and 2 otherwise: `12.34` → `12.3` |
| `fmtCompact(v)` | `12345` → `12.3k`, `4.5e6` → `4.5M`, `950` → `950` |
| `fmtPct(v, digits=1, {fraction})` | `42.5` → `42.5%`. The value is **already a percentage**; pass `fraction:true` for a 0..1 value |
| `fmtValue(v, unit="")` | `%` goes through `fmtPct`. Values ≥ 100,000 are compacted. Any other unit is appended after a thin space |
| `fmtSigned(v, unit="")` | `+12`, `−3.5%` (real minus sign), `0` |
| `commonPrefix(labels, {min=6})` | `["_agent_x_pC1", "_agent_x_pB2"]` → `"_agent_x_"`. The result is cut back to the last `_ - / . :` or space, and is `""` when it would be shorter than `min` |
| `shortLabel(label, prefix)` | `("_agent_x_pC1", "_agent_x_")` → `"…pC1"`. Use it only when the names are long enough to be cut, since an end-ellipsis would make them all read the same. Short names like `build-41` stay as they are. Keep the full name in `title` or the tooltip |

### Colour, gradients and glow

| Export | Signature → return | Notes |
| --- | --- | --- |
| `ACCENTS` | `{violet, blue, coral, amber, mint}` → `[from, to]` | |
| `ACCENT_ORDER` | `["blue","violet","coral","mint","amber"]` | The categorical order |
| `accentName` | `(i)` → name | Cycles through `ACCENT_ORDER` |
| `accentColor` | `(nameOrIndex, end=1)` → hex | `end=0` gives the start colour of the gradient |
| `gradUrl` | `(name, dir="h"\|"v")` → `"url(#viz-g-h-name)"` | Use it for SVG `fill` / `stroke`. The vertical form puts the end colour at the top |
| `glowUrl` | `("soft"\|"strong")` → `"url(#viz-glow-…)"` | feGaussianBlur glow |
| `cssGradient` | `(name, angle=90)` → CSS `linear-gradient(...)` | For HTML elements |
| `makeGradient` | `(defs, id, [[offset,colour,opacity?]], {x1,y1,x2,y2,units,radial})` → `"url(#id)"` | For your own gradients |
| `makeGlow` | `(defs, id, {blur=4, opacity=.9})` → `"url(#id)"` | A blurred copy merged under the source |
| `ensureDefs` | `()` → `<defs>` | One shared, hidden 0×0 `<svg>` (not `display:none`) holding `viz-g-h-*`, `viz-g-v-*`, `viz-g-a-*` (area fade), `viz-glow-soft` and `viz-glow-strong`. Called for you by the helpers that need it |

Gotcha: gradients and filters in `objectBoundingBox` units disappear on marks with zero width or height,
such as a perfectly flat line. `sparkline` falls back to a solid stroke with no glow in that case, and your
own charts should do the same.

### Tooltip

| Export | Signature | Notes |
| --- | --- | --- |
| `showTip` | `(evt, title, rows=[])` | Each row is a string or a `[label, value]` pair, rendered as text |
| `hideTip` | `()` | |
| `bindTip` | `(node, evt => ({title, rows}) \| null)` → node | Shows on mousemove and hides on leave |

### URL state and range pills

| Export | Signature → return | Notes |
| --- | --- | --- |
| `RANGES` | `["1w","1m","3m","1y","all"]` | |
| `isFixtures` | `()` → bool | True when the URL has `?fixtures=1` |
| `getHash` / `setHash` | `(key)` / `(key, value)` | Stores `key=value` pairs in the hash. Uses replaceState, so the page does not scroll |
| `getRange` | `()` → range | Reads `#range=`, defaulting to `"all"` |
| `withState` | `(href)` → href | Keeps `?fixtures=1` and `#range=` |
| `rangePills` | `(parent, {value, onChange, label})` → `{node, get(), set(r)}` | Renders the 1W 1M 3M 1Y ALL pills, with the active one filled blue and marked by `aria-pressed`. Writes the hash, and calls `onChange(r)` when the user clicks or the hash changes. `set()` does not emit |

### Data loading and states

| Export | Signature → return | Notes |
| --- | --- | --- |
| `vizUrl` | `(name, {range, kind})` → URL | Respects the current mode |
| `loadViz` | `(name, {range, kind, signal})` → `Promise<{ok, env, error, url, status, fixtures, range, name, kind}>` | **Never throws.** A network error, a 401/403 (`not authorised`), a 404, non-JSON or a bad envelope each return `ok:false` with a readable `error`. `env.empty:true` still returns `ok:true` |
| `checkEnvelope` | `(obj)` → string[] | Lists the problems, or returns an empty list when the envelope is valid |
| `handleResult` | `(container, result, {emptyTitle})` → bool | Returns true when there is data to draw. Otherwise it draws `errorState` or `emptyState(detail = env.note)` |
| `emptyState` | `(container, {title, detail})` → container | Example: "No HPO studies yet" with the detail `no HPO studies under temp/hpo yet` |
| `errorState` | `(container, message)` → container | |
| `loadingState` | `(container, text)` → container | |

### Page shell and panels

| Export | Signature → return | Notes |
| --- | --- | --- |
| `pageShell` | `({micro, title, subtitle, watermark, left=true, right=true, nav=[{href,label,current}], range=true, onRange, mount=document.body})` → `{root, header, tools, left, hero, right, footer, pills, setSource, panel}` | Lays out the header (micro-label, title, nav and pills), the optional left and right columns, the hero with its optional giant faint watermark, and the footer. `setSource(result \| result[])` writes each result's `source` and `note`, or its error, into the footer along with the range and an "offline fixtures" warning |
| `panel` | `(parent, {title, micro, aside, className})` → `{root, header, body}` | A rounded glow panel |

### Marks

| Export | Signature → return | Notes |
| --- | --- | --- |
| `sparkline` | `(values, {width=120, height=34, accent="violet", area=true, dot=true, glow=true, label})` → `<svg>` or `null` | Returns null when there are fewer than 2 finite values. It stretches to its box, using non-scaling strokes |
| `miniBars` | `(values, {width=120, height=34, accent="blue", gap=2, highlightLast=true, label})` → `<svg>` or `null` | Bars start from a zero baseline, and negative values point down |
| `ringGauge` | `({rings:[{label, value, max=100, accent, display}], size=168, thickness=9, gap=6, center:{value,label}, legend=true, label})` → `{node, svg, legend}` | Concentric gradient arcs with the outermost ring first. `center` and `display` are strings that you format |
| `kpiTile` | `(kpi, {hero, accent, deltaText})` → `<section>` | `kpi` is a summary row: `{id, label, value, unit, delta\|null, caption, spark}`. It shows a big numeral and a delta with a ▲ (up, green), ▼ (down, red) or ◆ (zero) triangle. A `null` delta shows no triangle, and an empty `spark` shows no sparkline. The delta is shown as a signed value in the KPI's own unit, so `+212` or `+7.2%`. An optional `kpi.better:"down"` swaps the colours |
| `kpiStrip` | `(parent, kpis, {heroId, accents})` → grid | Accents cycle through `ACCENT_ORDER` |
| `rankedList` | `(items:[{label, value, spark?, accent?, title?}], {format=fmtNum, limit=10, max, accent="blue", rank=true, sort=true, sparkKey})` → `<ol>` | Each row has a rank, label, optional mini sparkline, value and a gradient bar sized \|value\|/max |

### Hero chart helpers

| Export | Signature → return | Notes |
| --- | --- | --- |
| `chartFrame` | `(container, {margin={t,r,b,l}, minHeight=240})` → `{svg, g, width, height, margin, inner:{w,h}}` | Clears the container and adds an `svg.viz-chart` at its pixel size. Re-run it from `onResize` |
| `axisBottom` | `(g, scale, {y, ticks, format, grid})` → `<g>` | Works with both linear and band scales |
| `axisLeft` | `(g, scale, {x, ticks, format, grid})` → `<g>` | `grid` is the width of the gridlines |

### Readiness

`ready(info)` sets `<html data-ready="1">` and `window.vizReady = {...info, at}`. The embedding Qt
view and screenshot tests wait on it. Pages should `await` their first load before calling it, so
that a headless screenshot taken at `load` shows real data.

## Fixtures

`fixtures/summary.json` is hand-written and **synthetic**, as its `source` and `note` say. It exists
only so `?fixtures=1` renders offline. Other pages add their own `fixtures/<name>[-<kind>].json`.
Keep fixtures small, and keep real names out of them.

## Check it

```sh
node --check dashboard/web/benchlab/insights/viz-core.js
cd dashboard/web/benchlab && python3 -m http.server 8765 --bind 127.0.0.1
# open http://127.0.0.1:8765/insights/index.html?fixtures=1
```
