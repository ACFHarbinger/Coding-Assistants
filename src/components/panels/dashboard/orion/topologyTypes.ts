/**
 * Inputs for the Work dashboard topology switcher (#382). Every field here is
 * one DashboardPanel already loads; optional fields stay optional so a view
 * never invents them.
 */
import type { HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { ActivityItem } from "../types";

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
