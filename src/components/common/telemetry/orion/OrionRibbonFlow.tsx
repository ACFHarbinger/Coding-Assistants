/**
 * Ribbon flow chart (#383): hand-rolled SVG Sankey ribbons around one hub.
 * `fan` splits the hub into ribbons on the right; `bowtie` takes inbound
 * ribbons on the left and outbound ribbons on the right. Each ribbon is one
 * live mark (#382): hover or focus lists its events, left click opens the
 * first of them, right click filters to its agent. No timer and no JS
 * animation; the one opacity transition is dropped under reduced motion.
 */
import { useState, type ReactNode } from "react";
import { ProvenanceBadge, type ProvenanceKind } from "../gauges";
import { nocCardDenseStyle, nocPanelStyle } from "../panel";
import { NOC_COLORS, NOC_SURFACES, NOC_TYPOGRAPHY } from "../tokens";
import {
  EM_DASH,
  formatMarkValue,
  OrionMarkHud,
  orionMarkProps,
  useOrionInteraction,
  usePrefersReducedMotion,
  type OrionMark,
} from "./interaction";
import { layoutRibbons } from "./ribbonGeometry";

export interface RibbonFlowPart {
  key: string;
  label: string;
  /** Null is unknown (em dash). */
  value: number | null;
  /** The count is a floor (`≥ n`, estimated). */
  floor?: boolean;
  color: string;
}

export interface RibbonFlowEvent {
  key: string;
  at: number | null;
  text: string;
  color: string;
}

export interface RibbonFlowRibbon {
  id: string;
  nodeLabel: string;
  /** Drawn thickness; equals the sum of the known parts. */
  count: number;
  parts: RibbonFlowPart[];
  /** In list order; a left click opens the first. */
  events: RibbonFlowEvent[];
  mark: OrionMark;
}

export interface RibbonFlowHub {
  label: string;
  mark: OrionMark;
  /** Extra HUD rows (e.g. the other side's total). */
  parts?: RibbonFlowPart[];
}

export interface OrionRibbonFlowProps {
  title: string;
  subtitle: string;
  layout: "fan" | "bowtie";
  hub: RibbonFlowHub | null;
  left?: RibbonFlowRibbon[];
  right: RibbonFlowRibbon[];
  /** Shown instead of a side's ribbons when that side has none to draw. */
  leftChip?: ReactNode;
  rightChip?: ReactNode;
  /** Replaces the whole diagram (an empty window is a chip, not a zero-width diagram). */
  empty?: ReactNode;
  controls?: ReactNode;
  footer?: ReactNode;
  /** Events listed in the hover readout before "+ n more". */
  maxEvents?: number;
}

export function partText(part: Pick<RibbonFlowPart, "value" | "floor">): string {
  if (part.value === null) return EM_DASH;
  return `${part.floor ? "≥ " : ""}${part.value.toLocaleString()}`;
}

export function partProvenance(part: Pick<RibbonFlowPart, "value" | "floor">): ProvenanceKind {
  return part.value === null ? "unknown" : part.floor ? "estimated" : "measured";
}

/** Empty-state chip: says what is missing and how sure that is. */
export function RibbonFlowChip({ text, provenance }: { text: string; provenance: ProvenanceKind }) {
  return (
    <div
      role="status"
      data-testid="ribbon-empty"
      style={{ ...nocCardDenseStyle, display: "inline-flex", alignItems: "center", gap: "0.5rem", fontSize: "0.76rem", color: NOC_SURFACES.textMuted, maxWidth: "100%" }}
    >
      <span>{text}</span>
      <ProvenanceBadge provenance={provenance} />
    </div>
  );
}

const truncate = (text: string, max: number) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

function eventTime(at: number | null): string {
  if (at === null) return EM_DASH;
  return new Date(at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function PartRows({ parts }: { parts: RibbonFlowPart[] }) {
  return (
    <div data-testid="ribbon-parts" style={{ display: "flex", flexDirection: "column", gap: "0.15rem", marginTop: "0.35rem" }}>
      {parts.map((p) => (
        <div key={p.key} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.6rem", fontSize: "0.7rem" }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem", color: NOC_SURFACES.textMuted }}>
            <span aria-hidden style={{ width: 8, height: 8, borderRadius: 2, background: p.color }} />
            {p.label}
          </span>
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
            <strong className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary }}>{partText(p)}</strong>
            <ProvenanceBadge provenance={partProvenance(p)} />
          </span>
        </div>
      ))}
    </div>
  );
}

function EventList({ events, max }: { events: RibbonFlowEvent[]; max: number }) {
  if (events.length === 0) return null;
  return (
    <div data-testid="ribbon-events" style={{ marginTop: "0.4rem", borderTop: `1px solid ${NOC_SURFACES.border}`, paddingTop: "0.3rem" }}>
      <div style={{ fontSize: "0.66rem", color: NOC_SURFACES.textMuted, marginBottom: "0.2rem" }}>Newest first · click opens the first</div>
      <ol style={{ margin: 0, padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: "0.15rem" }}>
        {events.slice(0, max).map((e) => (
          <li key={e.key} style={{ display: "flex", gap: "0.4rem", fontSize: "0.7rem", color: NOC_SURFACES.textSecondary }}>
            <span className="tabular-nums" style={{ color: NOC_SURFACES.textMuted, whiteSpace: "nowrap" }}>{eventTime(e.at)}</span>
            <span aria-hidden style={{ color: e.color }}>●</span>
            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 230 }}>{e.text}</span>
          </li>
        ))}
      </ol>
      {events.length > max && <div style={{ fontSize: "0.66rem", color: NOC_SURFACES.textMuted, marginTop: "0.15rem" }}>+ {events.length - max} more</div>}
    </div>
  );
}

export function OrionRibbonFlow({ title, subtitle, layout, hub, left = [], right, leftChip, rightChip, empty, controls, footer, maxEvents = 6 }: OrionRibbonFlowProps) {
  const interaction = useOrionInteraction();
  const reduced = usePrefersReducedMotion();
  const [hovered, setHovered] = useState<string | null>(null);
  const geo = layoutRibbons(layout, left, right);
  const byId = new Map([...left, ...right].map((r) => [r.id, r]));
  const active = hovered === "hub" ? null : hovered ? byId.get(hovered) ?? null : null;
  const transition = reduced ? "none" : "fill-opacity 140ms ease";
  const hoverProps = (id: string) => ({
    onMouseEnter: () => setHovered(id),
    onMouseLeave: () => setHovered(null),
    onFocus: () => setHovered(id),
    onBlur: () => setHovered(null),
  });

  return (
    <div style={{ ...nocPanelStyle, position: "relative", display: "flex", flexDirection: "column", gap: "0.75rem" }} data-testid="orion-ribbon-flow">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <h4 style={{ margin: 0, fontSize: "0.92rem", fontWeight: 700, color: NOC_SURFACES.textPrimary, letterSpacing: "0.02em" }}>{title}</h4>
          <p style={{ margin: "0.15rem 0 0", fontSize: NOC_TYPOGRAPHY.micro, color: NOC_SURFACES.textMuted }}>{subtitle}</p>
        </div>
        {controls}
      </div>

      {empty ?? (
        <>
          {(leftChip || rightChip) && (
            <div style={{ display: "flex", justifyContent: leftChip ? "space-between" : "flex-end", gap: "0.75rem", flexWrap: "wrap" }}>
              {leftChip}
              {rightChip}
            </div>
          )}
          <div style={{ position: "relative", width: "100%" }}>
            <svg viewBox={`0 0 ${geo.width} ${geo.height}`} width="100%" role="img" aria-label={title} style={{ display: "block", overflow: "visible" }}>
              {geo.ribbons.map((placed) => {
                const ribbon = byId.get(placed.id)!;
                const isHovered = hovered === placed.id;
                const opacity = isHovered ? 0.92 : hovered ? 0.16 : 0.55;
                return (
                  <g
                    key={placed.id}
                    {...orionMarkProps(ribbon.mark, interaction)}
                    {...hoverProps(placed.id)}
                    tabIndex={0}
                    role="button"
                    aria-label={`${ribbon.mark.label}: ${formatMarkValue(ribbon.mark)}`}
                    data-testid="ribbon"
                    data-ribbon-side={placed.side}
                    style={{ cursor: "pointer", outline: "none" }}
                  >
                    {placed.bands.map((band) => (
                      <path key={band.key} d={band.d} fill={band.color} fillOpacity={opacity} stroke={isHovered ? band.color : "none"} strokeWidth={0.8} className="orion-anim" style={{ transition }} />
                    ))}
                    <rect x={placed.node.x} y={placed.node.y} width={placed.node.w} height={placed.node.h} rx={2} fill={NOC_SURFACES.textMuted} fillOpacity={isHovered ? 0.9 : 0.55} />
                    <text x={placed.label.x} y={placed.label.y} textAnchor={placed.label.anchor} dominantBaseline="central" fontSize={9.5} fill={NOC_SURFACES.textSecondary}>
                      {truncate(ribbon.nodeLabel, 20)}
                      <tspan fill={NOC_SURFACES.textMuted}>{` · ${formatMarkValue(ribbon.mark)}`}</tspan>
                    </text>
                  </g>
                );
              })}
              {hub && (
                <g
                  {...orionMarkProps(hub.mark, interaction)}
                  {...hoverProps("hub")}
                  tabIndex={0}
                  role="button"
                  aria-label={`${hub.label}: ${formatMarkValue(hub.mark)}`}
                  data-testid="ribbon-hub"
                  style={{ cursor: hub.mark.target ? "pointer" : "default", outline: "none" }}
                >
                  <rect x={geo.hub.x} y={geo.hub.y} width={geo.hub.w} height={geo.hub.h} rx={2} fill={NOC_COLORS.cyan} fillOpacity={hovered === "hub" ? 1 : 0.8} />
                  {layout === "fan" ? (
                    <text x={geo.hub.x - 8} y={geo.hub.y + geo.hub.h / 2} textAnchor="end" dominantBaseline="central" fontSize={10} fontWeight={700} fill={NOC_SURFACES.textPrimary}>
                      {truncate(hub.label, 22)}
                    </text>
                  ) : (
                    <text x={geo.hub.x + geo.hub.w / 2} y={geo.hub.y - 8} textAnchor="middle" fontSize={10} fontWeight={700} fill={NOC_SURFACES.textPrimary}>
                      {truncate(hub.label, 28)}
                    </text>
                  )}
                </g>
              )}
            </svg>

            {(active || (hovered === "hub" && hub)) && (
              <div
                data-testid="ribbon-hud"
                style={{
                  ...nocCardDenseStyle,
                  position: "absolute",
                  top: "6px",
                  right: "8px",
                  background: "rgba(9, 14, 26, 0.95)",
                  border: `1px solid ${NOC_SURFACES.borderStrong}`,
                  boxShadow: "0 6px 20px rgba(0, 0, 0, 0.7)",
                  minWidth: "220px",
                  maxWidth: "300px",
                  pointerEvents: "none",
                  zIndex: 10,
                }}
              >
                <span style={{ fontSize: "0.8rem", fontWeight: 700, color: NOC_SURFACES.textPrimary }}>{active ? active.mark.label : hub!.label}</span>
                <OrionMarkHud mark={active ? active.mark : hub!.mark}>
                  {active ? (
                    <>
                      <PartRows parts={active.parts} />
                      <EventList events={active.events} max={maxEvents} />
                    </>
                  ) : (
                    hub!.parts && <PartRows parts={hub!.parts} />
                  )}
                </OrionMarkHud>
              </div>
            )}
          </div>
        </>
      )}
      {footer}
    </div>
  );
}
