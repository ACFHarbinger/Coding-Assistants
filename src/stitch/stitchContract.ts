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
    summary: "Arrange frames into a balanced rows x columns grid.",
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
    summary: "Order frames sequentially along a numbered strip.",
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
    label: "ASP (Anime Stitcher — default)",
    note: "Our v0 stitcher lineage; writes poses.json for Match Graph, Adjustments, Hybrid HITL, Animation Clusters & blind A/B.",
  },
  {
    id: "opencv",
    label: "OpenCV Stitcher",
    note: "OpenCV Stitcher baseline for direct side-by-side comparison against ASP.",
  },
] as const;

export const PAN_MODES: readonly { id: PanMode; label: string }[] = [
  { id: "skip", label: "Skip (default — non-adjacent overlap)" },
  { id: "adjacent", label: "Adjacent (consecutive pairs)" },
] as const;

export const DEFAULT_STITCH_OUT_DIR = "$ROGUE_PLAY_DATA/stitch";
export const DEFAULT_GIF_MS = 100;
export const DEFAULT_SPACING = 0;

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
}

export interface StitchResult {
  output_path: string;
  n: number;
  poses_path: string | null;
  catalog_row: Record<string, unknown> | null;
  engine_used?: PanEngine | string | null;
}

export interface StitchJobRecord {
  id: string;
  kind: string;
  state: string;
  payload?: StitchJobParams;
  result?: StitchResult | null;
  error?: string | null;
  progress?: number | null;
  stub?: boolean;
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
}

export interface LoadedExtractInputs {
  paths: string[];
  stub: boolean;
  notice: string;
}

const VALID_MODES = new Set<string>(STITCH_MODES.map((m) => m.id));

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
    .replace(/^_+|_+$/g, "");
  return cleaned || "stitch";
}

export function deriveStemFromInputs(inputs: string[], runId?: string | null): string {
  if (runId && runId.trim()) return sanitizeStem(runId);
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

/**
 * Lowest unused positive integer N for `{stem}_stitch{N}.{ext}`.
 * Example from contract: if 1..5 and 7..12 exist, returns 6 (never overwrites).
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

export function joinOutputPath(outDir: string, filename: string): string {
  const base = (outDir.trim() || DEFAULT_STITCH_OUT_DIR).replace(/\/+$/, "");
  return `${base}/${filename}`;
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
    reason: "Never write stitch outputs into game/ (keep outputs under $ROGUE_PLAY_DATA/stitch).",
  },
];

export function validateOutputDir(outDir: string): string | null {
  const trimmed = outDir.trim();
  if (!trimmed) return null; // empty uses backend default $ROGUE_PLAY_DATA/stitch
  if (trimmed.includes("..")) {
    return "Output folder cannot contain '..' path segments.";
  }
  const normalized = trimmed.replace(/\\/g, "/");
  for (const rule of FORBIDDEN_ROOT_PATTERNS) {
    if (rule.pattern.test(normalized)) {
      return rule.reason;
    }
  }
  return null;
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
  const trimmedOutDir = state.outDir.trim();
  return {
    inputs: state.inputs.map((item) => item.trim()).filter(Boolean),
    mode: state.mode,
    spacing,
    alignment: state.alignment,
    gif_ms: gifMs,
    pan_engine: state.panEngine,
    pan_mode: state.panMode,
    out_dir: trimmedOutDir || null,
    stem: sanitizeStem(state.stem),
    catalog: state.catalog,
  };
}

export function isTerminalJobState(state: string): boolean {
  return state === "succeeded" || state === "failed" || state === "cancelled" || state === "interrupted";
}

function isRouteUnavailableError(reason: unknown): boolean {
  if (!(reason instanceof Error)) return false;
  const msg = reason.message.toLowerCase();
  return (
    msg.includes("404") ||
    msg.includes("501") ||
    msg.includes("not found") ||
    msg.includes("unsupported job kind") ||
    msg.includes("unknown kind") ||
    msg.includes("invalid kind") ||
    msg.includes("failed to fetch") ||
    msg.includes("networkerror")
  );
}

function normalizeExtractFrames(raw: unknown): ExtractFrameEntry[] {
  const list = Array.isArray(raw)
    ? raw
    : raw && typeof raw === "object" && Array.isArray((raw as { frames?: unknown }).frames)
      ? (raw as { frames: unknown[] }).frames
      : [];
  const entries: ExtractFrameEntry[] = [];
  list.forEach((item, idx) => {
    if (typeof item === "string" && item.trim()) {
      entries.push({ index: idx, path: item.trim(), name: item.trim().split(/[\\/]/).pop() });
    } else if (item && typeof item === "object" && typeof (item as { path?: unknown }).path === "string") {
      const rec = item as ExtractFrameEntry;
      entries.push({
        id: rec.id,
        index: typeof rec.index === "number" ? rec.index : idx,
        name: rec.name || rec.path.split(/[\\/]/).pop(),
        path: rec.path,
      });
    }
  });
  return entries;
}

function selectFramesByIds(frames: ExtractFrameEntry[], frameIds: string[]): string[] {
  if (frameIds.length === 0) {
    return frames.map((f) => f.path);
  }
  const resolved: string[] = [];
  for (const token of frameIds) {
    const match = frames.find(
      (f) =>
        (f.id !== undefined && String(f.id) === token) ||
        (f.index !== undefined && String(f.index) === token) ||
        f.name === token ||
        f.path === token
    );
    if (match) resolved.push(match.path);
  }
  return resolved.length > 0 ? resolved : frames.map((f) => f.path);
}

export async function fetchExtractRunFrames(
  runId: string,
  frameIds: string[]
): Promise<LoadedExtractInputs> {
  try {
    const body = await getJson<unknown>(`/extract/runs/${encodeURIComponent(runId)}/frames`);
    const frames = normalizeExtractFrames(body);
    const paths = selectFramesByIds(frames, frameIds);
    return {
      paths,
      stub: false,
      notice: `Loaded ${paths.length} frame${paths.length === 1 ? "" : "s"} from Extract run ${runId}.`,
    };
  } catch (reason: unknown) {
    if (isRouteUnavailableError(reason)) {
      const tokens = frameIds.length > 0 ? frameIds : ["0001", "0002"];
      const paths = tokens.map((id) => {
        const clean = id.replace(/^\/+/, "");
        const filename = /\.(png|jpe?g|webp)$/i.test(clean) ? clean : `frame_${clean}.png`;
        return `$ROGUE_PLAY_DATA/extract/${runId}/${filename}`;
      });
      return {
        paths,
        stub: true,
        notice: `Extract run route pending #202 — loaded ${paths.length} stub frame path${paths.length === 1 ? "" : "s"} for ${runId}.`,
      };
    }
    throw reason;
  }
}

export function buildStubStitchResult(payload: StitchJobParams, nextN: number): StitchJobRecord {
  const filename = formatPlannedOutputName(payload.stem, payload.mode, nextN);
  const outputPath = joinOutputPath(payload.out_dir || DEFAULT_STITCH_OUT_DIR, filename);
  const posesPath =
    payload.mode === "panorama" && payload.pan_engine === "asp"
      ? outputPath.replace(/\.(png|gif)$/i, ".poses.json")
      : null;
  return {
    id: `stub-${Date.now().toString(16)}`,
    kind: "stitch",
    state: "succeeded",
    payload,
    stub: true,
    result: {
      output_path: outputPath,
      n: nextN,
      poses_path: posesPath,
      engine_used: payload.mode === "panorama" ? payload.pan_engine : null,
      catalog_row: payload.catalog
        ? {
            source: "stitch",
            mode: payload.mode,
            stem: payload.stem,
            output_path: outputPath,
            input_count: payload.inputs.length,
            stub: true,
          }
        : null,
    },
  };
}

export async function enqueueStitchJob(
  payload: StitchJobParams,
  plannedN = 1
): Promise<StitchJobRecord> {
  try {
    const created = await postJson<StitchJobRecord>("/jobs/pipeline", {
      kind: "stitch",
      payload,
    });
    return { ...created, stub: false };
  } catch (reason: unknown) {
    if (isRouteUnavailableError(reason)) {
      return buildStubStitchResult(payload, plannedN);
    }
    throw reason;
  }
}

export async function fetchStitchJob(jobId: string): Promise<StitchJobRecord> {
  return getJson<StitchJobRecord>(`/jobs/pipeline/${encodeURIComponent(jobId)}`);
}

export async function cancelStitchJob(jobId: string): Promise<StitchJobRecord> {
  return postJson<StitchJobRecord>(`/jobs/pipeline/${encodeURIComponent(jobId)}/cancel`, {});
}

export function buildResultLinks(result: StitchResult): {
  review: string;
  inspect: string;
  catalog: string;
  jobs: string;
} {
  const reviewParams = new URLSearchParams();
  if (result.output_path) reviewParams.set("paths", result.output_path);
  const reviewQuery = reviewParams.toString();
  return {
    review: `#/review${reviewQuery ? `?${reviewQuery}` : ""}`,
    inspect: "#/inspect",
    catalog: "#/search",
    jobs: "#/jobs",
  };
}
