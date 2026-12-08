// Qt-free core for the native dashboard Provenance screen (#229).
// Ports the data handling of dashboard/src/screens/Provenance.tsx: parsing
// GET /provenance responses and the row filtering/formatting helpers.
#pragma once

#include <string>
#include <vector>

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::provenance {

using rp::dashboard::json_util::JsonValue;

struct ProvenanceData {
  bool missing = false;
  std::vector<JsonValue> rows;
};

// Parses {"rows": [...], "missing": bool}. Keeps rows as generic JSON values
// (the log schema is the art runner's; the dashboard only formats it). Returns
// false on malformed JSON or a non-array "rows" member.
bool parse_provenance_json(const std::string& body, ProvenanceData& out);

// Row indices whose JSON serialization contains the query (case-insensitive).
// An empty/whitespace query returns every index, like the web filter.
std::vector<size_t> filter_row_indices(const std::vector<JsonValue>& rows,
                                       const std::string& query);

// "asset_id · seed N" when asset_id is a string, else the row serialized.
std::string format_asset(const JsonValue& row);
std::string format_workflow(const JsonValue& row);
std::string format_prompt_sha(const JsonValue& row);  // first 10 chars or "—"
std::string format_recorded(const JsonValue& row);    // created_at || timestamp

}  // namespace rp::dashboard::provenance
