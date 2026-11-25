import { getJson, postJson } from "../api";

export type StitchMode =
  | "canvas"
  | "horizontal"
  | "vertical"
  | "grid"
  | "panorama"
  | "sequential"
  | "gif";

export type StitchAlignment =
  | "default"
  | "top_left"
  | "bottom_right"
  | "center"
  | "scaled_grow"
  | "squish_shrink";

export type PanEngine = "asp" | "opencv";
export type PanMode = "skip" | "adjacent";
export type ContentTier = "T0" | "T1" | "T2";

export interface StitchModeOption {
  id: StitchMode;
  label: string;
  summary: string;
  usesSpacing: boolean;
  usesAlignment: boolean;
}

export const STITCH_MODES: readonly StitchModeOption[] = [
  {
    id: "canvas",
    label: "Canvas",
    summary: "Pack images onto a single contact canvas.",
    usesSpacing: true,
    usesAlignment: true,
  },
  {
    id: "horizontal",
    label: "Horizontal",
    summary: "Join frames left-to-right in list order.",
    usesSpacing: true,
    usesAlignment: true,
  },
  {
    id: "vertical",
    label: "Vertical",
    summary: "Stack frames top-to-bottom in list order.",
    usesSpacing: true,
    usesAlignment: true,
  },
  {
    id: "grid",
    label: "Grid",
    summary: "Arrange frames into an auto or custom rows x columns grid.",
    usesSpacing: true,
    usesAlignment: true,
  },
  {
    id: "panorama",
    label: "Panorama",
    summary: "Feature-match overlapping pan frames into one backdrop.",
    usesSpacing: false,
    usesAlignment: false,
  },
  {
    id: "sequential",
    label: "Sequential",
    summary: "Vertical overlap-matched sequence blend in list order.",
    usesSpacing: true,
    usesAlignment: true,
  },
  {
    id: "gif",
    label: "GIF",
    summary: "Encode ordered frames into an animated GIF.",
    usesSpacing: false,
    usesAlignment: true,
  },
] as const;

export const STITCH_ALIGNMENTS: readonly { id: StitchAlignment; label: string }[] = [
  { id: "default", label: "Default (Top/Center)" },
  { id: "top_left", label: "Align Top/Left" },
  { id: "bottom_right", label: "Align Bottom/Right" },
  { id: "center", label: "Center" },
  { id: "scaled_grow", label: "Scaled (Grow Smallest)" },
  { id: "squish_shrink", label: "Squish (Shrink Largest)" },
] as const;

export const PAN_ENGINES: readonly { id: PanEngine; label: string; note: string }[] = [
  {
    id: "asp",
    label: "ASP (default)",
    note: "Our v0 stitcher lineage; writes poses, match_graph & adjustments sidecars for Stitch workspace, Hybrid HITL, Animation Clusters & blind A/B.",
  },
  {
    id: "opencv",
    label: "OpenCV Stitcher",
    note: "OpenCV Stitcher baseline for side-by-side comparison against ASP (requires opencv-python-headless in the worker Python).",
  },
] as const;

export const PAN_MODES: readonly { id: PanMode; label: string }[] = [
  { id: "skip", label: "Skip (non-adjacent overlap)" },
  { id: "adjacent", label: "Adjacent (consecutive pairs)" },
] as const;

export const CONTENT_TIERS: readonly ContentTier[] = ["T0", "T1", "T2"] as const;

export const DEFAULT_STITCH_OUT_DIR_LABEL = "$ROGUE_PLAY_DATA/stitch";
export const DEFAULT_GIF_MS = 100;
export const DEFAULT_SPACING = 0;

export interface StitchInputItem {
  path: string;
  t_ms?: number | null;
  mode?: string | null;
  frameIndex?: number | null;
}

export interface StitchJobParams {
  inputs: string[];
  mode: StitchMode;
  spacing: number;
  alignment: StitchAlignment;
  gif_ms: number;
  pan_engine: PanEngine;
  pan_mode: PanMode;
  out_dir: string | null;
  stem: string;
  catalog: boolean;
  content_tier?: ContentTier;
  grid_rows?: number;
  grid_cols?: number;
}

export interface StitchFormState {
  inputs: string[];
  mode: StitchMode;
  spacing: number;
  alignment: StitchAlignment;
  gifMs: number;
  panEngine: PanEngine;
  panMode: PanMode;
  outDir: string;
  stem: string;
  catalog: boolean;
  contentTier?: ContentTier;
  gridRows?: number | null;
  gridCols?: number | null;
}

export interface StitchCatalogRow {
  id: string;
  sha256?: string;
  width?: number;
  height?: number;
  mime?: string;
  media_type?: string;
  content_tier?: string;
  review_state?: string;
  blob_path?: string;
  created_at?: string;
  ingested_by_job?: string | null;
  [key: string]: unknown;
}

export interface StitchResult {
  output_path: string;
  n: number;
  poses_path: string | null;
  match_graph_path?: string | null;
  adjustments_path?: string | null;
  catalog_row: StitchCatalogRow | null;
  engine_used?: PanEngine | string | null;
  mode?: StitchMode | string;
  width?: number;
  height?: number;
  input_count?: number;
}

/** Real shape returned by `POST /jobs/pipeline`, `GET /jobs/pipeline`, and `GET /jobs/pipeline/{id}`. */
export interface StitchJobRecord {
  id: string;
  kind: string;
  state: string;
  priority?: number;
  created?: string;
  started?: string | null;
  finished?: string | null;
  error?: string | null;
  suspect?: boolean;
  payload?: Partial<StitchJobParams>;
  progress?: number | null;
  status_text?: string | null;
  result?: StitchResult | null;
}

export interface ResolvedStitchOutcome {
  result: StitchResult;
  source: "job" | "catalog";
  expectedPosesPath: string | null;
}

export interface ParsedStitchHash {
  extractRun: { runId: string; frameIds: string[] } | null;
  directPaths: string[];
  mode: StitchMode | null;
}

export interface ExtractFrameEntry {
  id?: string | number;
  index?: number;
  name?: string;
  path: string;
  t_ms?: number | null;
  mode?: string | null;
}

export interface ExtractRunFramesResponse {
  job_id?: string;
  kind?: string;
  state?: string;
  source?: string | null;
  out_dir?: string;
  frames?: Array<ExtractFrameEntry | string>;
}

export interface LoadedExtractInputs {
  runId: string;
  state: string;
  source: string | null;
  outDir: string | null;
  totalFrames: number;
  items: StitchInputItem[];
  notice: string;
}

const VALID_MODES = new Set<string>(STITCH_MODES.map((m) => m.id));
const SYNTHETIC_FRAME_ID_RE = /^f0*([1-9]\d*)$/i;

export function isStitchMode(value: string | null | undefined): value is StitchMode {
  return Boolean(value && VALID_MODES.has(value));
}

export function outputExtensionForMode(mode: StitchMode): "png" | "gif" {
  return mode === "gif" ? "gif" : "png";
}

export function sanitizeStem(raw: string): string {
  const cleaned = raw
    .trim()
    .replace(/\.[^/.]+$/, "")
    .replace(/[^A-Za-z0-9._-]+/g, "_")
    .replace(/^[._-]+|[._-]+$/g, "");
  return cleaned || "stitch";
}

export function deriveStemFromInputs(inputs: string[], runSourceOrId?: string | null): string {
  if (runSourceOrId && runSourceOrId.trim()) {
    const base = runSourceOrId.trim().split(/[\\/]/).pop() || runSourceOrId.trim();
    return sanitizeStem(base);
  }
  const first = inputs[0];
  if (!first) return "stitch";
  const base = first.split(/[\\/]/).pop() || first;
  const noExt = base.replace(/\.[^/.]+$/, "");
  const withoutFrameSuffix = noExt.replace(/[_-]+(?:frame|f|snap|stitch)[_-]?\d+$/i, "");
  const trimmedIndex =
    withoutFrameSuffix !== noExt
      ? withoutFrameSuffix
      : noExt.replace(/[_-]?\d+$/, "");
  return sanitizeStem(trimmedIndex || noExt);
}

export function formatTimeMs(ms: number | null | undefined): string {
  if (typeof ms !== "number" || !Number.isFinite(ms)) return "";
  const clamped = Math.max(0, Math.round(ms));
  const totalSec = Math.floor(clamped / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  const remMs = clamped % 1000;
  const base = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  return remMs > 0 ? `${base}.${String(remMs).padStart(3, "0")}` : base;
}

/**
 * Lowest unused positive integer N for `{stem}_stitch{N}.{ext}`.
 * Matches `pipeline/src/stitch/naming.py`: if 1..5 and 7..12 exist, returns 6.
 */
export function computeLowestUnusedN(
  existingFilenames: readonly string[],
  stem: string,
  ext: "png" | "gif"
): number {
  const safeStem = sanitizeStem(stem);
  const escapedStem = safeStem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`^${escapedStem}_stitch([1-9]\\d*)\\.${ext}$`, "i");
  const used = new Set<number>();
  for (const raw of existingFilenames) {
    const base = raw.split(/[\\/]/).pop() || raw;
    const match = pattern.exec(base);
    if (match) {
      const n = Number.parseInt(match[1], 10);
      if (Number.isFinite(n) && n >= 1) used.add(n);
    }
  }
  let candidate = 1;
  while (used.has(candidate)) {
    candidate += 1;
  }
  return candidate;
}

export function formatPlannedOutputName(
  stem: string,
  mode: StitchMode,
  nextN = 1
): string {
  const safeN = Number.isFinite(nextN) && nextN >= 1 ? Math.floor(nextN) : 1;
  return `${sanitizeStem(stem)}_stitch${safeN}.${outputExtensionForMode(mode)}`;
}

/** Matches `pipeline/src/stitch/naming.py:poses_sidecar_path` (`{stem}_stitch{N}_poses.json`). */
export function posesSidecarPathForOutput(outputPath: string): string {
  return outputPath.replace(/\.[^./\\]+$/, "_poses.json");
}

export function joinOutputPath(outDir: string, filename: string): string {
  const base = (outDir.trim() || DEFAULT_STITCH_OUT_DIR_LABEL).replace(/\/+$/, "");
  return `${base}/${filename}`;
}

export function isDefaultOutDirPlaceholder(outDir: string): boolean {
  const trimmed = outDir.trim().replace(/\/+$/, "");
  return trimmed === "" || trimmed === DEFAULT_STITCH_OUT_DIR_LABEL;
}

const FORBIDDEN_ROOT_PATTERNS: readonly { pattern: RegExp; reason: string }[] = [
  {
    pattern: /(^|[\\/])downloads[\\/]data([\\/]|$)/i,
    reason: "Never write stitch outputs into ~/Downloads/Data.",
  },
  {
    pattern: /(^|[\\/])rogue-play-datasets[\\/]outfits([\\/]|$)/i,
    reason: "Never write stitch outputs into Rogue-Play-Datasets/Outfits.",
  },
  {
    pattern: /(^|[\\/])game([\\/]|$)/i,
    reason: "Never write stitch outputs into game/ (leave blank for $ROGUE_PLAY_DATA/stitch).",
  },
];

export function validateOutputDir(outDir: string): string | null {
  const trimmed = outDir.trim();
  if (isDefaultOutDirPlaceholder(trimmed)) return null;
  if (trimmed.includes("..")) {
    return "Output folder cannot contain '..' path segments.";
  }
  if (/\$[A-Za-z_][A-Za-z0-9_]*/.test(trimmed)) {
    return "Use a real folder path (or leave blank for the backend default $ROGUE_PLAY_DATA/stitch) — the stitch worker does not expand shell $VAR strings.";
  }
  const normalized = trimmed.replace(/\\/g, "/");
  for (const rule of FORBIDDEN_ROOT_PATTERNS) {
    if (rule.pattern.test(normalized)) {
      return rule.reason;
    }
  }
  return null;
}

export function looksLikeRelativeBareFilename(path: string): boolean {
  const trimmed = path.trim();
  return Boolean(trimmed) && !trimmed.startsWith("/") && !trimmed.startsWith("~") && !/^[A-Za-z]:[\\/]/.test(trimmed);
}

/**
 * Parses `#/stitch?inputs=<run-id>:<frame-ids>` (contract handoff from Extract)
 * as well as direct comma-separated paths `#/stitch?inputs=/a.png,/b.png`.
 */
export function parseStitchHash(hash: string): ParsedStitchHash {
  const raw = hash.replace(/^#\/?/, "");
  const qIndex = raw.indexOf("?");
  if (qIndex < 0) {
    return { extractRun: null, directPaths: [], mode: null };
  }
  const params = new URLSearchParams(raw.slice(qIndex + 1));
  const modeParam = params.get("mode")?.trim().toLowerCase() ?? null;
  const mode = isStitchMode(modeParam) ? modeParam : null;
  const inputsRaw = (params.get("inputs") || "").trim();
  if (!inputsRaw) {
    return { extractRun: null, directPaths: [], mode };
  }

  // Contract form: `<run-id>:<frame-ids>` where `<run-id>` has no slashes and is not a 1-char drive letter.
  const colonIdx = inputsRaw.indexOf(":");
  if (colonIdx > 1) {
    const left = inputsRaw.slice(0, colonIdx).trim();
    const right = inputsRaw.slice(colonIdx + 1).trim();
    const looksLikeRunId =
      /^[A-Za-z0-9._-]+$/.test(left) && !left.includes("/") && !left.includes("\\");
    if (looksLikeRunId) {
      const frameIds = right
        .split(",")
        .map((token) => token.trim())
        .filter((token) => token.length > 0 && token !== "*");
      return {
        extractRun: { runId: left, frameIds },
        directPaths: [],
        mode,
      };
    }
  }

  const directPaths = inputsRaw
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
  return { extractRun: null, directPaths, mode };
}

export function buildStitchJobPayload(state: StitchFormState): StitchJobParams {
  const spacing = Number.isFinite(state.spacing) ? Math.max(0, Math.round(state.spacing)) : 0;
  const gifMs = Number.isFinite(state.gifMs) ? Math.max(10, Math.round(state.gifMs)) : DEFAULT_GIF_MS;
  const outDir = isDefaultOutDirPlaceholder(state.outDir) ? null : state.outDir.trim();
  const payload: StitchJobParams = {
    inputs: state.inputs.map((item) => item.trim()).filter(Boolean),
    mode: state.mode,
    spacing,
    alignment: state.alignment,
    gif_ms: gifMs,
    pan_engine: state.panEngine,
    pan_mode: state.panMode,
    out_dir: outDir,
    stem: sanitizeStem(state.stem),
    catalog: state.catalog,
  };
  if (state.contentTier) {
    payload.content_tier = state.contentTier;
  }
  if (state.mode === "grid") {
    if (typeof state.gridRows === "number" && Number.isInteger(state.gridRows) && state.gridRows > 0) {
      payload.grid_rows = state.gridRows;
    }
    if (typeof state.gridCols === "number" && Number.isInteger(state.gridCols) && state.gridCols > 0) {
      payload.grid_cols = state.gridCols;
    }
  }
  return payload;
}

export function isTerminalJobState(state: string): boolean {
  return state === "succeeded" || state === "failed" || state === "cancelled" || state === "interrupted";
}

export function describeStitchApiError(reason: unknown, fallback: string): string {
  if (!(reason instanceof Error)) return fallback;
  const msg = reason.message;
  const lower = msg.toLowerCase();
  if (lower.includes("invalid pipeline job kind") || lower.includes("unsupported job kind")) {
    return `${msg} — restart the control server from current main (#202) to enable kind="stitch".`;
  }
  if (lower.includes("failed to fetch") || lower.includes("networkerror")) {
    return `Control server unreachable (${msg}). Start or restart the desk control server and retry.`;
  }
  return msg || fallback;
}

function normalizeExtractFrames(raw: ExtractRunFramesResponse | unknown): ExtractFrameEntry[] {
  const list = Array.isArray(raw)
    ? raw
    : raw && typeof raw === "object" && Array.isArray((raw as ExtractRunFramesResponse).frames)
      ? (raw as ExtractRunFramesResponse).frames!
      : [];
  const entries: ExtractFrameEntry[] = [];
  list.forEach((item, idx) => {
    if (typeof item === "string" && item.trim()) {
      const clean = item.trim();
      entries.push({ index: idx, path: clean, name: clean.split(/[\\/]/).pop() });
    } else if (item && typeof item === "object" && typeof (item as ExtractFrameEntry).path === "string") {
      const rec = item as ExtractFrameEntry;
      entries.push({
        id: rec.id,
        index: typeof rec.index === "number" ? rec.index : idx,
        name: rec.name || rec.path.split(/[\\/]/).pop(),
        path: rec.path,
        t_ms: typeof rec.t_ms === "number" ? rec.t_ms : null,
        mode: typeof rec.mode === "string" ? rec.mode : null,
      });
    }
  });
  return entries;
}

function toInputItem(entry: ExtractFrameEntry): StitchInputItem {
  return {
    path: entry.path,
    t_ms: entry.t_ms ?? null,
    mode: entry.mode ?? null,
    frameIndex: entry.index ?? null,
  };
}

/**
 * Resolves frame IDs from `#/stitch?inputs=<run-id>:<frame-ids>` against the real
 * `GET /extract/runs/{id}/frames` list. Handles:
 * - explicit `id` field
 * - numeric `index` field (real `#202` `control/src/desk/extract.py` shape)
 * - 1-based synthetic `f0001` IDs generated by `dashboard/src/extractApi.ts`
 * - basename or exact `path`
 */
export function selectFramesByIds(
  frames: readonly ExtractFrameEntry[],
  frameIds: readonly string[]
): StitchInputItem[] {
  if (frameIds.length === 0) {
    return frames.map(toInputItem);
  }
  const resolved: StitchInputItem[] = [];
  for (const token of frameIds) {
    let match = frames.find(
      (f) =>
        (f.id !== undefined && String(f.id) === token) ||
        (f.index !== undefined && String(f.index) === token) ||
        f.name === token ||
        f.path === token
    );
    if (!match) {
      const synthetic = SYNTHETIC_FRAME_ID_RE.exec(token);
      if (synthetic) {
        const oneBased = Number.parseInt(synthetic[1], 10);
        if (oneBased >= 1 && oneBased <= frames.length) {
          match = frames[oneBased - 1];
        }
      }
    }
    if (match) {
      resolved.push(toInputItem(match));
    }
  }
  return resolved;
}

export async function fetchExtractRunFrames(
  runId: string,
  frameIds: string[]
): Promise<LoadedExtractInputs> {
  const body = await getJson<ExtractRunFramesResponse>(
    `/extract/runs/${encodeURIComponent(runId)}/frames`
  );
  const frames = normalizeExtractFrames(body);
  const selected = selectFramesByIds(frames, frameIds);
  const state = typeof body?.state === "string" ? body.state : "unknown";
  const source = typeof body?.source === "string" ? body.source : null;
  const outDir = typeof body?.out_dir === "string" ? body.out_dir : null;

  let notice: string;
  if (frames.length === 0) {
    notice =
      state === "queued" || state === "running"
        ? `Extract run ${runId.slice(0, 8)} is still ${state} — no kept frames are in frames.jsonl yet.`
        : `Extract run ${runId.slice(0, 8)} (${state}) returned 0 kept frames.`;
  } else if (frameIds.length > 0 && selected.length === 0) {
    notice = `Extract run ${runId.slice(0, 8)} has ${frames.length} kept frames, but none matched selection (${frameIds.join(", ")}).`;
  } else {
    notice = `Loaded ${selected.length} of ${frames.length} kept frame${frames.length === 1 ? "" : "s"} from Extract run ${runId.slice(0, 8)} (${state}).`;
  }

  return {
    runId,
    state,
    source,
    outDir,
    totalFrames: frames.length,
    items: selected,
    notice,
  };
}

export async function enqueueStitchJob(payload: StitchJobParams): Promise<StitchJobRecord> {
  return postJson<StitchJobRecord>("/jobs/pipeline", {
    kind: "stitch",
    payload,
  });
}

export async function fetchStitchJob(jobId: string): Promise<StitchJobRecord> {
  return getJson<StitchJobRecord>(`/jobs/pipeline/${encodeURIComponent(jobId)}`);
}

export async function listStitchJobs(): Promise<StitchJobRecord[]> {
  const body = await getJson<{ jobs?: StitchJobRecord[] } | StitchJobRecord[]>("/jobs/pipeline");
  const rows = Array.isArray(body) ? body : body.jobs || [];
  return rows.filter((row) => row.kind === "stitch");
}

export async function cancelStitchJob(jobId: string): Promise<StitchJobRecord> {
  return postJson<StitchJobRecord>(`/jobs/pipeline/${encodeURIComponent(jobId)}/cancel`, {});
}

export async function listCatalogStitches(limit = 50): Promise<StitchCatalogRow[]> {
  try {
    const body = await getJson<{ images?: StitchCatalogRow[] }>(
      `/catalog/images?media_type=stitch&limit=${limit}`
    );
    return Array.isArray(body?.images) ? body.images : [];
  } catch {
    return [];
  }
}

function parseStitchCounter(blobPath: string, stem: string, ext: "png" | "gif"): number | null {
  const base = blobPath.split(/[\\/]/).pop() || blobPath;
  const escaped = sanitizeStem(stem).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`^${escaped}_stitch([1-9]\\d*)\\.${ext}$`, "i").exec(base);
  if (!match) return null;
  const n = Number.parseInt(match[1], 10);
  return Number.isFinite(n) && n >= 1 ? n : null;
}

/**
 * Resolves a completed stitch job's result.
 * 1. If `GET /jobs/pipeline/{id}` returned `job.result`, uses it verbatim.
 * 2. Otherwise, when `state === "succeeded"` and `catalog !== false`, attempts
 *    an exact match against real `GET /catalog/images?media_type=stitch` rows
 *    (by `ingested_by_job === job.id`, or by `{stem}_stitch{N}.{ext}` inside
 *    the job's `[started, finished]` timestamp window). Never fabricates paths.
 */
export function resolveStitchOutcome(
  job: StitchJobRecord,
  catalogRows: readonly StitchCatalogRow[]
): ResolvedStitchOutcome | null {
  if (job.result && job.result.output_path) {
    return {
      result: job.result,
      source: "job",
      expectedPosesPath: job.result.poses_path ?? null,
    };
  }
  if (job.state !== "succeeded" || job.payload?.catalog === false) {
    return null;
  }

  const payload = job.payload;
  const mode: StitchMode = isStitchMode(payload?.mode) ? payload.mode : "panorama";
  const ext = outputExtensionForMode(mode);
  const stem = sanitizeStem(payload?.stem || deriveStemFromInputs(payload?.inputs || []));

  const byJobId = catalogRows.find((row) => row.ingested_by_job === job.id && typeof row.blob_path === "string");
  let matched: StitchCatalogRow | undefined = byJobId;

  if (!matched) {
    const startMs = job.started ? Date.parse(job.started) : job.created ? Date.parse(job.created) : Number.NaN;
    const endMs = job.finished ? Date.parse(job.finished) : Number.NaN;
    matched = catalogRows.find((row) => {
      if (typeof row.blob_path !== "string") return false;
      if (parseStitchCounter(row.blob_path, stem, ext) === null) return false;
      if (!row.created_at) return false;
      const createdMs = Date.parse(row.created_at);
      if (!Number.isFinite(createdMs)) return false;
      if (Number.isFinite(startMs) && createdMs < startMs - 2000) return false;
      if (Number.isFinite(endMs) && createdMs > endMs + 10000) return false;
      return true;
    });
  }

  if (!matched || typeof matched.blob_path !== "string") {
    return null;
  }

  const n = parseStitchCounter(matched.blob_path, stem, ext) ?? 1;
  const isAspPan = mode === "panorama" && (payload?.pan_engine ?? "asp") === "asp";
  return {
    source: "catalog",
    expectedPosesPath: isAspPan ? posesSidecarPathForOutput(matched.blob_path) : null,
    result: {
      output_path: matched.blob_path,
      n,
      poses_path: null,
      catalog_row: matched,
      engine_used: mode === "panorama" ? (payload?.pan_engine ?? "asp") : null,
      mode,
      width: typeof matched.width === "number" ? matched.width : undefined,
      height: typeof matched.height === "number" ? matched.height : undefined,
      input_count: Array.isArray(payload?.inputs) ? payload.inputs.length : undefined,
    },
  };
}

/**
 * Checks whether a disk path maps to one of the 6 roots currently served by
 * `control/src/desk/media.py` (concepts, ui, clips, models, art_models, outfits).
 */
export function isInReviewMediaRoot(outputPath: string | null | undefined): boolean {
  if (!outputPath) return false;
  const normalized = outputPath.replace(/\\/g, "/");
  return (
    normalized.includes("/game/art/concepts/") ||
    normalized.includes("/game/art/ui/") ||
    normalized.includes("/temp/renders/clips/") ||
    normalized.includes("/temp/renders/models/") ||
    normalized.includes("/game/art/models/") ||
    normalized.includes("/outfit-mining/fullpass/")
  );
}

/** True when the result has ASP sidecars suitable for Stitch workspace (never OpenCV-only poses). */
export function canOpenInWorkspace(result: StitchResult | null | undefined): boolean {
  if (!result || !result.output_path) return false;
  if (result.engine_used === "opencv" && !result.match_graph_path && !result.adjustments_path) {
    return false;
  }
  return Boolean(
    result.engine_used === "asp" ||
      result.match_graph_path ||
      result.adjustments_path ||
      result.poses_path
  );
}

export function buildResultLinks(outputPath?: string | null): {
  review: string;
  inspect: string;
  catalog: string;
  dataset: string;
  jobs: string;
} {
  const reviewParams = new URLSearchParams();
  if (outputPath && isInReviewMediaRoot(outputPath)) {
    reviewParams.set("paths", outputPath);
  }
  const reviewQuery = reviewParams.toString();
  return {
    review: `#/review${reviewQuery ? `?${reviewQuery}` : ""}`,
    inspect: "#/inspect",
    catalog: "#/search",
    dataset: "#/dataset",
    jobs: "#/jobs",
  };
}
