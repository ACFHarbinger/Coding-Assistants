#pragma once

// Reads the Rust-recorded outputs in fixtures/golden (read-only) for the S2 core tests.
// CA_GOLDEN_DIR is set by the test's CMake rule. Header-only.

#include <fstream>
#include <sstream>
#include <string>

#include "core/json/json_util.hpp"

namespace rp::dashboard::test {

// The "output" of case `index` in fixtures/golden/<area>/<command>.json, as JSON text;
// "" when the file, the case or its output is missing.
inline std::string golden_output(const std::string& area, const std::string& command, size_t index) {
  std::ifstream in(std::string(CA_GOLDEN_DIR) + "/" + area + "/" + command + ".json");
  std::stringstream text;
  text << in.rdbuf();
  rp::dashboard::json_util::JsonValue root;
  if (!rp::dashboard::json_util::json_parse(text.str(), root)) return {};
  // store_work files are {"cases": [...]}; store_memory files are a bare list of cases.
  const auto* cases = root.is_array() ? &root : root.find("cases");
  if (!cases || !cases->is_array() || cases->as_array()->size() <= index) return {};
  const auto* output = (*cases->as_array())[index].find("output");
  return output ? rp::dashboard::json_util::json_stringify(*output) : std::string();
}

}  // namespace rp::dashboard::test
