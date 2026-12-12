// Qt-free tests for the plate pyramid math and the world_map.json patcher (#263).
#include "screens/atlas/tiles/atlas_tiles_model.hpp"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "screens/atlas/common/atlas_json.hpp"
#include "support/host_repo.hpp"

namespace {

int g_failures = 0;

void check(bool ok, const std::string& what) {
  if (!ok) {
    std::cerr << "ATLAS TILES CORE FAIL: " << what << "\n";
    ++g_failures;
  }
}

bool near(double a, double b, double eps = 1e-9) { return std::abs(a - b) <= eps; }

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p, std::ios::binary);
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

using namespace rp::dashboard::atlas_tiles;
using rp::dashboard::atlas::MapView;
using rp::dashboard::atlas_json::JsonValue;
using rp::dashboard::atlas_json::parse_json;

void test_pyramid() {
  const auto lv = pyramid_levels(1672, 941);
  check(lv.size() == 3, "1672x941 plate has 3 levels (1x, 1/2, 1/4)");
  check(lv[0].width == 1672 && lv[0].height == 941, "level 0 is the plate");
  check(lv[1].width == 836 && lv[2].width == 418, "each level halves the width");
  check(pyramid_levels(0, 10).empty(), "no levels for an empty plate");
  check(pyramid_levels(100, 50).size() == 1, "a small plate is one level");

  check(choose_level(lv, 4.0) == 0, "4x zoom uses level 0");
  check(choose_level(lv, 2.0) == 0, "2x zoom uses level 0");
  check(choose_level(lv, 1.0) == 0, "1x zoom uses level 0");
  check(choose_level(lv, 0.6) == 0, "0.6x still needs level 0 (level 1 would be too coarse)");
  check(choose_level(lv, 0.5) == 1, "0.5x uses level 1");
  check(choose_level(lv, 0.3) == 1, "0.3x uses level 1");
  check(choose_level(lv, 0.2) == 2, "0.2x uses level 2");
  check(choose_level(lv, 0.01) == 2, "tiny zoom uses the smallest level");
}

void test_visible_region() {
  const auto lv = pyramid_levels(1672, 941);
  // Whole plate on screen at 0.5x: level 1 is drawn 1:1.
  MapView fit{0.5, 10.0, 20.0};
  LevelDraw d = visible_region(lv[1], 1672, 941, fit, 1000.0, 600.0);
  check(d.visible, "fit view is visible");
  check(near(d.dst_x, 10.0) && near(d.dst_y, 20.0), "dst starts at the plate origin");
  check(near(d.dst_w, 836.0) && near(d.dst_h, 470.5), "dst is the plate at 0.5x");
  check(near(d.src_x, 0.0) && near(d.src_w, 836.0), "src covers the whole level width");
  check(near(d.src_h, 470.5 * (471.0 / 470.5)), "src height uses the rounded level height");

  // Deep zoom: only the visible part of level 0 is drawn.
  MapView deep{4.0, -2000.0, -1000.0};
  d = visible_region(lv[0], 1672, 941, deep, 800.0, 600.0);
  check(d.visible, "deep zoom is visible");
  check(near(d.dst_x, 0.0) && near(d.dst_w, 800.0) && near(d.dst_h, 600.0), "dst is the viewport");
  check(near(d.src_x, 500.0) && near(d.src_y, 250.0), "src starts at plate (500, 250)");
  check(near(d.src_w, 200.0) && near(d.src_h, 150.0), "src is viewport / zoom");
  // Round trip: a screen point maps to the same plate point through src/dst.
  const double sx = 333.0, sy = 222.0;
  const double plate_x = (sx - deep.pan_x) / deep.zoom;
  const double via_src = d.src_x + (sx - d.dst_x) / d.dst_w * d.src_w;
  check(near(plate_x, via_src), "screen -> level pixel round trip");
  (void)sy;

  MapView away{1.0, 5000.0, 0.0};
  check(!visible_region(lv[0], 1672, 941, away, 800.0, 600.0).visible, "off-screen plate");
}

void test_format_uv() {
  check(format_uv(0.26) == "0.26", "0.26 trimmed");
  check(format_uv(0.5) == "0.5", "0.5");
  check(format_uv(0.63014) == "0.6301", "4 decimals");
  check(format_uv(1.3) == "1.0", "clamped to 1.0");
  check(format_uv(-0.0) == "0.0", "never -0");
  check(format_uv(-0.2) == "0.0", "clamped to 0.0");
}

const JsonValue* region_of(const JsonValue& root, const std::string& id) {
  const auto* regions = root.get("continent") ? root.get("continent")->get("regions") : nullptr;
  if (!regions || !regions->as_array()) return nullptr;
  for (const auto& r : *regions->as_array()) {
    if (r.str_or("id") == id) return &r;
  }
  return nullptr;
}

int changed_lines(const std::string& a, const std::string& b) {
  int n = 0;
  std::size_t i = 0, j = 0;
  while (i <= a.size() && j <= b.size()) {
    const std::size_t ie = std::min(a.find('\n', i), a.size());
    const std::size_t je = std::min(b.find('\n', j), b.size());
    if (a.compare(i, ie - i, b, j, je - j) != 0) ++n;
    if (ie == a.size() || je == b.size()) break;
    i = ie + 1;
    j = je + 1;
  }
  return n;
}

void test_patch_real_world_map() {
  const auto path = std::filesystem::path(RP_ATLAS_REPO_ROOT) / kWorldMapRelPath;
  const std::string text = read_file(path);
  check(!text.empty(), "read world_map.json");
  JsonValue before;
  check(parse_json(text, before), "world_map.json parses");

  // A drafted causeway pin: numbers change, confidence stays drafted.
  WorldMapPatch p = patch_world_map(text, {{"annex", {0.63014, 0.2588}}});
  check(p.ok, "annex patch ok: " + p.error);
  check(p.changes.size() == 1 && p.changes[0].old_u == "0.627" && p.changes[0].new_u == "0.6301",
        "annex change recorded");
  check(changed_lines(text, p.text) == 2, "only the two uv lines change");
  check(p.text.size() - text.size() == 3, "only the digits differ in length (0.627->0.6301, 0.26->0.2588)");
  JsonValue after;
  check(parse_json(p.text, after), "patched file parses");
  const JsonValue* annex = region_of(after, "annex");
  check(annex && annex->get("world_uv") && annex->get("world_uv")->as_array() &&
            near((*annex->get("world_uv")->as_array())[0].as_double(), 0.6301) &&
            near((*annex->get("world_uv")->as_array())[1].as_double(), 0.2588),
        "annex world_uv updated");
  check(annex && annex->str_or("coord_confidence") == "drafted", "annex stays drafted");
  const JsonValue* sanctum = region_of(after, "sovereign_sanctum");
  const JsonValue* sanctum0 = region_of(before, "sovereign_sanctum");
  check(sanctum && sanctum0 &&
            near((*sanctum->get("world_uv")->as_array())[0].as_double(),
                 (*sanctum0->get("world_uv")->as_array())[0].as_double()),
        "other regions untouched");
  check(!p.diff.empty() && p.diff[0].rfind("--- a/", 0) == 0, "diff preview has a header");

  // A reviewed pin that moves becomes drafted (Rule 3), unless marked reviewed.
  p = patch_world_map(text, {{"feline_homeland", {0.2, 0.26}}});
  check(p.ok && p.changes.size() == 1 && p.changes[0].old_coord_confidence == "overseer_reviewed" &&
            p.changes[0].new_coord_confidence == "drafted",
        "moved reviewed spot becomes drafted");
  check(changed_lines(text, p.text) == 2, "u line + coord_confidence line change");
  p = patch_world_map(text, {{"feline_homeland", {0.2, 0.26}}}, /*mark_reviewed=*/true);
  check(p.ok && p.changes[0].new_coord_confidence == "overseer_reviewed" &&
            changed_lines(text, p.text) == 1,
        "marked reviewed keeps overseer_reviewed");

  // Moving a reviewed pin back onto its original spot restores its confidence.
  {
    std::map<std::string, RegionOrigin> origins;
    check(read_region_origins(text, origins) && origins.count("feline_homeland") &&
              origins["feline_homeland"].coord_confidence == "overseer_reviewed",
          "origins read from the file");
    const WorldMapPatch moved = patch_world_map(text, {{"feline_homeland", {0.2, 0.26}}});
    const WorldMapPatch back = patch_world_map(moved.text, {{"feline_homeland", {0.195, 0.26}}},
                                               false, 4, &origins);
    check(back.ok && back.text == text, "moving back restores the file byte for byte");
  }

  // No-op, unknown id, broken file.
  p = patch_world_map(text, {{"annex", {0.627, 0.26}}});
  check(p.ok && p.changes.empty() && p.text == text && p.diff.empty(), "unchanged uv is a no-op");
  p = patch_world_map(text, {{"atlantis", {0.5, 0.5}}});
  check(!p.ok && p.error.find("atlantis") != std::string::npos, "unknown id refused");
  p = patch_world_map("{\"continent\": []}", {{"annex", {0.5, 0.5}}});
  check(!p.ok, "wrong shape refused");
  p = patch_world_map(text.substr(0, text.size() / 2), {{"annex", {0.5, 0.5}}});
  check(!p.ok, "truncated file refused");
}

const JsonValue* building_of(const JsonValue& root, const std::string& region_id,
                             const std::string& building_id) {
  const JsonValue* r = region_of(root, region_id);
  const auto* bldgs = r ? r->get("buildings") : nullptr;
  if (!bldgs || !bldgs->as_array()) return nullptr;
  for (const auto& b : *bldgs->as_array()) {
    if (b.str_or("id") == building_id) return &b;
  }
  return nullptr;
}

void test_patch_buildings_real_world_map() {
  const auto path = std::filesystem::path(RP_ATLAS_REPO_ROOT) / kWorldMapRelPath;
  const std::string text = read_file(path);
  check(!text.empty(), "read world_map.json for building tests");

  std::string rid, bid;
  const std::string vs_key = building_edit_key("iron_conservatory", "velvet_salon");
  check(vs_key == "iron_conservatory/velvet_salon", "building_edit_key format");
  check(split_building_edit_key(vs_key, rid, bid) && rid == "iron_conservatory" &&
            bid == "velvet_salon",
        "split_building_edit_key parses region/building");
  check(!split_building_edit_key("annex", rid, bid), "plain region id is not a building key");
  check(!split_building_edit_key("a/b/c", rid, bid), "nested slash rejected");

  // Origins include all 13 buildings alongside regions.
  std::map<std::string, RegionOrigin> origins;
  check(read_region_origins(text, origins), "read_region_origins succeeds");
  check(origins.count(vs_key) == 1 && origins[vs_key].coord_confidence == "drafted" &&
            near(origins[vs_key].uv.u, 0.606) && near(origins[vs_key].uv.v, 0.268),
        "velvet_salon building origin read");
  check(origins.count("eastern_empire/dead_capital") == 1, "dead_capital origin read");

  // Moving a drafted building without mark_reviewed: only the 2 world_uv lines change.
  WorldMapPatch p = patch_world_map(text, {{vs_key, {0.61234, 0.2745}}});
  check(p.ok, "velvet_salon patch ok: " + p.error);
  check(p.changes.size() == 1 && p.changes[0].is_building &&
            p.changes[0].id == vs_key && p.changes[0].region_id == "iron_conservatory" &&
            p.changes[0].building_id == "velvet_salon",
        "building change metadata recorded");
  check(p.changes[0].old_u == "0.606" && p.changes[0].new_u == "0.6123" &&
            p.changes[0].old_v == "0.268" && p.changes[0].new_v == "0.2745",
        "building old/new uv strings recorded");
  check(changed_lines(text, p.text) == 2, "only the 2 building uv lines change");
  JsonValue after;
  check(parse_json(p.text, after), "patched building file parses");
  const JsonValue* vs = building_of(after, "iron_conservatory", "velvet_salon");
  check(vs && vs->get("world_uv") && vs->get("world_uv")->as_array() &&
            near((*vs->get("world_uv")->as_array())[0].as_double(), 0.6123) &&
            near((*vs->get("world_uv")->as_array())[1].as_double(), 0.2745) &&
            vs->str_or("coord_confidence") == "drafted",
        "velvet_salon world_uv updated and stays drafted");
  // Sibling building untouched.
  const JsonValue* ah = building_of(after, "iron_conservatory", "academy_halls");
  check(ah && near((*ah->get("world_uv")->as_array())[0].as_double(), 0.594),
        "sibling building untouched");

  // Marking reviewed flips building coord_confidence to "overseer_reviewed" (3 lines change).
  WorldMapPatch rev = patch_world_map(text, {{vs_key, {0.6123, 0.2745}}}, /*mark_reviewed=*/true);
  check(rev.ok && rev.changes.size() == 1 &&
            rev.changes[0].old_coord_confidence == "drafted" &&
            rev.changes[0].new_coord_confidence == "overseer_reviewed",
        "mark_reviewed flips building coord_confidence to overseer_reviewed");
  check(changed_lines(text, rev.text) == 3, "2 uv lines + coord_confidence line change");

  // Moving back to origin restores coord_confidence and the entire file byte for byte.
  WorldMapPatch back = patch_world_map(rev.text, {{vs_key, {0.606, 0.268}}},
                                       /*mark_reviewed=*/true, 4, &origins);
  check(back.ok && back.text == text, "moving building back to origin restores file byte for byte");

  // Combined region + building edit in a single patch.
  WorldMapPatch combo = patch_world_map(
      text, {{"annex", {0.631, 0.261}}, {vs_key, {0.611, 0.271}}}, /*mark_reviewed=*/true);
  check(combo.ok && combo.changes.size() == 2, "combined region + building edit succeeds");
  JsonValue combo_json;
  check(parse_json(combo.text, combo_json), "combined patched file parses");
  const JsonValue* annex = region_of(combo_json, "annex");
  const JsonValue* vs2 = building_of(combo_json, "iron_conservatory", "velvet_salon");
  check(annex && near((*annex->get("world_uv")->as_array())[0].as_double(), 0.631) &&
            annex->str_or("coord_confidence") == "overseer_reviewed",
        "combined patch updates region");
  check(vs2 && near((*vs2->get("world_uv")->as_array())[0].as_double(), 0.611) &&
            vs2->str_or("coord_confidence") == "overseer_reviewed",
        "combined patch updates building");

  // No-op building edit and unknown building id.
  WorldMapPatch noop = patch_world_map(text, {{vs_key, {0.606, 0.268}}});
  check(noop.ok && noop.changes.empty() && noop.text == text && noop.diff.empty(),
        "unchanged building uv is a no-op");
  WorldMapPatch bad_bldg =
      patch_world_map(text, {{building_edit_key("iron_conservatory", "ghost_tower"), {0.6, 0.25}}});
  check(!bad_bldg.ok && bad_bldg.error.find("ghost_tower") != std::string::npos,
        "unknown building id refused");
  WorldMapPatch bad_reg =
      patch_world_map(text, {{building_edit_key("atlantis", "velvet_salon"), {0.6, 0.25}}});
  check(!bad_reg.ok && bad_reg.error.find("atlantis") != std::string::npos,
        "building in unknown region refused");
}

void test_history() {
  NudgeHistory h;
  check(!h.can_undo() && !h.can_redo(), "empty history");
  h.record({"annex", "annex", {0.1, 0.1}, {0.1, 0.1}});
  check(!h.can_undo(), "a no-op move is not recorded");
  h.record({"annex", "annex", {0.1, 0.1}, {0.2, 0.2}});
  h.record({"annex", "annex", {0.2, 0.2}, {0.3, 0.3}});
  NudgeStep s;
  check(h.undo(s) && near(s.before.u, 0.2), "undo returns the last step");
  check(h.can_redo(), "redo available after undo");
  check(h.redo(s) && near(s.after.u, 0.3), "redo re-applies it");
  check(h.undo(s) && h.undo(s) && near(s.before.u, 0.1) && !h.can_undo(), "undo to the start");
  h.record({"sanctum", "sovereign_sanctum", {0.5, 0.5}, {0.6, 0.5}});
  check(!h.can_redo(), "a new move clears redo");
  check(h.undo_depth() == 1, "one step deep");
  // Building step round-trip in history.
  h.record({"iron_conservatory/velvet_salon", "iron_conservatory/velvet_salon", {0.606, 0.268},
            {0.612, 0.275}, true, "iron_conservatory", "velvet_salon"});
  check(h.undo_depth() == 2, "building step recorded");
  check(h.undo(s) && s.is_building && s.building_region_id == "iron_conservatory" &&
            s.building_id == "velvet_salon" && near(s.before.u, 0.606),
        "building step undo preserves building metadata");
  check(h.redo(s) && s.is_building && near(s.after.u, 0.612), "building step redo preserves metadata");
}

}  // namespace

int main() {
  if (!rp::dashboard::test::host_has_world_map(RP_ATLAS_REPO_ROOT)) {
    return rp::dashboard::test::skip_without_host_data(RP_ATLAS_REPO_ROOT);
  }

  test_pyramid();
  test_visible_region();
  test_format_uv();
  test_history();
  test_patch_real_world_map();
  test_patch_buildings_real_world_map();
  if (g_failures == 0) std::cout << "ATLAS TILES CORE PASS\n";
  return g_failures == 0 ? 0 : 1;
}
