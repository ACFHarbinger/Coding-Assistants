/**
 * Operations Usage spend bubble cluster (#382). One-shot reads of
 * `hub_list_agent_metrics` and `hub_get_scorecard` when the Usage tab mounts;
 * no timer. Quota bars and budget rows elsewhere in Usage are untouched.
 *
 * `UsageOrionSection` owns the Usage interaction provider (right-click agent
 * filter + D1 drawer). Sibling charts (#384 mirrored bars) render as its
 * children and read the filter with `useOrionInteraction()`.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { invoke } from "../../../lib/tauri";
import { OrionOrbitalBubbleChart } from "../../common/telemetry/orion";
import {
  EM_DASH,
  OrionFilterChip,
  OrionInteractionProvider,
  formatMarkValue,
  useOrionInteraction,
  type OrionInteraction,
  type OrionMark,
} from "../../common/telemetry/orion/interaction";
import { nocPanelStyle } from "../../common/telemetry/panel";
import { NOC_SURFACES } from "../../common/telemetry/tokens";
import { buildAgentBubbles, type BubbleMeasure } from "../dashboard/orion/bubbleAdapter";
import { BubbleLayout, BubbleReadout, MeasureToggle, type ReadoutRow } from "../dashboard/orion/BubbleView";
import { OrionTimelineDrawer } from "../dashboard/orion/OrionTimelineDrawer";
import { resolveDrawerTarget, type DrawerResolution } from "../dashboard/orion/timelineEvents";
import type { TopologyMessage, TopologyMetric, TopologyWake } from "../dashboard/orion/topologyTypes";
import type { AgentRecord, AgentScorecardRow, BudgetStatus, ScorecardFigure, ScorecardView } from "../hub/types";

function figure(label: string, fig: ScorecardFigure | undefined, money = false): ReadoutRow {
  if (!fig) return { label, value: money ? "" : EM_DASH, provenance: "unknown" };
  const isCurrency = money && fig.unit === "currency";
  const value = formatMarkValue({ value: fig.value, unit: isCurrency ? "" : fig.unit, provenance: fig.provenance, money: isCurrency });
  return { label, value, provenance: fig.provenance };
}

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

export function UsageOrionSection({ agents, children }: { agents: AgentRecord[]; children: ReactNode }) {
  const [agentFilter, setAgentFilter] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<DrawerResolution | null>(null);
  const openMark = useCallback((mark: OrionMark) => {
    // Read the existing message/wake lists only when the user asks for a timeline event.
    void Promise.all([
      invoke<TopologyMessage[]>("hub_list_messages", { to: null, status: null }),
      invoke<TopologyWake[]>("hub_list_wakes", { target: null, pendingOnly: false }),
    ])
      .then(([messages, wakes]) => setDrawer(resolveDrawerTarget(mark, messages ?? [], wakes ?? [], "all", Date.now())))
      .catch((e) => setDrawer({ kind: "empty", message: String(e) }));
  }, []);
  const value = useMemo<OrionInteraction>(() => ({ agentFilter, setAgentFilter, openMark }), [agentFilter, openMark]);
  const label = agentFilter ? agents.find((a) => a.id === agentFilter)?.display_name ?? agentFilter : null;
  return (
    <OrionInteractionProvider value={value}>
      <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
        {label && <OrionFilterChip label={label} onClear={() => setAgentFilter(null)} />}
        {children}
        <OrionTimelineDrawer resolution={drawer} onClose={() => setDrawer(null)} />
      </div>
    </OrionInteractionProvider>
  );
}

export function UsageSpendBubbles({ agents, budgets }: { agents: AgentRecord[]; budgets: BudgetStatus[] }) {
  const interaction = useOrionInteraction();
  const [metrics, setMetrics] = useState<TopologyMetric[]>([]);
  const [scorecard, setScorecard] = useState<ScorecardView | null>(null);
  const [error, setError] = useState("");
  const [measure, setMeasure] = useState<BubbleMeasure>("calls");
  const [activeId, setActiveId] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    Promise.all([
      invoke<TopologyMetric[]>("hub_list_agent_metrics"),
      invoke<ScorecardView>("hub_get_scorecard", { callerAgentId: null }).catch(() => null),
    ])
      .then(([nextMetrics, nextScorecard]) => {
        if (!alive) return;
        setMetrics(Array.isArray(nextMetrics) ? nextMetrics : []);
        setScorecard(nextScorecard ?? null);
      })
      .catch((e) => { if (alive) setError(String(e)); });
    return () => { alive = false; };
  }, []);

  const filter = interaction?.agentFilter ?? null;
  const shown = filter ? agents.filter((a) => a.id === filter) : agents;
  const bubbles = buildAgentBubbles(shown, metrics, budgets, measure);
  const active = agents.find((a) => a.id === activeId);
  const row = (Array.isArray(scorecard?.agents) ? scorecard!.agents : []).find((r) => r.agent_id === activeId);

  return (
    <div style={{ ...nocPanelStyle, display: "flex", flexDirection: "column", gap: "0.5rem" }} data-testid="usage-spend-bubbles">
      {error && <p role="alert" style={{ color: NOC_SURFACES.textMuted, margin: 0 }}>{error}</p>}
      <BubbleLayout
        toolbar={<MeasureToggle value={measure} onChange={setMeasure} />}
        chart={
          bubbles.length === 0 ? (
            <p role="status" style={{ color: NOC_SURFACES.textMuted }}>No agent metrics recorded yet.</p>
          ) : (
            <OrionOrbitalBubbleChart
              title="Spend Bubbles"
              subtitle="One bubble per agent; area is lifetime usage, color is budget pressure or pause state"
              bubbles={bubbles}
              sizing="area"
              centerLabel="Agents"
              centerValue={`${bubbles.length} agents`}
              onActiveChange={(id) => { if (id) setActiveId(id); }}
            />
          )
        }
        readout={<BubbleReadout title={active ? `${active.display_name} · scorecard` : null} rows={scorecardReadoutRows(row)} empty="Hover a bubble for its scorecard row." />}
      />
    </div>
  );
}
