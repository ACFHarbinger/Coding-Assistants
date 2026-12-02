// Flow page: Sankey of task/asset flows, radial agent-bus network, state-machine graph.
// Hand-written SVG on top of the Insights kit (viz-core.js). No chart library.
// Every number drawn comes from /research/viz/{summary,flows,network,machines} or, with
// ?fixtures=1, from the synthetic files in ./fixtures/. Text goes in via textContent only.

import {
  pageShell, panel, loadViz, handleResult, emptyState, loadingState, kpiTile, rankedList, ringGauge,
  el, svg, clear, onResize, getHash, setHash, bindTip, hideTip, fmtInt, fmtPct,
  accentName, accentColor, ACCENTS, makeGradient, ensureDefs, ready,
} from "./viz-core.js";

const VIEWS = [
  { id: "sankey", label: "Flows" },
  { id: "network", label: "Network" },
  { id: "machines", label: "Machines" },
];
const KINDS = ["tasks", "assets"];

// ---------------------------------------------------------------------------------------
// Local helpers (not in the kit)

let gradSeq = 0;
/** Colour along the Sankey: electric blue -> coral -> violet as t goes 0..1. */
const RAMP = [[0, [56, 160, 255]], [0.5, [255, 77, 109]], [1, [180, 108, 255]]];
function rampColor(t) {
  const x = Math.max(0, Math.min(1, Number.isFinite(t) ? t : 0));
  for (let i = 1; i < RAMP.length; i++) {
    const [t1, c1] = RAMP[i];
    const [t0, c0] = RAMP[i - 1];
    if (x <= t1) {
      const f = (x - t0) / (t1 - t0 || 1);
      const c = c0.map((v, k) => Math.round(v + (c1[k] - v) * f));
      return `rgb(${c[0]},${c[1]},${c[2]})`;
    }
  }
  const c = RAMP[RAMP.length - 1][1];
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

/** A per-chart <defs> holding userSpaceOnUse gradients (they survive zero-height bboxes) and
 *  a userSpaceOnUse glow filter (the kit's bbox-relative glow vanishes on straight lines). */
function chartDefs(root, w, h) {
  const defs = svg("defs");
  root.append(defs);
  const glowId = `flow-glow-${++gradSeq}`;
  defs.append(svg("filter", { id: glowId, filterUnits: "userSpaceOnUse", x: -40, y: -40, width: w + 80, height: h + 80,
    "color-interpolation-filters": "sRGB" },
  svg("feGaussianBlur", { in: "SourceGraphic", stdDeviation: 4, result: "b" }),
  svg("feComponentTransfer", { in: "b", result: "bo" }, svg("feFuncA", { type: "linear", slope: 0.85 })),
  svg("feMerge", {}, svg("feMergeNode", { in: "bo" }), svg("feMergeNode", { in: "SourceGraphic" }))));
  return {
    defs,
    glow: `url(#${glowId})`,
    line(x1, y1, x2, y2, c1, c2, o1 = 1, o2 = 1) {
      return makeGradient(defs, `flow-g-${++gradSeq}`, [[0, c1, o1], [1, c2, o2]], { units: "userSpaceOnUse", x1, y1, x2, y2 });
    },
    radial(c, o = 0.55) {
      const id = `flow-r-${++gradSeq}`;
      defs.append(svg("radialGradient", { id, cx: 0.5, cy: 0.5, r: 0.5 },
        svg("stop", { offset: 0, "stop-color": c, "stop-opacity": o }),
        svg("stop", { offset: 0.55, "stop-color": c, "stop-opacity": o * 0.45 }),
        svg("stop", { offset: 1, "stop-color": c, "stop-opacity": 0 })));
      return `url(#${id})`;
    },
  };
}

function stageSvg(stage) {
  const r = stage.getBoundingClientRect();
  const w = Math.max(320, Math.round(r.width)), h = Math.max(320, Math.round(r.height));
  const s = svg("svg", { class: "flow-svg", viewBox: `0 0 ${w} ${h}`, width: w, height: h, role: "img" });
  clear(stage, s);
  return { s, w, h };
}

/** Rough text fit: SVG has no ellipsis. ~6.4px per char at 11-12px system-ui. */
function fit(text, px, perChar = 6.4) {
  const s = String(text ?? "");
  const n = Math.max(3, Math.floor(px / perChar));
  return s.length > n ? `${s.slice(0, n - 1)}…` : s;
}
const num = (v) => (Number.isFinite(v) ? v : 0);
const pretty = (s) => String(s ?? "").replace(/_/g, " ");

function pillGroup(label, items, current, onPick, cls = "") {
  const node = el("div", { class: `viz-pills ${cls}`.trim(), role: "group", "aria-label": label });
  const btns = items.map((it) => el("button", {
    type: "button", "aria-pressed": String(it.id === current), text: it.label, dataset: { id: it.id },
    onclick: () => { set(it.id); onPick(it.id); },
  }));
  node.append(...btns);
  function set(id) { for (const b of btns) b.setAttribute("aria-pressed", String(b.dataset.id === id)); }
  return { node, set };
}

// ---------------------------------------------------------------------------------------
// State

const state = {
  view: VIEWS.some((v) => v.id === getHash("view")) ? getHash("view") : "sankey",
  kind: KINDS.includes(getHash("kind")) ? getHash("kind") : "tasks",
  machine: getHash("machine") || "",
};
let gen = 0;
let ctrl = null;
const results = { summary: null, main: null };

// ---------------------------------------------------------------------------------------
// Shell

const shell = pageShell({
  micro: "INSIGHTS · FLOW",
  title: "Flow",
  subtitle: "How work moves through the board, who talks on the agent bus, and the state machines behind runs.",
  watermark: "FLOW",
  left: true,
  right: true,
  nav: [
    { href: "index.html", label: "Overview" },
    { href: "flow.html", label: "Flow", current: true },
    { href: "density.html", label: "Density" },
    { href: "compare.html", label: "Compare" },
  ],
  onRange: () => load(),
});
shell.root.querySelector(".viz-body").classList.add("flow-body");
shell.left.classList.add("flow-left");

const hero = panel(shell.hero, { micro: "TIMELINE OF STATES", title: "Flows", className: "flow-hero" });
const tabs = pillGroup("View", VIEWS, state.view, (v) => { state.view = v; setHash("view", v === "sankey" ? null : v); load(); }, "flow-tabs");
const kindPills = pillGroup("Flow kind", KINDS.map((k) => ({ id: k, label: k.toUpperCase() })), state.kind,
  (k) => { state.kind = k; setHash("kind", k === "tasks" ? null : k); load(); }, "flow-sub");
const machineHost = el("div", { class: "viz-pills flow-sub", role: "group", "aria-label": "Machine" });
hero.header.append(el("div", { class: "ctl" }, kindPills.node, machineHost, tabs.node));
const headline = el("div", { class: "flow-headline" });
const stage = el("div", { class: "flow-stage" });
hero.body.append(headline, stage);
hero.body.style.display = "flex";
hero.body.style.flexDirection = "column";
hero.body.style.gap = "8px";

window.addEventListener("hashchange", () => {
  const v = getHash("view") || "sankey";
  const k = getHash("kind") || "tasks";
  const m = getHash("machine") || "";
  if (v !== state.view || k !== state.kind || m !== state.machine) {
    if (VIEWS.some((x) => x.id === v)) state.view = v;
    if (KINDS.includes(k)) state.kind = k;
    state.machine = m;
    load();
  }
});

// ---------------------------------------------------------------------------------------
// Load

async function load() {
  const my = ++gen;
  if (ctrl) ctrl.abort();
  ctrl = new AbortController();
  const { signal } = ctrl;
  tabs.set(state.view);
  kindPills.set(state.kind);
  kindPills.node.hidden = state.view !== "sankey";
  machineHost.hidden = state.view !== "machines";
  const title = VIEWS.find((v) => v.id === state.view).label;
  hero.header.querySelector("h2").textContent = state.view === "sankey" ? `Flows · ${state.kind}` : title;
  hero.header.querySelector(".micro").textContent = state.view === "sankey" ? "STATE FLOW" : state.view === "network" ? "AGENT BUS" : "STATE MACHINES";
  clear(headline);
  loadingState(stage);

  const name = state.view === "sankey" ? "flows" : state.view;
  const kind = state.view === "sankey" ? state.kind : null;
  const [sum, main] = await Promise.all([loadViz("summary", { signal }), loadViz(name, { kind, signal })]);
  if (my !== gen) return false;
  results.summary = sum;
  results.main = main;
  shell.setSource([main, sum]);
  renderLeft(sum);
  renderMain(main);
  return true;
}

function renderLeft(r) {
  clear(shell.left);
  const p = panel(shell.left, { micro: "KEY FIGURES", title: "Activity" });
  if (!handleResult(p.body, r, { emptyTitle: "No activity in this range yet" })) return;
  const kpis = (Array.isArray(r.env.kpis) ? r.env.kpis : []).filter((k) => k && Number.isFinite(k.value));
  if (!kpis.length) { emptyState(p.body, { title: "Summary has no KPIs", detail: r.env.note || "" }); return; }
  // The KPI closest to the current view leads; the rest follow in route order.
  const lead = { sankey: state.kind === "tasks" ? "open_tasks" : null, network: "bus_posts", machines: "bench_runs" }[state.view];
  const order = kpis.slice().sort((a, b) => (b.id === lead) - (a.id === lead));
  p.root.remove();
  order.slice(0, 4).forEach((k, i) => shell.left.append(kpiTile(k, { hero: i === 0, accent: ["blue", "violet", "coral", "mint"][i] })));
}

let disposeResize = null;
function renderMain(r) {
  if (disposeResize) { disposeResize(); disposeResize = null; }
  clear(shell.right);
  if (!handleResult(stage, r, { emptyTitle: emptyTitleFor() })) {
    const why = r.ok ? r.env.note || "" : r.error;
    emptyState(panel(shell.right, { micro: "RANKED", title: "Nothing to rank" }).body, { title: "No data", detail: why });
    if (state.view === "machines") clear(machineHost);
    return;
  }
  const draw = { sankey: drawSankey, network: drawNetwork, machines: drawMachines }[state.view];
  const side = draw(r.env, null);
  if (side === false) return; // drew its own empty state
  disposeResize = onResize(stage, () => draw(r.env, stage));
}

function emptyTitleFor() {
  if (state.view === "sankey") return state.kind === "tasks" ? "No task status changes yet" : "No registered assets yet";
  if (state.view === "network") return "No agent-bus posts in this range";
  return "No state machines found";
}

// ---------------------------------------------------------------------------------------
// 1. Sankey

function sankeyModel(env) {
  const nodes = (Array.isArray(env.nodes) ? env.nodes : []).filter((n) => n && typeof n.id === "string");
  const byId = new Map(nodes.map((n) => [n.id, { ...n, label: pretty(n.label ?? n.id), column: num(n.column), in: 0, out: 0, inL: [], outL: [] }]));
  const links = [], skipped = [];
  for (const l of Array.isArray(env.links) ? env.links : []) {
    const s = byId.get(l && l.source), t = byId.get(l && l.target);
    const v = num(l && l.value);
    if (!s || !t || v <= 0) { skipped.push(l); continue; }
    if (t.column <= s.column) { skipped.push(l); continue; } // would break column stacking
    const link = { s, t, v };
    links.push(link);
    s.out += v; t.in += v; s.outL.push(link); t.inL.push(link);
  }
  const used = [...byId.values()].filter((n) => n.in + n.out > 0);
  for (const n of used) n.value = Math.max(n.in, n.out);
  return { nodes: used, links, skipped };
}

function drawSankey(env, container) {
  const m = sankeyModel(env);
  if (!m.links.length) {
    emptyState(stage, { title: emptyTitleFor(), detail: env.note || "the route returned no drawable links" });
    emptyState(panel(shell.right, { micro: "RANKED", title: "Busiest transitions" }).body, { title: "No links", detail: "" });
    return false;
  }
  const cols = [...new Set(m.nodes.map((n) => n.column))].sort((a, b) => a - b);
  const colIdx = new Map(cols.map((c, i) => [c, i]));
  // headline: what entered the first column
  const first = m.nodes.filter((n) => colIdx.get(n.column) === 0);
  const entered = first.reduce((a, n) => a + n.out, 0);
  if (!container) {
    clear(headline, el("span", { class: "big", text: fmtInt(entered) }),
      el("span", { class: "cap", text: state.kind === "tasks"
        ? `tasks leave “${first.map((n) => n.label).join(", ")}”, then change status ${fmtInt(m.links.reduce((a, l) => a + l.v, 0) - entered)} more times · ${fmtInt(m.links.length)} distinct transitions across ${cols.length} columns`
        : `assets in the register flow ${first.map((n) => n.label).join(" / ")} → tool → folder → licence` }));
    renderSankeySide(m);
  }

  const { s, w, h } = stageSvg(stage);
  s.setAttribute("aria-label", `Sankey of ${m.links.length} flows across ${cols.length} columns`);
  const d = chartDefs(s, w, h);
  const padT = 8, padB = 8;
  const cardW = Math.min(150, Math.max(56, (w / cols.length) * 0.5));
  const usableH = h - padT - padB;
  const maxN = Math.max(...cols.map((c) => m.nodes.filter((n) => n.column === c).length));
  const gap = maxN > 8 ? 4 : maxN > 5 ? 8 : 12;
  const minH = Math.max(12, Math.min(38, (usableH - gap * (maxN - 1)) / maxN));
  // Scale k (px per unit) so every column fits with card minimums.
  let k = Infinity;
  for (const c of cols) {
    const col = m.nodes.filter((n) => n.column === c);
    let kk = (usableH - gap * (col.length - 1)) / col.reduce((a, n) => a + n.value, 0);
    for (let it = 0; it < 6; it++) {
      const fixed = col.filter((n) => n.value * kk < minH);
      const rest = col.filter((n) => n.value * kk >= minH);
      if (!rest.length) break;
      kk = (usableH - gap * (col.length - 1) - fixed.length * minH) / rest.reduce((a, n) => a + n.value, 0);
    }
    k = Math.min(k, kk);
  }
  k = Math.max(0.05, k);
  const tailW = Math.max(cardW, 116); // room for the last column's label chip
  const step = cols.length > 1 ? (w - tailW) / (cols.length - 1) : 0;
  for (const c of cols) {
    const col = m.nodes.filter((n) => n.column === c);
    // order within a column: by mean source position (keeps ribbons straight), then by value
    col.sort((a, b) => bary(a) - bary(b) || b.value - a.value);
    const total = col.reduce((a, n) => a + Math.max(minH, n.value * k), 0) + gap * (col.length - 1);
    let y = padT + Math.max(0, (usableH - total) / 2);
    for (const n of col) {
      n.x = colIdx.get(c) * step;
      n.h = Math.max(minH, n.value * k);
      n.y = y;
      n.bar = n.value * k;
      y += n.h + gap;
    }
  }
  function bary(n) {
    if (!n.inL.length) return 0;
    let a = 0, wsum = 0;
    for (const l of n.inL) { if (Number.isFinite(l.s.y)) { a += (l.s.y + l.s.h / 2) * l.v; wsum += l.v; } }
    return wsum ? a / wsum : 0;
  }
  // link stacking: proportional attachment inside each card
  for (const n of m.nodes) {
    n.outL.sort((a, b) => a.t.y - b.t.y);
    n.inL.sort((a, b) => a.s.y - b.s.y);
    let yo = n.y + (n.h - n.out * k) / 2;
    for (const l of n.outL) { l.y0 = yo; yo += l.v * k; }
    let yi = n.y + (n.h - n.in * k) / 2;
    for (const l of n.inL) { l.y1 = yi; yi += l.v * k; }
  }
  const gRib = svg("g", { class: "ribbons" });
  const gNode = svg("g", { class: "nodes" });
  s.append(gRib, gNode);
  const tFor = (x) => (w - tailW > 0 ? x / (w - tailW) : 0);
  const totalOf = new Map(m.nodes.map((n) => [n, n.out]));
  for (const l of m.links) {
    const x0 = l.s.x + cardW, x1 = l.t.x, th = l.v * k;
    const xm = (x0 + x1) / 2;
    const p = `M${x0},${l.y0} C${xm},${l.y0} ${xm},${l.y1} ${x1},${l.y1} L${x1},${l.y1 + th} C${xm},${l.y1 + th} ${xm},${l.y0 + th} ${x0},${l.y0 + th} Z`;
    const fill = d.line(x0, 0, x1, 0, rampColor(tFor(l.s.x)), rampColor(tFor(l.t.x)), 0.55, 0.55);
    const path = svg("path", { class: "ribbon", d: p, fill });
    l.el = path;
    bindTip(path, () => ({ title: `${l.s.label} → ${l.t.label}`, rows: [
      ["count", fmtInt(l.v)],
      ["share of " + l.s.label, fmtPct((l.v / (totalOf.get(l.s) || 1)) * 100)],
      ["share of " + l.t.label, fmtPct((l.v / (l.t.in || 1)) * 100)],
    ] }));
    path.addEventListener("mouseenter", () => highlight(s, [l], [l.s, l.t], m));
    path.addEventListener("mouseleave", () => highlight(s, null));
    gRib.append(path);
  }
  const lastCol = cols[cols.length - 1];
  for (const n of m.nodes) {
    const c = rampColor(tFor(n.x));
    const g = svg("g", { class: "node", transform: `translate(${n.x},${n.y})`, tabindex: 0, role: "img",
      "aria-label": `${n.label}: ${fmtInt(n.value)}` });
    n.el = g;
    // translucent glowing band (height = value) bridging the in- and out-ribbons,
    // with a solid label chip on top so text never sits on the glow
    const bh = Math.max(3, n.bar), by = (n.h - bh) / 2;
    const compact = minH < 34;
    const chipW = Math.max(cardW - 16, Math.min(100, (n.column === lastCol ? tailW : step) - 28));
    const chipH = compact ? Math.min(minH, 22) : 38, chipY = (n.h - chipH) / 2;
    g.append(
      svg("rect", { x: 0, y: by, width: cardW, height: bh, rx: Math.min(10, bh / 2), fill: d.line(0, 0, cardW, 0, c, c, 0.28, 0.12) }),
      svg("rect", { x: 0, y: by, width: 5, height: bh, rx: 2.5, fill: c, filter: d.glow }),
      svg("rect", { x: cardW - 3, y: by, width: 3, height: n.out ? bh : 0, rx: 1.5, fill: c, opacity: 0.7 }),
      svg("rect", { class: "node-card", x: 10, y: chipY, width: chipW, height: chipH, rx: Math.min(10, chipH / 2),
        stroke: c, "stroke-opacity": 0.35, "stroke-width": 1 }));
    if (compact) {
      // one line: value then a short label (full label in the tooltip)
      g.append(svg("text", { class: "node-label", x: 16, y: chipY + chipH / 2 + 4 },
        svg("tspan", { class: "node-value", "font-size": 12, text: fmtInt(n.value) }),
        svg("tspan", { dx: 4, text: fit(n.label, chipW - 14 - 7 * String(fmtInt(n.value)).length, 5.8) })));
    } else {
      g.append(svg("text", { class: "node-label", x: 20, y: chipY + 15, text: fit(n.label, chipW - 18, 5.8) }),
        svg("text", { class: "node-value", x: 20, y: chipY + 31, text: fmtInt(n.value) }));
    }
    const stopped = n.in - n.out;
    bindTip(g, () => ({ title: n.label, rows: [["in", fmtInt(n.in)], ["out", fmtInt(n.out)],
      ...(stopped > 0 ? [["stopped here", fmtInt(stopped)]] : [])] }));
    const on = () => highlight(s, [...n.inL, ...n.outL], [n, ...n.inL.map((l) => l.s), ...n.outL.map((l) => l.t)], m);
    g.addEventListener("mouseenter", on);
    g.addEventListener("focus", on);
    g.addEventListener("mouseleave", () => highlight(s, null));
    g.addEventListener("blur", () => { highlight(s, null); hideTip(); });
    gNode.append(g);
  }
  if (m.skipped.length) {
    stage.append(el("div", { class: "note", text: `${m.skipped.length} link(s) not drawn (unknown node, zero value or pointing backwards)` }));
  }
  return true;
}

function highlight(s, links, nodes, m) {
  if (!links) {
    s.classList.remove("hovering");
    s.querySelectorAll(".hot, .dim").forEach((x) => x.classList.remove("hot", "dim"));
    return;
  }
  s.classList.add("hovering");
  for (const l of m.links) l.el.classList.toggle("hot", links.includes(l));
  for (const n of m.nodes) n.el.classList.toggle("dim", !nodes.includes(n));
}

function renderSankeySide(m) {
  const p1 = panel(shell.right, { micro: "RANKED", title: "Busiest transitions" });
  const seen = new Map();
  for (const l of m.links) { const key = `${l.s.label}→${l.t.label}`; seen.set(key, (seen.get(key) || 0) + 1); }
  const lab = (l) => `${l.s.label} → ${l.t.label}${seen.get(`${l.s.label}→${l.t.label}`) > 1 ? ` · step ${l.t.column}` : ""}`;
  p1.body.append(rankedList(m.links.map((l) => ({ label: lab(l), value: l.v,
    title: `${l.s.label} → ${l.t.label}: ${fmtInt(l.v)}` })), { limit: 7, format: fmtInt, accent: "blue" }));
  const stops = m.nodes.map((n) => ({ n, v: n.in - n.out })).filter((x) => x.v > 0);
  const p2 = panel(shell.right, { micro: "WHERE THEY STOP", title: state.kind === "tasks" ? "Current status" : "End stage",
    aside: "in minus out" });
  if (!stops.length) { emptyState(p2.body, { title: "Nothing stops early", detail: "" }); return; }
  // merge same-label nodes from different columns (tasks: "pending" at step 1 and step 3)
  const merged = new Map();
  for (const x of stops) merged.set(x.n.label, (merged.get(x.n.label) || 0) + x.v);
  const rows = [...merged].sort((a, b) => b[1] - a[1]);
  const total = rows.reduce((a, r) => a + r[1], 0);
  const g = ringGauge({
    rings: rows.slice(0, 4).map(([label, v], i) => ({ label, value: v, max: total, accent: ["violet", "blue", "coral", "mint"][i],
      display: fmtInt(v) })),
    size: 140, thickness: 8, gap: 5,
    center: { value: fmtInt(total), label: "ITEMS" },
    label: rows.map(([l, v]) => `${l} ${v}`).join(", "),
  });
  p2.body.append(g.node);
}

// ---------------------------------------------------------------------------------------
// 2. Radial network of the agent bus

function drawNetwork(env, container) {
  const nodes = (Array.isArray(env.nodes) ? env.nodes : []).filter((n) => n && typeof n.id === "string");
  const byId = new Map(nodes.map((n) => [n.id, { ...n, label: String(n.label ?? n.id), w: 0, kinds: {}, links: new Map() }]));
  const pairs = new Map();
  for (const e of Array.isArray(env.edges) ? env.edges : []) {
    const a = byId.get(e && e.source), b = byId.get(e && e.target);
    const wgt = num(e && e.weight);
    if (!a || !b || wgt <= 0) continue;
    const key = `${a.id}\u0000${b.id}`;
    const p = pairs.get(key) || { a, b, w: 0, kinds: {} };
    p.w += wgt;
    p.kinds[e.kind || "post"] = (p.kinds[e.kind || "post"] || 0) + wgt;
    pairs.set(key, p);
    a.w += wgt; b.w += wgt;
    a.kinds[e.kind || "post"] = (a.kinds[e.kind || "post"] || 0) + wgt;
  }
  const links = [...pairs.values()];
  const agents = [...byId.values()].filter((n) => n.kind === "agent" && n.w > 0).sort((x, y) => x.label.localeCompare(y.label));
  const targets = [...byId.values()].filter((n) => n.kind !== "agent" && n.w > 0);
  if (!links.length || !agents.length) {
    emptyState(stage, { title: "No agent-bus links in this range", detail: env.note || "" });
    emptyState(panel(shell.right, { micro: "RANKED", title: "Most active agents" }).body, { title: "No agents", detail: "" });
    return false;
  }
  const total = links.reduce((a, l) => a + l.w, 0);
  const maxAgent = Math.max(...agents.map((a) => a.w));
  agents.forEach((a, i) => { a.color = accentColor(accentName(i), 1); a.color0 = accentColor(accentName(i), 0); });

  if (!container) {
    clear(headline, el("span", { class: "cap", text:
      `${agents.length} agents · ${targets.filter((t) => t.kind === "lane").length} lanes · ${targets.filter((t) => t.kind === "path").length} paths. `
      + "Edges are weighted by how often an agent's bus posts name a lane or path (claims, releases and other posts)."
      + (targets.length > netCap(stage.getBoundingClientRect().width)
        ? ` Showing the ${netCap(stage.getBoundingClientRect().width)} busiest lanes/paths; the centre number and agent rings count all ${fmtInt(targets.length)}.` : "") }));
    renderNetworkSide(agents, targets);
  }

  const { s, w, h } = stageSvg(stage);
  // Draw at most the heaviest N lanes/paths (the route allows 60); the side list ranks them all.
  const cap = netCap(w);
  const T = targets.slice().sort((x, y) => y.w - x.w).slice(0, cap);
  const shown = new Set(T);
  const LK = links.filter((l) => shown.has(l.b));
  s.setAttribute("aria-label", `Radial network: ${agents.length} agents, ${T.length} of ${targets.length} lanes and paths, ${fmtInt(total)} links`);
  const d = chartDefs(s, w, h);
  const cx = w / 2, cy = h / 2;
  const R = Math.min(w / 2 - 110, h / 2 - 44);
  const Ra = R * 0.56;
  const Rc = Ra * 0.5;

  // agents evenly on the inner ring
  agents.forEach((a, i) => { a.ang = -Math.PI / 2 + (i * 2 * Math.PI) / agents.length; });
  // T ordered by the weighted circular mean of their agents' angles, then spaced evenly
  for (const t of T) {
    let sx = 0, sy = 0;
    for (const l of LK) if (l.b === t) { sx += Math.cos(l.a.ang) * l.w; sy += Math.sin(l.a.ang) * l.w; }
    t.pref = Math.atan2(sy, sx);
  }
  T.sort((x, y) => norm(x.pref) - norm(y.pref) || (x.kind === "lane" ? -1 : 1));
  const off = T.length ? T[0].pref : 0;
  T.forEach((t, i) => { t.ang = off + (i * 2 * Math.PI) / T.length; });
  // rotate the whole target ring to best line up with preferred angles
  let best = 0, bestErr = Infinity;
  for (let k = 0; k < 36; k++) {
    const rot = (k / 36) * (2 * Math.PI / Math.max(1, T.length));
    const err = T.reduce((a, t) => a + angDist(t.ang + rot, t.pref) * t.w, 0);
    if (err < bestErr) { bestErr = err; best = rot; }
  }
  T.forEach((t) => { t.ang += best; });
  const maxT = Math.max(...T.map((t) => t.w));
  for (const t of T) {
    const f = Math.sqrt(t.w / maxT);
    t.r = t.kind === "lane" ? 9 + f * 15 : 5 + f * 7;
    t.color = t.kind === "lane" ? ACCENTS.violet[1] : ACCENTS.amber[1];
    t.color0 = t.kind === "lane" ? ACCENTS.violet[0] : ACCENTS.amber[0];
    t.x = cx + Math.cos(t.ang) * R; t.y = cy + Math.sin(t.ang) * R;
  }
  for (const a of agents) { a.x = cx + Math.cos(a.ang) * Ra; a.y = cy + Math.sin(a.ang) * Ra; a.r = 15; }

  // faint guide rings
  s.append(svg("circle", { cx, cy, r: R, fill: "none", stroke: "rgba(160,170,230,.07)", "stroke-dasharray": "2 6" }),
    svg("circle", { cx, cy, r: Ra, fill: "none", stroke: "rgba(160,170,230,.06)" }));

  // centre: dense concentric tick rings; the outer one is split by each agent's share of LK
  const gC = svg("g", { class: "centre", "aria-hidden": "true" });
  const TICKS = 120;
  let acc = 0;
  const shares = agents.map((a) => { const from = acc; acc += a.w / total; return { a, from, to: acc }; });
  for (let i = 0; i < TICKS; i++) {
    const f = i / TICKS, ang = -Math.PI / 2 + f * 2 * Math.PI;
    const owner = shares.find((x) => f >= x.from && f < x.to) || shares[shares.length - 1];
    const r0 = Rc - 9, r1 = Rc;
    gC.append(svg("line", { x1: cx + Math.cos(ang) * r0, y1: cy + Math.sin(ang) * r0, x2: cx + Math.cos(ang) * r1, y2: cy + Math.sin(ang) * r1,
      stroke: owner.a.color, "stroke-width": 2, "stroke-linecap": "round", opacity: 0.9 }));
  }
  for (const [rr, n, op] of [[Rc - 15, 90, 0.22], [Rc - 21, 72, 0.14], [Rc + 7, 160, 0.12]]) {
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 2 * Math.PI;
      const len = i % 5 === 0 ? 5 : 2.5;
      gC.append(svg("line", { x1: cx + Math.cos(ang) * rr, y1: cy + Math.sin(ang) * rr, x2: cx + Math.cos(ang) * (rr + len), y2: cy + Math.sin(ang) * (rr + len),
        stroke: "#c2c8e8", "stroke-width": 1, opacity: op }));
    }
  }
  s.append(gC);
  const fs = Math.max(30, Math.min(56, Rc * 0.62));
  s.append(svg("text", { class: "centre-num", x: cx, y: cy + fs * 0.3, "text-anchor": "middle", "font-size": fs, text: fmtInt(total) }),
    svg("text", { class: "micro-svg", x: cx, y: cy + fs * 0.3 + 18, "text-anchor": "middle", text: "BUS LINKS" }));

  // edges
  const maxL = Math.max(...LK.map((l) => l.w));
  const gE = svg("g", { class: "edges" });
  s.append(gE);
  for (const l of LK) {
    const mx = (l.a.x + l.b.x) / 2, my = (l.a.y + l.b.y) / 2;
    const qx = mx + (cx - mx) * 0.22, qy = my + (cy - my) * 0.22;
    const sw = 1 + Math.sqrt(l.w / maxL) * 7;
    const stroke = d.line(l.a.x, l.a.y, l.b.x, l.b.y, l.a.color, l.b.color, 0.9, 0.75);
    const p = svg("path", { class: "ribbon", d: `M${l.a.x},${l.a.y} Q${qx},${qy} ${l.b.x},${l.b.y}`, fill: "none", stroke,
      "stroke-width": sw, "stroke-linecap": "round", opacity: 0.55 });
    l.el = p;
    bindTip(p, () => ({ title: `${l.a.label} → ${l.b.label}`, rows: [["links", fmtInt(l.w)],
      ...Object.entries(l.kinds).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, fmtInt(v)])] }));
    p.addEventListener("mouseenter", () => hl([l]));
    p.addEventListener("mouseleave", () => hl(null));
    gE.append(p);
  }
  function hl(set) {
    s.classList.toggle("hovering", Boolean(set));
    for (const l of LK) l.el.classList.toggle("hot", Boolean(set) && set.includes(l));
  }

  // T (lanes = large orbs, paths = small rounded squares)
  for (const t of T) {
    const g = svg("g", { class: "node", tabindex: 0, role: "img", "aria-label": `${t.kind} ${t.label}: ${fmtInt(t.w)} links` });
    g.append(svg("circle", { cx: t.x, cy: t.y, r: t.r * 2.1, fill: d.radial(t.color, 0.5) }));
    if (t.kind === "lane") {
      g.append(svg("circle", { cx: t.x, cy: t.y, r: t.r, fill: d.line(t.x - t.r, t.y - t.r, t.x + t.r, t.y + t.r, t.color0, t.color), filter: d.glow }),
        svg("circle", { cx: t.x - t.r * 0.3, cy: t.y - t.r * 0.35, r: t.r * 0.35, fill: "#fff", opacity: 0.18 }));
    } else {
      g.append(svg("rect", { x: t.x - t.r, y: t.y - t.r, width: t.r * 2, height: t.r * 2, rx: 3,
        fill: d.line(t.x - t.r, t.y - t.r, t.x + t.r, t.y + t.r, t.color0, t.color), filter: d.glow,
        transform: `rotate(45 ${t.x} ${t.y})` }));
    }
    const c = Math.cos(t.ang), sn = Math.sin(t.ang);
    const lx = t.x + c * (t.r + 10), ly = t.y + sn * (t.r + 10);
    const anchor = Math.abs(c) < 0.3 ? "middle" : c > 0 ? "start" : "end";
    const dy = Math.abs(c) < 0.3 ? (sn > 0 ? 12 : -14) : 0;
    g.append(svg("text", { class: t.kind === "lane" ? "lbl-strong" : "lbl", x: lx, y: ly + dy + 4, "text-anchor": anchor, text: fit(t.label, Math.max(110, Math.min(170, w / 2 - R - 30))) }),
      svg("text", { class: "lbl-muted", x: lx, y: ly + dy + 18, "text-anchor": anchor, text: fmtInt(t.w) }));
    const mine = LK.filter((l) => l.b === t);
    bindTip(g, () => ({ title: t.label, rows: [["kind", t.kind], ["links", fmtInt(t.w)],
      ...mine.sort((x, y) => y.w - x.w).slice(0, 6).map((l) => [l.a.label, fmtInt(l.w)])] }));
    g.addEventListener("mouseenter", () => hl(mine));
    g.addEventListener("mouseleave", () => hl(null));
    s.append(g);
  }

  // agents: satellites with a ring gauge (share of the busiest agent's LK)
  for (const a of agents) {
    const g = svg("g", { class: "node", tabindex: 0, role: "img", "aria-label": `agent ${a.label}: ${fmtInt(a.w)} links` });
    const rg = a.r + 6, circ = 2 * Math.PI * rg, frac = a.w / maxAgent;
    g.append(svg("circle", { cx: a.x, cy: a.y, r: a.r * 2.2, fill: d.radial(a.color, 0.45) }),
      svg("circle", { cx: a.x, cy: a.y, r: rg, fill: "none", stroke: "rgba(160,170,230,.14)", "stroke-width": 3 }),
      svg("circle", { cx: a.x, cy: a.y, r: rg, fill: "none", stroke: d.line(a.x - rg, a.y, a.x + rg, a.y, a.color0, a.color), "stroke-width": 3,
        "stroke-linecap": "round", "stroke-dasharray": `${(circ * frac).toFixed(1)} ${circ.toFixed(1)}`, transform: `rotate(-90 ${a.x} ${a.y})`, filter: d.glow }),
      svg("circle", { cx: a.x, cy: a.y, r: a.r, fill: "#151a3a", stroke: a.color, "stroke-width": 1.5 }),
      svg("text", { x: a.x, y: a.y + 4.5, "text-anchor": "middle", class: "lbl-strong", text: a.label.slice(0, 2).toUpperCase() }));
    const sn = Math.sin(a.ang);
    // label toward the centre side would collide with the tick ring; put it outward-ish below
    const ly = a.y + (sn >= -0.2 ? rg + 16 : -(rg + 18));
    const room = Math.max(48, Math.min(120, (2 * Math.PI * Ra) / agents.length - 10));
    g.append(svg("text", { class: "lbl", x: a.x, y: ly, "text-anchor": "middle", text: fit(a.label, room) }),
      svg("text", { class: "lbl-muted", x: a.x, y: ly + 13, "text-anchor": "middle", text: `${fmtInt(a.w)}` }));
    const mine = LK.filter((l) => l.a === a);
    bindTip(g, () => ({ title: a.label, rows: [["links", fmtInt(a.w)], ["share of all", fmtPct((a.w / total) * 100)],
      ...Object.entries(a.kinds).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, fmtInt(v)])] }));
    g.addEventListener("mouseenter", () => hl(mine));
    g.addEventListener("mouseleave", () => hl(null));
    s.append(g);
  }
  return true;
}
/** How many lanes/paths the radial view draws at a given stage width (route allows 60). */
function netCap(w) { return w < 900 ? 14 : 20; }
function norm(a) { const t = a % (2 * Math.PI); return t < 0 ? t + 2 * Math.PI : t; }
function angDist(a, b) { const x = Math.abs(norm(a) - norm(b)); return Math.min(x, 2 * Math.PI - x); }

function renderNetworkSide(agents, targets) {
  const p1 = panel(shell.right, { micro: "RANKED", title: "Most active agents", aside: "links" });
  p1.body.append(rankedList(agents.map((a, i) => ({ label: a.label, value: a.w, accent: accentName(i),
    title: Object.entries(a.kinds).map(([k, v]) => `${k} ${v}`).join(" · ") })), { limit: 6, format: fmtInt }));
  const p2 = panel(shell.right, { micro: "RANKED", title: "Busiest lanes and paths", aside: "links" });
  p2.body.append(rankedList(targets.map((t) => ({ label: t.label, value: t.w, accent: t.kind === "lane" ? "violet" : "amber" })),
    { limit: 6, format: fmtInt }));
  p2.body.append(el("div", { class: "flow-legend", style: "margin-top:10px" },
    el("span", {}, el("span", { class: "dot", style: `background:${ACCENTS.violet[1]}` }), "lane"),
    el("span", {}, el("span", { class: "dot", style: `background:${ACCENTS.amber[1]};border-radius:2px` }), "path")));
}

// ---------------------------------------------------------------------------------------
// 3. State machines ("skill tree")

function drawMachines(env, container) {
  const machines = (Array.isArray(env.machines) ? env.machines : []).filter((m) => m && Array.isArray(m.states) && m.states.length);
  if (!machines.length) {
    emptyState(stage, { title: "No state machines found", detail: env.note || "" });
    emptyState(panel(shell.right, { micro: "STATES", title: "Counts" }).body, { title: "No machines", detail: "" });
    clear(machineHost);
    return false;
  }
  if (!machines.some((m) => m.id === state.machine)) state.machine = machines[0].id;
  const mc = machines.find((m) => m.id === state.machine);
  if (!container) {
    clear(machineHost, ...machines.map((m) => el("button", { type: "button", "aria-pressed": String(m.id === mc.id), text: pretty(m.label || m.id),
      onclick: () => { state.machine = m.id; setHash("machine", m.id); load(); } })));
  }
  const states = mc.states.map(String);
  const terminal = new Set((mc.terminal || []).map(String));
  const counts = mc.counts && typeof mc.counts === "object" ? mc.counts : {};
  const trans = (Array.isArray(mc.transitions) ? mc.transitions : [])
    .filter((t) => t && states.includes(t.from) && states.includes(t.to) && t.from !== t.to);
  const total = states.reduce((a, st) => a + num(counts[st]), 0);

  if (!container) {
    clear(headline, el("span", { class: "big", text: fmtInt(total) }),
      el("span", { class: "cap", text: total
        ? `${pretty(mc.label || mc.id)}: entities by latest state · ${states.length} states, ${trans.length} transitions${mc.module ? ` · ${mc.module}` : ""}`
        : `${pretty(mc.label || mc.id)}: no entity has moved through this machine in range${mc.counts_source ? "" : " (no transition log found)"}` }));
    renderMachineSide(mc, states, terminal, counts, total);
  }

  // layers: BFS depth from the initial state for non-terminal states; terminals in the last layer
  const depth = new Map([[mc.initial, 0]]);
  const queue = [mc.initial];
  while (queue.length) {
    const cur = queue.shift();
    for (const t of trans) {
      if (t.from === cur && !depth.has(t.to) && !terminal.has(t.to)) { depth.set(t.to, depth.get(cur) + 1); queue.push(t.to); }
    }
  }
  const maxD = Math.max(0, ...depth.values());
  for (const st of states) if (!depth.has(st) && !terminal.has(st)) depth.set(st, maxD + 1);
  const lastNonTerm = Math.max(0, ...[...depth.entries()].filter(([k]) => !terminal.has(k)).map(([, v]) => v));
  for (const st of terminal) if (states.includes(st)) depth.set(st, lastNonTerm + 1);
  const layers = [];
  for (const st of states) { const dd = depth.get(st); (layers[dd] ||= []).push(st); }
  const L = layers.filter(Boolean);

  const { s, w, h } = stageSvg(stage);
  s.setAttribute("aria-label", `State machine ${mc.label || mc.id}: ${states.length} states`);
  const d = chartDefs(s, w, h);
  const arrowId = `flow-arrow-${++gradSeq}`;
  d.defs.append(svg("marker", { id: arrowId, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" },
    svg("path", { d: "M0,0 L10,5 L0,10 z", fill: "#c2c8e8", opacity: 0.85 })));
  const padX = 90, padY = 60;
  const r = Math.max(22, Math.min(34, h / 18));
  const maxC = Math.max(1, ...states.map((st) => num(counts[st])));
  const pos = new Map();
  const colX = (i) => (L.length > 1 ? padX + (i * (w - 2 * padX)) / (L.length - 1) : w / 2);
  // order within a layer by barycentre of predecessors
  L.forEach((layer, li) => {
    if (li > 0) {
      const bc = (st) => {
        const ys = trans.filter((t) => t.to === st && pos.has(t.from)).map((t) => pos.get(t.from).y);
        return ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : h / 2;
      };
      layer.sort((a, b) => bc(a) - bc(b));
    }
    const n = layer.length;
    const span = Math.min(h - 2 * padY - 40, (n - 1) * (r * 2 + 90));
    layer.forEach((st, i) => pos.set(st, { x: colX(li), y: h / 2 - span / 2 + (n > 1 ? (i * span) / (n - 1) : 0), layer: li }));
  });
  const colorOf = (st) => (st === mc.initial ? ACCENTS.blue[1] : terminal.has(st) ? (num(counts[st]) ? ACCENTS.violet[1] : "#8b7fd6")
    : rampColor(0.15 + (0.7 * pos.get(st).layer) / Math.max(1, L.length - 1)));

  // layer captions
  L.forEach((layer, li) => {
    const lbl = li === 0 ? "START" : li === L.length - 1 && layer.every((st) => terminal.has(st)) ? "TERMINAL" : `STEP ${li}`;
    s.append(svg("text", { class: "micro-svg", x: colX(li), y: 18, "text-anchor": "middle", text: lbl }));
  });

  // edges
  const gE = svg("g", { class: "edges" });
  s.append(gE);
  const edgeEls = [];
  for (const t of trans) {
    const a = pos.get(t.from), b = pos.get(t.to);
    const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
    const forward = b.layer > a.layer;
    const bend = forward ? 0.06 + 0.07 * (b.layer - a.layer - 1) : 0.38;
    // bend to the left of the direction of travel, so a<->b pairs separate
    const qx = (a.x + b.x) / 2 + (-dy / len) * len * bend, qy = (a.y + b.y) / 2 + (dx / len) * len * bend;
    const u0 = unit(qx - a.x, qy - a.y), u1 = unit(b.x - qx, b.y - qy);
    const x0 = a.x + u0[0] * (r + 4), y0 = a.y + u0[1] * (r + 4);
    const x1 = b.x - u1[0] * (r + 8), y1 = b.y - u1[1] * (r + 8);
    const stroke = d.line(x0, y0, x1, y1, colorOf(t.from), colorOf(t.to), 0.85, 0.85);
    const p = svg("path", { class: "ribbon", d: `M${x0},${y0} Q${qx},${qy} ${x1},${y1}`, fill: "none", stroke, "stroke-width": forward ? 2.2 : 1.6,
      "stroke-dasharray": forward ? null : "5 5", "marker-end": `url(#${arrowId})`, opacity: 0.75 });
    edgeEls.push({ t, el: p });
    p.addEventListener("mouseenter", () => { s.classList.add("hovering"); p.classList.add("hot"); });
    p.addEventListener("mouseleave", () => { s.classList.remove("hovering"); p.classList.remove("hot"); });
    bindTip(p, () => ({ title: `${pretty(t.from)} → ${pretty(t.to)}`,
      rows: [t.event && t.event !== t.to ? ["event", pretty(t.event)] : null, forward ? "moves forward" : "goes back or sideways"].filter(Boolean) }));
    gE.append(p);
  }
  const hl = (st) => {
    s.classList.toggle("hovering", Boolean(st));
    for (const e of edgeEls) e.el.classList.toggle("hot", Boolean(st) && (e.t.from === st || e.t.to === st));
  };

  // entry arrow into the initial state
  const ini = pos.get(mc.initial);
  if (ini) {
    s.append(svg("path", { d: `M${ini.x - r - 46},${ini.y} L${ini.x - r - 8},${ini.y}`, stroke: ACCENTS.blue[1], "stroke-width": 2, "marker-end": `url(#${arrowId})` }));
  }

  // nodes
  for (const st of states) {
    const p = pos.get(st);
    const c = colorOf(st);
    const cnt = num(counts[st]);
    const g = svg("g", { class: "node", tabindex: 0, role: "img",
      "aria-label": `${pretty(st)}: ${fmtInt(cnt)}${st === mc.initial ? ", initial" : ""}${terminal.has(st) ? ", terminal" : ""}` });
    if (cnt > 0) {
      const hr = r + 8 + Math.sqrt(cnt / maxC) * r * 1.4;
      g.append(svg("circle", { cx: p.x, cy: p.y, r: hr, fill: d.radial(c, 0.6) }),
        svg("circle", { cx: p.x, cy: p.y, r: hr - 2, fill: "none", stroke: c, "stroke-opacity": 0.35, "stroke-width": 1, "stroke-dasharray": "2 4" }));
    }
    g.append(svg("circle", { cx: p.x, cy: p.y, r, fill: "#151a3a", stroke: c, "stroke-width": 2.5, filter: d.glow }));
    if (terminal.has(st)) g.append(svg("circle", { cx: p.x, cy: p.y, r: r - 5, fill: "none", stroke: c, "stroke-width": 1.2, opacity: 0.9 }));
    g.append(svg("text", { x: p.x, y: p.y + 5, "text-anchor": "middle", class: "lbl-strong", "font-size": 14, text: initials(st) }),
      svg("text", { x: p.x, y: p.y + r + 18, "text-anchor": "middle", class: "lbl", text: fit(pretty(st), 130) }),
      svg("text", { x: p.x, y: p.y + r + 35, "text-anchor": "middle", class: "node-value halo", "font-size": 15, text: fmtInt(cnt) }));
    const outs = trans.filter((t) => t.from === st).map((t) => pretty(t.to));
    bindTip(g, () => ({ title: pretty(st), rows: [["count", fmtInt(cnt)], total ? ["share", fmtPct((cnt / total) * 100)] : null,
      st === mc.initial ? "initial state" : null, terminal.has(st) ? "terminal state" : null,
      outs.length ? ["next", outs.join(", ")] : null].filter(Boolean) }));
    g.addEventListener("mouseenter", () => hl(st));
    g.addEventListener("mouseleave", () => hl(null));
    s.append(g);
  }
  return true;
}
function unit(x, y) { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; }
function initials(st) {
  const parts = String(st).split(/[_\s-]+/).filter(Boolean);
  return (parts.length > 1 ? parts[0][0] + parts[1][0] : String(st).slice(0, 2)).toUpperCase();
}

function renderMachineSide(mc, states, terminal, counts, total) {
  const p1 = panel(shell.right, { micro: "RANKED", title: "Entities by state", aside: mc.counts_source ? "" : "no log" });
  const rows = states.map((st) => ({ label: pretty(st), value: num(counts[st]),
    accent: st === mc.initial ? "blue" : terminal.has(st) ? "violet" : "coral" }));
  if (!total) emptyState(p1.body, { title: "No counts in this range", detail: mc.counts_source ? `source: ${mc.counts_source}` : "no transition log found for this machine" });
  else p1.body.append(rankedList(rows, { limit: 10, format: fmtInt }));
  const p2 = panel(shell.right, { micro: "OUTCOMES", title: "Finished vs in flight" });
  const done = states.filter((st) => terminal.has(st)).reduce((a, st) => a + num(counts[st]), 0);
  if (!total) { emptyState(p2.body, { title: "Nothing to split", detail: "" }); return; }
  if (!terminal.size) {
    p2.body.append(el("p", { class: "caption", style: "margin:0;color:var(--muted)", text: "This machine has no terminal state: every state can move again." }));
    return;
  }
  const terms = states.filter((st) => terminal.has(st)).sort((a, b) => num(counts[b]) - num(counts[a]));
  const g = ringGauge({
    rings: terms.slice(0, 3).map((st, i) => ({ label: pretty(st), value: num(counts[st]), max: total, accent: ["violet", "coral", "amber"][i],
      display: fmtInt(num(counts[st])) })),
    size: 140, thickness: 8, gap: 5,
    center: { value: fmtPct((done / total) * 100, 0), label: "FINISHED" },
  });
  p2.body.append(g.node);
  p2.body.append(el("div", { class: "caption", style: "color:var(--muted);font-size:12px", text: `${fmtInt(total - done)} still in a non-terminal state` }));
}

// ---------------------------------------------------------------------------------------

ensureDefs();
const ok = await load();
ready({ page: "flow", view: state.view, ok: Boolean(ok && results.main && results.main.ok) });
