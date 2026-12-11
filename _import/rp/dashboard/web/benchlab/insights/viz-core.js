// Insights visual kit (ES module, no build step, no chart library).
//
// Shared by the Insights pages under /benchlab/insights/. Everything here builds DOM with
// createElement / textContent: data values never go through innerHTML. Data comes from the
// control server's read-only /research/viz/<name> routes (bearer header added by the
// embedding Qt view) or, with ?fixtures=1 in the page URL, from ./fixtures/<name>.json.
// See README.md in this folder for every export, its signature and its return value.

const SVG_NS = "http://www.w3.org/2000/svg";

// ---------------------------------------------------------------------------------------
// DOM helpers

/** el(tag, attrs, ...children). tag "svg:rect" makes an SVG element. attrs: text -> textContent,
 *  class/style/any attr -> setAttribute, on<event> functions -> addEventListener. */
export function el(tag, attrs = {}, ...children) {
  const isSvg = tag.startsWith("svg:");
  const node = isSvg ? document.createElementNS(SVG_NS, tag.slice(4)) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else if (k === "text") node.textContent = String(v);
    else if (k === "dataset" && typeof v === "object") Object.assign(node.dataset, v);
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  append(node, children);
  return node;
}

/** svg(tag, attrs, ...children): el() for SVG without the "svg:" prefix. */
export function svg(tag, attrs = {}, ...children) {
  return el(`svg:${tag}`, attrs, ...children);
}

function append(node, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

/** clear(node, ...children): replace all children (text-safe). Returns node. */
export function clear(node, ...children) {
  node.replaceChildren();
  append(node, children);
  return node;
}

// ---------------------------------------------------------------------------------------
// Motion

const _rm = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion: reduce)") : null;
/** True when the user asked for reduced motion (OS setting or ?motion=0 in the URL). */
export function prefersReducedMotion() {
  return Boolean((_rm && _rm.matches) || new URLSearchParams(location.search).get("motion") === "0");
}
function syncMotionClass() {
  document.documentElement.classList.toggle("reduced-motion", prefersReducedMotion());
}
syncMotionClass();
if (_rm && _rm.addEventListener) _rm.addEventListener("change", syncMotionClass);

/** Transition duration in ms to use for JS-driven motion: 0 under reduced motion, capped at 400. */
export function motionMs(ms = 320) {
  return prefersReducedMotion() ? 0 : Math.min(400, Math.max(0, ms));
}

// ---------------------------------------------------------------------------------------
// Resize

/** onResize(node, fn, {debounce}) calls fn({width, height}) after the node's box changes
 *  (debounced, default 80ms) and once right away. Returns a disposer. */
export function onResize(node, fn, { debounce = 80 } = {}) {
  let t = 0, last = "";
  const run = () => {
    const r = node.getBoundingClientRect();
    const key = `${Math.round(r.width)}x${Math.round(r.height)}`;
    if (key === last) return;
    last = key;
    fn({ width: r.width, height: r.height });
  };
  run();
  if (typeof ResizeObserver !== "function") {
    const h = () => { clearTimeout(t); t = setTimeout(run, debounce); };
    window.addEventListener("resize", h);
    return () => window.removeEventListener("resize", h);
  }
  const ro = new ResizeObserver(() => { clearTimeout(t); t = setTimeout(run, debounce); });
  ro.observe(node);
  return () => { clearTimeout(t); ro.disconnect(); };
}

// ---------------------------------------------------------------------------------------
// Scales and ticks

function niceStep(span, count) {
  const raw = span / Math.max(1, count);
  const p = 10 ** Math.floor(Math.log10(raw));
  const m = raw / p;
  return (m >= 7.5 ? 10 : m >= 3.5 ? 5 : m >= 1.5 ? 2 : 1) * p;
}

/** niceTicks(lo, hi, count=5) -> round tick values covering [lo, hi]. */
export function niceTicks(lo, hi, count = 5) {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return [];
  if (lo === hi) return [lo];
  if (lo > hi) [lo, hi] = [hi, lo];
  const step = niceStep(hi - lo, count);
  const start = Math.ceil(lo / step - 1e-9) * step, out = [];
  for (let v = start; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

/** niceDomain([lo, hi], count=5) -> domain widened to round tick boundaries. */
export function niceDomain([lo, hi], count = 5) {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return [0, 1];
  if (lo === hi) return lo === 0 ? [0, 1] : [Math.min(0, lo), Math.max(0, hi)];
  const step = niceStep(Math.abs(hi - lo), count);
  return [Math.floor(lo / step) * step, Math.ceil(hi / step) * step];
}

/** extent(values) -> [min, max] of finite values, or [0, 1] when there are none. */
export function extent(values) {
  let lo = Infinity, hi = -Infinity;
  for (const v of values) if (Number.isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; }
  return lo === Infinity ? [0, 1] : [lo, hi];
}

function attachLinear(f, d0, d1, r0, r1, clamp) {
  f.domain = () => [d0, d1];
  f.range = () => [r0, r1];
  f.invert = (y) => d0 + ((y - r0) / ((r1 - r0) || 1)) * (d1 - d0);
  f.ticks = (n = 5) => niceTicks(Math.min(d0, d1), Math.max(d0, d1), n);
  f.clamp = clamp;
  return f;
}

/** scaleLinear([d0,d1], [r0,r1], {clamp, nice}) -> f(v); f.domain(), f.range(), f.invert(y), f.ticks(n). */
export function scaleLinear(domain, range, { clamp = false, nice = false } = {}) {
  let [d0, d1] = nice ? niceDomain(domain) : domain;
  const [r0, r1] = range;
  const k = (r1 - r0) / ((d1 - d0) || 1);
  const f = (v) => {
    let x = r0 + (v - d0) * k;
    if (clamp) x = Math.min(Math.max(x, Math.min(r0, r1)), Math.max(r0, r1));
    return x;
  };
  return attachLinear(f, d0, d1, r0, r1, clamp);
}

/** scaleSqrt([d0,d1], [r0,r1]) -> f(v) proportional to sqrt (use for bubble radius: area ~ value). */
export function scaleSqrt([d0, d1], [r0, r1]) {
  const s0 = Math.sqrt(Math.max(0, d0)), s1 = Math.sqrt(Math.max(0, d1));
  const k = (r1 - r0) / ((s1 - s0) || 1);
  const f = (v) => r0 + (Math.sqrt(Math.max(0, v)) - s0) * k;
  f.domain = () => [d0, d1];
  f.range = () => [r0, r1];
  f.ticks = (n = 4) => niceTicks(d0, d1, n);
  return f;
}

/** scaleLog([d0,d1], [r0,r1], {base=10}) -> f(v) for positive v (non-positive v clamps to d0).
 *  f.ticks() returns powers of the base inside the domain. */
export function scaleLog([d0, d1], [r0, r1], { base = 10 } = {}) {
  const lg = (v) => Math.log(Math.max(v, Number.MIN_VALUE)) / Math.log(base);
  const a = lg(Math.max(d0, 1e-12)), b = lg(Math.max(d1, 1e-12));
  const k = (r1 - r0) / ((b - a) || 1);
  const f = (v) => r0 + ((v > 0 ? lg(v) : a) - a) * k;
  f.domain = () => [d0, d1];
  f.range = () => [r0, r1];
  f.invert = (y) => base ** (a + (y - r0) / (k || 1));
  f.ticks = () => {
    const out = [];
    for (let e = Math.floor(Math.min(a, b)); e <= Math.ceil(Math.max(a, b)); e++) {
      const v = base ** e;
      if (v >= Math.min(d0, d1) - 1e-12 && v <= Math.max(d0, d1) + 1e-12) out.push(v);
    }
    return out;
  };
  return f;
}

/** scaleBand(keys, [r0,r1], {paddingInner=.2, paddingOuter=.1}) -> f(key) = band start or NaN;
 *  f.bandwidth(), f.step(), f.domain(), f.center(key). */
export function scaleBand(keys, [r0, r1], { paddingInner = 0.2, paddingOuter = 0.1 } = {}) {
  const n = keys.length;
  const index = new Map(keys.map((k, i) => [String(k), i]));
  const step = (r1 - r0) / Math.max(1, n - paddingInner + 2 * paddingOuter);
  const bw = step * (1 - paddingInner);
  const start = r0 + step * paddingOuter;
  const f = (k) => (index.has(String(k)) ? start + index.get(String(k)) * step : NaN);
  f.bandwidth = () => bw;
  f.step = () => step;
  f.domain = () => keys.slice();
  f.range = () => [r0, r1];
  f.center = (k) => f(k) + bw / 2;
  return f;
}

// ---------------------------------------------------------------------------------------
// Number formatting (en-US grouping; tabular figures come from CSS)

const _int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const _cache = new Map();
function nf(d) {
  if (!_cache.has(d)) _cache.set(d, new Intl.NumberFormat("en-US", { minimumFractionDigits: 0, maximumFractionDigits: d }));
  return _cache.get(d);
}
const DASH = "—";

/** fmtInt(v) -> "1,234" (rounded). Non-finite -> "—". */
export function fmtInt(v) { return Number.isFinite(v) ? _int.format(v) : DASH; }

/** fmtNum(v, digits?) -> grouped number; default digits: 0 when |v|>=100, 1 when >=10, else 2. */
export function fmtNum(v, digits) {
  if (!Number.isFinite(v)) return DASH;
  const a = Math.abs(v);
  const d = digits ?? (a >= 100 ? 0 : a >= 10 ? 1 : 2);
  return nf(d).format(v);
}

/** fmtCompact(v) -> "950", "12.3k", "4.5M", "1.2B". */
export function fmtCompact(v) {
  if (!Number.isFinite(v)) return DASH;
  const a = Math.abs(v);
  for (const [lim, suf] of [[1e9, "B"], [1e6, "M"], [1e3, "k"]]) {
    if (a >= lim) {
      const x = v / lim;
      return `${nf(Math.abs(x) >= 100 ? 0 : 1).format(x)}${suf}`;
    }
  }
  return fmtNum(v);
}

/** fmtPct(v, digits=1, {fraction=false}) -> "42.5%". v is already a percentage unless fraction:true (0..1). */
export function fmtPct(v, digits = 1, { fraction = false } = {}) {
  if (!Number.isFinite(v)) return DASH;
  return `${nf(digits).format(fraction ? v * 100 : v)}%`;
}

/** fmtValue(v, unit="") -> display text for a value in a unit: "%" -> fmtPct, big values compact
 *  (>= 100,000), otherwise fmtNum; other units are appended after a thin space. */
export function fmtValue(v, unit = "") {
  if (unit === "%") return fmtPct(v);
  const s = Math.abs(v) >= 1e5 ? fmtCompact(v) : fmtNum(v);
  return unit ? `${s} ${unit}` : s;
}

/** fmtSigned(v, unit="") -> "+12", "−3.5%", "0". Uses a real minus sign. */
export function fmtSigned(v, unit = "") {
  if (!Number.isFinite(v)) return DASH;
  const s = fmtValue(Math.abs(v), unit);
  return v > 0 ? `+${s}` : v < 0 ? `−${s}` : s;
}

// ---------------------------------------------------------------------------------------
// Colour: accents, gradients and glow <defs>

/** Accent gradients by name: [from, to]. */
export const ACCENTS = {
  violet: ["#8b5cf6", "#e040fb"],
  blue: ["#2563ff", "#38e1ff"],
  coral: ["#ff4d6d", "#ff7ab8"],
  amber: ["#ff8a3d", "#ffb36b"],
  mint: ["#22c3a6", "#5ef2b0"],
};
/** Order used to colour categorical series. */
export const ACCENT_ORDER = ["blue", "violet", "coral", "mint", "amber"];

/** accentName(i) -> accent name for series i (cycles ACCENT_ORDER). */
export function accentName(i) { return ACCENT_ORDER[((i % ACCENT_ORDER.length) + ACCENT_ORDER.length) % ACCENT_ORDER.length]; }
/** accentColor(nameOrIndex, end=1) -> solid hex (end 0 = gradient start, 1 = end). */
export function accentColor(n, end = 1) {
  const name = typeof n === "number" ? accentName(n) : n;
  return (ACCENTS[name] || ACCENTS.blue)[end ? 1 : 0];
}
/** gradUrl(name, dir="h") -> "url(#viz-g-h-<name>)"; dir "v" = vertical (top=end colour). */
export function gradUrl(name, dir = "h") { ensureDefs(); return `url(#viz-g-${dir}-${ACCENTS[name] ? name : "blue"})`; }
/** glowUrl(strength="soft"|"strong") -> "url(#viz-glow-<strength>)". */
export function glowUrl(strength = "soft") { ensureDefs(); return `url(#viz-glow-${strength === "strong" ? "strong" : "soft"})`; }
/** CSS gradient string for an accent (for HTML elements / --accent-grad). */
export function cssGradient(name, angle = 90) {
  const [a, b] = ACCENTS[name] || ACCENTS.blue;
  return `linear-gradient(${angle}deg, ${a}, ${b})`;
}

/** makeGradient(defs, id, stops, {x1,y1,x2,y2, units, radial}) appends a gradient to a <defs>.
 *  stops: [[offset 0..1, colour, opacity?]]. Returns "url(#id)". */
export function makeGradient(defs, id, stops, { x1 = 0, y1 = 0, x2 = 1, y2 = 0, units = "objectBoundingBox", radial = false } = {}) {
  const g = radial
    ? svg("radialGradient", { id, gradientUnits: units, cx: 0.5, cy: 0.5, r: 0.5 })
    : svg("linearGradient", { id, gradientUnits: units, x1, y1, x2, y2 });
  for (const [o, c, op] of stops) g.append(svg("stop", { offset: o, "stop-color": c, "stop-opacity": op ?? 1 }));
  defs.append(g);
  return `url(#${id})`;
}

/** makeGlow(defs, id, {blur=4, opacity=.9}) appends an feGaussianBlur glow filter (blurred copy
 *  under the source). Region is generous; zero-height marks still lose it (bbox rule): use a
 *  solid stroke without filter for flat lines. Returns "url(#id)". */
export function makeGlow(defs, id, { blur = 4, opacity = 0.9 } = {}) {
  const f = svg("filter", { id, x: "-50%", y: "-50%", width: "200%", height: "200%", "color-interpolation-filters": "sRGB" },
    svg("feGaussianBlur", { in: "SourceGraphic", stdDeviation: blur, result: "b" }),
    svg("feComponentTransfer", { in: "b", result: "bo" }, svg("feFuncA", { type: "linear", slope: opacity })),
    svg("feMerge", {}, svg("feMergeNode", { in: "bo" }), svg("feMergeNode", { in: "SourceGraphic" })));
  defs.append(f);
  return `url(#${id})`;
}

let _defs = null;
/** ensureDefs() -> the document-wide <defs> (in a 0x0 hidden svg, not display:none) holding
 *  viz-g-h-<accent>, viz-g-v-<accent>, viz-glow-soft, viz-glow-strong. Idempotent. */
export function ensureDefs() {
  if (_defs && _defs.isConnected) return _defs;
  const host = svg("svg", { class: "viz-defs", "aria-hidden": "true", focusable: "false", width: 0, height: 0 });
  _defs = svg("defs");
  host.append(_defs);
  for (const [name, [a, b]] of Object.entries(ACCENTS)) {
    makeGradient(_defs, `viz-g-h-${name}`, [[0, a], [1, b]]);
    makeGradient(_defs, `viz-g-v-${name}`, [[0, b], [1, a]], { x2: 0, y2: 1 });
    makeGradient(_defs, `viz-g-a-${name}`, [[0, b, 0.55], [1, a, 0]], { x2: 0, y2: 1 }); // area fill
  }
  makeGlow(_defs, "viz-glow-soft", { blur: 3, opacity: 0.8 });
  makeGlow(_defs, "viz-glow-strong", { blur: 7, opacity: 1 });
  (document.body || document.documentElement).prepend(host);
  return _defs;
}

// ---------------------------------------------------------------------------------------
// Tooltip (one per page)

let _tip = null;
function tipNode() {
  if (!_tip || !_tip.isConnected) {
    _tip = el("div", { class: "viz-tip", role: "tooltip" });
    document.body.append(_tip);
  }
  return _tip;
}

/** showTip(evt, title, rows=[]) shows the tooltip near the pointer. rows: strings or [label, value]. */
export function showTip(evt, title, rows = []) {
  const t = tipNode();
  clear(t, title ? el("div", { class: "t", text: title }) : null,
    rows.map((r) => el("div", { class: "r", text: Array.isArray(r) ? `${r[0]}: ${r[1]}` : r })));
  t.classList.add("on");
  const bw = t.offsetWidth || 200, bh = t.offsetHeight || 60;
  const x = Math.min(window.innerWidth - bw - 8, evt.clientX + 14);
  const y = Math.min(window.innerHeight - bh - 8, evt.clientY + 14);
  t.style.left = `${Math.max(4, x)}px`;
  t.style.top = `${Math.max(4, y)}px`;
}
/** hideTip() hides the tooltip. */
export function hideTip() { if (_tip) _tip.classList.remove("on"); }
/** bindTip(node, fn) shows fn(evt) -> {title, rows} on hover/move and hides on leave. Returns node. */
export function bindTip(node, fn) {
  node.addEventListener("mousemove", (evt) => { const r = fn(evt); if (r) showTip(evt, r.title, r.rows); else hideTip(); });
  node.addEventListener("mouseleave", hideTip);
  return node;
}

// ---------------------------------------------------------------------------------------
// URL state: fixtures mode and the remembered range (in the hash)

/** Valid range values, in pill order. */
export const RANGES = ["1w", "1m", "3m", "1y", "all"];

/** isFixtures() -> true when the page URL has ?fixtures=1 (offline: load ./fixtures/*.json). */
export function isFixtures() { return new URLSearchParams(location.search).get("fixtures") === "1"; }

function hashParams() { return new URLSearchParams(location.hash.replace(/^#/, "")); }

/** getHash(key) / setHash(key, value): small key=value store in location.hash (replaceState, no scroll). */
export function getHash(key) { return hashParams().get(key); }
export function setHash(key, value) {
  const p = hashParams();
  if (value === null || value === undefined || value === "") p.delete(key); else p.set(key, value);
  const h = p.toString();
  history.replaceState(history.state, "", `${location.pathname}${location.search}${h ? `#${h}` : ""}`);
}

/** getRange() -> range from #range=..., or "all". */
export function getRange() {
  const r = (getHash("range") || "").toLowerCase();
  return RANGES.includes(r) ? r : "all";
}

/** withState(href) -> href that keeps ?fixtures=1 and #range= of the current page. */
export function withState(href) {
  const u = new URL(href, location.href);
  if (isFixtures()) u.searchParams.set("fixtures", "1");
  const r = getRange();
  if (r !== "all") {
    const p = new URLSearchParams(u.hash.replace(/^#/, ""));
    p.set("range", r);
    u.hash = p.toString();
  }
  return u.origin === location.origin ? `${u.pathname}${u.search}${u.hash}` : u.href;
}

/** rangePills(parent, {value, onChange, label}) -> {node, get(), set(r)}. Renders 1W 1M 3M 1Y ALL,
 *  writes the choice to #range=, calls onChange(range) on user change and on hash change. */
export function rangePills(parent, { value = getRange(), onChange = () => {}, label = "Time range" } = {}) {
  let cur = RANGES.includes(value) ? value : "all";
  const node = el("div", { class: "viz-pills", role: "group", "aria-label": label });
  const btns = RANGES.map((r) => el("button", {
    type: "button", "data-range": r, "aria-pressed": String(r === cur), text: r.toUpperCase(),
    onclick: () => set(r, true),
  }));
  node.append(...btns);
  function set(r, emit = false) {
    if (!RANGES.includes(r) || r === cur) return;
    cur = r;
    for (const b of btns) b.setAttribute("aria-pressed", String(b.dataset.range === r));
    setHash("range", r === "all" ? null : r);
    if (emit) onChange(r);
  }
  window.addEventListener("hashchange", () => { const r = getRange(); if (r !== cur) set(r, true); });
  if (parent) parent.append(node);
  return { node, get: () => cur, set: (r) => set(r, false) };
}

// ---------------------------------------------------------------------------------------
// Data loader (contract envelope)

const ENVELOPE_KEYS = { name: "string", range: "string", source: "string", empty: "boolean", note: "string" };

/** checkEnvelope(obj) -> list of problems (empty list = valid envelope). */
export function checkEnvelope(obj) {
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) return ["response is not a JSON object"];
  const out = [];
  for (const [k, t] of Object.entries(ENVELOPE_KEYS)) if (typeof obj[k] !== t) out.push(`"${k}" missing or not a ${t}`);
  return out;
}

/** vizUrl(name, {range, kind}) -> the URL loadViz will fetch in the current mode. */
export function vizUrl(name, { range = getRange(), kind = null } = {}) {
  if (isFixtures()) return new URL(`./fixtures/${name}${kind ? `-${kind}` : ""}.json`, import.meta.url).href;
  const q = new URLSearchParams({ range });
  if (kind) q.set("kind", kind);
  return `/research/viz/${encodeURIComponent(name)}?${q}`;
}

/** loadViz(name, {range, kind, signal}) -> Promise<{ok, env, error, url, status, fixtures, range}>.
 *  Never throws: network errors, non-2xx, non-JSON and bad envelopes come back as ok:false with
 *  a readable error. env.empty:true is ok:true (render an empty state from env.note). */
export async function loadViz(name, { range = getRange(), kind = null, signal } = {}) {
  const fixtures = isFixtures();
  const url = vizUrl(name, { range, kind });
  const base = { ok: false, env: null, error: "", url, status: 0, fixtures, range, name, kind };
  let res;
  try {
    res = await fetch(url, { headers: { "Cache-Control": "no-store" }, signal });
  } catch (err) {
    if (err && err.name === "AbortError") return { ...base, error: "aborted" };
    return { ...base, error: `could not reach ${fixtures ? "fixture" : "control server"}: ${err && err.message ? err.message : err}` };
  }
  base.status = res.status;
  let body = null, text = "";
  try { text = await res.text(); body = JSON.parse(text); } catch { body = null; }
  if (!res.ok) {
    const why = res.status === 401 || res.status === 403 ? "not authorised (open this page from the dashboard)"
      : res.status === 404 ? (fixtures ? "no fixture file" : "route not found on this server") : res.statusText;
    const detail = body && typeof body.error === "string" ? `: ${body.error}` : "";
    return { ...base, error: `${res.status} ${why}${detail}` };
  }
  if (body === null) return { ...base, error: "response was not JSON" };
  const problems = checkEnvelope(body);
  if (problems.length) return { ...base, env: body, error: `bad envelope: ${problems.join("; ")}` };
  return { ...base, ok: true, env: body };
}

/** emptyState(container, {title, detail}) replaces container content with an honest empty state. */
export function emptyState(container, { title = "No data yet", detail = "" } = {}) {
  return clear(container, el("div", { class: "viz-empty", role: "status" },
    el("div", { class: "ring", "aria-hidden": "true" }), el("div", { class: "big", text: title }),
    detail ? el("div", { text: detail }) : null));
}
/** errorState(container, message) replaces container content with an error message. */
export function errorState(container, message) {
  return clear(container, el("div", { class: "viz-error", role: "alert" },
    el("div", { class: "big", text: "Could not load data" }), el("div", { text: message })));
}
/** loadingState(container, text="Loading…"). */
export function loadingState(container, text = "Loading…") {
  return clear(container, el("div", { class: "viz-loading", role: "status", text }));
}

/** handleResult(container, result, {emptyTitle}) -> true when result has data to render.
 *  Otherwise draws errorState (ok:false) or emptyState (env.empty, using env.note as detail). */
export function handleResult(container, result, { emptyTitle = "No data yet" } = {}) {
  if (!result.ok) { errorState(container, result.error); return false; }
  if (result.env.empty) { emptyState(container, { title: emptyTitle, detail: result.env.note || "" }); return false; }
  return true;
}

// ---------------------------------------------------------------------------------------
// Page shell

/** pageShell({micro, title, subtitle, watermark, left, right, nav, range, onRange, mount})
 *  -> {root, header, tools, left, hero, right, footer, pills, setSource(result|results), panel()}.
 *  nav: [{href, label, current}] (links keep ?fixtures=1 and #range). range:false hides pills. */
export function pageShell({
  micro = "INSIGHTS", title = "", subtitle = "", watermark = "", left = true, right = true,
  nav = [], range = true, onRange = () => {}, mount = document.body,
} = {}) {
  ensureDefs();
  const tools = el("div", { class: "tools" });
  const navEl = nav.length ? el("nav", { "aria-label": "Insights pages" },
    nav.map((n) => el("a", { href: withState(n.href), "aria-current": n.current ? "page" : null, text: n.label }))) : null;
  if (navEl) tools.append(navEl);
  const pills = range ? rangePills(tools, { onChange: (r) => { onRange(r); refreshNav(); } }) : null;
  const header = el("header", { class: "viz-header" },
    el("div", { class: "titles" }, el("span", { class: "micro", text: micro }), el("h1", { text: title }),
      subtitle ? el("span", { class: "sub", text: subtitle }) : null),
    tools);
  const leftCol = left ? el("aside", { class: "viz-col left" }) : null;
  const rightCol = right ? el("aside", { class: "viz-col right" }) : null;
  const hero = el("section", { class: "viz-hero" }, watermark ? el("div", { class: "viz-watermark", "aria-hidden": "true", text: watermark }) : null);
  const cls = ["viz-body", !left && right ? "no-left" : "", left && !right ? "no-right" : "", !left && !right ? "hero-only" : ""].filter(Boolean).join(" ");
  const body = el("main", { class: cls }, leftCol, hero, rightCol);
  const footer = el("footer", { class: "viz-footer" }, el("span", { class: "micro", text: "DATA" }), el("span", { text: "not loaded yet" }));
  const root = el("div", { class: "viz-page" }, header, body, footer);
  mount.append(root);

  function refreshNav() {
    if (!navEl) return;
    navEl.querySelectorAll("a").forEach((a, i) => a.setAttribute("href", withState(nav[i].href)));
  }

  /** setSource(result or [results]) writes source, range, note and mode into the footer. */
  function setSource(results) {
    const list = (Array.isArray(results) ? results : [results]).filter(Boolean);
    const parts = [el("span", { class: "micro", text: "DATA" })];
    for (const r of list) {
      const label = r.kind ? `${r.name}/${r.kind}` : r.name;
      if (!r.ok) { parts.push(el("span", { class: "err", text: `${label}: ${r.error}` })); continue; }
      parts.push(el("span", { text: `${label}:` }), el("span", { class: "src", text: r.env.source }));
      if (r.env.note) parts.push(el("span", { text: `· ${r.env.note}` }));
    }
    parts.push(el("span", { text: `· range ${(list[0] ? list[0].range : getRange()).toUpperCase()}` }));
    if (isFixtures()) parts.push(el("span", { class: "warn", text: "· offline fixtures (synthetic; range ignored)" }));
    clear(footer, parts);
  }

  return { root, header, tools, left: leftCol, hero, right: rightCol, footer, pills, setSource, panel: (parent, opts) => panel(parent, opts) };
}

/** panel(parent, {title, micro, aside, className}) -> {root, header, body}. Rounded glow panel. */
export function panel(parent, { title = "", micro = "", aside = "", className = "" } = {}) {
  const body = el("div", { class: "body" });
  const head = title || micro || aside
    ? el("header", {}, micro ? el("span", { class: "micro", text: micro }) : null, title ? el("h2", { text: title }) : null,
      aside ? el("span", { class: "aside", text: aside }) : null)
    : null;
  const root = el("section", { class: `viz-panel ${className}`.trim() }, head, body);
  if (parent) parent.append(root);
  return { root, header: head, body };
}

// ---------------------------------------------------------------------------------------
// Small marks: sparkline, mini bar strip, ring gauge

/** sparkline(values, {width=120, height=34, accent="violet", area=true, dot=true, glow=true})
 *  -> <svg> or null when fewer than 2 finite values. Stretches to its box (non-scaling stroke). */
export function sparkline(values, { width = 120, height = 34, accent = "violet", area = true, dot = true, glow = true, label = "" } = {}) {
  const v = (values || []).filter(Number.isFinite);
  if (v.length < 2) return null;
  const [lo, hi] = extent(v);
  const flat = lo === hi;
  const pad = 3;
  const x = scaleLinear([0, v.length - 1], [1, width - 1]);
  const y = flat ? () => height / 2 : scaleLinear([lo, hi], [height - pad, pad]);
  const pts = v.map((d, i) => [x(i), y(d)]);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
  const s = svg("svg", { class: "viz-spark", viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: "none",
    role: "img", "aria-label": label || `trend of ${v.length} points, last ${fmtNum(v[v.length - 1])}` });
  const c1 = (ACCENTS[accent] || ACCENTS.violet)[1];
  if (area && !flat) {
    s.append(svg("path", { class: "area", d: `${line}L${pts[pts.length - 1][0].toFixed(1)},${height}L${pts[0][0].toFixed(1)},${height}Z`,
      fill: `url(#viz-g-a-${ACCENTS[accent] ? accent : "violet"})` }));
  }
  s.append(svg("path", { class: "line", d: line, stroke: flat ? c1 : gradUrl(accent), "vector-effect": "non-scaling-stroke",
    filter: glow && !flat ? glowUrl("soft") : null }));
  if (dot) {
    const [lx, ly] = pts[pts.length - 1];
    // zero-length round-capped segment = a circle that survives preserveAspectRatio="none"
    s.append(svg("path", { d: `M${lx.toFixed(1)},${ly.toFixed(1)}l0,0`, stroke: c1, "stroke-width": 5, "stroke-linecap": "round",
      "vector-effect": "non-scaling-stroke" }));
  }
  return s;
}

/** miniBars(values, {width=120, height=34, accent="blue", gap=2, highlightLast=true, label})
 *  -> <svg> bar strip (zero baseline; negatives drawn down) or null when no finite values. */
export function miniBars(values, { width = 120, height = 34, accent = "blue", gap = 2, highlightLast = true, label = "" } = {}) {
  const v = (values || []).map((d) => (Number.isFinite(d) ? d : 0));
  if (!v.length) return null;
  const lo = Math.min(0, ...v), hi = Math.max(0, ...v);
  const y = scaleLinear([lo, hi === lo ? lo + 1 : hi], [height, 0]);
  const bw = Math.max(1, (width - gap * (v.length - 1)) / v.length);
  const s = svg("svg", { class: "viz-bars", viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: "none", role: "img",
    "aria-label": label || `${v.length} bars, last ${fmtNum(v[v.length - 1])}` });
  v.forEach((d, i) => {
    const y0 = y(0), y1 = y(d);
    const last = i === v.length - 1;
    s.append(svg("rect", { x: (i * (bw + gap)).toFixed(2), y: Math.min(y0, y1).toFixed(2), width: bw.toFixed(2),
      height: Math.max(d === 0 ? 0 : 1, Math.abs(y1 - y0)).toFixed(2), rx: Math.min(2, bw / 2),
      fill: gradUrl(accent, "v"), opacity: highlightLast && !last ? 0.45 : 1 }));
  });
  return s;
}

/** ringGauge({rings, size=168, thickness=9, gap=6, center, legend=true})
 *  rings: [{label, value, max=100, accent, display}] outermost first; center: {value, label} (strings).
 *  -> {node, svg, legend}. node is a wrapper div containing the gauge (and the legend if asked). */
export function ringGauge({ rings = [], size = 168, thickness = 9, gap = 6, center = null, legend = true, label = "" } = {}) {
  ensureDefs();
  const s = svg("svg", { width: size, height: size, viewBox: `0 0 ${size} ${size}`, role: "img",
    "aria-label": label || rings.map((r) => `${r.label} ${r.display ?? fmtNum(r.value)}`).join(", ") });
  const c = size / 2;
  rings.forEach((r, i) => {
    const rad = c - thickness / 2 - 4 - i * (thickness + gap);
    if (rad <= thickness) return;
    const circ = 2 * Math.PI * rad;
    const max = Number.isFinite(r.max) && r.max > 0 ? r.max : 100;
    const frac = Math.max(0, Math.min(1, (Number.isFinite(r.value) ? r.value : 0) / max));
    const name = r.accent || accentName(i);
    s.append(svg("circle", { class: "track", cx: c, cy: c, r: rad, "stroke-width": thickness }));
    if (frac > 0) {
      s.append(svg("circle", { class: "arc", cx: c, cy: c, r: rad, "stroke-width": thickness, stroke: gradUrl(name),
        "stroke-dasharray": circ.toFixed(2), "stroke-dashoffset": (circ * (1 - frac)).toFixed(2),
        transform: `rotate(-90 ${c} ${c})`, filter: glowUrl("soft") }));
    }
  });
  const wrap = el("div", { class: "viz-ring", style: `width:${size}px;height:${size}px` }, s);
  if (center) {
    wrap.append(el("div", { class: "center" }, el("span", { class: "v", text: center.value }),
      center.label ? el("span", { class: "l micro", text: center.label }) : null));
  }
  let leg = null;
  if (legend) {
    leg = el("ul", { class: "viz-ring-legend" }, rings.map((r, i) => el("li", {},
      el("span", { class: "sw", style: `background:${cssGradient(r.accent || accentName(i), 135)}` }),
      el("span", { text: r.label }), el("span", { class: "v", text: r.display ?? fmtNum(r.value) }))));
  }
  const node = leg ? el("div", { style: "display:flex;gap:20px;align-items:center;flex-wrap:wrap" }, wrap, leg) : wrap;
  return { node, svg: s, legend: leg };
}

// ---------------------------------------------------------------------------------------
// KPI tile and strip

/** kpiTile(kpi, {hero=false, accent, deltaText}) -> <section> tile.
 *  kpi: contract summary row {id, label, value, unit, delta|null, caption, spark:[...] , better?}.
 *  delta is shown as a signed value in the KPI's unit; null hides the triangle. Optional
 *  kpi.better = "down" flips the colours (fewer is better). */
export function kpiTile(kpi, { hero = false, accent = "violet", deltaText } = {}) {
  const unit = typeof kpi.unit === "string" ? kpi.unit : "";
  const valueTxt = unit === "%" ? fmtNum(kpi.value, 1) : Math.abs(kpi.value) >= 1e5 ? fmtCompact(kpi.value) : fmtNum(kpi.value);
  const unitTxt = unit === "%" ? "%" : unit;
  const { root, body } = panel(null, { micro: kpi.label, className: `viz-kpi${hero ? " hero" : ""}` });
  root.style.setProperty("--accent-grad", cssGradient(accent));
  root.dataset.kpi = kpi.id;
  body.append(el("div", { class: "value-row" }, el("span", { class: "value", text: valueTxt }),
    unitTxt ? el("span", { class: "unit", text: unitTxt }) : null));
  if (Number.isFinite(kpi.delta)) {
    const dir = kpi.delta > 0 ? "up" : kpi.delta < 0 ? "down" : "flat";
    const good = kpi.better === "down" ? (dir === "up" ? "down" : dir === "down" ? "up" : "flat") : dir;
    const tri = dir === "up" ? "▲" : dir === "down" ? "▼" : "◆";
    body.append(el("div", { class: "delta-row" },
      el("span", { class: `delta ${good}`, title: "change over the selected range" },
        el("span", { "aria-hidden": "true", text: tri }), el("span", { text: deltaText ?? (unit === "%" ? `${fmtSigned(kpi.delta)} pp` : fmtSigned(kpi.delta, unit)) })),
      kpi.caption ? el("span", { class: "caption", text: ` ${kpi.caption}` }) : null));
  } else if (kpi.caption) {
    body.append(el("div", { class: "caption", text: kpi.caption }));
  }
  const sp = sparkline(kpi.spark, { accent, label: `${kpi.label} trend` });
  if (sp) body.append(el("div", { class: "spark" }, sp));
  return root;
}

/** kpiStrip(parent, kpis, {heroId, accents}) -> grid element of kpiTile()s (accents cycle). */
export function kpiStrip(parent, kpis, { heroId = null, accents = ACCENT_ORDER } = {}) {
  const grid = el("div", { class: "viz-kpis" },
    (kpis || []).map((k, i) => kpiTile(k, { hero: k.id === heroId, accent: accents[i % accents.length] })));
  if (parent) parent.append(grid);
  return grid;
}

// ---------------------------------------------------------------------------------------
// Ranked list

/** rankedList(items, {format, limit, max, accent, rank=true, sparkKey="spark"}) -> <ol>.
 *  items: [{label, value, spark?, accent?, title?}] — sorted by value (desc) unless sort:false.
 *  Bars are value / max (max defaults to the largest |value|). */
export function rankedList(items, { format = fmtNum, limit = 10, max, accent = "blue", rank = true, sort = true, sparkKey = "spark" } = {}) {
  let rows = (items || []).filter((d) => Number.isFinite(d.value));
  if (sort) rows = rows.slice().sort((a, b) => b.value - a.value);
  rows = rows.slice(0, limit);
  const m = max ?? Math.max(1e-12, ...rows.map((d) => Math.abs(d.value)));
  return el("ol", { class: "viz-ranked" }, rows.map((d, i) => {
    const sp = d[sparkKey] ? sparkline(d[sparkKey], { width: 64, height: 18, accent: d.accent || accent, area: false, dot: false, glow: false }) : null;
    const pct = Math.max(0, Math.min(100, (Math.abs(d.value) / m) * 100));
    return el("li", { class: sp ? "has-spark" : null, title: d.title || null },
      el("span", { class: "rk", text: rank ? String(i + 1) : "" }),
      el("span", { class: "lb", text: d.label }),
      sp ? el("span", { class: "sp" }, sp) : null,
      el("span", { class: "v", text: format(d.value) }),
      el("span", { class: "bar" }, el("i", { style: `width:${pct.toFixed(1)}%;--accent-grad:${cssGradient(d.accent || accent)}` })));
  }));
}

// ---------------------------------------------------------------------------------------
// Chart frame and axes (for hero charts)

/** chartFrame(container, {margin, minHeight=240}) -> {svg, g, width, height, inner:{w,h}, margin}.
 *  Clears container and sizes an <svg class="viz-chart"> to it (viewBox in CSS pixels). */
export function chartFrame(container, { margin = { t: 12, r: 16, b: 28, l: 44 }, minHeight = 240 } = {}) {
  ensureDefs();
  const r = container.getBoundingClientRect();
  const width = Math.max(200, Math.round(r.width)), height = Math.max(minHeight, Math.round(r.height));
  const s = svg("svg", { class: "viz-chart", viewBox: `0 0 ${width} ${height}`, width, height });
  const g = svg("g", { transform: `translate(${margin.l},${margin.t})` });
  s.append(g);
  clear(container, s);
  return { svg: s, g, width, height, margin, inner: { w: width - margin.l - margin.r, h: height - margin.t - margin.b } };
}

/** axisBottom(g, scale, {y, ticks, format, grid}) draws x ticks/labels at y (scale.ticks or band domain). */
export function axisBottom(g, scale, { y = 0, ticks = 5, format = fmtNum, grid = 0 } = {}) {
  const ax = svg("g", { class: "axis x" });
  const band = typeof scale.bandwidth === "function";
  const vals = band ? scale.domain() : scale.ticks(ticks);
  for (const v of vals) {
    const x = band ? scale.center(v) : scale(v);
    if (grid) ax.append(svg("line", { class: "gridline", x1: x, x2: x, y1: y, y2: y - grid, stroke: "rgba(160,170,230,.08)" }));
    ax.append(svg("text", { x, y: y + 16, "text-anchor": "middle", text: band ? String(v) : format(v) }));
  }
  g.append(ax);
  return ax;
}

/** axisLeft(g, scale, {x, ticks, format, grid}) draws y ticks/labels at x; grid = width of gridlines. */
export function axisLeft(g, scale, { x = 0, ticks = 5, format = fmtNum, grid = 0 } = {}) {
  const ax = svg("g", { class: "axis y" });
  const band = typeof scale.bandwidth === "function";
  const vals = band ? scale.domain() : scale.ticks(ticks);
  for (const v of vals) {
    const y = band ? scale.center(v) : scale(v);
    if (grid) ax.append(svg("line", { x1: x, x2: x + grid, y1: y, y2: y, stroke: "rgba(160,170,230,.08)" }));
    ax.append(svg("text", { x: x - 8, y: y + 4, "text-anchor": "end", text: band ? String(v) : format(v) }));
  }
  g.append(ax);
  return ax;
}

// ---------------------------------------------------------------------------------------
// Readiness (for the embedding Qt view and screenshot tests)

/** commonPrefix(labels, {min=6}) -> leading text shared by every label, cut back to its last separator
 *  (_ - / . : space). "" when there are fewer than 2 labels, the prefix is shorter than `min`, or it
 *  would leave a label empty. Real run names often share long prefixes that end-ellipsis hides the rest of. */
export function commonPrefix(labels, { min = 6 } = {}) {
  const xs = (labels || []).map(String);
  if (xs.length < 2) return "";
  let p = xs[0];
  for (const s of xs) {
    let i = 0;
    while (i < p.length && i < s.length && p[i] === s[i]) i++;
    p = p.slice(0, i);
    if (!p) return "";
  }
  const cut = Math.max(...["_", "-", "/", ".", ":", " "].map((c) => p.lastIndexOf(c)));
  p = cut >= 0 ? p.slice(0, cut + 1) : "";
  return p.length >= min && xs.every((s) => s.length > p.length) ? p : "";
}

/** shortLabel(label, prefix) -> label without `prefix`, marked with a leading "…" (label as-is otherwise). */
export function shortLabel(label, prefix) {
  const s = String(label);
  return prefix && s.startsWith(prefix) ? `…${s.slice(prefix.length)}` : s;
}

/** ready(info) marks the page rendered: <html data-ready="1"> and window.vizReady = {...info, at}. */
export function ready(info = {}) {
  window.vizReady = Object.assign(window.vizReady || {}, info, { at: Date.now() });
  document.documentElement.dataset.ready = "1";
}
