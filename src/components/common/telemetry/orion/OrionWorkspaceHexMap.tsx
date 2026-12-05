/**
 * Hand-rolled SVG workspace hex map (#386): a honeycomb of places (worktrees
 * or hot files), a callout per hex naming the agents that touched it, and
 * curves for agent handoffs. Agents with no hex sit on pins along the bottom.
 * No tiles, no geography, no animation (nothing to gate on reduced motion).
 */
import { useId, useState, type ReactNode } from "react";
import { nocPanelStyle } from "../panel";
import { NOC_COLORS, NOC_SURFACES, NOC_TYPOGRAPHY } from "../tokens";
import { formatMarkValue, OrionMarkHud, orionMarkProps, useOrionInteraction, type OrionMark } from "./interaction";

export interface WorkspaceMapAgentDatum {
  agentId: string;
  name: string;
  /** False when only a shared, unattributed row names the agent. */
  attributed: boolean;
  mark: OrionMark;
}

export interface WorkspaceHexDatum {
  id: string;
  label: string;
  title: string;
  /** 0–1 share of the busiest hex; drives fill strength. */
  intensity: number;
  detail?: string;
  mark: OrionMark;
  agents: WorkspaceMapAgentDatum[];
}

export interface WorkspaceCurveDatum {
  id: string;
  /** Hex id or pin id at each end. */
  from: string;
  to: string;
  label: string;
  breakdown?: string;
  mark: OrionMark;
}

export interface WorkspacePinDatum {
  id: string;
  name: string;
  mark: OrionMark;
}

export interface OrionWorkspaceHexMapProps {
  title: string;
  subtitle?: string;
  hexes: WorkspaceHexDatum[];
  curves?: WorkspaceCurveDatum[];
  pins?: WorkspacePinDatum[];
  footer?: ReactNode;
}

const W = 640;
const H = 350;
const SIZE = 30;
const CENTER = { x: 185, y: 150 };
const CALLOUT_X = 372;
const CALLOUT_W = W - CALLOUT_X - 6;
const CALLOUT_STEP = 25;
const CHAR_W = 5.9;
const PIN_Y = 318;

/** Axial hex coordinates in rings around the centre: hottest hex first, in the middle. */
export function hexSpiral(count: number): Array<[number, number]> {
  const out: Array<[number, number]> = [[0, 0]];
  const dirs: Array<[number, number]> = [[1, 0], [0, 1], [-1, 1], [-1, 0], [0, -1], [1, -1]];
  for (let ring = 1; out.length < count; ring++) {
    // Start at the top-right corner and walk the ring's six sides.
    let q = ring;
    let r = -ring;
    for (const [dq, dr] of [dirs[1], dirs[2], dirs[3], dirs[4], dirs[5], dirs[0]]) {
      for (let step = 0; step < ring; step++) {
        out.push([q, r]);
        q += dq;
        r += dr;
      }
    }
  }
  return out.slice(0, count);
}

const hexCenter = ([q, r]: [number, number]) => ({ x: CENTER.x + SIZE * Math.sqrt(3) * (q + r / 2), y: CENTER.y + SIZE * 1.5 * r });

function hexPoints(cx: number, cy: number, radius: number): string {
  return Array.from({ length: 6 }, (_, i) => {
    const angle = (Math.PI / 3) * i - Math.PI / 2;
    return `${(cx + radius * Math.cos(angle)).toFixed(1)},${(cy + radius * Math.sin(angle)).toFixed(1)}`;
  }).join(" ");
}

const clip = (text: string, max: number) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

/** Curve path between two points, bowed to the sender's left so A→B and B→A stay apart. */
function curvePath(a: { x: number; y: number }, b: { x: number; y: number }): string {
  if (Math.hypot(b.x - a.x, b.y - a.y) < 1) {
    return `M ${a.x - 7} ${a.y - 18} C ${a.x - 34} ${a.y - 70} ${a.x + 34} ${a.y - 70} ${a.x + 7} ${a.y - 18}`;
  }
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const len = Math.hypot(dx, dy);
  const bow = Math.min(60, Math.max(24, len * 0.35));
  const c = { x: (a.x + b.x) / 2 + (dy / len) * bow, y: (a.y + b.y) / 2 - (dx / len) * bow };
  const trim = (p: { x: number; y: number }) => {
    const d = Math.hypot(c.x - p.x, c.y - p.y) || 1;
    return { x: p.x + ((c.x - p.x) / d) * 16, y: p.y + ((c.y - p.y) / d) * 16 };
  };
  const s = trim(a);
  const e = trim(b);
  return `M ${s.x.toFixed(1)} ${s.y.toFixed(1)} Q ${c.x.toFixed(1)} ${c.y.toFixed(1)} ${e.x.toFixed(1)} ${e.y.toFixed(1)}`;
}

export function OrionWorkspaceHexMap({ title, subtitle, hexes, curves = [], pins = [], footer }: OrionWorkspaceHexMapProps) {
  const interaction = useOrionInteraction();
  const arrowId = `ws-arrow-${useId().replace(/:/g, "")}`;
  const [hovered, setHovered] = useState<{ mark: OrionMark; title: string; lines: string[] } | null>(null);

  const spiral = hexSpiral(hexes.length);
  const points = new Map<string, { x: number; y: number }>();
  hexes.forEach((hex, idx) => points.set(hex.id, hexCenter(spiral[idx])));
  pins.forEach((pin, idx) => points.set(pin.id, { x: 30 + ((idx + 0.5) * (CALLOUT_X - 60)) / pins.length, y: PIN_Y }));
  // Callouts top to bottom in hex order of height, so leader lines rarely cross.
  const callouts = hexes
    .map((hex) => ({ hex, at: points.get(hex.id)! }))
    .sort((a, b) => a.at.y - b.at.y || a.at.x - b.at.x);

  const hover = (mark: OrionMark, heading: string, lines: string[] = []) => ({
    onMouseEnter: () => setHovered({ mark, title: heading, lines }),
    onMouseLeave: () => setHovered(null),
    onFocus: () => setHovered({ mark, title: heading, lines }),
    onBlur: () => setHovered(null),
  });
  const markGroup = (mark: OrionMark, label: string, heading: string, lines: string[] = []) => ({
    ...orionMarkProps(mark, interaction),
    ...hover(mark, heading, lines),
    tabIndex: 0,
    role: "button",
    "aria-label": label,
    style: { cursor: "pointer", outline: "none" },
  });
  const dashed = (mark: OrionMark) => (mark.provenance === "measured" ? undefined : "4 3");

  return (
    <div data-testid="orion-workspace-hex-map" style={{ ...nocPanelStyle, display: "flex", flexDirection: "column", gap: "0.6rem" }}>
      <div>
        <h4 style={{ margin: 0, fontSize: "0.92rem", fontWeight: 700, color: NOC_SURFACES.textPrimary }}>{title}</h4>
        {subtitle && <p style={{ margin: "0.15rem 0 0", fontSize: NOC_TYPOGRAPHY.micro, color: NOC_SURFACES.textMuted }}>{subtitle}</p>}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="group" aria-label={title} style={{ display: "block", overflow: "visible" }}>
        <defs>
          <marker id={arrowId} viewBox="0 0 8 8" markerWidth={4} markerHeight={4} refX={6} refY={4} orient="auto">
            <path d="M0,0 L8,4 L0,8 z" fill={NOC_COLORS.purple} />
          </marker>
        </defs>

        {callouts.map(({ hex, at }, idx) => {
          const y = 8 + idx * CALLOUT_STEP;
          let x = CALLOUT_X + 8 + Math.min(14, hex.label.length) * CHAR_W + 10;
          const room = CALLOUT_X + CALLOUT_W - 30;
          const shown = hex.agents.filter((agent) => {
            const w = (agent.name.length + (agent.attributed ? 0 : 1)) * CHAR_W + 10;
            if (x + w > room) return false;
            x += w;
            return true;
          });
          let cursor = CALLOUT_X + 8 + Math.min(14, hex.label.length) * CHAR_W + 10;
          return (
            <g key={`callout:${hex.id}`} data-testid="workspace-callout" data-hex-id={hex.id}>
              {/* Leader line, drawn under the hexes so only the stretch outside the cluster shows. */}
              <path d={`M ${at.x} ${at.y} L ${CALLOUT_X} ${y + 10}`} fill="none" stroke={NOC_SURFACES.textMuted} strokeOpacity={0.45} strokeWidth={1} />
              <rect x={CALLOUT_X} y={y} width={CALLOUT_W} height={20} rx={4} fill={NOC_SURFACES.bgDeep} stroke={NOC_SURFACES.borderStrong} />
              <text x={CALLOUT_X + 8} y={y + 13.5} fontSize={9.5} fill={NOC_SURFACES.textMuted}>{clip(hex.label, 14)}</text>
              {shown.map((agent) => {
                const ax = cursor;
                cursor += (agent.name.length + (agent.attributed ? 0 : 1)) * CHAR_W + 10;
                const value = formatMarkValue(agent.mark);
                return (
                  <g key={agent.agentId} {...markGroup(agent.mark, `${agent.name} on ${hex.label}: ${value}${agent.attributed ? "" : " (unattributed)"}`, `${agent.name} · ${hex.title}`, agent.attributed ? [] : ["Named by a shared item; its rows carry no agent attribution."])}>
                    <text x={ax} y={y + 13.5} fontSize={10} fontWeight={600} fill={NOC_SURFACES.textPrimary} fontStyle={agent.attributed ? "normal" : "italic"}>
                      {agent.name}{agent.attributed ? "" : "?"}
                    </text>
                  </g>
                );
              })}
              {shown.length < hex.agents.length && (
                <text x={CALLOUT_X + CALLOUT_W - 26} y={y + 13.5} fontSize={9.5} fill={NOC_SURFACES.textMuted}>+{hex.agents.length - shown.length}</text>
              )}
            </g>
          );
        })}

        {hexes.map((hex) => {
          const { x, y } = points.get(hex.id)!;
          const value = formatMarkValue(hex.mark);
          return (
            <g key={hex.id} data-testid="workspace-hex" {...markGroup(hex.mark, `${hex.title}: ${value}`, hex.title, [hex.detail ?? "", `Agents: ${hex.agents.map((a) => a.name).join(", ") || "none attributed"}`].filter(Boolean))}>
              {/* Opaque base: leader lines underneath stay hidden inside the cluster. */}
              <polygon points={hexPoints(x, y, SIZE - 2)} fill={NOC_SURFACES.bgDeep} />
              <polygon
                points={hexPoints(x, y, SIZE - 2)}
                fill={NOC_COLORS.cyan}
                fillOpacity={0.1 + 0.55 * hex.intensity}
                stroke={NOC_COLORS.cyan}
                strokeWidth={1.2}
                strokeDasharray={dashed(hex.mark)}
              />
              <text x={x} y={y - 3} textAnchor="middle" fontSize={8.5} fontWeight={700} fill={NOC_SURFACES.textPrimary} pointerEvents="none">{clip(hex.label, 9)}</text>
              <text x={x} y={y + 9} textAnchor="middle" fontSize={8} fill={NOC_SURFACES.textSecondary} pointerEvents="none" className="tabular-nums">{value}</text>
            </g>
          );
        })}

        {pins.map((pin) => {
          const { x, y } = points.get(pin.id)!;
          return (
            <g key={pin.id} data-testid="workspace-pin" {...markGroup(pin.mark, `${pin.name} (no hex in this view): ${formatMarkValue(pin.mark)}`, pin.name, ["No hex on the map in this view."])}>
              <circle cx={x} cy={y} r={6} fill={NOC_SURFACES.bgPanel} stroke={NOC_SURFACES.textMuted} strokeWidth={1.2} />
              <text x={x} y={y + 18} textAnchor="middle" fontSize={9} fill={NOC_SURFACES.textMuted} pointerEvents="none">{clip(pin.name, 12)}</text>
            </g>
          );
        })}

        {curves.map((curve) => {
          const a = points.get(curve.from);
          const b = points.get(curve.to);
          if (!a || !b) return null;
          const d = curvePath(a, b);
          const value = formatMarkValue(curve.mark);
          return (
            <g key={curve.id} data-testid="workspace-curve" data-curve-id={curve.id} {...markGroup(curve.mark, `${curve.label}: ${value}${curve.breakdown ? ` (${curve.breakdown})` : ""}`, curve.label, curve.breakdown ? [curve.breakdown] : [])}>
              <path d={d} fill="none" stroke="transparent" strokeWidth={12} />
              {/* A 2px surface ring keeps the curve legible where it crosses a hex. */}
              <path d={d} fill="none" stroke={NOC_SURFACES.bgDeep} strokeWidth={5} strokeLinecap="round" />
              <path d={d} fill="none" stroke={NOC_COLORS.purple} strokeWidth={2} strokeLinecap="round" strokeDasharray={dashed(curve.mark)} markerEnd={`url(#${arrowId})`} />
            </g>
          );
        })}
      </svg>
      <div data-testid="workspace-map-readout" style={{ minHeight: "3.6rem", fontSize: "0.74rem", color: NOC_SURFACES.textMuted }}>
        {hovered ? (
          <>
            <div style={{ fontWeight: 700, color: NOC_SURFACES.textPrimary, overflowWrap: "anywhere" }}>{hovered.title}</div>
            {hovered.lines.map((line) => <div key={line}>{line}</div>)}
            <OrionMarkHud mark={hovered.mark} />
          </>
        ) : (
          "Hover or focus a hex, a callout agent, or a curve for its value, window, and provenance."
        )}
      </div>
      {footer}
    </div>
  );
}
