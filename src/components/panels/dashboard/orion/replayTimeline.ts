/**
 * Timeline replay for the Work dashboard topology switcher (#385).
 *
 * The replay walks the in-window message and wake rows the D1 drawer already
 * opens (`messageToTimelineEvent` / `wakeToTimelineEvent`), so it adds no
 * query and no poll. `buildReplayTimeline` runs once per window, agent-filter,
 * or data change and precomputes the steps; a frame is then only a cut of the
 * loaded rows at the cursor. A position is a fractional step index: between
 * two steps the cursor time is interpolated linearly. The roster is never cut,
 * so chart layouts stay where they are and nothing is laid out per frame.
 */
import { hubWindowBuckets, hubWindowLabel, inHubWindow, parseHubTime, windowSinceMs, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { OrionMark, OrionMarkTarget } from "../../../common/telemetry/orion/interaction";
import { messageToTimelineEvent, wakeToTimelineEvent } from "./timelineEvents";
import { anyPartial, countFields, coveredFrom, type TopologyCoverage, type TopologyData, type TopologyViewContext } from "./topologyTypes";

/** One chart update per tick while playing or dragging: about 8 per second. */
export const REPLAY_TICK_MS = 125;
/** Interpolated frames per step while playing (half a second a step). */
export const REPLAY_TICKS_PER_STEP = 4;
/** Above this many distinct event times, steps become the window's buckets. */
export const MAX_REPLAY_STEPS = 60;

export interface ReplayStep {
  /** Cursor (epoch ms): the graph as of this step holds rows at or before it. */
  at: number;
  /** Start of the span this step adds (the event time, or the bucket start). */
  from: number;
  /** Loaded events the step adds (0 for the window-start step). */
  events: number;
  /** D1 summary of a single event, else "n events". */
  summary: string;
  /** Newest event in the step: a left click on the readout opens it in the D1 drawer. */
  target: OrionMarkTarget | null;
  /** The step's agent when all its events name the same one (right click filters to it). */
  agentId: string | null;
}

export interface ReplayTimeline {
  /** Step 0 is just before the window's first row (nothing yet); the last step holds the newest event. */
  steps: ReplayStep[];
  /** True when events were grouped into `hubWindowBuckets` instead of one step per event time. */
  bucketed: boolean;
  /** Loaded in-window events walked. */
  events: number;
}

interface ReplayEvent {
  at: number;
  summary: string;
  target: OrionMarkTarget | null;
  agentId: string;
}

export const EMPTY_REPLAY_TIMELINE: ReplayTimeline = {
  steps: [{ at: 0, from: 0, events: 0, summary: "Window start", target: null, agentId: null }],
  bucketed: false,
  events: 0,
};

function groupStep(group: ReplayEvent[], at: number, from: number): ReplayStep {
  const newest = group[group.length - 1];
  const agents = new Set(group.map((e) => e.agentId));
  return {
    at,
    from,
    events: group.length,
    summary: group.length === 1 ? newest.summary : `${group.length} events`,
    target: newest.target,
    agentId: agents.size === 1 ? newest.agentId : null,
  };
}

/**
 * Steps for the selected window: one per distinct event time, or, above
 * `MAX_REPLAY_STEPS`, one per non-empty `hubWindowBuckets` bucket (the same
 * buckets the Dot Field and the Activity presets use), so a large window never
 * gets one step per row.
 */
export function buildReplayTimeline(
  data: Pick<TopologyData, "messages" | "wakes">,
  windowPreset: HubWindowPreset,
  now: number,
): ReplayTimeline {
  const events: ReplayEvent[] = [];
  data.messages.forEach((m) => {
    if (!inHubWindow(m.created_at, windowPreset, now)) return;
    const event = messageToTimelineEvent(m);
    events.push({ at: parseHubTime(m.created_at)!, summary: event.summary, target: m.id ? { kind: "message", id: m.id } : null, agentId: m.from_agent });
  });
  data.wakes.forEach((w) => {
    if (!inHubWindow(w.created_at, windowPreset, now)) return;
    const event = wakeToTimelineEvent(w);
    events.push({ at: parseHubTime(w.created_at)!, summary: event.summary, target: w.id ? { kind: "wake", id: w.id } : null, agentId: w.target_agent });
  });
  events.sort((a, b) => a.at - b.at);

  const first = events.length ? events[0].at : now;
  const start = (windowSinceMs(windowPreset, now) ?? first) - 1;
  const steps: ReplayStep[] = [{ at: start, from: start, events: 0, summary: "Window start", target: null, agentId: null }];
  const groups = new Map<number, ReplayEvent[]>();
  const distinct = new Set(events.map((e) => e.at)).size;
  const bucketed = distinct > MAX_REPLAY_STEPS;
  const buckets = bucketed ? hubWindowBuckets(windowPreset, now, first) : null;
  const lastBucket = buckets ? buckets.labels.length - 1 : 0;
  events.forEach((e) => {
    const key = buckets ? Math.min(lastBucket, Math.max(0, Math.floor((e.at - buckets.start) / buckets.size))) : e.at;
    groups.set(key, [...(groups.get(key) ?? []), e]);
  });
  groups.forEach((group, key) => {
    if (!buckets) {
      steps.push(groupStep(group, key, key));
      return;
    }
    const from = buckets.start + key * buckets.size;
    steps.push(groupStep(group, key === lastBucket ? now : Math.min(now, from + buckets.size - 1), from));
  });
  return { steps, bucketed, events: events.length };
}

/** Cursor time of a position: a step's time, or the linear interpolation between two steps. */
export function replayTimeAt(timeline: ReplayTimeline, position: number): number {
  const { steps } = timeline;
  const last = steps.length - 1;
  const p = Math.min(last, Math.max(0, position));
  const i = Math.floor(p);
  const frac = p - i;
  return i >= last || frac === 0 ? steps[i].at : steps[i].at + frac * (steps[i + 1].at - steps[i].at);
}

const ROW_TIME = new WeakMap<object, number>();

/** Parsed once per loaded row, so a frame's cut never re-parses timestamps. */
function rowTime(row: { created_at?: string }): number {
  let at = ROW_TIME.get(row);
  if (at === undefined) {
    at = parseHubTime(row.created_at) ?? Infinity;
    ROW_TIME.set(row, at);
  }
  return at;
}

/** Messages and wakes at or before the cursor. Undated rows are never in a window, so they drop out. */
export function cutToReplay<T extends Pick<TopologyData, "messages" | "wakes">>(data: T, at: number): T {
  return { ...data, messages: data.messages.filter((m) => rowTime(m) <= at), wakes: data.wakes.filter((w) => rowTime(w) <= at) };
}

export function replayCursorLabel(at: number): string {
  return new Date(at).toLocaleString();
}

/** The moment a view shows: the replay cursor, else the live `now`. */
export function replayAsOf(ctx: Pick<TopologyViewContext, "replay" | "now">): number {
  return ctx.replay?.at ?? ctx.now;
}

/** The window label for mark buckets: "last 24h", or "last 24h · as of …" while replaying. */
export function replayWindowLabel(ctx: Pick<TopologyViewContext, "replay" | "windowPreset">): string {
  const base = hubWindowLabel(ctx.windowPreset);
  return ctx.replay ? `${base} · as of ${ctx.replay.label}` : base;
}

/**
 * Readout mark for step `index` (null for the window start). Only rows older
 * than a partial list's coverage start can be missing, so a step starting
 * before it is a floor; in a partial `all` the bucket span itself is cut short.
 */
export function replayStepMark(timeline: ReplayTimeline, index: number, coverage: TopologyCoverage, windowPreset: HubWindowPreset): OrionMark | null {
  const step = timeline.steps[index];
  if (!step || index === 0) return null;
  const floor = !coveredFrom(coverage, step.from) || (timeline.bucketed && windowPreset === "all" && anyPartial(coverage));
  return {
    kind: timeline.bucketed ? "bucket" : step.target?.kind === "wake" ? "wake" : "message",
    id: `replay-step:${index}`,
    label: timeline.bucketed ? "Events in bucket" : "Events at step",
    ...countFields(step.events, "events", floor),
    bucket: timeline.bucketed ? `${replayCursorLabel(step.from)} – ${replayCursorLabel(step.at)}` : replayCursorLabel(step.at),
    agentId: step.agentId,
    target: step.target,
  };
}

/**
 * Call `fn` at most once per `ms`, always delivering the latest value (a
 * trailing call). Holds at most one timeout, and only while values arrive.
 */
export function throttleLatest<T>(fn: (value: T) => void, ms: number) {
  let lastAt = -Infinity;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let pending: { value: T } | null = null;
  const fire = () => {
    timer = null;
    if (!pending) return;
    const { value } = pending;
    pending = null;
    lastAt = Date.now();
    fn(value);
  };
  return {
    call(value: T) {
      const wait = lastAt + ms - Date.now();
      if (wait <= 0 && !timer) {
        lastAt = Date.now();
        fn(value);
        return;
      }
      pending = { value };
      if (!timer) timer = setTimeout(fire, Math.max(0, wait));
    },
    cancel() {
      if (timer) clearTimeout(timer);
      timer = null;
      pending = null;
    },
  };
}
