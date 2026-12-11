#pragma once

// Qt-free data model, JSON parser, age calculator, and entity lookup helpers
// for the Atlas open-questions view (#302, consuming Kimi Cross's read-only
// GET /lore/open-questions #299).
//
// Roadmap rules:
//   - Rule 1: Consumes JSON from /lore/open-questions only; never parses or writes markdown.
//   - Rule 5: Unknown / unaged timestamps render cleanly as "?".

#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_shell {

struct OpenQuestionAge {
  std::string commit;   // Short 8-char git SHA introducing the line
  std::string date;     // ISO-8601 timestamp (e.g. "2026-11-07T10:00:53Z")
  std::string subject;  // Commit subject
};

struct OpenQuestionEntry {
  std::string file;                  // Repo-relative file path (empty for unattributed lint)
  int line = 0;                      // 1-based line number (0 = unspecified / lint gap)
  std::string anchor;                // Section anchor or enclosing JSON id
  std::string quote;                 // Line excerpt (up to 140 chars)
  std::vector<std::string> markers;  // todo-overseer | hypothesis | open | question-mark | lint-gap
  std::string source;                // "doc" | "json" | "lint"
  std::optional<OpenQuestionAge> age;
};

struct OpenQuestionGroup {
  std::string id;      // Canonical id ("charlotte"), shared ("nyxara+vaelen"), or "char:<Name>"
  std::string label;   // Human-readable group title
  std::string oldest;  // Earliest ISO-8601 date among aged questions, or empty when unaged
  std::vector<OpenQuestionEntry> questions;
};

struct OpenQuestionsReport {
  std::string head;
  int files_scanned = 0;
  int total_questions = 0;
  int aged_questions = 0;
  int lint_gaps = 0;
  bool lint_ok = true;
  std::string lint_error;
  std::vector<OpenQuestionGroup> groups;
};

struct EntityOpenQuestionsSummary {
  int count = 0;
  std::string oldest_date;  // ISO-8601 date of oldest aged question, or empty
  std::string group_id;     // Matching OpenQuestionGroup::id when found
  std::string group_label;
};

// Parses GET /lore/open-questions JSON payload and guarantees oldest-first ordering
// (unaged groups and unaged lint-gap rows sorted last).
bool parse_lore_open_questions_json(std::string_view json_text, OpenQuestionsReport& out,
                                    std::string* error_out = nullptr);

// Splits a shared-brief group id ("nyxara+vaelen") into its member ids.
// Returns empty vector for non-entity doc/char groups.
std::vector<std::string> split_group_member_ids(std::string_view group_id);

// Extracts the display name from a "char:<Name>" unbriefed lint group id (empty otherwise).
std::string unbriefed_char_group_name(std::string_view group_id);

// True if `group` owns/belongs to the given canonical entity id or display name.
bool open_question_group_matches_entity(const OpenQuestionGroup& group, std::string_view entity_id,
                                        std::string_view display_name = {});

// Summarizes open questions for a selected Atlas entity (character, region, faction, or building).
EntityOpenQuestionsSummary summarize_entity_open_questions(const OpenQuestionsReport& report,
                                                           std::string_view entity_id,
                                                           std::string_view display_name = {},
                                                           std::string_view kind_hint = {});

// Exact whole-day difference (ref_iso - older_iso) using civil calendar math.
// Accepts "YYYY-MM-DD" or full ISO-8601 timestamps. Clamps negative diffs to 0.
std::optional<int> days_between_iso_dates(std::string_view older_iso, std::string_view ref_iso);

// Formats an age in days: "17 days", "1 day", "0 days", or "?" when unaged/invalid.
std::string format_question_age(std::string_view iso_date, std::string_view ref_iso);

// Formats the Inspector summary line:
//   - N > 0, aged:   "Open questions: 5 (oldest 22 days)"
//   - N > 0, unaged: "Open questions: 2 (oldest ?)"
//   - N == 0:        "Open questions: 0"
std::string format_inspector_open_questions_summary(const EntityOpenQuestionsSummary& summary,
                                                    std::string_view ref_iso);

// Human-friendly badge label for a marker token.
std::string format_marker_label(std::string_view marker);

// Formats a user-facing error message from HTTP status + transport error + body.
std::string format_open_questions_fetch_error(int http_status, std::string_view transport_error,
                                              std::string_view response_body);

}  // namespace rp::dashboard::atlas_shell
