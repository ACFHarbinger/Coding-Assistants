/**
 * Shared time-window helpers for live Orion charts (#381 / #382).
 *
 * Presets match the Activity view: `1h`, `24h`, `7d`, `30d`, `all`. The
 * default is `24h`. These helpers are pure: callers capture `now` once when
 * the window or the data changes and pass it in. Nothing here starts a timer.
 */

export type HubWindowPreset = "1h" | "24h" | "7d" | "30d" | "all";

export const DEFAULT_HUB_WINDOW: HubWindowPreset = "24h";

export const HUB_WINDOW_PRESETS: ReadonlyArray<{ id: HubWindowPreset; label: string }> = [
  { id: "1h", label: "1h" },
  { id: "24h", label: "24h" },
  { id: "7d", label: "7d" },
  { id: "30d", label: "30d" },
  { id: "all", label: "all" },
];

const HOUR = 3600 * 1000;
const DAY = 24 * HOUR;

const PRESET_SPAN_MS: Record<Exclude<HubWindowPreset, "all">, number> = {
  "1h": HOUR,
  "24h": DAY,
  "7d": 7 * DAY,
  "30d": 30 * DAY,
};

/** Bucket count per preset: 1h → 5 min, 24h → 1 h, 7d → 12 h, 30d → 1 d, all → 24 slices. */
const PRESET_BUCKETS: Record<HubWindowPreset, number> = {
  "1h": 12,
  "24h": 24,
  "7d": 14,
  "30d": 30,
  all: 24,
};

/** Milliseconds since epoch for an ISO timestamp, or null when it does not parse. */
export function parseHubTime(value: string | null | undefined): number | null {
  if (!value) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : null;
}

/** Start of the window in epoch ms; `null` for `all` (no lower bound). */
export function windowSinceMs(preset: HubWindowPreset, now: number): number | null {
  return preset === "all" ? null : now - PRESET_SPAN_MS[preset];
}

/** ISO start of the window, shaped for `ActivityFilter.since`. */
export function windowSince(preset: HubWindowPreset, now: number): string | null {
  const since = windowSinceMs(preset, now);
  return since === null ? null : new Date(since).toISOString();
}

/** True when the timestamp parses and falls inside `[since, now]`. */
export function inHubWindow(value: string | null | undefined, preset: HubWindowPreset, now: number): boolean {
  const ms = parseHubTime(value);
  if (ms === null) return false;
  const since = windowSinceMs(preset, now);
  return (since === null || ms >= since) && ms <= now;
}

export interface HubWindowBuckets {
  /** Inclusive start of the first bucket, epoch ms. */
  start: number;
  /** Width of one bucket, ms. */
  size: number;
  /** Short column labels, one per bucket. */
  labels: string[];
  /** Long labels for hover readouts, one per bucket. */
  ranges: string[];
}

function shortLabel(ms: number, size: number): string {
  const d = new Date(ms);
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  if (size < DAY) return `${hh}:${mm}`;
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

/**
 * Split the window into equal time buckets. For `all`, the span runs from
 * the earliest timestamp given to `now` (24h when there is none).
 */
export function hubWindowBuckets(
  preset: HubWindowPreset,
  now: number,
  earliest: number | null = null,
): HubWindowBuckets {
  const count = PRESET_BUCKETS[preset];
  const since = windowSinceMs(preset, now);
  const start = since ?? Math.min(earliest ?? now - DAY, now - HOUR);
  const size = Math.max(1, Math.ceil((now - start) / count));
  const labels: string[] = [];
  const ranges: string[] = [];
  for (let i = 0; i < count; i++) {
    const from = start + i * size;
    labels.push(shortLabel(from, size));
    ranges.push(`${new Date(from).toLocaleString()} – ${new Date(from + size).toLocaleString()}`);
  }
  return { start, size, labels, ranges };
}

/** Bucket index for a timestamp, or -1 when outside the buckets. */
export function hubBucketIndex(buckets: HubWindowBuckets, value: string | null | undefined): number {
  const ms = parseHubTime(value);
  if (ms === null || ms < buckets.start) return -1;
  const idx = Math.floor((ms - buckets.start) / buckets.size);
  return idx < buckets.labels.length ? idx : ms === buckets.start + buckets.size * buckets.labels.length ? buckets.labels.length - 1 : -1;
}

/** Human label for the hover readout of a lifetime (un-windowed) figure. */
export const LIFETIME_BUCKET = "lifetime (not windowed)";

export function hubWindowLabel(preset: HubWindowPreset): string {
  return preset === "all" ? "all time" : `last ${preset}`;
}
