/**
 * Workspace hex map model (#386). Hexes are places from the existing activity
 * aggregation (`hub_get_activity_view`): worktrees (an item's
 * `workspace_path`) or hot files (`files[].path`). Activity rows carry no
 * branch field, so a branch shows only as the worktree path that checks it
 * out. Callouts name the agents that touched a hex in the window; curves are
 * handoffs, drawn only when an in-window message, wake send, or goal send row
 * connects two agents. No geography, tiles, or forecast series.
 */
import { hubWindowLabel, inHubWindow, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMark } from "../../../common/telemetry/orion/interaction";
import type { ActivityItem } from "../types";
import { activityTargetId, fileOwner } from "./activityEvents";
import {
  commandOwner,
  countFields,
  isGoalMessage,
  sameAgent,
  type TopologyMessage,
  type TopologyViewContext,
} from "./topologyTypes";

export type WorkspaceMapMode = "worktrees" | "files";

/** Hexes drawn at most; the rest are counted in the footer. */
export const MAX_WORKSPACE_HEXES = 12;

export interface WorkspaceMapAgent {
  agentId: string;
  name: string;
  /** False when the agent is only named by a shared item whose rows carry no attribution. */
  attributed: boolean;
  mark: OrionMark;
}

export interface WorkspaceHex {
  id: string;
  label: string;
  title: string;
  /** 0–1, this hex's count over the busiest hex. */
  intensity: number;
  detail: string;
  mark: OrionMark;
  /** The callout: agents that touched this hex in the window. */
  agents: WorkspaceMapAgent[];
}

export interface WorkspaceCurve {
  id: string;
  /** Hex id, or `pin:<agent>` for an agent with no hex on the map. */
  from: string;
  to: string;
  label: string;
  breakdown: string;
  mark: OrionMark;
}

export interface WorkspacePin {
  id: string;
  name: string;
  mark: OrionMark;
}

export interface WorkspaceMapModel {
  hexes: WorkspaceHex[];
  curves: WorkspaceCurve[];
  /** Curve endpoints for agents with no hex on the map. */
  pins: WorkspacePin[];
  /** Places beyond `MAX_WORKSPACE_HEXES`. */
  hiddenHexes: number;
  /** In-window events with no place in this mode (worktrees: items without a `workspace_path`). */
  unplaced: number;
  /** In-window handoff rows drawn as curves. */
  handoffs: number;
  /** The counts above are floors (activity query at its row limit). */
  activityFloor: boolean;
}

interface PlaceEvent {
  at: number;
  owner: string | null;
  candidates: string[];
  targetId: string;
}

interface Place {
  key: string;
  files: number;
  commands: number;
  events: PlaceEvent[];
  /** Under the agent filter: a shared item's unattributed row may be the filtered agent's. */
  sharedUnderFilter: boolean;
}

const lastSegment = (path: string) => path.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || path;

/** Group in-window activity rows into places, honouring the agent filter like the Dot Field. */
function collectPlaces(items: ActivityItem[], ctx: TopologyViewContext, mode: WorkspaceMapMode) {
  const places = new Map<string, Place>();
  let unplaced = 0;
  const inWindow = (ts: string) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const add = (key: string | null, kind: "files" | "commands", ev: PlaceEvent) => {
    const filter = ctx.agentFilter;
    if (filter && !sameAgent(ev.owner, filter)) {
      if (!ev.owner && key && ev.candidates.some((a) => sameAgent(a, filter))) place(key).sharedUnderFilter = true;
      return;
    }
    if (!key) { unplaced += 1; return; }
    const p = place(key);
    p[kind] += 1;
    p.events.push(filter ? { ...ev, candidates: [] } : ev);
  };
  const place = (key: string) => {
    let p = places.get(key);
    if (!p) { p = { key, files: 0, commands: 0, events: [], sharedUnderFilter: false }; places.set(key, p); }
    return p;
  };
  items.forEach((item) => {
    const worktree = item.workspace_path?.replace(/[\\/]+$/, "") || null;
    item.files.forEach((file, idx) => {
      if (!inWindow(file.observed_at)) return;
      const owner = fileOwner(item);
      add(mode === "files" ? file.path : worktree, "files", {
        at: parseHubTime(file.observed_at) ?? 0, owner, candidates: owner ? [] : item.agents, targetId: activityTargetId(item.id, "file", idx),
      });
    });
    // Commands name no file, so they sit on worktree hexes only.
    if (mode === "files") return;
    item.commands.forEach((cmd, idx) => {
      if (!inWindow(cmd.observed_at)) return;
      const owner = commandOwner(item, cmd);
      add(worktree, "commands", {
        at: parseHubTime(cmd.observed_at) ?? 0, owner, candidates: owner ? [] : item.agents, targetId: activityTargetId(item.id, "command", idx),
      });
    });
  });
  return { places: [...places.values()], unplaced };
}

const plural = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

function handoffBreakdown(rows: TopologyMessage[]): string {
  const goals = rows.filter(isGoalMessage).length;
  const wakes = rows.filter((m) => !isGoalMessage(m) && m.kind === "wake").length;
  const handoffs = rows.filter((m) => !isGoalMessage(m) && m.kind === "handoff").length;
  const messages = rows.length - goals - wakes - handoffs;
  return [
    messages ? plural(messages, "message", "messages") : null,
    handoffs ? plural(handoffs, "handoff message", "handoff messages") : null,
    wakes ? plural(wakes, "wake send", "wake sends") : null,
    goals ? plural(goals, "goal", "goals") : null,
  ].filter(Boolean).join(", ");
}

export function buildWorkspaceMap(ctx: TopologyViewContext, mode: WorkspaceMapMode): WorkspaceMapModel {
  const bucket = hubWindowLabel(ctx.windowPreset);
  const unit = (n: number) => (mode === "files" ? (n === 1 ? "touch" : "touches") : n === 1 ? "event" : "events");
  const roster = ctx.allData.agents;
  const agentOf = (raw: string) => {
    const known = roster.find((a) => sameAgent(a.id, raw));
    return known ? { id: known.id, name: known.display_name } : { id: raw, name: raw };
  };
  const { places, unplaced } = collectPlaces(ctx.activity ?? [], ctx, mode);
  const latest = (events: PlaceEvent[]) => events.reduce<PlaceEvent | null>((b, e) => (!b || e.at > b.at ? e : b), null);
  const ranked = places
    .filter((p) => p.events.length > 0 || p.sharedUnderFilter)
    .map((p) => ({ p, last: latest(p.events)?.at ?? 0 }))
    .sort((a, b) => b.p.events.length - a.p.events.length || b.last - a.last || a.p.key.localeCompare(b.p.key))
    .map(({ p }) => p);
  const shown = ranked.slice(0, MAX_WORKSPACE_HEXES);
  const max = Math.max(1, ...shown.map((p) => p.events.length));

  // Per agent, the hex it touched most (attributed rows first): where its curves start and end.
  const home = new Map<string, { hex: string; attributed: number; shared: number }>();
  const hexes = shown.map((p): WorkspaceHex => {
    const id = `${mode === "files" ? "file" : "worktree"}:${p.key}`;
    const floor = ctx.activityTruncated || p.sharedUnderFilter;
    // `last`: the agent's newest attributed row here, else the newest shared row naming it (the drawer target).
    const byAgent = new Map<string, { agentId: string; name: string; attributed: number; shared: number; last: PlaceEvent | null }>();
    p.events.forEach((ev) => {
      for (const raw of ev.owner ? [ev.owner] : ev.candidates) {
        const agent = agentOf(raw);
        const row = byAgent.get(agent.id.toLowerCase()) ?? { agentId: agent.id, name: agent.name, attributed: 0, shared: 0, last: null };
        if (ev.owner) row.attributed += 1;
        else row.shared += 1;
        const lastAttributed = Boolean(row.last?.owner);
        if (!row.last || (ev.owner && !lastAttributed) || (Boolean(ev.owner) === lastAttributed && ev.at > row.last.at)) row.last = ev;
        byAgent.set(agent.id.toLowerCase(), row);
      }
    });
    if (p.sharedUnderFilter && ctx.agentFilter && !byAgent.has(ctx.agentFilter.toLowerCase())) {
      const agent = agentOf(ctx.agentFilter);
      byAgent.set(agent.id.toLowerCase(), { agentId: agent.id, name: agent.name, attributed: 0, shared: 1, last: null });
    }
    const agents = [...byAgent.entries()]
      .sort(([, a], [, b]) => b.attributed - a.attributed || b.shared - a.shared || a.name.localeCompare(b.name))
      .map(([key, row]): WorkspaceMapAgent => {
        const best = home.get(key);
        if (!best || row.attributed > best.attributed || (row.attributed === best.attributed && row.shared > best.shared)) {
          home.set(key, { hex: id, attributed: row.attributed, shared: row.shared });
        }
        return {
          agentId: row.agentId,
          name: row.name,
          attributed: row.attributed > 0,
          mark: {
            kind: "agent",
            id: `${id}@${row.agentId}`,
            label: `${row.name} on ${lastSegment(p.key)}`,
            // A shared item's unattributed rows may be this agent's: the attributed count is then a floor.
            ...countFields(row.attributed, unit(row.attributed), ctx.activityTruncated || row.shared > 0),
            bucket,
            agentId: row.agentId,
            target: row.last ? { kind: "activity", id: row.last.targetId } : { kind: "agent", id: row.agentId },
          },
        };
      });
    const owners = agents.filter((a) => a.attributed);
    const last = latest(p.events);
    return {
      id,
      label: lastSegment(p.key),
      title: p.key,
      intensity: p.events.length / max,
      detail: mode === "files"
        ? plural(p.files, "touch", "touches")
        : `${plural(p.files, "file touch", "file touches")} · ${plural(p.commands, "command", "commands")}`,
      agents,
      mark: {
        kind: mode === "files" ? "file" : "worktree",
        id,
        label: mode === "files" ? "File touches" : "File touches and commands",
        ...countFields(p.events.length, unit(p.events.length), floor),
        bucket,
        agentId: owners.length === 1 && agents.length === 1 ? owners[0].agentId : null,
        target: last ? { kind: "activity", id: last.targetId } : null,
      },
    };
  });

  // Curves: one per sender → recipient pair with an in-window message, wake send, or goal send row.
  const pairs = new Map<string, TopologyMessage[]>();
  ctx.data.messages.forEach((m) => {
    if (sameAgent(m.from_agent, m.to_agent) || !inHubWindow(m.created_at, ctx.windowPreset, ctx.now)) return;
    const key = `${m.from_agent}\u0000${m.to_agent}`;
    pairs.set(key, [...(pairs.get(key) ?? []), m]);
  });
  // An agent with no hex on the map (no placed in-window activity in this view) gets a pin; its
  // mark counts the in-window handoff rows it sends or receives.
  const pinRows = new Map<string, { agent: { id: string; name: string }; rows: number }>();
  const anchor = (raw: string, rows: number) => {
    const agent = agentOf(raw);
    const hex = home.get(agent.id.toLowerCase())?.hex;
    if (hex) return hex;
    const pin = pinRows.get(agent.id) ?? { agent, rows: 0 };
    pin.rows += rows;
    pinRows.set(agent.id, pin);
    return `pin:${agent.id}`;
  };
  let handoffs = 0;
  const curves = [...pairs.values()].map((rows): WorkspaceCurve => {
    const { from_agent: from, to_agent: to } = rows[0];
    const last = rows.reduce((b, r) => ((parseHubTime(r.created_at) ?? 0) > (parseHubTime(b.created_at) ?? 0) ? r : b));
    handoffs += rows.length;
    const id = `handoff:${from}->${to}`;
    const label = `${agentOf(from).name} → ${agentOf(to).name}`;
    return {
      id,
      from: anchor(from, rows.length),
      to: anchor(to, rows.length),
      label,
      breakdown: handoffBreakdown(rows),
      mark: {
        kind: "message",
        id,
        label: `Handoffs ${label}`,
        ...countFields(rows.length, rows.length === 1 ? "handoff" : "handoffs", ctx.messagesPartial),
        bucket,
        agentId: agentOf(from).id,
        target: last.id ? { kind: "message", id: last.id } : null,
      },
    };
  });
  const pins = [...pinRows.values()].map(({ agent, rows }): WorkspacePin => ({
    id: `pin:${agent.id}`,
    name: agent.name,
    mark: {
      kind: "agent",
      id: `pin:${agent.id}`,
      label: `${agent.name} (no hex in this view): handoffs`,
      ...countFields(rows, rows === 1 ? "handoff" : "handoffs", ctx.messagesPartial),
      bucket,
      agentId: agent.id,
      target: { kind: "agent", id: agent.id },
    },
  }));

  return {
    hexes,
    curves,
    pins,
    hiddenHexes: Math.max(0, ranked.length - shown.length),
    unplaced,
    handoffs,
    activityFloor: ctx.activityTruncated,
  };
}
