/**
 * Radar and rings: named ratios with real denominators only (#382). No
 * composite score and no made-up maxima; a ratio without a denominator is
 * `unknown` and reads as an em dash.
 */
import {
  OrionRadarChart,
  OrionRadialRingMeter,
  type RadarAxis,
  type RadarSeries,
  type RadialRing,
} from "../../../common/telemetry/orion";
import { hubWindowLabel, inHubWindow, LIFETIME_BUCKET } from "../../../common/telemetry/orion/hubWindow";
import { EM_DASH, type OrionMark } from "../../../common/telemetry/orion/interaction";
import type { ProvenanceKind } from "../../../common/telemetry/gauges";
import { NOC_COLORS } from "../../../common/telemetry/tokens";
import { floorText, type TopologyViewContext } from "./topologyTypes";

const pct = (num: number, den: number): number | null => (den > 0 ? (num / den) * 100 : null);
const round = (v: number | null) => (v === null ? null : Math.round(v * 10) / 10);

function ratioMark(id: string, label: string, value: number | null, bucket: string, provenance: ProvenanceKind, agentId?: string): OrionMark {
  return {
    kind: "ratio",
    id,
    label,
    value: round(value),
    unit: "%",
    bucket,
    provenance: value === null ? "unknown" : provenance,
    agentId: agentId ?? null,
    target: agentId ? { kind: "agent", id: agentId } : null,
  };
}

export const RADAR_AXES: RadarAxis[] = [
  { key: "budget", label: "Budget used", max: 100, unit: "%" },
  { key: "cache", label: "Cached / used tokens", max: 100, unit: "%" },
  { key: "tokens", label: "Share of tokens", max: 100, unit: "%" },
  { key: "calls", label: "Share of calls", max: 100, unit: "%" },
  { key: "lines", label: "Share of lines", max: 100, unit: "%" },
  { key: "messages", label: "Share of messages", max: 100, unit: "%" },
];

const SERIES_COLORS = [NOC_COLORS.cyan, NOC_COLORS.purple, NOC_COLORS.emerald, NOC_COLORS.amber, NOC_COLORS.pink];

export function buildRadar(ctx: TopologyViewContext): RadarSeries[] {
  const { agents, metrics, budgets } = ctx.data;
  const all = ctx.allData;
  const sum = (field: "tokens_used" | "provider_calls" | "lines_written") => all.metrics.reduce((acc, m) => acc + (m[field] || 0), 0);
  const totals = { tokens: sum("tokens_used"), calls: sum("provider_calls"), lines: sum("lines_written") };
  const winMessages = all.messages.filter((m) => inHubWindow(m.created_at, ctx.windowPreset, ctx.now));
  const windowLabel = hubWindowLabel(ctx.windowPreset);

  return agents
    .filter((agent) => metrics.some((m) => m.agent_id === agent.id))
    .map((agent, i) => {
      const metric = metrics.find((m) => m.agent_id === agent.id)!;
      const budget = budgets.find((b) => b.agent_id === agent.id);
      const mine = winMessages.filter((m) => m.from_agent === agent.id || m.to_agent === agent.id).length;
      const marks: Record<string, OrionMark> = {
        budget: ratioMark(`${agent.id}:budget`, "Budget used", budget ? pct(budget.spent_units, budget.limit_units) : null, "current budget", "measured", agent.id),
        cache: ratioMark(`${agent.id}:cache`, "Cached / used tokens", pct(metric.tokens_cached, metric.tokens_used), LIFETIME_BUCKET, "estimated", agent.id),
        tokens: ratioMark(`${agent.id}:tokens`, "Share of tokens", pct(metric.tokens_used, totals.tokens), LIFETIME_BUCKET, "estimated", agent.id),
        calls: ratioMark(`${agent.id}:calls`, "Share of calls", pct(metric.provider_calls, totals.calls), LIFETIME_BUCKET, "measured", agent.id),
        lines: ratioMark(`${agent.id}:lines`, "Share of lines", pct(metric.lines_written, totals.lines), LIFETIME_BUCKET, "measured", agent.id),
        // A share of a partial message list is a sample of the newest rows, not a bound: estimated, no `≥`.
        messages: ratioMark(`${agent.id}:messages`, "Share of messages", pct(mine, winMessages.length), windowLabel, ctx.messagesPartial ? "estimated" : "measured", agent.id),
      };
      const values: Record<string, number> = {};
      for (const [key, mark] of Object.entries(marks)) values[key] = mark.value ?? 0;
      return { id: agent.id, name: agent.display_name, color: SERIES_COLORS[i % SERIES_COLORS.length], values, marks };
    });
}

export function buildRings(ctx: TopologyViewContext): RadialRing[] {
  const { metrics, budgets, tasks, wakes } = ctx.data;
  const windowLabel = hubWindowLabel(ctx.windowPreset);
  const limited = budgets.filter((b) => b.limit_units > 0);
  const spent = limited.reduce((a, b) => a + b.spent_units, 0);
  const limit = limited.reduce((a, b) => a + b.limit_units, 0);
  const running = tasks.filter((t) => t.status === "running").length;
  const used = metrics.reduce((a, m) => a + (m.tokens_used || 0), 0);
  const cached = metrics.reduce((a, m) => a + (m.tokens_cached || 0), 0);
  const winWakes = wakes.filter((w) => inHubWindow(w.created_at, ctx.windowPreset, ctx.now));
  const pending = winWakes.filter((w) => w.status === "pending").length;
  const taskBucket = ctx.agentFilter ? "workspace-wide (tasks have no agent field)" : "current tasks";

  const ring = (id: string, label: string, color: string, value: number | null, valueText: string, bucket: string, provenance: ProvenanceKind): RadialRing => {
    const mark = ratioMark(id, label, value, bucket, provenance);
    return {
      id,
      label,
      color,
      percent: mark.value === null ? 0 : Math.min(100, Math.round(mark.value)),
      valueText: mark.value === null ? EM_DASH : valueText,
      detail: bucket,
      mark,
    };
  };

  return [
    ring("tasks", "Running tasks", NOC_COLORS.cyan, pct(running, tasks.length), `${running} / ${tasks.length} active`, taskBucket, "measured"),
    ring("budget", "Budget used", NOC_COLORS.purple, pct(spent, limit), `${spent} / ${limit} units`, "current budgets", "measured"),
    ring("cache", "Cached / used tokens", NOC_COLORS.emerald, pct(cached, used), `${cached.toLocaleString()} / ${used.toLocaleString()} tokens`, LIFETIME_BUCKET, "estimated"),
    // A wake list partial for the window may be missing older in-window wakes: both counts are floors and the ratio is estimated.
    ring("wakes", "Pending wakes", NOC_COLORS.amber, pct(pending, winWakes.length),
      `${floorText(pending, ctx.wakesPartial)} / ${floorText(winWakes.length, ctx.wakesPartial)} wakes`, windowLabel,
      ctx.wakesPartial ? "estimated" : "measured"),
  ];
}

export function RadarView({ ctx }: { ctx: TopologyViewContext }) {
  const series = buildRadar(ctx);
  return (
    <>
      {series.length < ctx.data.agents.length && (
        <p role="status">Metrics unavailable for some agents; only agents with recorded metrics are shown.</p>
      )}
      <OrionRadarChart
        title="Agent Ratio Radar"
        subtitle={`Each axis is a named ratio with a real denominator; hover a vertex for provenance${ctx.messagesPartial ? " · only the newest messages are loaded: share of messages is estimated" : ""}`}
        axes={RADAR_AXES}
        series={series}
      />
    </>
  );
}

export function RingsView({ ctx }: { ctx: TopologyViewContext }) {
  const rings = buildRings(ctx);
  const lead = rings[0];
  return (
    <OrionRadialRingMeter
      title="Workspace Ratios"
      subtitle={`Running tasks, budget used, cached share, and pending wakes${ctx.wakesPartial ? " · only the newest wakes are loaded: wake counts are floors" : ""}`}
      rings={rings}
      centerLabel={lead.label}
      centerValue={lead.mark?.value === null ? EM_DASH : `${lead.percent}%`}
      centerSubtext={lead.valueText ?? ""}
    />
  );
}
