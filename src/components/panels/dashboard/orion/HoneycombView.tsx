import { useState } from "react";
import { OrionHoneycombMap, type HexCellData, type HexTrajectory } from "../../../common/telemetry/orion";
import { hubWindowLabel, inHubWindow, parseHubTime, windowSinceMs } from "../../../common/telemetry/orion/hubWindow";
import { EM_DASH } from "../../../common/telemetry/orion/interaction";
import type { ProvenanceKind } from "../../../common/telemetry/gauges";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import { replayAsOf, replayWindowLabel } from "./replayTimeline";
import {
  anyPartial,
  floorText,
  isOpenTask,
  lastSeenProvenance,
  partialListsLabel,
  type TopologyTask,
  type TopologyViewContext,
} from "./topologyTypes";

export type HoneycombMode = "agents" | "tasks";

const COLS = 8;
const cellAt = (idx: number) => ({ col: 1 + (idx % COLS), row: 1 + Math.floor(idx / COLS) });

/** 0–100 recency of a timestamp inside the window (100 = now, 0 = window start or no event). */
export function recency(at: number | null, sinceMs: number, now: number): number {
  if (at === null || at < sinceMs || at > now) return 0;
  return Math.round(100 * (1 - (now - at) / Math.max(1, now - sinceMs)));
}

function spanStart(ctx: TopologyViewContext, stamps: Array<number | null>): number {
  const since = windowSinceMs(ctx.windowPreset, ctx.now);
  if (since !== null) return since;
  const known = stamps.filter((s): s is number => s !== null);
  return known.length ? Math.min(...known) : ctx.now;
}

function taskTone(task: TopologyTask): HexCellData["status"] {
  if (task.status === "failed") return "crit";
  if (["paused", "input_required", "auth_required"].includes(task.status)) return "warn";
  if (task.status === "running" || task.status === "in_progress") return "active";
  if (task.status === "pending") return "idle";
  return "ok";
}

/** One hex per agent (or per open task); intensity is recency; arcs are real handoffs only. */
export function buildHoneycomb(ctx: TopologyViewContext, mode: HoneycombMode): { cells: HexCellData[]; trajectories: HexTrajectory[] } {
  const { agents, metrics, budgets, messages, wakes, tasks } = ctx.data;
  const windowLabel = hubWindowLabel(ctx.windowPreset);
  if (mode === "tasks") {
    const open = tasks.filter(isOpenTask);
    const since = spanStart(ctx, open.map((t) => parseHubTime(t.updated_at)));
    const cells = open.map((task, idx): HexCellData => {
      const at = parseHubTime(task.updated_at);
      const value = at === null ? null : recency(at, since, ctx.now);
      return {
        ...cellAt(idx),
        intensity: value ?? 0,
        label: task.title.slice(0, 4).toUpperCase(),
        service: task.title,
        status: taskTone(task),
        metric: task.status,
        mark: { kind: "task", id: task.id, label: "Update recency", value, unit: "%", bucket: windowLabel, provenance: value === null ? "unknown" : "measured", target: { kind: "task", id: task.id } },
      };
    });
    return { cells, trajectories: [] };
  }

  const lastSeen = new Map<string, number>();
  const touch = (id: string, ts?: string) => {
    if (!inHubWindow(ts, ctx.windowPreset, ctx.now)) return;
    const at = parseHubTime(ts)!;
    if (at > (lastSeen.get(id) ?? -Infinity)) lastSeen.set(id, at);
  };
  messages.forEach((m) => { touch(m.from_agent, m.created_at); touch(m.to_agent, m.created_at); });
  wakes.forEach((w) => touch(w.target_agent, w.created_at));
  // In `all` the span starts at the oldest loaded row; with a partial list the true start is earlier,
  // so every recency there is a floor (a longer span only raises it).
  const since = spanStart(ctx, [...messages.map((m) => parseHubTime(m.created_at)), ...wakes.map((w) => parseHubTime(w.created_at))]);
  const spanTruncated = ctx.windowPreset === "all" && anyPartial(ctx);
  // Replay (#385): recency is measured back from the cursor over the same span, so a hex
  // lights when its agent acts and fades as the cursor moves on. Live, asOf is `now`.
  const asOf = replayAsOf(ctx);
  const agentBucket = replayWindowLabel(ctx);

  const coords = new Map<string, [number, number]>();
  const cells = agents.map((agent, idx): HexCellData => {
    const pos = cellAt(idx);
    coords.set(agent.id, [pos.col, pos.row]);
    const budget = budgets.find((b) => b.agent_id === agent.id);
    const used = budget && budget.limit_units > 0 ? (budget.spent_units / budget.limit_units) * 100 : null;
    const seen = lastSeen.get(agent.id) ?? null;
    // unknown: no loaded in-window event while a list is partial; estimated: a newer unloaded row may exist.
    const seenProvenance = lastSeenProvenance(ctx, seen);
    const provenance: ProvenanceKind = seenProvenance === "measured" && spanTruncated ? "estimated" : seenProvenance;
    const intensity = recency(seen, asOf - (ctx.now - since), asOf);
    const hasMetrics = metrics.some((m) => m.agent_id === agent.id);
    // Without a loaded event and with a partial list, "ok" or "idle" would be a guess: leave the tone neutral.
    const status: HexCellData["status"] = budget?.paused
      ? "crit"
      : used !== null && used >= 90
        ? "warn"
        : seen !== null
          ? "active"
          : seenProvenance === "unknown" ? undefined : hasMetrics ? "ok" : "idle";
    const metric = seen === null
      ? seenProvenance === "unknown" ? `${EM_DASH} (no loaded events)` : EM_DASH
      : `${new Date(seen).toLocaleString()}${seenProvenance === "estimated" ? " or later" : ""}`;
    return {
      ...pos,
      intensity,
      label: agent.display_name.slice(0, 4).toUpperCase(),
      service: agent.display_name,
      status,
      metric,
      mark: {
        kind: "agent",
        id: agent.id,
        label: "Recency",
        value: provenance === "unknown" ? null : intensity,
        unit: "%",
        bucket: agentBucket,
        provenance,
        ...(provenance === "estimated" ? { display: `${floorText(intensity, true)}%` } : {}),
        agentId: agent.id,
        target: { kind: "agent", id: agent.id },
      },
    };
  });

  const seenPairs = new Set<string>();
  const trajectories: HexTrajectory[] = [];
  messages.forEach((m) => {
    if (m.kind !== "handoff" || !inHubWindow(m.created_at, ctx.windowPreset, ctx.now)) return;
    const from = coords.get(m.from_agent);
    const to = coords.get(m.to_agent);
    const key = `${m.from_agent}->${m.to_agent}`;
    if (!from || !to || m.from_agent === m.to_agent || seenPairs.has(key)) return;
    seenPairs.add(key);
    trajectories.push({ id: `handoff:${key}`, from, to, color: NOC_COLORS.cyan, label: `Handoff ${key}` });
  });
  return { cells, trajectories };
}

export function HoneycombView({ ctx }: { ctx: TopologyViewContext }) {
  const [mode, setMode] = useState<HoneycombMode>("agents");
  const { cells, trajectories } = buildHoneycomb(ctx, mode);
  const lists = partialListsLabel(ctx);
  const caveats = [
    `an agent with no loaded event reads ${EM_DASH}`,
    ctx.windowPreset === "all" ? "recency is a floor (the span starts at the oldest loaded row)" : null,
    ctx.messagesPartial ? "older handoffs may be missing" : null,
  ].filter(Boolean);
  const note = mode === "agents" && lists ? ` · only the newest ${lists} are loaded: ${caveats.join("; ")}` : "";
  const held = mode === "tasks" && ctx.replay ? " · open tasks hold their current state during replay" : "";
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      <div role="group" aria-label="Honeycomb mode" style={{ display: "inline-flex", gap: "0.3rem" }}>
        {(["agents", "tasks"] as const).map((m) => (
          <button key={m} type="button" className="noc-focusable" aria-pressed={mode === m} onClick={() => setMode(m)}
            style={{ background: mode === m ? "rgba(56, 189, 248, 0.2)" : "transparent", border: `1px solid ${mode === m ? NOC_COLORS.cyan : NOC_SURFACES.border}`, borderRadius: "4px", padding: "0.15rem 0.5rem", color: mode === m ? "#fff" : NOC_SURFACES.textMuted, fontSize: "0.72rem", cursor: "pointer" }}>
            {m === "agents" ? "Agents" : "Open tasks"}
          </button>
        ))}
      </div>
      {cells.length === 0 && <p role="status">{mode === "tasks" ? "No open tasks." : "No agents to show."}</p>}
      <OrionHoneycombMap
        title={mode === "tasks" ? "Open Task Honeycomb" : "Agent Honeycomb"}
        subtitle={`Intensity is recency in the ${mode === "agents" ? replayWindowLabel(ctx) : hubWindowLabel(ctx.windowPreset)}; arcs are real handoffs only${note}${held}`}
        cells={cells}
        trajectories={trajectories}
        metricLabel={mode === "tasks" ? "Status" : "Last event"}
      />
    </div>
  );
}
