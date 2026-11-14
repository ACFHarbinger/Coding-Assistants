import { postJson } from "./api";
import type { QueryPreviewRequest, QueryPreviewResponse } from "./pipelineQueryTypes";

export const PREVIEW_PATH = "/pipeline/query/preview";
export const CATALOG_SEARCH_PATH = "/catalog/search";

export async function previewQuery(req: QueryPreviewRequest): Promise<QueryPreviewResponse> {
  // No fabricated fallback: when the desk is unreachable, auth fails, or the
  // route errors, the caller shows an unavailable state. Invented counts and
  // drop stats must never present as the effective policy (review P2, #159).
  return postJson<QueryPreviewResponse>(PREVIEW_PATH, req);
}
