#pragma once

// Qt-free core for the native Agent Bus screen: parses the read-only
// GET /bus/claims report (open claims, GPU slots, stale claims) and formats it
// for display. The screen never posts to the bus; `ci/agent/bus.py` does.

#include <cstdint>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::bus {

struct Claim {
  int64_t line = 0;
  std::string ts;        // ISO "YYYY-MM-DDTHH:MM", empty when unknown
  std::string agent;     // canonical handle, e.g. "claude"
  std::string agent_label;
  std::string title;
  std::vector<int> gpu_slot_ids;
  int64_t age_minutes = -1;  // -1 = unknown
  bool time_known = true;
  bool stale = false;
};

struct GpuSlot {
  int slot = 0;
  bool held = false;
  std::string holder;
  std::string since;
  std::string title;
  int64_t age_minutes = -1;
  bool stale = false;
};

struct Report {
  std::string bus_path_name;
  int64_t posts = 0;
  int64_t stale_after_minutes = 120;
  std::vector<Claim> open_claims;
  std::vector<GpuSlot> gpu_slots;
  std::vector<Claim> stale;
};

bool parse_report(const json_lite::Value& root, Report& out);

// "2h05", "45m", "?" for unknown (< 0).
std::string format_age(int64_t minutes);

// "slot 0: free" / "slot 1: held by claude since 2026-12-02 02:45 (0h15) - title"
std::string slot_line(const GpuSlot& slot);

// "3 open claims, 1 stale; GPU: 1 held, 1 free"
std::string summary_line(const Report& report);

// "slot 0, 1" or "".
std::string slots_text(const std::vector<int>& ids);

}  // namespace rp::dashboard::bus
