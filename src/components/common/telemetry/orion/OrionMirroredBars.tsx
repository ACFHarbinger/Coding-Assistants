/**
 * Mirrored diverging bars for a pair of real directions per row (#384).
 *
 * Hand-rolled SVG with the same two-tone treatment as the branch diff bars
 * (BranchesTab): the left direction in `ok`, the right in `crit`, over a muted
 * track. Each side is its own `OrionMark` with its own provenance:
 * - unknown (or a null value): no bar is drawn and the value reads as an em dash;
 * - estimated: the bar is a floor or an estimate, drawn hollow with a dashed edge;
 * - measured: a solid bar.
 * No animation: the chart repaints only when its data changes.
 */
import { useState, type ReactNode } from "react";
import { nocCardDenseStyle, nocPanelStyle } from "../panel";
import { NOC_COLORS, NOC_SURFACES, NOC_TYPOGRAPHY } from "../tokens";
import { EM_DASH, formatMarkValue, OrionMarkHud, orionMarkProps, useOrionInteraction, type OrionMark } from "./interaction";

export type MirrorSide = "left" | "right";

export interface MirrorRow {
  id: string;
  label: string;
  left: OrionMark;
  right: OrionMark;
}

export interface MirrorGroup {
  id: string;
  /** e.g. "Tokens out vs cached returned". */
  title: string;
  /** Optional one-line note under the title (source, window caveats). */
  note?: string;
  leftLabel: string;
  rightLabel: string;
  /** Unit shared by both sides; in-chart values omit it. */
  unit: string;
  rows: MirrorRow[];
}

export interface OrionMirroredBarsProps {
  title: string;
  subtitle?: string;
  groups: MirrorGroup[];
  /** Right-aligned header slot, e.g. a window control. */
  toolbar?: ReactNode;
  /** Shown when no group has a row. */
  empty?: string;
  width?: number;
}

export const MIRROR_TONES: Record<MirrorSide, string> = { left: NOC_COLORS.ok, right: NOC_COLORS.crit };
const TRACK = "rgba(148, 163, 184, 0.2)";

/** True when the side has a value to draw: a known, finite, non-negative number. */
export function hasMirrorBar(mark: OrionMark): boolean {
  return mark.provenance !== "unknown" && mark.value !== null && Number.isFinite(mark.value) && mark.value >= 0;
}

/** In-chart value: the formatted mark without its unit (`≥ 12`, `340`, or an em dash). */
export function compactMirrorValue(mark: OrionMark): string {
  const full = formatMarkValue(mark);
  if (!hasMirrorBar(mark) || full === "") return EM_DASH;
  return mark.unit && full.endsWith(` ${mark.unit}`) ? full.slice(0, -(mark.unit.length + 1)) : full;
}

function groupMax(group: MirrorGroup): number {
  let max = 0;
  for (const row of group.rows) {
    for (const mark of [row.left, row.right]) if (hasMirrorBar(mark)) max = Math.max(max, mark.value as number);
  }
  return Math.max(1, max);
}

interface Active { groupId: string; rowId: string; side: MirrorSide }

function Legend({ group }: { group: MirrorGroup }) {
  const swatch = (side: MirrorSide, label: string) => (
    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
      <span aria-hidden style={{ width: 10, height: 6, borderRadius: 3, background: MIRROR_TONES[side] }} />
      {label}
    </span>
  );
  return (
    <span style={{ display: "inline-flex", gap: "0.75rem", fontSize: NOC_TYPOGRAPHY.micro, color: NOC_SURFACES.textMuted }}>
      {swatch("left", `← ${group.leftLabel}`)}
      {swatch("right", `${group.rightLabel} →`)}
    </span>
  );
}

function MirrorGroupChart({ group, width, active, setActive }: { group: MirrorGroup; width: number; active: Active | null; setActive: (a: Active | null) => void }) {
  const interaction = useOrionInteraction();
  const labelW = 104;
  const valueW = 78;
  const rowH = 28;
  const padY = 6;
  const x0 = labelW + valueW;
  const x1 = width - valueW;
  const cx = (x0 + x1) / 2;
  const half = (x1 - x0) / 2 - 4;
  const height = padY * 2 + group.rows.length * rowH;
  const max = groupMax(group);
  const activeRow = active?.groupId === group.id ? group.rows.find((r) => r.id === active.rowId) : undefined;
  const activeMark = activeRow && active ? activeRow[active.side] : null;

  const side = (row: MirrorRow, which: MirrorSide, y: number) => {
    const mark = row[which];
    const drawn = hasMirrorBar(mark);
    const length = drawn ? Math.max((mark.value as number) > 0 ? 1.5 : 0, ((mark.value as number) / max) * half) : 0;
    const floor = mark.provenance === "estimated";
    const tone = MIRROR_TONES[which];
    const isActive = active?.groupId === group.id && active.rowId === row.id && active.side === which;
    const focus = () => setActive({ groupId: group.id, rowId: row.id, side: which });
    const sideLabel = which === "left" ? group.leftLabel : group.rightLabel;
    return (
      <g
        key={which}
        {...orionMarkProps(mark, interaction)}
        data-side={which}
        tabIndex={0}
        role="button"
        aria-label={`${row.label} ${sideLabel}: ${formatMarkValue(mark) || EM_DASH}`}
        onMouseEnter={focus}
        onMouseLeave={() => setActive(null)}
        onFocus={focus}
        onBlur={() => setActive(null)}
        style={{ cursor: "pointer", outline: "none" }}
      >
        {/* Hit area for the whole half row, so a short or missing bar is still clickable; outlined on hover/focus. */}
        <rect
          x={which === "left" ? x0 - valueW : cx}
          y={y - rowH / 2 + 1}
          width={half + valueW + 4}
          height={rowH - 2}
          rx={4}
          fill={isActive ? "rgba(56, 189, 248, 0.08)" : "transparent"}
          stroke={isActive ? NOC_COLORS.cyan : "none"}
          strokeWidth={1}
        />
        {drawn && length > 0 && (
          <rect
            data-bar={which}
            x={which === "left" ? cx - length : cx}
            y={y - 5}
            width={length}
            height={10}
            rx={3}
            fill={tone}
            fillOpacity={floor ? 0.3 : isActive ? 1 : 0.85}
            stroke={floor || isActive ? tone : "none"}
            strokeWidth={1.2}
            strokeDasharray={floor ? "3 2" : undefined}
          />
        )}
        <text
          x={which === "left" ? x0 - 8 : x1 + 8}
          y={y}
          textAnchor={which === "left" ? "end" : "start"}
          dominantBaseline="central"
          fill={drawn ? tone : NOC_SURFACES.textMuted}
          fontSize={10}
          fontWeight={700}
          className="tabular-nums"
        >
          {compactMirrorValue(mark)}
        </text>
      </g>
    );
  };

  return (
    <section data-testid={`mirror-group-${group.id}`} style={{ display: "flex", flexDirection: "column", gap: "0.35rem", position: "relative" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "0.75rem", flexWrap: "wrap" }}>
        <div>
          <strong style={{ fontSize: "0.8rem", color: NOC_SURFACES.textPrimary }}>{group.title}</strong>
          {group.note && <p style={{ margin: "0.1rem 0 0", fontSize: NOC_TYPOGRAPHY.micro, color: NOC_SURFACES.textMuted }}>{group.note}</p>}
        </div>
        <Legend group={group} />
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" role="group" aria-label={`${group.title} (${group.unit})`} style={{ display: "block", overflow: "visible" }}>
        <line x1={cx} y1={0} x2={cx} y2={height} stroke="rgba(148, 163, 184, 0.45)" strokeWidth={1} />
        {group.rows.map((row, i) => {
          const y = padY + i * rowH + rowH / 2;
          return (
            <g key={row.id} data-row={row.id}>
              <rect x={x0} y={y - 3} width={x1 - x0} height={6} rx={3} fill={TRACK} />
              <text x={8} y={y} dominantBaseline="central" fill={NOC_SURFACES.textSecondary} fontSize={10} fontWeight={600}>
                {row.label}
              </text>
              {side(row, "left", y)}
              {side(row, "right", y)}
            </g>
          );
        })}
      </svg>
      {activeRow && activeMark && active && (
        <div
          style={{
            ...nocCardDenseStyle,
            position: "absolute",
            top: "0",
            right: "0",
            background: "rgba(9, 14, 26, 0.94)",
            border: `1px solid ${MIRROR_TONES[active.side]}`,
            minWidth: "190px",
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          <span style={{ fontSize: "0.8rem", fontWeight: 700, color: NOC_SURFACES.textPrimary }}>
            {activeRow.label} · {active.side === "left" ? group.leftLabel : group.rightLabel}
          </span>
          <OrionMarkHud mark={activeMark} accent={MIRROR_TONES[active.side]} />
        </div>
      )}
    </section>
  );
}

export function OrionMirroredBars({ title, subtitle, groups, toolbar, empty = "No rows to compare.", width = 600 }: OrionMirroredBarsProps) {
  const [active, setActive] = useState<Active | null>(null);
  const shown = groups.filter((g) => g.rows.length > 0);
  return (
    <div data-testid="orion-mirrored-bars" style={{ ...nocPanelStyle, display: "flex", flexDirection: "column", gap: "0.9rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <h4 style={{ margin: 0, fontSize: "0.92rem", fontWeight: 700, color: NOC_SURFACES.textPrimary, letterSpacing: "0.02em" }}>{title}</h4>
          {subtitle && <p style={{ margin: "0.15rem 0 0", fontSize: NOC_TYPOGRAPHY.micro, color: NOC_SURFACES.textMuted }}>{subtitle}</p>}
        </div>
        {toolbar}
      </div>
      {shown.length === 0 ? (
        <p role="status" style={{ margin: 0, fontSize: "0.8rem", color: NOC_SURFACES.textMuted }}>{empty}</p>
      ) : (
        shown.map((group) => <MirrorGroupChart key={group.id} group={group} width={width} active={active} setActive={setActive} />)
      )}
    </div>
  );
}
