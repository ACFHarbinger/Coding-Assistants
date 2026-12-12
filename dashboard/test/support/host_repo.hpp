#pragma once

// Some Rogue Play tests read the shipped game data (game/data/world_map/world_map.json and
// the plate it names). That data lives in the host Rogue Play repository, not in this one,
// so on a standalone checkout those tests skip (ctest SKIP_RETURN_CODE 77) with a message
// instead of failing. CMake finds the host root (see src/screens/atlas/CMakeLists.txt).

#include <filesystem>
#include <iostream>

namespace rp::dashboard::test {

inline bool host_has_world_map(const std::filesystem::path& host_root) {
  std::error_code ec;
  return std::filesystem::is_regular_file(host_root / "game" / "data" / "world_map" / "world_map.json",
                                          ec);
}

inline int skip_without_host_data(const std::filesystem::path& host_root) {
  std::cout << "SKIPPED: the host Rogue Play repository's game/data/world_map is not at "
            << host_root.string()
            << " (set -DRP_ATLAS_REPO_ROOT=<checkout> or ROGUE_PLAY_HOST_ROOT at configure time)\n";
  return 77;
}

}  // namespace rp::dashboard::test
