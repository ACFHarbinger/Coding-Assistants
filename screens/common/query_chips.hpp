#pragma once

// Shared query-builder chip rules for the Crawl and Search screens (#59).
// Permanent badges (age, style-artist, character) and any locked chip stay
// visible and cannot be removed. Partners are read-only. An overseer can
// remove a job chip they added. This header holds no deny-list text.

#include <algorithm>
#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::query_chips {

struct ChipView {
  std::string tag;
  std::string badge;
  bool locked = false;
  std::string reason;
  bool removable = false;
};

inline bool badge_is_permanent(const std::string& badge) {
  return badge == "age" || badge == "style-artist" || badge == "character";
}

// Locked, a permanent badge, or an explicit removable=false flag.
// A hostile payload that sets removable=true on a locked badge still sticks.
inline bool chip_is_permanent(const ChipView& chip) {
  return chip.locked || badge_is_permanent(chip.badge) || !chip.removable;
}

inline bool chip_remove_allowed(const ChipView& chip, bool partner) {
  if (partner) return false;
  return !chip_is_permanent(chip);
}

// Permanent chips first, then removable preview job chips, then local
// excludes the preview has not already listed.
inline std::vector<ChipView> merge_exclude_chips(const std::vector<ChipView>& preview,
                                                const std::vector<std::string>& local_excludes) {
  std::vector<ChipView> locked;
  std::vector<ChipView> jobs;
  locked.reserve(preview.size());
  jobs.reserve(preview.size());
  for (const ChipView& chip : preview) {
    if (chip.tag.empty()) continue;
    if (chip_is_permanent(chip))
      locked.push_back(chip);
    else
      jobs.push_back(chip);
  }
  std::vector<ChipView> out;
  out.reserve(locked.size() + jobs.size() + local_excludes.size());
  out.insert(out.end(), locked.begin(), locked.end());
  out.insert(out.end(), jobs.begin(), jobs.end());
  auto shown = [&](const std::string& tag) {
    for (const ChipView& chip : out) {
      if (chip.tag == tag) return true;
    }
    return false;
  };
  for (const std::string& tag : local_excludes) {
    if (tag.empty() || shown(tag)) continue;
    ChipView local;
    local.tag = tag;
    local.badge = "job";
    local.reason = "transient exclude";
    local.removable = true;
    out.push_back(std::move(local));
  }
  return out;
}

// Drops one transient tag. Permanent chips and partners leave the vector
// unchanged and return false. A missing tag also returns false.
inline bool try_remove_transient(std::vector<std::string>& tags, const ChipView& chip,
                                 bool partner) {
  if (!chip_remove_allowed(chip, partner)) return false;
  const auto it = std::find(tags.begin(), tags.end(), chip.tag);
  if (it == tags.end()) return false;
  tags.erase(it);
  return true;
}

}  // namespace rp::dashboard::query_chips
