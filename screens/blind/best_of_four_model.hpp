#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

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

struct FourProgress {
  int picked = 0;
  int total = 0;
};

// Reply of GET /blind4/next: the next unpicked sheet (blind form) or none, plus progress.
struct FourNext {
  bool has_sheet = false;
  FourSheet sheet;
  FourProgress progress;
};

bool parse_four_sheet(const json_lite::Value& root, FourSheet& out);
bool parse_four_next(const json_lite::Value& root, FourNext& out);
bool parse_four_progress(const json_lite::Value& root, FourProgress& out);
std::string format_four_progress(const FourProgress& progress);
json_lite::Value build_four_queue_payload(int limit);
// "Added N sheets. Picked X / Y." from the POST /blind4/queue reply; false if it is malformed.
bool format_four_queue_result(const json_lite::Value& root, std::string& out);
json_lite::Value build_four_sheet_payload(const std::string& set_id,
                                          const std::array<FourCandidate, 4>& candidates);
json_lite::Value build_four_pick_payload(const std::string& sheet_id,
                                         const std::string& reviewer,
                                         int selected_slot,
                                         const std::string& reject_reason);

}  // namespace rp::dashboard::blind
