// Bench Lab step 5: extra panels for the dense Lab page (lineage constellation, radar,
// job queue, KPI strip, label heat, thumbnails). Same store linking as charts.js.

import { colourFor, disposeContainer, el, extent, fmt, hideTip, registerDisposer, seq, showTip, store } from "./benchlab.js";

// Lineage as a constellation (after Orion): roots on the inner ring, each generation on an
// outer ring, edges base -> child; node colour = composite (viridis), hover dims the rest.
export function lineage(container, tree, scoreOf) {
  disposeContainer(container);
  const W = 420, H = 300, cx = W / 2, cy = H / 2;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, class: "chart" });
  const nodes = new Map(tree.nodes.map((n) => [n.name, { ...n, depth: 0 }]));
  for (const n of nodes.values()) {
    let d = 0, cur = n;
    const seen = new Set();
    while (cur && cur.parent && nodes.has(cur.parent) && !seen.has(cur.parent)) { seen.add(cur.parent); cur = nodes.get(cur.parent); d++; }
    n.depth = d;
  }
  const maxDepth = Math.max(0, ...[...nodes.values()].map((n) => n.depth));
  const byDepth = new Map();
  for (const n of nodes.values()) (byDepth.get(n.depth) || byDepth.set(n.depth, []).get(n.depth)).push(n);
  const R = (d) => (maxDepth === 0 ? 0.55 : 0.2 + (0.75 * d) / maxDepth) * Math.min(W, H) / 2;
  for (const [d, list] of byDepth) list.forEach((n, i) => {
    const a = (2 * Math.PI * i) / list.length + d * 0.4;
    n.x = cx + R(d) * Math.cos(a);
    n.y = cy + R(d) * Math.sin(a);
  });
  for (let d = 0; d <= maxDepth; d++) svg.append(el("svg:circle", { cx, cy, r: R(d), class: "ring" }));
  const vals = [...nodes.values()].map((n) => scoreOf(n.name));
  const [lo, hi] = extent(vals);
  const edges = tree.edges.filter((e) => nodes.has(e.from) && nodes.has(e.to)).map((e) => {
    const a = nodes.get(e.from), b = nodes.get(e.to);
    const line = el("svg:line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: "edge", "data-a": e.from, "data-b": e.to });
    svg.append(line);
    return line;
  });
  const dots = [...nodes.values()].map((n) => {
    const v = scoreOf(n.name);
    const c = el("svg:circle", { cx: n.x, cy: n.y, r: n.kind === "benchmark" ? 6 : 4.5, class: "node", "data-run": n.name,
                                 fill: Number.isFinite(v) ? seq((v - lo) / (hi - lo)) : "#3a4558" });
    c.addEventListener("mouseenter", (evt) => {
      store.set({ hoverRun: n.name });
      showTip(evt, [n.name, `base: ${n.parent || "— (root)"}`, `composite: ${fmt(v)}${Number.isFinite(v) ? " (measured)" : " (unknown)"}`]);
    });
    c.addEventListener("mouseleave", () => { store.set({ hoverRun: null }); hideTip(); });
    c.addEventListener("click", (evt) => (evt.shiftKey ? store.toggleFilter(n.name) : store.set({ selectedRun: n.name })));
    svg.append(c);
    return c;
  });
  const sync = (s) => {
    const focus = s.hoverRun || s.selectedRun;
    const near = new Set([focus]);
    if (focus) for (const e of tree.edges) { if (e.from === focus) near.add(e.to); if (e.to === focus) near.add(e.from); }
    for (const d of dots) {
      const run = d.getAttribute("data-run");
      d.classList.toggle("dim", Boolean(focus && !near.has(run)));
      d.classList.toggle("sel", run === s.selectedRun);
    }
    for (const e of edges) e.classList.toggle("hot", Boolean(focus && (e.dataset.a === focus || e.dataset.b === focus)));
  };
  registerDisposer(container, store.subscribe(sync));
  sync(store.get());
  container.replaceChildren(svg);
}

// Radar: series [{key, values:{axis: 0..1}}] over axes.
export function radar(container, axes, series) {
  const W = 300, H = 260, cx = 150, cy = 135, r = 100;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, class: "chart" });
  const pt = (k, v) => [cx + r * v * Math.sin((2 * Math.PI * k) / axes.length), cy - r * v * Math.cos((2 * Math.PI * k) / axes.length)];
  for (const lvl of [0.25, 0.5, 0.75, 1]) {
    svg.append(el("svg:polygon", { points: axes.map((_, k) => pt(k, lvl).join(",")).join(" "), class: "web" }));
  }
  axes.forEach((a, k) => {
    const [x, y] = pt(k, 1.12);
    svg.append(el("svg:line", { x1: cx, y1: cy, x2: pt(k, 1)[0], y2: pt(k, 1)[1], class: "web" }),
      el("svg:text", { x, y, "text-anchor": "middle", text: a.replace(/_cos$/, "") }));
  });
  for (const s of series) {
    svg.append(el("svg:polygon", { points: axes.map((a, k) => pt(k, Math.max(0, Math.min(1, s.values[a] ?? 0))).join(",")).join(" "),
                                   class: "area", stroke: s.colour || colourFor(s.key), fill: s.colour || colourFor(s.key) }));
  }
  container.replaceChildren(svg, el("div", { class: "legend" },
    series.map((s) => el("span", { style: `--c:${s.colour || colourFor(s.key)}`, text: s.key }))));
}

// KPI strip: [{label, value, note}]
export function kpis(container, items) {
  container.replaceChildren(el("div", { class: "kpis" }, items.map((k) =>
    el("div", { class: "kpi", title: k.note || "" }, el("div", { class: "v", text: k.value }), el("div", { class: "l", text: k.label })))));
}

// Job queue table with status colours (data, not decoration).
export function jobs(container, list) {
  if (!list.length) { container.replaceChildren(el("div", { class: "empty", text: "No launcher jobs." })); return; }
  container.replaceChildren(el("table", { class: "grid" },
    el("thead", {}, el("tr", {}, ["job", "kind", "status", "slot", "age"].map((h) => el("th", { text: h })))),
    el("tbody", {}, list.slice(0, 30).map((j) => el("tr", { "data-run": j.name, onclick: () => store.set({ selectedRun: j.name }) },
      el("td", { text: j.name }), el("td", { text: (j.request && j.request.kind) || "exp" }),
      el("td", { class: `st ${j.status}`, text: j.status }), el("td", { text: j.slot ? String(j.slot.index) : "—" }),
      el("td", { text: j.created ? `${Math.round(Date.now() / 1000 - j.created)}s` : "—" }))))));
}

// Label heat: runs × annotation labels (counts), viridis by count.
export function labelHeat(container, runs) {
  const labels = [...new Set(runs.flatMap((r) => Object.keys(r.labels || {})))].sort();
  const withLabels = runs.filter((r) => Object.keys(r.labels || {}).length);
  if (!labels.length) { container.replaceChildren(el("div", { class: "empty", text: "No annotations yet (Bench Lab → Annotate)." })); return; }
  const max = Math.max(1, ...withLabels.flatMap((r) => Object.values(r.labels)));
  container.replaceChildren(el("table", { class: "grid heat" },
    el("thead", {}, el("tr", {}, el("th", { text: "run" }), labels.map((l) => el("th", { text: l })))),
    el("tbody", {}, withLabels.map((r) => el("tr", { "data-run": r.name },
      el("td", { text: r.name }), labels.map((l) => {
        const n = (r.labels || {})[l] || 0;
        return el("td", { text: n || "", style: n ? `background:${seq(n / max)};color:#000` : "" });
      }))))));
}

// Thumbnails of one run: OG first, then every variant (images through the control routes).
export function thumbs(container, compare) {
  const enc = encodeURIComponent;
  const cells = [];
  for (const s of compare.shots) {
    cells.push(el("figure", { class: "og" }, s.og ? el("img", { src: `/research/bench/runs/${enc(compare.name)}/image?kind=og&shot=${enc(s.shot)}`, loading: "lazy" })
                                                 : el("div", { class: "ph", text: "no OG" }), el("figcaption", { text: `OG ${s.shot}` })));
    for (const v of s.variants) {
      cells.push(el("figure", {}, v.exists ? el("img", { src: `/research/bench/runs/${enc(compare.name)}/image?kind=gen&file=${enc(v.file)}`, loading: "lazy" })
                                           : el("div", { class: "ph", text: "missing" }), el("figcaption", { text: `${s.shot} s${v.seed}` })));
    }
  }
  container.replaceChildren(el("div", { class: "thumbs" }, cells));
}
