#pragma once

// Qt-free data model, JSON parser, SHA validator, collapse policy, and formatters
// for the Atlas commit diff preview (#314, consuming Mistral Cross's read-only
// GET /lore/changes/<sha>/diff #316).
//
// Roadmap rules:
//   - Read-only: consumes JSON from /lore/changes/<sha>/diff only; never reads git
//     or writes markdown lore.
//   - Rule 5: Unknown / missing commit metadata renders cleanly as "?".

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_shell {

enum class DiffLineOp {
  Context,
  Add,
  Remove,
  Meta,  // e.g. "\ No newline at end of file"
};

struct CommitDiffLine {
  DiffLineOp op = DiffLineOp::Context;
  std::optional<int> old_line;
  std::optional<int> new_line;
  std::string text;  // Line text without the leading '+', '-', or ' ' marker
};

struct CommitDiffHunk {
  std::string header;  // e.g. "@@ -42,4 +42,7 @@ ## 4.2 Quicksilver Gallery"
  int old_start = 0;
  int old_count = 0;
  int new_start = 0;
  int new_count = 0;
  std::vector<CommitDiffLine> lines;

  // Returns the best new-file line number to jump to via read-only Open Source:
  // prefers the first added line's new_line, then the first line with a new_line,
  // else new_start (clamped to >= 1).
  int open_source_line() const;
};

struct CommitDiffFile {
  std::string path;
  int added = 0;
  int removed = 0;
  bool truncated = false;
  std::vector<CommitDiffHunk> hunks;

  int total_lines() const;
  int first_open_source_line() const;
};

struct CommitDiffPayload {
  std::string commit;
  std::string date;
  std::string author;
  std::string subject;
  bool truncated = false;
  int cap_bytes = 0;
  std::vector<CommitDiffFile> files;

  int total_added() const;
  int total_removed() const;
  int total_diff_lines() const;
  bool empty() const { return files.empty(); }
};

struct DiffCollapsePolicy {
  int large_file_lines = 40;      // Any single file with >= 40 lines starts collapsed
  int large_diff_total_lines = 80;  // Commits with >= 80 total diff lines collapse subsequent files
  size_t large_diff_file_count = 4;  // Commits touching >= 4 files collapse subsequent files
};

// Strict client-side hex SHA validation (4..64 hex chars; rejects traversal/query chars).
bool is_valid_commit_sha(std::string_view sha);

// Builds "/lore/changes/<lowercase_hex_sha>/diff", or empty string if `sha` is invalid.
std::string build_commit_diff_route(std::string_view sha);

// Parses GET /lore/changes/<sha>/diff JSON payload.
// Accepts canonical fields plus common aliases (sha/commit, file/path, additions/deletions,
// op/kind/type, old_line/old, new_line/new, text/content/line, or raw unified-diff strings).
bool parse_commit_diff_json(std::string_view json_text, CommitDiffPayload& out,
                            std::string* error_out = nullptr);

// Determines whether file `file_index` should start collapsed in the preview dialog
// so large diffs stay scannable without overwhelming the viewport.
bool should_diff_file_start_collapsed(const CommitDiffPayload& payload, size_t file_index,
                                      const DiffCollapsePolicy& policy = {});

// Display formatters.
std::string format_diff_line_prefix(DiffLineOp op);
std::string format_diff_file_stats(int added, int removed);
std::string format_commit_diff_error(int http_status, std::string_view transport_error,
                                     std::string_view response_body,
                                     std::string_view sha_label = {});

}  // namespace rp::dashboard::atlas_shell
