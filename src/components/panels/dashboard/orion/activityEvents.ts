/**
 * Commands run and files touched from `hub_get_activity_view`, as D1 drawer
 * events (#383). Activity rows carry no id of their own, so a mark points at
 * one by item id, list, and index (`activityEventId`). Only fields the
 * activity row already has are copied; nothing is invented.
 */
import type { TaskTimelineEvent, TimelineEventStatus } from "../timeline/types";
import type { ActivityCommandRun, ActivityFileTouch, ActivityItem } from "../types";
import { commandOwner } from "./topologyTypes";

export type ActivityEventList = "command" | "file";

export function activityEventId(itemId: string, list: ActivityEventList, index: number): string {
  return `${itemId}#${list}#${index}`;
}

/**
 * Audit status as the Hub task timeline reads it (crates/hub
 * activity/timeline.rs): denied or quarantined fails, pending pauses.
 */
function auditStatus(status: string | null | undefined): TimelineEventStatus {
  if (status === "denied" || status === "quarantined") return "failed";
  if (status === "pending") return "paused";
  return "completed";
}

export function commandTimelineEvent(item: ActivityItem, cmd: ActivityCommandRun, index: number): TaskTimelineEvent {
  // An audited command and its file touch come from the same audit row (same
  // `observed_at`); the command itself carries no status, so read the row's.
  const audit = cmd.source === "audit" ? item.files.find((f) => f.observed_at === cmd.observed_at) : undefined;
  return {
    id: `activity-${activityEventId(item.id, "command", index)}`,
    task_id: item.kind === "task" ? item.id : "",
    timestamp: cmd.observed_at,
    event_type: "tool",
    actor: commandOwner(item, cmd) ?? cmd.attribution ?? "unattributed",
    target: null,
    summary: `Tool execution: ${cmd.raw || cmd.cmdline.join(" ")}`,
    detail: cmd.source === "audit" ? "Observed in the audit log." : `Captured from ${cmd.source}; not confirmed by the audit log.`,
    status: auditStatus(audit?.status),
    metadata: { source: "hub_get_activity_view", activity_item: item.id, command_source: cmd.source, exe: cmd.exe ?? null },
  };
}

export function fileTimelineEvent(item: ActivityItem, file: ActivityFileTouch, index: number): TaskTimelineEvent {
  return {
    id: `activity-${activityEventId(item.id, "file", index)}`,
    task_id: item.kind === "task" ? item.id : "",
    timestamp: file.observed_at,
    event_type: "file",
    actor: item.agents.length === 1 ? item.agents[0] : "unattributed",
    target: null,
    summary: `File ${file.operation}: ${file.path}`,
    detail: `Operation: ${file.operation} | Path: ${file.path}`,
    status: auditStatus(file.status),
    metadata: { source: "hub_get_activity_view", activity_item: item.id, audit_status: file.status, content_hash: file.content_hash ?? null },
  };
}

/** The drawer event for an `activityEventId`, or null when that row is no longer loaded. */
export function activityTimelineEvent(id: string, items: ActivityItem[] | null): TaskTimelineEvent | null {
  const match = /^(.*)#(command|file)#(\d+)$/.exec(id);
  if (!match || !items) return null;
  const [, itemId, list, rawIndex] = match;
  const item = items.find((i) => i.id === itemId);
  const index = Number(rawIndex);
  if (!item) return null;
  if (list === "command") {
    const cmd = item.commands[index];
    return cmd ? commandTimelineEvent(item, cmd, index) : null;
  }
  const file = item.files[index];
  return file ? fileTimelineEvent(item, file, index) : null;
}
