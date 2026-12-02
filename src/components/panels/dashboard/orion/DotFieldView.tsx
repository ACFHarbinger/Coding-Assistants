import { OrionDotMatrixHeatmap, type MatrixCellTone, type MatrixRow } from "../../../common/telemetry/orion";
import { hubBucketIndex, hubWindowBuckets, hubWindowLabel, inHubWindow, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import { EM_DASH, type OrionMark, type OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import { ProvenanceBadge, type ProvenanceKind } from "../../../common/telemetry/gauges";
import { NOC_SURFACES } from "../../../common/telemetry/tokens";
import { commandOwner, floorText, isGoalMessage, sameAgent, type TopologyViewContext } from "./topologyTypes";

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

function statusTone(status: string | null | undefined): MatrixCellTone | null {
  return FAILED.has(status ?? "") ? "crit" : PAUSED.has(status ?? "") ? "warn" : null;
}

/** Rows are agents, columns are window buckets; color is event count, tone marks failures/pauses. */
export function buildDotField(ctx: TopologyViewContext): { columns: string[]; rows: MatrixRow[]; counters: DotFieldCounter[] } {
  const { agents, messages, wakes } = ctx.data;
  const inWindow = (ts: string | null | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const winMessages = messages.filter((m) => inWindow(m.created_at));
  const winWakes = wakes.filter((w) => inWindow(w.created_at));
  const activity = ctx.activity ?? [];

  // In-window tool calls. Under the agent filter only that agent's commands count;
  // a command in an item shared with other agents cannot be split, so the total becomes a floor.
  const commands: Array<{ owner: string | null; at: string }> = [];
  let sharedUnderFilter = false;
  activity.forEach((item) => {
    item.commands.forEach((cmd) => {
      if (!inWindow(cmd.observed_at)) return;
      const owner = commandOwner(item, cmd);
      if (ctx.agentFilter && !sameAgent(owner, ctx.agentFilter)) {
        if (item.agents.some((a) => sameAgent(a, ctx.agentFilter))) sharedUnderFilter = true;
        return;
      }
      commands.push({ owner, at: cmd.observed_at });
    });
  });
  const toned = activity.filter((item) => statusTone(item.status) && inWindow(item.updated_at));

  // The `all` span starts at the earliest event the grid or the footer counts
  // (the oldest loaded row when a list is at its cap; the subtitle says so).
  const stamps = [
    ...winMessages.map((m) => m.created_at),
    ...winWakes.map((w) => w.created_at),
    ...commands.map((c) => c.at),
    ...toned.map((item) => item.updated_at),
  ].map(parseHubTime).filter((v): v is number => v !== null);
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

  // A command lands in a row only when it belongs to exactly one agent.
  commands.forEach((c) => { if (c.owner) add(c.owner, c.at, null, true); });
  toned.forEach((item) => {
    const tone = statusTone(item.status);
    const idx = hubBucketIndex(buckets, item.updated_at);
    item.agents.forEach((agentId) => {
      const cell = grid.get(agentId)?.[idx];
      if (cell && tone && cell.tone !== "crit") cell.tone = tone;
    });
  });

  // Goal sends are message rows whose body carries the `/goal [GOAL]` marker.
  const bodiesKnown = winMessages.every((m) => typeof m.body === "string");
  const goals = bodiesKnown ? winMessages.filter(isGoalMessage).length : 0;
  const toolCallFloor = ctx.activityTruncated || sharedUnderFilter;
  // A list at its backend cap is missing older rows, so every bucket (and, in `all`, the span start) is a floor.
  const listFloor = ctx.messagesTruncated || ctx.wakesTruncated;

  const rows: MatrixRow[] = agents.map((agent) => {
    const cells = grid.get(agent.id)!;
    return {
      id: agent.id,
      label: agent.display_name,
      values: cells.map((c) => c.count),
      tones: cells.map((c) => c.tone),
      marks: cells.map((c, idx): OrionMark => {
        const floor = listFloor || (c.fromActivity && ctx.activityTruncated);
        return {
          kind: "bucket",
          id: `${agent.id}:${idx}`,
          label: c.tone === "crit" ? "Events (failure in bucket)" : c.tone === "warn" ? "Events (pause in bucket)" : "Events",
          value: c.count,
          unit: "events",
          bucket: buckets.ranges[idx],
          provenance: floor ? "estimated" : "measured",
          ...(floor ? { display: `${floorText(c.count, true)} events` } : {}),
          agentId: agent.id,
          target: c.latest?.target ?? { kind: "agent", id: agent.id },
        };
      }),
    };
  });

  const counted = (label: string, count: number, floor: boolean): DotFieldCounter =>
    ({ label, value: floorText(count, floor), provenance: floor ? "estimated" : "measured" });
  const counters: DotFieldCounter[] = [
    // Messages and goals are disjoint: a goal send is counted once, under Goals. Messages and Wakes
    // are not: a wake-tagged send is a kind=wake message row and a wake request, so it counts under
    // both (as on the Overview tab).
    counted("Messages", winMessages.length - goals, ctx.messagesTruncated),
    counted("Wakes", winWakes.length, ctx.wakesTruncated),
    bodiesKnown ? counted("Goals", goals, ctx.messagesTruncated) : { label: "Goals", value: EM_DASH, provenance: "unknown" },
    ctx.activity === null ? { label: "Tool calls", value: EM_DASH, provenance: "unknown" } : counted("Tool calls", commands.length, toolCallFloor),
  ];
  return { columns: buckets.labels, rows, counters };
}

export function DotFieldView({ ctx }: { ctx: TopologyViewContext }) {
  const { columns, rows, counters } = buildDotField(ctx);
  const capped = ctx.messagesTruncated || ctx.wakesTruncated ? " · only the newest messages or wakes are loaded; counts are floors" : "";
  return (
    <OrionDotMatrixHeatmap
      title="Agent Event Field"
      subtitle={`Messages, goals, wakes, and tool calls per agent · ${hubWindowLabel(ctx.windowPreset)}${capped}`}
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
