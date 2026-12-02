/**
 * Map a clicked Orion mark to what the D1 timeline drawer shows (#382).
 * Only fields the Hub record already has are copied; nothing is invented.
 */
import type { OrionMark } from "../../../common/telemetry/orion/interaction";
import { inHubWindow, parseHubTime, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { TaskTimelineEvent, TimelineEventStatus, TimelineEventType } from "../timeline/types";
import type { ActivityItem } from "../types";
import { activityTimelineEvent } from "./activityEvents";
import type { TopologyMessage, TopologyWake } from "./topologyTypes";

const MESSAGE_STATUS: Record<string, TimelineEventStatus> = {
  pending: "pending",
  acked: "in_progress",
  done: "completed",
  cancelled: "cancelled",
};

const WAKE_STATUS: Record<string, TimelineEventStatus> = {
  pending: "pending",
  delivered: "completed",
  cancelled: "cancelled",
};

function messageType(kind: string | undefined): TimelineEventType {
  if (kind === "handoff") return "handoff";
  if (kind === "wake") return "wake";
  return "message";
}

export function messageToTimelineEvent(msg: TopologyMessage): TaskTimelineEvent {
  return {
    id: msg.id ?? "",
    task_id: "",
    timestamp: msg.created_at ?? "",
    event_type: messageType(msg.kind),
    actor: msg.from_agent,
    target: msg.to_agent,
    summary: `${msg.kind ?? "message"} from ${msg.from_agent} to ${msg.to_agent}`,
    status: MESSAGE_STATUS[msg.status] ?? "pending",
    metadata: { source: "hub_list_messages", hub_status: msg.status, kind: msg.kind ?? null },
  };
}

export function wakeToTimelineEvent(wake: TopologyWake): TaskTimelineEvent {
  return {
    id: wake.id ?? "",
    task_id: "",
    timestamp: wake.created_at ?? "",
    event_type: "wake",
    actor: wake.target_agent,
    target: null,
    summary: `Wake for ${wake.target_agent}`,
    detail: wake.reason ?? null,
    status: WAKE_STATUS[wake.status] ?? "pending",
    metadata: { source: "hub_list_wakes", hub_status: wake.status },
  };
}

export type DrawerResolution =
  | { kind: "event"; event: TaskTimelineEvent }
  | { kind: "task"; taskId: string }
  | { kind: "empty"; message: string };

/** Latest in-window message or wake involving the agent, as a drawer event. */
export function latestAgentEvent(
  agentId: string,
  messages: TopologyMessage[],
  wakes: TopologyWake[],
  windowPreset: HubWindowPreset,
  now: number,
): TaskTimelineEvent | null {
  let best: { at: number; event: () => TaskTimelineEvent } | null = null;
  for (const m of messages) {
    if (m.from_agent !== agentId && m.to_agent !== agentId) continue;
    if (!inHubWindow(m.created_at, windowPreset, now)) continue;
    const at = parseHubTime(m.created_at) ?? 0;
    if (!best || at > best.at) best = { at, event: () => messageToTimelineEvent(m) };
  }
  for (const w of wakes) {
    if (w.target_agent !== agentId || !inHubWindow(w.created_at, windowPreset, now)) continue;
    const at = parseHubTime(w.created_at) ?? 0;
    if (!best || at > best.at) best = { at, event: () => wakeToTimelineEvent(w) };
  }
  return best ? best.event() : null;
}

/**
 * `partial` is true when the message or wake list is partial for the window
 * (`anyPartial` of the coverage): an agent with no loaded event then gets no
 * claim that it had none. `activity` is the view's `hub_get_activity_view`
 * rows, read for `activity` targets (commands run, files touched).
 */
export function resolveDrawerTarget(
  mark: OrionMark,
  messages: TopologyMessage[],
  wakes: TopologyWake[],
  windowPreset: HubWindowPreset,
  now: number,
  partial: boolean,
  activity: ActivityItem[] | null = null,
): DrawerResolution {
  const target = mark.target;
  if (!target) return { kind: "empty", message: `${mark.label} has no timeline event.` };
  if (target.kind === "task") return { kind: "task", taskId: target.id };
  if (target.kind === "message") {
    const msg = messages.find((m) => m.id === target.id);
    if (msg) return { kind: "event", event: messageToTimelineEvent(msg) };
  } else if (target.kind === "wake") {
    const wake = wakes.find((w) => w.id === target.id);
    if (wake) return { kind: "event", event: wakeToTimelineEvent(wake) };
  } else if (target.kind === "activity") {
    const event = activityTimelineEvent(target.id, activity);
    if (event) return { kind: "event", event };
  } else {
    const event = latestAgentEvent(target.id, messages, wakes, windowPreset, now);
    if (event) return { kind: "event", event };
    return {
      kind: "empty",
      message: partial
        ? `No loaded messages or wakes for ${target.id} in this window. Only the newest rows are loaded, so older ones in the window may exist.`
        : `No messages or wakes for ${target.id} in this window.`,
    };
  }
  return { kind: "empty", message: "That record is no longer loaded." };
}
