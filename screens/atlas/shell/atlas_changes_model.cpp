#include "dashboard/screens/atlas/shell/atlas_changes_model.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>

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

std::string url_encode_query_value(std::string_view sv) {
  std::string out;
  out.reserve(sv.size());
  for (unsigned char c : sv) {
    const bool safe = std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~' || c == '^';
    if (safe) {
      out.push_back(static_cast<char>(c));
    } else {
      char buf[4];
      std::snprintf(buf, sizeof(buf), "%%%02X", static_cast<unsigned>(c));
      out += buf;
    }
  }
  return out;
}

bool parse_commit_obj(const JsonValue* val, LoreCommitInfo& out) {
  if (!val || !val->is_object()) return false;
  out.sha = val->str_or("sha");
  if (out.sha.empty()) out.sha = val->str_or("commit");
  out.date = val->str_or("date");
  out.author = val->str_or("author");
  out.subject = val->str_or("subject");
  return !out.sha.empty() || !out.subject.empty();
}

}  // namespace

const LoreEntityLastChange* LoreEntityChangesFeed::find_entity(std::string_view id,
                                                               std::string_view kind_hint) const {
  if (id.empty()) return nullptr;
  const std::string needle = to_lower(trim(id));
  const std::string kneedle = to_lower(trim(kind_hint));

  const LoreEntityLastChange* fallback = nullptr;
  for (const auto& e : entities) {
    if (to_lower(e.id) != needle) continue;
    if (kneedle.empty() || to_lower(e.kind) == kneedle) return &e;
    if (!fallback) fallback = &e;
  }
  return fallback;
}

bool parse_lore_entity_changes_json(std::string_view json_text, LoreEntityChangesFeed& out,
                                    std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore changes root must be a JSON object";
    return false;
  }
  const auto* ents = root.get("entities");
  if (!ents || !ents->is_array()) {
    if (error_out) *error_out = "lore changes payload missing 'entities' array";
    return false;
  }

  LoreEntityChangesFeed parsed;
  parsed.head = root.str_or("head");
  for (const auto& item : *ents->as_array()) {
    if (!item.is_object()) continue;
    LoreEntityLastChange row;
    row.id = item.str_or("id");
    row.kind = item.str_or("kind");
    row.source_file = item.str_or("source_file");
    LoreCommitInfo ci;
    if (parse_commit_obj(item.get("last_commit"), ci)) {
      row.last_commit = std::move(ci);
    }
    if (!row.id.empty()) parsed.entities.push_back(std::move(row));
  }
  out = std::move(parsed);
  return true;
}

bool parse_lore_recent_changes_json(std::string_view json_text, LoreRecentChangesFeed& out,
                                    std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore recent changes root must be a JSON object";
    return false;
  }
  const auto* arr = root.get("changes");
  if (!arr || !arr->is_array()) {
    if (error_out) *error_out = "lore recent changes payload missing 'changes' array";
    return false;
  }

  LoreRecentChangesFeed parsed;
  parsed.since = root.str_or("since");
  parsed.head = root.str_or("head");
  for (const auto& item : *arr->as_array()) {
    if (!item.is_object()) continue;
    LoreChangeEntry entry;
    entry.commit = item.str_or("commit");
    if (entry.commit.empty()) entry.commit = item.str_or("sha");
    entry.date = item.str_or("date");
    entry.author = item.str_or("author");
    entry.subject = item.str_or("subject");
    if (const auto* files = item.get("files"); files && files->is_array()) {
      for (const auto& f : *files->as_array()) {
        if (f.is_string() && !f.as_string().empty()) {
          entry.files.push_back(f.as_string());
        }
      }
    }
    if (const auto* ents = item.get("entities"); ents && ents->is_array()) {
      for (const auto& ev : *ents->as_array()) {
        if (!ev.is_object()) continue;
        LoreChangedEntityRef ref;
        ref.id = ev.str_or("id");
        ref.kind = ev.str_or("kind");
        if (!ref.id.empty()) entry.entities.push_back(std::move(ref));
      }
    }
    if (!entry.commit.empty() || !entry.subject.empty()) {
      parsed.changes.push_back(std::move(entry));
    }
  }
  out = std::move(parsed);
  return true;
}

bool is_iso_date_string(std::string_view raw) {
  const std::string s = trim(raw);
  if (s.size() != 10) return false;
  if (s[4] != '-' || s[7] != '-') return false;
  for (size_t i : {0u, 1u, 2u, 3u, 5u, 6u, 8u, 9u}) {
    if (!std::isdigit(static_cast<unsigned char>(s[i]))) return false;
  }
  const int month = (s[5] - '0') * 10 + (s[6] - '0');
  const int day = (s[8] - '0') * 10 + (s[9] - '0');
  return month >= 1 && month <= 12 && day >= 1 && day <= 31;
}

SinceQueryPlan build_since_query_plan(std::string_view raw_input,
                                      std::string_view date_window_rev) {
  SinceQueryPlan plan;
  plan.raw_input = trim(raw_input);
  if (plan.raw_input.empty()) {
    plan.raw_input = "HEAD~20";
  }

  if (is_iso_date_string(plan.raw_input)) {
    plan.kind = SinceQueryKind::IsoDate;
    plan.date_cutoff = plan.raw_input;
    plan.request_since = trim(date_window_rev);
    if (plan.request_since.empty()) plan.request_since = "HEAD~200";
  } else {
    plan.kind = SinceQueryKind::Revision;
    plan.request_since = plan.raw_input;
  }
  plan.route = "/lore/changes?since=" + url_encode_query_value(plan.request_since);
  return plan;
}

std::vector<LoreChangeEntry> filter_changes_since_date(const std::vector<LoreChangeEntry>& entries,
                                                       std::string_view iso_date_yyyy_mm_dd) {
  const std::string cutoff = trim(iso_date_yyyy_mm_dd);
  if (!is_iso_date_string(cutoff)) return entries;

  std::vector<LoreChangeEntry> out;
  for (const auto& e : entries) {
    if (e.date.size() >= 10 && e.date.compare(0, 10, cutoff) >= 0) {
      out.push_back(e);
    }
  }
  return out;
}

std::string format_short_sha(std::string_view sha) {
  const std::string s = trim(sha);
  if (s.empty()) return "?";
  return s.size() > 8 ? s.substr(0, 8) : s;
}

std::string format_commit_date_short(std::string_view iso_date) {
  const std::string s = trim(iso_date);
  if (s.empty()) return "?";
  // "2026-11-28T16:43:37+00:00" -> "2026-11-28 16:43"
  if (s.size() >= 16 && (s[10] == 'T' || s[10] == ' ')) {
    return s.substr(0, 10) + " " + s.substr(11, 5);
  }
  if (s.size() >= 10) return s.substr(0, 10);
  return s;
}

std::string format_last_changed_summary(const LoreCommitInfo& commit, size_t max_subject_chars) {
  const std::string dt = format_commit_date_short(commit.date);
  const std::string author = commit.author.empty() ? "?" : commit.author;
  std::string subj = trim(commit.subject);
  if (subj.empty()) {
    subj = "?";
  } else if (max_subject_chars >= 8 && subj.size() > max_subject_chars) {
    subj = subj.substr(0, max_subject_chars - 1) + "…";
  }
  return dt + " · " + author + " — " + subj;
}

std::string format_changes_fetch_error(int http_status, std::string_view transport_error,
                                       std::string_view response_body,
                                       std::string_view since_label) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable while fetching /lore/changes";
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
    std::string msg = "Invalid revision";
    if (!since_label.empty()) msg += " '" + std::string(since_label) + "'";
    if (!detail.empty()) msg += ": " + detail;
    return msg;
  }
  std::string msg = "Lore change feed failed (HTTP " + std::to_string(http_status) + ")";
  if (!detail.empty()) {
    msg += ": " + detail;
  } else if (!transport_error.empty()) {
    msg += ": " + std::string(transport_error);
  }
  return msg;
}

}  // namespace rp::dashboard::atlas_shell
