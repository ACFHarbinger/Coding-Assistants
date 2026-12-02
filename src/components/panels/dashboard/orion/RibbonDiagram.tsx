/**
 * Hand-rolled SVG ribbon diagram (#383): left nodes → center bar → right
 * nodes, each band a cubic ribbon whose thickness is its count. Bands with an
 * unknown (null) or zero count are not drawn; the legend still lists them with
 * an em dash or 0. Hover is a CSS opacity change only (`orion-anim`, off under
 * reduced motion); there is no JS animation.
 */
import { useState } from "react";
import { ProvenanceBadge } from "../../../common/telemetry/gauges";
import { formatMarkValue, OrionMarkHud, orionMarkProps, useOrionInteraction } from "../../../common/telemetry/orion/interaction";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import { KIND_LABEL, type RibbonBand, type RibbonFlow, type RibbonKind, type RibbonNode } from "./ribbonFlow";

const W = 640;
const H = 300;
const PAD = 18;
const GAP = 10;
const BAR = 10;
const MIN_BAND = 2;
const MAX_LISTED = 8;

export const KIND_COLOR: Record<RibbonKind, string> = {
  message: NOC_COLORS.cyan,
  goal: NOC_COLORS.purple,
  wake: NOC_COLORS.amber,
  command: NOC_COLORS.emerald,
  file: NOC_COLORS.indigo,
};

interface PlacedBand { band: RibbonBand; node: RibbonNode; nodeY: number; centerY: number; h: number }
interface PlacedNode { node: RibbonNode; y: number; h: number }

const drawn = (b: RibbonBand) => (b.count ?? 0) > 0;

/** Stack one side's nodes (centered) and its bands at the node and at the center bar. */
function placeSide(nodes: RibbonNode[], k: number, centerTop: number): { nodes: PlacedNode[]; bands: PlacedBand[] } {
  const visible = nodes.filter((n) => n.bands.some(drawn));
  const heights = visible.map((n) => n.bands.filter(drawn).reduce((s, b) => s + Math.max(MIN_BAND, (b.count ?? 0) * k), 0));
  const total = heights.reduce((s, h) => s + h, 0) + GAP * Math.max(0, visible.length - 1);
  let y = (H - total) / 2;
  let cy = centerTop;
  const placedNodes: PlacedNode[] = [];
  const bands: PlacedBand[] = [];
  visible.forEach((node, i) => {
    placedNodes.push({ node, y, h: heights[i] });
    let ny = y;
    node.bands.filter(drawn).forEach((band) => {
      const h = Math.max(MIN_BAND, (band.count ?? 0) * k);
      bands.push({ band, node, nodeY: ny, centerY: cy, h });
      ny += h;
      cy += h;
    });
    y += heights[i] + GAP;
  });
  return { nodes: placedNodes, bands };
}

function ribbonPath(x0: number, y0: number, x1: number, y1: number, h: number): string {
  const xm = (x0 + x1) / 2;
  return `M${x0},${y0} C${xm},${y0} ${xm},${y1} ${x1},${y1} L${x1},${y1 + h} C${xm},${y1 + h} ${xm},${y0 + h} ${x0},${y0 + h} Z`;
}

const sideSum = (nodes: RibbonNode[]) => nodes.flatMap((n) => n.bands).reduce((s, b) => s + (b.count ?? 0), 0);
const sideBands = (nodes: RibbonNode[]) => nodes.flatMap((n) => n.bands).filter(drawn).length;

export function RibbonDiagram({ flow, ariaLabel }: { flow: RibbonFlow; ariaLabel: string }) {
  const interaction = useOrionInteraction();
  const [hovered, setHovered] = useState<RibbonBand | null>(null);
  const bowtie = flow.left.length > 0;
  const xLeft = 150;
  const xCenter = bowtie ? 315 : 120;
  const xRight = bowtie ? 480 : 470;
  const maxNodes = Math.max(flow.left.filter((n) => n.bands.some(drawn)).length, flow.right.filter((n) => n.bands.some(drawn)).length, 1);
  const maxSum = Math.max(sideSum(flow.left), sideSum(flow.right), 1);
  const k = Math.max(0.1, (H - 2 * PAD - GAP * (maxNodes - 1) - MIN_BAND * Math.max(sideBands(flow.left), sideBands(flow.right))) / maxSum);
  const centerH = Math.max(
    flow.left.flatMap((n) => n.bands).filter(drawn).reduce((s, b) => s + Math.max(MIN_BAND, (b.count ?? 0) * k), 0),
    flow.right.flatMap((n) => n.bands).filter(drawn).reduce((s, b) => s + Math.max(MIN_BAND, (b.count ?? 0) * k), 0),
  );
  const centerTop = (H - centerH) / 2;
  const left = placeSide(flow.left, k, centerTop);
  const right = placeSide(flow.right, k, centerTop);

  const renderBand = (p: PlacedBand, side: "left" | "right") => {
    const d = side === "left"
      ? ribbonPath(xLeft + BAR, p.nodeY, xCenter, p.centerY, p.h)
      : ribbonPath(xCenter + BAR, p.centerY, xRight, p.nodeY, p.h);
    const active = hovered?.mark.id === p.band.mark.id;
    return (
      <g
        key={p.band.mark.id}
        data-testid="ribbon-band"
        role="button"
        tabIndex={0}
        aria-label={`${p.band.mark.label}: ${formatMarkValue(p.band.mark)} (${p.band.mark.provenance})`}
        className="orion-anim noc-focusable"
        style={{ cursor: "pointer", transition: "opacity 120ms ease", opacity: hovered && !active ? 0.35 : 1 }}
        onMouseEnter={() => setHovered(p.band)}
        onMouseLeave={() => setHovered(null)}
        onFocus={() => setHovered(p.band)}
        onBlur={() => setHovered(null)}
        {...orionMarkProps(p.band.mark, interaction)}
      >
        <path d={d} fill={KIND_COLOR[p.band.kind]} fillOpacity={active ? 0.85 : 0.5} stroke={KIND_COLOR[p.band.kind]} strokeOpacity={0.8} strokeWidth={0.5} />
      </g>
    );
  };

  const nodeLabel = (p: PlacedNode, x: number, anchor: "start" | "end") => (
    <g key={p.node.id}>
      <rect x={anchor === "end" ? xLeft : xRight} y={p.y} width={BAR} height={p.h} rx={2} fill={NOC_SURFACES.textMuted} />
      <text x={x} y={p.y + p.h / 2} dominantBaseline="middle" textAnchor={anchor} fontSize={11} fill={NOC_SURFACES.textSecondary}>
        {p.node.label}
      </text>
    </g>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="group" aria-label={ariaLabel} data-testid="ribbon-svg" style={{ maxHeight: 340 }}>
        {left.bands.map((p) => renderBand(p, "left"))}
        {right.bands.map((p) => renderBand(p, "right"))}
        <rect x={xCenter} y={centerTop} width={BAR} height={Math.max(centerH, MIN_BAND)} rx={2} fill={NOC_COLORS.cyan} />
        <text x={xCenter + BAR / 2} y={Math.max(12, centerTop - 6)} textAnchor="middle" fontSize={11} fontWeight={700} fill={NOC_SURFACES.textPrimary}>
          {flow.center.label}
        </text>
        {left.nodes.map((p) => nodeLabel(p, xLeft - 6, "end"))}
        {right.nodes.map((p) => nodeLabel(p, xRight + BAR + 6, "start"))}
      </svg>
      <div aria-live="polite" style={{ minHeight: "2.2rem" }}>
        {hovered ? (
          <OrionMarkHud mark={hovered.mark} accent={KIND_COLOR[hovered.kind]}>
            <ul data-testid="ribbon-events" style={{ margin: 0, paddingLeft: "1rem", fontSize: "0.7rem", color: NOC_SURFACES.textMuted }}>
              {hovered.events.slice(0, MAX_LISTED).map((e, i) => (
                <li key={i}>{e.at === null ? "time unknown" : new Date(e.at).toLocaleString()} · {e.text}</li>
              ))}
              {hovered.events.length > MAX_LISTED && <li>+ {hovered.events.length - MAX_LISTED} more</li>}
            </ul>
          </OrionMarkHud>
        ) : (
          <span style={{ fontSize: "0.72rem", color: NOC_SURFACES.textMuted }}>Hover a ribbon to list its events. Click opens the first one in the timeline drawer.</span>
        )}
      </div>
      <RibbonLegend flow={flow} />
    </div>
  );
}

/** Every band with its value (em dash when unknown) and provenance, drawn or not. */
export function RibbonLegend({ flow }: { flow: RibbonFlow }) {
  return (
    <ul data-testid="ribbon-legend" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexWrap: "wrap", gap: "0.3rem 1rem", fontSize: "0.72rem", color: NOC_SURFACES.textMuted }}>
      {[...flow.left, ...flow.right].flatMap((n) => n.bands.map((b) => (
        <li key={b.mark.id} data-legend-id={b.mark.id} style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
          <span aria-hidden style={{ width: 8, height: 8, borderRadius: 2, background: KIND_COLOR[b.kind] }} />
          {n.label} · {KIND_LABEL[b.kind].label}: <strong className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary }}>{formatMarkValue(b.mark)}</strong>
          <ProvenanceBadge provenance={b.mark.provenance} />
        </li>
      )))}
    </ul>
  );
}
