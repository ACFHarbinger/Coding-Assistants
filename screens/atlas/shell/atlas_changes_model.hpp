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

// Display formatters.
std::string format_short_sha(std::string_view sha);
std::string format_commit_date_short(std::string_view iso_date);
std::string format_last_changed_summary(const LoreCommitInfo& commit, size_t max_subject_chars = 68);
std::string format_changes_fetch_error(int http_status, std::string_view transport_error,
                                       std::string_view response_body,
                                       std::string_view since_label = {});

}  // namespace rp::dashboard::atlas_shell
