/**
 * Inputs for the Work dashboard topology switcher (#382). Every field here is
 * one DashboardPanel already loads; optional fields stay optional so a view
 * never invents them.
 */
import { parseHubTime, windowSinceMs, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMark } from "../../../common/telemetry/orion/interaction";
import type { ProvenanceKind } from "../../../common/telemetry/gauges";
import type { AgentScorecardRow } from "../../hub/types";
import type { ActivityCommandRun, ActivityItem } from "../types";

export interface TopologyAgent {
  id: string;
  display_name: string;
}

export interface TopologyMetric {
  agent_id: string;
  lines_written: number;
  tokens_used: number;
  tokens_cached: number;
  provider_calls: number;
}

export interface TopologyBudget {
  agent_id: string;
  limit_units: number;
  spent_units: number;
  paused: boolean;
}

export interface TopologyTask {
  id: string;
  title: string;
  status: string;
  updated_at?: string;
}

export interface TopologyMessage {
  id?: string;
  from_agent: string;
  to_agent: string;
  kind?: string;
  status: string;
  created_at?: string;
  /** Stored body from `hub_list_messages`; goal sends start with `/goal [GOAL]`. */
  body?: string;
  /** Task the message belongs to (`hub_list_messages` returns it; ribbon task sources). */
  task_id?: string | null;
}

export interface TopologyWake {
  id?: string;
  target_agent: string;
  status: string;
  created_at?: string;
  reason?: string | null;
  /** Message that requested the wake (`hub_list_wakes` returns it; ribbon wake links). */
  message_id?: string | null;
}

export interface TopologyData {
  agents: TopologyAgent[];
  metrics: TopologyMetric[];
  budgets: TopologyBudget[];
  tasks: TopologyTask[];
  messages: TopologyMessage[];
  wakes: TopologyWake[];
}

/**
 * Window-aware coverage of the capped message and wake lists, computed once
 * per window/data change by DashboardOrionTopology (`topologyCoverage`) from
 * the unfiltered lists (the backend cap applies before the agent filter).
 */
export interface TopologyCoverage {
  /**
   * The message list is at `MESSAGE_LIST_LIMIT` and the selected window reaches
   * before its oldest loaded row (always, in `all`): in-window messages may be
   * missing. Counts become floors, ratios estimated, absent recency unknown.
   */
  messagesPartial: boolean;
  /** Same rule for the wake list at `WAKE_LIST_LIMIT`. */
  wakesPartial: boolean;
  /**
   * Epoch ms of the oldest loaded message when the list is at its cap: every
   * message at or after it is loaded. Null when the list is below its cap
   * (complete); Infinity when capped and no row has a parseable timestamp.
   */
  messagesCoverageStart: number | null;
  /** Same as `messagesCoverageStart`, for the wake list. */
  wakesCoverageStart: number | null;
}

/** What every registered topology view receives. */
export interface TopologyViewContext extends TopologyCoverage {
  /** Data already narrowed by the right-click agent filter. */
  data: TopologyData;
  /** Unfiltered data, for share-of-workspace denominators. */
  allData: TopologyData;
  windowPreset: HubWindowPreset;
  /** Captured once per window/data change; never ticks on its own. */
  now: number;
  agentFilter: string | null;
  /** `hub_get_activity_view` rows for the window; null until loaded or when the view does not ask. */
  activity: ActivityItem[] | null;
  /** True when the activity query hit its row limit (counts are a floor). */
  activityTruncated: boolean;
  /** `hub_get_scorecard` agent rows; null until loaded, on error, or when the view does not ask. */
  scorecard: AgentScorecardRow[] | null;
  /**
   * Timeline replay cursor (#385), set only for views registered with `replay`
   * while the user plays or scrubs. `data.messages`/`data.wakes` then hold only
   * rows at or before `at`; `now`, the window, and the coverage stay live.
   */
  replay?: TopologyReplay | null;
}

/** The moment a replaying view shows (`replayTimeline.ts` has the helpers). */
export interface TopologyReplay {
  /** Epoch ms of the replay cursor. */
  at: number;
  /** Human time of the cursor, e.g. for "last 24h · as of …" buckets. */
  label: string;
}

/**
 * Row caps of the lists DashboardPanel loads: `hub_list_messages` returns the
 * newest 200 rows (crates/hub store/messages/queries.rs) and `hub_list_wakes`
 * the newest 100 (store/messages/wakes.rs). A list at its cap may be missing
 * rows older than its oldest loaded row.
 */
export const MESSAGE_LIST_LIMIT = 200;
export const WAKE_LIST_LIMIT = 100;

/**
 * The one coverage rule for a capped list. Below its cap a list is complete.
 * At its cap it covers only rows at or after its oldest loaded `created_at`,
 * so the window is fully covered when the window start is at or after that
 * coverage start, and partial otherwise. `all` has no start: a capped list is
 * always partial there.
 */
export function listCoverage(
  rows: ReadonlyArray<{ created_at?: string }>,
  limit: number,
  windowPreset: HubWindowPreset,
  now: number,
): { coverageStart: number | null; partial: boolean } {
  if (rows.length < limit) return { coverageStart: null, partial: false };
  let coverageStart = Infinity;
  for (const row of rows) {
    const at = parseHubTime(row.created_at);
    if (at !== null && at < coverageStart) coverageStart = at;
  }
  const since = windowSinceMs(windowPreset, now);
  return { coverageStart, partial: since === null || since < coverageStart };
}

/** `listCoverage` for both lists. Pass the unfiltered lists: the backend cap applies before any agent filter. */
export function topologyCoverage(
  messages: ReadonlyArray<{ created_at?: string }>,
  wakes: ReadonlyArray<{ created_at?: string }>,
  windowPreset: HubWindowPreset,
  now: number,
): TopologyCoverage {
  const m = listCoverage(messages, MESSAGE_LIST_LIMIT, windowPreset, now);
  const w = listCoverage(wakes, WAKE_LIST_LIMIT, windowPreset, now);
  return { messagesPartial: m.partial, wakesPartial: w.partial, messagesCoverageStart: m.coverageStart, wakesCoverageStart: w.coverageStart };
}

export function anyPartial(c: TopologyCoverage): boolean {
  return c.messagesPartial || c.wakesPartial;
}

/** "messages", "wakes", "messages and wakes", or null: the lists that are partial for the window. */
export function partialListsLabel(c: TopologyCoverage): string | null {
  const lists = [c.messagesPartial ? "messages" : null, c.wakesPartial ? "wakes" : null].filter(Boolean);
  return lists.length ? lists.join(" and ") : null;
}

/**
 * True when every in-window message and wake at or after `ms` is loaded (no
 * partial list's coverage starts after `ms`). A bucket starting at `ms` then
 * counts exactly, and a latest loaded event at `ms` cannot be beaten by an
 * unloaded newer row.
 */
export function coveredFrom(c: TopologyCoverage, ms: number): boolean {
  const misses = (partial: boolean, start: number | null) => partial && start !== null && ms < start;
  return !misses(c.messagesPartial, c.messagesCoverageStart) && !misses(c.wakesPartial, c.wakesCoverageStart);
}

/**
 * Provenance of an agent's latest loaded in-window message or wake time
 * (`at`, null when none is loaded). `measured` when nothing newer can be
 * missing (a null `at` then means "no event in the window"); `estimated` when
 * `at` is only a floor; `unknown` when nothing is loaded while a list is
 * partial: render an em dash and never call the agent idle or quiet.
 */
export function lastSeenProvenance(c: TopologyCoverage, at: number | null): ProvenanceKind {
  if (at === null) return anyPartial(c) ? "unknown" : "measured";
  return coveredFrom(c, at) ? "measured" : "estimated";
}

/** A count shown as a floor (`≥ n`) when its source list is partial for the window. */
export function floorText(count: number, floor: boolean): string {
  return `${floor ? "≥ " : ""}${count.toLocaleString()}`;
}

/** OrionMark value fields for a count: measured, or a floor (`≥ n unit`, estimated). */
export function countFields(count: number, unit: string, floor: boolean): Pick<OrionMark, "value" | "unit" | "provenance" | "display"> {
  return floor
    ? { value: count, unit, provenance: "estimated", display: `${floorText(count, true)} ${unit}` }
    : { value: count, unit, provenance: "measured" };
}

/**
 * Accepted goal sends are stored as message rows whose body is rewritten to
 * start with `/goal [GOAL]` (crates/hub `goal_delivery_body`).
 */
export const GOAL_BODY_PREFIX = "/goal [GOAL]";

export function isGoalMessage(message: TopologyMessage): boolean {
  return typeof message.body === "string" && message.body.startsWith(GOAL_BODY_PREFIX);
}

/** Agent ids match case-insensitively, like `ActivityFilter.agent` on the Hub side. */
export function sameAgent(left: string | null | undefined, right: string | null | undefined): boolean {
  return Boolean(left && right && left.toLowerCase() === right.toLowerCase());
}

/** Keep only activity items that name the filtered agent (all items when no filter). */
export function filterActivity(items: ActivityItem[] | null, agentId: string | null): ActivityItem[] | null {
  if (!items || !agentId) return items;
  return items.filter((item) => item.agents.some((a) => sameAgent(a, agentId)));
}

/**
 * The one agent a command belongs to: its `attribution` when that names one
 * of the item's agents, else the item's only agent. Null when shared.
 */
export function commandOwner(item: ActivityItem, cmd: ActivityCommandRun): string | null {
  const attributed = item.agents.find((a) => sameAgent(a, cmd.attribution));
  if (attributed) return attributed;
  return item.agents.length === 1 ? item.agents[0] : null;
}

const TERMINAL_TASK = new Set(["completed", "done", "failed", "cancelled"]);

export function isOpenTask(task: TopologyTask): boolean {
  return !TERMINAL_TASK.has(task.status);
}

/** Narrow data to one agent. Constellation keeps the agent's direct message peers. */
export function filterTopologyData(data: TopologyData, agentId: string | null, keepPeers = false): TopologyData {
  if (!agentId) return data;
  const messages = data.messages.filter((m) => m.from_agent === agentId || m.to_agent === agentId);
  const keep = new Set([agentId]);
  if (keepPeers) messages.forEach((m) => { keep.add(m.from_agent); keep.add(m.to_agent); });
  return {
    agents: data.agents.filter((a) => keep.has(a.id)),
    metrics: data.metrics.filter((m) => keep.has(m.agent_id)),
    budgets: data.budgets.filter((b) => keep.has(b.agent_id)),
    tasks: data.tasks,
    messages,
    wakes: data.wakes.filter((w) => keep.has(w.target_agent)),
  };
}
