#pragma once

// Qt-free data model, JSON parser, newest-first sorter, reverse-supersedes indexer,
// and entity/date-range filter logic for the Atlas "Decisions" ledger tab (#319,
// consuming Mistral Cross's read-only GET /lore/decisions #321).
//
// Roadmap rules:
//   - Read-only: consumes JSON from /lore/decisions only; never writes markdown lore.
//   - Rule 5: Missing/undated entries render explicitly ("Canon Rule §1" / "?").

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_shell {

struct LoreDecision {
  std::optional<std::string> date;  // ISO "YYYY-MM-DD", or std::nullopt for §1 canon rules
  std::string text;                 // Cleaned display text
  std::string quote;                // Verbatim source line
  std::string file;                 // Repo-relative path
  std::string anchor;               // GitHub-style section anchor, e.g. "#1-canon-rules"
  int line = 0;                     // 1-based source line number
  std::vector<std::string> entity_ids;  // Canonical entity IDs resolved by #321
  std::vector<std::string> supersedes;  // Earlier "file:line" refs superseded by this entry

  // Derived client-side metadata (computed during parse_lore_decisions_json):
  std::vector<std::string> superseded_by;  // Later "file:line" refs that supersede this entry
  bool mentions_retired = false;           // True for retired-fiction / §1 rule-5 entries

  std::string source_key() const;
  bool is_canon_rule() const { return !date.has_value(); }
  bool has_supersedes() const { return !supersedes.empty(); }
  bool is_superseded() const { return !superseded_by.empty(); }
};

struct LoreDecisionsLedger {
  int reported_count = 0;
  std::vector<LoreDecision> decisions;  // Sorted newest-first (dated desc, then undated §1 rules)

  int dated_count() const;
  int canon_rule_count() const;
  int superseded_count() const;
};

struct DecisionsFilterOptions {
  std::string entity_id;     // Optional canonical entity id filter (case-insensitive)
  std::string date_from;     // Optional inclusive ISO "YYYY-MM-DD" start
  std::string date_to;       // Optional inclusive ISO "YYYY-MM-DD" end
  std::string search_query;  // Optional case-insensitive text/file/entity search
  bool canon_rules_only = false;  // When true, shows only undated §1 canon rules
};

// Parses GET /lore/decisions JSON, computes reverse `superseded_by` links and retired marks,
// and sorts entries newest-first (dated YYYY-MM-DD descending, undated §1 rules last,
// deterministic tie-break by file then line).
bool parse_lore_decisions_json(std::string_view json_text, LoreDecisionsLedger& out,
                               std::string* error_out = nullptr);

// Validates a "YYYY-MM-DD" calendar date string (empty is false).
bool is_valid_decision_iso_date(std::string_view raw);

// Filters a parsed ledger by entity, date range, canon-rules-only, and search query.
std::vector<LoreDecision> filter_lore_decisions(const LoreDecisionsLedger& ledger,
                                                const DecisionsFilterOptions& opts);

// True if any entity, date-range, or canon-rules-only filter is active.
bool has_active_decision_filters(const DecisionsFilterOptions& opts);

// Parses a "path/to/file.md:123" reference from `supersedes` / `superseded_by`.
bool parse_decision_source_ref(std::string_view ref, std::string& file_out, int& line_out);

// Display helpers (UTF-8 safe truncation, compact file:line label, HTTP error formatter).
std::string format_decision_excerpt(std::string_view text, size_t max_chars = 240);
std::string format_decision_source_short(std::string_view file, int line);
std::string format_decisions_fetch_error(int http_status, std::string_view transport_error,
                                         std::string_view response_body);

}  // namespace rp::dashboard::atlas_shell
