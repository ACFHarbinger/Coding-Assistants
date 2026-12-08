// Unit tests for the Qt-free Provenance core (#229).
#include <iostream>
#include <string>

#include "screens/provenance/provenance_model.hpp"

using namespace rp::dashboard::provenance;

namespace {
int failures = 0;
void check(bool cond, const std::string& name) {
  if (!cond) {
    std::cerr << "FAIL: " << name << "\n";
    ++failures;
  }
}
}  // namespace

int main() {
  ProvenanceData data;
  check(parse_provenance_json(
            R"({"rows": [
                 {"asset_id": "clip-01", "seed": 42, "workflow": "wf_a",
                  "prompt_sha256": "abcdef1234567890", "created_at": "2026-11-25T10:00:00Z"},
                 {"asset_id": "clip-02", "workflow": "wf_b", "timestamp": "2026-11-24"}
               ], "missing": false})",
            data),
        "parse rows");
  check(!data.missing && data.rows.size() == 2, "two rows, not missing");

  check(format_asset(data.rows[0]) == "clip-01 · seed 42", "asset with seed");
  check(format_asset(data.rows[1]) == "clip-02", "asset without seed");
  check(format_workflow(data.rows[1]) == "wf_b", "workflow");
  check(format_prompt_sha(data.rows[0]) == "abcdef1234", "sha prefix");
  check(format_prompt_sha(data.rows[1]) == "—", "sha missing");
  check(format_recorded(data.rows[0]) == "2026-11-25T10:00:00Z", "created_at wins");
  check(format_recorded(data.rows[1]) == "2026-11-24", "timestamp fallback");

  const std::vector<size_t> all = filter_row_indices(data.rows, "  ");
  check(all.size() == 2, "whitespace query keeps all");
  const std::vector<size_t> hits = filter_row_indices(data.rows, "WF_B");
  check(hits.size() == 1 && hits[0] == 1, "case-insensitive substring filter");
  const std::vector<size_t> seed_hit = filter_row_indices(data.rows, "42");
  check(seed_hit.size() == 1 && seed_hit[0] == 0, "numeric substring match");

  ProvenanceData missing;
  check(parse_provenance_json(R"({"rows": [], "missing": true})", missing) && missing.missing,
        "missing log flag");
  check(!parse_provenance_json("{\"rows\": {}}", data), "reject non-array rows");

  if (failures == 0) std::cout << "provenance_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
