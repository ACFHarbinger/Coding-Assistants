/**
 * Bubble side readout from the `hub_get_scorecard` agent row (#382). Shared by
 * the Work dashboard Orbital Bubbles view and Operations Usage spend bubbles.
 */
import { useEffect, useState } from "react";
import { invoke } from "../../../../lib/tauri";
import { EM_DASH, formatMarkValue } from "../../../common/telemetry/orion/interaction";
import type { ProvenanceKind } from "../../../common/telemetry/gauges";
import type { AgentScorecardRow, ScorecardFigure, ScorecardView } from "../../hub/types";

export interface ReadoutRow {
  label: string;
  value: string;
  provenance: ProvenanceKind;
}

function figure(label: string, fig: ScorecardFigure | undefined, money = false): ReadoutRow {
  if (!fig) return { label, value: money ? "" : EM_DASH, provenance: "unknown" };
  const isCurrency = money && fig.unit === "currency";
  const value = formatMarkValue({ value: fig.value, unit: isCurrency ? "" : fig.unit, provenance: fig.provenance, money: isCurrency });
  return { label, value, provenance: fig.provenance };
}

/** Tokens, cost, tasks, and budget from one scorecard row; a missing cost stays blank. */
export function scorecardReadoutRows(row: AgentScorecardRow | undefined): ReadoutRow[] {
  return [
    figure("Tokens", row?.tokens),
    figure("Cost", row?.cost, true),
    figure("Tasks", row?.task_count),
    {
      label: "Budget",
      value: row && row.budget_spent != null && row.budget_limit != null ? `${row.budget_spent} / ${row.budget_limit} units${row.budget_paused ? " · paused" : ""}` : EM_DASH,
      provenance: row && row.budget_spent != null ? "measured" : "unknown",
    },
  ];
}

/** Agent rows of a scorecard response, or null when the response has none. */
export function scorecardAgents(view: unknown): AgentScorecardRow[] | null {
  const agents = view && typeof view === "object" ? (view as Partial<ScorecardView>).agents : undefined;
  return Array.isArray(agents) ? agents : null;
}

/**
 * One `hub_get_scorecard` read per data refresh (`refreshedAt`) while
 * `enabled`. The scorecard is not windowed, so callers pass a time that does
 * not change with the window preset. No timer: the dashboard's existing
 * refresh is the only cadence.
 */
export function useScorecardRows(enabled: boolean, refreshedAt: number): AgentScorecardRow[] | null {
  const [rows, setRows] = useState<AgentScorecardRow[] | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    Promise.resolve()
      .then(() => invoke<ScorecardView>("hub_get_scorecard", { callerAgentId: null }))
      .then((view) => { if (alive) setRows(scorecardAgents(view)); })
      .catch(() => { if (alive) setRows(null); });
    return () => { alive = false; };
  }, [enabled, refreshedAt]);
  return enabled ? rows : null;
}
