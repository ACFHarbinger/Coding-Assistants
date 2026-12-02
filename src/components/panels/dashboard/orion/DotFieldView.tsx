import { OrionDotMatrixHeatmap, type MatrixCellTone, type MatrixRow } from "../../../common/telemetry/orion";
import { hubBucketIndex, hubWindowBuckets, hubWindowLabel, inHubWindow, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import { EM_DASH, type OrionMark, type OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import { ProvenanceBadge, type ProvenanceKind } from "../../../common/telemetry/gauges";
import { NOC_SURFACES } from "../../../common/telemetry/tokens";
import type { TopologyViewContext } from "./topologyTypes";

export interface DotFieldCounter {
  label: string;
  value: string;
  provenance: ProvenanceKind;
}

interface Cell {
  count: number;
  tone: MatrixCellTone | null;
  latest: { at: number; target: OrionMarkTarget } | null;
  fromActivity: boolean;
}

const FAILED = new Set(["failed"]);
const PAUSED = new Set(["paused", "input_required", "auth_required"]);

/** Rows are agents, columns are window buckets; color is event count, tone marks failures/pauses. */
export function buildDotField(ctx: TopologyViewContext): { columns: string[]; rows: MatrixRow[]; counters: DotFieldCounter[] } {
  const { agents, messages, wakes } = ctx.data;
  const winMessages = messages.filter((m) => inHubWindow(m.created_at, ctx.windowPreset, ctx.now));
  const winWakes = wakes.filter((w) => inHubWindow(w.created_at, ctx.windowPreset, ctx.now));
  const activity = ctx.activity ?? [];
  const stamps = [...winMessages.map((m) => parseHubTime(m.created_at)), ...winWakes.map((w) => parseHubTime(w.created_at))]
    .filter((v): v is number => v !== null);
  const buckets = hubWindowBuckets(ctx.windowPreset, ctx.now, stamps.length ? Math.min(...stamps) : null);
  const width = buckets.labels.length;
  const grid = new Map<string, Cell[]>(agents.map((a) => [a.id, Array.from({ length: width }, () => ({ count: 0, tone: null, latest: null, fromActivity: false }))]));

  const add = (agentId: string, ts: string | undefined, target: OrionMarkTarget | null, fromActivity = false) => {
    const row = grid.get(agentId);
    const idx = hubBucketIndex(buckets, ts);
    if (!row || idx < 0) return;
    const cell = row[idx];
    cell.count += 1;
    cell.fromActivity ||= fromActivity;
    const at = parseHubTime(ts) ?? 0;
    if (target && (!cell.latest || at > cell.latest.at)) cell.latest = { at, target };
  };
  winMessages.forEach((m) => {
    const target = m.id ? { kind: "message" as const, id: m.id } : null;
    add(m.from_agent, m.created_at, target);
    if (m.to_agent !== m.from_agent) add(m.to_agent, m.created_at, target);
  });
  winWakes.forEach((w) => add(w.target_agent, w.created_at, w.id ? { kind: "wake", id: w.id } : null));

  let toolCalls = 0;
  activity.forEach((item) => {
    item.commands.forEach((cmd) => {
      if (!inHubWindow(cmd.observed_at, ctx.windowPreset, ctx.now)) return;
      toolCalls += 1;
      // Attribute to a row only when the item names exactly one agent.
      if (item.agents.length === 1) add(item.agents[0], cmd.observed_at, null, true);
    });
    const status = item.status ?? "";
    const tone: MatrixCellTone | null = FAILED.has(status) ? "crit" : PAUSED.has(status) ? "warn" : null;
    if (!tone) return;
    const idx = hubBucketIndex(buckets, item.updated_at);
    item.agents.forEach((agentId) => {
      const cell = grid.get(agentId)?.[idx];
      if (cell && (cell.tone !== "crit")) cell.tone = tone;
    });
  });

  const rows: MatrixRow[] = agents.map((agent) => {
    const cells = grid.get(agent.id)!;
    return {
      id: agent.id,
      label: agent.display_name,
      values: cells.map((c) => c.count),
      tones: cells.map((c) => c.tone),
      marks: cells.map((c, idx): OrionMark => ({
        kind: "bucket",
        id: `${agent.id}:${idx}`,
        label: c.tone === "crit" ? "Events (failure in bucket)" : c.tone === "warn" ? "Events (pause in bucket)" : "Events",
        value: c.count,
        unit: "events",
        bucket: buckets.ranges[idx],
        provenance: c.fromActivity && ctx.activityTruncated ? "estimated" : "measured",
        agentId: agent.id,
        target: c.latest?.target ?? { kind: "agent", id: agent.id },
      })),
    };
  });

  const counters: DotFieldCounter[] = [
    { label: "Messages", value: winMessages.length.toLocaleString(), provenance: "measured" },
    { label: "Wakes", value: winWakes.length.toLocaleString(), provenance: "measured" },
    // Goal sends are lifetime counters with no timestamped rows, so no windowed value exists.
    { label: "Goals", value: EM_DASH, provenance: "unknown" },
    ctx.activity === null
      ? { label: "Tool calls", value: EM_DASH, provenance: "unknown" }
      : { label: "Tool calls", value: `${ctx.activityTruncated ? "≥ " : ""}${toolCalls.toLocaleString()}`, provenance: ctx.activityTruncated ? "estimated" : "measured" },
  ];
  return { columns: buckets.labels, rows, counters };
}

export function DotFieldView({ ctx }: { ctx: TopologyViewContext }) {
  const { columns, rows, counters } = buildDotField(ctx);
  return (
    <OrionDotMatrixHeatmap
      title="Agent Event Field"
      subtitle={`Messages, wakes, and tool calls per agent · ${hubWindowLabel(ctx.windowPreset)}`}
      columnLabels={columns}
      rows={rows}
      unit="events"
      valueLabel="Events"
      showEqualizer={false}
      footer={
        <div data-testid="dot-field-counters" style={{ display: "flex", gap: "1rem", flexWrap: "wrap", fontSize: "0.74rem", color: NOC_SURFACES.textMuted }}>
          {counters.map((c) => (
            <span key={c.label} style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              {c.label}: <strong className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary }}>{c.value}</strong>
              <ProvenanceBadge provenance={c.provenance} />
            </span>
          ))}
        </div>
      }
    />
  );
}
