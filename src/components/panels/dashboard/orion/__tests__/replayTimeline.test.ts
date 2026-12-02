/**
 * Pure replay helpers (#385): steps from the D1 event rows, bucketing for a
 * large window, interpolation, the cut at the cursor, step provenance, and
 * the drag throttle.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  buildReplayTimeline,
  cutToReplay,
  MAX_REPLAY_STEPS,
  replayStepMark,
  replayTimeAt,
  replayWindowLabel,
  REPLAY_TICK_MS,
  throttleLatest,
} from "../replayTimeline";
import { topologyCoverage, MESSAGE_LIST_LIMIT, type TopologyMessage, type TopologyWake } from "../topologyTypes";

const NOW = Date.parse("2026-12-02T12:00:00Z");
const MIN = 60_000;
const HOUR = 60 * MIN;
const iso = (ms: number) => new Date(ms).toISOString();

const msg = (id: string, from: string, to: string, minutesAgo: number, kind = "message"): TopologyMessage => ({
  id, from_agent: from, to_agent: to, kind, status: "done", created_at: iso(NOW - minutesAgo * MIN),
});
const wake = (id: string, target: string, minutesAgo: number): TopologyWake => ({
  id, target_agent: target, status: "delivered", created_at: iso(NOW - minutesAgo * MIN), reason: "review",
});

afterEach(() => {
  vi.useRealTimers();
});

describe("buildReplayTimeline", () => {
  it("walks in-window D1 events in time order, one step per event time, after a window-start step", () => {
    const messages = [msg("m3", "claude", "codex", 60), msg("m1", "claude", "codex", 300), msg("m2", "codex", "kimi", 180, "handoff"), msg("old", "claude", "kimi", 30 * 60)];
    const wakes = [wake("w1", "codex", 120), { ...wake("bad", "codex", 0), created_at: "not a time" }];
    const tl = buildReplayTimeline({ messages, wakes }, "24h", NOW);
    expect(tl.bucketed).toBe(false);
    expect(tl.events).toBe(4);
    expect(tl.steps.map((s) => s.at)).toEqual([NOW - 24 * HOUR - 1, NOW - 300 * MIN, NOW - 180 * MIN, NOW - 120 * MIN, NOW - 60 * MIN]);
    expect(tl.steps.map((s) => s.summary)).toEqual(["Window start", "message from claude to codex", "handoff from codex to kimi", "Wake for codex", "message from claude to codex"]);
    expect(tl.steps.map((s) => s.target)).toEqual([null, { kind: "message", id: "m1" }, { kind: "message", id: "m2" }, { kind: "wake", id: "w1" }, { kind: "message", id: "m3" }]);
    expect(tl.steps[1].agentId).toBe("claude");
  });

  it("groups events that share a timestamp and starts `all` just before the first loaded row", () => {
    const tl = buildReplayTimeline({ messages: [msg("a", "claude", "codex", 30 * 60), msg("b", "codex", "claude", 30 * 60)], wakes: [] }, "all", NOW);
    expect(tl.steps).toHaveLength(2);
    expect(tl.steps[0].at).toBe(NOW - 30 * HOUR - 1);
    expect(tl.steps[1]).toMatchObject({ events: 2, summary: "2 events", agentId: null });
  });

  it("buckets a large window by the window's buckets instead of one step per row", () => {
    const messages = Array.from({ length: MAX_REPLAY_STEPS * 3 }, (_, i) => msg(`m${i}`, "claude", "codex", i * 7 + 1));
    const tl = buildReplayTimeline({ messages, wakes: [] }, "24h", NOW);
    expect(tl.bucketed).toBe(true);
    // 24h → 24 hourly buckets; 180 events over 21 hours land in 22 of them.
    expect(tl.steps.length).toBeLessThanOrEqual(25);
    expect(tl.steps.slice(1).reduce((sum, s) => sum + s.events, 0)).toBe(180);
    expect(tl.steps[tl.steps.length - 1].at).toBe(NOW);
    for (let i = 1; i < tl.steps.length; i++) {
      expect(tl.steps[i].at).toBeGreaterThan(tl.steps[i - 1].at);
      expect(tl.steps[i].at - tl.steps[i].from).toBeLessThanOrEqual(HOUR);
    }
  });

  it("an empty window has only the start step", () => {
    expect(buildReplayTimeline({ messages: [], wakes: [] }, "1h", NOW).steps).toHaveLength(1);
  });
});

describe("replay frames", () => {
  const tl = buildReplayTimeline({ messages: [msg("a", "claude", "codex", 120), msg("b", "claude", "codex", 60)], wakes: [] }, "24h", NOW);

  it("interpolates the cursor linearly between steps and clamps to the ends", () => {
    expect(replayTimeAt(tl, 1)).toBe(NOW - 120 * MIN);
    expect(replayTimeAt(tl, 1.5)).toBe(NOW - 90 * MIN);
    expect(replayTimeAt(tl, 2)).toBe(NOW - 60 * MIN);
    expect(replayTimeAt(tl, 9)).toBe(NOW - 60 * MIN);
    expect(replayTimeAt(tl, -1)).toBe(tl.steps[0].at);
  });

  it("cuts messages and wakes at the cursor, keeps order and every other field, drops undated rows", () => {
    const rows = { agents: [{ id: "claude", display_name: "Claude" }], messages: [msg("b", "claude", "codex", 60), msg("a", "claude", "codex", 120), { ...msg("x", "claude", "codex", 0), created_at: undefined }], wakes: [wake("w", "codex", 90)] };
    const cut = cutToReplay(rows, NOW - 90 * MIN);
    expect(cut.messages.map((m) => m.id)).toEqual(["a"]);
    expect(cut.wakes.map((w) => w.id)).toEqual(["w"]);
    expect(cut.agents).toBe(rows.agents);
    expect(cutToReplay(rows, NOW).messages.map((m) => m.id)).toEqual(["b", "a"]);
  });

  it("labels marks with the cursor only while replaying", () => {
    expect(replayWindowLabel({ windowPreset: "24h", replay: null })).toBe("last 24h");
    expect(replayWindowLabel({ windowPreset: "24h", replay: { at: NOW, label: "noon" } })).toBe("last 24h · as of noon");
  });

  it("a step before a partial list's coverage start is a floor; inside coverage it is measured", () => {
    const capped = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i) => msg(`c${i}`, "claude", "codex", i * 5 + 1));
    const coverage = topologyCoverage(capped, [], "24h", NOW);
    const big = buildReplayTimeline({ messages: capped, wakes: [] }, "24h", NOW);
    expect(big.bucketed).toBe(true);
    const first = replayStepMark(big, 1, coverage, "24h")!;
    expect(first).toMatchObject({ provenance: "estimated", kind: "bucket" });
    expect(first.display).toMatch(/^≥ \d+ events$/);
    expect(replayStepMark(big, big.steps.length - 1, coverage, "24h")!.provenance).toBe("measured");
    expect(replayStepMark(big, 0, coverage, "24h")).toBeNull();
  });
});

describe("throttleLatest", () => {
  it("delivers at most one value per tick and always the latest one", () => {
    vi.useFakeTimers({ now: NOW });
    const seen: number[] = [];
    const t = throttleLatest((v: number) => seen.push(v), REPLAY_TICK_MS);
    for (let i = 1; i <= 40; i++) {
      t.call(i);
      vi.advanceTimersByTime(25);
    }
    vi.advanceTimersByTime(REPLAY_TICK_MS);
    // 1000 ms of drag at 40 events/s → about 8 commits, ending on the last value.
    expect(seen.length).toBeLessThanOrEqual(9);
    expect(seen[0]).toBe(1);
    expect(seen[seen.length - 1]).toBe(40);
    t.call(41); // may commit at once
    t.call(42); // inside the same tick: held for the trailing call
    t.cancel();
    vi.advanceTimersByTime(REPLAY_TICK_MS);
    expect(seen).not.toContain(42);
    expect(vi.getTimerCount()).toBe(0);
  });
});
