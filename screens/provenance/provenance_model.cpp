// Qt-free core for the native dashboard Provenance screen (#229).
#include "provenance_model.hpp"

#include <algorithm>
#include <cctype>

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::provenance {

using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;

bool parse_provenance_json(const std::string& body, ProvenanceData& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* rows = root.find("rows");
  if (rows == nullptr || !rows->is_array()) return false;
  ProvenanceData parsed;
  if (const JsonValue* missing = root.find("missing"); missing != nullptr)
    parsed.missing = missing->as_bool();
  parsed.rows = *rows->as_array();
  out = std::move(parsed);
  return true;
}

std::vector<size_t> filter_row_indices(const std::vector<JsonValue>& rows,
                                       const std::string& query) {
  std::string needle = query;
  const auto not_space = [](unsigned char c) { return c != ' '; };
  needle.erase(needle.begin(),
               std::find_if(needle.begin(), needle.end(), not_space));
  needle.erase(std::find_if(needle.rbegin(), needle.rend(), not_space).base(),
               needle.end());
  std::vector<size_t> indices;
  for (size_t i = 0; i < rows.size(); ++i) {
    if (needle.empty()) {
      indices.push_back(i);
      continue;
    }
    std::string haystack = json_stringify(rows[i]);
    std::transform(haystack.begin(), haystack.end(), haystack.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    std::string lowered = needle;
    std::transform(lowered.begin(), lowered.end(), lowered.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    if (haystack.find(lowered) != std::string::npos) indices.push_back(i);
  }
  return indices;
}

std::string format_asset(const JsonValue& row) {
  if (!row.is_object()) return json_stringify(row);
  const JsonValue* asset = row.find("asset_id");
  if (asset == nullptr || !asset->is_string()) return json_stringify(row);
  std::string text = asset->as_string();
  if (const JsonValue* seed = row.find("seed"); seed != nullptr && seed->is_number()) {
    text += " · seed " + std::to_string(seed->as_int());
  }
  return text;
}

std::string format_workflow(const JsonValue& row) {
  if (const JsonValue* workflow = row.find("workflow");
      workflow != nullptr && workflow->is_string())
    return workflow->as_string();
  return "—";
}

std::string format_prompt_sha(const JsonValue& row) {
  if (const JsonValue* sha = row.find("prompt_sha256");
      sha != nullptr && sha->is_string() && !sha->as_string().empty())
    return sha->as_string().substr(0, 10);
  return "—";
}

std::string format_recorded(const JsonValue& row) {
  if (const JsonValue* created = row.find("created_at");
      created != nullptr && created->is_string() && !created->as_string().empty())
    return created->as_string();
  if (const JsonValue* stamp = row.find("timestamp");
      stamp != nullptr && stamp->is_string() && !stamp->as_string().empty())
    return stamp->as_string();
  return "—";
}

}  // namespace rp::dashboard::provenance
