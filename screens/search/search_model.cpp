// Qt-free core for the native dashboard Search screen (#229).
#include "search_model.hpp"

#include <algorithm>
#include <cctype>

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::search {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;

TagQueryDraft empty_query_draft() { return {}; }

std::string normalize_tag_input(const std::string& raw) {
  const auto not_space = [](unsigned char c) { return c != ' '; };
  std::string tag = raw;
  tag.erase(tag.begin(), std::find_if(tag.begin(), tag.end(), not_space));
  tag.erase(std::find_if(tag.rbegin(), tag.rend(), not_space).base(), tag.end());
  std::replace(tag.begin(), tag.end(), '_', ' ');
  return tag;
}

namespace {

JsonValue draft_to_json(const TagQueryDraft& draft) {
  JsonObject query;
  JsonArray include;
  for (const std::string& tag : draft.include) include.push_back(JsonValue(tag));
  query["include"] = JsonValue(std::move(include));
  JsonArray include_or;
  for (const std::vector<std::string>& group : draft.include_or) {
    JsonArray tags;
    for (const std::string& tag : group) tags.push_back(JsonValue(tag));
    include_or.push_back(JsonValue(std::move(tags)));
  }
  query["include_or"] = JsonValue(std::move(include_or));
  JsonArray exclude;
  for (const std::string& tag : draft.exclude) exclude.push_back(JsonValue(tag));
  query["exclude"] = JsonValue(std::move(exclude));
  if (draft.min_site_score.has_value())
    query["min_site_score"] = JsonValue(static_cast<int64_t>(*draft.min_site_score));
  else
    query["min_site_score"] = JsonValue(nullptr);
  query["rating"] = draft.rating.empty() ? JsonValue(nullptr) : JsonValue(draft.rating);
  query["source"] = draft.source.empty() ? JsonValue(nullptr) : JsonValue(draft.source);
  query["artist"] = draft.artist.empty() ? JsonValue(nullptr) : JsonValue(draft.artist);
  return JsonValue(std::move(query));
}

std::vector<std::string> string_list(const JsonValue* value) {
  std::vector<std::string> out;
  if (value != nullptr && value->is_array()) {
    for (const JsonValue& entry : *value->as_array()) {
      if (entry.is_string()) out.push_back(entry.as_string());
    }
  }
  return out;
}

std::vector<LockedChip> locked_chips(const JsonValue* value) {
  std::vector<LockedChip> out;
  if (value == nullptr || !value->is_array()) return out;
  for (const JsonValue& entry : *value->as_array()) {
    if (!entry.is_object()) continue;
    LockedChip chip;
    chip.tag = entry.find("tag") ? entry.find("tag")->as_string() : "";
    chip.badge = entry.find("badge") ? entry.find("badge")->as_string() : "";
    chip.locked = entry.find("locked") && entry.find("locked")->as_bool();
    chip.reason = entry.find("reason") ? entry.find("reason")->as_string() : "";
    chip.removable = entry.find("removable") && entry.find("removable")->as_bool();
    out.push_back(std::move(chip));
  }
  return out;
}

}  // namespace

std::string query_draft_to_json(const TagQueryDraft& draft) {
  return json_stringify(draft_to_json(draft));
}

bool query_draft_from_json(const std::string& body, TagQueryDraft& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  TagQueryDraft draft;
  draft.include = string_list(root.find("include"));
  draft.exclude = string_list(root.find("exclude"));
  if (const JsonValue* groups = root.find("include_or"); groups != nullptr && groups->is_array()) {
    for (const JsonValue& group : *groups->as_array()) {
      draft.include_or.push_back(string_list(&group));
    }
  }
  if (const JsonValue* score = root.find("min_site_score"); score != nullptr && score->is_number())
    draft.min_site_score = static_cast<int>(score->as_int());
  draft.rating = root.find("rating") ? root.find("rating")->as_string() : "";
  draft.source = root.find("source") ? root.find("source")->as_string() : "";
  draft.artist = root.find("artist") ? root.find("artist")->as_string() : "";
  out = std::move(draft);
  return true;
}

std::string build_search_payload(const std::string& source, const TagQueryDraft& draft, int limit) {
  JsonObject body;
  body["source"] = JsonValue(source);
  body["query"] = draft_to_json(draft);
  body["limit"] = JsonValue(static_cast<int64_t>(limit));
  return json_stringify(JsonValue(std::move(body)));
}

std::string build_preview_payload(const std::string& source, const TagQueryDraft& draft,
                                  const std::string& role) {
  JsonObject body;
  body["source"] = JsonValue(source);
  body["query"] = draft_to_json(draft);
  body["role"] = JsonValue(role);
  return json_stringify(JsonValue(std::move(body)));
}

bool parse_search_response(const std::string& body, SearchResponse& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  SearchResponse parsed;
  if (const JsonValue* hits = root.find("hits"); hits != nullptr && hits->is_array()) {
    for (const JsonValue& entry : *hits->as_array()) {
      if (!entry.is_object()) continue;
      SearchHit hit;
      hit.image_id = entry.find("image_id") ? entry.find("image_id")->as_string() : "";
      hit.sha256_prefix =
          entry.find("sha256_prefix") ? entry.find("sha256_prefix")->as_string() : "";
      hit.tags = string_list(entry.find("tags"));
      parsed.hits.push_back(std::move(hit));
    }
  }
  if (const JsonValue* cursor = root.find("cursor"); cursor != nullptr && cursor->is_string())
    parsed.cursor = cursor->as_string();
  if (const JsonValue* total = root.find("total_estimate"); total != nullptr && total->is_number())
    parsed.total_estimate = total->as_int();
  out = std::move(parsed);
  return true;
}

bool parse_preview_response(const std::string& body, PreviewResponse& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  PreviewResponse parsed;
  if (const JsonValue* scope = root.find("preview_scope"); scope != nullptr && scope->is_string())
    parsed.preview_scope_catalog = scope->as_string() == "catalog";
  if (const JsonValue* effective = root.find("effective");
      effective != nullptr && effective->is_object()) {
    parsed.effective.effective_exclude_tags = string_list(effective->find("effective_exclude_tags"));
    parsed.effective.effective_include_tags = string_list(effective->find("effective_include_tags"));
    parsed.effective.locked_excludes = locked_chips(effective->find("locked_excludes"));
    parsed.effective.locked_includes = locked_chips(effective->find("locked_includes"));
  }
  if (const JsonValue* compiled = root.find("compiled");
      compiled != nullptr && compiled->is_object()) {
    parsed.compiled.source = compiled->find("source") ? compiled->find("source")->as_string() : "";
    parsed.compiled.sent = compiled->find("sent") ? compiled->find("sent")->as_string() : "";
    parsed.compiled.sent_native_parts = string_list(compiled->find("sent_native_parts"));
    if (const JsonValue* clauses = compiled->find("client_side");
        clauses != nullptr && clauses->is_array()) {
      for (const JsonValue& entry : *clauses->as_array()) {
        if (!entry.is_object()) continue;
        ClientSideClause clause;
        clause.text = entry.find("text") ? entry.find("text")->as_string() : "";
        clause.badge = entry.find("badge") ? entry.find("badge")->as_string() : "";
        clause.locked = entry.find("locked") && entry.find("locked")->as_bool();
        clause.kind = entry.find("kind") ? entry.find("kind")->as_string() : "";
        parsed.compiled.client_side.push_back(std::move(clause));
      }
    }
    parsed.compiled.post_download_checks = string_list(compiled->find("post_download_checks"));
    parsed.compiled.count_upper_bound_only = compiled->find("count_upper_bound_only") &&
                                              compiled->find("count_upper_bound_only")->as_bool();
    parsed.compiled.tag_slots =
        static_cast<int>(compiled->find("tag_slots") ? compiled->find("tag_slots")->as_int() : 0);
  }
  if (const JsonValue* count = root.find("preview_count"); count != nullptr && count->is_number())
    parsed.preview_count = count->as_int();
  if (const JsonValue* stats = root.find("drop_stats"); stats != nullptr && stats->is_array()) {
    for (const JsonValue& entry : *stats->as_array()) {
      if (!entry.is_object()) continue;
      DropStat row;
      row.reason = entry.find("reason") ? entry.find("reason")->as_string() : "";
      row.count = entry.find("count") ? entry.find("count")->as_int() : 0;
      parsed.drop_stats.push_back(std::move(row));
    }
  }
  out = std::move(parsed);
  return true;
}

std::string parse_session_role(const std::string& body) {
  JsonValue root;
  if (json_parse(body, root) && root.is_object()) {
    if (const JsonValue* role = root.find("role"); role != nullptr && role->is_string()) {
      if (role->as_string() == "partner") return "partner";
    }
  }
  return "overseer";
}

}  // namespace rp::dashboard::search
