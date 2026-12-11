// Unit tests for the Qt-free Presets core (#229).
#include <iostream>
#include <string>

#include "screens/presets/presets_model.hpp"

using namespace rp::dashboard::presets;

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
  std::vector<Preset> presets;
  check(parse_presets_json(
            R"({"presets": [
                 {"name": "nine", "role": "caption assistant", "files_present": true,
                  "ctx_size": "8192", "tensor_split": ""},
                 {"name": "twenty-seven", "role": "gatekeeper", "files_present": false,
                  "ctx_size": "16384", "tensor_split": "1,1"}
               ]})",
            presets),
        "parse presets array");
  check(presets.size() == 2, "two presets");
  if (presets.size() == 2) {
    check(presets[0].name == "nine" && presets[0].files_present && presets[0].ctx_size == "8192",
          "first preset fields");
    check(presets[1].tensor_split == "1,1" && !presets[1].files_present, "second preset fields");
  }

  check(!parse_presets_json("{\"presets\": {}}", presets), "reject non-array presets");
  check(!parse_presets_json("not json", presets), "reject malformed json");

  Bible bible;
  check(parse_bible_json(R"({"tier": "T0", "rules": ["a", "b", 7, "c"]})", bible),
        "parse bible with tier");
  check(bible.tier == "T0" && bible.rules.size() == 3 && bible.rules[2] == "c",
        "bible tier + non-string rules skipped");

  Bible bare;
  check(parse_bible_json(R"({"rules": []})", bare) && bare.tier.empty() && bare.rules.empty(),
        "bible without tier");

  if (failures == 0) std::cout << "presets_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
