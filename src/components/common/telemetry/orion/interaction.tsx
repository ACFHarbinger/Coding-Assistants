/**
 * Shared interaction and provenance contract for live Orion charts (#382).
 *
 * - Every live mark carries an `OrionMark` (value, unit, time bucket, provenance).
 * - A chart reads `useOrionInteraction()` once and spreads `orionMarkProps(...)`
 *   onto each interactive SVG group. Left click opens the D1 timeline drawer
 *   for the mark; right click (or Shift+F10 / the context-menu key) filters the
 *   other charts to the mark's agent. Left click never filters.
 * - Without an `OrionInteractionProvider` (KitGallery, sample data) the props
 *   are inert and charts behave as before.
 */
import { createContext, useContext, useEffect, useState, type KeyboardEvent, type MouseEvent, type ReactNode } from "react";
import { ProvenanceBadge, type ProvenanceKind } from "../gauges";
import { nocCardDenseStyle } from "../panel";
import { NOC_COLORS, NOC_SURFACES } from "../tokens";
import { HUB_WINDOW_PRESETS, type HubWindowPreset } from "./hubWindow";

export type OrionMarkKind = "agent" | "message" | "wake" | "goal" | "task" | "bucket" | "provider" | "ratio" | "hub" | "flow";

/**
 * What a left click opens in the D1 timeline drawer. `activity` is a command
 * run or file touch from `hub_get_activity_view` (id from `activityEventId`).
 */
export interface OrionMarkTarget {
  kind: "agent" | "message" | "wake" | "task" | "activity";
  id: string;
}

export interface OrionMark {
  kind: OrionMarkKind;
  id: string;
  label: string;
  /** `null` renders as an em dash (or blank when `money`). */
  value: number | null;
  unit: string;
  /** Time bucket or window the value covers, e.g. "last 24h" or "lifetime (not windowed)". */
  bucket: string;
  provenance: ProvenanceKind;
  /** Agent the mark belongs to; enables right-click filtering. */
  agentId?: string | null;
  /** Drawer target; omitted means the mark does not open the drawer. */
  target?: OrionMarkTarget | null;
  /** Dollar amounts: a missing value stays blank instead of an em dash. */
  money?: boolean;
  /** Pre-formatted value (e.g. "3 / 10 units"); still blanked when unknown. */
  display?: string;
}

export const EM_DASH = "—";

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

/**
 * True when the user asked for reduced motion. CSS transitions are handled by
 * the `.orion-anim` class; JS loops (replay, orbit) must also gate on this.
 * Returns false where `matchMedia` is unavailable (jsdom).
 */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() =>
    typeof globalThis.matchMedia === "function" ? globalThis.matchMedia(REDUCED_MOTION_QUERY).matches : false,
  );
  useEffect(() => {
    if (typeof globalThis.matchMedia !== "function") return;
    const query = globalThis.matchMedia(REDUCED_MOTION_QUERY);
    const update = () => setReduced(query.matches);
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);
  return reduced;
}

/** Format a mark value. Unknown → em dash; missing money → blank. */
export function formatMarkValue(mark: Pick<OrionMark, "value" | "unit" | "provenance" | "money" | "display">): string {
  if (mark.value === null || !Number.isFinite(mark.value) || mark.provenance === "unknown") {
    return mark.money ? "" : EM_DASH;
  }
  if (mark.display) return mark.display;
  const num = mark.money
    ? `$${mark.value.toFixed(2)}`
    : mark.value.toLocaleString(undefined, { maximumFractionDigits: 1 });
  return mark.unit && !mark.money ? `${num} ${mark.unit}` : num;
}

export interface OrionInteraction {
  /** Agent currently filtered to (right click), or null. */
  agentFilter: string | null;
  setAgentFilter: (agentId: string | null) => void;
  /** Open the D1 timeline drawer for a mark (left click). */
  openMark: (mark: OrionMark) => void;
}

const OrionInteractionContext = createContext<OrionInteraction | null>(null);

export function OrionInteractionProvider({ value, children }: { value: OrionInteraction; children: ReactNode }) {
  return <OrionInteractionContext.Provider value={value}>{children}</OrionInteractionContext.Provider>;
}

/** Null outside a provider; charts must then stay inert. */
export function useOrionInteraction(): OrionInteraction | null {
  return useContext(OrionInteractionContext);
}

export interface OrionMarkHandlers {
  onClick?: (evt: MouseEvent) => void;
  onContextMenu?: (evt: MouseEvent) => void;
  onKeyDown?: (evt: KeyboardEvent) => void;
  "data-provenance"?: string;
  "data-mark-id"?: string;
}

/**
 * Event props for one interactive mark. Left click → `openMark` (no filter).
 * Right click → `setAgentFilter(mark.agentId)` with the native menu suppressed
 * (no open). Enter/Space opens; Shift+F10 or the ContextMenu key filters.
 */
export function orionMarkProps(
  mark: OrionMark | null | undefined,
  interaction: OrionInteraction | null,
): OrionMarkHandlers {
  if (!mark) return {};
  const base = { "data-provenance": mark.provenance, "data-mark-id": mark.id };
  if (!interaction) return base;
  const open = () => {
    if (mark.target) interaction.openMark(mark);
  };
  const filter = () => {
    if (mark.agentId) interaction.setAgentFilter(mark.agentId);
  };
  return {
    ...base,
    onClick: (evt) => {
      if (evt.button !== 0) return;
      open();
    },
    onContextMenu: (evt) => {
      evt.preventDefault();
      filter();
    },
    onKeyDown: (evt) => {
      if (evt.key === "Enter" || evt.key === " ") {
        evt.preventDefault();
        open();
      } else if (evt.key === "ContextMenu" || (evt.key === "F10" && evt.shiftKey)) {
        evt.preventDefault();
        filter();
      }
    },
  };
}

/** Hover readout: value, unit, time bucket, provenance. */
export function OrionMarkHud({ mark, accent = NOC_COLORS.cyan, children }: { mark: OrionMark; accent?: string; children?: ReactNode }) {
  return (
    <div data-testid="orion-mark-hud" style={{ display: "flex", flexDirection: "column", gap: "0.2rem", marginTop: "0.25rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: "0.6rem", fontSize: "0.74rem" }}>
        <span style={{ color: NOC_SURFACES.textMuted }}>{mark.label}</span>
        <span className="tabular-nums" data-testid="orion-mark-value" style={{ color: accent, fontWeight: 700 }}>
          {formatMarkValue(mark)}
        </span>
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.6rem", fontSize: "0.68rem" }}>
        <span style={{ color: NOC_SURFACES.textMuted }}>{mark.bucket}</span>
        <ProvenanceBadge provenance={mark.provenance} />
      </div>
      {children}
    </div>
  );
}

/** Visible "filtered to X ×" chip for the right-click agent filter. */
export function OrionFilterChip({ label, onClear }: { label: string; onClear: () => void }) {
  return (
    <span
      role="status"
      data-testid="orion-agent-filter"
      style={{ ...nocCardDenseStyle, display: "inline-flex", alignItems: "center", gap: "0.4rem", padding: "0.15rem 0.5rem", fontSize: "0.72rem", color: NOC_SURFACES.textPrimary }}
    >
      Filtered to {label}
      <button type="button" aria-label="Clear agent filter" className="noc-focusable" onClick={onClear} style={{ background: "transparent", border: "none", color: NOC_COLORS.cyan, cursor: "pointer", fontSize: "0.8rem" }}>
        {"×"}
      </button>
    </span>
  );
}

/** Window presets `1h · 24h · 7d · 30d · all`. Changing the window never starts a timer. */
export function OrionWindowControl({ value, onChange }: { value: HubWindowPreset; onChange: (next: HubWindowPreset) => void }) {
  return (
    <div role="group" aria-label="Time window" style={{ display: "inline-flex", gap: "0.25rem" }}>
      {HUB_WINDOW_PRESETS.map((preset) => {
        const active = preset.id === value;
        return (
          <button
            key={preset.id}
            type="button"
            className="noc-focusable"
            aria-pressed={active}
            onClick={() => onChange(preset.id)}
            style={{
              background: active ? "rgba(56, 189, 248, 0.2)" : "transparent",
              border: `1px solid ${active ? NOC_COLORS.cyan : NOC_SURFACES.border}`,
              borderRadius: "4px",
              padding: "0.15rem 0.45rem",
              color: active ? "#ffffff" : NOC_SURFACES.textMuted,
              fontSize: "0.72rem",
              fontWeight: active ? 700 : 500,
              cursor: "pointer",
            }}
          >
            {preset.label}
          </button>
        );
      })}
    </div>
  );
}
