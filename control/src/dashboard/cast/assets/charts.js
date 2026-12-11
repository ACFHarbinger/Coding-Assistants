// Small chart helpers: plain DOM and SVG, no library, nothing fetched.
"use strict";
const SVGNS = "http://www.w3.org/2000/svg";
function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null) node.append(kid);
  return node;
}
function svg(tag, attrs, ...kids) {
  const node = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v != null) node.setAttribute(k, v);
  }
  for (const kid of kids.flat()) if (kid != null) node.append(kid);
  return node;
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (x) => Math.round(x * 100) + "%";
const cssVar = (name) => getComputedStyle(document.body).getPropertyValue(name).trim();

const tip = {
  node: null,
  show(evt, html) {
    this.node = this.node || document.getElementById("tip");
    this.node.innerHTML = html;
    this.node.hidden = false;
    const r = this.node.getBoundingClientRect();
    const x = Math.min(evt.clientX + 14, window.innerWidth - r.width - 8);
    const y = evt.clientY + 16 + r.height > window.innerHeight ? evt.clientY - r.height - 10 : evt.clientY + 16;
    this.node.style.left = Math.max(4, x) + "px";
    this.node.style.top = Math.max(4, y) + "px";
  },
  hide() { if (this.node) this.node.hidden = true; },
};
function hover(node, html) {
  node.addEventListener("mousemove", (e) => tip.show(e, typeof html === "function" ? html() : html));
  node.addEventListener("mouseleave", () => tip.hide());
  return node;
}

function hexToRgb(hex) {
  const m = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
}
// One-hue sequential ramp between the two theme stops; t in [0, 1].
function seqColor(t) {
  const a = hexToRgb(cssVar("--seq-lo")), b = hexToRgb(cssVar("--seq-hi"));
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * Math.max(0, Math.min(1, t))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function textOn(t) {
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  return (t > 0.55) !== dark ? "#ffffff" : "#191919";
}

// Horizontal stacked bars. rows: [{label, segments:[{key,count,color}], count, mark, ids, selected, html}]
function barChart(rows, opts = {}) {
  const W = opts.width || 320, labelW = opts.labelW || 96, rowH = 17, gap = 3;
  const max = Math.max(1, ...rows.map((r) => r.count));
  const plotW = W - labelW - (opts.tail || 78);
  const root = svg("svg", { viewBox: `0 0 ${W} ${rows.length * (rowH + gap) + 2}`, role: "img" });
  rows.forEach((row, i) => {
    const y = i * (rowH + gap) + 1;
    const g = svg("g", { class: opts.onPick && row.count ? "hit" : "" });
    g.append(svg("text", { x: labelW - 6, y: y + 12, "text-anchor": "end", class: row.muted ? "dim" : "" }, row.label));
    let x = labelW;
    row.segments.filter((s) => s.count).forEach((seg, j, all) => {
      const w = (seg.count / max) * plotW;
      const last = j === all.length - 1;
      g.append(svg("rect", { x, y, width: Math.max(1, w - (last ? 0 : 2)), height: rowH - 4, rx: last ? 3 : 0, fill: seg.color }));
      x += w;
    });
    if (!row.count) g.append(svg("line", { x1: labelW, x2: labelW + 6, y1: y + 6.5, y2: y + 6.5, class: "rule" }));
    if (row.selected) g.append(svg("rect", { x: labelW, y: y + rowH - 3, width: (row.selected / max) * plotW, height: 2.5, fill: cssVar("--text-primary") }));
    g.append(svg("text", { x: x + 5, y: y + 11, class: "dim" }, row.count + (row.mark ? " " + row.mark : "")));
    g.append(svg("rect", { x: 0, y: y - 1, width: W, height: rowH + 1, fill: "transparent" }));
    hover(g, row.html || `<b>${esc(row.label)}</b>: ${row.count}`);
    if (opts.onPick && row.count) g.addEventListener("click", () => opts.onPick(row));
    root.append(g);
  });
  return root;
}

// Vertical stacked columns for the age histogram.
function columnChart(cols, opts = {}) {
  const W = 640, H = 200, padL = 28, padB = 26, padT = 8;
  const max = Math.max(1, ...cols.map((c) => c.count));
  const bw = (W - padL - 8) / cols.length;
  const y = (v) => padT + (H - padT - padB) * (1 - v / max);
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
  for (let t = 0; t <= max; t += Math.max(1, Math.ceil(max / 4))) {
    root.append(svg("line", { x1: padL, x2: W - 8, y1: y(t), y2: y(t), class: "rule" }), svg("text", { x: padL - 6, y: y(t) + 4, "text-anchor": "end", class: "dim" }, t));
  }
  cols.forEach((col, i) => {
    const x = padL + i * bw + 3;
    const g = svg("g", { class: col.count ? "hit" : "" });
    let acc = 0;
    col.segments.filter((s) => s.count).forEach((seg, j, all) => {
      const top = y(acc + seg.count), h = y(acc) - top;
      g.append(svg("rect", { x, y: top + (j === all.length - 1 ? 0 : 2), width: bw - 6, height: Math.max(1, h - (j === all.length - 1 ? 0 : 2)), rx: j === all.length - 1 ? 3 : 0, fill: seg.color }));
      acc += seg.count;
    });
    if (col.count) g.append(svg("text", { x: x + (bw - 6) / 2, y: y(col.count) - 4, "text-anchor": "middle" }, col.count + (col.mark || "")));
    g.append(svg("text", { x: x + (bw - 6) / 2, y: H - 8, "text-anchor": "middle", class: "dim" }, col.label));
    g.append(svg("rect", { x: x - 3, y: padT, width: bw, height: H - padT, fill: "transparent" }));
    hover(g, col.html);
    if (opts.onPick && col.count) g.addEventListener("click", () => opts.onPick(col));
    root.append(g);
  });
  return root;
}

// Square matrix heatmap. value(i, j) -> number in [0,1] or null.
function heatmap(labels, value, opts = {}) {
  const n = labels.length, labelW = opts.labelW || 120, cell = Math.max(14, Math.min(30, (720 - labelW) / Math.max(n, 1)));
  const W = labelW + n * cell + 4, H = labelW + n * cell + 4;
  const max = opts.max || 1;
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", style: `max-width:${W}px` });
  labels.forEach((lab, i) => {
    const cls = opts.dim && opts.dim(i) ? "dim" : "";
    root.append(svg("text", { x: labelW - 6, y: labelW + i * cell + cell / 2 + 4, "text-anchor": "end", class: cls, "font-weight": opts.bold && opts.bold(i) ? 700 : 400 }, lab));
    root.append(svg("text", { transform: `translate(${labelW + i * cell + cell / 2 + 4},${labelW - 6}) rotate(-55)`, class: cls, "font-weight": opts.bold && opts.bold(i) ? 700 : 400 }, lab));
  });
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    if (i === j && !opts.diagonal) continue;
    const v = value(i, j);
    const t = v == null ? null : v / max;
    const rect = svg("rect", { x: labelW + j * cell + 1, y: labelW + i * cell + 1, width: cell - 2, height: cell - 2, rx: 2, class: "hit",
      fill: t == null ? "none" : seqColor(t), stroke: t == null ? cssVar("--rule") : "none", "stroke-dasharray": t == null ? "2 2" : null });
    hover(rect, () => opts.html(i, j, v));
    if (opts.onPick) rect.addEventListener("click", () => opts.onPick(i, j, v));
    root.append(rect);
    if (opts.mark && opts.mark(i, j)) root.append(svg("circle", { cx: labelW + j * cell + cell / 2, cy: labelW + i * cell + cell / 2, r: 2.5, fill: textOn(t || 0), "pointer-events": "none" }));
  }
  return root;
}
function seqLegend(lo, hi) {
  return el("div", { class: "legend" }, el("span", {}, lo), el("span", { style: `display:inline-block;width:120px;height:10px;border-radius:2px;background:linear-gradient(90deg,${seqColor(0)},${seqColor(1)})` }), el("span", {}, hi));
}
