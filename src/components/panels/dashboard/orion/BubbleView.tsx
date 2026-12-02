import { useState, type ReactNode } from "react";
import { OrionOrbitalBubbleChart } from "../../../common/telemetry/orion";
import { EM_DASH } from "../../../common/telemetry/orion/interaction";
import { ProvenanceBadge, type ProvenanceKind } from "../../../common/telemetry/gauges";
import { nocCardDenseStyle } from "../../../common/telemetry/panel";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import { buildAgentBubbles, type BubbleMeasure } from "./bubbleAdapter";
import type { TopologyViewContext } from "./topologyTypes";

export interface ReadoutRow {
  label: string;
  value: string;
  provenance: ProvenanceKind;
}

/** Side readout next to a bubble cluster; blank `value` stays blank (missing money). */
export function BubbleReadout({ title, rows, empty }: { title: string | null; rows: ReadoutRow[]; empty: string }) {
  return (
    <div data-testid="bubble-readout" style={{ ...nocCardDenseStyle, minWidth: "200px", display: "flex", flexDirection: "column", gap: "0.3rem" }}>
      {title === null ? (
        <span style={{ fontSize: "0.76rem", color: NOC_SURFACES.textMuted }}>{empty}</span>
      ) : (
        <>
          <strong style={{ fontSize: "0.82rem", color: NOC_COLORS.cyan }}>{title}</strong>
          {rows.map((row) => (
            <div key={row.label} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", fontSize: "0.72rem" }}>
              <span style={{ color: NOC_SURFACES.textMuted }}>{row.label}</span>
              <span className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary, fontWeight: 600 }}>{row.value}</span>
              <ProvenanceBadge provenance={row.provenance} />
            </div>
          ))}
        </>
      )}
    </div>
  );
}

export function MeasureToggle({ value, onChange }: { value: BubbleMeasure; onChange: (m: BubbleMeasure) => void }) {
  return (
    <div role="group" aria-label="Bubble area" style={{ display: "inline-flex", gap: "0.3rem" }}>
      {(["calls", "tokens"] as const).map((m) => (
        <button key={m} type="button" className="noc-focusable" aria-pressed={value === m} onClick={() => onChange(m)}
          style={{ background: value === m ? "rgba(56, 189, 248, 0.2)" : "transparent", border: `1px solid ${value === m ? NOC_COLORS.cyan : NOC_SURFACES.border}`, borderRadius: "4px", padding: "0.15rem 0.5rem", color: value === m ? "#fff" : NOC_SURFACES.textMuted, fontSize: "0.72rem", cursor: "pointer" }}>
          {m === "calls" ? "Area: provider calls" : "Area: est. tokens"}
        </button>
      ))}
    </div>
  );
}

export function BubbleLayout({ chart, readout, toolbar }: { chart: ReactNode; readout: ReactNode; toolbar: ReactNode }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      {toolbar}
      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "flex-start" }}>
        <div style={{ flex: "1 1 360px", minWidth: 0 }}>{chart}</div>
        {readout}
      </div>
    </div>
  );
}

export function BubbleView({ ctx }: { ctx: TopologyViewContext }) {
  const [measure, setMeasure] = useState<BubbleMeasure>("calls");
  const [activeId, setActiveId] = useState<string | null>(null);
  const { agents, metrics, budgets } = ctx.data;
  const bubbles = buildAgentBubbles(agents, metrics, budgets, measure);
  const agent = agents.find((a) => a.id === activeId);
  const metric = metrics.find((m) => m.agent_id === activeId);
  const budget = budgets.find((b) => b.agent_id === activeId);
  const num = (v: number | undefined) => (v === undefined ? EM_DASH : v.toLocaleString());
  const rows: ReadoutRow[] = [
    { label: "Provider calls", value: num(metric?.provider_calls), provenance: metric ? "measured" : "unknown" },
    { label: "Tokens", value: num(metric?.tokens_used), provenance: metric ? "estimated" : "unknown" },
    { label: "Cached tokens", value: num(metric?.tokens_cached), provenance: metric ? "measured" : "unknown" },
    { label: "Lines written", value: num(metric?.lines_written), provenance: metric ? "measured" : "unknown" },
    { label: "Budget", value: budget ? `${budget.spent_units} / ${budget.limit_units} units${budget.paused ? " · paused" : ""}` : EM_DASH, provenance: budget ? "measured" : "unknown" },
  ];
  return (
    <BubbleLayout
      toolbar={<MeasureToggle value={measure} onChange={setMeasure} />}
      chart={
        <>
          {bubbles.length < agents.length && <p role="status">Agents without recorded metrics are not drawn.</p>}
          <OrionOrbitalBubbleChart
            title="Agent Usage Bubbles"
            subtitle="Area is lifetime usage; color is budget pressure or pause state"
            bubbles={bubbles}
            sizing="area"
            centerLabel="Agents"
            centerValue={`${bubbles.length} agents`}
            onActiveChange={(id) => { if (id) setActiveId(id); }}
          />
        </>
      }
      readout={<BubbleReadout title={agent ? agent.display_name : null} rows={rows} empty="Hover a bubble for its usage row." />}
    />
  );
}
