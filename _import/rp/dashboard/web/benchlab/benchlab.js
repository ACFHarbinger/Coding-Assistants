// Bench Lab web panel: shared state, data access and small helpers (no build step).
//
// Data comes from the control server on the same origin (/research/bench/*, /research/runs*).
// Inside the dashboard the embedded view adds the overseer's bearer header; nothing here
// stores or asks for a token.
//
// Linking (after Coding-Assistants' Orion D8 plan): one store, every panel subscribes.
// hover = value + provenance, click = select (drill), shift-click = toggle in the
// cross-filter set. Panels never recolour data on age; the header shows "live · Ns".

export const store = (() => {
  const state = { selectedRun: null, hoverRun: null, selectedImage: null, hoverImage: null,
                  filterRuns: new Set(), kind: "all", trainingRun: null };
  const subs = new Set();
  return {
    get: () => state,
    set(patch) {
      Object.assign(state, patch);
      for (const fn of subs) {
        try { fn(state, patch); } catch (err) { console.error(err); }
      }
    },
    toggleFilter(run) {
      const next = new Set(state.filterRuns);
      next.has(run) ? next.delete(run) : next.add(run);
      this.set({ filterRuns: next });
    },
    subscribe(fn) { subs.add(fn); return () => subs.delete(fn); },
  };
})();

// The store on window, for the embedding Qt view's tests and for the devtools console.
window.benchlab = { store };

export async function api(path) {
  const res = await fetch(path, { headers: { "Cache-Control": "no-store" } });
  const ctype = res.headers.get("Content-Type") || "";
  const body = ctype.startsWith("application/json") ? await res.json() : await res.text();
  if (!res.ok) throw new Error(`${res.status} ${path}: ${(body && body.error) || body || res.statusText}`);
  return body;
}

export function el(tag, attrs = {}, ...children) {
  const node = tag.startsWith("svg:")
    ? document.createElementNS("http://www.w3.org/2000/svg", tag.slice(4))
    : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat()) if (c !== null && c !== undefined) node.append(c instanceof Node ? c : String(c));
  return node;
}

export const fmt = (v, d = 4) => (typeof v === "number" && Number.isFinite(v) ? v.toFixed(d) : "—");

// Okabe–Ito based categorical palette; colour carries data only (Orion MISTRAL-UI-1).
export const PALETTE = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7",
                        "#9AD0F5", "#FF8C94", "#B4E197", "#C3A6FF", "#FFD39A"];
const colourIndex = new Map();
export function colourFor(key) {
  if (!colourIndex.has(key)) colourIndex.set(key, PALETTE[colourIndex.size % PALETTE.length]);
  return colourIndex.get(key);
}

// Sequential scale (viridis-like stops) for metric values.
const VIRIDIS = [[68, 1, 84], [59, 82, 139], [33, 145, 140], [94, 201, 98], [253, 231, 37]];
export function seq(t) {
  t = Math.max(0, Math.min(1, Number.isFinite(t) ? t : 0));
  const f = t * (VIRIDIS.length - 1), i = Math.min(VIRIDIS.length - 2, Math.floor(f)), u = f - i;
  const c = VIRIDIS[i].map((a, k) => Math.round(a + u * (VIRIDIS[i + 1][k] - a)));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

export function extent(values) {
  let lo = Infinity, hi = -Infinity;
  for (const v of values) if (Number.isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  if (lo === Infinity) return [0, 1];
  if (lo === hi) return [lo - 0.5, hi + 0.5];
  return [lo, hi];
}

export function scale([d0, d1], [r0, r1]) {
  const k = (r1 - r0) / (d1 - d0 || 1);
  return (v) => r0 + (v - d0) * k;
}

export function ema(points, alpha) {
  if (!alpha) return points;
  let m = null;
  return points.map(([x, y]) => [x, (m = m === null ? y : alpha * m + (1 - alpha) * y)]);
}

// Panel-body cleanup registry: call disposeContainer(el) before re-rendering so store
// subscriptions and observers never accumulate across filter/poll updates.
const _disposers = new WeakMap();
export function disposeContainer(container) {
  const fns = _disposers.get(container);
  if (!fns) return;
  for (const fn of fns) {
    try { fn(); } catch (err) { console.error(err); }
  }
  _disposers.delete(container);
}
export function registerDisposer(container, fn) {
  if (!container || typeof fn !== "function") return;
  let fns = _disposers.get(container);
  if (!fns) { fns = []; _disposers.set(container, fns); }
  fns.push(fn);
}

// One visibility-aware 1s ticker shared by every panel's live age label.
const _ageTickers = new Set();
setInterval(() => {
  if (document.visibilityState === "hidden") return;
  for (const fn of _ageTickers) fn();
}, 1000);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "hidden") for (const fn of _ageTickers) fn();
});

// A panel: header (title, provenance, live age), body. Returns {root, body, setStatus, touch}.
export function panel(parent, title, { id, note, span = 1, rows = 1 } = {}) {
  const age = el("span", { class: "age", title: "time since this panel's data was fetched" });
  const status = el("span", { class: "status" });
  const body = el("div", { class: "body" });
  const root = el("section", { class: "panel", id, style: `grid-column: span ${span}; grid-row: span ${rows}` },
    el("header", {}, el("h2", { text: title }), note ? el("span", { class: "note", text: note }) : null, status, age),
    body);
  parent.append(root);
  let fetched = null, interval = 0;
  const tick = () => {
    if (fetched === null) { age.textContent = ""; return; }
    const s = Math.round((Date.now() - fetched) / 1000);
    age.textContent = `live · ${s}s`;
    age.classList.toggle("stale", interval > 0 && s * 1000 > 2 * interval);
  };
  _ageTickers.add(tick);
  return {
    root, body,
    setStatus(text, level = "") { status.textContent = text || ""; status.className = `status ${level}`; },
    touch(pollMs = 0) { fetched = Date.now(); interval = pollMs; tick(); },
  };
}

// Show a hover card (value + provenance) near the mouse.
const tip = el("div", { class: "tip", hidden: true });
document.addEventListener("DOMContentLoaded", () => document.body.append(tip));
export function showTip(evt, lines) {
  tip.replaceChildren(...lines.map((l) => el("div", { text: l })));
  tip.hidden = false;
  const x = Math.min(window.innerWidth - 260, evt.clientX + 14), y = Math.min(window.innerHeight - 120, evt.clientY + 12);
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}
export function hideTip() { tip.hidden = true; }

// Visible-only work: callbacks pause while the page is hidden (D6: no hidden render loops).
export function whenVisible(fn) {
  return (...args) => (document.visibilityState === "hidden" ? undefined : fn(...args));
}

// Report readiness for the embedding Qt view and for tests (window.benchlabReady).
export function ready(info) {
  window.benchlabReady = Object.assign(window.benchlabReady || {}, info, { at: Date.now() });
  document.documentElement.dataset.ready = "1";
}
