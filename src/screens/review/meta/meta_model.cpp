// Qt-free C++17 core for the Review MetaPanel (#224). See meta_model.hpp.
#include "meta_model.hpp"

#include <algorithm>
#include <cctype>
#include <set>
#include <sstream>

#include "screens/review/review_model.hpp"  // url_encode

namespace rp::dashboard::review::meta {

namespace {

std::string trim(const std::string& raw) {
  size_t first = 0;
  while (first < raw.size() && std::isspace(static_cast<unsigned char>(raw[first]))) first++;
  size_t last = raw.size();
  while (last > first && std::isspace(static_cast<unsigned char>(raw[last - 1]))) last--;
  return raw.substr(first, last - first);
}

std::string collapse_ws(std::string value) {
  std::string out;
  bool space = false;
  for (char c : value) {
    if (std::isspace(static_cast<unsigned char>(c))) {
      space = !out.empty();
    } else {
      if (space) out += ' ';
      space = false;
      out += c;
    }
  }
  return out;
}

std::string lower(std::string value) {
  std::transform(value.begin(), value.end(), value.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return value;
}

std::vector<std::string> string_list(const JsonValue& raw) {
  std::vector<std::string> out;
  if (!raw.is_array()) return out;
  for (const JsonValue& item : raw.array) {
    if (item.is_string() && !item.str.empty()) out.push_back(item.str);
  }
  return out;
}

JsonValue to_json_array(const std::vector<std::string>& values) {
  JsonValue arr = JsonValue::make_array();
  for (const std::string& value : values) arr.array.push_back(JsonValue::make_string(value));
  return arr;
}

JsonValue values_to_json(const MetaValues& values) {
  JsonValue obj = JsonValue::make_object();
  obj.object["characters"] = to_json_array(values.characters);
  obj.object["series"] = JsonValue::make_string(values.series);
  obj.object["concepts"] = to_json_array(values.concepts);
  obj.object["tags"] = to_json_array(values.tags);
  obj.object["labels"] = to_json_array(values.labels);
  obj.object["tier"] = JsonValue::make_string(values.tier);
  obj.object["note"] = JsonValue::make_string(values.note);
  return obj;
}

MetaValues values_from_json(const JsonValue& raw) {
  MetaValues out;
  if (!raw.is_object()) return out;
  out.characters = string_list(raw.at("characters"));
  out.series = raw.at("series").as_string();
  out.concepts = string_list(raw.at("concepts"));
  out.tags = string_list(raw.at("tags"));
  out.labels = string_list(raw.at("labels"));
  out.tier = raw.at("tier").as_string();
  out.note = raw.at("note").as_string();
  return out;
}

std::optional<std::string> opt_string(const JsonValue& v) {
  if (!v.is_string() || v.str.empty()) return std::nullopt;
  return v.str;
}

MetaInfo info_from_json(const JsonValue& raw) {
  MetaInfo info;
  if (!raw.is_object()) return info;
  info.curated_id = opt_string(raw.at("curated_id"));
  info.batch = opt_string(raw.at("batch"));
  info.status = opt_string(raw.at("status"));
  info.caption = raw.at("caption").as_string();
  info.garments = string_list(raw.at("garments"));
  info.warnings = string_list(raw.at("warnings"));
  info.school_flag = raw.at("school_flag").as_bool();
  info.school_tags = string_list(raw.at("school_tags"));
  info.vlm_tier = opt_string(raw.at("vlm_tier"));
  info.agent_tier = opt_string(raw.at("agent_tier"));
  info.allowed_target_tiers = string_list(raw.at("allowed_target_tiers"));
  info.source = raw.at("source").as_string();
  return info;
}

JsonValue json_opt_string(const std::optional<std::string>& value) {
  return value.has_value() ? JsonValue::make_string(*value) : JsonValue();
}

}  // namespace

const std::vector<MetaField>& all_fields() {
  static const std::vector<MetaField> fields = {MetaField::Characters, MetaField::Series, MetaField::Concepts,
                                                MetaField::Tags,       MetaField::Labels, MetaField::Tier,
                                                MetaField::Note};
  return fields;
}

std::string field_id(MetaField field) {
  switch (field) {
    case MetaField::Characters: return "characters";
    case MetaField::Series: return "series";
    case MetaField::Concepts: return "concepts";
    case MetaField::Tags: return "tags";
    case MetaField::Labels: return "labels";
    case MetaField::Tier: return "tier";
    case MetaField::Note: return "note";
  }
  return "";
}

std::optional<MetaField> parse_field(const std::string& id) {
  for (MetaField field : all_fields()) {
    if (field_id(field) == id) return field;
  }
  return std::nullopt;
}

std::string field_label(MetaField field) {
  switch (field) {
    case MetaField::Characters: return "Characters";
    case MetaField::Series: return "Series / franchise";
    case MetaField::Concepts: return "Outfit concepts";
    case MetaField::Tags: return "Tags";
    case MetaField::Labels: return "Labels";
    case MetaField::Tier: return "Tier";
    case MetaField::Note: return "Note";
  }
  return "";
}

bool is_list_field(MetaField field) {
  return field == MetaField::Characters || field == MetaField::Concepts || field == MetaField::Tags ||
         field == MetaField::Labels;
}

MetaValues normalize_values(const JsonValue& raw) { return values_from_json(raw); }

std::vector<std::string> list_value(const MetaValues& values, MetaField field) {
  switch (field) {
    case MetaField::Characters: return values.characters;
    case MetaField::Concepts: return values.concepts;
    case MetaField::Tags: return values.tags;
    case MetaField::Labels: return values.labels;
    case MetaField::Series:
    case MetaField::Tier:
    case MetaField::Note: return {};
  }
  return {};
}

std::string text_value(const MetaValues& values, MetaField field) {
  switch (field) {
    case MetaField::Series: return values.series;
    case MetaField::Tier: return values.tier;
    case MetaField::Note: return values.note;
    case MetaField::Characters:
    case MetaField::Concepts:
    case MetaField::Tags:
    case MetaField::Labels: return "";
  }
  return "";
}

std::vector<std::string> add_chip(const std::vector<std::string>& list, const std::string& raw) {
  std::vector<std::string> next = list;
  std::stringstream ss(raw);
  std::string part;
  while (std::getline(ss, part, ',')) {
    std::string value = collapse_ws(trim(part));
    if (value.empty()) continue;
    bool exists = false;
    for (const std::string& have : next) {
      if (lower(have) == lower(value)) {
        exists = true;
        break;
      }
    }
    if (!exists) next.push_back(value);
  }
  return next;
}

bool is_valid_tier(const std::string& tier) { return tier.empty() || tier == "T0" || tier == "T1" || tier == "T2"; }

bool parse_meta_view(const std::string& body, MetaView& out, std::string* error) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) {
    if (error) *error = "could not parse metadata";
    return false;
  }
  out.auto_values = values_from_json(root.at("auto"));
  const JsonValue& manual = root.at("manual");
  if (manual.is_object()) out.manual = values_from_json(manual);
  out.manual_fields.clear();
  const JsonValue& fields = root.at("manual_fields");
  if (fields.is_array()) {
    for (const JsonValue& item : fields.array) {
      if (auto field = parse_field(item.as_string())) out.manual_fields.push_back(*field);
    }
  }
  // "effective || auto" in MetaPanel.tsx: an absent effective falls back to
  // auto, but an empty-yet-present effective (overseer cleared the values) wins.
  out.effective = root.has("effective") ? values_from_json(root.at("effective")) : out.auto_values;
  out.info = info_from_json(root.at("info"));
  const JsonValue& sync = root.at("sync");
  if (sync.is_object()) {
    out.sync_status = sync.at("status").as_string();
    out.sync_overrides = static_cast<int>(sync.at("overrides").as_number());
  }
  return true;
}

bool parse_suggestions(const std::string& body, Suggestions& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  out.characters = string_list(root.at("characters"));
  out.series = string_list(root.at("series"));
  out.concepts = string_list(root.at("concepts"));
  out.tags = string_list(root.at("tags"));
  out.labels = string_list(root.at("labels"));
  return true;
}

MetaForm form_from_view(const MetaView& view) {
  MetaForm form;
  // parse_meta_view already resolved the web's "effective || auto" fallback.
  form.values = view.effective;
  form.manual = view.manual_fields;
  return form;
}

void set_text_field(MetaForm& form, MetaField field, const std::string& value) {
  switch (field) {
    case MetaField::Series: form.values.series = value; break;
    case MetaField::Tier: form.values.tier = is_valid_tier(value) ? value : ""; break;
    case MetaField::Note: form.values.note = value; break;
    case MetaField::Characters:
    case MetaField::Concepts:
    case MetaField::Tags:
    case MetaField::Labels: return;
  }
  if (!is_manual(form, field)) form.manual.push_back(field);
}

void set_list_field(MetaForm& form, MetaField field, const std::vector<std::string>& value) {
  switch (field) {
    case MetaField::Characters: form.values.characters = value; break;
    case MetaField::Concepts: form.values.concepts = value; break;
    case MetaField::Tags: form.values.tags = value; break;
    case MetaField::Labels: form.values.labels = value; break;
    case MetaField::Series:
    case MetaField::Tier:
    case MetaField::Note: return;
  }
  if (!is_manual(form, field)) form.manual.push_back(field);
}

void set_pending(MetaForm& form, MetaField field, const std::string& text) { form.pending[field] = text; }

bool commit_pending(MetaForm& form, MetaField field) {
  const auto it = form.pending.find(field);
  if (it == form.pending.end() || trim(it->second).empty()) return false;
  set_list_field(form, field, add_chip(list_value(form.values, field), it->second));
  form.pending.erase(it);
  return true;
}

bool remove_chip(MetaForm& form, MetaField field, const std::string& value) {
  std::vector<std::string> next;
  bool removed = false;
  for (const std::string& item : list_value(form.values, field)) {
    if (item == value && !removed) {
      removed = true;
      continue;
    }
    next.push_back(item);
  }
  if (removed) set_list_field(form, field, next);
  return removed;
}

void reset_field(MetaForm& form, MetaField field, const MetaValues& auto_values) {
  // Assignment only: resetting must drop the manual mark, not add one.
  if (is_list_field(field)) {
    switch (field) {
      case MetaField::Characters: form.values.characters = list_value(auto_values, field); break;
      case MetaField::Concepts: form.values.concepts = list_value(auto_values, field); break;
      case MetaField::Tags: form.values.tags = list_value(auto_values, field); break;
      case MetaField::Labels: form.values.labels = list_value(auto_values, field); break;
      default: break;
    }
    form.pending.erase(field);
  } else {
    switch (field) {
      case MetaField::Series: form.values.series = text_value(auto_values, field); break;
      case MetaField::Tier: form.values.tier = text_value(auto_values, field); break;
      case MetaField::Note: form.values.note = text_value(auto_values, field); break;
      default: break;
    }
  }
  form.manual.erase(std::remove(form.manual.begin(), form.manual.end(), field), form.manual.end());
}

bool is_manual(const MetaForm& form, MetaField field) {
  return std::find(form.manual.begin(), form.manual.end(), field) != form.manual.end();
}

void flush_pending(MetaForm& form) {
  for (MetaField field : all_fields()) {
    if (is_list_field(field)) commit_pending(form, field);
  }
}

JsonValue overrides_json(const MetaForm& form) {
  JsonValue obj = JsonValue::make_object();
  for (MetaField field : form.manual) {
    if (is_list_field(field)) {
      obj.object[field_id(field)] = to_json_array(list_value(form.values, field));
    } else {
      obj.object[field_id(field)] = JsonValue::make_string(text_value(form.values, field));
    }
  }
  return obj;
}

std::string draft_key(const std::string& root, const std::string& path,
                      const std::optional<std::string>& worktree) {
  return "rp.dashboard.mediaMeta." + root + "::" + (worktree.has_value() ? *worktree : "") + "::" + path;
}

std::string form_draft_json(const MetaForm& form) {
  JsonValue obj = JsonValue::make_object();
  obj.object["values"] = values_to_json(form.values);
  JsonValue manual = JsonValue::make_array();
  for (MetaField field : form.manual) manual.array.push_back(JsonValue::make_string(field_id(field)));
  obj.object["manual"] = manual;
  JsonValue pending = JsonValue::make_object();
  for (const auto& [field, text] : form.pending) {
    pending.object[field_id(field)] = JsonValue::make_string(text);
  }
  obj.object["pending"] = pending;
  return json_stringify(obj);
}

bool form_from_draft_json(const std::string& body, MetaForm& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue& values = root.at("values");
  if (!values.is_object()) return false;
  const JsonValue& manual = root.at("manual");
  if (!manual.is_array()) return false;
  out.values = normalize_values(values);
  out.manual.clear();
  for (const JsonValue& item : manual.array) {
    if (auto field = parse_field(item.as_string())) out.manual.push_back(*field);
  }
  out.pending.clear();
  const JsonValue& pending = root.at("pending");
  if (pending.is_object()) {
    for (const auto& [id, value] : pending.object) {
      if (auto field = parse_field(id); field && is_list_field(*field) && value.is_string()) {
        out.pending[*field] = value.str;
      }
    }
  }
  return true;
}

std::string meta_get_url(const std::string& root, const std::string& path,
                         const std::optional<std::string>& worktree) {
  std::string url = "/media/meta?root=" + url_encode(root) + "&path=" + url_encode(path);
  if (worktree.has_value()) url += "&worktree=" + url_encode(*worktree);
  return url;
}

std::string meta_suggest_url() { return "/media/meta/suggest"; }

std::string meta_save_request_json(const std::string& root, const std::string& path,
                                   const std::optional<std::string>& worktree, const MetaForm& form) {
  JsonValue body = JsonValue::make_object();
  body.object["root"] = JsonValue::make_string(root);
  body.object["path"] = JsonValue::make_string(path);
  body.object["worktree"] = json_opt_string(worktree);
  body.object["overrides"] = overrides_json(form);
  return json_stringify(body);
}

std::string sync_status_text(const std::string& status) {
  if (status == "synced") return "synced to the curated index";
  if (status == "exported-no-script") return "exported; curated sync script not found";
  if (status == "sync-failed") return "saved, but the curated index sync failed";
  if (status == "skipped") return "not part of the curated index";
  return status;
}

}  // namespace rp::dashboard::review::meta
