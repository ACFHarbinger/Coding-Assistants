/**
 * Gallery / outputs / delete helpers for the Extract screen (parity WP-D).
 * Contract: GET /extract/outputs?dir=, POST /extract/delete, GET /extract/frame (signed urls).
 * Kept apart from extractApi.ts so the two work packages do not collide.
 */

import { controlBase, getJson, postJson } from "./api";
import type { ExtractedFrame } from "./extractApi";

export const THUMB_W = 240;

export type OutputKind = "image" | "gif" | "video" | "other";

/** A frame as the gallery sees it: the run frame plus what /extract/outputs adds. */
export interface GalleryFrame extends ExtractedFrame {
  thumb_url?: string | null;
  size?: number;
  mtime?: number;
  kind?: OutputKind;
  name?: string;
}

export interface OutputItem {
  name: string;
  path: string;
  url?: string | null;
  thumb_url?: string | null;
  size?: number;
  mtime?: number;
  t_ms?: number;
  kind?: OutputKind;
}

export interface OutputsResponse {
  dir: string;
  items: OutputItem[];
  truncated?: boolean;
}

export interface DeleteResponse {
  moved: { path: string; trash_path?: string }[];
  skipped: { path: string; reason: string }[];
  trash_dir?: string | null;
}

export function absoluteUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  if (/^(https?:|data:|blob:)/.test(url)) return url;
  return `${controlBase()}${url.startsWith("/") ? "" : "/"}${url}`;
}

/** Thumbnail url of a frame: its `thumb_url`, else the full url with `&w=240` (the signature covers path+exp only). */
export function thumbSrc(frame: GalleryFrame, width = THUMB_W): string | null {
  if (frame.thumb_url) return absoluteUrl(frame.thumb_url);
  if (!frame.url) return null;
  if (/^(data:|blob:)/.test(frame.url) || /[?&]w=\d+/.test(frame.url)) return absoluteUrl(frame.url);
  if (frame.url.includes("/extract/frame")) return absoluteUrl(`${frame.url}${frame.url.includes("?") ? "&" : "?"}w=${width}`);
  return absoluteUrl(frame.url);
}

export function fullSrc(frame: GalleryFrame): string | null {
  return absoluteUrl(frame.url);
}

export function dirOf(path: string): string {
  const idx = Math.max(path.lastIndexOf("/"), path.lastIndexOf("\\"));
  return idx > 0 ? path.slice(0, idx) : "";
}

export function baseName(path: string): string {
  return path.split(/[\\/]/).pop() || path;
}

export function inferKind(path: string): OutputKind {
  const ext = baseName(path).toLowerCase().split(".").pop() || "";
  if (ext === "gif") return "gif";
  if (["mp4", "webm", "mkv", "mov", "ogv"].includes(ext)) return "video";
  if (["png", "jpg", "jpeg", "webp", "bmp"].includes(ext)) return "image";
  return "other";
}

export async function listOutputs(dir: string): Promise<OutputsResponse> {
  const body = await getJson<Partial<OutputsResponse>>(`/extract/outputs?dir=${encodeURIComponent(dir)}`);
  return { dir: body.dir || dir, items: Array.isArray(body.items) ? body.items : [], truncated: body.truncated };
}

export function outputToFrame(item: OutputItem, index: number): GalleryFrame {
  return {
    id: item.path,
    index,
    path: item.path,
    t_ms: typeof item.t_ms === "number" ? item.t_ms : 0,
    url: item.url ?? undefined,
    thumb_url: item.thumb_url ?? null,
    size: item.size,
    mtime: item.mtime,
    kind: item.kind ?? inferKind(item.path),
    name: item.name,
  };
}

export async function deleteOutputs(paths: string[]): Promise<DeleteResponse> {
  const body = await postJson<Partial<DeleteResponse>>("/extract/delete", { paths });
  return {
    moved: Array.isArray(body.moved) ? body.moved : [],
    skipped: Array.isArray(body.skipped) ? body.skipped : [],
    trash_dir: body.trash_dir ?? null,
  };
}

/** Result of a finished export job (`output_path`), read from the job list because the queue row drops `result`. */
export async function fetchJobResult(jobId: string): Promise<Record<string, unknown> | null> {
  const body = await getJson<{ jobs?: { id: string; result?: Record<string, unknown> | null }[] } | { id: string; result?: Record<string, unknown> | null }[]>(
    "/jobs/pipeline"
  );
  const rows = Array.isArray(body) ? body : body.jobs || [];
  return rows.find((j) => j.id === jobId)?.result ?? null;
}
