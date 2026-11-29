#pragma once

// Qt-free data model, JSON parser, scope/entity filtering, and formatting helpers for the
// Atlas Gaps tab "Docs health" sub-list (#307, consuming Codex Cross's read-only
// GET /lore/docs-links #312 and reusing the #301 /lore/concordance cache).
//
// Roadmap rules:
//   - Rule 1: Consumes JSON from /lore/docs-links only; never parses or writes markdown.
//   - Rule 5: Unknown finding kinds render cleanly without inventing canon.

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"

namespace rp::dashboard::atlas_shell {

struct DocsLinkFinding {
  std::string source;  // Repo-relative markdown file path (e.g. "docs/design/boss_voice_lines.md")
  int line = 0;        // 1-based line number
  std::string kind;    // "missing-file" | "missing-anchor" | "missing-art"
  std::string target;  // Broken link, anchor, or art path string
  bool baseline = true;
};

struct DocsLinkCounts {
  int documents = 0;
  int local_links = 0;
  int fragments = 0;
  int art_citations = 0;
  int missing_file = 0;
  int missing_anchor = 0;
  int missing_art = 0;
  int broken = 0;
  int new_count = 0;
  int baseline_count = 0;
};

struct DocsHealthReport {
  DocsLinkCounts counts;
  std::vector<DocsLinkFinding> findings;
};

struct DocsHealthFileGroup {
  std::string source;
  bool is_archive = false;
  std::vector<DocsLinkFinding> findings;  // Sorted ascending by line.
};

struct DocsHealthFilter {
  bool include_archive = false;
  std::string search_query;
  bool filter_by_files = false;
  std::vector<std::string> allowed_files;
};

struct DocsHealthView {
  std::vector<DocsHealthFileGroup> file_groups;
  size_t total_findings = 0;
  size_t new_findings = 0;
  size_t hidden_archive_findings = 0;
};

// Parses GET /lore/docs-links JSON payload (`docs_links.report()` shape).
bool parse_lore_docs_links_json(std::string_view json_text, DocsHealthReport& out,
                                std::string* error_out = nullptr);

// True for `docs/archive/...` or any path containing an `/archive/` segment.
bool is_archive_doc_path(std::string_view rel_path);

// True for `docs/design/` and `docs/planning/` (non-archive), plus archive docs when
// `include_archive` is true.
bool is_docs_health_tracked_path(std::string_view rel_path, bool include_archive);

// Collects unique sorted markdown file paths that mention `entity_id` in the cached
// #301 concordance report (across both occurrences and advisory findings).
std::vector<std::string> mentioned_files_for_entity(const LoreConcordance& concordance,
                                                    std::string_view entity_id,
                                                    std::string_view group_hint = {});

// Filters and groups broken-link findings by source file (non-archive design/planning
// first, then archive when enabled; findings inside each file sorted ascending by line).
DocsHealthView build_docs_health_view(const DocsHealthReport& report,
                                      const DocsHealthFilter& filter);

// Display helpers.
std::string format_docs_health_kind_label(std::string_view kind);
std::string format_docs_health_fetch_error(int http_status, std::string_view transport_error,
                                           std::string_view response_body);

}  // namespace rp::dashboard::atlas_shell
