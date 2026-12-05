/**
 * Mirrored bar series (#384), shared by the Work dashboard switcher and
 * Operations Usage. Per agent, for the selected window:
 *
 * - Tokens out vs cached tokens returned, when the provider reported those
 *   fields for the window. The only per-agent source is a quota row's
 *   `local_usage` (`completion_tokens` / `cached_tokens`, read from the
 *   harness's own session records), which Operations Usage already loads.
 *   It is windowed by its `since`: the counts cover sessions from `since` to
 *   the quota refresh (`fetched_at`), so they belong to the window only when
 *   `since` is inside it (any `since` in `all`). They stop at the refresh, so
 *   they are floors for the window (`≥ n`, estimated).
 *   `agent_metrics` is not used here: its tokens are lifetime word-count
 *   estimates and its cache count stays zero until an adapter reports one,
 *   so it is neither provider-reported nor windowed.
 * - Otherwise messages sent vs received in the window, from the capped
 *   message list, with the #382 coverage rule (`countFields`: a floor when the
 *   list is partial for the window).
 *
 * A side with no value (list not loaded, field missing) is an `unknown` mark:
 * the chart draws no bar and shows an em dash. No dollar figures.
 */
import { hubWindowLabel, inHubWindow, parseHubTime, windowSinceMs, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMark, OrionMarkKind, OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import type { MirrorGroup, MirrorRow } from "../../../common/telemetry/orion/OrionMirroredBars";
import type { ProviderQuota, ProviderQuotaLocalUsage } from "../../hub/types";
import { countFields, type TopologyAgent, type TopologyMessage } from "./topologyTypes";

export interface MirrorSeriesInput {
  /** Rows to draw (already narrowed by the agent filter). */
  agents: TopologyAgent[];
  /** In-scope message rows; null when the list is not loaded (message sides are then unknown). */
  messages: TopologyMessage[] | null;
  /** The message list is partial for the window (judged on the unfiltered list). */
  messagesPartial: boolean;
  /** Provider quota rows; only Operations Usage has them. */
  quotas?: ProviderQuota[];
  windowPreset: HubWindowPreset;
  now: number;
}

export interface WindowTokens {
  usage: ProviderQuotaLocalUsage;
  sinceMs: number | null;
  fetchedMs: number | null;
}

/** The agent's provider-reported token counts when they lie inside the window, else null. */
export function windowTokenUsage(quotas: ProviderQuota[] | undefined, agentId: string, windowPreset: HubWindowPreset, now: number): WindowTokens | null {
  const quota = quotas?.find((q) => q.agent_id === agentId && q.local_usage);
  const usage = quota?.local_usage;
  if (!quota || !usage) return null;
  const sinceMs = typeof usage.since === "number" && usage.since > 0 ? usage.since * 1000 : null;
  const fetchedMs = Number.isFinite(quota.fetched_at) && quota.fetched_at > 0 ? quota.fetched_at * 1000 : null;
  const start = windowSinceMs(windowPreset, now);
  // Counts that began before the window cannot be split by time: not usable for it.
  if (start !== null && (sinceMs === null || sinceMs < start)) return null;
  return { usage, sinceMs, fetchedMs };
}

const asCount = (value: unknown): number | null => (typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null);

function sideMark(
  kind: OrionMarkKind,
  id: string,
  label: string,
  count: number | null,
  unit: string,
  floor: boolean,
  bucket: string,
  agentId: string,
  target: OrionMarkTarget,
): OrionMark {
  const fields = count === null ? { value: null, unit, provenance: "unknown" as const } : countFields(count, unit, floor);
  return { kind, id, label, ...fields, bucket, agentId, target };
}

function tokenBucket(windowPreset: HubWindowPreset, tokens: WindowTokens): string {
  const since = tokens.sinceMs === null ? "" : ` · sessions since ${new Date(tokens.sinceMs).toLocaleString()}`;
  const until = tokens.fetchedMs === null ? "" : ` · to the ${new Date(tokens.fetchedMs).toLocaleString()} quota refresh`;
  return `${hubWindowLabel(windowPreset)}${since}${until}`;
}

function tokenRow(agent: TopologyAgent, tokens: WindowTokens, windowPreset: HubWindowPreset): MirrorRow {
  const bucket = tokenBucket(windowPreset, tokens);
  const target: OrionMarkTarget = { kind: "agent", id: agent.id };
  return {
    id: agent.id,
    label: agent.display_name,
    left: sideMark("provider", `${agent.id}:tokens-out`, `${agent.display_name} tokens out`, asCount(tokens.usage.completion_tokens), "tokens", true, bucket, agent.id, target),
    right: sideMark("provider", `${agent.id}:tokens-cached`, `${agent.display_name} cached tokens returned`, asCount(tokens.usage.cached_tokens), "tokens", true, bucket, agent.id, target),
  };
}

/** Left click on a count opens its newest in-window message; with none loaded, the agent's latest event. */
function newestTarget(rows: TopologyMessage[], agentId: string): OrionMarkTarget {
  let best: { at: number; id: string } | null = null;
  for (const m of rows) {
    const at = parseHubTime(m.created_at);
    if (!m.id || at === null) continue;
    if (!best || at > best.at) best = { at, id: m.id };
  }
  return best ? { kind: "message", id: best.id } : { kind: "agent", id: agentId };
}

function messageRow(agent: TopologyAgent, inWindow: TopologyMessage[] | null, partial: boolean, bucket: string): MirrorRow {
  // Every message row counts, goal sends included: a goal is a message the agent sent.
  const sent = inWindow?.filter((m) => m.from_agent === agent.id) ?? null;
  const received = inWindow?.filter((m) => m.to_agent === agent.id) ?? null;
  return {
    id: agent.id,
    label: agent.display_name,
    left: sideMark("message", `${agent.id}:sent`, `${agent.display_name} messages sent`, sent?.length ?? null, "messages", partial, bucket, agent.id, newestTarget(sent ?? [], agent.id)),
    right: sideMark("message", `${agent.id}:received`, `${agent.display_name} messages received`, received?.length ?? null, "messages", partial, bucket, agent.id, newestTarget(received ?? [], agent.id)),
  };
}

export const TOKEN_GROUP_ID = "tokens";
export const MESSAGE_GROUP_ID = "messages";

/** Token rows for agents with provider token counts in the window; message rows for the rest. */
export function buildMirrorGroups(input: MirrorSeriesInput): MirrorGroup[] {
  const { agents, messages, messagesPartial, quotas, windowPreset, now } = input;
  const windowLabel = hubWindowLabel(windowPreset);
  const inWindow = messages?.filter((m) => inHubWindow(m.created_at, windowPreset, now)) ?? null;
  const tokenRows: MirrorRow[] = [];
  const messageRows: MirrorRow[] = [];
  for (const agent of agents) {
    const tokens = windowTokenUsage(quotas, agent.id, windowPreset, now);
    if (tokens) tokenRows.push(tokenRow(agent, tokens, windowPreset));
    else messageRows.push(messageRow(agent, inWindow, messagesPartial, windowLabel));
  }
  const messageNote = [
    messages === null ? "Message list not loaded: both sides unknown." : null,
    messagesPartial ? "Only the newest messages are loaded; counts are floors." : null,
  ].filter(Boolean).join(" ");
  return [
    {
      id: TOKEN_GROUP_ID,
      title: `Tokens out vs cached returned · ${windowLabel}`,
      note: "Provider-reported counts from the harness's local sessions, up to the last quota refresh: floors for the window.",
      leftLabel: "Tokens out",
      rightLabel: "Cached returned",
      unit: "tokens",
      rows: tokenRows,
    },
    {
      id: MESSAGE_GROUP_ID,
      title: `Messages sent vs received · ${windowLabel}`,
      note: messageNote || undefined,
      leftLabel: "Sent",
      rightLabel: "Received",
      unit: "messages",
      rows: messageRows,
    },
  ];
}
