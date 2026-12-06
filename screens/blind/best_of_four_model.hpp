#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "json_lite.hpp"

namespace rp::dashboard::blind {

struct FourCandidate {
  std::string run;
  std::string file;
  std::string recipe;
  int64_t seed = 0;
  double score = 0.0;
};

struct FourSheet {
  std::string sheet_id;
  std::string set_id;
  std::array<int, 4> order = {1, 2, 3, 4};
  std::vector<std::string> reject_reasons;
};

bool parse_four_sheet(const json_lite::Value& root, FourSheet& out);
json_lite::Value build_four_sheet_payload(const std::string& set_id,
                                          const std::array<FourCandidate, 4>& candidates);
json_lite::Value build_four_pick_payload(const std::string& sheet_id,
                                         const std::string& reviewer,
                                         int selected_slot,
                                         const std::string& reject_reason);

}  // namespace rp::dashboard::blind
