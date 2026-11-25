/**
 * Contract client for the Desk Extract screen (#200).
 * Matches `docs/planning/extract-stitch-desk-contract.md`.
 *
 * Calls the control routes (`/extract/probe`, `/extract/snapshot`,
 * `/extract/export`, `/jobs/pipeline`, `/extract/runs/{id}/frames`) and falls
 * back to an explicit local contract stub when `#202` routes are not yet live.
 */

import { controlBase, getJson, postJson } from "./api";

export type ExtractMode = "v0" | "interval" | "mpdecimate" | "scene";
export type SceneThreshold = 0.1 | 0.2 | 0.4 | 0.6;
export type ExtractSize = "native" | "player" | "480p" | "720p" | "1080p" | "1440p" | "4k";
export type BitDepth = 8 | 16;
export type ContentTier = "T0" | "T1" | "T2";
export type ExportFormat = "gif" | "mp4";

export interface ExtractRange {
  start_ms: number;
  end_ms: number;
}

export interface ExtractJobParams {
  source: string;
  out_dir: string | null;
  range: ExtractRange | null;
  mode: ExtractMode;
  interval: number;
  scene_threshold: SceneThreshold;
  size: ExtractSize;
  vertical: boolean;
  bit_depth: BitDepth;
  max_frames: number | null;
  content_tier: ContentTier;
  catalog: boolean;
}

export interface ProbeResult {
  duration_ms: number;
  fps: number;
  width: number;
  height: number;
  stream_info?: string;
  stubbed?: boolean;
}

export interface SnapshotResult {
  path: string;
  t_ms: number;
  stubbed?: boolean;
}

export interface ExportRangeResult {
  path: string;
  format: ExportFormat;
  start_ms: number;
  end_ms: number;
  muted: boolean;
  stubbed?: boolean;
}

export interface ExtractedFrame {
  id: string;
  path: string;
  t_ms: number;
  width?: number;
  height?: number;
  url?: string;
}

export interface ExtractQueueJob {
  id: string;
  kind: string;
  state: string;
  created: string;
  progress: number;
  status_text: string;
  mode_used?: string;
  payload: Partial<ExtractJobParams>;
  error?: string | null;
  frames?: ExtractedFrame[];
  report_path?: string | null;
  stubbed?: boolean;
}

export interface RecentExtractConfig {
  id: string;
  saved_at: string;
  label: string;
  source_kind: "video" | "folder";
  gif_fps: number;
  params: ExtractJobParams;
}

export const EXTRACT_SIZES: { value: ExtractSize; label: string }[] = [
  { value: "native", label: "Native" },
  { value: "player", label: "Player" },
  { value: "480p", label: "480p" },
  { value: "720p", label: "720p" },
  { value: "1080p", label: "1080p" },
  { value: "1440p", label: "1440p" },
  { value: "4k", label: "4K" },
];

export const SCENE_THRESHOLDS: SceneThreshold[] = [0.1, 0.2, 0.4, 0.6];

export const SMART_METHODS: { id: string; label: string; mode: "mpdecimate" | "scene"; threshold?: SceneThreshold }[] = [
  { id: "mpdecimate", label: "mpdecimate (De-duplicate)", mode: "mpdecimate" },
  { id: "scene:0.1", label: "scene (0.1)", mode: "scene", threshold: 0.1 },
  { id: "scene:0.2", label: "scene (0.2)", mode: "scene", threshold: 0.2 },
  { id: "scene:0.4", label: "scene (0.4)", mode: "scene", threshold: 0.4 },
  { id: "scene:0.6", label: "scene (0.6)", mode: "scene", threshold: 0.6 },
];

const RECENT_STORAGE_KEY = "rp.desk.extract.recent";
const MAX_RECENT = 20;
let memoryRecentConfigs: RecentExtractConfig[] = [];

export function stemFromPath(rawPath: string): string {
  const clean = rawPath.trim().replace(/[\\/]+$/, "");
  if (!clean) return "clip";
  const base = clean.split(/[\\/]/).pop() || "clip";
  const dot = base.lastIndexOf(".");
  const stem = dot > 0 ? base.slice(0, dot) : base;
  return stem.replace(/[^A-Za-z0-9._-]+/g, "_") || "clip";
}

export function formatTimeMs(ms: number): string {
  const clamped = Math.max(0, Math.round(ms));
  const totalSec = Math.floor(clamped / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  const remMs = clamped % 1000;
  const base = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  return remMs > 0 ? `${base}.${String(remMs).padStart(3, "0")}` : base;
}

export function describeActiveMode(params: Pick<ExtractJobParams, "mode" | "interval" | "scene_threshold">): string {
  switch (params.mode) {
    case "v0":
      return "Extractor v0 (SBD + hold dedup)";
    case "interval":
      return `Frame Interval (every ${params.interval} ${params.interval === 1 ? "frame" : "frames"})`;
    case "mpdecimate":
      return "Smart Extract — mpdecimate (De-duplicate)";
    case "scene":
      return `Smart Extract — scene threshold ${params.scene_threshold}`;
  }
}

/**
 * Guard against writing outputs into forbidden directories per contract:
 * never `~/Downloads/Data`, `Rogue-Play-Datasets/Outfits`, or `game/`.
 */
export function validateOutputDir(outDir: string): string | null {
  const trimmed = outDir.trim();
  if (!trimmed) return null;
  const normalized = trimmed.replace(/\\/g, "/").toLowerCase();
  if (normalized.includes("/downloads/data") || normalized.startsWith("~/downloads/data")) {
    return "Output folder cannot be under ~/Downloads/Data (use $ROGUE_PLAY_DATA or another folder).";
  }
  if (normalized.includes("rogue-play-datasets/outfits")) {
    return "Output folder cannot be under Rogue-Play-Datasets/Outfits (read-only dataset root).";
  }
  if (/(^|\/)game(\/|$)/.test(normalized)) {
    return "Desk extract outputs must not be written into game/.";
  }
  return null;
}

export function buildStitchHash(runId: string, frameIds: string[]): string {
  const cleanRun = runId.trim();
  const cleanFrames = frameIds.map((id) => id.trim()).filter(Boolean);
  if (!cleanRun || cleanFrames.length === 0) return "#/stitch";
  return `#/stitch?inputs=${cleanRun}:${cleanFrames.join(",")}`;
}

export function frameImageUrl(frame: ExtractedFrame): string | null {
  if (!frame.url) return null;
  if (frame.url.startsWith("http://") || frame.url.startsWith("https://") || frame.url.startsWith("data:") || frame.url.startsWith("blob:")) {
    return frame.url;
  }
  return `${controlBase()}${frame.url.startsWith("/") ? "" : "/"}${frame.url}`;
}

function isRouteUnavailable(error: unknown): boolean {
  if (!(error instanceof Error)) return false;
  const msg = error.message.toLowerCase();
  return (
    msg.includes("404") ||
    msg.includes("405") ||
    msg.includes("501") ||
    msg.includes("not found") ||
    msg.includes("unknown kind") ||
    msg.includes("invalid kind") ||
    msg.includes("failed to fetch") ||
    msg.includes("networkerror")
  );
}

export async function probeSource(source: string): Promise<ProbeResult> {
  try {
    return await postJson<ProbeResult>("/extract/probe", { source });
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    return {
      duration_ms: 120_000,
      fps: 23.976,
      width: 1920,
      height: 1080,
      stream_info: "Stub probe (waiting for #202 control routes) · 1920x1080 @ 23.976 fps",
      stubbed: true,
    };
  }
}

export async function takeSnapshot(args: {
  source: string;
  t_ms: number;
  size: ExtractSize;
  vertical: boolean;
  out_dir: string | null;
}): Promise<SnapshotResult> {
  try {
    return await postJson<SnapshotResult>("/extract/snapshot", args);
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    const stem = stemFromPath(args.source);
    const t = Math.max(0, Math.round(args.t_ms));
    const root = args.out_dir?.trim() || `$ROGUE_PLAY_DATA/extract/${stem}`;
    return {
      path: `${root.replace(/\/$/, "")}/${stem}_snap_${t}ms.png`,
      t_ms: t,
      stubbed: true,
    };
  }
}

export async function exportMediaRange(args: {
  source: string;
  start_ms: number;
  end_ms: number;
  format: ExportFormat;
  fps: number;
  size: ExtractSize;
  vertical: boolean;
  out_dir: string | null;
}): Promise<ExportRangeResult> {
  try {
    return await postJson<ExportRangeResult>("/extract/export", args);
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    const stem = stemFromPath(args.source);
    const s = Math.max(0, Math.round(args.start_ms));
    const e = Math.max(s, Math.round(args.end_ms));
    const root = args.out_dir?.trim() || `$ROGUE_PLAY_DATA/extract/${stem}`;
    return {
      path: `${root.replace(/\/$/, "")}/${stem}_${s}ms_${e}ms.${args.format}`,
      format: args.format,
      start_ms: s,
      end_ms: e,
      muted: true,
      stubbed: true,
    };
  }
}

interface RawPipelineJob {
  id: string;
  kind?: string;
  state?: string;
  created?: string;
  progress?: number;
  status_text?: string;
  error?: string | null;
  payload?: Partial<ExtractJobParams>;
  result?: {
    mode_used?: string;
    frames?: Array<{ id?: string; path: string; t_ms: number; width?: number; height?: number; url?: string }>;
    report_path?: string;
  };
}

function normalizeQueueJob(raw: RawPipelineJob): ExtractQueueJob {
  const state = raw.state || "queued";
  const progress =
    typeof raw.progress === "number"
      ? raw.progress
      : state === "succeeded"
        ? 1
        : state === "running"
          ? 0.5
          : 0;
  const frames = (raw.result?.frames || []).map((f, idx) => ({
    id: f.id || `f${String(idx + 1).padStart(4, "0")}`,
    path: f.path,
    t_ms: f.t_ms,
    width: f.width,
    height: f.height,
    url: f.url,
  }));
  return {
    id: raw.id,
    kind: raw.kind || "extract",
    state,
    created: raw.created || new Date().toISOString(),
    progress,
    status_text: raw.status_text || (state === "succeeded" ? "Complete" : state),
    mode_used: raw.result?.mode_used || raw.payload?.mode,
    payload: raw.payload || {},
    error: raw.error ?? null,
    frames: frames.length > 0 ? frames : undefined,
    report_path: raw.result?.report_path ?? null,
  };
}

export async function enqueueExtractJob(params: ExtractJobParams): Promise<ExtractQueueJob> {
  try {
    const body = await postJson<RawPipelineJob>("/jobs/pipeline", {
      kind: "extract",
      payload: params,
    });
    return normalizeQueueJob({ ...body, payload: body.payload || params });
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    const stem = stemFromPath(params.source);
    const runId = `stub-${Date.now().toString(36)}`;
    const baseDir = (params.out_dir?.trim() || `$ROGUE_PLAY_DATA/extract/${stem}/${runId}`).replace(/\/$/, "");
    const startMs = params.range ? params.range.start_ms : 0;
    const endMs = params.range && params.range.end_ms > startMs ? params.range.end_ms : startMs + 4000;
    const count = Math.min(params.max_frames ?? 4, 4);
    const step = count > 1 ? Math.round((endMs - startMs) / (count - 1)) : 0;
    const frames: ExtractedFrame[] = Array.from({ length: Math.max(1, count) }, (_, i) => {
      const t = startMs + i * step;
      const fid = `f${String(i + 1).padStart(4, "0")}`;
      return {
        id: fid,
        path: `${baseDir}/${stem}_${fid}_${t}ms.png`,
        t_ms: t,
        width: params.vertical ? 1080 : 1920,
        height: params.vertical ? 1920 : 1080,
      };
    });
    return {
      id: runId,
      kind: "extract",
      state: "succeeded",
      created: new Date().toISOString(),
      progress: 1,
      status_text: `Stub complete (${frames.length} kept frames · waiting for #202 control routes)`,
      mode_used: params.mode,
      payload: params,
      frames,
      report_path: `${baseDir}/extractor_report.json`,
      stubbed: true,
    };
  }
}

export async function listExtractJobs(): Promise<{ jobs: ExtractQueueJob[]; stubbed: boolean }> {
  try {
    const body = await getJson<{ jobs?: RawPipelineJob[] } | RawPipelineJob[]>("/jobs/pipeline");
    const rows = Array.isArray(body) ? body : body.jobs || [];
    const extractRows = rows.filter((j) => j.kind === "extract" || j.kind === "frames");
    return { jobs: extractRows.map(normalizeQueueJob), stubbed: false };
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    return { jobs: [], stubbed: true };
  }
}

export async function cancelExtractJob(jobId: string): Promise<{ ok: boolean; stubbed?: boolean }> {
  try {
    await postJson(`/jobs/pipeline/${encodeURIComponent(jobId)}/cancel`, {});
    return { ok: true };
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    return { ok: true, stubbed: true };
  }
}

export async function fetchRunFrames(
  runId: string,
  fallbackFrames?: ExtractedFrame[]
): Promise<{ frames: ExtractedFrame[]; stubbed: boolean }> {
  try {
    const body = await getJson<{ frames?: Array<{ id?: string; path: string; t_ms: number; width?: number; height?: number; url?: string }> }>(
      `/extract/runs/${encodeURIComponent(runId)}/frames`
    );
    const frames = (body.frames || []).map((f, idx) => ({
      id: f.id || `f${String(idx + 1).padStart(4, "0")}`,
      path: f.path,
      t_ms: f.t_ms,
      width: f.width,
      height: f.height,
      url: f.url,
    }));
    return { frames, stubbed: false };
  } catch (error: unknown) {
    if (!isRouteUnavailable(error)) throw error;
    return { frames: fallbackFrames || [], stubbed: true };
  }
}

export function loadRecentConfigs(): RecentExtractConfig[] {
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.getItem === "function") {
      const raw = window.localStorage.getItem(RECENT_STORAGE_KEY);
      if (!raw) return memoryRecentConfigs;
      const parsed = JSON.parse(raw) as unknown;
      return Array.isArray(parsed) ? (parsed as RecentExtractConfig[]) : memoryRecentConfigs;
    }
  } catch {
    // Fall back to in-memory recent list in restricted contexts.
  }
  return memoryRecentConfigs;
}

export function saveRecentConfig(entry: RecentExtractConfig): RecentExtractConfig[] {
  const existing = loadRecentConfigs();
  const deduped = existing.filter(
    (item) =>
      !(
        item.params.source === entry.params.source &&
        item.params.mode === entry.params.mode &&
        item.params.size === entry.params.size &&
        item.params.interval === entry.params.interval &&
        item.params.scene_threshold === entry.params.scene_threshold &&
        JSON.stringify(item.params.range) === JSON.stringify(entry.params.range)
      )
  );
  const next = [entry, ...deduped].slice(0, MAX_RECENT);
  memoryRecentConfigs = next;
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.setItem === "function") {
      window.localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next));
    }
  } catch {
    // Ignore storage quota / restricted context errors.
  }
  return next;
}

export function clearRecentConfigs(): void {
  memoryRecentConfigs = [];
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.removeItem === "function") {
      window.localStorage.removeItem(RECENT_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
}
