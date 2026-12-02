/**
 * D1 drawer events for activity rows (#386): a file touch or a command from
 * `hub_get_activity_view`, keyed by an `{ kind: "activity" }` mark target.
 * Only fields the activity row already has are copied; nothing is invented.
 */
import type { TaskTimelineEvent, TimelineEventStatus } from "../timeline/types";
import type { ActivityItem } from "../types";
import { commandOwner } from "./topologyTypes";

export type ActivityEventKind = "file" | "command";

/** Target id of one file touch or command inside an activity item. */
export function activityTargetId(itemId: string, kind: ActivityEventKind, index: number): string {
  return `${kind}:${index}:${itemId}`;
}

const TARGET_ID = /^(file|command):(\d+):([\s\S]*)$/;

/** Same status rule as the Hub task timeline for audit rows. */
function auditStatus(status: string | null | undefined): TimelineEventStatus {
  if (status === "denied" || status === "quarantined") return "failed";
  if (status === "pending") return "paused";
  return "completed";
}

/** The one agent a file touch belongs to: the item's only agent, else none (the row has no attribution). */
export function fileOwner(item: ActivityItem): string | null {
  return item.agents.length === 1 ? item.agents[0] : null;
}

/** The drawer event for an `activityTargetId`, or null when that row is no longer loaded. */
export function activityTargetEvent(id: string, items: ActivityItem[] | null): TaskTimelineEvent | null {
  const match = TARGET_ID.exec(id);
  if (!match || !items) return null;
  const [, kind, rawIndex, itemId] = match;
  const item = items.find((i) => i.id === itemId);
  if (!item) return null;
  const index = Number(rawIndex);
  const base = {
    task_id: item.kind === "task" ? item.id : "",
    detail: item.workspace_path ? `Workspace: ${item.workspace_path}` : null,
  };
  const meta = { source: "hub_get_activity_view", activity_item: item.id, activity_kind: item.kind, agents: item.agents };
  if (kind === "file") {
    const file = item.files[index];
    if (!file) return null;
    return {
      ...base,
      id: `activity-${id}`,
      timestamp: file.observed_at,
      event_type: "file",
      actor: fileOwner(item) ?? "unattributed",
      target: file.path,
      summary: `File ${file.operation}: ${file.path}`,
      status: auditStatus(file.status),
      metadata: { ...meta, operation: file.operation, hub_status: file.status, content_hash: file.content_hash ?? null },
    };
  }
  const cmd = item.commands[index];
  if (!cmd) return null;
  return {
    ...base,
    id: `activity-${id}`,
    timestamp: cmd.observed_at,
    event_type: "tool",
    actor: commandOwner(item, cmd) ?? "unattributed",
    target: null,
    summary: `Tool execution: ${cmd.raw}`,
    status: "completed",
    metadata: { ...meta, exe: cmd.exe ?? null, attribution: cmd.attribution ?? null, capture_source: cmd.source },
  };
}
