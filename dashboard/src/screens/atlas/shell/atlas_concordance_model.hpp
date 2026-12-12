#pragma once

// Qt-free data model, JSON parser, grouping, and formatting helpers for the Atlas
// "Mentions" inspector section (#301, consuming Codex Cross's read-only GET /lore/concordance #300).
//
// Roadmap rules:
//   - Rule 1: Consumes JSON from /lore/concordance only; never parses or writes markdown.
//   - Rule 5: Missing anchor/context renders cleanly without inventing canon.

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_shell {

struct ConcordanceOccurrence {
  std::string file;
  std::string anchor;
  int line = 0;
  std::string context;
  std::string text;
};

struct ConcordanceFinding {
  std::string kind;  // "near_miss" | "alias_mismatch"
  std::string file;
  std::string anchor;
  int line = 0;
  std::string context;
  std::string text;
  std::vector<std::string> entity_ids;
  std::vector<std::string> label_ids;
};

struct ConcordanceEntity {
  std::string id;
  std::string name;
  std::string group;  // "characters" | "regions" | "factions" | "buildings"
  std::vector<std::string> aliases;
  std::vector<ConcordanceOccurrence> occurrences;
};

struct LoreConcordance {
  std::vector<ConcordanceEntity> entities;
  std::vector<ConcordanceFinding> findings;

  // Looks up an entity by canonical id (and optional group hint).
  const ConcordanceEntity* find_entity(std::string_view id,
                                       std::string_view group_hint = {}) const;
};

struct ConcordanceFileGroup {
  std::string file;
  std::vector<ConcordanceOccurrence> occurrences;  // Sorted by line ascending.
};

struct ConcordanceEntityMentions {
  std::string entity_id;
  std::string entity_name;
  std::string group;
  bool entity_found = false;
  size_t total_occurrences = 0;
  std::vector<ConcordanceFileGroup> file_groups;        // Sorted by file ascending.
  std::vector<ConcordanceFinding> near_miss_findings;   // kind == "near_miss"
  std::vector<ConcordanceFinding> other_findings;       // e.g. "alias_mismatch"
};

// Parses GET /lore/concordance JSON payload.
bool parse_lore_concordance_json(std::string_view json_text, LoreConcordance& out,
                                 std::string* error_out = nullptr);

// Collects grouped mentions + entity-scoped advisory findings for a selected entity.
// `group_hint` may be singular ("character", "region", "faction", "building") or plural
// ("characters", "regions", "factions", "buildings"), or empty.
ConcordanceEntityMentions collect_entity_mentions(const LoreConcordance& report,
                                                  std::string_view entity_id,
                                                  std::string_view group_hint = {});

// Formats a single-line, display-clean context excerpt centered around `match_text` when long.
// Read-only display transform; never alters source markdown.
std::string format_mentions_context_snippet(std::string_view raw_context,
                                            std::string_view match_text = {},
                                            size_t max_chars = 140);

// Formats the collapsible header title for the Mentions section.
std::string format_mentions_header(size_t occurrence_count, size_t warning_count, bool expanded,
                                   bool loading, bool has_error);

// Formats a human-readable error message for GET /lore/concordance failures.
std::string format_concordance_fetch_error(int http_status, std::string_view transport_error,
                                           std::string_view response_body);

// Extracts the basename for compact file-group controls (e.g. "lore_bible.md").
std::string concordance_file_basename(std::string_view rel_path);

}  // namespace rp::dashboard::atlas_shell
