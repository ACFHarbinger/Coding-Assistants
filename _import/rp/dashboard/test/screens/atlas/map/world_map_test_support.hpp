#pragma once

#include "screens/atlas/common/atlas_json.hpp"
#include "screens/atlas/map/atlas_model.hpp"

#include <stdexcept>
#include <set>
#include <string>

namespace rp::dashboard::atlas::test {

inline void assert_world_map_pins(const std::string& source, const AtlasMapModel& model) {
  atlas_json::JsonValue root;
  if (!atlas_json::parse_json(source, root)) throw std::runtime_error("Invalid world map JSON");
  const auto* continent = root.get("continent");
  if (!continent) throw std::runtime_error("Missing continent");
  const auto* regions = continent->get("regions");
  if (!regions || !regions->is_array() || regions->as_array()->empty())
    throw std::runtime_error("Expected a non-empty region list");

  std::set<std::string> expected;
  for (const auto& region : *regions->as_array()) {
    const auto id = region.str_or("id");
    if (id.empty() || !expected.insert(id).second) throw std::runtime_error("Invalid region ID");
  }
  std::set<std::string> loaded;
  for (const auto& pin : model.pins) loaded.insert(pin.id);
  if (loaded != expected || loaded.size() != model.pins.size())
    throw std::runtime_error("Pin IDs differ from world map regions");
}

inline void assert_fit_zoom_members(const std::vector<MapPin>& pins,
                                    const std::vector<LaidOutItem>& items) {
  std::multiset<std::string> expected, displayed;
  for (const auto& pin : pins) {
    if (pin.zoom_band == ZoomBand::World) expected.insert(pin.id);
  }
  for (const auto& item : items) displayed.insert(item.member_ids.begin(), item.member_ids.end());
  if (displayed != expected) throw std::runtime_error("Incorrect fit-zoom pin membership");
}

}  // namespace rp::dashboard::atlas::test
