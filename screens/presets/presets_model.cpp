// Qt-free core for the native dashboard Presets screen (#229).
#include "presets_model.hpp"

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::presets {

using rp::dashboard::json_util::JsonValue;
using rp::dashboard::json_util::json_parse;

bool parse_presets_json(const std::string& body, std::vector<Preset>& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* presets = root.find("presets");
  if (presets == nullptr || !presets->is_array()) return false;
  std::vector<Preset> parsed;
  for (const JsonValue& entry : *presets->as_array()) {
    if (!entry.is_object()) continue;
    const JsonValue* name = entry.find("name");
    if (name == nullptr || !name->is_string()) continue;
    Preset preset;
    preset.name = name->as_string();
    preset.role = entry.find("role") ? entry.find("role")->as_string() : "";
    preset.files_present = entry.find("files_present") && entry.find("files_present")->as_bool();
    preset.ctx_size = entry.find("ctx_size") ? entry.find("ctx_size")->as_string() : "";
    preset.tensor_split = entry.find("tensor_split") ? entry.find("tensor_split")->as_string() : "";
    parsed.push_back(std::move(preset));
  }
  out = std::move(parsed);
  return true;
}

bool parse_bible_json(const std::string& body, Bible& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  Bible parsed;
  if (const JsonValue* tier = root.find("tier"); tier != nullptr && tier->is_string())
    parsed.tier = tier->as_string();
  if (const JsonValue* rules = root.find("rules"); rules != nullptr && rules->is_array()) {
    for (const JsonValue& rule : *rules->as_array()) {
      if (rule.is_string()) parsed.rules.push_back(rule.as_string());
    }
  }
  out = std::move(parsed);
  return true;
}

}  // namespace rp::dashboard::presets
