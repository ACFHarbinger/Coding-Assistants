/**
 * Replay state for the topology switcher (#385). Work runs on the UI thread
 * only while the user plays or drags: playback is a chain of single
 * `REPLAY_TICK_MS` timeouts (about 8 chart updates a second) that ends at the
 * last step, on Pause, on unmount, on a window, filter, data, or
 * non-replaying-view change, when the document is hidden, and when the
 * dashboard is hidden (WorkPanel and App hide it with `display: none`, which
 * an IntersectionObserver reports). Reduced motion turns Play off and snaps
 * every seek to a step, so the scrubber still changes the moment, without
 * interpolation.
 */
import { useCallback, useEffect, useMemo, useState, type RefObject } from "react";
import { usePrefersReducedMotion } from "../../../common/telemetry/orion/interaction";
import type { HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import {
  buildReplayTimeline,
  cutToReplay,
  EMPTY_REPLAY_TIMELINE,
  replayCursorLabel,
  replayTimeAt,
  REPLAY_TICK_MS,
  REPLAY_TICKS_PER_STEP,
  type ReplayTimeline,
} from "./replayTimeline";
import type { TopologyData, TopologyViewContext } from "./topologyTypes";

export interface TopologyReplayControls {
  timeline: ReplayTimeline;
  /** Fractional step index; null while live (no replay). */
  position: number | null;
  playing: boolean;
  reducedMotion: boolean;
  /** Cursor time while replaying, else null. */
  cursor: number | null;
  play: () => void;
  pause: () => void;
  step: (delta: 1 | -1) => void;
  seek: (position: number) => void;
  live: () => void;
  /** The view context as of the cursor (returned unchanged while live). */
  lens: (ctx: TopologyViewContext) => TopologyViewContext;
}

interface ReplayState {
  key: string;
  position: number | null;
  playing: boolean;
}

export interface TopologyReplayOptions {
  /** The active view is registered with `replay`. */
  enabled: boolean;
  /** The active view's (agent-filtered) rows; memoized by the caller. */
  data: Pick<TopologyData, "messages" | "wakes">;
  windowPreset: HubWindowPreset;
  now: number;
  /** Any change (window, filter, data, replaying view on/off) resets to live. */
  resetKey: string;
  /** The dashboard root, watched for being hidden while playing. */
  rootRef: RefObject<HTMLElement | null>;
}

const isDocumentHidden = () => typeof document !== "undefined" && document.visibilityState === "hidden";

export function useTopologyReplay({ enabled, data, windowPreset, now, resetKey, rootRef }: TopologyReplayOptions): TopologyReplayControls {
  const reducedMotion = usePrefersReducedMotion();
  const timeline = useMemo(
    () => (enabled ? buildReplayTimeline(data, windowPreset, now) : EMPTY_REPLAY_TIMELINE),
    [enabled, data, windowPreset, now],
  );
  const last = timeline.steps.length - 1;

  const [stored, setStored] = useState<ReplayState>({ key: resetKey, position: null, playing: false });
  // A changed key resets to live during render (no effect, no stale frame), and the reset is
  // stored, so returning to an earlier key (e.g. switching views back) never resumes old state.
  if (stored.key !== resetKey) setStored({ key: resetKey, position: null, playing: false });
  // Reduced motion switched on mid-play stops playback for good (it never resumes by itself).
  else if (reducedMotion && stored.playing) setStored({ ...stored, playing: false });
  const state = stored.key === resetKey ? stored : { key: resetKey, position: null, playing: false };
  const update = useCallback(
    (fn: (s: ReplayState) => ReplayState) =>
      setStored((s) => fn(s.key === resetKey ? s : { key: resetKey, position: null, playing: false })),
    [resetKey],
  );
  const position = enabled && state.position !== null ? Math.min(state.position, last) : null;
  const playing = enabled && state.playing && !reducedMotion && last > 0;

  const pause = useCallback(() => update((s) => ({ ...s, playing: false })), [update]);

  // One pending timeout at a time, only while playing.
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(() => {
      if (isDocumentHidden()) {
        pause();
        return;
      }
      update((s) => {
        const next = Math.min(last, (s.position ?? 0) + 1 / REPLAY_TICKS_PER_STEP);
        return { ...s, position: next, playing: next < last };
      });
    }, REPLAY_TICK_MS);
    return () => clearTimeout(id);
  }, [playing, position, last, update, pause]);

  // Pause when the document or the dashboard view is hidden. Listeners exist only while playing.
  useEffect(() => {
    if (!playing) return;
    const onVisibility = () => {
      if (isDocumentHidden()) pause();
    };
    document.addEventListener("visibilitychange", onVisibility);
    const root = rootRef.current;
    const observer =
      root && typeof IntersectionObserver === "function"
        ? new IntersectionObserver((entries) => {
            if (entries.some((entry) => !entry.isIntersecting)) pause();
          })
        : null;
    if (root) observer?.observe(root);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      observer?.disconnect();
    };
  }, [playing, pause, rootRef]);

  const play = useCallback(() => {
    if (!enabled || reducedMotion || last < 1 || isDocumentHidden()) return;
    update((s) => ({ ...s, playing: true, position: s.position === null || s.position >= last ? 0 : s.position }));
  }, [enabled, reducedMotion, last, update]);

  const step = useCallback(
    (delta: 1 | -1) =>
      update((s) => {
        const p = Math.min(s.position ?? last, last);
        const next = delta > 0 ? Math.floor(p) + 1 : Math.ceil(p) - 1;
        return { ...s, playing: false, position: Math.min(last, Math.max(0, next)) };
      }),
    [last, update],
  );

  const seek = useCallback(
    (p: number) =>
      update((s) => ({ ...s, playing: false, position: Math.min(last, Math.max(0, reducedMotion ? Math.round(p) : p)) })),
    [last, reducedMotion, update],
  );

  const live = useCallback(() => update((s) => ({ ...s, playing: false, position: null })), [update]);

  // Reduced motion skips interpolation: the cursor sits on a step.
  const cursor = position === null ? null : replayTimeAt(timeline, reducedMotion ? Math.floor(position) : position);
  const lens = useCallback(
    (ctx: TopologyViewContext): TopologyViewContext =>
      cursor === null
        ? ctx
        : {
            ...ctx,
            data: cutToReplay(ctx.data, cursor),
            allData: cutToReplay(ctx.allData, cursor),
            replay: { at: cursor, label: replayCursorLabel(cursor) },
          },
    [cursor],
  );

  return { timeline, position, playing, reducedMotion, cursor, play, pause, step, seek, live, lens };
}
