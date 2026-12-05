/**
 * Ribbon flow builders (#383). Pure functions over `TopologyViewContext`:
 *
 * - Fan-out: one source (the owner, every sender, or a task) splits into
 *   ribbons toward each roster agent. A ribbon is one band per kind
 *   (messages, goals, wakes) and its width is the in-window count.
 * - Bowtie: inbound ribbons (messages and goals per sender, plus linked wakes:
 *   requested by a task message, or a stage dispatch whose reason names the task)
 *   enter a task; outbound ribbons leave it as the commands run and files
 *   touched that `hub_get_activity_view` aggregates for that task.
 *
 * Every band carries an `OrionMark`. Counts come from `countFields`, so a
 * partial list gives a `≥ n` floor; an amount the rows cannot tell (goal
 * bodies missing, wake links missing, activity not loaded) is null and reads
 * as an em dash. As on the Dot Field, a wake-tagged send is a `kind=wake`
 * message row and a wake row, so it shows in both the Messages and Wakes bands.
 */
import { hubWindowLabel, inHubWindow, parseHubTime } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMark, OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import type { TaskTimelineEvent, TimelineEventStatus } from "../timeline/types";
import type { ActivityCommandRun, ActivityFileTouch, ActivityItem } from "../types";
import {
  commandOwner,
  countFields,
  isGoalMessage,
  sameAgent,
  type TopologyMessage,
  type TopologyViewContext,
  type TopologyWake,
} from "./topologyTypes";

/** `from_agent` of sends the owner makes from the desktop and the chat bridges. */
export const OWNER_AGENT = "human";

export type RibbonKind = "message" | "goal" | "wake" | "command" | "file";

export interface RibbonEvent {
  at: number | null;
  text: string;
  target: OrionMarkTarget | null;
  /** Commands and files: the drawer event built from the activity row (they have no Hub record id). */
  timeline?: TaskTimelineEvent;
}

export interface RibbonBand {
  kind: RibbonKind;
  /** Null when the rows cannot tell the amount (rendered as an em dash, never drawn). */
  count: number | null;
  /** Underlying events, newest first. The band's drawer target is the first one. */
  events: RibbonEvent[];
  mark: OrionMark;
}

export interface RibbonNode {
  id: string;
  label: string;
  bands: RibbonBand[];
}

export interface RibbonFlow {
  center: { id: string; label: string };
  left: RibbonNode[];
  right: RibbonNode[];
  /** Sum of the known band counts; 0 means the empty-state chip. */
  knownTotal: number;
}

/** Fan-out source: `owner`, `all` (every sender), or `task:<id>`. */
export type FanOutSource = "owner" | "all" | `task:${string}`;

export const KIND_LABEL: Record<RibbonKind, { label: string; unit: string }> = {
  message: { label: "Messages", unit: "messages" },
  goal: { label: "Goals", unit: "goals" },
  wake: { label: "Wakes", unit: "wakes" },
  command: { label: "Commands run", unit: "commands" },
  file: { label: "Files touched", unit: "files" },
};

const newestFirst = (a: RibbonEvent, b: RibbonEvent) => (b.at ?? -Infinity) - (a.at ?? -Infinity);

function messageEvent(m: TopologyMessage): RibbonEvent {
  const goal = isGoalMessage(m) ? "goal" : m.kind ?? "message";
  return { at: parseHubTime(m.created_at), text: `${goal} ${m.from_agent} → ${m.to_agent} · ${m.status}`, target: m.id ? { kind: "message", id: m.id } : null };
}

function wakeEvent(w: TopologyWake): RibbonEvent {
  return { at: parseHubTime(w.created_at), text: `wake for ${w.target_agent} · ${w.status}${w.reason ? ` · ${w.reason}` : ""}`, target: w.id ? { kind: "wake", id: w.id } : null };
}

function band(
  ctx: TopologyViewContext,
  kind: RibbonKind,
  id: string,
  label: string,
  count: number | null,
  floor: boolean,
  events: RibbonEvent[],
  agentId: string | null,
  fallback: OrionMarkTarget | null,
): RibbonBand {
  const { unit } = KIND_LABEL[kind];
  const sorted = [...events].sort(newestFirst);
  const value = count === null ? { value: null, unit, provenance: "unknown" as const } : countFields(count, unit, floor);
  const target = sorted.find((e) => e.target)?.target ?? fallback;
  const markKind = kind === "command" || kind === "file" ? "task" : kind;
  return { kind, count, events: sorted, mark: { kind: markKind, id, label, ...value, bucket: hubWindowLabel(ctx.windowPreset), agentId, target } };
}

/** Split messages into plain and goal sends; `known` is false when bodies are missing. */
function splitGoals(rows: TopologyMessage[]) {
  const known = rows.every((m) => typeof m.body === "string");
  return { known, goals: known ? rows.filter(isGoalMessage) : [], plain: known ? rows.filter((m) => !isGoalMessage(m)) : rows };
}

/** Message bands (plain + goals) for a set of rows; goals read as an em dash when bodies are missing. */
function messageBands(ctx: TopologyViewContext, prefix: string, title: string, rows: TopologyMessage[], agentId: string | null, fallback: OrionMarkTarget | null, bodiesKnown: boolean): RibbonBand[] {
  const split = splitGoals(rows);
  const known = bodiesKnown && split.known;
  return [
    band(ctx, "message", `${prefix}:message`, known ? `Messages ${title}` : `Messages ${title} (goals not split)`, split.plain.length, ctx.messagesPartial, split.plain.map(messageEvent), agentId, fallback),
    band(ctx, "goal", `${prefix}:goal`, `Goals ${title}`, known ? split.goals.length : null, ctx.messagesPartial, split.goals.map(messageEvent), agentId, fallback),
  ];
}

/** Rows without a `task_id` field (an older Hub, or a caller that drops it): task membership is unknown. */
export function taskIdsKnown(messages: TopologyMessage[]): boolean {
  return messages.every((m) => m.task_id !== undefined);
}

/**
 * Whether a wake's reason names the task. The Hub dispatches a stage with the
 * reason `task <id> <stage>` (crates/hub store/tasks) and its task timeline
 * correlates wakes by that reason as well as by message; the id must match as
 * a whole word, so `task t10` is not a wake for `t1`.
 */
export function wakeNamesTask(w: TopologyWake, taskId: string): boolean {
  const words = (w.reason ?? "").split(/\s+/);
  return words.some((word, i) => word === "task" && words[i + 1] === taskId);
}

/**
 * In-window wakes linked to one of `messageIds`, or (with `taskId`) whose reason
 * names that task; null when the rows carry no `message_id` field.
 */
function linkedWakes(wakes: TopologyWake[], messageIds: Set<string>, taskId: string | null = null): TopologyWake[] | null {
  if (wakes.some((w) => w.message_id === undefined)) return null;
  return wakes.filter((w) => (w.message_id != null && messageIds.has(w.message_id)) || (taskId !== null && wakeNamesTask(w, taskId)));
}

export function agentName(ctx: TopologyViewContext, id: string): string {
  if (id === OWNER_AGENT) return "Owner";
  return ctx.allData.agents.find((a) => a.id === id)?.display_name ?? id;
}

export function taskTitle(ctx: TopologyViewContext, taskId: string): string {
  return ctx.data.tasks.find((t) => t.id === taskId)?.title
    ?? ctx.activity?.find((i) => i.kind === "task" && i.id === taskId)?.title
    ?? taskId;
}

function sourceLabel(ctx: TopologyViewContext, source: FanOutSource): string {
  if (source === "owner") return "Owner";
  if (source === "all") return "All senders";
  return taskTitle(ctx, source.slice(5));
}

/** Messages, goals, and wakes whose amount the rows cannot tell (em dash, unknown). */
function unknownBands(ctx: TopologyViewContext, prefix: string, title: string, agentId: string | null, fallback: OrionMarkTarget | null): RibbonBand[] {
  return (["message", "goal", "wake"] as const).map((kind) => band(ctx, kind, `${prefix}:${kind}`, `${KIND_LABEL[kind].label} ${title}`, null, false, [], agentId, fallback));
}

function finish(center: RibbonFlow["center"], left: RibbonNode[], right: RibbonNode[]): RibbonFlow {
  const knownTotal = [...left, ...right].flatMap((n) => n.bands).reduce((sum, b) => sum + (b.count ?? 0), 0);
  return { center, left, right, knownTotal };
}

/** Fan-out: the source splits into one ribbon per roster agent (messages, goals, wakes). */
export function buildFanOut(ctx: TopologyViewContext, source: FanOutSource): RibbonFlow {
  const inWindow = (ts: string | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const fromSource = (m: TopologyMessage) =>
    source === "all" ? true : source === "owner" ? m.from_agent === OWNER_AGENT : m.task_id === source.slice(5);
  const sourceRows = ctx.data.messages.filter(fromSource);
  const winRows = sourceRows.filter((m) => inWindow(m.created_at));
  const bodiesKnown = splitGoals(winRows).known;
  const sourceIds = new Set(sourceRows.map((m) => m.id).filter((id): id is string => Boolean(id)));
  const name = sourceLabel(ctx, source);
  const unknownSource = source.startsWith("task:") && !taskIdsKnown(ctx.data.messages);

  const right = ctx.data.agents.filter((a) => a.id !== OWNER_AGENT).map((agent): RibbonNode => {
    const prefix = `fan:${source}->${agent.id}`;
    const title = `${name} → ${agent.display_name}`;
    const fallback: OrionMarkTarget = { kind: "agent", id: agent.id };
    const rows = winRows.filter((m) => m.to_agent === agent.id);
    const agentWakes = ctx.data.wakes.filter((w) => w.target_agent === agent.id && inWindow(w.created_at));
    // Every sender: all wakes for the agent. Owner: only wakes requested by one of its loaded messages.
    // Task: those, plus the Hub's stage dispatches whose reason names the task.
    const wakes = source === "all" ? agentWakes : linkedWakes(agentWakes, sourceIds, source.startsWith("task:") ? source.slice(5) : null);
    const wakeFloor = ctx.wakesPartial || (source !== "all" && ctx.messagesPartial);
    if (unknownSource) return { id: agent.id, label: agent.display_name, bands: unknownBands(ctx, prefix, title, agent.id, fallback) };
    return {
      id: agent.id,
      label: agent.display_name,
      bands: [
        ...messageBands(ctx, prefix, title, rows, agent.id, fallback, bodiesKnown),
        band(ctx, "wake", `${prefix}:wake`, `Wakes ${title}`, wakes ? wakes.length : null, wakeFloor, (wakes ?? []).map(wakeEvent), agent.id, fallback),
      ],
    };
  });
  return finish({ id: `source:${source}`, label: name }, [], right);
}

/** Same status rule as the Hub task timeline for audit rows (crates/hub activity/timeline.rs). */
function auditStatus(status: string | undefined): TimelineEventStatus {
  return status === "denied" || status === "quarantined" ? "failed" : status === "pending" ? "paused" : "completed";
}

function commandEvent(item: ActivityItem, cmd: ActivityCommandRun, taskId: string): RibbonEvent {
  const text = cmd.raw || cmd.cmdline.join(" ") || (cmd.exe ?? "command");
  // A command comes from the same audit row as a file touch at the same instant; that row carries its status.
  const audit = item.files.find((f) => f.observed_at === cmd.observed_at);
  const timeline: TaskTimelineEvent | undefined = audit && {
    id: `${taskId}:tool:${cmd.observed_at}`,
    task_id: taskId,
    timestamp: cmd.observed_at,
    event_type: "tool",
    actor: commandOwner(item, cmd) ?? cmd.attribution ?? item.agents.join(", "),
    summary: `Tool execution: ${text}`,
    status: auditStatus(audit.status),
    metadata: { source: "hub_get_activity_view", audit_source: cmd.source, exe: cmd.exe ?? null },
  };
  return { at: parseHubTime(cmd.observed_at), text, target: { kind: "task", id: taskId }, timeline };
}

function fileEvent(item: ActivityItem, file: ActivityFileTouch, taskId: string): RibbonEvent {
  const timeline: TaskTimelineEvent = {
    id: `${taskId}:file:${file.observed_at}:${file.path}`,
    task_id: taskId,
    timestamp: file.observed_at,
    event_type: "file",
    actor: item.agents.length === 1 ? item.agents[0] : item.agents.join(", "),
    summary: `File ${file.operation}: ${file.path}`,
    status: auditStatus(file.status),
    metadata: { source: "hub_get_activity_view", hub_status: file.status, content_hash: file.content_hash ?? null },
  };
  return { at: parseHubTime(file.observed_at), text: `${file.operation} ${file.path}`, target: { kind: "task", id: taskId }, timeline };
}

/** Commands and files the activity view aggregated for the task, inside the window. */
function outboundBands(ctx: TopologyViewContext, taskId: string): RibbonNode[] {
  const task: OrionMarkTarget = { kind: "task", id: taskId };
  const title = `from ${taskTitle(ctx, taskId)}`;
  const node = (kind: RibbonKind, b: RibbonBand): RibbonNode => ({ id: `out:${kind}`, label: KIND_LABEL[kind].label, bands: [b] });
  const unknown = (kind: RibbonKind) => node(kind, band(ctx, kind, `bowtie:${taskId}:${kind}`, `${KIND_LABEL[kind].label} ${title}`, null, false, [], null, task));
  const item = ctx.activity?.find((i) => i.kind === "task" && i.id === taskId);
  // Not loaded, or the task fell outside a truncated activity read: the amount is unknown.
  if (!ctx.activity || (!item && ctx.activityTruncated)) return [unknown("command"), unknown("file")];
  const inWindow = (ts: string) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  const filter = ctx.agentFilter;
  const commands = (item?.commands ?? []).filter((c) => inWindow(c.observed_at));
  const owned = filter && item ? commands.filter((c) => sameAgent(commandOwner(item, c), filter)) : commands;
  const unattributed = Boolean(filter && item && commands.some((c) => commandOwner(item, c) === null));
  const files = (item?.files ?? []).filter((f) => inWindow(f.observed_at));
  // Under the agent filter a shared item's unattributed commands and its files cannot be split: a floor.
  const shared = Boolean(filter && item && item.agents.length > 1);
  const ownFiles = shared ? [] : files;
  return [
    node("command", band(ctx, "command", `bowtie:${taskId}:command`, `${KIND_LABEL.command.label} ${title}`, owned.length, ctx.activityTruncated || unattributed, owned.map((c) => commandEvent(item!, c, taskId)), null, task)),
    node("file", band(ctx, "file", `bowtie:${taskId}:file`, `${KIND_LABEL.file.label} ${title}`, ownFiles.length, ctx.activityTruncated || shared, ownFiles.map((f) => fileEvent(item!, f, taskId)), null, task)),
  ];
}

/** Bowtie: senders' messages and goals plus linked wakes enter the task; commands and files leave it. */
export function buildBowtie(ctx: TopologyViewContext, taskId: string): RibbonFlow {
  const taskRows = ctx.data.messages.filter((m) => m.task_id === taskId);
  const winRows = taskRows.filter((m) => inHubWindow(m.created_at, ctx.windowPreset, ctx.now));
  const bodiesKnown = splitGoals(winRows).known;
  const name = taskTitle(ctx, taskId);
  const senders = [...new Set(winRows.map((m) => m.from_agent))];
  if (!taskIdsKnown(ctx.data.messages)) {
    const left = [{ id: "in:unknown", label: "Senders", bands: unknownBands(ctx, `bowtie:${taskId}:in`, `→ ${name}`, null, { kind: "task", id: taskId }) }];
    return finish({ id: `task:${taskId}`, label: name }, left, outboundBands(ctx, taskId));
  }
  const left: RibbonNode[] = senders.map((sender) => {
    const roster = ctx.allData.agents.some((a) => a.id === sender);
    const fallback: OrionMarkTarget = roster ? { kind: "agent", id: sender } : { kind: "task", id: taskId };
    const title = `${agentName(ctx, sender)} → ${name}`;
    return { id: `in:${sender}`, label: agentName(ctx, sender), bands: messageBands(ctx, `bowtie:${taskId}:${sender}`, title, winRows.filter((m) => m.from_agent === sender), roster ? sender : null, fallback, bodiesKnown) };
  });
  const ids = new Set(taskRows.map((m) => m.id).filter((id): id is string => Boolean(id)));
  const winWakes = ctx.data.wakes.filter((w) => inHubWindow(w.created_at, ctx.windowPreset, ctx.now));
  const wakes = linkedWakes(winWakes, ids, taskId);
  if (wakes === null || wakes.length > 0) {
    left.push({ id: "in:wakes", label: "Hub wakes", bands: [band(ctx, "wake", `bowtie:${taskId}:wake`, `Wakes → ${name}`, wakes ? wakes.length : null, ctx.wakesPartial || ctx.messagesPartial, (wakes ?? []).map(wakeEvent), null, { kind: "task", id: taskId })] });
  }
  return finish({ id: `task:${taskId}`, label: name }, left, outboundBands(ctx, taskId));
}

/** Tasks the bowtie and fan-out can center on, busiest in the window first. */
export function ribbonTaskOptions(ctx: TopologyViewContext): Array<{ id: string; title: string; events: number }> {
  const seen = new Map<string, { id: string; title: string; events: number }>();
  ctx.data.tasks.forEach((t) => seen.set(t.id, { id: t.id, title: t.title, events: 0 }));
  ctx.activity?.forEach((i) => { if (i.kind === "task" && !seen.has(i.id)) seen.set(i.id, { id: i.id, title: i.title, events: 0 }); });
  const inWindow = (ts: string | undefined) => inHubWindow(ts, ctx.windowPreset, ctx.now);
  ctx.data.messages.forEach((m) => { const t = m.task_id ? seen.get(m.task_id) : undefined; if (t && inWindow(m.created_at)) t.events += 1; });
  ctx.activity?.forEach((i) => {
    const t = i.kind === "task" ? seen.get(i.id) : undefined;
    if (t) t.events += i.commands.filter((c) => inWindow(c.observed_at)).length + i.files.filter((f) => inWindow(f.observed_at)).length;
  });
  return [...seen.values()].sort((a, b) => b.events - a.events);
}
