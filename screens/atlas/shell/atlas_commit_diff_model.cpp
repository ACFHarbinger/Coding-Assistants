#include "dashboard/screens/atlas/shell/atlas_commit_diff_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_shell {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

std::optional<int> read_opt_int(const JsonValue& obj, const char* key_primary,
                                const char* key_alias = nullptr) {
  const JsonValue* v = obj.get(key_primary);
  if ((!v || v->is_null()) && key_alias) {
    v = obj.get(key_alias);
  }
  if (!v || !v->is_number()) return std::nullopt;
  return v->as_int();
}

bool read_bool_or(const JsonValue& obj, const char* key, bool fallback = false) {
  const JsonValue* v = obj.get(key);
  if (!v || !v->is_bool()) return fallback;
  if (const auto* b = std::get_if<bool>(&v->data)) return *b;
  return fallback;
}

int read_int_or(const JsonValue& obj, const char* key_primary, const char* key_alias,
                int fallback) {
  if (auto v = read_opt_int(obj, key_primary, key_alias)) return *v;
  return fallback;
}

std::string read_str_any(const JsonValue& obj, const char* k1, const char* k2 = nullptr,
                         const char* k3 = nullptr) {
  if (const JsonValue* v = obj.get(k1); v && v->is_string()) return v->as_string();
  if (k2) {
    if (const JsonValue* v = obj.get(k2); v && v->is_string()) return v->as_string();
  }
  if (k3) {
    if (const JsonValue* v = obj.get(k3); v && v->is_string()) return v->as_string();
  }
  return {};
}

DiffLineOp parse_line_op(std::string_view raw) {
  const std::string low = to_lower(trim(raw));
  if (low == "add" || low == "added" || low == "+" || low == "insert" || low == "insertion") {
    return DiffLineOp::Add;
  }
  if (low == "remove" || low == "removed" || low == "del" || low == "delete" ||
      low == "deletion" || low == "-") {
    return DiffLineOp::Remove;
  }
  if (low == "meta" || low == "\\" || low == "no_newline") {
    return DiffLineOp::Meta;
  }
  return DiffLineOp::Context;
}

std::string synthesize_hunk_header(int old_start, int old_count, int new_start, int new_count) {
  return "@@ -" + std::to_string(old_start) + "," + std::to_string(old_count) + " +" +
         std::to_string(new_start) + "," + std::to_string(new_count) + " @@";
}

}  // namespace

int CommitDiffHunk::open_source_line() const {
  for (const auto& line : lines) {
    if (line.op == DiffLineOp::Add && line.new_line.has_value() && *line.new_line > 0) {
      return *line.new_line;
    }
  }
  for (const auto& line : lines) {
    if (line.new_line.has_value() && *line.new_line > 0) {
      return *line.new_line;
    }
  }
  return new_start > 0 ? new_start : 1;
}

int CommitDiffFile::total_lines() const {
  int total = 0;
  for (const auto& h : hunks) {
    total += static_cast<int>(h.lines.size());
  }
  return total;
}

int CommitDiffFile::first_open_source_line() const {
  for (const auto& h : hunks) {
    const int ln = h.open_source_line();
    if (ln > 0) return ln;
  }
  return 1;
}

int CommitDiffPayload::total_added() const {
  int sum = 0;
  for (const auto& f : files) sum += f.added;
  return sum;
}

int CommitDiffPayload::total_removed() const {
  int sum = 0;
  for (const auto& f : files) sum += f.removed;
  return sum;
}

int CommitDiffPayload::total_diff_lines() const {
  int sum = 0;
  for (const auto& f : files) sum += f.total_lines();
  return sum;
}

bool is_valid_commit_sha(std::string_view sha) {
  const std::string s = trim(sha);
  if (s.size() < 4 || s.size() > 64) return false;
  for (unsigned char c : s) {
    if (!std::isxdigit(c)) return false;
  }
  return true;
}

std::string build_commit_diff_route(std::string_view sha) {
  if (!is_valid_commit_sha(sha)) return {};
  return "/lore/changes/" + to_lower(trim(sha)) + "/diff";
}

bool parse_commit_diff_json(std::string_view json_text, CommitDiffPayload& out,
                            std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "commit diff root must be a JSON object";
    return false;
  }

  const JsonValue* files_val = root.get("files");
  if (!files_val || !files_val->is_array()) {
    if (error_out) *error_out = "commit diff payload missing 'files' array";
    return false;
  }

  CommitDiffPayload parsed;
  parsed.commit = read_str_any(root, "commit", "sha");
  parsed.date = root.str_or("date");
  parsed.author = root.str_or("author");
  parsed.subject = root.str_or("subject");
  parsed.truncated = read_bool_or(root, "truncated", false);
  parsed.cap_bytes = read_int_or(root, "cap_bytes", "max_bytes", 0);

  for (const auto& fitem : *files_val->as_array()) {
    if (!fitem.is_object()) continue;
    CommitDiffFile file;
    file.path = read_str_any(fitem, "path", "file");
    if (file.path.empty()) continue;

    file.truncated = read_bool_or(fitem, "truncated", false);
    const auto explicit_added = read_opt_int(fitem, "added", "additions");
    const auto explicit_removed = read_opt_int(fitem, "removed", "deletions");

    int counted_added = 0;
    int counted_removed = 0;

    if (const JsonValue* hunks_val = fitem.get("hunks"); hunks_val && hunks_val->is_array()) {
      for (const auto& hitem : *hunks_val->as_array()) {
        if (!hitem.is_object()) continue;
        CommitDiffHunk hunk;
        hunk.header = hitem.str_or("header");
        hunk.old_start = read_int_or(hitem, "old_start", "oldStart", 0);
        hunk.old_count = read_int_or(hitem, "old_count", "oldCount", 0);
        hunk.new_start = read_int_or(hitem, "new_start", "newStart", 0);
        hunk.new_count = read_int_or(hitem, "new_count", "newCount", 0);
        if (hunk.header.empty()) {
          hunk.header = synthesize_hunk_header(hunk.old_start, hunk.old_count, hunk.new_start,
                                               hunk.new_count);
        }

        int cur_old = hunk.old_start > 0 ? hunk.old_start : 1;
        int cur_new = hunk.new_start > 0 ? hunk.new_start : 1;

        if (const JsonValue* lines_val = hitem.get("lines"); lines_val && lines_val->is_array()) {
          for (const auto& litem : *lines_val->as_array()) {
            CommitDiffLine dl;
            if (litem.is_object()) {
              dl.op = parse_line_op(read_str_any(litem, "op", "kind", "type"));
              dl.old_line = read_opt_int(litem, "old_line", "old");
              dl.new_line = read_opt_int(litem, "new_line", "new");
              dl.text = read_str_any(litem, "text", "content", "line");

              if (dl.op == DiffLineOp::Add) {
                if (!dl.new_line.has_value()) dl.new_line = cur_new;
                cur_new = *dl.new_line + 1;
                ++counted_added;
              } else if (dl.op == DiffLineOp::Remove) {
                if (!dl.old_line.has_value()) dl.old_line = cur_old;
                cur_old = *dl.old_line + 1;
                ++counted_removed;
              } else if (dl.op == DiffLineOp::Context) {
                if (!dl.old_line.has_value()) dl.old_line = cur_old;
                if (!dl.new_line.has_value()) dl.new_line = cur_new;
                cur_old = *dl.old_line + 1;
                cur_new = *dl.new_line + 1;
              }
            } else if (litem.is_string()) {
              const std::string& raw = litem.as_string();
              if (!raw.empty() && raw[0] == '+') {
                dl.op = DiffLineOp::Add;
                dl.new_line = cur_new++;
                dl.text = raw.substr(1);
                ++counted_added;
              } else if (!raw.empty() && raw[0] == '-') {
                dl.op = DiffLineOp::Remove;
                dl.old_line = cur_old++;
                dl.text = raw.substr(1);
                ++counted_removed;
              } else if (!raw.empty() && raw[0] == '\\') {
                dl.op = DiffLineOp::Meta;
                dl.text = raw;
              } else {
                dl.op = DiffLineOp::Context;
                dl.old_line = cur_old++;
                dl.new_line = cur_new++;
                dl.text = (!raw.empty() && raw[0] == ' ') ? raw.substr(1) : raw;
              }
            } else {
              continue;
            }
            hunk.lines.push_back(std::move(dl));
          }
        }
        file.hunks.push_back(std::move(hunk));
      }
    }

    file.added = explicit_added.value_or(counted_added);
    file.removed = explicit_removed.value_or(counted_removed);
    parsed.files.push_back(std::move(file));
  }

  out = std::move(parsed);
  return true;
}

bool should_diff_file_start_collapsed(const CommitDiffPayload& payload, size_t file_index,
                                      const DiffCollapsePolicy& policy) {
  if (file_index >= payload.files.size()) return false;
  const CommitDiffFile& f = payload.files[file_index];
  if (f.total_lines() >= policy.large_file_lines) return true;
  const bool large_multi_file =
      payload.files.size() >= policy.large_diff_file_count ||
      payload.total_diff_lines() >= policy.large_diff_total_lines;
  return large_multi_file && file_index >= 1;
}

std::string format_diff_line_prefix(DiffLineOp op) {
  switch (op) {
    case DiffLineOp::Add:
      return "+";
    case DiffLineOp::Remove:
      return "-";
    case DiffLineOp::Meta:
      return "\\";
    case DiffLineOp::Context:
      return " ";
  }
  return " ";
}

std::string format_diff_file_stats(int added, int removed) {
  if (added == 0 && removed == 0) return "0 changes";
  return "+" + std::to_string(added) + " / -" + std::to_string(removed);
}

std::string format_commit_diff_error(int http_status, std::string_view transport_error,
                                     std::string_view response_body,
                                     std::string_view sha_label) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable while fetching commit diff";
    if (!transport_error.empty()) msg += " (" + std::string(transport_error) + ")";
    return msg + ".";
  }
  std::string detail;
  if (!response_body.empty()) {
    JsonValue body;
    std::string parse_err;
    if (JsonParser(response_body).parse(body, &parse_err) && body.is_object()) {
      detail = body.str_or("error");
    }
  }
  if (http_status == 400) {
    std::string msg = "Invalid commit SHA";
    if (!sha_label.empty()) msg += " '" + std::string(sha_label) + "'";
    if (!detail.empty()) msg += ": " + detail;
    return msg;
  }
  if (http_status == 404) {
    std::string msg = "Commit diff not found (HTTP 404)";
    if (!detail.empty()) {
      msg += ": " + detail;
    } else {
      msg += " — ensure the control server includes GET /lore/changes/<sha>/diff (#316).";
    }
    return msg;
  }
  std::string msg = "Commit diff request failed (HTTP " + std::to_string(http_status) + ")";
  if (!detail.empty()) {
    msg += ": " + detail;
  } else if (!transport_error.empty()) {
    msg += ": " + std::string(transport_error);
  }
  return msg;
}

}  // namespace rp::dashboard::atlas_shell
