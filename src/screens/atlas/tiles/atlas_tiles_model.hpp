// Lore Atlas lane B, second half (#263): multi-scale plate pyramid math and the pin-nudge
// workbench's world_map.json patcher. Qt-free C++17, testable under the core-only preset.
//
// Rules kept: the patcher edits JSON only (never markdown, Rule 1), touches nothing but the
// moved regions' world_uv and coord_confidence (Rule 2), and a moved spot becomes "drafted"
// unless Overseer Cross explicitly marks it reviewed (Rule 3: approved regions never certify
// drafted pixels).
#pragma once

#include <cstddef>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "screens/atlas/map/atlas_model.hpp"  // rp::dashboard::atlas::MapView (lane B map core)

namespace rp::dashboard::atlas_tiles {

inline constexpr const char* kWorldMapRelPath = "game/data/world_map/world_map.json";

// ---------------------------------------------------------------------------
// Multi-scale plate pyramid
// ---------------------------------------------------------------------------

// Level 0 is the plate itself; each next level halves it, down to `min_side` on the long side.
struct PyramidLevel {
  std::size_t index = 0;
  double scale = 1.0;  // level pixels per plate pixel
  int width = 0;
  int height = 0;
};

std::vector<PyramidLevel> pyramid_levels(int plate_w, int plate_h, int min_side = 256);

// The smallest level that still has at least one level pixel per screen pixel at `zoom`
// (screen px per plate px). Zoom >= 1 always uses level 0.
std::size_t choose_level(const std::vector<PyramidLevel>& levels, double zoom);

// The part of a level that is on screen: src in level pixels, dst in screen pixels.
// Empty (visible == false) when the plate is entirely off screen.
struct LevelDraw {
  bool visible = false;
  double src_x = 0.0, src_y = 0.0, src_w = 0.0, src_h = 0.0;
  double dst_x = 0.0, dst_y = 0.0, dst_w = 0.0, dst_h = 0.0;
};

LevelDraw visible_region(const PyramidLevel& level, int plate_w, int plate_h,
                         const rp::dashboard::atlas::MapView& view, double viewport_w,
                         double viewport_h);

// ---------------------------------------------------------------------------
// Pin-nudge workbench: world_map.json patch + diff preview
// ---------------------------------------------------------------------------

// Canonical edit key for a region building ("<region_id>/<building_id>").
// Region edits use plain "<region_id>" (no '/').
std::string building_edit_key(std::string_view region_id, std::string_view building_id);
bool split_building_edit_key(std::string_view key, std::string& region_id,
                             std::string& building_id);

struct UvEdit {
  double u = 0.0;
  double v = 0.0;
};

// A region or building as it was in the file before this session touched it.
struct RegionOrigin {
  UvEdit uv;
  std::string coord_confidence;  // empty when the region/building has none
};

struct RegionChange {
  std::string id;  // "<region_id>" for a region, "<region_id>/<building_id>" for a building
  std::string old_u, old_v, new_u, new_v;  // as written in the file
  std::string old_coord_confidence;        // empty when the item has none
  std::string new_coord_confidence;
  bool is_building = false;
  std::string region_id;
  std::string building_id;
};

struct WorldMapPatch {
  bool ok = false;
  std::string error;
  std::string text;                  // the patched file (byte-identical outside the edits)
  std::vector<RegionChange> changes; // regions/buildings whose numbers actually changed
  std::vector<std::string> diff;     // unified-style preview lines
};

// Applies uv edits (keyed by "<region_id>" for pins or "<region_id>/<building_id>" for
// buildings) to world_map.json text. Values are clamped to [0, 1] and written with up to
// `decimals` decimals in the C locale. A moved region's or building's existing
// coord_confidence becomes "overseer_reviewed" when `mark_reviewed`, else "drafted".
// A spot moved exactly back onto its origin (see `origins`) gets its original coord_confidence
// back, so undoing a move restores the file byte for byte.
// Fails (ok == false, text untouched) on unknown ids or a file that is not the expected shape.
WorldMapPatch patch_world_map(std::string_view text, const std::map<std::string, UvEdit>& edits,
                              bool mark_reviewed = false, int decimals = 4,
                              const std::map<std::string, RegionOrigin>* origins = nullptr);

// Reads each region's and building's world_uv and coord_confidence (for RegionOrigin).
// Regions are keyed by "<region_id>", buildings by "<region_id>/<building_id>". False on bad JSON.
bool read_region_origins(std::string_view text, std::map<std::string, RegionOrigin>& out);

// Undo / redo for pin and building moves. One step is one whole gesture (a drag, or one
// arrow-key nudge), stored as absolute positions, so history stays valid across saves:
// undoing past a save makes the old position a pending edit again, and saving restores the file.
struct NudgeStep {
  std::string pin_id{};       // pin id for region moves, or "<region_id>/<building_id>" for buildings
  std::string region_id{};    // edit key: "<region_id>" or "<region_id>/<building_id>"
  UvEdit before{};
  UvEdit after{};
  bool is_building = false;
  std::string building_region_id{};
  std::string building_id{};
};

class NudgeHistory {
 public:
  void record(NudgeStep step);  // ignored when before == after; clears the redo stack
  bool can_undo() const { return !undo_.empty(); }
  bool can_redo() const { return !redo_.empty(); }
  std::size_t undo_depth() const { return undo_.size(); }
  // Returns the step to revert (apply step.before) / re-apply (apply step.after).
  bool undo(NudgeStep& out);
  bool redo(NudgeStep& out);
  void clear();

 private:
  std::vector<NudgeStep> undo_;
  std::vector<NudgeStep> redo_;
};

// "0.6301", "0.26", "1.0", "0.0" — C locale, trailing zeros trimmed, never "-0".
std::string format_uv(double value, int decimals = 4);

}  // namespace rp::dashboard::atlas_tiles
