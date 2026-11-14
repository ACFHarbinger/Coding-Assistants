/** Shapes from `catalog.db.Catalog.stats` and catalog image rows (#60, RP-15). */

export interface TagHistogramRow {
  tag: string;
  count: number;
}

export interface BlockingTagRow {
  tag: string;
  count: number;
}

export interface NumericSummary {
  min: number;
  max: number;
  mean: number;
}

export interface CatalogStats {
  route: string;
  dataset: string | null;
  images: number;
  by_review_state: Record<string, number>;
  by_content_tier: Record<string, number>;
  by_source_site: Record<string, number>;
  by_site_rating: Record<string, number>;
  by_media_type: Record<string, number>;
  tag_histogram: TagHistogramRow[];
  missing_captions: number;
  near_dup_clusters: number;
  widths: { min: number; max: number } | null;
  aesthetic_waifu_v3: NumericSummary | null;
  aesthetic_v25: NumericSummary | null;
  filter_pass_rate: number;
  blocking_tags: BlockingTagRow[];
  allowlist_as_blocker: string[];
  character_block_hits: number;
  style_artist_hits: number;
  skip_log_by_rule: Record<string, number>;
  list_version: string;
}

export interface CatalogTag {
  tag: string;
  category?: string | null;
  confidence?: number | null;
  origin?: string | null;
}

export interface AdultReview {
  state: "unreviewed" | "passed" | "failed" | string;
  by?: string;
  at?: string;
  notes?: string;
}

export interface CatalogImage {
  id: string;
  sha256: string;
  review_state: string;
  content_tier?: string | null;
  source_site?: string | null;
  caption?: string | null;
  caption_origin?: string | null;
  aesthetic_waifu_v3?: number | null;
  aesthetic_v25?: number | null;
  age_signal?: string | null;
  adult_review?: AdultReview | null;
  tags: CatalogTag[];
  width?: number | null;
  height?: number | null;
  quarantine_reason?: string;
}

export interface CatalogImagesResponse {
  route: string;
  images: CatalogImage[];
  cursor?: string | null;
  drop_stats?: { reason: string; count: number }[];
}

export interface DatasetExportResponse {
  id: string;
  name?: string;
  purpose: string;
  manifest_path?: string;
  warnings?: string[];
  gate_summary?: Record<string, unknown>;
}

export const STATS_PATH = "/catalog/stats";
export const DATASETS_PATH = "/catalog/datasets";
/** Not wired in RP-15A; desk calls it and surfaces 501/404 until broker op lands. */
export const ADULT_REVIEW_STUB = "/catalog/images";