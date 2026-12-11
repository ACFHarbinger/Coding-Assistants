#include <cstdlib>
#include <iostream>

#include "screens/library/library_model.hpp"

using namespace rp::dashboard::library;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string cat_json = R"json({
    "workflows": [
      {"name": "character_lock.v1", "format": "rp-comfy-segments@1", "pipeline": ["base","refine"], "issues": []},
      {"name": "broken_wf", "format": "", "pipeline": [], "issues": ["pipeline is empty"]}
    ],
    "prompts": [
      {"asset_id": "char.charlotte", "workflow": "character_lock.v1", "seed": 42, "target": "game/art/concepts/charlotte.png", "issues": []},
      {"asset_id": "bad.prompt", "workflow": "unknown", "seed": null, "target": "out.png", "issues": ["seed is missing"]}
    ],
    "style": {"positive_prefix": "anime cel", "negative_block": "blurry", "lora_name": "charlotte_v2"},
    "nodes": [{"id": "comfy-ipadapter", "commit": "0123456789abcdef9999", "license": "MIT"}]
  })json";

  CatalogData cat;
  expect(parse_catalog_json(cat_json, cat), "parse /catalog");
  expect(cat.workflows.size() == 2 && count_clean_workflows(cat.workflows) == 1, "clean workflow count");
  expect(cat.prompts.size() == 2 && cat.prompts[0].seed == 42 && !cat.prompts[1].seed.has_value(),
         "prompts parsed");
  expect(cat.nodes.size() == 1 && cat.nodes[0].short_commit() == "0123456789ab", "short commit");

  expect(filter_workflows(cat.workflows, "refine", false).size() == 1, "filter workflow by pipeline");
  expect(filter_workflows(cat.workflows, "", true).size() == 1, "filter workflow issues only");
  expect(filter_prompts(cat.prompts, "charlotte", false).size() == 1, "filter prompt by asset_id");
  expect(filter_prompts(cat.prompts, "", true).size() == 1, "filter prompt issues only");

  const std::string led_json = R"json({
    "models_root": "/tmp/models",
    "rows": [
      {"key": "checkpoints/ill.safetensors", "license": "Fair-AI", "size": 6938040682, "sha256": "abc", "present": true, "size_matches": true},
      {"key": "vae/sdxl.safetensors", "license": "MIT", "size": 335544320, "sha256": "def", "present": false, "size_matches": false}
    ]
  })json";

  LedgerData led;
  expect(parse_ledger_json(led_json, led), "parse /ledger");
  expect(led.rows.size() == 2 && count_verified_models(led.rows) == 1, "verified models == 1");
  expect(ledger_row_status_label(led.rows[0]) == "size matches", "status size matches");
  expect(ledger_row_status_label(led.rows[1]) == "missing", "status missing");
  expect(format_bytes(0) == "0 B", "0 B");
  expect(format_bytes(2048) == "2 KB", "2 KB");
  expect(format_bytes(335544320) == "320.00 MB", "320.00 MB");

  HashResult hr;
  expect(parse_hash_result_json(R"({"key":"k","sha256":"deadbeef","matches":true,"present":true})", hr) &&
             hr.matches && hr.present,
         "parse /ledger/hash result");
  expect(build_hash_request_payload("k") == R"({"key":"k"})", "hash request payload");

  std::cout << "library_core_tests: ALL PASS\n";
  return 0;
}
