import type { AuditEvent } from "../panels/hub/types";

/** One pending `os_tool.proposed` row, shown with its exact argv (#64). */
export interface OsToolProposalView {
  id: string;
  program: string;
  args: string[];
  cwd: string;
  /** Set when the stored command must not be approved. */
  unreadable: string | null;
}

function unread(event: AuditEvent, reason: string): OsToolProposalView {
  return {
    id: event.id,
    program: "",
    args: [],
    cwd: event.path,
    unreadable: reason,
  };
}

function readProposal(event: AuditEvent): OsToolProposalView {
  let parsed: unknown;
  try {
    parsed = JSON.parse(event.process_json);
  } catch {
    return unread(event, "The stored command is not valid JSON.");
  }
  if (!parsed || typeof parsed !== "object") {
    return unread(event, "The stored command is not a JSON object.");
  }
  const value = parsed as Record<string, unknown>;
  if (value.kind !== "os_tool") {
    return unread(event, "The stored command is not an os_tool record.");
  }
  const cmdline = value.cmdline;
  if (
    !Array.isArray(cmdline) ||
    cmdline.length === 0 ||
    cmdline.some((part) => typeof part !== "string" || part.length === 0)
  ) {
    return unread(event, "The stored command line is missing or contains an empty part.");
  }
  const [program, ...args] = cmdline as string[];
  const cwd = typeof value.cwd === "string" && value.cwd.length > 0 ? value.cwd : event.path;
  return { id: event.id, program, args, cwd, unreadable: null };
}

/** Pending tool proposals only. Other audit rows stay in the journal. */
export function pendingOsToolProposals(events: AuditEvent[]): OsToolProposalView[] {
  const proposals: OsToolProposalView[] = [];
  for (const event of events) {
    if (event.operation !== "os_tool.proposed" || event.status !== "pending") continue;
    proposals.push(readProposal(event));
  }
  return proposals;
}
