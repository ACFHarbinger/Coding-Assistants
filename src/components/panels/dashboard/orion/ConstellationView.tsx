import {
  OrionConstellationGraph,
  type ConstellationEdge,
  type ConstellationNode,
} from "../../../common/telemetry/orion";
import { inHubWindow, LIFETIME_BUCKET, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import { EM_DASH } from "../../../common/telemetry/orion/interaction";
import { replayWindowLabel } from "./replayTimeline";
import {
  anyPartial,
  countFields,
  isGoalMessage,
  partialListsLabel,
  type TopologyMessage,
  type TopologyViewContext,
  type TopologyWake,
} from "./topologyTypes";

function latest<T extends { created_at?: string }>(rows: T[]): T | undefined {
  return rows.reduce<T | undefined>((best, row) =>
    !best || (parseHubTime(row.created_at) ?? 0) > (parseHubTime(best.created_at) ?? 0) ? row : best, undefined);
}

/** Agents as nodes; in-window messages and goal sends (per sender→recipient pair) and Hub wakes as edges. */
export function buildConstellation(ctx: TopologyViewContext): { nodes: ConstellationNode[]; edges: ConstellationEdge[] } {
  const { agents, metrics, budgets, messages, wakes } = ctx.data;
  if (agents.length === 0) return { nodes: [], edges: [] };
  // While replaying (#385) the rows stop at the cursor, so marks read "last 24h · as of …".
  const windowLabel = replayWindowLabel(ctx);
  const ids = new Set(agents.map((a) => a.id));
  const winMessages = messages.filter((m) => inHubWindow(m.created_at, ctx.windowPreset, ctx.now));
  const winWakes = wakes.filter((w) => inHubWindow(w.created_at, ctx.windowPreset, ctx.now));
  const activeIds = new Set<string>();
  winMessages.forEach((m) => { activeIds.add(m.from_agent); activeIds.add(m.to_agent); });
  winWakes.forEach((w) => activeIds.add(w.target_agent));

  const core: ConstellationNode = {
    id: "hub",
    label: "Hub",
    role: "Shared Hub",
    tier: 0,
    status: "ok",
    metric: `${agents.length} agents`,
    metricLabel: "Roster",
    mark: { kind: "hub", id: "hub", label: "Agents", value: agents.length, unit: "agents", bucket: "current roster", provenance: "measured" },
  };

  const nodes: ConstellationNode[] = agents.map((agent, idx) => {
    const metric = metrics.find((m) => m.agent_id === agent.id);
    const budget = budgets.find((b) => b.agent_id === agent.id);
    // A loaded in-window event proves activity; its absence proves quiet only when both lists cover the window.
    const state = budget?.paused ? "paused" : activeIds.has(agent.id) ? "active" : anyPartial(ctx) ? "unknown" : "quiet";
    return {
      id: agent.id,
      label: agent.display_name,
      role: {
        paused: "Paused by budget",
        active: `Active (${windowLabel})`,
        unknown: `No loaded events (${windowLabel}; older rows not loaded)`,
        quiet: `Quiet (${windowLabel})`,
      }[state],
      tier: 1,
      angle: (idx * 360) / Math.max(1, agents.length),
      distance: 0.62,
      status: ({ paused: "crit", active: "cyan", unknown: "unknown", quiet: "idle" } as const)[state],
      metric: metric ? `${metric.provider_calls.toLocaleString()} calls` : EM_DASH,
      metricLabel: "Provider calls",
      data: {
        "Lines written": metric ? metric.lines_written : EM_DASH,
        "Tokens (est.)": metric ? metric.tokens_used : EM_DASH,
        Budget: budget ? `${budget.spent_units}/${budget.limit_units}` : EM_DASH,
      },
      mark: {
        kind: "agent",
        id: agent.id,
        label: "Provider calls",
        value: metric ? metric.provider_calls : null,
        unit: "calls",
        bucket: LIFETIME_BUCKET,
        provenance: metric ? "measured" : "unknown",
        agentId: agent.id,
        target: { kind: "agent", id: agent.id },
      },
    };
  });

  const edges: ConstellationEdge[] = [];
  // One edge per sender→recipient pair and type; goal sends get their own edge, not a message edge.
  const pairs = new Map<string, TopologyMessage[]>();
  winMessages.forEach((m) => {
    if (m.from_agent === m.to_agent || !ids.has(m.from_agent) || !ids.has(m.to_agent)) return;
    const key = `${isGoalMessage(m) ? "goal" : "msg"}\u0000${m.from_agent}\u0000${m.to_agent}`;
    pairs.set(key, [...(pairs.get(key) ?? []), m]);
  });
  pairs.forEach((rows, key) => {
    const [type, from, to] = key.split("\u0000");
    const goal = type === "goal";
    const last = latest(rows);
    const id = `${type}:${from}->${to}`;
    edges.push({
      id,
      source: from,
      target: to,
      label: `${goal ? "Goals" : "Messages"} ${from} → ${to}`,
      active: rows.some((r) => r.status === "pending"),
      mark: {
        kind: "message",
        id,
        label: goal ? "Goals" : "Messages",
        ...countFields(rows.length, goal ? "goals" : "messages", ctx.messagesPartial),
        bucket: windowLabel,
        agentId: from,
        target: last?.id ? { kind: "message", id: last.id } : null,
      },
    });
  });
  // A wake-tagged send is both a kind=wake message row and a wake request, so it draws a msg: and a wake: edge.
  const wakesByTarget = new Map<string, TopologyWake[]>();
  winWakes.forEach((w) => {
    if (ids.has(w.target_agent)) wakesByTarget.set(w.target_agent, [...(wakesByTarget.get(w.target_agent) ?? []), w]);
  });
  wakesByTarget.forEach((rows, to) => {
    const last = latest(rows);
    edges.push({
      id: `wake:${to}`,
      source: "hub",
      target: to,
      label: `Hub wakes → ${to}`,
      active: rows.some((r) => r.status === "pending"),
      mark: {
        kind: "wake",
        id: `wake:${to}`,
        label: "Wakes",
        ...countFields(rows.length, "wakes", ctx.wakesPartial),
        bucket: windowLabel,
        agentId: to,
        target: last?.id ? { kind: "wake", id: last.id } : null,
      },
    });
  });
  return { nodes: [core, ...nodes], edges };
}

export function ConstellationView({ ctx }: { ctx: TopologyViewContext }) {
  const { nodes, edges } = buildConstellation(ctx);
  const lists = partialListsLabel(ctx);
  const note = lists ? ` · only the newest ${lists} are loaded: edge counts are floors and older edges may be missing` : "";
  return (
    <OrionConstellationGraph
      title="Live Workspace Constellation"
      subtitle={`Agents, messages, goals, and Hub wakes · ${replayWindowLabel(ctx)}${note}`}
      nodes={nodes}
      edges={edges}
    />
  );
}
