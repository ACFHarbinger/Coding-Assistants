// Insights · Compare page.
//
// Hero A: radar of up to 3 runs across score metrics (/research/viz/radar).
// Hero B: packed bubbles of HPO studies or asset register groups (/research/viz/bubbles?kind=hpo|assets).
// Side columns: ring gauge (mean normalised score of the picked runs), runs ranked by composite with
// their normalised axis profile as a sparkline, a metric-by-metric table (deltas vs the first pick),
// and a bubble-group table with status mini-bars.
//
// Every number shown comes from the route payloads (or the committed synthetic fixtures with
// ?fixtures=1). DOM is built with el()/svg(); data values never go through innerHTML. No libraries.

import {
  pageShell, panel, loadViz, handleResult, emptyState, errorState, loadingState, ringGauge, rankedList,
  el, svg, clear, onResize, motionMs, fmtNum, fmtInt, fmtPct, getHash, setHash, getRange, bindTip,
  ACCENTS, gradUrl, glowUrl, cssGradient, makeGradient, makeGlow, ensureDefs, ready, commonPrefix, shortLabel,
} from "./viz-core.js";

// ---------------------------------------------------------------------------------------
// Visible error trap: any uncaught error shows up on the page (and so in headless screenshots).

const banner = el("div", { class: "cmp-banner" });
window.__cmpErrors = []; // read by headless checks
function showFatal(msg) {
  window.__cmpErrors.push(String(msg));
  if (!banner.isConnected) document.body.append(banner);
  banner.append(el("div", { class: "viz-error viz-panel", role: "alert" },
    el("div", { class: "big", text: "Page error" }), el("div", { text: String(msg) })));
}
window.addEventListener("error", (e) => showFatal(e.message || e.error || "unknown error"));
window.addEventListener("unhandledrejection", (e) => showFatal((e.reason && e.reason.message) || e.reason || "unhandled rejection"));

function safe(container, fn) {
  try { fn(); } catch (err) {
    console.error(err); // eslint-disable-line no-console
    window.__cmpErrors.push(`render: ${err && err.message ? err.message : err}`);
    errorState(container, `render failed: ${err && err.message ? err.message : err}`);
  }
}

// ---------------------------------------------------------------------------------------
// Local helpers (not in the kit)

/** Slots for picked radar series: accent for marks, a text colour that reads >= 4.5:1 on panels. */
const SLOTS = [
  { accent: "mint", text: "#5ef2b0" },
  { accent: "violet", text: "#c9b2ff" },
  { accent: "blue", text: "#5ad8ff" },
];
const MAX_PICK = SLOTS.length;
/** Bubble group accents, assigned by group total (largest first). */
const GROUP_ACCENTS = ["coral", "violet", "blue", "mint", "amber"];
/** Kit accents plus a neutral one for groups past the fifth (they share it; the legend says so). */
const PAL = { ...ACCENTS, slate: ["#5b6390", "#a3abd6"] };
function groupCss(name) { const [a, b] = PAL[name] || PAL.slate; return `linear-gradient(135deg, ${a}, ${b})`; }
const BG = "#0b0e26";

function hexRgb(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
function mix(a, b, t) {
  const x = hexRgb(a), y = hexRgb(b);
  return `#${x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
}
function trunc(s, n) { s = String(s ?? ""); return s.length > n ? `${s.slice(0, Math.max(1, n - 1))}…` : s; }
function prettyAxis(a) { return String(a).replace(/_/g, " "); }
/** Raw metric values: cosines and MMD sit in 0..1, so keep 3 decimals there. */
function fmtRaw(v) { return Number.isFinite(v) ? (Math.abs(v) < 1 ? v.toFixed(3) : fmtNum(v)) : "—"; }
function mean(vs) { const f = vs.filter(Number.isFinite); return f.length ? f.reduce((a, b) => a + b, 0) / f.length : NaN; }

/** Page-owned <defs> entries (radial bubble shading, extra glow), created once per id. */
function localDef(id, make) {
  const defs = ensureDefs();
  if (!document.getElementById(id)) make(defs);
  return `url(#${id})`;
}
function bubbleFill(accent) {
  const [a, b] = PAL[accent] || PAL.slate;
  return localDef(`cmp-rg-${accent}`, (defs) => {
    // Deep core (white label text stays readable) to a bright rim; highlight offset up-left.
    const g = svg("radialGradient", { id: `cmp-rg-${accent}`, cx: 0.5, cy: 0.5, r: 0.5, fx: 0.36, fy: 0.3 });
    for (const [o, c] of [[0, mix(a, BG, 0.55)], [0.55, mix(a, BG, 0.68)], [0.86, mix(a, BG, 0.4)], [1, b]]) {
      g.append(svg("stop", { offset: o, "stop-color": c }));
    }
    defs.append(g);
  });
}
function bubbleGlow() { return localDef("cmp-glow-bubble", (defs) => makeGlow(defs, "cmp-glow-bubble", { blur: 6, opacity: 0.55 })); }

// ---------------------------------------------------------------------------------------
// State

const state = {
  radar: null, // loadViz result
  bubbles: null,
  kind: getHash("kind") === "assets" ? "assets" : "hpo",
  picked: (getHash("series") || "").split(",").filter(Boolean),
  zoom: { k: 1, x: 0, y: 0 },
  animate: false, // entry animations only after the first paint, so load-time screenshots show final marks
};

// ---------------------------------------------------------------------------------------
// Shell

const shell = pageShell({
  micro: "CONTROL · INSIGHTS · COMPARE",
  title: "Compare",
  subtitle: "Benchmark runs across score metrics, and HPO studies or asset register groups by size.",
  watermark: "COMPARE",
  nav: [
    { href: "index.html", label: "Overview" },
    { href: "flow.html", label: "Flow" },
    { href: "density.html", label: "Density" },
    { href: "compare.html", label: "Compare", current: true },
  ],
  onRange: () => loadAll(),
});

// Hero: two panels in a container-query grid (side by side when the hero is wide enough).
const heroWrap = el("div", { class: "cmp-heroes" });
const heroGrid = el("div", { class: "cmp-grid" });
heroWrap.append(heroGrid);
shell.hero.append(heroWrap);

const radarPanel = panel(heroGrid, { micro: "RADAR", title: "Runs across score metrics", aside: "1 = best seen in range · ↓ lower raw is better", className: "cmp-hero-panel" });
const chipRow = el("div", { class: "cmp-row" }, el("span", { class: "micro", text: "SERIES" }));
const chips = el("div", { class: "cmp-chips", role: "group", "aria-label": `Pick up to ${MAX_PICK} runs` });
chipRow.append(chips);
const radarBox = el("div", { class: "cmp-chart" });
radarPanel.body.append(chipRow, radarBox);

const bubblePanel = panel(heroGrid, { micro: "BUBBLES", title: "", className: "cmp-hero-panel" });
const bubbleTitle = el("h2", { text: "" });
bubblePanel.header.insertBefore(bubbleTitle, bubblePanel.header.querySelector(".aside"));
const kindPills = el("div", { class: "viz-pills cmp-kind", role: "group", "aria-label": "Bubble data" },
  [["hpo", "HPO STUDIES"], ["assets", "ASSETS"]].map(([k, t]) => el("button", {
    type: "button", "data-kind": k, "aria-pressed": String(k === state.kind), text: t,
    onclick: () => setKind(k),
  })));
const zoomBox = el("div", { class: "cmp-zoom", role: "group", "aria-label": "Zoom" },
  el("button", { type: "button", title: "Zoom in", "aria-label": "Zoom in", text: "+", onclick: () => zoomBy(1.35) }),
  el("button", { type: "button", title: "Zoom out", "aria-label": "Zoom out", text: "−", onclick: () => zoomBy(1 / 1.35) }),
  el("button", { type: "button", title: "Reset zoom", "aria-label": "Reset zoom", text: "⟲", onclick: () => setZoom({ k: 1, x: 0, y: 0 }) }));
const bubbleTools = el("div", { class: "cmp-row" }, el("span", { class: "micro", text: "DATA" }), kindPills, zoomBox);
const bubbleBox = el("div", { class: "cmp-chart clip" });
const bubbleLegend = el("div", { class: "cmp-legend" });
bubblePanel.body.append(bubbleTools, bubbleBox, bubbleLegend);

const gaugePanel = panel(shell.left, { micro: "BALANCE", title: "Mean axis score" });
const rankPanel = panel(shell.left, { micro: "RANKED", title: "Runs by composite", aside: "line = axis profile", className: "cmp-rank" });
const tablePanel = panel(shell.right, { micro: "SUMMARY", title: "Metric by metric" });
const groupPanel = panel(shell.right, { micro: "GROUPS", title: "" });
const groupTitle = el("h2", { text: "" });
groupPanel.header.append(groupTitle);

function kindText() {
  return state.kind === "assets"
    ? { title: "Asset register by folder and tool", unit: "rows", group: "folder", status: ["licence recorded", "licence unknown"] }
    : { title: "HPO studies by trials", unit: "trials", group: "strategy", status: ["trials ok", "failed"] };
}

// ---------------------------------------------------------------------------------------
// Radar data helpers

function radarEnv() { return state.radar && state.radar.ok && !state.radar.env.empty ? state.radar.env : null; }
function radarSeries(env) {
  const n = env.axes.length;
  const list = (Array.isArray(env.series) ? env.series : []).filter((s) => s && Array.isArray(s.values) && s.values.length === n);
  // Real run names share long prefixes; an end-ellipsis would make every chip and row read the same.
  const prefix = list.some((s) => String(s.label).length > 16) ? commonPrefix(list.map((s) => s.label)) : "";
  return list.map((s) => ({ ...s, short: shortLabel(s.label, prefix), prefix }));
}
function syncPicked(series) {
  const ids = new Set(series.map((s) => String(s.id)));
  let p = state.picked.filter((id) => ids.has(id)).slice(0, MAX_PICK);
  if (!p.length) p = series.slice(0, Math.min(MAX_PICK, series.length)).map((s) => String(s.id));
  state.picked = p;
}
function pickedSeries(series) {
  return state.picked.map((id) => series.find((s) => String(s.id) === id)).filter(Boolean);
}
function togglePick(id) {
  const i = state.picked.indexOf(id);
  if (i >= 0) { if (state.picked.length > 1) state.picked.splice(i, 1); }
  else if (state.picked.length < MAX_PICK) state.picked.push(id);
  setHash("series", state.picked.join(","));
  renderRadarAll();
}

// ---------------------------------------------------------------------------------------
// Hero A: radar

function renderChips(series) {
  const prefix = series.length ? series[0].prefix : "";
  clear(chips, prefix ? el("span", { class: "cmp-prefix", title: prefix, text: `names drop the shared prefix ${prefix}` }) : null, series.map((s) => {
    const id = String(s.id);
    const slot = state.picked.indexOf(id);
    const on = slot >= 0;
    const full = !on && state.picked.length >= MAX_PICK;
    const c = on ? SLOTS[slot].text : null;
    return el("button", {
      type: "button", class: "cmp-chip", "aria-pressed": String(on), disabled: full,
      title: full ? `${s.label} (unpick one first: at most ${MAX_PICK})` : String(s.label),
      style: on ? `--chip-c:${c};--chip-glow:${c}55` : null,
      onclick: () => togglePick(id),
    }, el("span", { class: "dot", "aria-hidden": "true" }), el("span", { class: "lb", text: s.short }));
  }));
}

function drawRadar(env, picks) {
  const r = radarBox.getBoundingClientRect();
  const W = Math.max(280, Math.round(r.width)), H = Math.max(300, Math.round(r.height));
  const axes = env.axes;
  const n = axes.length;
  const inverted = new Set(Array.isArray(env.inverted) ? env.inverted : []);
  const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;
  const rawOf = (sr, i) => fmtRaw(Array.isArray(sr.raw) ? sr.raw[i] : NaN);
  const LH = 14, GAP = 14;
  // Label blocks: name (wrapped when long, "↓" when lower is better) and the raw value per pick.
  // Side labels stack the values (narrow); top/bottom labels put them on one row (short).
  const labels = axes.map((axis, i) => {
    const cos = Math.cos(ang(i)), sin = Math.sin(ang(i));
    const side = Math.abs(cos) > 0.3;
    const words = prettyAxis(axis).split(" ");
    const name = words.join(" ");
    const nameLines = name.length > 11 && words.length > 1 ? [words.slice(0, -1).join(" "), words[words.length - 1]] : [name];
    if (inverted.has(axis)) nameLines[nameLines.length - 1] += " ↓";
    const raws = picks.map((sr) => rawOf(sr, i));
    const valW = side ? Math.max(...raws.map((t) => t.length * 7.2), 0) : raws.join("   ").length * 7.2;
    const w = Math.max(...nameLines.map((t) => t.length * 7.6), valW);
    const h = (nameLines.length + (side ? raws.length : raws.length ? 1 : 0)) * LH;
    return { axis, cos, sin, side, nameLines, raws, w, h };
  });
  // Largest R that keeps every label block inside the box.
  let R = Math.min(W, H) / 2;
  for (const L of labels) {
    const ax = Math.abs(L.cos), ay = Math.abs(L.sin);
    const needX = L.side ? GAP + L.w : L.w / 2, needY = ay > 0.3 ? GAP + L.h : L.h / 2;
    if (ax > 1e-6) R = Math.min(R, (W / 2 - 6 - needX) / ax);
    if (ay > 1e-6) R = Math.min(R, (H / 2 - 6 - needY) / ay);
  }
  R = Math.max(60, R);
  const cx = W / 2, cy = H / 2;
  const pt = (i, v) => [cx + R * v * Math.cos(ang(i)), cy + R * v * Math.sin(ang(i))];

  const root = svg("svg", { class: "viz-chart", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": `Radar of ${picks.map((p) => p.label).join(", ")} across ${n} metrics; 1 = best seen in range` });

  // grid rings + spokes
  const grid = svg("g", { "aria-hidden": "true" });
  for (const k of [0.25, 0.5, 0.75, 1]) {
    grid.append(svg("polygon", { points: axes.map((_, i) => pt(i, k).map((v) => v.toFixed(1)).join(",")).join(" "),
      fill: k === 1 ? "rgba(139,92,246,.035)" : "none", stroke: `rgba(160,170,230,${k === 1 ? 0.22 : 0.1})`, "stroke-width": 1 }));
  }
  axes.forEach((_, i) => {
    const [x, y] = pt(i, 1);
    grid.append(svg("line", { x1: cx, y1: cy, x2: x.toFixed(1), y2: y.toFixed(1), stroke: "rgba(160,170,230,.1)" }));
  });
  for (const k of [0.5, 1]) grid.append(svg("text", { class: "ring-lbl", x: cx + 4, y: cy - R * k - 3, text: fmtNum(k, 1) }));
  root.append(grid);

  // polygons (back to front: last pick drawn first so the first pick is on top)
  const marks = svg("g", { class: state.animate && motionMs() ? "cmp-poly-anim" : null });
  picks.slice().reverse().forEach((s) => {
    const slot = state.picked.indexOf(String(s.id));
    const { accent } = SLOTS[slot];
    const [a, b] = ACCENTS[accent];
    const fid = `cmp-rf-${slot}`;
    const old = document.getElementById(fid);
    if (old) old.remove(); // centre/radius change with size: rebuild this one
    const fill = makeGradient(ensureDefs(), fid, [[0, a, 0.04], [0.6, a, 0.16], [1, b, 0.42]],
      { radial: true, units: "userSpaceOnUse" });
    const grad = document.getElementById(fid);
    grad.setAttribute("cx", cx); grad.setAttribute("cy", cy); grad.setAttribute("r", R);
    const vals = s.values.map((v) => (Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0));
    const pts = vals.map((v, i) => pt(i, v).map((q) => q.toFixed(1)).join(",")).join(" ");
    marks.append(svg("polygon", { points: pts, fill, stroke: "none" }));
    marks.append(svg("polygon", { points: pts, fill: "none", stroke: gradUrl(accent), "stroke-width": 2.2,
      "stroke-linejoin": "round", filter: glowUrl("soft") }));
  });
  root.append(marks);

  // vertex rings (on top), with tooltips
  picks.slice().reverse().forEach((s) => {
    const slot = state.picked.indexOf(String(s.id));
    const { accent } = SLOTS[slot];
    s.values.forEach((v, i) => {
      const vv = Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0;
      const [x, y] = pt(i, vv);
      const c = svg("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: 4.2, fill: "#0f1330", stroke: ACCENTS[accent][1],
        "stroke-width": 2, filter: glowUrl("soft"), tabindex: -1 });
      bindTip(c, () => ({ title: s.label, rows: [["metric", prettyAxis(axes[i])],
        ["raw", fmtRaw(Array.isArray(s.raw) ? s.raw[i] : NaN)], ["normalised", fmtNum(v, 3)]].concat(inverted.has(axes[i]) ? [["", "lower raw is better (flipped)"]] : []) }));
      root.append(c);
    });
  });

  // axis labels
  labels.forEach((L) => {
    const lx = cx + (R + GAP) * L.cos, ly = cy + (R + GAP) * L.sin;
    const anchor = L.cos > 0.3 ? "start" : L.cos < -0.3 ? "end" : "middle";
    const y0 = L.sin < -0.3 ? ly - L.h + LH - 2 : L.sin > 0.3 ? ly + 10 : ly - L.h / 2 + LH - 3;
    const x = lx.toFixed(1);
    const t = svg("text", { x, y: y0.toFixed(1), "text-anchor": anchor });
    L.nameLines.forEach((ln, j) => t.append(svg("tspan", { class: "ax-name", x, dy: j ? LH : 0, text: ln })));
    if (L.side) {
      L.raws.forEach((txt, j) => t.append(svg("tspan", { class: "ax-raw", x, dy: LH, fill: SLOTS[j].text, text: txt })));
    } else if (L.raws.length) {
      L.raws.forEach((txt, j) => t.append(svg("tspan", { class: "ax-raw", x: j ? null : x, dx: j ? 10 : null, dy: j ? 0 : LH,
        fill: SLOTS[j].text, text: txt })));
    }
    root.append(t);
  });
  clear(radarBox, root);
}

// ---------------------------------------------------------------------------------------
// Side: gauge, ranked list, metric table (all from the radar payload)

function renderGauge(env, picks) {
  const rings = picks.map((s) => {
    const slot = state.picked.indexOf(String(s.id));
    const m = mean(s.values);
    return { label: trunc(s.short, 24), value: m * 100, max: 100, accent: SLOTS[slot].accent, display: fmtPct(m * 100, 0) };
  });
  const top = rings.reduce((m, r) => (!m || r.value > m.value ? r : m), null);
  const g = ringGauge({ rings, size: 188, thickness: 9, gap: 5,
    center: { value: top ? top.display : "—", label: "TOP PICK" },
    label: `Mean normalised score: ${rings.map((r) => `${r.label} ${r.display}`).join(", ")}` });
  clear(gaugePanel.body, el("div", { class: "cmp-gauge" }, g.node,
    el("p", { class: "cap", text: `Mean of the ${env.axes.length} normalised axes. 100% = best seen in range on every axis.` })));
}

function renderRanked(env, series) {
  const ci = env.axes.indexOf("composite_score");
  const byComposite = ci >= 0;
  rankPanel.root.querySelector("h2").textContent = byComposite ? "Runs by composite" : "Runs by mean axis score";
  const items = series.map((s) => {
    const slot = state.picked.indexOf(String(s.id));
    const value = byComposite ? (Array.isArray(s.raw) ? s.raw[ci] : NaN) : mean(s.values);
    return { label: s.short, value, spark: s.values, accent: slot >= 0 ? SLOTS[slot].accent : "amber",
      title: `${s.label}: ${byComposite ? "composite_score" : "mean normalised"} ${fmtRaw(value)}` };
  });
  const list = rankedList(items, { format: fmtRaw, limit: 8 });
  clear(rankPanel.body, list.childElementCount ? list : emptyState(el("div"), { title: "No scores to rank" }));
}

function deltaCell(d, invertedAxis) {
  if (!Number.isFinite(d)) return el("td", { class: "d flat", text: "—" });
  const dir = d > 0 ? "up" : d < 0 ? "down" : "flat";
  const good = invertedAxis ? (dir === "up" ? "down" : dir === "down" ? "up" : "flat") : dir;
  const tri = dir === "up" ? "▲" : dir === "down" ? "▼" : "◆";
  const txt = `${d > 0 ? "+" : d < 0 ? "−" : ""}${fmtRaw(Math.abs(d))}`;
  return el("td", { class: `d ${good}`, title: invertedAxis ? "lower is better on this metric" : "higher is better on this metric" },
    el("span", { "aria-hidden": "true", text: `${tri} ` }), el("span", { text: txt }));
}

function renderTable(env, picks) {
  const inverted = new Set(Array.isArray(env.inverted) ? env.inverted : []);
  const [lead, ...rest] = picks;
  const head = el("tr", {}, el("th", { text: "metric" }),
    el("th", { title: lead.label }, el("span", { class: "sw", style: `background:${SLOTS[0].text}` }), "value"),
    rest.map((s, j) => el("th", { title: `${s.label} minus ${lead.label}` },
      el("span", { class: "sw", style: `background:${SLOTS[j + 1].text}` }), "Δ")));
  const rows = env.axes.map((axis, i) => {
    const lv = Array.isArray(lead.raw) ? lead.raw[i] : NaN;
    const bars = el("span", { class: "cmp-bars", "aria-hidden": "true" }, picks.map((s, j) => {
      const v = Number.isFinite(s.values[i]) ? Math.max(0, Math.min(1, s.values[i])) : 0;
      return el("i", { style: `width:${(v * 100).toFixed(1)}%;background:${cssGradient(SLOTS[j].accent)}` });
    }));
    return el("tr", { title: `${prettyAxis(axis)}: bars = normalised value per pick (1 = best seen)` },
      el("td", {}, el("span", { class: "nm wrap" }, prettyAxis(axis), inverted.has(axis) ? el("span", { class: "inv", text: "↓" }) : null), bars),
      el("td", { class: "v", text: fmtRaw(lv) }),
      rest.map((s) => deltaCell((Array.isArray(s.raw) ? s.raw[i] : NaN) - lv, inverted.has(axis))));
  });
  const restW = rest.length ? Math.floor(66 / (rest.length + 1)) : 30;
  const cols = el("colgroup", {}, el("col", { style: `width:${100 - restW * (rest.length + 1)}%` }),
    [lead, ...rest].map(() => el("col", { style: `width:${restW}%` })));
  clear(tablePanel.body,
    el("table", { class: "cmp-table" }, cols, el("thead", {}, head), el("tbody", {}, rows)),
    el("p", { class: "cmp-note", text: rest.length
      ? `Raw values for ${lead.label}; Δ = other pick minus it. Green = better (↓ marks lower-is-better metrics).`
      : `Raw values for ${lead.label}. Pick another run to see deltas.` }));
}

function renderRadarAll() {
  const r = state.radar;
  const ok = r && handleResult(radarBox, r, { emptyTitle: "No scored runs to compare" });
  if (!ok) {
    clear(chips);
    const why = r ? (r.ok ? r.env.note || "" : r.error) : "";
    for (const p of [gaugePanel, rankPanel, tablePanel]) emptyState(p.body, { title: "Nothing to compare", detail: why });
    return;
  }
  const env = r.env;
  if (!Array.isArray(env.axes) || env.axes.length < 3) {
    emptyState(radarBox, { title: "Too few metrics", detail: env.note || "the radar needs at least 3 axes" });
    for (const p of [gaugePanel, rankPanel, tablePanel]) emptyState(p.body, { title: "Nothing to compare", detail: env.note || "" });
    return;
  }
  const series = radarSeries(env);
  if (!series.length) {
    emptyState(radarBox, { title: "No runs in this range", detail: env.note || "" });
    return;
  }
  syncPicked(series);
  const picks = pickedSeries(series);
  safe(chips, () => renderChips(series));
  safe(radarBox, () => drawRadar(env, picks));
  safe(gaugePanel.body, () => renderGauge(env, picks));
  safe(rankPanel.body, () => renderRanked(env, series));
  safe(tablePanel.body, () => renderTable(env, picks));
}

// ---------------------------------------------------------------------------------------
// Hero B: packed bubbles

/** Deterministic circle packing. circles: [{r}] sorted by r desc. Each new circle is placed at
 *  the candidate tangent to one or two placed circles that overlaps nothing and lies closest to
 *  the origin. Returns [{x, y, r}] centred on the smallest enclosing box centre. */
export function packCircles(radii, pad = 0) {
  const out = [];
  const fits = (x, y, r) => out.every((c) => Math.hypot(c.x - x, c.y - y) >= c.r + r + pad - 1e-6);
  for (const r of radii) {
    if (!out.length) { out.push({ x: 0, y: 0, r }); continue; }
    let best = null;
    const consider = (x, y) => {
      const d = Math.hypot(x, y);
      if ((!best || d < best.d - 1e-9) && fits(x, y, r)) best = { x, y, d };
    };
    for (let i = 0; i < out.length; i++) {
      const a = out[i];
      // tangent to a alone, at 12 fixed angles (needed for the 2nd circle and as a fallback)
      for (let k = 0; k < 12; k++) {
        const t = (k * Math.PI) / 6;
        consider(a.x + (a.r + r + pad) * Math.cos(t), a.y + (a.r + r + pad) * Math.sin(t));
      }
      for (let j = i + 1; j < out.length; j++) {
        const b = out[j];
        const da = a.r + r + pad, db = b.r + r + pad;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
        if (d === 0 || d > da + db || d < Math.abs(da - db)) continue;
        const l = (da * da - db * db + d * d) / (2 * d);
        const h = Math.sqrt(Math.max(0, da * da - l * l));
        const mx = a.x + (l * dx) / d, my = a.y + (l * dy) / d;
        consider(mx + (h * dy) / d, my - (h * dx) / d);
        consider(mx - (h * dy) / d, my + (h * dx) / d);
      }
    }
    if (!best) { // cannot happen with the angle fallback, but never loop forever
      const far = Math.max(...out.map((c) => Math.hypot(c.x, c.y) + c.r));
      best = { x: far + r + pad, y: 0 };
    }
    out.push({ x: best.x, y: best.y, r });
  }
  if (out.length) { // recentre on the enclosing box
    const x0 = Math.min(...out.map((c) => c.x - c.r)), x1 = Math.max(...out.map((c) => c.x + c.r));
    const y0 = Math.min(...out.map((c) => c.y - c.r)), y1 = Math.max(...out.map((c) => c.y + c.r));
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    for (const c of out) { c.x -= mx; c.y -= my; }
  }
  return out;
}

const HEAD_MAX = 26; // circles packed inside the orbit ring; the rest become satellites
const SAT_MAX = 48;

function groupInfo(items) {
  const totals = new Map();
  for (const it of items) totals.set(it.group, (totals.get(it.group) || 0) + it.value);
  const order = [...totals.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
  const accent = new Map(order.map(([g], i) => [g, i < GROUP_ACCENTS.length ? GROUP_ACCENTS[i] : "slate"]));
  return { order, accent };
}

function bubbleItems(env) {
  return (Array.isArray(env.items) ? env.items : [])
    .filter((d) => d && Number.isFinite(d.value) && d.value >= 0)
    .map((d) => ({ ...d, group: d.group == null || d.group === "" ? "other" : String(d.group), label: String(d.label ?? d.id) }))
    .sort((a, b) => b.value - a.value || String(a.id).localeCompare(String(b.id)));
}

function extraRows(extra) {
  if (!extra || typeof extra !== "object") return [];
  const rows = [];
  for (const [k, v] of Object.entries(extra)) {
    if (typeof v === "number" && Number.isFinite(v)) rows.push([k.replace(/_/g, " "), fmtRaw(v)]);
    else if (typeof v === "string" && v) rows.push([k.replace(/_/g, " "), trunc(v, 40)]);
  }
  return rows.slice(0, 6);
}

let bubbleNodes = []; // [{g, rPx}] for zoom-dependent labels
let zoomG = null;

function drawBubbles(env) {
  const kt = kindText();
  const items = bubbleItems(env);
  const r = bubbleBox.getBoundingClientRect();
  const W = Math.max(280, Math.round(r.width)), H = Math.max(300, Math.round(r.height));
  const cx = W / 2, cy = H / 2;
  const positive = items.filter((d) => d.value > 0);
  const maxV = positive.length ? positive[0].value : 0;
  let head = positive.filter((d) => d.value >= maxV * 0.02).slice(0, HEAD_MAX);
  const headIds = new Set(head.map((d) => d.id));
  const tail = items.filter((d) => !headIds.has(d.id));
  const sats = tail.slice(0, SAT_MAX);
  const satR = sats.length ? 26 : 8;
  const orbitR = Math.max(60, Math.min(W, H) / 2 - satR - 8);
  const { order, accent } = groupInfo(items);

  const root = svg("svg", { class: "viz-chart cmp-pan", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": `${kt.title}: ${items.length} items, ${head.length} packed, ${tail.length} in the long tail` });
  zoomG = svg("g", { class: "cmp-zoomg" });
  root.append(zoomG);

  // orbit rings (decoration)
  const orbitGrad = localDef("cmp-orbit", (defs) => makeGradient(defs, "cmp-orbit",
    [[0, "#8b5cf6", 0.5], [0.5, "#38e1ff", 0.18], [1, "#e040fb", 0.5]], { x1: 0, y1: 0, x2: 1, y2: 1 }));
  zoomG.append(svg("circle", { cx, cy, r: orbitR, fill: "rgba(139,92,246,.03)", stroke: orbitGrad, "stroke-width": 1.4,
    filter: glowUrl("soft"), "aria-hidden": "true" }));
  if (sats.length) {
    zoomG.append(svg("circle", { cx, cy, r: orbitR + satR, fill: "none", stroke: "rgba(160,170,230,.12)",
      "stroke-dasharray": "2 5", "aria-hidden": "true" }));
  }

  bubbleNodes = [];
  const unit = kt.unit;
  const tip = (d) => () => ({ title: d.label, rows: [[kt.group, d.group], [unit, fmtInt(d.value)], ...extraRows(d.extra)] });
  const anim = state.animate && motionMs() > 0;

  if (head.length) {
    const raw = head.map((d) => Math.sqrt(d.value));
    const packed = packCircles(raw, raw[0] * 0.06);
    const enclose = Math.max(...packed.map((c) => Math.hypot(c.x, c.y) + c.r));
    const s = (orbitR * 0.94) / (enclose || 1);
    head.forEach((d, i) => {
      const c = packed[i];
      const x = cx + c.x * s, y = cy + c.y * s, rp = Math.max(2, c.r * s);
      const acc = accent.get(d.group);
      const g = svg("g", { class: anim ? "cmp-anim" : null, style: anim ? `animation-delay:${Math.min(240, i * 12)}ms` : null });
      g.append(svg("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: rp.toFixed(1), fill: bubbleFill(acc),
        stroke: PAL[acc][1], "stroke-opacity": 0.85, "stroke-width": 1.2, filter: rp > 6 ? bubbleGlow() : null }));
      const lbl = svg("g", { "pointer-events": "none" });
      const fs = Math.max(13, Math.min(26, rp / 2.6));
      lbl.append(svg("text", { class: "b-val", x: x.toFixed(1), y: (y + fs * 0.15).toFixed(1), "text-anchor": "middle",
        "font-size": fs.toFixed(1), text: fmtInt(d.value) }));
      lbl.append(svg("text", { class: "b-lbl", x: x.toFixed(1), y: (y + fs * 0.15 + 15).toFixed(1), "text-anchor": "middle",
        text: trunc(d.label, Math.max(4, Math.floor((rp * 1.7) / 6.6))) }));
      g.append(lbl);
      bindTip(g, tip(d));
      zoomG.append(g);
      bubbleNodes.push({ lbl, rp });
    });
  }

  // satellites: the long tail on an outer orbit, smallest marks, no labels
  if (sats.length) {
    const tailMax = Math.max(...sats.map((d) => d.value), 0);
    sats.forEach((d, i) => {
      const t = -Math.PI / 2 + ((i + 0.5) * 2 * Math.PI) / sats.length;
      const lane = sats.length > 28 && i % 2 ? 10 : 0;
      const x = cx + (orbitR + satR - lane) * Math.cos(t), y = cy + (orbitR + satR - lane) * Math.sin(t);
      const rp = d.value > 0 && tailMax > 0 ? 3 + 5 * Math.sqrt(d.value / tailMax) : 2.5;
      const acc = accent.get(d.group);
      const c = svg("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: rp.toFixed(1), class: anim ? "cmp-anim" : null,
        fill: d.value > 0 ? PAL[acc][1] : "none", "fill-opacity": 0.75, stroke: PAL[acc][1], "stroke-width": 1.2 });
      bindTip(c, tip(d));
      zoomG.append(c);
    });
  }
  if (tail.length > sats.length) {
    root.append(svg("text", { class: "more", x: W - 8, y: H - 8, "text-anchor": "end",
      text: `+${fmtInt(tail.length - sats.length)} more not drawn` }));
  }
  if (!head.length) {
    root.append(svg("text", { class: "more", x: cx, y: cy, "text-anchor": "middle", text: `every item has 0 ${unit}` }));
  }

  // drag to pan
  let drag = null;
  root.addEventListener("pointerdown", (e) => {
    drag = { x: e.clientX, y: e.clientY, z: { ...state.zoom } };
    root.setPointerCapture(e.pointerId);
    root.classList.add("drag"); zoomG.classList.add("drag");
  });
  root.addEventListener("pointermove", (e) => {
    if (!drag) return;
    setZoom({ k: drag.z.k, x: drag.z.x + (e.clientX - drag.x), y: drag.z.y + (e.clientY - drag.y) });
  });
  const end = () => { drag = null; root.classList.remove("drag"); if (zoomG) zoomG.classList.remove("drag"); };
  root.addEventListener("pointerup", end);
  root.addEventListener("pointercancel", end);

  clear(bubbleBox, root);
  bubbleBox.dataset.cx = cx; bubbleBox.dataset.cy = cy;
  applyZoom();

  // legend
  clear(bubbleLegend,
    order.map(([g, total]) => el("span", { title: `${g}: ${fmtInt(total)} ${unit}` },
      el("span", { class: "sw", style: `background:${groupCss(accent.get(g))}` }), `${g} `,
      el("span", { class: "m", text: fmtInt(total) }))),
    order.length > GROUP_ACCENTS.length ? el("span", { class: "m", text: `· groups after the ${GROUP_ACCENTS.length}th share grey` }) : null,
    el("span", { class: "m", text: `· ${head.length} packed, area = ${unit}` }),
    tail.length ? el("span", { class: "m", text: `· ${tail.length} long-tail dots on the outer orbit` }) : null);
}

function applyZoom() {
  if (!zoomG) return;
  const { k, x, y } = state.zoom;
  const cx = Number(bubbleBox.dataset.cx) || 0, cy = Number(bubbleBox.dataset.cy) || 0;
  zoomG.style.transformOrigin = `${cx}px ${cy}px`;
  zoomG.style.transform = `translate(${x}px, ${y}px) scale(${k})`;
  for (const b of bubbleNodes) b.lbl.style.display = b.rp * k >= 30 ? "" : "none";
}
function setZoom(z) {
  state.zoom = { k: Math.max(0.6, Math.min(4, z.k)), x: z.x, y: z.y };
  applyZoom();
}
function zoomBy(f) { setZoom({ ...state.zoom, k: state.zoom.k * f }); }

function renderGroups(env) {
  const kt = kindText();
  const items = bubbleItems(env);
  const { order, accent } = groupInfo(items);
  const bad = (d) => {
    const e = d.extra || {};
    const v = state.kind === "assets" ? e.licence_unknown : e.n_failed;
    return Number.isFinite(v) ? Math.max(0, Math.min(d.value, v)) : NaN;
  };
  const rows = order.map(([g, total]) => {
    const its = items.filter((d) => d.group === g);
    const badN = its.reduce((s, d) => s + (Number.isFinite(bad(d)) ? bad(d) : 0), 0);
    const known = its.some((d) => Number.isFinite(bad(d)));
    const okShare = total > 0 && known ? ((total - badN) / total) * 100 : NaN;
    const status = known && total > 0
      ? el("span", { class: "cmp-status", title: `${kt.status[0]} ${fmtInt(total - badN)} · ${kt.status[1]} ${fmtInt(badN)}` },
        el("i", { style: `width:${okShare.toFixed(1)}%;background:${cssGradient("mint")}` }),
        el("i", { style: `width:${(100 - okShare).toFixed(1)}%;background:${cssGradient("coral")}` }))
      : null;
    return el("tr", {},
      el("td", {}, el("span", { class: "nm" }, el("span", { class: "sw", style: `background:${groupCss(accent.get(g))}` }), g), status),
      el("td", { class: "v", text: fmtInt(its.length) }),
      el("td", { class: "v", text: fmtInt(total) }),
      el("td", { class: `d ${Number.isFinite(okShare) ? (badN > 0 ? "down" : "up") : "flat"}`,
        text: Number.isFinite(okShare) ? fmtPct(100 - okShare, 0) : "—" }));
  });
  groupTitle.textContent = state.kind === "assets" ? "By asset folder" : "By strategy";
  clear(groupPanel.body,
    el("table", { class: "cmp-table" },
      el("colgroup", {}, el("col", { style: "width:43%" }), el("col", { style: "width:17%" }), el("col", { style: "width:20%" }), el("col", { style: "width:20%" })),
      el("thead", {}, el("tr", {}, el("th", { text: kt.group }), el("th", { text: "items" }),
        el("th", { text: kt.unit }), el("th", { text: state.kind === "assets" ? "unk." : "failed", title: kt.status[1] }))),
      el("tbody", {}, rows)),
    el("p", { class: "cmp-note", text: `Bar: ${kt.status[0]} (mint) vs ${kt.status[1]} (coral), share of ${kt.unit}.` }));
}

function renderBubblesAll() {
  const kt = kindText();
  bubbleTitle.textContent = kt.title;
  const r = state.bubbles;
  const ok = r && handleResult(bubbleBox, r, { emptyTitle: state.kind === "assets" ? "No asset register rows" : "No HPO studies yet" });
  if (!ok) {
    clear(bubbleLegend);
    groupTitle.textContent = "";
    emptyState(groupPanel.body, { title: "No groups", detail: r ? (r.ok ? r.env.note || "" : r.error) : "" });
    return;
  }
  safe(bubbleBox, () => drawBubbles(r.env));
  safe(groupPanel.body, () => renderGroups(r.env));
}

// ---------------------------------------------------------------------------------------
// Loading

let radarSeq = 0, bubbleSeq = 0;
async function loadBubbles(range) {
  return loadViz("bubbles", { range, kind: state.kind });
}
async function loadAll() {
  const rs = ++radarSeq, bs = ++bubbleSeq;
  const range = getRange();
  loadingState(radarBox); loadingState(bubbleBox);
  const [ra, bu] = await Promise.all([loadViz("radar", { range }), loadBubbles(range)]);
  if (rs === radarSeq) { state.radar = ra; renderRadarAll(); }
  if (bs === bubbleSeq) { state.bubbles = bu; renderBubblesAll(); }
  shell.setSource([state.radar, state.bubbles].filter(Boolean));
}
async function setKind(k) {
  if (k === state.kind) return;
  state.kind = k;
  setHash("kind", k === "hpo" ? null : k);
  for (const b of kindPills.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.kind === k));
  setZoom({ k: 1, x: 0, y: 0 });
  const bs = ++bubbleSeq;
  loadingState(bubbleBox);
  const bu = await loadBubbles(getRange());
  if (bs !== bubbleSeq) return;
  state.bubbles = bu;
  shell.setSource([state.radar, bu].filter(Boolean));
  renderBubblesAll();
}

// Redraw the heroes when their boxes change size (data permitting).
onResize(radarBox, () => {
  const env = radarEnv();
  if (env && Array.isArray(env.axes) && env.axes.length >= 3 && radarSeries(env).length) {
    const picks = pickedSeries(radarSeries(env));
    if (picks.length) safe(radarBox, () => drawRadar(env, picks));
  }
}, { debounce: 120 });
onResize(bubbleBox, () => {
  const r = state.bubbles;
  if (r && r.ok && !r.env.empty) safe(bubbleBox, () => drawBubbles(r.env));
}, { debounce: 120 });

await loadAll();
state.animate = true;
ready({ page: "compare", ok: Boolean(state.radar && state.radar.ok && state.bubbles && state.bubbles.ok), kind: state.kind });
