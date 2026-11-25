/**
 * Recent extractions (Image-Toolkit "Recent Extractions"): every run type is recorded
 * (extract run, snapshot, GIF, MP4), labelled with date + range + mode, de-duplicated,
 * persisted to localStorage (guarded). Also the persisted On Hold list of the queue.
 */

import { loadRecentConfigs, stemFromPath, type ExtractJobParams, type RecentExtractConfig } from "../extractApi";

export type RecentRunKind = "extract" | "snapshot" | "gif" | "mp4";

export interface RecentEntry extends RecentExtractConfig {
  run_kind?: RecentRunKind;
  /** Snapshot position when run_kind is "snapshot". */
  t_ms?: number;
}

const KEY = "rp.desk.extract.recents.v2";
const HOLD_KEY = "rp.desk.extract.onhold";
export const MAX_RECENTS = 20;
let memory: RecentEntry[] | null = null;
let memoryHold: HoldEntry[] = [];

function fmtClock(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const pad = (n: number) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${pad(m)}:${pad(s % 60)}` : `${pad(m)}:${pad(s % 60)}`;
}

export function rangeText(params: Pick<ExtractJobParams, "range">): string {
  return params.range ? `${fmtClock(params.range.start_ms)} - ${fmtClock(params.range.end_ms)}` : "full";
}

const MODE_LABEL: Record<string, string> = {
  v0: "v0", interval: "Interval", mpdecimate: "mpdecimate", scene: "Scene",
};

/** `[2026-11-25 14:03] ep01 (00:10 - 01:00) [Interval · 720p]`. */
export function buildRecentLabel(
  params: ExtractJobParams,
  runKind: RecentRunKind = "extract",
  savedAt: Date = new Date(),
  tMs?: number
): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  const date = `${savedAt.getFullYear()}-${pad(savedAt.getMonth() + 1)}-${pad(savedAt.getDate())} ${pad(savedAt.getHours())}:${pad(savedAt.getMinutes())}`;
  const stem = stemFromPath(params.source);
  const what =
    runKind === "snapshot"
      ? `Snapshot @ ${fmtClock(tMs ?? 0)}`
      : runKind === "gif" || runKind === "mp4"
        ? `${runKind.toUpperCase()} ${rangeText(params)}`
        : rangeText(params);
  const mode = runKind === "extract" ? `${MODE_LABEL[params.mode] ?? params.mode} · ${params.size}` : `${runKind === "snapshot" ? "Snapshot" : runKind.toUpperCase()} · ${params.size}`;
  return `[${date}] ${stem} (${what}) [${mode}${params.vertical ? " · vertical" : ""}]`;
}

export function loadRecents(): RecentEntry[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed)) {
        memory = parsed as RecentEntry[];
        return memory;
      }
    }
  } catch {
    /* use the in-memory copy */
  }
  // First run: adopt the legacy v1 list.
  if (!memory) memory = loadRecentConfigs().slice();
  return memory;
}

function persist(list: RecentEntry[]): RecentEntry[] {
  memory = list;
  try {
    window.localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    /* ignore */
  }
  return list;
}

const sameRun = (a: RecentEntry, b: RecentEntry): boolean =>
  (a.run_kind ?? "extract") === (b.run_kind ?? "extract") &&
  a.params.source === b.params.source &&
  a.params.mode === b.params.mode &&
  a.params.size === b.params.size &&
  a.params.vertical === b.params.vertical &&
  a.params.interval === b.params.interval &&
  a.params.scene_threshold === b.params.scene_threshold &&
  JSON.stringify(a.params.range) === JSON.stringify(b.params.range) &&
  (b.run_kind !== "snapshot" || a.t_ms === b.t_ms);

/** Record a run; an identical earlier entry is replaced (moves to the top), never duplicated. */
export function recordRecent(args: {
  params: ExtractJobParams;
  runKind?: RecentRunKind;
  sourceKind?: "video" | "folder";
  gifFps?: number;
  tMs?: number;
  now?: Date;
}): RecentEntry[] {
  const now = args.now ?? new Date();
  const runKind = args.runKind ?? "extract";
  const entry: RecentEntry = {
    id: `cfg-${now.getTime().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    saved_at: now.toISOString(),
    label: buildRecentLabel(args.params, runKind, now, args.tMs),
    source_kind: args.sourceKind ?? "video",
    gif_fps: args.gifFps ?? 12,
    params: args.params,
    run_kind: runKind,
    t_ms: args.tMs,
  };
  const rest = loadRecents().filter((item) => !sameRun(item, entry));
  return persist([entry, ...rest].slice(0, MAX_RECENTS));
}

export function deleteRecent(id: string): RecentEntry[] {
  return persist(loadRecents().filter((item) => item.id !== id));
}

export function clearRecents(): void {
  memory = [];
  try { window.localStorage.removeItem(KEY); } catch { /* ignore */ }
}

/** The N most recent entries whose source is not in `missing` (Add Recent to Queue with N). */
export function pickRecentN(list: RecentEntry[], n: number, missing: ReadonlySet<string> = new Set()): { picked: RecentEntry[]; skipped: number } {
  const head = list.slice(0, Math.max(0, n));
  const picked = head.filter((e) => !missing.has(e.params.source));
  return { picked, skipped: head.length - picked.length };
}

/* ---- On Hold (queue items waiting to be started) ---- */

export interface HoldEntry {
  id: string;
  label: string;
  params: ExtractJobParams;
  source_kind: "video" | "folder";
  gif_fps: number;
}

export function loadHold(): HoldEntry[] {
  try {
    const raw = window.localStorage.getItem(HOLD_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed)) memoryHold = parsed as HoldEntry[];
    }
  } catch {
    /* in-memory */
  }
  return memoryHold;
}

export function saveHold(list: HoldEntry[]): HoldEntry[] {
  memoryHold = list;
  try { window.localStorage.setItem(HOLD_KEY, JSON.stringify(list)); } catch { /* ignore */ }
  return list;
}
