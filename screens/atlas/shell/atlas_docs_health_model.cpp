#include "dashboard/screens/atlas/shell/atlas_docs_health_model.hpp"

#include <algorithm>
#include <cctype>
#include <map>
#include <set>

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

std::string normalize_rel_path(std::string_view raw) {
  std::string s = trim(raw);
  for (char& c : s) {
    if (c == '\\') c = '/';
  }
  while (s.size() >= 2 && s[0] == '.' && s[1] == '/') {
    s.erase(0, 2);
  }
  return s;
}

bool starts_with(std::string_view s, std::string_view prefix) {
  return s.size() >= prefix.size() && s.substr(0, prefix.size()) == prefix;
}

bool contains_ci(std::string_view haystack, std::string_view lower_needle) {
  if (lower_needle.empty()) return true;
  return to_lower(haystack).find(lower_needle) != std::string::npos;
}

}  // namespace

bool parse_lore_docs_links_json(std::string_view json_text, DocsHealthReport& out,
                                std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore docs-links root must be a JSON object";
    return false;
  }

  const auto* findings_val = root.get("findings");
  if (!findings_val || !findings_val->is_array()) {
    if (error_out) *error_out = "lore docs-links payload missing 'findings' array";
    return false;
  }

  DocsHealthReport parsed;
  if (const auto* c = root.get("counts"); c && c->is_object()) {
    parsed.counts.documents = c->int_or("documents", 0);
    parsed.counts.local_links = c->int_or("local_links", 0);
    parsed.counts.fragments = c->int_or("fragments", 0);
    parsed.counts.art_citations = c->int_or("art_citations", 0);
    parsed.counts.missing_file = c->int_or("missing-file", 0);
    parsed.counts.missing_anchor = c->int_or("missing-anchor", 0);
    parsed.counts.missing_art = c->int_or("missing-art", 0);
    parsed.counts.broken = c->int_or("broken", 0);
    parsed.counts.new_count = c->int_or("new", 0);
    parsed.counts.baseline_count = c->int_or("baseline", 0);
  }

  parsed.findings.reserve(findings_val->as_array()->size());
  for (const auto& item : *findings_val->as_array()) {
    if (!item.is_object()) continue;
    DocsLinkFinding row;
    row.source = normalize_rel_path(item.str_or("source"));
    if (row.source.empty()) row.source = normalize_rel_path(item.str_or("file"));
    row.line = item.int_or("line", 0);
    row.kind = trim(item.str_or("kind"));
    row.target = item.str_or("target");
    if (const auto* bv = item.get("baseline")) {
      if (const auto* bptr = std::get_if<bool>(&bv->data)) {
        row.baseline = *bptr;
      }
    }
    if (!row.source.empty()) {
      parsed.findings.push_back(std::move(row));
    }
  }

  if (parsed.counts.broken == 0 && !parsed.findings.empty()) {
    parsed.counts.broken = static_cast<int>(parsed.findings.size());
  }

  out = std::move(parsed);
  return true;
}

bool is_archive_doc_path(std::string_view rel_path) {
  const std::string p = to_lower(normalize_rel_path(rel_path));
  return starts_with(p, "docs/archive/") || p.find("/archive/") != std::string::npos;
}

bool is_docs_health_tracked_path(std::string_view rel_path, bool include_archive) {
  const std::string p = to_lower(normalize_rel_path(rel_path));
  if (is_archive_doc_path(p)) {
    return include_archive;
  }
  return starts_with(p, "docs/design/") || starts_with(p, "docs/planning/");
}

std::vector<std::string> mentioned_files_for_entity(const LoreConcordance& concordance,
                                                    std::string_view entity_id,
                                                    std::string_view group_hint) {
  std::set<std::string> files;
  const auto mentions = collect_entity_mentions(concordance, entity_id, group_hint);
  for (const auto& fg : mentions.file_groups) {
    const std::string norm = normalize_rel_path(fg.file);
    if (!norm.empty()) files.insert(norm);
  }
  for (const auto& f : mentions.near_miss_findings) {
    const std::string norm = normalize_rel_path(f.file);
    if (!norm.empty()) files.insert(norm);
  }
  for (const auto& f : mentions.other_findings) {
    const std::string norm = normalize_rel_path(f.file);
    if (!norm.empty()) files.insert(norm);
  }
  return std::vector<std::string>(files.begin(), files.end());
}

DocsHealthView build_docs_health_view(const DocsHealthReport& report,
                                      const DocsHealthFilter& filter) {
  DocsHealthView view;
  const std::string lower_q = to_lower(trim(filter.search_query));

  std::set<std::string> allowed_lower;
  if (filter.filter_by_files) {
    for (const auto& f : filter.allowed_files) {
      const std::string norm = to_lower(normalize_rel_path(f));
      if (!norm.empty()) allowed_lower.insert(norm);
    }
  }

  auto matches_entity_and_search = [&](const DocsLinkFinding& f) -> bool {
    if (filter.filter_by_files) {
      if (allowed_lower.find(to_lower(normalize_rel_path(f.source))) == allowed_lower.end()) {
        return false;
      }
    }
    if (!lower_q.empty()) {
      const std::string kind_label = format_docs_health_kind_label(f.kind);
      if (!contains_ci(f.source, lower_q) && !contains_ci(f.target, lower_q) &&
          !contains_ci(f.kind, lower_q) && !contains_ci(kind_label, lower_q)) {
        return false;
      }
    }
    return true;
  };

  std::map<std::string, DocsHealthFileGroup> grouped;
  for (const auto& f : report.findings) {
    const bool archived = is_archive_doc_path(f.source);
    if (archived && !filter.include_archive) {
      if (matches_entity_and_search(f)) {
        ++view.hidden_archive_findings;
      }
      continue;
    }
    if (!is_docs_health_tracked_path(f.source, filter.include_archive)) {
      continue;
    }
    if (!matches_entity_and_search(f)) {
      continue;
    }

    auto& grp = grouped[f.source];
    if (grp.source.empty()) {
      grp.source = f.source;
      grp.is_archive = archived;
    }
    grp.findings.push_back(f);
    ++view.total_findings;
    if (!f.baseline) ++view.new_findings;
  }

  view.file_groups.reserve(grouped.size());
  for (auto& [path, grp] : grouped) {
    (void)path;
    std::stable_sort(grp.findings.begin(), grp.findings.end(),
                     [](const DocsLinkFinding& a, const DocsLinkFinding& b) {
                       if (a.line != b.line) return a.line < b.line;
                       return a.target < b.target;
                     });
    view.file_groups.push_back(std::move(grp));
  }

  // Keep active docs/design/ & docs/planning/ files ahead of archive files.
  std::stable_sort(view.file_groups.begin(), view.file_groups.end(),
                   [](const DocsHealthFileGroup& a, const DocsHealthFileGroup& b) {
                     if (a.is_archive != b.is_archive) return !a.is_archive;
                     return a.source < b.source;
                   });
  return view;
}

std::string format_docs_health_kind_label(std::string_view kind) {
  const std::string k = to_lower(trim(kind));
  if (k == "missing-file") return "missing file";
  if (k == "missing-anchor") return "missing anchor";
  if (k == "missing-art") return "missing art";
  if (k.empty()) return "?";
  return std::string(kind);
}

std::string format_docs_health_fetch_error(int http_status, std::string_view transport_error,
                                           std::string_view response_body) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable for /lore/docs-links";
    if (!transport_error.empty()) {
      msg += " (" + trim(transport_error) + ")";
    }
    msg += ". Start the control server or click Retry.";
    return msg;
  }
  if (http_status == 404) {
    return "HTTP 404 from /lore/docs-links (route not available on this control server yet).";
  }

  std::string detail;
  if (!response_body.empty()) {
    JsonValue parsed;
    JsonParser parser(response_body);
    if (parser.parse(parsed, nullptr) && parsed.is_object()) {
      detail = parsed.str_or("error");
      if (detail.empty()) detail = parsed.str_or("detail");
    }
    if (detail.empty()) {
      detail = trim(response_body);
      if (detail.size() > 140) detail = detail.substr(0, 140) + "…";
    }
  }
  std::string msg = "HTTP " + std::to_string(http_status) + " from /lore/docs-links";
  if (!detail.empty()) msg += ": " + detail;
  return msg;
}

}  // namespace rp::dashboard::atlas_shell
