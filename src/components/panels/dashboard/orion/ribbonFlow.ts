/**
 * Ribbon flow adapters (#383). They read only the TopologyViewContext.
 *
 * - Fan-out: a source (the owner, or a selected task) splits into one ribbon
 *   per recipient. Width is the recipient's in-window messages, goals, and
 *   wakes from that source.
 * - Bowtie: inbound ribbons enter a task (its messages and goals by sender,
 *   and its Hub wakes). Outbound ribbons leave it as the commands run and
 *   files touched in the task's `hub_get_activity_view` item, by agent.
 *
 * Task attribution mirrors the Hub's own task timeline (crates/hub
 * store/activity/timeline.rs): a message by `task_id`; a wake by its
 * `task <id>` reason or through its triggering message (`message_id`).
 * Like the Overview tab and the Dot Field, a wake-tagged send counts once as
 * a message and once as a wake: they are two Hub rows.
 */
import { hubWindowLabel, inHubWindow, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import type { RibbonFlowEvent, RibbonFlowHub, RibbonFlowPart, RibbonFlowRibbon } from "../../../common/telemetry/orion/OrionRibbonFlow";
import type { ProvenanceKind } from "../../../common/telemetry/gauges";
import { NOC_COLORS } from "../../../common/telemetry/tokens";
import type { ActivityItem } from "../types";
import { activityEventId } from "./activityEvents";
import {
  commandOwner,
  countFields,
  GOAL_BODY_PREFIX,
  isGoalMessage,
  partialListsLabel,
  sameAgent,
  type TopologyMessage,
  type TopologyTask,
  type TopologyViewContext,
  type TopologyWake,
} from "./topologyTypes";

/** The Hub's owner principal: desktop sends and replies use agent id `human`. */
export const OWNER_AGENT_ID = "human";

export type FlowSource = { kind: "owner" } | { kind: "task"; taskId: string };
export type FlowPartKey = "messages" | "goals" | "wakes" | "commands" | "files";
export type SideState = { kind: "ok" } | { kind: "empty"; text: string; provenance: ProvenanceKind };

export const FLOW_COLORS: Record<FlowPartKey, string> = {
  messages: NOC_COLORS.teal,
  goals: NOC_COLORS.purple,
  wakes: NOC_COLORS.orange,
  commands: NOC_COLORS.emerald,
  files: NOC_COLORS.pink,
};
export const FLOW_LABELS: Record<FlowPartKey, string> = {
  messages: "Messages",
  goals: "Goals",
  wakes: "Wakes",
  commands: "Commands run",
  files: "Files touched",
};
const SENDS: FlowPartKey[] = ["messages", "goals", "wakes"];
const WORK: FlowPartKey[] = ["commands", "files"];

export interface FlowDiagram {
  hub: RibbonFlowHub;
  left: RibbonFlowRibbon[];
  right: RibbonFlowRibbon[];
  leftState: SideState;
  rightState: SideState;
  notes: string[];
}

interface Acc {
  id: string;
  label: string;
  agentId: string | null;
  counts: Record<FlowPartKey, number>;
  floors: Set<FlowPartKey>;
  /** Some message bodies are not loaded, so goals cannot be told from messages. */
  goalsUnknown: boolean;
  events: Array<RibbonFlowEvent & { target: OrionMarkTarget | null }>;
}

const OK: SideState = { kind: "ok" };

function agentLabel(ctx: TopologyViewContext, id: string): string {
  if (id === OWNER_AGENT_ID) return "Owner";
  return ctx.allData.agents.find((a) => sameAgent(a.id, id))?.display_name ?? id;
}

/** Right click filters only to roster agents; other endpoints (team, Hub) have none. */
function rosterId(ctx: TopologyViewContext, id: string | null): string | null {
  return id ? ctx.allData.agents.find((a) => sameAgent(a.id, id))?.id ?? null : null;
}

function accumulator(ctx: TopologyViewContext) {
  const map = new Map<string, Acc>();
  const get = (id: string, label = agentLabel(ctx, id), agentId = rosterId(ctx, id)): Acc => {
    let acc = map.get(id);
    if (!acc) {
      acc = { id, label, agentId, counts: { messages: 0, goals: 0, wakes: 0, commands: 0, files: 0 }, floors: new Set(), goalsUnknown: false, events: [] };
      map.set(id, acc);
    }
    return acc;
  };
  return { map, get };
}

function addMessage(ctx: TopologyViewContext, acc: Acc, m: TopologyMessage) {
  const known = typeof m.body === "string";
  const goal = known && isGoalMessage(m);
  if (!known) acc.goalsUnknown = true;
  acc.counts[goal ? "goals" : "messages"] += 1;
  const body = known ? (goal ? m.body!.slice(GOAL_BODY_PREFIX.length) : m.body!).trim() : "";
  acc.events.push({
    key: `m:${m.id ?? acc.events.length}`,
    at: parseHubTime(m.created_at),
    text: `${goal ? "goal" : m.kind ?? "message"} ${agentLabel(ctx, m.from_agent)} → ${agentLabel(ctx, m.to_agent)}${body ? `: ${body}` : ""}`,
    color: FLOW_COLORS[goal ? "goals" : "messages"],
    target: m.id ? { kind: "message", id: m.id } : null,
  });
}

function addWake(ctx: TopologyViewContext, acc: Acc, w: TopologyWake) {
  acc.counts.wakes += 1;
  acc.events.push({
    key: `w:${w.id ?? acc.events.length}`,
    at: parseHubTime(w.created_at),
    text: `wake for ${agentLabel(ctx, w.target_agent)}${w.reason ? `: ${w.reason}` : ""}`,
    color: FLOW_COLORS.wakes,
    target: w.id ? { kind: "wake", id: w.id } : null,
  });
}

function messageFromSource(m: TopologyMessage, source: FlowSource): boolean {
  return source.kind === "owner" ? m.from_agent === OWNER_AGENT_ID : m.task_id === source.taskId;
}

/** The Hub's dispatch reason is `task <id> <stage>`; match the id as a whole word. */
export function wakeNamesTask(w: TopologyWake, taskId: string): boolean {
  const words = (w.reason ?? "").split(/\s+/);
  return words.some((word, i) => word === "task" && words[i + 1] === taskId);
}

/**
 * Whether a wake belongs to the source. `unknown` when its triggering message
 * is not loaded but could exist (the message list is at its cap).
 */
export function wakeFromSource(
  w: TopologyWake,
  source: FlowSource,
  messagesById: Map<string, TopologyMessage>,
  messagesCapped: boolean,
): "yes" | "no" | "unknown" {
  if (source.kind === "task" && wakeNamesTask(w, source.taskId)) return "yes";
  if (!w.message_id) return "no";
  const m = messagesById.get(w.message_id);
  if (m) return messageFromSource(m, source) ? "yes" : "no";
  return messagesCapped ? "unknown" : "no";
}

function total(acc: Acc, keys: FlowPartKey[]): number {
  return keys.reduce((sum, k) => sum + acc.counts[k], 0);
}

function toRibbon(acc: Acc, id: string, label: string, keys: FlowPartKey[], bucket: string): RibbonFlowRibbon {
  const parts: RibbonFlowPart[] = keys.map((k) => ({
    key: k,
    label: k === "messages" && acc.goalsUnknown ? "Messages (may include goals)" : FLOW_LABELS[k],
    value: k === "goals" && acc.goalsUnknown ? null : acc.counts[k],
    floor: acc.floors.has(k),
    color: FLOW_COLORS[k],
  }));
  const count = total(acc, keys);
  const events = [...acc.events].sort((a, b) => (b.at ?? -Infinity) - (a.at ?? -Infinity));
  return {
    id,
    nodeLabel: acc.label,
    count,
    parts,
    events: events.map(({ target: _target, ...e }) => e),
    mark: {
      kind: "flow",
      id,
      label,
      ...countFields(count, "events", keys.some((k) => acc.floors.has(k))),
      bucket,
      agentId: acc.agentId,
      // Left click opens the first listed event (newest first) that has a Hub id.
      target: events.find((e) => e.target)?.target ?? null,
    },
  };
}

function ribbons(accs: Iterable<Acc>, keys: FlowPartKey[], make: (acc: Acc) => RibbonFlowRibbon): RibbonFlowRibbon[] {
  return [...accs]
    .filter((a) => total(a, keys) > 0)
    .sort((a, b) => total(b, keys) - total(a, keys) || a.label.localeCompare(b.label))
    .map(make);
}

/** Messages, goals, and wakes for `source`, bucketed by `key` (recipient or sender). */
function collectSends(ctx: TopologyViewContext, source: FlowSource, key: (row: { m?: TopologyMessage; w?: TopologyWake }) => string | null) {
  const inWin = (ts: string | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const byId = new Map(ctx.allData.messages.filter((m) => m.id).map((m) => [m.id!, m]));
  const accs = accumulator(ctx);
  let unresolved = 0;
  ctx.data.messages.forEach((m) => {
    const id = inWin(m.created_at) && messageFromSource(m, source) ? key({ m }) : null;
    if (id) addMessage(ctx, accs.get(id), m);
  });
  ctx.data.wakes.forEach((w) => {
    const id = inWin(w.created_at) ? key({ w }) : null;
    if (!id) return;
    const owned = wakeFromSource(w, source, byId, ctx.messagesCoverageStart !== null);
    if (owned === "yes") addWake(ctx, accs.get(id), w);
    else if (owned === "unknown") { unresolved += 1; accs.get(id).floors.add("wakes"); }
  });
  accs.map.forEach((acc) => {
    if (ctx.messagesPartial) { acc.floors.add("messages"); acc.floors.add("goals"); }
    if (ctx.wakesPartial) acc.floors.add("wakes");
  });
  const floors: Record<FlowPartKey, boolean> = {
    messages: ctx.messagesPartial,
    goals: ctx.messagesPartial,
    wakes: ctx.wakesPartial || unresolved > 0,
    commands: false,
    files: false,
  };
  return { accs: accs.map, floors, uncertain: floors.messages || floors.wakes };
}

function emptySends(ctx: TopologyViewContext, what: string, uncertain: boolean): SideState {
  const bucket = hubWindowLabel(ctx.windowPreset);
  if (!uncertain) return { kind: "empty", text: `No messages, goals, or wakes ${what} (${bucket}).`, provenance: "measured" };
  const lists = partialListsLabel(ctx);
  const why = lists ? `Only the newest ${lists} are loaded, so older ones in the window may exist.` : "Some wakes could not be traced to a loaded message.";
  return { kind: "empty", text: `No loaded messages, goals, or wakes ${what} (${bucket}). ${why}`, provenance: "unknown" };
}

function sumParts(rs: RibbonFlowRibbon[], key: FlowPartKey): number | null {
  let sum = 0;
  for (const r of rs) {
    const value = r.parts.find((p) => p.key === key)?.value;
    if (value === null) return null;
    sum += value ?? 0;
  }
  return sum;
}

export function buildFanOut(ctx: TopologyViewContext, source: FlowSource): FlowDiagram {
  const bucket = hubWindowLabel(ctx.windowPreset);
  const task = source.kind === "task" ? ctx.data.tasks.find((t) => t.id === source.taskId) : undefined;
  const hubLabel = source.kind === "owner" ? "Owner" : task?.title ?? source.taskId;
  const self = source.kind === "owner" ? OWNER_AGENT_ID : null;
  const { accs, floors, uncertain } = collectSends(ctx, source, ({ m, w }) => {
    const to = m ? m.to_agent : w!.target_agent;
    return to === self ? null : to;
  });
  const sourceKey = source.kind === "owner" ? OWNER_AGENT_ID : `task:${source.taskId}`;
  const right = ribbons(accs.values(), SENDS, (a) => toRibbon(a, `fan:${sourceKey}->${a.id}`, `${hubLabel} → ${a.label}`, SENDS, bucket));
  const sent = right.reduce((sum, r) => sum + r.count, 0);

  const quiet = ctx.data.agents.filter((a) => a.id !== self && !right.some((r) => r.mark.agentId === a.id)).map((a) => a.display_name);
  const notes = right.length && quiet.length
    ? [uncertain ? `No loaded events (older rows not loaded): ${quiet.join(", ")}` : `No traffic (${bucket}): ${quiet.join(", ")}`]
    : [];
  return {
    hub: {
      label: hubLabel,
      mark: {
        kind: source.kind === "task" ? "task" : "hub",
        id: sourceKey,
        label: `Sent by ${hubLabel}`,
        ...countFields(sent, "events", uncertain),
        bucket,
        agentId: rosterId(ctx, self),
        // The owner node opens the owner's latest in-window message or wake; a task node opens its Task Timeline.
        target: source.kind === "task" ? { kind: "task", id: source.taskId } : { kind: "agent", id: OWNER_AGENT_ID },
      },
      parts: SENDS.map((k) => ({ key: k, label: FLOW_LABELS[k], value: sumParts(right, k), floor: floors[k], color: FLOW_COLORS[k] })),
    },
    left: [],
    right,
    leftState: OK,
    rightState: right.length ? OK : emptySends(ctx, `from ${hubLabel}`, uncertain),
    notes,
  };
}

/**
 * Outbound work for a task. The activity limit drops whole items (newest
 * `updated_at` first, crates/hub store/activity/mod.rs), so a loaded item is
 * complete; a missing item while the query was truncated is unknown.
 */
function collectWork(ctx: TopologyViewContext, taskId: string) {
  const inWin = (ts: string | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const accs = accumulator(ctx);
  const item: ActivityItem | undefined = ctx.activity?.find((i) => i.kind === "task" && i.id === taskId);
  let unowned = 0;
  const route = (owner: string | null, part: FlowPartKey, event: RibbonFlowEvent & { target: OrionMarkTarget }) => {
    if (ctx.agentFilter) {
      // A shared item's unattributed row may be the filtered agent's: its ribbon becomes a floor.
      if (owner === null) unowned += 1;
      if (!sameAgent(owner, ctx.agentFilter)) return;
      owner = ctx.agentFilter;
    }
    const acc = owner === null ? accs.get("unattributed", "Unattributed", null) : accs.get(owner);
    acc.counts[part] += 1;
    acc.events.push(event);
  };
  item?.commands.forEach((cmd, i) => {
    if (!inWin(cmd.observed_at)) return;
    const target = { kind: "activity" as const, id: activityEventId(item.id, "command", i) };
    route(commandOwner(item, cmd), "commands", { key: target.id, at: parseHubTime(cmd.observed_at), text: `$ ${cmd.raw || cmd.cmdline.join(" ")}`, color: FLOW_COLORS.commands, target });
  });
  item?.files.forEach((file, i) => {
    if (!inWin(file.observed_at)) return;
    const target = { kind: "activity" as const, id: activityEventId(item.id, "file", i) };
    const owner = item.agents.length === 1 ? item.agents[0] : null;
    route(owner, "files", { key: target.id, at: parseHubTime(file.observed_at), text: `${file.operation} ${file.path}`, color: FLOW_COLORS.files, target });
  });
  if (unowned > 0 && ctx.agentFilter) WORK.forEach((k) => accs.get(ctx.agentFilter!).floors.add(k));
  const known = ctx.activity !== null && (item !== undefined || !ctx.activityTruncated);
  return { accs: accs.map, known, unowned };
}

export function buildBowtie(ctx: TopologyViewContext, taskId: string): FlowDiagram {
  const bucket = hubWindowLabel(ctx.windowPreset);
  const hubLabel = ctx.data.tasks.find((t) => t.id === taskId)?.title ?? taskId;
  const source: FlowSource = { kind: "task", taskId };
  const sends = collectSends(ctx, source, ({ m }) => (m ? m.from_agent : "hub"));
  const hubAcc = sends.accs.get("hub");
  if (hubAcc) { hubAcc.label = "Hub wakes"; hubAcc.agentId = null; }
  // Senders carry messages and goals; the Hub ribbon carries the task's wakes (the Hub timeline's wake actor).
  const left = ribbons(sends.accs.values(), SENDS, (a) =>
    toRibbon(a, `in:${a.id}->task:${taskId}`, `${a.label} → ${hubLabel}`, a === hubAcc ? ["wakes"] : ["messages", "goals"], bucket));
  const work = collectWork(ctx, taskId);
  const right = work.known
    ? ribbons(work.accs.values(), WORK, (a) => toRibbon(a, `out:task:${taskId}->${a.id}`, `${hubLabel} → ${a.label}`, WORK, bucket))
    : [];
  const filterName = ctx.agentFilter ? agentLabel(ctx, ctx.agentFilter) : "";

  let rightState: SideState = OK;
  if (!work.known) {
    const why = ctx.activity === null ? "activity not loaded" : "the activity query hit its row limit before this task";
    rightState = { kind: "empty", text: `Commands run and files touched: — (${why}).`, provenance: "unknown" };
  } else if (!right.length) {
    rightState = work.unowned
      ? { kind: "empty", text: `No commands or files attributed to ${filterName} (${bucket}); ${work.unowned} in this shared task have no single owner.`, provenance: "unknown" }
      : { kind: "empty", text: `No commands run or files touched (${bucket}).`, provenance: "measured" };
  }
  const notes = work.unowned && right.length
    ? [`${work.unowned} commands or files in this shared task have no single owner and are not shown under the agent filter.`]
    : [];
  const inbound = left.reduce((sum, r) => sum + r.count, 0);
  return {
    hub: {
      label: hubLabel,
      mark: { kind: "task", id: `task:${taskId}`, label: "Inbound events", ...countFields(inbound, "events", sends.uncertain), bucket, target: { kind: "task", id: taskId } },
      parts: [
        ...SENDS.map((k) => ({ key: k, label: FLOW_LABELS[k], value: sumParts(left, k), floor: sends.floors[k], color: FLOW_COLORS[k] })),
        ...WORK.map((k) => ({ key: k, label: FLOW_LABELS[k], value: work.known ? sumParts(right, k) : null, floor: work.unowned > 0, color: FLOW_COLORS[k] })),
      ],
    },
    left,
    right,
    leftState: left.length ? OK : emptySends(ctx, "for this task", sends.uncertain),
    rightState,
    notes,
  };
}

/** Tasks for the source pickers, most recently updated first. */
export function taskOptions(tasks: TopologyTask[]): TopologyTask[] {
  return [...tasks].sort((a, b) => (parseHubTime(b.updated_at) ?? -Infinity) - (parseHubTime(a.updated_at) ?? -Infinity));
}

/** The most recently updated task with any in-window flow, else the most recently updated task. */
export function defaultBowtieTask(ctx: TopologyViewContext, tasks: TopologyTask[]): string | null {
  const inWin = (ts: string | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const busy = (t: TopologyTask) =>
    ctx.data.messages.some((m) => m.task_id === t.id && inWin(m.created_at))
    || ctx.data.wakes.some((w) => wakeNamesTask(w, t.id) && inWin(w.created_at))
    || Boolean(ctx.activity?.some((i) => i.kind === "task" && i.id === t.id
      && (i.commands.some((c) => inWin(c.observed_at)) || i.files.some((f) => inWin(f.observed_at)))));
  return (tasks.find(busy) ?? tasks[0])?.id ?? null;
}
