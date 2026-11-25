/**
 * Live control client for the Desk Extract screen (#200, #203).
 * Wired directly to the `#202` routes (`control/src/desk/extract.py` and
 * `control/src/pipeline/store.py`) with zero stub fallbacks.
 */

import { controlBase, getJson } from "./api";

export type ExtractMode = "v0" | "interval" | "mpdecimate" | "scene";
export type SceneThreshold = 0.1 | 0.2 | 0.4 | 0.6;
export type ExtractSize = "native" | "player" | "480p" | "720p" | "1080p" | "1440p" | "4k";
export type BitDepth = 8 | 16;
export type ContentTier = "T0" | "T1" | "T2";
export type ExportFormat = "gif" | "mp4";

export const DEFAULT_SNAPSHOT_OUT_DIR = "~/RoguePlay-Data/extract/snapshots";
export const DEFAULT_EXPORT_OUT_DIR = "~/RoguePlay-Data/extract/exports";

export interface ExtractRange {
  start_ms: number;
  end_ms: number;
}

export interface ExtractJobParams {
  /** Set to "export" on jobs created by `POST /extract/export-job`. */
  action?: string;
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
  available?: boolean;
  path?: string;
  duration_ms: number | null;
  duration_seconds?: number | null;
  fps: number | null;
  r_frame_rate?: number | null;
  width: number;
  height: number;
  codec?: string | null;
  profile?: string | null;
  bit_depth?: number | null;
  pix_fmt?: string | null;
  color_space?: string | null;
  field_order?: string | null;
  nb_frames?: number | null;
  is_folder?: boolean;
  stream_info?: string;
}

export interface SnapshotResult {
  written?: boolean;
  output_path: string;
  t_ms: number;
  size?: string;
  vertical?: boolean;
  width?: number;
  height?: number;
  url?: string | null;
  thumb_url?: string | null;
}

export interface ExportRangeResult {
  written?: boolean;
  output_path: string;
  format: ExportFormat;
  start_ms: number;
  end_ms: number;
  fps?: number;
  size?: string;
  vertical?: boolean;
  muted: boolean;
  /** Bytes of the written file (server-measured). */
  size_bytes?: number;
  /** Set when the output is very large (> 50 MB) or otherwise worth a second look. */
  warning?: string;
  /** GIF width cap applied when the size is Native/Player (px), else null. */
  width_cap?: number | null;
}

export interface ExtractedFrame {
  /** Token matching Stitch's `selectFramesByIds` (real `index` string from frames.jsonl, or filename). */
  id: string;
  index?: number;
  path: string;
  t_ms: number;
  mode?: string;
  width?: number;
  height?: number;
  url?: string;
}

export interface RunFramesResponse {
  job_id: string;
  kind: string;
  state: string;
  source: string | null;
  out_dir: string;
  frames: ExtractedFrame[];
  mode_used?: string;
}

export interface ExtractQueueJob {
  id: string;
  kind: string;
  state: string;
  created: string;
  started?: string | null;
  finished?: string | null;
  progress: number | null;
  status_text: string;
  mode_used?: string;
  payload: Partial<ExtractJobParams>;
  error?: string | null;
  /** Kept frames reported by the worker in `job.result.frames` (null when the server returned no result). */
  result_frames?: ExtractedFrame[] | null;
  report_path?: string | null;
}

export interface RecentExtractConfig {
  id: string;
  saved_at: string;
  label: string;
  source_kind: "video" | "folder";
  gif_fps: number;
  params: ExtractJobParams;
}

export type ExtractErrorKind = "old_server" | "unreachable" | "forbidden" | "request";

export class ExtractApiError extends Error {
  readonly status: number;
  readonly kind: ExtractErrorKind;
  readonly endpoint: string;

  constructor(message: string, status: number, kind: ExtractErrorKind, endpoint: string) {
    super(message);
    this.name = "ExtractApiError";
    this.status = status;
    this.kind = kind;
    this.endpoint = endpoint;
  }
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

export const SMART_METHODS: {
  id: string;
  label: string;
  mode: "mpdecimate" | "scene";
  threshold?: SceneThreshold;
}[] = [
  { id: "mpdecimate", label: "mpdecimate (De-duplicate)", mode: "mpdecimate" },
  { id: "scene:0.1", label: "scene (0.1)", mode: "scene", threshold: 0.1 },
  { id: "scene:0.2", label: "scene (0.2)", mode: "scene", threshold: 0.2 },
  { id: "scene:0.4", label: "scene (0.4)", mode: "scene", threshold: 0.4 },
  { id: "scene:0.6", label: "scene (0.6)", mode: "scene", threshold: 0.6 },
];

const RECENT_STORAGE_KEY = "rp.desk.extract.recent";
const MAX_RECENT = 20;
let memoryRecentConfigs: RecentExtractConfig[] = [];

export function isTerminalJobState(state: string): boolean {
  const s = state.toLowerCase();
  return s === "succeeded" || s === "failed" || s === "cancelled" || s === "interrupted";
}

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

export function formatProbeStreamSummary(probe: ProbeResult): string {
  if (probe.stream_info) return probe.stream_info;
  const parts: string[] = [];
  if (probe.pix_fmt) parts.push(probe.pix_fmt);
  if (probe.color_space) parts.push(probe.color_space);
  if (probe.field_order) parts.push(probe.field_order);
  if (typeof probe.nb_frames === "number" && probe.nb_frames > 0) parts.push(`${probe.nb_frames} frames`);
  return parts.join(" · ");
}

export function describeActiveMode(params: Pick<ExtractJobParams, "mode" | "interval" | "scene_threshold">): string {
  const every = params.interval > 1 ? ` · every ${params.interval} frames` : "";
  switch (params.mode) {
    case "v0":
      return "Extractor v0 (SBD + hold dedup)";
    case "interval":
      return `Frame Interval (every ${params.interval} ${params.interval === 1 ? "frame" : "frames"})`;
    case "mpdecimate":
      return `Smart Extract — mpdecimate (De-duplicate)${every}`;
    case "scene":
      return `Smart Extract — scene threshold ${params.scene_threshold}${every}`;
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
  if (normalized.includes("rogue-play-datasets")) {
    return "Output folder cannot be under Rogue-Play-Datasets (read-only dataset root).";
  }
  if (/(^|\/)game(\/|$)/.test(normalized)) {
    return "Desk extract outputs must not be written into game/.";
  }
  return null;
}

/**
 * Builds the Stitch handoff hash:
 * - For an extract run in `jobs.sqlite3`: `#/stitch?inputs=<run-id>:<frame-indices>`
 *   matching `dashboard/src/stitch/stitchContract.ts` `selectFramesByIds`.
 * - For standalone snapshots (no run id): `#/stitch?inputs=<path1>,<path2>`.
 */
export function buildStitchHash(runId: string | null, frames: ExtractedFrame[]): string {
  if (frames.length === 0) return "#/stitch";
  const cleanRun = (runId || "").trim();
  if (cleanRun) {
    const tokens = frames.map((f) => f.id.trim()).filter(Boolean);
    if (tokens.length > 0) {
      return `#/stitch?inputs=${cleanRun}:${tokens.join(",")}`;
    }
  }
  const paths = frames.map((f) => f.path.trim()).filter(Boolean);
  if (paths.length === 0) return "#/stitch";
  return `#/stitch?inputs=${paths.join(",")}`;
}

export function frameImageUrl(frame: ExtractedFrame): string | null {
  if (!frame.url) return null;
  if (
    frame.url.startsWith("http://") ||
    frame.url.startsWith("https://") ||
    frame.url.startsWith("data:") ||
    frame.url.startsWith("blob:")
  ) {
    return frame.url;
  }
  return `${controlBase()}${frame.url.startsWith("/") ? "" : "/"}${frame.url}`;
}

function classifyHttpError(status: number, message: string, endpoint: string): ExtractErrorKind {
  const lower = message.toLowerCase();
  if (status === 403) return "forbidden";
  if (
    status === 405 ||
    status === 501 ||
    (status === 400 && (lower.includes("invalid pipeline job kind") || lower.includes("unknown kind")))
  ) {
    return "old_server";
  }
  if (status === 404) {
    // Distinguish real domain 404s from an older control server missing #202 routes.
    if (
      lower.includes("source does not exist") ||
      lower.includes("job is not an extract run") ||
      lower.includes("pipeline job not found")
    ) {
      return "request";
    }
    if (endpoint.startsWith("/extract/") || endpoint === "/jobs/pipeline") {
      return "old_server";
    }
  }
  return "request";
}

function formatErrorForUser(status: number, rawMessage: string, kind: ExtractErrorKind, endpoint: string): string {
  if (kind === "old_server") {
    return (
      `Control server does not support ${endpoint} (${rawMessage || `HTTP ${status}`}). ` +
      "This looks like an older control server build predating #202 — restart the local control server from latest main and retry."
    );
  }
  if (kind === "forbidden") {
    return `Owner permission required for ${endpoint}: ${rawMessage || "403 Forbidden"}`;
  }
  return rawMessage || `Request failed (${status})`;
}

async function requestJson<T>(method: "GET" | "POST", path: string, payload?: unknown): Promise<T> {
  const headers = new Headers();
  let body: BodyInit | undefined;
  if (payload !== undefined) {
    headers.set("content-type", "application/json");
    body = JSON.stringify(payload);
  }
  let response: Response;
  try {
    response = await fetch(`${controlBase()}${path}`, {
      method,
      body,
      headers,
      redirect: "error",
      credentials: "omit",
      cache: "no-store",
      referrerPolicy: "no-referrer",
    });
  } catch (error: unknown) {
    const detail = error instanceof Error ? error.message : "network error";
    throw new ExtractApiError(
      `Control server is unreachable at ${controlBase()} (${detail}). Start or restart the local control server and retry.`,
      0,
      "unreachable",
      path
    );
  }

  const text = await response.text();
  let parsed: unknown = {};
  if (text) {
    try {
      parsed = JSON.parse(text) as unknown;
    } catch {
      parsed = { error: text.slice(0, 160) };
    }
  }

  if (!response.ok) {
    const rawMsg =
      parsed && typeof parsed === "object" && "error" in parsed
        ? String((parsed as { error: unknown }).error)
        : `Request failed (${response.status})`;
    const kind = classifyHttpError(response.status, rawMsg, path);
    throw new ExtractApiError(formatErrorForUser(response.status, rawMsg, kind, path), response.status, kind, path);
  }

  return parsed as T;
}

export async function probeSource(source: string): Promise<ProbeResult> {
  const raw = await requestJson<ProbeResult>("POST", "/extract/probe", { source });
  return {
    ...raw,
    duration_ms: typeof raw.duration_ms === "number" ? raw.duration_ms : null,
    fps: typeof raw.fps === "number" ? raw.fps : null,
    width: typeof raw.width === "number" ? raw.width : 0,
    height: typeof raw.height === "number" ? raw.height : 0,
  };
}

export async function takeSnapshot(args: {
  source: string;
  t_ms: number;
  size: ExtractSize;
  vertical: boolean;
  out_dir: string | null;
}): Promise<SnapshotResult> {
  const out = args.out_dir?.trim() || DEFAULT_SNAPSHOT_OUT_DIR;
  const raw = await requestJson<SnapshotResult & { path?: string }>("POST", "/extract/snapshot", {
    source: args.source,
    t_ms: Math.max(0, Math.round(args.t_ms)),
    out,
    size: args.size,
    vertical: args.vertical,
  });
  return {
    ...raw,
    output_path: raw.output_path || raw.path || "",
    t_ms: typeof raw.t_ms === "number" ? raw.t_ms : Math.round(args.t_ms),
  };
}

export type PreviewBuildState = "building" | "ready" | "failed";

export interface PreviewResult {
  id: string;
  state: PreviewBuildState;
  url: string | null;
  /** Short-lived signed URL for the <video> tag; preferred over `url` when present. */
  signed_url?: string | null;
  /** Encode progress 0..1. */
  progress: number;
  /** Absolute episode window this proxy covers. */
  start_ms: number;
  duration_ms: number;
  error: string | null;
}

function normalizePreview(raw: Partial<PreviewResult> & { state?: string }): PreviewResult {
  const state: PreviewBuildState = raw.state === "ready" || raw.state === "failed" ? raw.state : "building";
  const num = (v: unknown, d: number) => (typeof v === "number" && Number.isFinite(v) ? v : d);
  return {
    id: String(raw.id ?? ""), state, url: raw.url ?? null, signed_url: raw.signed_url ?? null,
    progress: Math.max(0, Math.min(1, num(raw.progress, state === "ready" ? 1 : 0))),
    start_ms: num(raw.start_ms, 0), duration_ms: num(raw.duration_ms, 0), error: raw.error ?? null,
  };
}

/** Ask the control server to build (or reuse) a faststart MP4 proxy window starting at `start_ms`. */
export async function requestPreview(source: string, start_ms = 0, duration_ms = 180000): Promise<PreviewResult> {
  return normalizePreview(await requestJson<PreviewResult>("POST", "/extract/preview", { source, start_ms, duration_ms }));
}

export async function previewStatus(id: string): Promise<PreviewResult> {
  return normalizePreview(await requestJson<PreviewResult>("GET", `/extract/preview/${encodeURIComponent(id)}/status`));
}

/** Turn a server-served preview path into a full URL for the video element. */
export function previewMediaUrl(url: string): string {
  if (/^(https?:|blob:|data:)/.test(url)) return url;
  return `${controlBase()}${url.startsWith("/") ? "" : "/"}${url}`;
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
  const out = args.out_dir?.trim() || DEFAULT_EXPORT_OUT_DIR;
  const raw = await requestJson<ExportRangeResult & { path?: string }>("POST", "/extract/export", {
    source: args.source,
    start_ms: Math.max(0, Math.round(args.start_ms)),
    end_ms: Math.max(0, Math.round(args.end_ms)),
    format: args.format,
    fps: Math.min(60, Math.max(1, Math.round(args.fps))),
    out,
    size: args.size,
    vertical: args.vertical,
  });
  return {
    ...raw,
    output_path: raw.output_path || raw.path || "",
    muted: raw.muted ?? true,
  };
}

interface RawPipelineJob {
  id: string;
  kind?: string;
  state?: string;
  created?: string;
  started?: string | null;
  finished?: string | null;
  progress?: number | null;
  status_text?: string | null;
  error?: string | null;
  payload?: Partial<ExtractJobParams>;
  result?: {
    mode_used?: string;
    frames?: RawRunFrame[];
    report_path?: string | null;
  } | null;
}

function defaultStatusForState(raw: RawPipelineJob): string {
  const state = (raw.state || "queued").toLowerCase();
  if (raw.status_text) return raw.status_text;
  switch (state) {
    case "queued":
      return "Queued (waiting for worker)";
    case "running":
      return raw.started ? "Running (worker active)" : "Running";
    case "cancelling":
      return "Cancelling…";
    case "succeeded":
      return "Succeeded";
    case "cancelled":
      return "Cancelled";
    case "failed":
      return raw.error || "Failed";
    case "interrupted":
      return raw.error || "Interrupted";
    default:
      return state;
  }
}

function normalizeQueueJob(raw: RawPipelineJob): ExtractQueueJob {
  const state = raw.state || "queued";
  let progress: number | null = null;
  if (typeof raw.progress === "number" && Number.isFinite(raw.progress)) {
    progress = Math.max(0, Math.min(1, raw.progress));
  } else if (state === "succeeded") {
    progress = 1;
  }
  return {
    id: raw.id,
    kind: raw.kind || "extract",
    state,
    created: raw.created || "",
    started: raw.started ?? null,
    finished: raw.finished ?? null,
    progress,
    status_text: defaultStatusForState(raw),
    // Only the worker's own mode_used counts; with no result yet, fall back to the requested mode.
    mode_used: raw.result?.mode_used || raw.payload?.mode,
    payload: raw.payload || {},
    error: raw.error ?? null,
    result_frames: Array.isArray(raw.result?.frames) ? mapRunFrames(raw.result.frames, raw.result?.mode_used) : null,
    report_path: raw.result?.report_path ?? null,
  };
}

export async function enqueueExtractJob(params: ExtractJobParams): Promise<ExtractQueueJob> {
  const body = await requestJson<RawPipelineJob>("POST", "/jobs/pipeline", {
    kind: "extract",
    payload: params,
  });
  return normalizeQueueJob({ ...body, payload: body.payload || params });
}

export async function listExtractJobs(): Promise<ExtractQueueJob[]> {
  const body = await requestJson<{ jobs?: RawPipelineJob[] } | RawPipelineJob[]>("GET", "/jobs/pipeline");
  const rows = Array.isArray(body) ? body : body.jobs || [];
  return rows.filter((j) => j.kind === "extract" || j.kind === "frames").map(normalizeQueueJob);
}

export async function cancelExtractJob(jobId: string): Promise<ExtractQueueJob> {
  const body = await requestJson<RawPipelineJob>("POST", `/jobs/pipeline/${encodeURIComponent(jobId)}/cancel`, {});
  return normalizeQueueJob(body.id ? body : { id: jobId, state: "cancelling" });
}

interface RawRunFrame {
  id?: string | number;
  index?: number;
  path?: string;
  blob_path?: string;
  t_ms?: number;
  mode?: string;
  width?: number;
  height?: number;
  url?: string;
}

interface RawRunFramesResponse {
  job_id?: string;
  kind?: string;
  state?: string;
  source?: string | null;
  out_dir?: string;
  frames?: RawRunFrame[];
}

function mapRunFrames(rawFrames: RawRunFrame[], modeUsed?: string): ExtractedFrame[] {
  return rawFrames
    .map((f, idx) => {
      const path = (f.path || f.blob_path || "").trim();
      const index = typeof f.index === "number" ? f.index : idx;
      const id = f.id !== undefined && String(f.id).trim() !== "" ? String(f.id) : String(index);
      return {
        id,
        index,
        path,
        t_ms: typeof f.t_ms === "number" ? f.t_ms : 0,
        mode: f.mode || modeUsed,
        width: f.width,
        height: f.height,
        url: f.url,
      };
    })
    .filter((f) => Boolean(f.path));
}

export async function fetchRunFrames(runId: string): Promise<RunFramesResponse> {
  const body = await requestJson<RawRunFramesResponse>("GET", `/extract/runs/${encodeURIComponent(runId)}/frames`);
  const rawFrames = Array.isArray(body.frames) ? body.frames : [];
  const frames = mapRunFrames(rawFrames);

  const modeUsed = frames.find((f) => Boolean(f.mode))?.mode;
  return {
    job_id: body.job_id || runId,
    kind: body.kind || "extract",
    state: body.state || "succeeded",
    source: body.source ?? null,
    out_dir: body.out_dir || "",
    frames,
    mode_used: modeUsed,
  };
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

// ---- Extractor parity (WP-C): scrub stills, output folders, export jobs, folder listing ----

export interface StillResult {
  path: string;
  url: string;
  t_ms: number;
  width: number;
  height: number | null;
}

/** `POST /extract/still`: one JPEG frame for instant scrubbing. Resolves null when the server answers without a url. */
export async function requestStill(source: string, t_ms: number, width = 640): Promise<StillResult | null> {
  const raw = await requestJson<Partial<StillResult>>("POST", "/extract/still", {
    source,
    t_ms: Math.max(0, Math.round(t_ms)),
    width,
  });
  if (!raw || typeof raw.url !== "string" || !raw.url) return null;
  return {
    path: String(raw.path ?? ""),
    url: raw.url,
    t_ms: typeof raw.t_ms === "number" ? raw.t_ms : Math.round(t_ms),
    width: typeof raw.width === "number" ? raw.width : width,
    height: typeof raw.height === "number" ? raw.height : null,
  };
}

export interface OutputItem {
  name: string;
  path: string;
  url: string;
  thumb_url?: string | null;
  size: number;
  mtime: number;
  kind: string;
  t_ms?: number;
}

/** `GET /extract/outputs?dir=`: media in an output folder. */
export async function listOutputs(dir: string): Promise<{ dir: string; items: OutputItem[] }> {
  const raw = await requestJson<{ dir?: string; items?: OutputItem[] }>("GET", `/extract/outputs?dir=${encodeURIComponent(dir)}`);
  return { dir: raw.dir ?? dir, items: Array.isArray(raw.items) ? raw.items : [] };
}

export interface ExportJobArgs {
  source: string;
  start_ms: number;
  end_ms: number;
  format: ExportFormat;
  fps: number;
  size: ExtractSize;
  vertical: boolean;
  out_dir: string | null;
  cuts_ms?: [number, number][];
  audio?: boolean;
  speed?: number;
  colors?: number;
}

/** `POST /extract/export-job`: asynchronous export (progress in the queue), supports `cuts_ms`. */
export async function enqueueExportJob(args: ExportJobArgs): Promise<ExtractQueueJob> {
  const payload: Record<string, unknown> = {
    source: args.source,
    start_ms: Math.max(0, Math.round(args.start_ms)),
    end_ms: Math.max(0, Math.round(args.end_ms)),
    format: args.format,
    fps: Math.min(60, Math.max(1, Math.round(args.fps))),
    size: args.size,
    vertical: args.vertical,
    out_dir: args.out_dir?.trim() || null,
  };
  if (args.cuts_ms && args.cuts_ms.length > 0) payload.cuts_ms = args.cuts_ms;
  if (args.audio !== undefined) payload.audio = args.audio;
  if (args.speed !== undefined) payload.speed = args.speed;
  if (args.colors !== undefined) payload.colors = args.colors;
  const body = await requestJson<RawPipelineJob>("POST", "/extract/export-job", payload);
  return normalizeQueueJob({ ...body, payload: (body.payload || payload) as Partial<ExtractJobParams> });
}

export interface FolderVideo {
  name: string;
  path: string;
  size: number;
}

/** Videos directly inside `dir` via the owner file browser listing (`GET /fs/list`). */
export async function listFolderVideos(dir: string): Promise<FolderVideo[]> {
  const q = new URLSearchParams({ path: dir, kinds: "video" });
  const res = await getJson<{ path?: string; files?: { name: string; size: number; kind: string }[] }>(`/fs/list?${q}`);
  const base = (res.path ?? dir).replace(/\/+$/, "");
  return (res.files ?? [])
    .filter((f) => !f.kind || f.kind === "video")
    .map((f) => ({ name: f.name, path: `${base}/${f.name}`, size: f.size }));
}

/** Parent directory of a path ("/a/b/c.mkv" -> "/a/b"); "" when there is none. */
export function dirnameOf(path: string): string {
  const trimmed = path.trim().replace(/[\\/]+$/, "");
  const i = Math.max(trimmed.lastIndexOf("/"), trimmed.lastIndexOf("\\"));
  return i > 0 ? trimmed.slice(0, i) : "";
}

/** Snap a time to the frame grid (`idx / fps * 1000`, integer ms), as Image-Toolkit's snapshots do. */
export function snapToFrameMs(ms: number, fps: number | null | undefined): number {
  const t = Math.max(0, ms);
  if (!fps || fps <= 0) return Math.round(t);
  return Math.round((Math.round((t / 1000) * fps) / fps) * 1000);
}
