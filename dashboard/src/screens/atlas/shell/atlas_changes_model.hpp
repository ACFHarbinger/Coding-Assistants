#pragma once

// Qt-free data model, JSON parsers, and query/formatting helpers for the Atlas
// lore change feed (#296, consuming Mistral Cross's read-only GET /lore/changes #294).
//
// Roadmap rules:
//   - Rule 1: Consumes JSON from /lore/changes only; never reads git or edits docs.
//   - Rule 5: Unknown / missing commit metadata renders cleanly as "?".

#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_shell {

struct LoreCommitInfo {
  std::string sha;
  std::string date;     // ISO-8601 from git (%cI), e.g. "2026-11-28T16:43:37+00:00"
  std::string author;
  std::string subject;
};

struct LoreEntityLastChange {
  std::string id;
  std::string kind;  // "character" | "region" | "building" | "faction"
  std::string source_file;
  std::optional<LoreCommitInfo> last_commit;
};

struct LoreEntityChangesFeed {
  std::string head;
  std::vector<LoreEntityLastChange> entities;

  // Looks up an entity's last change by canonical id (and optional kind hint).
  const LoreEntityLastChange* find_entity(std::string_view id,
                                          std::string_view kind_hint = {}) const;
};

struct LoreChangedEntityRef {
  std::string id;
  std::string kind;  // "character" | "region" | "building" | "faction"
};

struct LoreChangeEntry {
  std::string commit;  // Full 40-char git SHA
  std::string date;    // ISO-8601
  std::string author;
  std::string subject;
  std::vector<std::string> files;
  std::vector<LoreChangedEntityRef> entities;
};

struct LoreRecentChangesFeed {
  std::string since;
  std::string head;
  std::vector<LoreChangeEntry> changes;
};

enum class SinceQueryKind {
  Revision,
  IsoDate,
};

struct SinceQueryPlan {
  SinceQueryKind kind = SinceQueryKind::Revision;
  std::string raw_input;       // Trimmed user input (e.g. "HEAD~20" or "2026-11-27")
  std::string request_since;   // Value sent as ?since=... (rev or wide rev window for dates)
  std::string date_cutoff;     // "YYYY-MM-DD" when kind == IsoDate, else empty
  std::string route;           // Ready-to-request path "/lore/changes?since=..."
};

// Parses GET /lore/changes (per-entity last-commit provenance).
bool parse_lore_entity_changes_json(std::string_view json_text, LoreEntityChangesFeed& out,
                                    std::string* error_out = nullptr);

// Parses GET /lore/changes?since=<rev> (commit-level recent lore changes).
bool parse_lore_recent_changes_json(std::string_view json_text, LoreRecentChangesFeed& out,
                                    std::string* error_out = nullptr);

// True when `raw` (trimmed) is a valid YYYY-MM-DD ISO calendar date.
bool is_iso_date_string(std::string_view raw);

// Builds a safe query plan for either a git revision (e.g. "HEAD~20", "ef02c064") or
// an ISO date ("2026-11-27"). For ISO dates, queries a wide revision window (`date_window_rev`,
// defaulting to "HEAD~200") and attaches `date_cutoff` for deterministic client-side filtering.
SinceQueryPlan build_since_query_plan(std::string_view raw_input,
                                      std::string_view date_window_rev = "HEAD~200");

// Filters recent change entries to those whose commit date >= `iso_date_yyyy_mm_dd`
// (lexicographic comparison on ISO-8601 YYYY-MM-DD prefix).
std::vector<LoreChangeEntry> filter_changes_since_date(const std::vector<LoreChangeEntry>& entries,
                                                       std::string_view iso_date_yyyy_mm_dd);

// File category buckets for the Changes tab filter (#308).
enum class ChangeFileCategory {
  All,
  LoreBible,  // docs/design/bibles/* (lore_bible.md, enemy_bible.md, etc.)
  Briefs,     // docs/design/characters/* (character/boss/elite briefs)
  WorldMap,   // game/data/world_map/world_map.json
};

struct ChangesFilterOptions {
  bool show_entityless = false;  // Default false: hide entity-less merge commits
  std::string entity_id;         // Optional canonical entity id filter (case-insensitive)
  std::string entity_kind;       // Optional kind hint ("character"|"region"|"building"|"faction")
  std::string author;            // Optional author filter (case-insensitive, trimmed)
  ChangeFileCategory file_category = ChangeFileCategory::All;
};

struct ChangesFilterResult {
  std::vector<LoreChangeEntry> entries;
  size_t total_in_window = 0;       // Commits remaining after date cutoff, before #308 filters
  size_t entityless_in_window = 0;  // Commits in date window with zero touched lore entities
  size_t hidden_entityless = 0;     // Commits hidden specifically because !show_entityless
};

// True when a commit touched zero lore entities (e.g. "Merge branch 'agent/cursor'").
bool is_entityless_change(const LoreChangeEntry& entry);

// File category classification and stable LayoutStore tokens ("all"|"lore_bible"|"briefs"|"world_map").
ChangeFileCategory classify_lore_change_file(std::string_view path);
bool change_matches_file_category(const LoreChangeEntry& entry, ChangeFileCategory category);
std::string change_file_category_id(ChangeFileCategory category);
ChangeFileCategory parse_change_file_category(std::string_view raw);
std::string change_file_category_label(ChangeFileCategory category);

// Individual filter predicates (case-insensitive, trimmed).
bool change_matches_entity(const LoreChangeEntry& entry,
                           std::string_view entity_id,
                           std::string_view entity_kind = {});
bool change_matches_author(const LoreChangeEntry& entry, std::string_view author);
bool has_active_changes_filters(const ChangesFilterOptions& opts);

// Applies optional ISO date cutoff plus #308 filters (hide entity-less, entity, author, file).
ChangesFilterResult filter_lore_changes(const std::vector<LoreChangeEntry>& entries,
                                        const ChangesFilterOptions& opts,
                                        std::string_view date_cutoff_yyyy_mm_dd = {});

// Returns sorted, case-insensitively deduplicated non-empty author names from `entries`.
std::vector<std::string> collect_distinct_authors(const std::vector<LoreChangeEntry>& entries);

// Serializes the filtered change entries back into /lore/changes?since= JSON so #303's map
// highlight consumes the exact filtered set without touching map code. When `opts.entity_id`
// is set, narrows each emitted commit's `entities` array to that entity so co-committed
// unrelated regions do not light up on the map.
std::string serialize_changes_for_map_highlight_json(
    const LoreRecentChangesFeed& feed,
    const std::vector<LoreChangeEntry>& filtered_entries,
    const ChangesFilterOptions& opts);

// Builds a compact label for #303's map Layers/legend when filters are active, e.g.
// "HEAD~20" or "HEAD~20 · Charlotte · Briefs".
std::string format_changes_highlight_label(std::string_view since_label,
                                           const ChangesFilterOptions& opts,
                                           std::string_view entity_display_label = {});

// Display formatters.
std::string format_short_sha(std::string_view sha);
std::string format_commit_date_short(std::string_view iso_date);
std::string format_last_changed_summary(const LoreCommitInfo& commit, size_t max_subject_chars = 68);
std::string format_changes_fetch_error(int http_status, std::string_view transport_error,
                                       std::string_view response_body,
                                       std::string_view since_label = {});

}  // namespace rp::dashboard::atlas_shell
