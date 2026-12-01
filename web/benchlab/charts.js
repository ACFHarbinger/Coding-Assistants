// Bench Lab 2D charts: hand-written SVG/canvas (no chart library), linked through the store.

import { colourFor, el, ema, extent, fmt, hideTip, scale, seq, showTip, store } from "./benchlab.js";

const W = 520, H = 260, M = { l: 48, r: 12, t: 10, b: 28 };

function frame(container, w = W, h = H) {
  const svg = el("svg:svg", { viewBox: `0 0 ${w} ${h}`, class: "chart", preserveAspectRatio: "xMidYMid meet" });
  container.replaceChildren(svg);
  return svg;
}

function axes(svg, xs, ys, { w = W, h = H, xLabel = "", yLabel = "", yLog = false } = {}) {
  const g = el("svg:g", { class: "axes" });
  for (let k = 0; k <= 4; k++) {
    const yv = ys.domain[0] + (k / 4) * (ys.domain[1] - ys.domain[0]);
    const y = ys(yv);
    g.append(el("svg:line", { x1: M.l, x2: w - M.r, y1: y, y2: y, class: "grid" }),
      el("svg:text", { x: M.l - 4, y: y + 3, "text-anchor": "end", text: yLog ? fmt(10 ** yv, 3) : fmt(yv, 3) }));
    const xv = xs.domain[0] + (k / 4) * (xs.domain[1] - xs.domain[0]);
    g.append(el("svg:text", { x: xs(xv), y: h - M.b + 14, "text-anchor": "middle", text: fmt(xv, Math.abs(xv) >= 100 ? 0 : 2) }));
  }
  if (xLabel) g.append(el("svg:text", { x: w - M.r, y: h - 2, "text-anchor": "end", class: "label", text: xLabel }));
  if (yLabel) g.append(el("svg:text", { x: 4, y: 10, class: "label", text: yLabel }));
  svg.append(g);
}

function scaled(domain, range) {
  const f = scale(domain, range);
  f.domain = domain;
  return f;
}

// Multi-series line chart. series: [{key, points:[[x,y]], colour}].
export function lineChart(container, series, { yLog = false, smooth = 0, xLabel = "step", yLabel = "", onHover } = {}) {
  const svg = frame(container);
  const tf = (y) => (yLog ? Math.log10(Math.max(y, 1e-12)) : y);
  const all = series.flatMap((s) => s.points);
  const xs = scaled(extent(all.map((p) => p[0])), [M.l, W - M.r]);
  const ys = scaled(extent(all.map((p) => tf(p[1]))), [H - M.b, M.t]);
  axes(svg, xs, ys, { xLabel, yLabel, yLog });
  for (const s of series) {
    const pts = ema(s.points, smooth);
    if (smooth) {  // raw series faint behind the smoothed one
      svg.append(el("svg:path", { d: path(s.points, xs, ys, tf), class: "line raw", stroke: s.colour || colourFor(s.key) }));
    }
    svg.append(el("svg:path", { d: path(pts, xs, ys, tf), class: "line", stroke: s.colour || colourFor(s.key),
                                "data-key": s.key }));
  }
  const cross = el("svg:line", { class: "cross", y1: M.t, y2: H - M.b, x1: -10, x2: -10 });
  svg.append(cross);
  svg.addEventListener("mousemove", (evt) => {
    const box = svg.getBoundingClientRect();
    const x = ((evt.clientX - box.left) / box.width) * W;
    const step = xs.domain[0] + ((x - M.l) / (W - M.l - M.r)) * (xs.domain[1] - xs.domain[0]);
    cross.setAttribute("x1", x);
    cross.setAttribute("x2", x);
    const lines = [`step ${Math.round(step)}`];
    for (const s of series) {
      const near = s.points.reduce((a, p) => (Math.abs(p[0] - step) < Math.abs(a[0] - step) ? p : a), s.points[0] || [0, NaN]);
      lines.push(`${s.key}: ${fmt(near[1], 5)} (measured, step ${near[0]})`);
    }
    showTip(evt, lines);
    if (onHover) onHover(step);
  });
  svg.addEventListener("mouseleave", hideTip);
  return svg;
}

function path(points, xs, ys, tf) {
  return points.map((p, i) => `${i ? "L" : "M"}${xs(p[0]).toFixed(1)},${ys(tf(p[1])).toFixed(1)}`).join("");
}

// Scatter: points [{x, y, run, label, key}] — linked by run (hover dims others, click selects).
export function scatter(container, points, { xLabel = "", yLabel = "", r = 3.5, colourBy = (p) => colourFor(p.run) } = {}) {
  const svg = frame(container);
  const xs = scaled(extent(points.map((p) => p.x)), [M.l, W - M.r]);
  const ys = scaled(extent(points.map((p) => p.y)), [H - M.b, M.t]);
  axes(svg, xs, ys, { xLabel, yLabel });
  const dots = points.map((p) => {
    const c = el("svg:circle", { cx: xs(p.x), cy: ys(p.y), r, fill: colourBy(p), class: "dot", "data-run": p.run });
    c.addEventListener("mouseenter", (evt) => {
      store.set({ hoverRun: p.run, hoverImage: p.key || null });
      showTip(evt, [p.label || p.run, `${xLabel}: ${fmt(p.x)}`, `${yLabel}: ${fmt(p.y)}`, "measured (score file)"]);
    });
    c.addEventListener("mouseleave", () => { store.set({ hoverRun: null, hoverImage: null }); hideTip(); });
    c.addEventListener("click", (evt) => (evt.shiftKey ? store.toggleFilter(p.run)
                                                       : store.set({ selectedRun: p.run, selectedImage: p.key || null })));
    svg.append(c);
    return c;
  });
  const sync = (s) => {
    const focus = s.hoverRun || s.selectedRun;
    for (const d of dots) {
      const run = d.getAttribute("data-run");
      const out = (focus && run !== focus) || (s.filterRuns.size && !s.filterRuns.has(run));
      d.classList.toggle("dim", Boolean(out));
      d.classList.toggle("sel", run === s.selectedRun);
    }
  };
  store.subscribe(sync);
  sync(store.get());
  return svg;
}

// Horizontal bars (compare rows): items [{key, value, run}].
export function bars(container, items, { label = "", digits = 4 } = {}) {
  const h = Math.max(60, 18 * items.length + 24);
  const svg = frame(container, W, h);
  const xs = scaled([Math.min(0, ...items.map((i) => i.value)), Math.max(...items.map((i) => i.value), 1e-9)], [190, W - 60]);
  items.forEach((it, k) => {
    const y = 12 + k * 18;
    const g = el("svg:g", { class: "bar", "data-run": it.run });
    g.append(el("svg:text", { x: 186, y: y + 11, "text-anchor": "end", text: it.key.length > 30 ? `…${it.key.slice(-29)}` : it.key }),
      el("svg:rect", { x: xs(0), y, width: Math.max(1, xs(it.value) - xs(0)), height: 13, fill: colourFor(it.run) }),
      el("svg:text", { x: xs(it.value) + 4, y: y + 11, text: fmt(it.value, digits) }));
    g.addEventListener("mouseenter", () => store.set({ hoverRun: it.run }));
    g.addEventListener("mouseleave", () => store.set({ hoverRun: null }));
    g.addEventListener("click", (evt) => (evt.shiftKey ? store.toggleFilter(it.run) : store.set({ selectedRun: it.run })));
    svg.append(g);
  });
  if (label) svg.append(el("svg:text", { x: W - 4, y: h - 4, "text-anchor": "end", class: "label", text: label }));
  const sync = (s) => {
    for (const g of svg.querySelectorAll(".bar")) {
      const run = g.getAttribute("data-run");
      g.classList.toggle("dim", Boolean((s.hoverRun || s.selectedRun) && run !== (s.hoverRun || s.selectedRun)));
    }
  };
  store.subscribe(sync);
  return svg;
}

// Parallel coordinates: rows [{run, values:{axis: number}}], axes [names]; colour by `colourAxis`.
export function parallel(container, rows, axesNames, { colourAxis } = {}) {
  const w = Math.max(W, 90 * axesNames.length), svg = frame(container, w, H);
  const xs = (k) => M.l + (k * (w - M.l - M.r)) / Math.max(1, axesNames.length - 1);
  const ys = Object.fromEntries(axesNames.map((a) => [a, scaled(extent(rows.map((r) => r.values[a])), [H - M.b, M.t + 12])]));
  const cs = colourAxis ? scaled(extent(rows.map((r) => r.values[colourAxis])), [0, 1]) : null;
  const lines = rows.map((r) => {
    const pts = axesNames.map((a, k) => (Number.isFinite(r.values[a]) ? `${xs(k)},${ys[a](r.values[a])}` : null)).filter(Boolean);
    const line = el("svg:polyline", { points: pts.join(" "), class: "pc", "data-run": r.run,
                                      stroke: cs ? seq(cs(r.values[colourAxis])) : colourFor(r.run) });
    line.addEventListener("mouseenter", (evt) => {
      store.set({ hoverRun: r.run });
      showTip(evt, [r.run, ...axesNames.map((a) => `${a}: ${fmt(r.values[a])}`)]);
    });
    line.addEventListener("mouseleave", () => { store.set({ hoverRun: null }); hideTip(); });
    line.addEventListener("click", (evt) => (evt.shiftKey ? store.toggleFilter(r.run) : store.set({ selectedRun: r.run })));
    svg.append(line);
    return line;
  });
  axesNames.forEach((a, k) => {
    svg.append(el("svg:line", { x1: xs(k), x2: xs(k), y1: M.t + 12, y2: H - M.b, class: "axis" }),
      el("svg:text", { x: xs(k), y: M.t + 6, "text-anchor": "middle", class: "label", text: a.length > 16 ? `${a.slice(0, 15)}…` : a }),
      el("svg:text", { x: xs(k) + 3, y: H - M.b + 12, class: "tick", text: fmt(ys[a].domain[0], 2) }),
      el("svg:text", { x: xs(k) + 3, y: M.t + 22, class: "tick", text: fmt(ys[a].domain[1], 2) }));
  });
  const sync = (s) => {
    const focus = s.hoverRun || s.selectedRun;
    for (const l of lines) {
      const run = l.getAttribute("data-run");
      l.classList.toggle("dim", Boolean((focus && run !== focus) || (s.filterRuns.size && !s.filterRuns.has(run))));
      l.classList.toggle("sel", run === s.selectedRun);
    }
  };
  store.subscribe(sync);
  sync(store.get());
  return svg;
}

// Persistence diagram: pairs [{birth, death, persistence, essential}].
export function persistenceDiagram(container, pairs) {
  const svg = frame(container, 300, 260);
  const lo = Math.min(...pairs.map((p) => p.birth)), hi = Math.max(...pairs.map((p) => p.death));
  const s = scaled([lo, hi], [M.l, 300 - M.r]), t = scaled([lo, hi], [260 - M.b, M.t]);
  axes(svg, s, t, { w: 300, h: 260, xLabel: "birth (loss)", yLabel: "death" });
  svg.append(el("svg:line", { x1: s(lo), y1: t(lo), x2: s(hi), y2: t(hi), class: "diag" }));
  const span = hi - lo || 1;
  for (const p of pairs) {
    const c = el("svg:circle", { cx: s(p.birth), cy: t(p.death), r: p.essential ? 6 : 4,
                                 class: p.persistence >= 0.05 * span ? "pd sig" : "pd" });
    c.addEventListener("mouseenter", (evt) => showTip(evt, [
      p.essential ? "essential class (global basin)" : "basin", `birth ${fmt(p.birth)}`, `death ${fmt(p.death)}`,
      `persistence ${fmt(p.persistence)}`, "computed: 0-dim sublevel persistence"]));
    c.addEventListener("mouseleave", hideTip);
    svg.append(c);
  }
  return svg;
}

// Heatmap / contour of a grid on a canvas with an optional trajectory polyline.
export function heatmap(container, grid, { trajectory = null, marker = null } = {}) {
  const { x, y, loss } = grid;
  const canvas = el("canvas", { width: x.length, height: y.length, class: "heat" });
  const ctx = canvas.getContext("2d");
  const [lo, hi] = extent(loss.flat());
  const img = ctx.createImageData(x.length, y.length);
  loss.forEach((row, i) => row.forEach((v, j) => {
    const rgb = seq((v - lo) / (hi - lo)).match(/\d+/g).map(Number);
    const o = ((y.length - 1 - i) * x.length + j) * 4;
    img.data.set([...rgb, 255], o);
  }));
  ctx.putImageData(img, 0, 0);
  const wrap = el("div", { class: "heatwrap" }, canvas);
  const svg = el("svg:svg", { viewBox: `0 0 ${x.length} ${y.length}`, class: "heatover", preserveAspectRatio: "none" });
  const sx = scaled([x[0], x[x.length - 1]], [0, x.length - 1]), sy = scaled([y[0], y[y.length - 1]], [y.length - 1, 0]);
  if (trajectory && trajectory.length) {
    svg.append(el("svg:polyline", { points: trajectory.map((p) => `${sx(p.x)},${sy(p.y)}`).join(" "), class: "traj" }));
  }
  if (marker) svg.append(el("svg:circle", { cx: sx(marker.x), cy: sy(marker.y), r: 1.2, class: "minmark" }));
  wrap.append(svg);
  container.replaceChildren(wrap);
  return wrap;
}

// Sortable table: columns [{key, label, fmt}], rows (objects with .run for linking).
export function table(container, columns, rows) {
  let sortKey = null, dir = -1;
  const render = () => {
    const sorted = sortKey ? [...rows].sort((a, b) => dir * ((a[sortKey] ?? -Infinity) - (b[sortKey] ?? -Infinity) ||
                                                             String(a[sortKey]).localeCompare(String(b[sortKey])))) : rows;
    const head = el("tr", {}, columns.map((c) => el("th", {
      text: c.label + (sortKey === c.key ? (dir < 0 ? " ▼" : " ▲") : ""),
      onclick: () => { dir = sortKey === c.key ? -dir : -1; sortKey = c.key; render(); } })));
    const body = sorted.map((r) => {
      const tr = el("tr", { "data-run": r.run }, columns.map((c) => el("td", { text: c.fmt ? c.fmt(r[c.key]) : r[c.key] ?? "—" })));
      tr.addEventListener("mouseenter", () => store.set({ hoverRun: r.run }));
      tr.addEventListener("mouseleave", () => store.set({ hoverRun: null }));
      tr.addEventListener("click", (evt) => (evt.shiftKey ? store.toggleFilter(r.run) : store.set({ selectedRun: r.run })));
      return tr;
    });
    container.replaceChildren(el("table", { class: "grid" }, el("thead", {}, head), el("tbody", {}, body)));
    sync(store.get());
  };
  const sync = (s) => {
    for (const tr of container.querySelectorAll("tbody tr")) {
      const run = tr.getAttribute("data-run");
      tr.classList.toggle("sel", run === s.selectedRun);
      tr.classList.toggle("hot", run === s.hoverRun);
      tr.classList.toggle("dim", Boolean(s.filterRuns.size && !s.filterRuns.has(run)));
    }
  };
  store.subscribe(sync);
  render();
}
