/** Shapes aligned with `rogue_play_pipeline.crawl.query` (#154). */

export type DeskRole = "owner" | "partner";

export type ChipBadge = "age" | "style-artist" | "character" | "job";

export interface TagQueryDraft {
  include: string[];
  include_or: string[][];
  exclude: string[];
  min_site_score: number | null;
  rating: string | null;
  source: string | null;
  artist: string | null;
}

export interface LockedChip {
  tag: string;
  badge: ChipBadge;
  locked: boolean;
  reason: string;
  removable: boolean;
}

export interface ClientSideClause {
  text: string;
  badge: string;
  locked: boolean;
  kind: "include" | "include_or" | "exclude" | "metatag";
}

export interface CompiledQuery {
  source: string;
  sent: string;
  sent_native_parts: string[];
  client_side: ClientSideClause[];
  post_download_checks: string[];
  count_upper_bound_only: boolean;
  tag_slots: number;
}

export interface EffectiveQueryPayload {
  transient: TagQueryDraft;
  locked_excludes: LockedChip[];
  locked_includes: LockedChip[];
  effective_exclude_tags: string[];
  effective_include_tags: string[];
}

export interface DropStatRow {
  reason: string;
  count: number;
}

export interface QueryPreviewResponse {
  preview_scope?: "catalog";
  effective: EffectiveQueryPayload;
  compiled: CompiledQuery;
  preview_count: number;
  drop_stats: DropStatRow[];
}

export interface QueryPreset {
  id: string;
  label: string;
  query: TagQueryDraft;
  source: string;
}

export interface QueryPreviewRequest {
  source: string;
  query: TagQueryDraft;
  style_filter: boolean;
  role: DeskRole;
}