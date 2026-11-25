import { getJson, postJson } from "../api";

/** Contract for the Stitch workspace routes (control/src/desk/stitch_ws.py). */

export interface WsEdge {
  src_index: number;
  dst_index: number;
  span?: number;
  source?: string;
  ncc_peak?: number | null;
  psr?: number | null;
  valid?: boolean;
  inlier?: boolean;
  residual_px?: number | null;
}

export interface WsFrame {
  index: number;
  path: string;
  enabled: boolean;
  base_tx: number;
  base_ty: number;
  base_scale: number;
  dtx: number;
  dty: number;
  dscale: number;
  note?: string;
}

export interface WorkspaceData {
  output_path: string;
  poses_path: string | null;
  match_graph_path: string | null;
  adjustments_path: string | null;
  adjustment_versions: string[];
  poses: { poses?: Array<{ tx: number; ty: number; scale: number }> } | null;
  match_graph: { summary?: Record<string, number>; edges?: WsEdge[]; nodes?: Array<{ index: number }> } | null;
  adjustments: { frames?: WsFrame[]; anchor?: number } | null;
  inputs: string[];
}

export interface SavedAdjustments {
  adjustments_path: string;
  version: number;
  output_path: string;
  disabled_edges: number[][];
  edge_disables_applied: boolean;
}

export interface RerunResult {
  output_path: string;
  n?: number;
  adjustments_path?: string;
  poses_path?: string;
  width?: number;
  height?: number;
  enabled_frames?: number;
  total_frames?: number;
}

export interface FrameEdit {
  dtx?: string;
  dty?: string;
  dscale?: string;
  enabled?: boolean;
}

export type FrameEdits = Record<number, FrameEdit>;

export function fetchWorkspace(path: string): Promise<WorkspaceData> {
  return getJson<WorkspaceData>(`/stitch/workspace?path=${encodeURIComponent(path)}`);
}

export function saveAdjustments(
  outputPath: string,
  frames: Record<number, { dtx: number; dty: number; dscale: number; enabled: boolean }>,
  disabledEdges: number[][]
): Promise<SavedAdjustments> {
  return postJson<SavedAdjustments>("/stitch/adjustments", {
    output_path: outputPath,
    adjustments: { frames, disabled_edges: disabledEdges },
  });
}

export function rerunStitch(adjustmentsPath: string): Promise<RerunResult> {
  return postJson<RerunResult>("/stitch/rerun", { adjustments_path: adjustmentsPath });
}

export const edgeKey = (e: { src_index: number; dst_index: number }) => `${e.src_index}-${e.dst_index}`;

/** An edge the solver rejected (failed NCC) or down-weighted as an outlier. */
export function isWeakEdge(e: WsEdge): boolean {
  return e.valid === false || e.inlier === false;
}

export function edgeLabel(e: WsEdge): string {
  const score = typeof e.ncc_peak === "number" ? e.ncc_peak.toFixed(2) : "–";
  const verdict = e.valid === false ? "rejected" : e.inlier === false ? "outlier" : "inlier";
  return `${score} · ${verdict}`;
}

/** Effective (edited) value of a numeric field, falling back to the sidecar value. */
export function effective(frame: WsFrame, edit: FrameEdit | undefined, field: "dtx" | "dty" | "dscale"): number {
  const raw = edit?.[field];
  if (raw === undefined) return frame[field];
  const n = Number(raw);
  return raw.trim() !== "" && Number.isFinite(n) ? n : frame[field];
}

export function effectiveEnabled(frame: WsFrame, edit: FrameEdit | undefined): boolean {
  return edit?.enabled ?? frame.enabled;
}

export function isEdited(frame: WsFrame, edit: FrameEdit | undefined): boolean {
  if (!edit) return false;
  return (
    effective(frame, edit, "dtx") !== frame.dtx ||
    effective(frame, edit, "dty") !== frame.dty ||
    effective(frame, edit, "dscale") !== frame.dscale ||
    effectiveEnabled(frame, edit) !== frame.enabled
  );
}

export const MAX_OFFSET_PX = 100_000;
export const MIN_EFFECTIVE_SCALE = 0.05;
export const MAX_EFFECTIVE_SCALE = 20.0;

export function isInvalidNumericEdit(raw: string | undefined): boolean {
  if (raw === undefined) return false;
  const trimmed = raw.trim();
  if (trimmed === "") return false;
  const n = Number(trimmed);
  return !Number.isFinite(n);
}

/** Validates per-frame edits against the control/pipeline bounds before submitting Re-run. */
export function validateFrameEdits(
  frames: readonly WsFrame[],
  edits: FrameEdits
): { errors: string[]; invalidCells: Set<string> } {
  const errors: string[] = [];
  const invalidCells = new Set<string>();
  if (frames.length === 0) return { errors, invalidCells };

  let enabledCount = 0;
  for (const frame of frames) {
    const edit = edits[frame.index];
    if (effectiveEnabled(frame, edit)) enabledCount += 1;

    for (const field of ["dtx", "dty", "dscale"] as const) {
      const raw = edit?.[field];
      if (isInvalidNumericEdit(raw)) {
        invalidCells.add(`${frame.index}:${field}`);
        errors.push(`Frame ${frame.index}: ${field} must be a valid number.`);
        continue;
      }
      const val = effective(frame, edit, field);
      if ((field === "dtx" || field === "dty") && Math.abs(val) > MAX_OFFSET_PX) {
        invalidCells.add(`${frame.index}:${field}`);
        errors.push(`Frame ${frame.index}: ${field} must stay within ±${MAX_OFFSET_PX} px.`);
      }
    }

    if (!invalidCells.has(`${frame.index}:dscale`)) {
      const totalScale = frame.base_scale + effective(frame, edit, "dscale");
      if (totalScale < MIN_EFFECTIVE_SCALE || totalScale > MAX_EFFECTIVE_SCALE) {
        invalidCells.add(`${frame.index}:dscale`);
        errors.push(
          `Frame ${frame.index}: effective scale (${totalScale.toFixed(3)}) must stay within ${MIN_EFFECTIVE_SCALE}..${MAX_EFFECTIVE_SCALE}.`
        );
      }
    }
  }

  if (enabledCount === 0) {
    errors.push("At least one frame must remain enabled.");
  }

  return { errors, invalidCells };
}

/** Review media roots (control/src/desk/media.py) -> Inspect `root:relative/path` ref, or null. */
const ROOT_MARKERS: Array<[string, string]> = [
  ["/game/art/concepts/", "concepts"],
  ["/game/art/ui/", "ui"],
  ["/temp/renders/clips/", "clips"],
  ["/temp/renders/models/", "models"],
  ["/game/art/models/", "art_models"],
  ["/outfit-mining/fullpass/", "outfits"],
];

export function reviewRef(path: string): string | null {
  const norm = path.replace(/\\/g, "/");
  for (const [marker, root] of ROOT_MARKERS) {
    const at = norm.indexOf(marker);
    if (at >= 0) {
      const rel = norm.slice(at + marker.length);
      return rel ? `${root}:${rel}` : null;
    }
  }
  return null;
}

export function inspectAbHref(before: string, after: string): string | null {
  const a = reviewRef(before);
  const b = reviewRef(after);
  if (!a || !b) return null;
  return `#/inspect?${new URLSearchParams({ a, b }).toString()}`;
}

export function workspaceHref(outputPath: string): string {
  return `#/stitch-workspace?path=${encodeURIComponent(outputPath)}`;
}

export function pathFromHash(hash: string): string {
  const q = hash.indexOf("?");
  if (q < 0) return "";
  return new URLSearchParams(hash.slice(q + 1)).get("path") || "";
}
