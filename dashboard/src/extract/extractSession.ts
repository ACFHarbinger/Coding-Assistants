/**
 * Pure helpers for the Extract session: per-video tab configs (Image-Toolkit `_video_session_config`),
 * cut/range arithmetic and the versioned persistence envelope with its migrations.
 */

import type { ExtractMode, ExtractSize, ProbeResult, SceneThreshold } from "../extractApi";

export const SESSION_VERSION = 2;

export interface Tag {
  label: string;
  t_ms: number;
}

/** Everything Image-Toolkit saves per active video (range, cuts, tags, size, fps, smart settings, position). */
export interface VideoConfig {
  probe: ProbeResult | null;
  currentMs: number;
  startMs: number | null;
  endMs: number | null;
  cutStartMs: number | null;
  cutEndMs: number | null;
  cutsMs: [number, number][];
  tags: Tag[];
  size: ExtractSize;
  vertical: boolean;
  gifFps: number;
  mode: ExtractMode;
  interval: number;
  sceneThreshold: SceneThreshold;
}

export interface VideoTab {
  /** The video path doubles as the tab id. */
  id: string;
  config: VideoConfig;
}

export function defaultVideoConfig(base?: Partial<VideoConfig>): VideoConfig {
  return {
    probe: null,
    currentMs: 0,
    startMs: null,
    endMs: null,
    cutStartMs: null,
    cutEndMs: null,
    cutsMs: [],
    tags: [],
    size: "native",
    vertical: false,
    gifFps: 24,
    mode: "v0",
    interval: 1,
    sceneThreshold: 0.2,
    ...base,
  };
}

/** Replace the tab with this id, or append it. */
export function upsertTab(tabs: VideoTab[], id: string, config: VideoConfig): VideoTab[] {
  const found = tabs.some((t) => t.id === id);
  return found ? tabs.map((t) => (t.id === id ? { id, config } : t)) : [...tabs, { id, config }];
}

export interface CloseTabResult {
  tabs: VideoTab[];
  activeId: string;
  /** Set when the close was refused or the active tab changed. */
  message: string;
  refused: boolean;
}

export const LAST_VIDEO_MESSAGE = "Cannot close the last active video.";

/** Close a tab; the last tab is never closed. Closing the active tab activates its left neighbour. */
export function closeTab(tabs: VideoTab[], activeId: string, id: string): CloseTabResult {
  if (tabs.length <= 1) return { tabs, activeId, message: LAST_VIDEO_MESSAGE, refused: true };
  const idx = tabs.findIndex((t) => t.id === id);
  if (idx < 0) return { tabs, activeId, message: "", refused: false };
  const next = tabs.filter((t) => t.id !== id);
  const nextActive = id === activeId ? next[Math.max(0, idx - 1)].id : activeId;
  return { tabs: next, activeId: nextActive, message: "", refused: false };
}

function mergeCuts(cuts: [number, number][]): [number, number][] {
  const sorted = [...cuts].filter(([a, b]) => b > a).sort((x, y) => x[0] - y[0]);
  const out: [number, number][] = [];
  for (const [a, b] of sorted) {
    const last = out[out.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else out.push([a, b]);
  }
  return out;
}

/** Length (ms) of what an export/extract of this range really covers: the range minus cut overlaps. */
export function effectiveRangeMs(
  startMs: number | null,
  endMs: number | null,
  durationMs: number,
  cutsMs: [number, number][]
): number {
  const s = startMs ?? 0;
  const e = endMs ?? durationMs;
  if (e <= s) return 0;
  let total = e - s;
  for (const [a, b] of mergeCuts(cutsMs)) {
    const overlap = Math.min(e, b) - Math.max(s, a);
    if (overlap > 0) total -= overlap;
  }
  return Math.max(0, total);
}

/** Short duration label: 24s, 01:30, 1:02:03. */
export function formatDuration(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const p = (n: number) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${p(m)}:${p(s)}` : `${p(m)}:${p(s)}`;
}

/** Exports longer than this need an explicit confirmation. */
export const LONG_EXPORT_MS = 5 * 60 * 1000;

/** Sort tags by time (Image-Toolkit keeps them sorted). */
export function sortTags(tags: Tag[]): Tag[] {
  return [...tags].sort((a, b) => a.t_ms - b.t_ms);
}

function isPair(v: unknown): v is [number, number] {
  return Array.isArray(v) && v.length === 2 && v.every((n) => typeof n === "number" && Number.isFinite(n)) && v[0] < v[1];
}

/** Coerce arbitrary stored data into a safe VideoConfig (drops anything malformed). */
export function sanitizeVideoConfig(raw: unknown): VideoConfig {
  const base = defaultVideoConfig();
  if (!raw || typeof raw !== "object") return base;
  const r = raw as Partial<VideoConfig>;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  return {
    ...base,
    ...r,
    currentMs: num(r.currentMs) ?? 0,
    startMs: num(r.startMs),
    endMs: num(r.endMs),
    cutStartMs: num(r.cutStartMs),
    cutEndMs: num(r.cutEndMs),
    cutsMs: Array.isArray(r.cutsMs) ? r.cutsMs.filter(isPair) : [],
    tags: Array.isArray(r.tags)
      ? sortTags(r.tags.filter((t): t is Tag => !!t && typeof t.label === "string" && typeof t.t_ms === "number"))
      : [],
  };
}

export function sanitizeTabs(raw: unknown): VideoTab[] {
  if (!Array.isArray(raw)) return [];
  const seen = new Set<string>();
  const out: VideoTab[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const id = (item as { id?: unknown }).id;
    if (typeof id !== "string" || !id || seen.has(id)) continue;
    seen.add(id);
    out.push({ id, config: sanitizeVideoConfig((item as { config?: unknown }).config) });
  }
  return out;
}

export interface SessionEnvelope {
  version: number;
  state: Record<string, unknown>;
}

/**
 * Normalise stored data of any age into the current flat state shape.
 * v2 = `{version, state}`; v1 (sessionStorage era) was the bare state object.
 * Volatile preview fields never survive: a stale signed proxy URL is useless after a restart.
 */
export function migrateSession(raw: unknown): Record<string, unknown> {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
  const obj = raw as Record<string, unknown>;
  let state: Record<string, unknown>;
  if (typeof obj.version === "number" && obj.state && typeof obj.state === "object") {
    if (obj.version > SESSION_VERSION) return {};
    state = { ...(obj.state as Record<string, unknown>) };
  } else {
    state = { ...obj };
  }
  if ("videos" in state) state.videos = sanitizeTabs(state.videos);
  return state;
}

/** Drop fields that are only valid inside one running app session. */
export function stripVolatile(state: Record<string, unknown>): Record<string, unknown> {
  return {
    ...state,
    previewId: null,
    previewState: "idle",
    previewUrl: null,
    previewMessage: "",
    previewProgress: 0,
    previewOffsetMs: 0,
    previewDurationMs: 0,
  };
}
