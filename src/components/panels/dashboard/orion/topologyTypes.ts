/**
 * Inputs for the Work dashboard topology switcher (#382). Every field here is
 * one DashboardPanel already loads; optional fields stay optional so a view
 * never invents them.
 */
import type { HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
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
}

export interface TopologyWake {
  id?: string;
  target_agent: string;
  status: string;
  created_at?: string;
  reason?: string | null;
}

export interface TopologyData {
  agents: TopologyAgent[];
  metrics: TopologyMetric[];
  budgets: TopologyBudget[];
  tasks: TopologyTask[];
  messages: TopologyMessage[];
  wakes: TopologyWake[];
}

/** What every registered topology view receives. */
export interface TopologyViewContext {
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
  /** True when the unfiltered message list is at `MESSAGE_LIST_LIMIT` (message counts are a floor). */
  messagesTruncated: boolean;
  /** True when the unfiltered wake list is at `WAKE_LIST_LIMIT` (wake counts are a floor). */
  wakesTruncated: boolean;
  /** `hub_get_scorecard` agent rows; null until loaded, on error, or when the view does not ask. */
  scorecard: AgentScorecardRow[] | null;
}

/**
 * Row caps of the lists DashboardPanel loads: `hub_list_messages` returns the
 * newest 200 rows (crates/hub store/messages/queries.rs) and `hub_list_wakes`
 * the newest 100 (store/messages/wakes.rs). A list at its cap may be missing
 * older rows, so every count built from it is a floor.
 */
export const MESSAGE_LIST_LIMIT = 200;
export const WAKE_LIST_LIMIT = 100;

/** A count shown as a floor (`≥ n`) when its source list hit a row cap. */
export function floorText(count: number, floor: boolean): string {
  return `${floor ? "≥ " : ""}${count.toLocaleString()}`;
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
