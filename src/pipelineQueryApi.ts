import { postJson } from "./api";
import type { QueryPreviewRequest, QueryPreviewResponse, TagQueryDraft } from "./pipelineQueryTypes";

export const PREVIEW_PATH = "/pipeline/query/preview";
export const CATALOG_SEARCH_PATH = "/catalog/search";

export async function previewQuery(req: QueryPreviewRequest): Promise<QueryPreviewResponse> {
  // No fabricated fallback: when the desk is unreachable, auth fails, or the
  // route errors, the caller shows an unavailable state. Invented counts and
  // drop stats must never present as the effective policy (review P2, #159).
  return postJson<QueryPreviewResponse>(PREVIEW_PATH, req);
}

export function emptyQueryDraft(): TagQueryDraft {
  return {
    include: [],
    include_or: [],
    exclude: [],
    min_site_score: null,
    rating: null,
    source: null,
    artist: null,
  };
}

const PRESET_STORAGE_KEY = "rp.query.presets";

type QueryPreset = { id: string; label: string; query: TagQueryDraft; source: string };

export function loadPresetsFromStorage(): QueryPreset[] {
  try {
    const raw = window.localStorage.getItem(PRESET_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed) ? (parsed as QueryPreset[]) : [];
  } catch {
    return [];
  }
}

export function savePresetsToStorage(presets: QueryPreset[]): void {
  window.localStorage.setItem(PRESET_STORAGE_KEY, JSON.stringify(presets));
}
