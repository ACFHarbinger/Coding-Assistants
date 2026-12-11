#include "core/nav_registry.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard {

namespace {

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

}  // namespace

std::vector<std::string> default_nav_groups() {
  // CA: the Agents group first. Rogue Play's groups come back at the merge.
  return {
      "Agents",
      "Command & Telemetry",
  };
}

std::vector<ScreenDescriptor> default_screen_descriptors() {
  return {
      {"ca-home", "Agents Home", "Agents",
       "CA control health and the agent screens still to come"},
      {"server", "Server", "Command & Telemetry",
       "Start, stop and attach the loopback CA control server: health, PID, uptime, live log"},
  };
}

std::string resolve_screen_alias(std::string_view screen_id) {
  const std::string lower = to_lower(screen_id);
  if (lower.empty() || lower == "home") return "ca-home";
  return lower;
}

std::vector<ScreenDescriptor> filter_screens(const std::vector<ScreenDescriptor>& items,
                                             std::string_view query) {
  const std::string q = to_lower(query);
  if (q.empty()) return items;
  std::vector<ScreenDescriptor> out;
  for (const auto& item : items) {
    if (to_lower(item.label).find(q) != std::string::npos ||
        to_lower(item.group).find(q) != std::string::npos ||
        to_lower(item.summary).find(q) != std::string::npos ||
        to_lower(item.id).find(q) != std::string::npos) {
      out.push_back(item);
    }
  }
  return out;
}

}  // namespace rp::dashboard
