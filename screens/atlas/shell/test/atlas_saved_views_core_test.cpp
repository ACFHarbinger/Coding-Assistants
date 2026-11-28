// Qt-free core unit tests for Atlas Saved Views (#295):
//   - Name validation (empty, reserved "map"/"graph", traversal "..", control chars, length)
//   - JSON serialization & deserialization round-trip (all camera/layer/selection/Safe Share fields)
//   - CRUD operations (save, overwrite, case-insensitive lookup, rename, collision rejection, delete)
//   - Deep-link `#/atlas?view=<name>` round-trip (spaces/punctuation URL encoding, mode separation)

#include <cassert>
#include <cmath>
#include <iostream>
#include <string>
#include <vector>

#include "dashboard/core/layout_keys.hpp"
#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_saved_views.hpp"

using namespace rp::dashboard::atlas_shell;

namespace {

void test_name_validation() {
  std::string cleaned, err;
  assert(validate_saved_view_name("  Causeway Deep Dive  ", cleaned, &err));
  assert(cleaned == "Causeway Deep Dive");

  assert(!validate_saved_view_name("", cleaned, &err));
  assert(!validate_saved_view_name("   ", cleaned, &err));
  assert(!validate_saved_view_name("map", cleaned, &err));
  assert(!validate_saved_view_name("MAP", cleaned, &err));
  assert(!validate_saved_view_name("Graph", cleaned, &err));
  assert(!validate_saved_view_name("../escape", cleaned, &err));
  assert(!validate_saved_view_name("bad\nname", cleaned, &err));
  assert(!validate_saved_view_name(std::string(65, 'a'), cleaned, &err));
  assert(validate_saved_view_name(std::string(64, 'a'), cleaned, &err));
}

void test_json_round_trip_and_sanitization() {
  std::vector<SavedAtlasView> views;

  SavedAtlasView v1;
  v1.name = "Causeway Deep Dive";
  v1.mode = AtlasViewMode::Map;
  v1.zoom = 3.25;
  v1.pan_x = -1420.5;
  v1.pan_y = -412.25;
  v1.has_center_uv = true;
  v1.center_u = 0.598;
  v1.center_v = 0.254;
  v1.region_art_enabled = true;
  v1.region_art_opacity = 0.65;
  v1.buildings_enabled = true;
  v1.pin_portraits_enabled = false;
  v1.pin_medallions_enabled = true;
  v1.undecided_only = true;
  v1.show_mechanics = false;
  v1.safe_share = true;
  v1.selected_pin_id = "iron_conservatory";
  v1.selected_building_region_id = "iron_conservatory";
  v1.selected_building_id = "academy_courtyard";

  SavedAtlasView v2;
  v2.name = "Graph: Sabine & Squad 1";
  v2.mode = AtlasViewMode::Graph;
  v2.zoom = 1.0;
  v2.region_art_enabled = false;
  v2.buildings_enabled = false;
  v2.show_mechanics = true;
  v2.safe_share = false;
  v2.selected_who_id = "sabine";

  std::string err;
  assert(upsert_saved_view(views, v1, &err));
  assert(upsert_saved_view(views, v2, &err));
  assert(views.size() == 2);

  const std::string json = serialize_saved_views_json(views);
  assert(!json.empty());

  std::vector<SavedAtlasView> loaded;
  assert(deserialize_saved_views_json(json, loaded, &err));
  assert(loaded.size() == 2);

  const auto& r1 = loaded[0];
  assert(r1.name == "Causeway Deep Dive");
  assert(r1.mode == AtlasViewMode::Map);
  assert(std::fabs(r1.zoom - 3.25) < 1e-6);
  assert(std::fabs(r1.pan_x - (-1420.5)) < 1e-6);
  assert(std::fabs(r1.pan_y - (-412.25)) < 1e-6);
  assert(r1.has_center_uv);
  assert(std::fabs(r1.center_u - 0.598) < 1e-6);
  assert(std::fabs(r1.center_v - 0.254) < 1e-6);
  assert(r1.region_art_enabled);
  assert(std::fabs(r1.region_art_opacity - 0.65) < 1e-6);
  assert(r1.buildings_enabled);
  assert(!r1.pin_portraits_enabled);
  assert(r1.pin_medallions_enabled);
  assert(r1.undecided_only);
  assert(!r1.show_mechanics);
  assert(r1.safe_share);
  assert(r1.selected_pin_id == "iron_conservatory");
  assert(r1.selected_building_region_id == "iron_conservatory");
  assert(r1.selected_building_id == "academy_courtyard");
  assert(r1.selected_who_id.empty());

  const auto& r2 = loaded[1];
  assert(r2.name == "Graph: Sabine & Squad 1");
  assert(r2.mode == AtlasViewMode::Graph);
  assert(!r2.region_art_enabled);
  assert(!r2.buildings_enabled);
  assert(r2.show_mechanics);
  assert(!r2.safe_share);
  assert(r2.selected_who_id == "sabine");

  // Corrupted / reserved entries in JSON are safely skipped while valid ones survive.
  const std::string mixed = R"JSON({"version":1,"views":[
    {"name":"map","mode":"map","zoom":2.0},
    {"name":"Valid Clamped","mode":"map","zoom":99.0,"region_art_opacity":-2.0,"center_u":5.0},
    {"name":"valid clamped","mode":"graph"}
  ]})JSON";
  std::vector<SavedAtlasView> sanitized;
  assert(deserialize_saved_views_json(mixed, sanitized, &err));
  assert(sanitized.size() == 1);
  assert(sanitized[0].name == "Valid Clamped");
  assert(std::fabs(sanitized[0].zoom - 8.0) < 1e-6);
  assert(std::fabs(sanitized[0].region_art_opacity - 0.0) < 1e-6);
  assert(std::fabs(sanitized[0].center_u - 1.0) < 1e-6);

  // Empty string deserializes to empty list cleanly; broken JSON returns false.
  assert(deserialize_saved_views_json("", sanitized, &err) && sanitized.empty());
  assert(!deserialize_saved_views_json("{not-json", sanitized, &err));
}

void test_crud_overwrite_rename_delete() {
  std::vector<SavedAtlasView> views;
  std::string err;

  SavedAtlasView a;
  a.name = "Eastern Empire";
  a.zoom = 2.5;
  a.selected_pin_id = "eastern_empire";
  assert(upsert_saved_view(views, a, &err));

  SavedAtlasView b;
  b.name = "Sanctum Check";
  b.zoom = 2.0;
  b.safe_share = true;
  assert(upsert_saved_view(views, b, &err));
  assert(views.size() == 2);

  // Overwrite case-insensitively preserves list length & updates fields.
  SavedAtlasView a2 = a;
  a2.name = "eastern empire";
  a2.zoom = 4.0;
  assert(upsert_saved_view(views, a2, &err));
  assert(views.size() == 2);
  const auto* found = find_saved_view(views, "EASTERN EMPIRE");
  assert(found != nullptr && std::fabs(found->zoom - 4.0) < 1e-6);

  // Rename to colliding name fails; rename to reserved "graph" fails; case-only rename works.
  assert(!rename_saved_view_in_list(views, "eastern empire", "sanctum check", &err));
  assert(!rename_saved_view_in_list(views, "eastern empire", "graph", &err));
  assert(!rename_saved_view_in_list(views, "does not exist", "Fresh Name", &err));
  assert(rename_saved_view_in_list(views, "eastern empire", "Eastern Empire 4x", &err));
  assert(find_saved_view(views, "Eastern Empire 4x") != nullptr);
  assert(find_saved_view(views, "eastern empire") == nullptr);

  // Delete removes cleanly.
  assert(delete_saved_view_from_list(views, "SANCTUM CHECK"));
  assert(!delete_saved_view_from_list(views, "SANCTUM CHECK"));
  assert(views.size() == 1);
  assert(views[0].name == "Eastern Empire 4x");
}

void test_deep_link_round_trip() {
  // Format + parse round trip with spaces and punctuation.
  const std::string name = "Causeway Deep Dive (4x)";
  const std::string uri = format_atlas_saved_view_uri(name);
  assert(uri.rfind("#/atlas?view=", 0) == 0);
  const auto parsed = parse_atlas_saved_view_uri(uri);
  assert(parsed.has_value() && *parsed == name);

  // LayoutStore persisted-route sanitization preserves `#/atlas?view=<name>` verbatim!
  const auto persisted = rp::dashboard::parse_persisted_route(uri);
  assert(persisted.has_value());
  assert(persisted->screen_id == "atlas");
  assert(persisted->params.at("view") == name);

  // Reserved view modes `map` and `graph` do NOT resolve as saved-view names.
  assert(format_atlas_saved_view_uri("map").empty());
  assert(format_atlas_saved_view_uri("graph").empty());
  assert(!parse_atlas_saved_view_uri("#/atlas?view=map").has_value());
  assert(!parse_atlas_saved_view_uri("#/atlas?view=graph").has_value());
  assert(!parse_atlas_saved_view_uri("#/review?view=something").has_value());

  // AtlasRoute distinguishes mode keywords vs saved view names cleanly.
  const auto r_graph = parse_atlas_route(rp::dashboard::parse_navigation_uri("#/atlas?view=graph"));
  assert(r_graph.has_view_mode && r_graph.view == AtlasViewMode::Graph &&
         r_graph.saved_view_name.empty());

  const auto r_saved = parse_atlas_route(rp::dashboard::parse_navigation_uri(uri));
  assert(!r_saved.has_view_mode && r_saved.saved_view_name == name);

  // Summary formatting sanity check.
  SavedAtlasView sv;
  sv.name = name;
  sv.mode = AtlasViewMode::Map;
  sv.zoom = 4.0;
  sv.safe_share = true;
  sv.selected_building_region_id = "iron_conservatory";
  sv.selected_building_id = "academy_courtyard";
  const std::string summary = format_saved_view_summary(sv);
  assert(summary.find("400%") != std::string::npos);
  assert(summary.find("Safe T0") != std::string::npos);
  assert(summary.find("iron_conservatory/academy_courtyard") != std::string::npos);
}

}  // namespace

int main() {
  test_name_validation();
  test_json_round_trip_and_sanitization();
  test_crud_overwrite_rename_delete();
  test_deep_link_round_trip();
  std::cout << "atlas_saved_views_core_tests: ALL PASSED\n";
  return 0;
}
