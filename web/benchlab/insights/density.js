// Insights · Density page (ES module, no build step, no chart library).
//
// Hero A  hexagon heat map of activity (hour of day x day), canvas, kind bus|gpu|tasks.
// Hero B  dot-matrix heat map of benchmark scores (shots x seeds), SVG.
// Hero C  mirrored glowing bars of up/down outcomes, kind playtests|bench, SVG, with a ghost layer.
// Strip   long thin daily "figures" bar chart with a two-colour active/idle underline + KPI tiles.
//
// Every number drawn comes from /research/viz/{activity,scores,diverging} (or ./fixtures/*.json
// with ?fixtures=1). Derived figures (totals, peak hour, last-7-vs-previous-7 deltas, means) are
// computed here from those payloads; nothing is invented. Text goes in through textContent only.
//
// Optional URL bits: ?view=hex|dots|bars|strip shows one hero on its own (plain view option);
// #act=bus|gpu|tasks and #out=playtests|bench remember the kind toggles; #zoom=1..4.

import {
  pageShell, panel, el, svg, clear, loadViz, handleResult, emptyState, errorState, loadingState,
  onResize, bindTip, showTip, hideTip, getHash, setHash, getRange, kpiTile, sparkline, miniBars,
  rankedList, scaleLinear, scaleBand, niceTicks, extent, fmtNum, fmtInt, fmtSigned, fmtCompact,
  glowUrl, makeGradient, makeGlow, motionMs, prefersReducedMotion, ready, isFixtures, commonPrefix, shortLabel,
} from "./viz-core.js";

// Surface uncaught errors on the console (headless checks read the console from stdout).
window.addEventListener("error", (e) => console.error("density: uncaught", e.message || e));
window.addEventListener("unhandledrejection", (e) => console.error("density: unhandled rejection", e.reason));

// ---------------------------------------------------------------------------------------
// Constants

const ACT_KINDS = [
  { id: "bus", label: "Bus", long: "bus posts", unit: "posts" },
  { id: "gpu", label: "GPU", long: "GPU activity", unit: "" },   // unit only from env.unit
  { id: "tasks", label: "Tasks", long: "task events", unit: "events" },
];
const OUT_KINDS = [
  { id: "playtests", label: "Playtests" },
  { id: "bench", label: "Bench" },
];
const WIDER = { "1w": "1m", "1m": "3m", "3m": "1y", "1y": "all", all: null };
const ZOOMS = [1, 1.5, 2, 3, 4];

// Hex heat ramp: dim navy -> blue -> violet -> magenta -> coral -> amber -> pale yellow.
// CIELAB L* rises monotonically: 17, 30, 48, 52, 59, 60, 79, 95 (checked with node).
const HEX_RAMP = [
  [0.00, "#1a2366"], [0.14, "#1f3aa8"], [0.30, "#2563ff"], [0.46, "#8b5cf6"],
  [0.60, "#e040fb"], [0.72, "#ff4d6d"], [0.86, "#ffb36b"], [1.00, "#fff3b0"],
];
// Dot (score) ramp: dark amber -> violet -> blue -> sky -> ice -> white.
// CIELAB L*: 38.5, 48.0, 53.1, 70.1, 89.6, 98.4, monotonic, so lightness alone orders values.
const DOT_RAMP = [
  [0.0, "#8a4a12"], [0.2, "#b03fc4"], [0.4, "#6f6bff"], [0.6, "#3fb4ff"], [0.8, "#a8ecff"], [1.0, "#f6fbff"],
];
const ZERO_FILL = "rgba(150,160,230,0.10)";
const ZERO_STROKE = "rgba(150,160,230,0.10)";

const VIEW = new URLSearchParams(location.search).get("view");

// ---------------------------------------------------------------------------------------
// Small local helpers (not in the kit)

function hexToRgb(h) { return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); }
const _rampCache = new Map();
/** rampColor(stops, t) -> "rgb(...)" interpolated in sRGB between stops (t clamped to 0..1). */
function rampColor(stops, t) {
  if (!_rampCache.has(stops)) _rampCache.set(stops, stops.map(([o, c]) => [o, hexToRgb(c)]));
  const s = _rampCache.get(stops);
  const x = Math.max(0, Math.min(1, Number.isFinite(t) ? t : 0));
  let i = 1;
  while (i < s.length - 1 && x > s[i][0]) i++;
  const [o0, c0] = s[i - 1], [o1, c1] = s[i];
  const k = (x - o0) / ((o1 - o0) || 1);
  const c = c0.map((v, j) => Math.round(v + (c1[j] - v) * k));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function cssRamp(stops, angle = 90) {
  return `linear-gradient(${angle}deg, ${stops.map(([o, c]) => `${c} ${(o * 100).toFixed(0)}%`).join(", ")})`;
}

/** kindPills(parent, kinds, value, onChange) -> {node, set}. Same look as the range pills. */
function kindPills(parent, kinds, value, onChange, label) {
  const node = el("div", { class: "viz-pills", role: "group", "aria-label": label });
  let cur = value;
  const btns = kinds.map((k) => el("button", {
    type: "button", "data-kind": k.id, "aria-pressed": String(k.id === cur), text: k.label.toUpperCase(),
    onclick: () => { if (k.id === cur) return; cur = k.id; sync(); onChange(k.id); },
  }));
  function sync() { for (const b of btns) b.setAttribute("aria-pressed", String(b.dataset.kind === cur)); }
  node.append(...btns);
  parent.append(node);
  return { node, set: (v) => { cur = v; sync(); } };
}

const _dayFmt = new Intl.DateTimeFormat("en-US", { month: "short", day: "2-digit", timeZone: "UTC" });
const _dayLong = new Intl.DateTimeFormat("en-US", { weekday: "short", month: "short", day: "2-digit", year: "numeric", timeZone: "UTC" });
function parseDay(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s));
  return m ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])) : null;
}
function dayShort(s) { const d = parseDay(s); return d ? _dayFmt.format(d) : String(s); }
function dayLong(s) { const d = parseDay(s); return d ? _dayLong.format(d) : String(s); }
const hh = (h) => String(h).padStart(2, "0");

function cssVar(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}
function fontFamily() { return getComputedStyle(document.body).fontFamily || "system-ui, sans-serif"; }

/** Rounded far-end bar path from the axis y0 to y1 (round cap only at y1). */
function capBar(x, y0, y1, w) {
  const h = Math.abs(y1 - y0);
  if (h < 0.5 || w <= 0) return null;
  const up = y1 < y0;
  const rr = Math.min(w / 2, h);
  const ye = up ? y1 + rr : y1 - rr;
  const f = (n) => n.toFixed(2);
  return `M${f(x)},${f(y0)}V${f(ye)}A${f(w / 2)},${f(rr)} 0 0 ${up ? 1 : 0} ${f(x + w)},${f(ye)}V${f(y0)}Z`;
}

function sum(a) { let s = 0; for (const v of a) if (Number.isFinite(v)) s += v; return s; }
function mean(a) { const v = a.filter(Number.isFinite); return v.length ? sum(v) / v.length : NaN; }
function trunc(s, n) { s = String(s); return s.length > n ? `${s.slice(0, n - 1)}…` : s; }

// ---------------------------------------------------------------------------------------
// State

const state = {
  act: ACT_KINDS.some((k) => k.id === getHash("act")) ? getHash("act") : "bus",
  out: OUT_KINDS.some((k) => k.id === getHash("out")) ? getHash("out") : "playtests",
  zoom: ZOOMS.includes(Number(getHash("zoom"))) ? Number(getHash("zoom")) : 1,
  activity: null, scores: null, diverging: null, ghost: null,
  grid: null,          // derived activity grid (see buildGrid)
  firstPaint: true,
};
const ctl = { activity: null, scores: null, diverging: null };

// ---------------------------------------------------------------------------------------
// Shell and panels

const shell = pageShell({
  micro: "CONTROL · INSIGHTS · DENSITY",
  title: "Density",
  subtitle: "When the bus, GPU and task board are busy, how benchmark scores spread, and what playtests and bench runs return.",
  watermark: "DENSITY",
  left: false,
  right: true,
  nav: [
    { href: "index.html", label: "Overview" },
    { href: "flow.html", label: "Flow" },
    { href: "density.html", label: "Density", current: true },
    { href: "compare.html", label: "Compare" },
  ],
  onRange: () => loadAll(),
});
if (VIEW) shell.root.classList.add(`view-${VIEW}`);

// Hero A: hex heat map
const hexP = panel(shell.hero, { micro: "TIMELINE · HOUR × DAY", title: "Activity heat map", className: "hex-panel" });
const hexTools = el("div", { class: "dens-tools" });
hexP.header.append(hexTools);
const actPills = kindPills(hexTools, ACT_KINDS, state.act, (k) => {
  state.act = k; setHash("act", k === "bus" ? null : k); loadActivity().then(afterPartial);
}, "Activity kind");
const zoomLabel = el("span", { class: "z", "aria-live": "polite" });
const zoomOut = el("button", { type: "button", "aria-label": "Zoom out", title: "Zoom out", text: "−", onclick: () => setZoom(-1) });
const zoomIn = el("button", { type: "button", "aria-label": "Zoom in", title: "Zoom in", text: "+", onclick: () => setZoom(1) });
hexTools.append(el("div", { class: "dens-zoom", role: "group", "aria-label": "Zoom" }, zoomOut, zoomLabel, zoomIn));
const hexGutter = el("canvas", { class: "hex-gutter", "aria-hidden": "true" });
const hexCanvas = el("canvas", { class: "hex-grid", role: "img", "aria-label": "Activity heat map" });
const hexScroll = el("div", { class: "hex-scroll", tabindex: "0", "aria-label": "Heat map, scrolls when zoomed" },
  el("div", { class: "hex-row" }, hexGutter, hexCanvas));
const hexArea = el("div", { class: "hex-area" }, hexScroll);
const hexFrame = el("div", { class: "hex-frame" },
  el("div", { class: "hex-vlabel", "aria-hidden": "true" }, el("span", { class: "micro", text: "HOUR OF DAY" })), hexArea);
const hexLegend = el("div", { class: "ramp" });
hexP.body.append(hexFrame, hexLegend);

// Hero B: dot matrix (right column)
const dotsP = panel(shell.right, { micro: "SCORES · SHOTS × SEEDS", title: "Benchmark scores", className: "dots-panel" });

// Row 2: mirrored bars + busiest hours
const row2 = el("section", { class: "dens-row", "aria-label": "Outcomes and busiest hours" });
shell.root.insertBefore(row2, shell.footer);
const barsP = panel(row2, { micro: "OUTCOMES · UP / DOWN", title: "Mirrored outcomes", className: "bars-panel" });
const barsTools = el("div", { class: "dens-tools" });
barsP.header.append(barsTools);
kindPills(barsTools, OUT_KINDS, state.out, (k) => {
  state.out = k; setHash("out", k === "playtests" ? null : k); loadDiverging().then(afterPartial);
}, "Outcome kind");
const barsArea = el("div", { class: "bars-area" });
const barsLegend = el("div", { class: "bars-legend" });
barsP.body.append(barsArea, barsLegend);
const hoursP = panel(row2, { micro: "RANKED", title: "Busiest hours", aside: "sum over the range" });

// Bottom strip: figures bar chart + KPI tiles
const strip = el("section", { class: "dens-strip", "aria-label": "Figures" });
shell.root.insertBefore(strip, shell.footer);
const figP = panel(strip, { micro: "FIGURES · DAILY TOTALS", title: "Per day" });
const figArea = el("div", { class: "fig-area" });
const figProgress = el("div", { class: "progress" });
figP.body.append(figArea, figProgress);
const kpiBox = el("div", { class: "strip-kpis" });
strip.append(kpiBox);

// ---------------------------------------------------------------------------------------
// Loading

function fresh(part) {
  if (ctl[part]) ctl[part].abort();
  ctl[part] = new AbortController();
  return ctl[part].signal;
}

async function loadActivity() {
  const signal = fresh("activity");
  const r = await loadViz("activity", { range: getRange(), kind: state.act, signal });
  if (signal.aborted || r.error === "aborted") return false;
  state.activity = r;
  state.grid = buildGrid(r);
  renderHex();
  renderHours();
  renderFigures();
  return true;
}

async function loadScores() {
  const signal = fresh("scores");
  loadingState(dotsP.body);
  const r = await loadViz("scores", { range: getRange(), signal });
  if (signal.aborted || r.error === "aborted") return false;
  state.scores = r;
  renderDots();
  return true;
}

async function loadDiverging() {
  const signal = fresh("diverging");
  const range = getRange();
  const r = await loadViz("diverging", { range, kind: state.out, signal });
  if (signal.aborted || r.error === "aborted") return false;
  state.diverging = r;
  state.ghost = null;
  // Ghost layer: a server/fixture-supplied `previous` block wins (contract extension); otherwise,
  // live only, the next wider range from the same route, labelled as context. ALL has no ghost.
  if (r.ok && !r.env.empty && r.env.previous && Array.isArray(r.env.previous.series)) {
    state.ghost = { label: `outline: ${r.env.previous.range || "previous"}`, series: r.env.previous.series, kind: "previous", result: null };
  } else if (r.ok && !r.env.empty && !isFixtures() && WIDER[range]) {
    const wr = await loadViz("diverging", { range: WIDER[range], kind: state.out, signal });
    if (signal.aborted) return false;
    if (wr.ok && !wr.env.empty && Array.isArray(wr.env.series)) {
      state.ghost = { label: `outline: ${WIDER[range].toUpperCase()} (wider range, for context)`, series: wr.env.series, kind: "wider", result: wr };
    }
  }
  renderBars();
  return true;
}

function afterPartial(changed) {
  if (changed === false) return;
  renderKpis();
  updateSource();
}

function updateSource() {
  const list = [state.activity, state.scores, state.diverging];
  if (state.ghost && state.ghost.result) list.push(state.ghost.result);
  shell.setSource(list.filter(Boolean));
}

async function loadAll() {
  const settled = await Promise.allSettled([loadActivity(), loadScores(), loadDiverging()]);
  for (const x of settled) if (x.status === "rejected") console.error("density: render failed", x.reason);
  renderKpis();
  updateSource();
}

// ---------------------------------------------------------------------------------------
// Hero A: hexagon heat map

/** buildGrid(result) -> {days, totals:[per day], hours:[per hour], values: Map "d,h" -> v, unit} or null. */
function buildGrid(r) {
  if (!r || !r.ok || r.env.empty) return null;
  const env = r.env;
  const days = Array.isArray(env.days) ? env.days.map(String) : [];
  if (!days.length) return { days, totals: [], hours: new Array(24).fill(0), values: new Map(), unit: "", n: 0, max: 0 };
  const values = new Map();
  const totals = new Array(days.length).fill(0);
  const hours = new Array(24).fill(0);
  let n = 0;
  for (const c of Array.isArray(env.cells) ? env.cells : []) {
    if (!Array.isArray(c) || c.length < 3) continue;
    const [d, h, v] = c;
    if (!Number.isInteger(d) || d < 0 || d >= days.length || !Number.isInteger(h) || h < 0 || h > 23 || !Number.isFinite(v)) continue;
    const key = d * 24 + h;
    values.set(key, (values.get(key) || 0) + v);
    totals[d] += v; hours[h] += v; n++;
  }
  const kind = ACT_KINDS.find((k) => k.id === r.kind) || ACT_KINDS[0];
  const unit = typeof env.unit === "string" ? env.unit : kind.unit;
  return { days, totals, hours, values, unit, n, kindLabel: kind.long };
}

let hexGeom = null; // last drawn geometry for hit testing
let hexHover = -1;

function setZoom(step) {
  const i = Math.max(0, Math.min(ZOOMS.length - 1, ZOOMS.indexOf(state.zoom) + step));
  if (ZOOMS[i] === state.zoom) return;
  const sx = hexScroll.scrollLeft / Math.max(1, hexScroll.scrollWidth - hexScroll.clientWidth);
  state.zoom = ZOOMS[i];
  setHash("zoom", state.zoom === 1 ? null : String(state.zoom));
  drawHex();
  hexScroll.scrollLeft = sx * Math.max(0, hexScroll.scrollWidth - hexScroll.clientWidth);
}

function syncZoomUi() {
  zoomLabel.textContent = `${state.zoom}×`;
  zoomOut.disabled = state.zoom === ZOOMS[0];
  zoomIn.disabled = state.zoom === ZOOMS[ZOOMS.length - 1];
}

function renderHex() {
  const r = state.activity;
  hexHover = -1;
  syncZoomUi();
  const msgBox = hexArea.querySelector(".hex-msg");
  if (msgBox) msgBox.remove();
  if (!r) return;
  const g = state.grid;
  const ok = r.ok && !r.env.empty && g && g.days.length && g.n > 0;
  if (!ok) {
    hexScroll.hidden = true;
    clear(hexLegend);
    const box = el("div", { class: "hex-msg", style: "position:absolute;inset:0;display:flex" });
    hexArea.append(box);
    const kind = ACT_KINDS.find((k) => k.id === state.act);
    if (handleResult(box, r, { emptyTitle: `No ${kind.long} in this range` })) {
      emptyState(box, { title: `No ${kind.long} in this range`, detail: r.env.note || "The route returned no cells." });
    }
    box.firstChild && (box.firstChild.style.flex = "1");
    return;
  }
  hexScroll.hidden = false;
  drawHex();
  if (!state.firstPaint) { hexCanvas.classList.remove("fade-in"); void hexCanvas.offsetWidth; hexCanvas.classList.add("fade-in"); }
}

function drawHex() {
  const g = state.grid;
  if (!g || !g.days.length || hexScroll.hidden) return;
  const box = hexArea.getBoundingClientRect();
  const W = Math.max(240, box.width - 40), H = Math.max(240, box.height);
  const GUT = 40, PADT = 8, AXIS = 26;
  const D = g.days.length;
  const SQ3 = Math.sqrt(3);
  const rH = (H - PADT - AXIS) / 36.5;           // 24 pointy-top rows: 1.5r*23 + 2r
  const rW = (cols) => (W - 8) / (SQ3 * (cols + 0.5));
  const MIN_R = 5;
  let bin = 1;
  if (rW(D) < MIN_R) bin = [7, 14, 30, 61, 91].find((b) => rW(Math.ceil(D / b)) >= MIN_R) || Math.ceil(D / 60);
  const cols = Math.ceil(D / bin);
  const base = Math.max(MIN_R, Math.min(rH, rW(cols), 26));
  const r = base * state.zoom;
  const gridW = SQ3 * r * (cols + 0.5);
  const gridH = 1.5 * r * 23 + 2 * r;
  // marginal "per hour" bars to the right when the grid leaves room (zoom 1 on wide panels)
  const spare = W - gridW - 8;
  const mw = spare >= 150 ? Math.min(420, spare - 28) : 0;
  const content = gridW + (mw ? 28 + mw : 0);
  const cw = Math.max(W, content + 8), ch = Math.max(H, gridH + PADT + AXIS);
  const x0 = mw ? 8 : Math.max(4, (cw - content) / 2), y0 = PADT;

  // binned values
  const vals = new Float64Array(cols * 24);
  for (const [key, v] of g.values) {
    const d = Math.floor(key / 24), h = key % 24;
    vals[Math.floor(d / bin) * 24 + h] += v;
  }
  let max = 0;
  for (const v of vals) if (v > max) max = v;
  const tOf = (v) => (max > 0 ? Math.sqrt(v / max) : 0);

  const dpr = window.devicePixelRatio || 1;
  for (const [cv, w] of [[hexCanvas, cw], [hexGutter, GUT]]) {
    cv.width = Math.round(w * dpr); cv.height = Math.round(ch * dpr);
    cv.style.width = `${w}px`; cv.style.height = `${ch}px`;
  }
  const ctx = hexCanvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);
  const centers = [];
  const cx = (c, h) => x0 + SQ3 * r * (c + 0.5 + (h % 2) * 0.5);
  const cy = (h) => y0 + r + 1.5 * r * h;
  const hexPath = (x, y, rr) => {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = (Math.PI / 180) * (60 * i - 30);
      const px = x + rr * Math.cos(a), py = y + rr * Math.sin(a);
      if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py);
    }
    ctx.closePath();
  };
  const inner = r * 0.9;
  // pass 1: zero cells (outline-ish) and cool cells
  const hot = [];
  for (let c = 0; c < cols; c++) {
    for (let h = 0; h < 24; h++) {
      const v = vals[c * 24 + h];
      const x = cx(c, h), y = cy(h);
      centers.push([x, y, c, h, v]);
      if (v <= 0) {
        hexPath(x, y, inner);
        ctx.fillStyle = ZERO_FILL; ctx.fill();
        continue;
      }
      const t = tOf(v);
      if (t > 0.72) { hot.push([x, y, t]); continue; }
      hexPath(x, y, inner);
      ctx.fillStyle = rampColor(HEX_RAMP, t);
      ctx.fill();
    }
  }
  // pass 2: hot cells with a soft glow (drawn last so the glow sits on top of neighbours)
  for (const [x, y, t] of hot) {
    ctx.save();
    const col = rampColor(HEX_RAMP, t);
    ctx.shadowColor = col; ctx.shadowBlur = Math.min(10, r * (0.3 + 0.5 * t));
    hexPath(x, y, inner); ctx.fillStyle = col; ctx.fill();
    ctx.restore();
  }
  // marginal per-hour totals (sum over every day in the range), aligned with the hex rows
  if (mw) {
    const mx = x0 + gridW + 28;
    const hmax = Math.max(...g.hours, 1e-9);
    const peak = g.hours.indexOf(Math.max(...g.hours));
    const bw = mw - 46;
    const grad = ctx.createLinearGradient(mx, 0, mx + bw, 0);
    grad.addColorStop(0, "#8b5cf6"); grad.addColorStop(1, "#e040fb");
    ctx.fillStyle = "rgba(160,170,230,0.10)";
    ctx.fillRect(mx - 8, y0, 1, gridH);
    for (let h = 0; h < 24; h++) {
      const v = g.hours[h];
      const y = cy(h), bh = Math.max(2, Math.min(r * 0.9, 12));
      ctx.fillStyle = "rgba(160,170,230,0.06)";
      ctx.fillRect(mx, y - bh / 2, bw, bh);
      if (v > 0) {
        ctx.save();
        if (h === peak) { ctx.shadowColor = "#e040fb"; ctx.shadowBlur = 8; }
        ctx.fillStyle = grad;
        ctx.beginPath();
        const w = Math.max(2, (v / hmax) * bw);
        if (ctx.roundRect) ctx.roundRect(mx, y - bh / 2, w, bh, bh / 2); else ctx.rect(mx, y - bh / 2, w, bh);
        ctx.fill();
        ctx.restore();
      }
    }
    ctx.font = `11px ${fontFamily()}`;
    ctx.textBaseline = "middle"; ctx.textAlign = "left";
    ctx.fillStyle = cssVar("--text-2", "#c2c8e8");
    ctx.fillText(fmtCompact(g.hours[peak]), mx + (g.hours[peak] / hmax) * bw + 6, cy(peak));
    ctx.textBaseline = "top"; ctx.fillStyle = cssVar("--muted", "#9ea6cf");
    ctx.font = `600 10px ${fontFamily()}`;
    if ("letterSpacing" in ctx) ctx.letterSpacing = "3px";
    ctx.fillText("PER HOUR · ALL DAYS", mx, y0 + gridH + 8);
    if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
  }

  // bottom axis: day ticks
  const font = fontFamily();
  ctx.font = `11px ${font}`;
  ctx.fillStyle = cssVar("--muted", "#9ea6cf");
  ctx.textAlign = "center"; ctx.textBaseline = "top";
  const step = Math.max(1, Math.ceil(64 / (SQ3 * r)));
  const axisY = y0 + gridH + 8;
  ctx.strokeStyle = "rgba(160,170,230,0.25)"; ctx.lineWidth = 1;
  for (let c = 0; c < cols; c += step) {
    const x = x0 + SQ3 * r * (c + 0.75);
    ctx.beginPath(); ctx.moveTo(x, axisY - 5); ctx.lineTo(x, axisY - 1); ctx.stroke();
    ctx.fillText(dayShort(g.days[c * bin]), x, axisY);
  }
  // gutter: hour ticks
  const gctx = hexGutter.getContext("2d");
  gctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  gctx.clearRect(0, 0, GUT, ch);
  gctx.font = `11px ${font}`;
  gctx.fillStyle = cssVar("--muted", "#9ea6cf");
  gctx.textAlign = "right"; gctx.textBaseline = "middle";
  const hstep = r * 1.5 < 9 ? 6 : 3;
  for (let h = 0; h < 24; h += hstep) gctx.fillText(`${hh(h)}:00`, GUT - 4, cy(h));

  hexGeom = { centers, r, inner, bin, cols, max, vals };
  hexCanvas.setAttribute("aria-label",
    `Heat map of ${g.kindLabel}: ${fmtInt(D)} days by 24 hours${bin > 1 ? `, ${bin}-day bins` : ""}, ` +
    `total ${fmtNum(sum(g.totals))}${g.unit ? ` ${g.unit}` : ""}, hottest cell ${fmtNum(max)}.`);
  renderHexLegend(max, bin);
}

function renderHexLegend(max, bin) {
  const ticks = niceTicks(0, max, 4).filter((v) => v <= max);
  if (ticks[ticks.length - 1] !== max) ticks.push(max);
  const tickBox = el("div", { class: "ticks" });
  for (const v of ticks) {
    const p = max > 0 ? Math.sqrt(v / max) * 100 : 0;
    // keep the max label apart from the last nice tick
    tickBox.append(el("span", { class: "num", style: `left:${p.toFixed(1)}%`, text: v === max && ticks.length > 1 && (Math.sqrt(ticks[ticks.length - 2] / max) > 0.9) ? "" : fmtNum(v) }));
  }
  const unit = state.grid && state.grid.unit ? ` (${state.grid.unit})` : "";
  clear(hexLegend,
    el("span", { class: "zero" }, el("i", { "aria-hidden": "true" }), el("span", { text: "zero" })),
    el("div", {}, el("div", { class: "bar", style: `background:${cssRamp(HEX_RAMP)}` }), tickBox),
    el("span", { text: `per ${bin > 1 ? `${bin}-day` : "day"} × hour cell${unit} · √ scale · max ${fmtNum(max)}` }));
}

function hexHit(evt) {
  if (!hexGeom) return null;
  const rect = hexCanvas.getBoundingClientRect();
  const x = evt.clientX - rect.left, y = evt.clientY - rect.top;
  let best = null, bd = Infinity;
  for (const c of hexGeom.centers) {
    const dx = c[0] - x, dy = c[1] - y;
    const d2 = dx * dx + dy * dy;
    if (d2 < bd) { bd = d2; best = c; }
  }
  return best && bd <= hexGeom.r * hexGeom.r ? best : null;
}

bindTip(hexCanvas, (evt) => {
  const c = hexHit(evt);
  const g = state.grid;
  if (!c || !g) return null;
  const [, , col, h, v] = c;
  const bin = hexGeom.bin;
  const d0 = col * bin, d1 = Math.min(g.days.length - 1, d0 + bin - 1);
  const title = bin > 1 ? `${dayShort(g.days[d0])} – ${dayShort(g.days[d1])} · ${hh(h)}:00–${hh((h + 1) % 24)}:00`
    : `${dayLong(g.days[d0])} · ${hh(h)}:00–${hh((h + 1) % 24)}:00`;
  const rows = [[g.kindLabel, `${fmtNum(v)}${g.unit ? ` ${g.unit}` : ""}`]];
  if (hexGeom.max > 0) rows.push(["of hottest cell", `${fmtNum((v / hexGeom.max) * 100, 0)}%`]);
  if (bin > 1) rows.push(`${d1 - d0 + 1} days summed`);
  return { title, rows };
});

// ---------------------------------------------------------------------------------------
// Busiest hours (ranked list)

function renderHours() {
  const r = state.activity, g = state.grid;
  if (!r) return;
  if (!handleResult(hoursP.body, r, { emptyTitle: "No activity in this range" })) return;
  if (!g || !g.n) { emptyState(hoursP.body, { title: "No activity in this range", detail: r.env.note || "" }); return; }
  const items = g.hours.map((v, h) => {
    const spark = g.days.map((_, d) => g.values.get(d * 24 + h) || 0);
    return { label: `${hh(h)}:00–${hh((h + 1) % 24)}:00`, value: v, spark, title: `${g.kindLabel}, ${hh(h)}:00 hour, per day` };
  }).filter((d) => d.value > 0);
  clear(hoursP.body, rankedList(items, { limit: 7, accent: "violet", format: (v) => fmtCompact(v) }));
}

// ---------------------------------------------------------------------------------------
// Hero B: dot-matrix of scores

function renderDots() {
  const r = state.scores;
  const body = dotsP.body;
  if (!r) return;
  if (!handleResult(body, r, { emptyTitle: "No benchmark scores yet" })) return;
  const env = r.env;
  const shots = (Array.isArray(env.shots) ? env.shots : []).map(String);
  const seeds = (Array.isArray(env.seeds) ? env.seeds : []).map(String);
  const cells = (Array.isArray(env.cells) ? env.cells : []).filter((c) => c && Number.isFinite(c.value));
  if (!cells.length || !shots.length || !seeds.length) {
    emptyState(body, { title: "No scored runs", detail: env.note || "The scores route returned no cells." });
    return;
  }
  const byKey = new Map(cells.map((c) => [`${c.shot}\u0000${c.seed}`, c]));
  const [lo, hi] = extent(cells.map((c) => c.value));
  const tOf = (v) => (hi > lo ? (v - lo) / (hi - lo) : 1);
  const rowMeans = shots.map((s) => mean(seeds.map((sd) => (byKey.get(`${s}\u0000${sd}`) || {}).value)));

  const W = Math.max(220, body.getBoundingClientRect().width);
  const meanW = 44;
  // Label column: wide enough for real shot names when only a few seed columns need the room.
  const longest = Math.max(...shots.map((s) => s.length));
  const labelCap = Math.max(64, Math.min(W * 0.45, W - meanW - 10 - seeds.length * 28));
  const labelW = Math.min(labelCap, Math.max(64, W * 0.24, longest * 6.4 + 14));
  const cw = Math.max(12, (W - labelW - meanW - 10) / seeds.length);
  const rowH = Math.max(20, Math.min(40, cw));
  const headH = 22;
  const rMax = Math.max(4, Math.min(cw, rowH) / 2 - 2), rMin = Math.max(2, rMax * 0.28);
  const rad = (v) => rMin + (rMax - rMin) * tOf(v);
  const Hc = headH + rowH * shots.length + 4;
  const s = svg("svg", { class: "viz-chart", viewBox: `0 0 ${W} ${Hc}`, width: W, height: Hc, role: "img",
    "aria-label": `${env.metric || "score"} for ${shots.length} shots by ${seeds.length} seeds, ${cells.length} runs, from ${fmtNum(lo)} to ${fmtNum(hi)}` });
  const cellOf = new Map();
  const xOf = (j) => labelW + cw * (j + 0.5);
  const xMean = W - meanW / 2;
  // column heads
  seeds.forEach((sd, j) => s.append(svg("text", { x: xOf(j), y: 12, "text-anchor": "middle", text: trunc(sd, 6) })));
  s.append(svg("text", { x: xMean, y: 12, "text-anchor": "middle", "font-weight": 700, text: "MEAN", "letter-spacing": "1.5" }));
  s.append(svg("line", { x1: W - meanW - 2, x2: W - meanW - 2, y1: headH - 4, y2: Hc - 2, stroke: "rgba(160,170,230,.14)" }));
  shots.forEach((sh, i) => {
    const y = headH + rowH * (i + 0.5);
    const lbl = svg("text", { x: labelW - 10, y: y + 4, "text-anchor": "end", class: "shot-lbl", text: sh });
    cellOf.set(lbl, { shot: sh, label: true });
    s.append(lbl);
    seeds.forEach((sd, j) => {
      const c = byKey.get(`${sh}\u0000${sd}`);
      const x = xOf(j);
      s.append(svg("circle", { cx: x, cy: y, r: 1.4, fill: "rgba(160,170,230,.22)" })); // matrix grid dot
      if (!c) {
        const m = svg("circle", { cx: x, cy: y, r: rMin + 1, fill: "none", stroke: "rgba(160,170,230,.35)", "stroke-dasharray": "2 2" });
        cellOf.set(m, { shot: sh, seed: sd, missing: true });
        s.append(m);
        return;
      }
      const t = tOf(c.value);
      const dot = svg("circle", { cx: x, cy: y, r: rad(c.value).toFixed(2), fill: rampColor(DOT_RAMP, t),
        filter: t > 0.8 ? glowUrl("soft") : null });
      cellOf.set(dot, c);
      s.append(dot);
    });
    const m = rowMeans[i];
    if (Number.isFinite(m)) {
      const t = tOf(m);
      const md = svg("rect", { x: xMean - rad(m), y: y - rad(m), width: 2 * rad(m), height: 2 * rad(m), rx: 3,
        fill: rampColor(DOT_RAMP, t), opacity: 0.95 });
      cellOf.set(md, { shot: sh, mean: m, n: seeds.filter((sd) => byKey.has(`${sh}\u0000${sd}`)).length });
      s.append(md);
    }
  });
  bindTip(s, (evt) => {
    const c = cellOf.get(evt.target);
    if (!c) return null;
    if (c.label) return { title: c.shot, rows: [] };
    if (c.missing) return { title: `${c.shot} · seed ${c.seed}`, rows: ["no scored run"] };
    if ("mean" in c) return { title: `${c.shot} · mean`, rows: [[env.metric || "score", fmtNum(c.mean, 3)], ["runs", fmtInt(c.n)]] };
    return { title: `${c.shot} · seed ${c.seed}`, rows: [[env.metric || "score", fmtNum(c.value, 3)], ["run", String(c.run ?? "—")]] };
  });

  const best = cells.reduce((a, b) => (b.value > a.value ? b : a));
  const missing = shots.length * seeds.length - byKey.size;
  const legend = el("div", { class: "dots-legend" },
    el("span", { class: "micro", text: `${env.metric || "score"} · size and colour` }),
    el("div", { class: "grad", style: `background:${cssRamp(DOT_RAMP)}` }),
    el("div", { class: "ends" }, el("span", { text: `${fmtNum(lo, 3)} low` }), el("span", { text: `high ${fmtNum(hi, 3)}` })),
    el("span", { text: "Bigger and lighter = higher. Lightness rises steadily along the ramp; dashed ring = no run." }));
  const facts = el("dl", { class: "dots-facts" },
    el("dt", { text: "Best run" }), el("dd", { title: String(best.run ?? ""), text: `${best.shot} · seed ${best.seed} · ${fmtNum(best.value, 3)}` }),
    el("dt", { text: "Mean" }), el("dd", { text: fmtNum(mean(cells.map((c) => c.value)), 3) }),
    el("dt", { text: "Runs" }), el("dd", { text: `${fmtInt(cells.length)} scored · ${fmtInt(missing)} missing` }));
  clear(body, el("div", { class: "dots-scroll" }, s), legend, facts);
  // Measured now that the labels are laid out: shorten in the middle so both ends of a name stay.
  for (const t of s.querySelectorAll("text.shot-lbl")) fitMiddle(t, labelW - 14);
  if (!state.firstPaint) s.classList.add("fade-in");
}

/** fitMiddle(textEl, maxW) shortens an SVG <text> with a middle ellipsis until it fits maxW px. */
function fitMiddle(t, maxW) {
  const full = t.textContent;
  if (!(t.getComputedTextLength() > maxW)) return; // also skips when not rendered (length 0)
  for (let keep = full.length - 1; keep > 2; keep--) {
    const head = Math.ceil(keep / 2);
    t.textContent = `${full.slice(0, head)}…${full.slice(full.length - (keep - head))}`;
    if (t.getComputedTextLength() <= maxW) return;
  }
}

// ---------------------------------------------------------------------------------------
// Hero C: mirrored bars

function renderBars() {
  const r = state.diverging;
  if (!r) return;
  clear(barsLegend);
  if (!handleResult(barsArea, r, { emptyTitle: `No ${state.out === "bench" ? "bench runs" : "playtest sessions"} in this range` })) return;
  const env = r.env;
  const series = (Array.isArray(env.series) ? env.series : []).filter((d) => d && (Number.isFinite(d.up) || Number.isFinite(d.down)));
  if (!series.length) { emptyState(barsArea, { title: "No outcomes", detail: env.note || "The route returned an empty series." }); return; }
  const ghostBy = new Map(((state.ghost && state.ghost.series) || []).map((d) => [String(d.label), d]));
  const up = (d) => (Number.isFinite(d.up) ? Math.max(0, d.up) : 0);
  const dn = (d) => (Number.isFinite(d.down) ? Math.max(0, d.down) : 0);
  let vmax = 0;
  for (const d of series) {
    vmax = Math.max(vmax, up(d), dn(d));
    const gd = ghostBy.get(String(d.label));
    if (gd) vmax = Math.max(vmax, up(gd), dn(gd));
  }
  if (vmax <= 0) vmax = 1;
  const labels = series.map((d) => String(d.label));
  // Real run names share long prefixes; drop it from the axis labels (the tooltip keeps the full name).
  const prefix = labels.some((l) => l.length > 16) ? commonPrefix(labels) : "";
  const shown = new Map(labels.map((l) => [l, trunc(shortLabel(l, prefix), 16)]));
  const box = barsArea.getBoundingClientRect();
  const W = Math.max(320, box.width);
  const longest = Math.max(...[...shown.values()].map((l) => l.length));
  const roughBand = (W - 60) / series.length;
  const rotate = longest * 6.6 > roughBand * 0.95;
  const bottom = rotate ? Math.min(90, 16 + longest * 5.2) : 26;
  const fr = { t: 14, r: 12, b: bottom, l: 52 };
  const height = Math.max(240, box.height);
  const ih = height - fr.t - fr.b;
  const s = svg("svg", { class: "viz-chart", viewBox: `0 0 ${W} ${height}`, width: W, height, role: "img",
    "aria-label": `${env.up_label || "up"} above and ${env.down_label || "down"} below the axis for ${series.length} items` });
  const defs = svg("defs");
  s.append(defs);
  const upG = makeGradient(defs, "dens-up", [[0, "#ff9ad0"], [0.55, "#e040fb"], [1, "#a63be8"]], { x2: 0, y2: 1 });
  const dnG = makeGradient(defs, "dens-dn", [[0, "#2563ff"], [1, "#38e1ff"]], { x2: 0, y2: 1 });
  const glow = makeGlow(defs, "dens-bar-glow", { blur: 5, opacity: 0.75 });
  const g = svg("g", { transform: `translate(${fr.l},${fr.t})` });
  s.append(g);
  const iw = W - fr.l - fr.r;
  const x = scaleBand(labels, [0, iw], { paddingInner: 0.28, paddingOuter: 0.2 });
  const y = scaleLinear([-vmax, vmax], [ih, 0], { nice: true });
  const y0 = y(0);
  // gridlines + mirrored tick labels
  const ticks = y.ticks(6);
  for (const t of ticks) {
    g.append(svg("line", { x1: 0, x2: iw, y1: y(t), y2: y(t), stroke: t === 0 ? "rgba(200,210,255,.35)" : "rgba(160,170,230,.07)" }));
    g.append(svg("text", { x: -8, y: y(t) + 4, "text-anchor": "end", text: fmtNum(Math.abs(t)) }));
  }
  let upTxt = `${String(env.up_label || "up").toUpperCase()} ▲`, dnTxt = `▼ ${String(env.down_label || "down").toUpperCase()}`;
  // Each rotated title has half the plot height; long route labels (e.g. bench) collide in the middle
  // and run into the panel header. The legend below always carries the full labels.
  const titleRoom = Math.min(y0, ih - y0) - 8;
  if (Math.max(upTxt.length, dnTxt.length) * 8.8 > titleRoom) { upTxt = "ABOVE ▲"; dnTxt = "▼ BELOW"; }
  g.append(svg("text", { x: 0, y: 0, transform: `translate(-34 ${(y0 / 2).toFixed(1)}) rotate(-90)`, "text-anchor": "middle",
    fill: "#ff9ad0", "font-weight": 700, "letter-spacing": "2.5", "font-size": 10, text: upTxt }));
  g.append(svg("text", { x: 0, y: 0, transform: `translate(-34 ${((y0 + ih) / 2).toFixed(1)}) rotate(-90)`, "text-anchor": "middle",
    fill: "#6fd8ff", "font-weight": 700, "letter-spacing": "2.5", "font-size": 10, text: dnTxt }));
  const bw = x.bandwidth();
  const inner = Math.max(2, Math.min(bw * 0.62, 26));
  const ghostLayer = svg("g", { class: "ghost" });
  const barLayer = svg("g", { filter: glow });
  const textLayer = svg("g");
  g.append(ghostLayer, barLayer, textLayer);
  const hitLayer = svg("g");
  g.append(hitLayer);
  const showVals = bw >= 22;
  series.forEach((d) => {
    const lb = String(d.label);
    const bx = x(lb), cxm = bx + bw / 2;
    const gd = ghostBy.get(lb);
    if (gd) {
      const gw = Math.min(bw, inner + 10);
      for (const [v, sign] of [[up(gd), -1], [dn(gd), 1]]) {
        const p = capBar(cxm - gw / 2, y0, y(-sign * v), gw);
        if (p) ghostLayer.append(svg("path", { d: p, fill: "rgba(200,210,255,.06)", stroke: "rgba(200,210,255,.30)", "stroke-dasharray": "3 3" }));
      }
    }
    const pu = capBar(cxm - inner / 2, y0 - 1.5, y(up(d)), inner);
    const pd = capBar(cxm - inner / 2, y0 + 1.5, y(-dn(d)), inner);
    if (pu) barLayer.append(svg("path", { d: pu, fill: upG }));
    if (pd) barLayer.append(svg("path", { d: pd, fill: dnG }));
    if (showVals) {
      if (up(d) > 0) textLayer.append(svg("text", { x: cxm, y: y(up(d)) - 6, "text-anchor": "middle", fill: "#ffd3ea", text: fmtNum(up(d)) }));
      if (dn(d) > 0) textLayer.append(svg("text", { x: cxm, y: y(-dn(d)) + 15, "text-anchor": "middle", fill: "#bfefff", text: fmtNum(dn(d)) }));
    }
    const lt = rotate
      ? svg("text", { x: cxm, y: ih + 12, "text-anchor": "end", transform: `rotate(-40 ${cxm} ${ih + 12})`, text: shown.get(lb) })
      : svg("text", { x: cxm, y: ih + 16, "text-anchor": "middle", text: shown.get(lb) });
    g.append(lt);
    const hit = svg("rect", { x: bx - (x.step() - bw) / 2, y: 0, width: x.step(), height: ih, fill: "transparent" });
    hit.addEventListener("mousemove", (evt) => {
      const rows = [[env.up_label || "up", fmtNum(up(d))], [env.down_label || "down", fmtNum(dn(d))], ["net", fmtSigned(up(d) - dn(d))]];
      if (gd) rows.push([state.ghost.label.replace(/^outline: /, "outline "), `${fmtNum(up(gd))} / ${fmtNum(dn(gd))}`]);
      showTip(evt, lb, rows);
    });
    hit.addEventListener("mouseleave", hideTip);
    hitLayer.append(hit);
  });
  clear(barsArea, s);
  if (!state.firstPaint) s.classList.add("fade-in");
  barsLegend.append(
    el("span", {}, el("i", { style: "background:linear-gradient(180deg,#ff9ad0,#a63be8)" }), el("span", { text: `${env.up_label || "up"} (above)` })),
    el("span", {}, el("i", { style: "background:linear-gradient(180deg,#2563ff,#38e1ff)" }), el("span", { text: `${env.down_label || "down"} (below)` })),
    state.ghost ? el("span", {}, el("i", { class: "ghost" }), el("span", { text: state.ghost.label })) : el("span", { class: "micro", text: getRange() === "all" && !isFixtures() ? "no outline: ALL is the widest range" : "" }),
    prefix ? el("span", { title: prefix, text: `labels drop the shared prefix ${prefix}` }) : null,
    el("span", { style: "margin-left:auto", class: "num",
      text: `totals ${fmtNum(sum(series.map(up)))} ${env.up_label || "up"} · ${fmtNum(sum(series.map(dn)))} ${env.down_label || "down"}` }));
}

// ---------------------------------------------------------------------------------------
// Bottom strip: figures bar chart + KPI tiles

function renderFigures() {
  const r = state.activity, g = state.grid;
  if (!r) return;
  clear(figProgress);
  if (!handleResult(figArea, r, { emptyTitle: "No activity in this range" })) return;
  if (!g || !g.days.length || !g.n) { emptyState(figArea, { title: "No activity in this range", detail: r.env.note || "" }); return; }
  const box = figArea.getBoundingClientRect();
  const W = Math.max(240, box.width), H = Math.max(80, box.height);
  const s = svg("svg", { class: "viz-chart", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": `Daily totals of ${g.kindLabel} over ${g.days.length} days` });
  const defs = svg("defs"); s.append(defs);
  const fillG = makeGradient(defs, "dens-fig", [[0, "#38e1ff"], [1, "#2563ff"]], { x2: 0, y2: 1 });
  const peakG = makeGradient(defs, "dens-fig-peak", [[0, "#fff3b0"], [1, "#ffb36b"]], { x2: 0, y2: 1 });
  const top = 16, bot = 18;
  const x = scaleBand(g.days, [0, W], { paddingInner: 0.35, paddingOuter: 0.1 });
  const vmax = Math.max(...g.totals, 1e-9);
  const y = scaleLinear([0, vmax], [H - bot, top]);
  const peakI = g.totals.indexOf(Math.max(...g.totals));
  const bw = Math.max(1, x.bandwidth());
  g.days.forEach((d, i) => {
    const v = g.totals[i];
    const bx = x(d);
    s.append(svg("rect", { x: bx, y: top, width: bw, height: H - bot - top, rx: Math.min(2, bw / 2), fill: "rgba(160,170,230,.05)" }));
    if (v > 0) {
      const yy = y(v);
      s.append(svg("rect", { x: bx, y: yy, width: bw, height: Math.max(1, H - bot - yy), rx: Math.min(2, bw / 2),
        fill: i === peakI ? peakG : fillG, opacity: i === peakI ? 1 : 0.85, filter: i === peakI ? glowUrl("soft") : null }));
    }
    const hit = svg("rect", { x: bx - (x.step() - bw) / 2, y: 0, width: x.step(), height: H, fill: "transparent" });
    hit.addEventListener("mousemove", (evt) => showTip(evt, dayLong(d), [[g.kindLabel, `${fmtNum(v)}${g.unit ? ` ${g.unit}` : ""}`]]));
    hit.addEventListener("mouseleave", hideTip);
    s.append(hit);
  });
  const px = x.center(g.days[peakI]);
  s.append(svg("text", { x: Math.min(W - 30, Math.max(30, px)), y: Math.max(11, y(g.totals[peakI]) - 5), "text-anchor": "middle", fill: "#ffd9a8", "font-weight": 700, text: fmtNum(g.totals[peakI]) }));
  s.append(svg("text", { x: 0, y: H - 3, "text-anchor": "start", text: dayShort(g.days[0]) }));
  s.append(svg("text", { x: W, y: H - 3, "text-anchor": "end", text: dayShort(g.days[g.days.length - 1]) }));
  clear(figArea, s);

  const active = g.totals.filter((v) => v > 0).length;
  const idle = g.days.length - active;
  const pa = (active / g.days.length) * 100;
  figProgress.append(
    el("div", { class: "track", role: "img", "aria-label": `active on ${active} of ${g.days.length} days` },
      el("i", { style: `width:${pa.toFixed(2)}%;background:linear-gradient(90deg,#2563ff,#38e1ff)` }),
      el("i", { style: `width:${(100 - pa).toFixed(2)}%;background:linear-gradient(90deg,#ff4d6d,#ff7ab8);opacity:.85` })),
    el("div", { class: "cap" },
      el("span", {}, el("b", { text: fmtInt(active) }), el("span", { text: ` active day${active === 1 ? "" : "s"} (blue)` })),
      el("span", {}, el("b", { text: fmtInt(idle) }), el("span", { text: ` idle (coral) · of ${fmtInt(g.days.length)}` }))));
}

function renderKpis() {
  const tiles = [];
  const g = state.grid;
  const actOk = state.activity && state.activity.ok && !state.activity.env.empty && g && g.n > 0;
  if (actOk) {
    const n = g.totals.length;
    const delta = n >= 14 ? sum(g.totals.slice(n - 7)) - sum(g.totals.slice(n - 14, n - 7)) : null;
    tiles.push({ kpi: { id: "act-total", label: `Total ${g.kindLabel}`, value: sum(g.totals), unit: g.unit || "", delta,
      caption: delta === null ? "under 14 days: no week-on-week change" : "last 7 days vs the 7 before", spark: g.totals }, accent: "blue" });
    const peakH = g.hours.indexOf(Math.max(...g.hours));
    tiles.push({ kpi: { id: "act-peak", label: "Peak hour", value: peakH, unit: "", delta: null,
      caption: `${fmtNum(g.hours[peakH])}${g.unit ? ` ${g.unit}` : ""} in that hour, all days`, spark: [] }, accent: "violet", bars: g.hours, valueText: `${hh(peakH)}:00` });
  }
  const sc = state.scores;
  if (sc && sc.ok && !sc.env.empty && Array.isArray(sc.env.cells) && sc.env.cells.some((c) => c && Number.isFinite(c.value))) {
    const cells = sc.env.cells.filter((c) => c && Number.isFinite(c.value));
    const shots = Array.isArray(sc.env.shots) ? sc.env.shots.map(String) : [];
    const perShot = shots.map((s) => mean(cells.filter((c) => String(c.shot) === s).map((c) => c.value)));
    tiles.push({ kpi: { id: "score-mean", label: `Mean ${sc.env.metric || "score"}`, value: mean(cells.map((c) => c.value)), unit: "", delta: null,
      caption: `${fmtInt(cells.length)} runs · bars = per-shot mean`, spark: [] }, accent: "coral", bars: perShot, valueText: fmtNum(mean(cells.map((c) => c.value)), 3) });
  }
  const dv = state.diverging;
  if (dv && dv.ok && !dv.env.empty && Array.isArray(dv.env.series) && dv.env.series.length) {
    const ser = dv.env.series;
    const net = sum(ser.map((d) => d.up)) - sum(ser.map((d) => d.down));
    let delta = null, caption = `${dv.env.up_label || "up"} − ${dv.env.down_label || "down"}, ${ser.length} items`;
    if (state.ghost && state.ghost.kind === "previous") {
      const gs = state.ghost.series;
      delta = net - (sum(gs.map((d) => d.up)) - sum(gs.map((d) => d.down)));
      caption = `vs ${String(dv.env.previous.range || "previous")}`;
    }
    tiles.push({ kpi: { id: "net", label: `Net ${state.out}`, value: net, unit: "", delta, caption, spark: [] }, accent: "mint",
      bars: ser.map((d) => (Number.isFinite(d.up) ? d.up : 0) - (Number.isFinite(d.down) ? d.down : 0)) });
  }
  if (!tiles.length) {
    const why = [state.activity, state.scores, state.diverging].filter(Boolean).map((r) => (r.ok ? r.env.note : r.error)).filter(Boolean)[0] || "";
    emptyState(kpiBox, { title: "No figures to show", detail: why });
    return;
  }
  const grid = el("div", { class: "viz-kpis" });
  for (const t of tiles) {
    const tile = kpiTile(t.kpi, { accent: t.accent });
    if (t.valueText) { const v = tile.querySelector(".value"); if (v) v.textContent = t.valueText; }
    if (t.bars && t.bars.length) {
      const mb = miniBars(t.bars, { accent: t.accent, label: `${t.kpi.label} breakdown`, highlightLast: false });
      const b = tile.querySelector(".body");
      if (mb && b) b.append(el("div", { class: "bars" }, mb));
    }
    grid.append(tile);
  }
  clear(kpiBox, grid);
}

// ---------------------------------------------------------------------------------------
// Resize and boot

onResize(hexArea, () => { if (state.grid) drawHex(); });
onResize(barsArea, () => { if (state.diverging) renderBars(); });
onResize(figArea, () => { if (state.activity) renderFigures(); });
let lastDotsW = 0;
onResize(dotsP.root, ({ width }) => {
  if (Math.abs(width - lastDotsW) < 1) return;
  lastDotsW = width;
  if (state.scores) renderDots();
});

try {
  syncZoomUi();
  await loadAll();
} catch (err) {
  // render code bugs should still leave an honest message and a ready page
  errorState(hexP.body, String(err && err.message ? err.message : err));
  console.error(err);
} finally {
  state.firstPaint = false;
  ready({
    page: "density",
    ok: Boolean(state.activity && state.activity.ok && state.scores && state.scores.ok && state.diverging && state.diverging.ok),
    reducedMotion: prefersReducedMotion(), motionMs: motionMs(),
  });
}
