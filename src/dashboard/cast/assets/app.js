// Page state and sections. Everything is drawn from the JSON embedded in the page.
"use strict";
const DATA = JSON.parse(document.getElementById("data").textContent);
const CFG = DATA.meta.config;
const FIELD = Object.fromEntries(DATA.meta.fields.map((f) => [f.path, f]));
const state = { category: "all", forms: "base", sel: new Set(), pair: null, fieldsAsTable: false, what: {}, find: "" };
const TBD = "TBD", UNSET = "(unset)";
// Colour follows the category's place in the schema, so a filter never repaints the survivors.
const catColor = (c) => cssVar("--series-" + ((DATA.meta.category_order.indexOf(c) % 8) + 1));
const short = (path) => path.split(".").pop().replace(/_/g, " ");
const view = () => DATA.views[`${state.category}/${state.forms}`];
const records = () => DATA.records.filter((r) => (state.forms === "forms" || !r.form) && (state.category === "all" || r.category === state.category));
const info = () => Object.fromEntries(records().map((r) => [r.id, r]));
const isSel = (id) => state.sel.has(id);
const isDim = (id) => state.sel.size > 0 && !state.sel.has(id);
function pick(ids, label) {
  const same = ids.length === state.sel.size && ids.every((i) => state.sel.has(i));
  state.sel = new Set(same ? [] : ids);
  state.selLabel = same ? "" : label;
  render();
}
function swatchFor(name) {
  const key = Object.keys(CFG.swatches || {}).filter((k) => String(name).toLowerCase().includes(k)).sort((a, b) => b.length - a.length)[0];
  return key ? CFG.swatches[key] : null;
}
function legend() {
  return el("div", { class: "legend" }, Object.keys(view().by_category).map((c) => el("span", {}, el("i", { style: `background:${catColor(c)}` }), `${c} (${view().by_category[c]})`)));
}
function section(id, title, sub, ...body) {
  return el("section", { id }, el("h2", {}, title), sub ? el("p", { class: "sub" }, sub) : null, ...body);
}
const segs = (byCat) => DATA.meta.category_order.filter((c) => byCat[c]).map((c) => ({ key: c, count: byCat[c], color: catColor(c) }));
const who = (ids) => { const m = info(); return ids.map((i) => (m[i] ? m[i].label : i)); };
const names = (ids, n = 6) => { const all = who(ids); return esc(all.slice(0, n).join(", ")) + (all.length > n ? ` +${all.length - n} more` : ""); };

function overview(v) {
  const samey = v.diversity.find((d) => d.score != null);
  const gaps = Object.values(v.coverage).reduce((a, c) => a + c.gaps.length, 0);
  const crowd = Object.values(v.coverage).reduce((a, c) => a + c.crowded.length, 0);
  const tile = (n, text) => el("div", { class: "tile" }, el("b", {}, n), el("span", {}, text));
  return section("overview", "Overview", `${DATA.meta.cards} cards, ${DATA.meta.forms} forms. Click any bar, band, dot or name to select those characters; the selection is highlighted in every section.`,
    el("div", { class: "tiles" }, tile(v.n, "characters in view"), tile(gaps, "allowed values nobody has"), tile(crowd, "crowded values"),
      tile(v.lookalikes.flagged.length, "look-alike pairs that share a place or scene"), tile(v.tbd.total, "undecided values"),
      tile(samey ? samey.score.toFixed(2) : "–", samey ? `least diverse field: ${short(samey.path)}` : "no field judged yet")), legend());
}

function designNext(v) {
  const d = v.design_next, items = [];
  if (d.empty_age_bands.length) items.push(el("li", {}, `No characters aged ${d.empty_age_bands.join(", ")}.`));
  for (const t of d.take) items.push(el("li", {}, el("code", {}, t.path), `: ${t.unused ? "nobody has" : "few have"} `, t.values.map((x) => el("span", { class: "chip gap" }, String(x))), el("span", { class: "note" }, ` diversity +${t.gain.toFixed(2)}`)));
  return section("next", "What to design next", "Trait values a new character could take to raise the cast's diversity the most, best first. Crowded values are the ones to steer away from.",
    el("ul", { class: "plain" }, items.length ? items : el("li", {}, "Nothing stands out.")),
    d.avoid.length ? el("p", { class: "sub", style: "margin-top:10px" }, "Already crowded: ", d.avoid.map((a) => el("span", { class: "chip crowd" }, `${short(a.path)} = ${a.value} (${pct(a.share)})`))) : null);
}

function fieldCard(v, f) {
  const c = v.counts[f.path], cov = v.coverage[f.path];
  const gaps = new Set(cov ? cov.gaps : []), crowded = new Set(cov ? cov.crowded.map((x) => x.value) : []);
  const rowsOf = (x, extra) => ({ label: String(x.value), count: x.count, segments: segs(x.by_category), ids: x.ids, selected: x.ids.filter(isSel).length,
    mark: crowded.has(x.value) ? "▲ crowded" : gaps.has(x.value) ? "○ gap" : "", muted: !x.count,
    html: `<b>${esc(short(f.path))} = ${esc(x.value)}</b><br>${x.count} of ${c.n} (${pct(x.share)})${x.count ? "<br>" + names(x.ids) : ""}`, ...extra });
  let values = c.values;
  if (f.kind === "tags") values = values.slice(0, 12);
  const rows = values.map((x) => rowsOf(x));
  if (c.tbd.count) rows.push(rowsOf(c.tbd, { segments: [{ key: "tbd", count: c.tbd.count, color: cssVar("--rule") }] }));
  if (c.unset.count && c.unset.count < c.n) rows.push(rowsOf(c.unset, { segments: [{ key: "unset", count: c.unset.count, color: cssVar("--surface-2") }], muted: true }));
  const div = v.diversity.find((d) => d.path === f.path);
  return el("div", { class: "card" }, el("h3", {}, f.path),
    el("div", { class: "meta" }, `${c.decided} decided` + (div && div.score != null ? ` · diversity ${div.score.toFixed(2)}` : "") + (cov && cov.gaps.length ? ` · ${cov.gaps.length} gaps` : "")),
    barChart(rows, { onPick: (row) => pick(row.ids, `${short(f.path)} = ${row.label}`) }));
}
function fieldTable(v) {
  const rows = [];
  for (const f of DATA.meta.fields) {
    const c = v.counts[f.path];
    for (const x of [...c.values, c.tbd, c.unset]) if (x.count || f.kind !== "tags") rows.push(el("tr", {}, el("td", {}, f.path), el("td", {}, String(x.value)), el("td", { class: "num" }, x.count), el("td", { class: "num" }, pct(x.share)), el("td", {}, Object.entries(x.by_category).map(([k, n]) => `${k} ${n}`).join(", "))));
  }
  return el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ["Field", "Value", "Count", "Share", "By category"].map((h) => el("th", {}, h)))), el("tbody", {}, rows)));
}
function fields(v) {
  const toggle = el("button", { onclick: () => { state.fieldsAsTable = !state.fieldsAsTable; render(); } }, state.fieldsAsTable ? "Show charts" : "Show as table");
  return section("fields", "Traits", "One chart per field the schema lets us count, stacked by category. ○ marks an allowed value nobody has, ▲ a crowded one. TBD is kept as its own bar. The dark underline is the current selection.",
    toggle, legend(), state.fieldsAsTable ? fieldTable(v) : el("div", { class: "grid" }, DATA.meta.fields.filter((f) => v.counts[f.path].unset.count < v.n || !v.n).map((f) => fieldCard(v, f))));
}

function ageSection(v) {
  const a = v.age, o = a.overall;
  const cols = a.bands.map((b) => ({ label: b.label, count: b.count, ids: b.ids, segments: segs(b.by_category), mark: b.estimated ? "*" : "",
    html: `<b>${b.label}</b>: ${b.count}${b.estimated ? ` (${b.estimated} estimated)` : ""}${b.count ? "<br>" + names(b.ids) : ""}` }));
  const stats = el("table", {}, el("thead", {}, el("tr", {}, ["Category", "n", "Mean", "Median", "Range"].map((h) => el("th", {}, h)))),
    el("tbody", {}, Object.entries({ all: o, ...a.by_category }).filter(([, s]) => s.n).map(([c, s]) => el("tr", {}, el("td", {}, c), el("td", { class: "num" }, s.n), el("td", { class: "num" }, s.mean), el("td", { class: "num" }, s.median), el("td", { class: "num" }, `${s.min}–${s.max}`)))));
  return section("age", "Age", `Five-year bands across ${DATA.meta.age_range.join("–")}. * marks a band holding an age estimated from apparent age (${a.estimated_ids.length} in view). ${a.tbd_ids.length} with no age at all.`,
    el("div", { class: "two" }, columnChart(cols, { onPick: (c) => pick(c.ids, `age ${c.label}`) }), stats));
}

function diversitySection(v) {
  const rows = v.diversity.filter((d) => d.score != null).map((d) => ({ label: short(d.path), count: Math.round(d.score * 100) / 100, segments: [{ count: d.score, color: cssVar("--series-1") }],
    html: `<b>${esc(d.path)}</b><br>normalised entropy ${d.score.toFixed(2)}<br>${d.used} of ${d.possible} values used, ${d.decided} decided` }));
  return el("div", {}, el("h3", {}, "Diversity by field"), el("p", { class: "sub" }, "Normalised entropy: 0 means everyone shares one value, 1 means an even spread over every allowed value. Most samey first."), barChart(rows, { labelW: 110 }));
}
function raritySection(v) {
  const rows = v.rarity.map((r) => ({ label: r.label, count: r.bits, ids: [r.id], selected: 0, segments: [{ count: r.bits, color: catColor(r.category) }],
    html: `<b>${esc(r.label)}</b><br>${r.bits.toFixed(2)} bits of surprise on average over ${r.fields} fields<br>rarest: ${esc(short(r.rarest.path))} = ${esc(r.rarest.value)}` }));
  return el("div", {}, el("h3", {}, "How unusual each character is"), el("p", { class: "sub" }, "Average surprise of a character's decided values, in bits. High means the character's traits are rare in this cast; low means a build from the cast's most common values."), barChart(rows, { labelW: 130, onPick: (row) => pick(row.ids, row.label) }));
}

function pairDetail(p) {
  if (!p) return el("p", { class: "note" }, "Click a cell to compare two characters feature by feature.");
  return el("div", {}, el("h3", {}, `${p.a_label} / ${p.b_label}: ${p.score.toFixed(2)}`),
    el("p", { class: "note" }, `${pct(p.compared)} of the feature weight is decided for both.` + (p.contexts.length ? ` Shares: ${p.contexts.join(", ")}.` : "")),
    el("table", {}, el("tbody", {}, p.features.map((f) => el("tr", {}, el("td", {}, f.name), el("td", { class: "num" }, f.match.toFixed(2)), el("td", {}, f.shared.join(", ") || "–"))))));
}
function lookSection(v) {
  const L = v.lookalikes, order = v.clusters.order.map((id) => L.ids.indexOf(id)).filter((i) => i >= 0);
  const key = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
  const pairs = Object.fromEntries(L.pairs.map((p) => [key(p.a, p.b), p]));
  const max = Math.max(0.01, ...L.pairs.map((p) => p.score));
  const map = heatmap(order.map((i) => L.labels[i]), (i, j) => L.matrix[order[i]][order[j]], { max,
    bold: (i) => isSel(L.ids[order[i]]), dim: (i) => isDim(L.ids[order[i]]),
    mark: (i, j) => { const p = pairs[key(L.ids[order[i]], L.ids[order[j]])]; return p && p.flagged; },
    html: (i, j, val) => { const p = pairs[key(L.ids[order[i]], L.ids[order[j]])]; return `<b>${esc(L.labels[order[i]])} / ${esc(L.labels[order[j]])}</b><br>` + (val == null ? "not scored: too many visual fields TBD" : `similarity ${val.toFixed(2)}${p && p.contexts.length ? "<br>" + esc(p.contexts.join(", ")) : ""}`); },
    onPick: (i, j) => { state.pair = pairs[key(L.ids[order[i]], L.ids[order[j]])] || null; state.sel = new Set([L.ids[order[i]], L.ids[order[j]]]); state.selLabel = "pair"; render(); } });
  const list = el("table", {}, el("thead", {}, el("tr", {}, ["Pair", "Score", "Shares"].map((h) => el("th", {}, h)))), el("tbody", {}, L.closest.map((p) => el("tr", { class: p.flagged ? "sel" : "" }, el("td", {}, `${p.a_label} / ${p.b_label}`), el("td", { class: "num" }, p.score.toFixed(2)), el("td", {}, p.contexts.join(", ") || "–")))));
  return section("look", "Look-alikes", `Weighted overlap of the visual stats (hair, eyes, skin, build, bust, palette, features). Rows are ordered so similar characters sit together. Dashed cells could not be scored (${L.skipped} pairs have too many TBD fields). A dot marks a pair above ${CFG.lookalike.flag_threshold} that shares a place, squad or scene.`,
    el("div", { class: "two" }, el("div", {}, map, seqLegend("0", max.toFixed(2))), el("div", {}, pairDetail(state.pair), el("h3", { style: "margin-top:14px" }, "Closest pairs"), list)));
}

function mapSection(v) {
  const L = v.lookalikes, m = info();
  const links = L.pairs.filter((p) => p.score >= Math.max(0.25, CFG.lookalike.flag_threshold / 2)).slice(0, 2 * L.ids.length);
  const chart = castMap(v.map.points, m, { links, color: catColor, dim: isDim, selected: isSel, onPick: (id) => pick([id], m[id].label),
    html: (id) => { const near = L.pairs.filter((p) => p.a === id || p.b === id).slice(0, 3); return `<b>${esc(m[id].label)}</b>` + near.map((p) => `<br>${esc(p.a === id ? p.b_label : p.a_label)} ${p.score.toFixed(2)}`).join(""); } });
  const groups = v.clusters.groups.length ? v.clusters.groups.map((g) => el("span", { class: "chip crowd" }, who(g).join(" + "))) : el("span", { class: "note" }, "No two characters are close enough to form a look group.");
  return section("map", "Cast map and look groups", `Left: the cast flattened to two dimensions so that similar-looking characters land near each other (classical scaling; the two axes keep ${v.map.explained == null ? "–" : pct(v.map.explained)} of the spread, so treat distances as a sketch). Lines join the closest pairs. Right: the same distances as a merge tree; branches joined left of the red line would read as one look.`,
    legend(), el("div", { class: "two" }, chart, dendrogram(v.clusters, m, { ids: L.ids, dim: isDim, selected: isSel, onPick: (id) => pick([id], m[id].label) })), el("p", { class: "sub", style: "margin-top:8px" }, "Look groups: ", groups));
}

function linksSection(v) {
  const rows = v.associations.slice(0, 14).map((a) => ({ label: `${short(a.a)} × ${short(a.b)}`, count: a.v, segments: [{ count: a.v, color: cssVar("--series-3") }],
    html: `<b>${esc(a.a)} × ${esc(a.b)}</b><br>Cramér's V ${a.v.toFixed(2)} over ${a.n} characters<br>most common: ${esc(a.most_common.a)} + ${esc(a.most_common.b)} (${a.most_common.count})` }));
  return section("links", "Sameness, rarity and trait links", null, el("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(320px,1fr))" }, diversitySection(v), raritySection(v),
    el("div", {}, el("h3", {}, "Traits that travel together"), el("p", { class: "sub" }, "Bias-corrected Cramér's V between two fields: 1 means one predicts the other. With a cast this small, read it as a prompt to look, not as a finding."), rows.length ? barChart(rows, { labelW: 170, width: 360 }) : el("p", { class: "note" }, "Not enough decided values yet."))));
}

function matrixSection(v) {
  const m = info(), cols = [...new Set(CFG.lookalike.features.flatMap((f) => f.fields).filter((p) => FIELD[p] && FIELD[p].kind === "enum"))];
  const share = (p, val) => { const c = v.counts[p], x = c.values.find((y) => y.value === val); return x && c.decided ? x.count / c.decided : 0; };
  const body = v.clusters.order.filter((id) => m[id]).map((id) => el("tr", { class: isSel(id) ? "sel" : isDim(id) ? "dimmed" : "" },
    el("td", { style: "cursor:pointer", onclick: () => pick([id], m[id].label) }, m[id].label),
    cols.map((p) => { const val = m[id].values[p]; if (val == null) return el("td", { class: "tbd" }, val === null ? "TBD" : ""); const t = share(p, val); return hover(el("td", { style: `background:${seqColor(t)};color:${textOn(t)}` }, String(val)), `<b>${esc(short(p))} = ${esc(val)}</b><br>${pct(t)} of decided characters`); })));
  return section("matrix", "Cast matrix", "Every character against the visual fields, in look-alike order. The darker a cell, the more of the cast shares that value, so dark columns are crowded and pale cells are what makes someone distinct. Hatched cells are TBD.",
    el("div", { class: "scroll" }, el("table", { class: "matrix" }, el("thead", {}, el("tr", {}, el("th", {}, ""), cols.map((p) => el("th", {}, short(p))))), el("tbody", {}, body))));
}

function paletteSection(v) {
  const clash = {};
  for (const c of v.palettes.clashes) for (const g of c.where) for (const id of [c.a, c.b]) (clash[g + id] = clash[g + id] || new Set(c.shared_named)), c.shared_named.forEach((n) => clash[g + id].add(n));
  const chipFor = (name, bad) => { const hex = swatchFor(name); return el("span", { class: "pal" + (bad ? " clash" : "") }, el("i", { style: hex ? `background:${hex}` : "" }), name); };
  const groups = v.palettes.grid.map((g) => el("div", { class: "card" }, el("h3", {}, g.group), g.members.map((mem) => el("div", { class: "swrow" }, el("span", { class: "name" }, mem.label),
    mem.named.map((n) => chipFor(n, clash[g.group + mem.id] && clash[g.group + mem.id].has(String(n).toLowerCase()))), mem.named.length ? null : el("span", { class: "note" }, "palette TBD")))));
  const list = v.palettes.clashes.map((c) => el("li", {}, `${c.a_label} / ${c.b_label} (${c.where.join("; ")}): ${c.shared_named.join(", ") || "same main colour " + c.same_main}`));
  return section("palettes", "Palettes by place", "Named palettes of the characters who share a wing or location. A red outline marks a colour two of them share. Swatches are approximations from the colour word; outlined swatches have no known colour word.",
    el("div", { class: "grid" }, groups.length ? groups : el("p", { class: "note" }, "Nobody in view has a wing or location.")), list.length ? el("ul", { class: "plain", style: "margin-top:10px" }, list) : el("p", { class: "note" }, "No shared colours within a place."));
}

function romanceSection(v) {
  const r = v.romance, m = Object.fromEntries(r.nodes.map((n) => [n.id, n.label]));
  const issues = [...r.one_sided.map((o) => `${m[o.from]} lists ${m[o.to] || o.to}, not the other way round`), ...r.no_gate.map((e) => `${e.a_label} / ${e.b_label}: no gate yet`), ...r.missing_targets.map((o) => `${m[o.from]} lists ${o.to}, who has no card`)];
  return section("pairs", "Pairing graph", "Who pairs with whom. Drag a node to untangle; hover a line for its gate. Long dashes are draft pairs, short dashes have no gate yet, hollow nodes have no pairs.",
    el("div", { class: "two" }, r.nodes.length ? pairGraph(r, { color: catColor, dim: isDim, selected: isSel, onPick: (id) => pick([id], m[id]) }) : el("p", { class: "note" }, "No characters in view."),
      el("div", {}, el("h3", {}, "No pairs"), el("p", {}, r.unpaired.map((i) => el("span", { class: "chip" }, m[i])), r.unpaired.length ? null : "Everyone has at least one."), el("h3", {}, "To settle"), issues.length ? el("ul", { class: "plain" }, issues.map((t) => el("li", {}, t))) : el("p", { class: "note" }, "Nothing open."),
        el("h3", { style: "margin-top:12px" }, "Pairs and gates"), el("div", { class: "scroll", style: "max-height:260px" }, el("table", {}, el("tbody", {}, r.edges.map((e) => el("tr", { class: isSel(e.a) && isSel(e.b) ? "sel" : "", style: "cursor:pointer", onclick: () => pick([e.a, e.b], "pair") }, el("td", {}, `${e.a_label} / ${e.b_label}`), el("td", {}, e.gate || "no gate yet"), el("td", { class: "note" }, e.status || "")))))))));
}

function tbdSection(v) {
  const t = v.tbd;
  const chars = el("table", {}, el("thead", {}, el("tr", {}, ["Character", "Undecided", "Blocking", "Fields"].map((h) => el("th", {}, h)))), el("tbody", {}, t.characters.filter((c) => c.count).map((c) => el("tr", { class: isSel(c.id) ? "sel" : isDim(c.id) ? "dimmed" : "" },
    el("td", { style: "cursor:pointer", onclick: () => pick([c.id], c.label) }, c.label), el("td", { class: "num" }, c.count), el("td", { class: "num" }, c.score), el("td", {}, [...c.null, ...c.open_with_value.map((p) => p + " (open)")].join(", "))))));
  const flds = el("table", {}, el("thead", {}, el("tr", {}, ["Field", "Characters", "Blocking"].map((h) => el("th", {}, h)))), el("tbody", {}, t.fields.map((f) => hover(el("tr", { style: "cursor:pointer", onclick: () => pick(f.ids, `${f.path} undecided`) }, el("td", {}, f.path), el("td", { class: "num" }, f.count), el("td", { class: "num" }, f.score)), names(f.ids, 10)))));
  return section("tbd", "Still to decide", `${t.total} undecided values: null, or named in a card's open list. Blocking is the count times the field's weight in the look-alike check, so the top rows unblock the most statistics.`,
    el("div", { class: "two" }, el("div", { class: "scroll" }, chars), el("div", { class: "scroll" }, flds)));
}

function whatIf(v) {
  const cov = CFG.coverage, skip = new Set([...(cov.exclude_fields || []), ...(CFG.design_next.exclude_fields || [])]);
  const paths = [...new Set([...CFG.lookalike.features.flatMap((f) => f.fields), ...DATA.meta.fields.filter((f) => f.kind === "enum" && !skip.has(f.path)).map((f) => f.path)])].filter((p) => FIELD[p] && FIELD[p].kind !== "tags");
  const controls = paths.map((p) => {
    const f = FIELD[p], c = v.counts[p], multi = f.kind === "multi";
    const sel = el("select", { multiple: multi, size: multi ? 4 : null, onchange: (e) => { state.what[p] = multi ? [...e.target.selectedOptions].map((o) => o.value) : e.target.value || null; if (multi && !state.what[p].length) state.what[p] = null; render(); } },
      multi ? null : el("option", { value: "" }, "(undecided)"), f.values.map((val) => { const n = (c.values.find((x) => x.value === val) || { count: 0 }).count; const cur = state.what[p]; return el("option", { value: val, selected: multi ? (cur || []).includes(String(val)) : String(cur) === String(val) }, `${val} (${n})`); }));
    return el("label", {}, p, sel);
  });
  const rows = [];
  let total = 0;
  for (const p of paths) {
    const f = FIELD[p], val = state.what[p];
    if (f.kind !== "enum" || val == null || skip.has(p)) continue;
    const c = v.counts[p], counts = c.values.map((x) => x.count), i = c.values.findIndex((x) => String(x.value) === String(val));
    const before = normEntropy(counts, f.values.length); counts[i] += 1;
    const delta = normEntropy(counts, f.values.length) - before; total += delta;
    const crowded = (v.coverage[p] ? v.coverage[p].crowded : []).some((x) => String(x.value) === String(val));
    rows.push(el("tr", {}, el("td", {}, p), el("td", {}, String(val)), el("td", { class: "num" }, c.values[i].count), el("td", { class: "num " + (delta >= 0 ? "delta-pos" : "delta-neg") }, (delta >= 0 ? "+" : "") + delta.toFixed(3)), el("td", {}, c.values[i].count === 0 ? "fills a gap" : crowded ? "already crowded" : "")));
  }
  const near = records().map((r) => ({ r, ...similarity(state.what, r.values, CFG.lookalike.features) })).filter((x) => x.score != null && x.compared >= 0.2).sort((a, b) => b.score - a.score).slice(0, 5);
  const suggest = el("button", { onclick: () => { for (const t of v.design_next.take) state.what[t.path] = String(t.values[0]); render(); } }, "Fill with the top suggestions");
  const clear = el("button", { onclick: () => { state.what = {}; render(); } }, "Clear");
  return section("whatif", "What-if designer", "Sketch a new character by picking trait values (the number is how many characters already have each). The page shows the effect on the cast's diversity and the closest existing look-alikes. Nothing is saved.",
    el("p", {}, suggest, " ", clear), el("div", { class: "what" }, controls),
    el("div", { class: "two" }, el("div", {}, el("h3", {}, "Effect on diversity: ", el("span", { class: total >= 0 ? "delta-pos" : "delta-neg" }, (total >= 0 ? "+" : "") + total.toFixed(3))),
      rows.length ? el("table", {}, el("thead", {}, el("tr", {}, ["Field", "Value", "Have it now", "Δ diversity", ""].map((h) => el("th", {}, h)))), el("tbody", {}, rows)) : el("p", { class: "note" }, "Pick a value to see its effect.")),
      el("div", {}, el("h3", {}, "Would look most like"), near.length ? el("table", {}, el("tbody", {}, near.map((x) => el("tr", { class: x.score >= CFG.lookalike.flag_threshold ? "sel" : "" }, el("td", {}, x.r.label), el("td", { class: "num" }, x.score.toFixed(2)), el("td", { class: "note" }, `${pct(x.compared)} compared`))))) : el("p", { class: "note" }, "Pick a few visual traits first."))));
}

const SECTIONS = [["overview", "Overview", overview], ["next", "Design next", designNext], ["whatif", "What-if", whatIf], ["fields", "Traits", fields], ["age", "Age", ageSection], ["look", "Look-alikes", lookSection], ["map", "Cast map", mapSection], ["links", "Sameness", linksSection], ["matrix", "Matrix", matrixSection], ["palettes", "Palettes", paletteSection], ["pairs", "Pairs", romanceSection], ["tbd", "TBD", tbdSection]];
function render() {
  const v = view(), app = document.getElementById("app"), y = window.scrollY;
  tip.hide();
  const known = new Set(records().map((r) => r.id));
  state.sel = new Set([...state.sel].filter((id) => known.has(id)));
  app.replaceChildren(...(v && v.n ? SECTIONS.map(([, , fn]) => fn(v)) : [el("section", {}, "No characters match this filter.")]));
  const chip = document.getElementById("sel-chip");
  chip.hidden = !state.sel.size;
  chip.replaceChildren(`${state.sel.size} selected${state.selLabel ? ": " + state.selLabel : ""}`, el("button", { title: "Clear selection", onclick: () => { state.sel = new Set(); state.pair = null; render(); } }, "✕"));
  window.scrollTo(0, y);
}
function init() {
  const cat = document.getElementById("f-category");
  cat.append(el("option", { value: "all" }, "All"), ...DATA.meta.categories.map((c) => el("option", { value: c }, c)));
  cat.addEventListener("change", () => { state.category = cat.value; state.pair = null; render(); });
  document.getElementById("f-forms").addEventListener("change", (e) => { state.forms = e.target.value; state.pair = null; render(); });
  document.getElementById("f-find").addEventListener("input", (e) => { const q = e.target.value.trim().toLowerCase(); state.sel = new Set(q ? records().filter((r) => r.label.toLowerCase().includes(q)).map((r) => r.id) : []); state.selLabel = q ? `"${q}"` : ""; render(); });
  document.getElementById("nav").append(...SECTIONS.map(([id, label]) => el("a", { href: "#" + id }, label)));
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
  render();
}
init();
