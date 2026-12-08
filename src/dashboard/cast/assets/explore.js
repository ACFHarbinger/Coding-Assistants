// Exploratory views: cast map, look groups, pairing graph, what-if designer.
"use strict";

function castMap(points, info, opts) {
  const W = 640, H = 420, pad = 46;
  const xs = points.map((p) => p.x), ys = points.map((p) => p.y);
  const span = (a) => Math.max(1e-6, Math.max(...a) - Math.min(...a));
  const sx = (v) => pad + ((v - Math.min(...xs)) / span(xs)) * (W - 2 * pad);
  const sy = (v) => pad + ((v - Math.min(...ys)) / span(ys)) * (H - 2 * pad);
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
  const at = Object.fromEntries(points.map((p) => [p.id, p]));
  for (const link of opts.links) {
    const a = at[link.a], b = at[link.b];
    if (!a || !b) continue;
    const line = svg("line", { x1: sx(a.x), y1: sy(a.y), x2: sx(b.x), y2: sy(b.y), stroke: cssVar(link.flagged ? "--crit" : "--rule"), "stroke-width": 1 + link.score * 3, "stroke-linecap": "round" });
    root.append(hover(line, `<b>${esc(info[link.a].label)} / ${esc(info[link.b].label)}</b><br>similarity ${link.score.toFixed(2)}${link.contexts.length ? "<br>" + esc(link.contexts.join(", ")) : ""}`));
  }
  for (const p of points) {
    const r = info[p.id], dim = opts.dim(p.id);
    const g = svg("g", { class: "hit", opacity: dim ? 0.3 : 1 });
    g.append(svg("circle", { cx: sx(p.x), cy: sy(p.y), r: 7, fill: opts.color(r.category), stroke: cssVar("--surface-1"), "stroke-width": 2 }));
    if (opts.selected(p.id)) g.append(svg("circle", { cx: sx(p.x), cy: sy(p.y), r: 10.5, fill: "none", stroke: cssVar("--text-primary"), "stroke-width": 1.5 }));
    g.append(svg("text", { x: sx(p.x) + 11, y: sy(p.y) + 4 }, r.label));
    hover(g, () => opts.html(p.id));
    g.addEventListener("click", () => opts.onPick(p.id));
    root.append(g);
  }
  return root;
}

function dendrogram(tree, info, opts) {
  const leaves = tree.order, rowH = 18, labelW = 130, W = 460, H = leaves.length * rowH + 26;
  const maxH = Math.max(0.01, ...tree.merges.map((m) => m.height));
  const x = (h) => labelW + (h / maxH) * (W - labelW - 16);
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
  const pos = {};
  const leafIndex = (id) => leaves.indexOf(id);
  leaves.forEach((id, i) => {
    const text = svg("text", { x: labelW - 8, y: i * rowH + 13, "text-anchor": "end", class: "hit" + (opts.dim(id) ? " dim" : ""), "font-weight": opts.selected(id) ? 700 : 400 }, info[id].label);
    text.addEventListener("click", () => opts.onPick(id));
    root.append(text);
  });
  const allIds = opts.ids;
  allIds.forEach((id, i) => { pos[i] = { x: x(0), y: leafIndex(id) * rowH + 9 }; });
  for (const m of tree.merges) {
    const a = pos[m.left], b = pos[m.right], mx = x(m.height);
    const path = svg("path", { d: `M${a.x},${a.y}H${mx}V${b.y}H${b.x}`, fill: "none", stroke: cssVar(m.height <= tree.cut ? "--series-1" : "--text-secondary"), "stroke-width": m.height <= tree.cut ? 2 : 1 });
    root.append(hover(path, `joined at distance ${m.height.toFixed(2)} (${m.size} characters)`));
    pos[m.id] = { x: mx, y: (a.y + b.y) / 2 };
  }
  const cx = x(Math.min(tree.cut, maxH));
  root.append(svg("line", { x1: cx, x2: cx, y1: 0, y2: H - 22, stroke: cssVar("--crit"), "stroke-dasharray": "4 3" }));
  root.append(svg("text", { x: cx + 4, y: H - 26, class: "dim" }, `look-group cut ${tree.cut}`));
  for (let t = 0; t <= 4; t++) root.append(svg("text", { x: x((maxH * t) / 4), y: H - 6, "text-anchor": "middle", class: "dim" }, ((maxH * t) / 4).toFixed(2)));
  return root;
}

// Force layout computed once, then nodes can be dragged.
function pairGraph(graph, opts) {
  const W = 640, H = 440, nodes = graph.nodes.map((n, i) => ({ ...n, x: W / 2 + 170 * Math.cos((i / graph.nodes.length) * 6.283), y: H / 2 + 150 * Math.sin((i / graph.nodes.length) * 6.283) }));
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const edges = graph.edges.filter((e) => byId[e.a] && byId[e.b]);
  for (let step = 0; step < 400; step++) {
    const k = 0.6 * (1 - step / 400) + 0.04;
    for (const a of nodes) {
      let fx = (W / 2 - a.x) * 0.05, fy = (H / 2 - a.y) * 0.07;
      for (const b of nodes) if (a !== b) {
        const dx = a.x - b.x, dy = a.y - b.y, d2 = Math.max(60, dx * dx + dy * dy);
        fx += (dx / d2) * 900; fy += (dy / d2) * 900;
      }
      a.fx = fx; a.fy = fy;
    }
    for (const e of edges) {
      const a = byId[e.a], b = byId[e.b], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - 95) * 0.06;
      a.fx += (dx / d) * f; a.fy += (dy / d) * f; b.fx -= (dx / d) * f; b.fy -= (dy / d) * f;
    }
    for (const n of nodes) { n.x = Math.max(60, Math.min(W - 90, n.x + n.fx * k)); n.y = Math.max(20, Math.min(H - 20, n.y + n.fy * k)); }
  }
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", style: "touch-action:none" });
  const lines = edges.map((e) => {
    const line = svg("line", { stroke: cssVar(e.mirrored && e.gate_match ? "--text-secondary" : "--crit"), "stroke-width": 2.5, class: "hit", "stroke-dasharray": e.gate == null ? "3 4" : e.status === "draft" ? "7 4" : null });
    hover(line, `<b>${esc(e.a_label)} / ${esc(e.b_label)}</b><br>gate: ${esc(e.gate || "not decided")}${e.status ? "<br>status: " + esc(e.status) : ""}${e.mirrored ? "" : "<br>listed on one card only"}`);
    root.append(line);
    return { e, line };
  });
  const place = () => {
    for (const { e, line } of lines) {
      const a = byId[e.a], b = byId[e.b];
      line.setAttribute("x1", a.x); line.setAttribute("y1", a.y); line.setAttribute("x2", b.x); line.setAttribute("y2", b.y);
    }
    for (const n of nodes) n.g.setAttribute("transform", `translate(${n.x},${n.y})`);
  };
  for (const n of nodes) {
    n.g = svg("g", { class: "hit", opacity: opts.dim(n.id) ? 0.3 : 1 },
      svg("circle", { r: 8, fill: n.degree ? opts.color(n.category) : cssVar("--surface-1"), stroke: n.degree ? cssVar("--surface-1") : opts.color(n.category), "stroke-width": 2 }),
      opts.selected(n.id) ? svg("circle", { r: 11.5, fill: "none", stroke: cssVar("--text-primary"), "stroke-width": 1.5 }) : null,
      svg("text", { x: 12, y: 4 }, n.label));
    hover(n.g, `<b>${esc(n.label)}</b><br>${n.degree} pair(s)`);
    let drag = null;
    n.g.addEventListener("pointerdown", (ev) => { drag = { moved: false }; n.g.setPointerCapture(ev.pointerId); });
    n.g.addEventListener("pointermove", (ev) => {
      if (!drag) return;
      const box = root.getBoundingClientRect();
      n.x = ((ev.clientX - box.left) / box.width) * W; n.y = ((ev.clientY - box.top) / box.height) * H; drag.moved = true; place();
    });
    n.g.addEventListener("pointerup", () => { if (drag && !drag.moved) opts.onPick(n.id); drag = null; });
    root.append(n.g);
  }
  place();
  return root;
}

// Similarity between two value maps, the same rule as the Python side.
function featureSet(values, feat) {
  const out = new Set();
  for (let i = 0; i < feat.fields.length; i++) {
    const v = values[feat.fields[i]];
    if (v == null) { if (i === 0) return null; continue; }
    for (const item of Array.isArray(v) ? v : [v]) out.add(String(item).toLowerCase());
  }
  return out;
}
function similarity(a, b, feats) {
  let got = 0, compared = 0, total = 0;
  for (const feat of feats) {
    total += feat.weight;
    const sa = featureSet(a, feat), sb = featureSet(b, feat);
    if (!sa || !sb) continue;
    const union = new Set([...sa, ...sb]);
    if (!union.size) continue;
    got += (feat.weight * [...sa].filter((x) => sb.has(x)).length) / union.size;
    compared += feat.weight;
  }
  return { score: compared ? got / compared : null, compared: total ? compared / total : 0 };
}
function normEntropy(counts, k) {
  const total = counts.reduce((a, b) => a + b, 0);
  if (!total || k < 2) return 0;
  return -counts.filter((c) => c).reduce((h, c) => h + (c / total) * Math.log(c / total), 0) / Math.log(k);
}
