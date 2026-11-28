#include "atlas_model.hpp"

#include <cassert>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

using namespace rp::dashboard::atlas;

namespace {

std::string read_text_file(const std::string& path) {
  std::ifstream in(path);
  assert(in.is_open() && "failed to open test file");
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

void assert_no_label_overlaps(const std::vector<LaidOutItem>& items, const char* context) {
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (!items[i].label_visible) continue;
    for (std::size_t j = i + 1; j < items.size(); ++j) {
      if (!items[j].label_visible) continue;
      if (items[i].label_rect.intersects(items[j].label_rect)) {
        std::cerr << "FAIL (" << context << "): overlapping labels '" << items[i].label
                  << "' and '" << items[j].label << "'\n";
        assert(false);
      }
    }
    // Also guarantee no visible label covers another item's marker dot.
    for (std::size_t j = 0; j < items.size(); ++j) {
      if (j == i) continue;
      if (items[i].label_rect.intersects(items[j].marker_rect)) {
        std::cerr << "FAIL (" << context << "): label '" << items[i].label
                  << "' overlaps marker '" << items[j].id << "'\n";
        assert(false);
      }
    }
  }
}

void test_sha256_vectors() {
  // NIST FIPS-180-4 canonical vectors.
  assert(sha256_string("") ==
         "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  assert(sha256_string("abc") ==
         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert(sha256_string("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") ==
         "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
}

void test_plate_hash_guard_real_and_tampered(const std::filesystem::path& repo_root) {
  const auto wm_path = repo_root / "game/data/world_map/world_map.json";
  AtlasMapModel model;
  std::string err;
  assert(parse_world_map_json(read_text_file(wm_path.string()), model, &err));
  assert(model.pins.size() == 10);
  assert(model.plate.width == 1672);
  assert(model.plate.height == 941);
  assert(model.plate.sha256 ==
         "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be");

  const auto plate_abs = repo_root / model.plate.path;
  // 1. Valid locked plate passes SHA-256 + PNG IHDR dimension check.
  const PlateValidation ok_val = validate_plate_file(model.plate, plate_abs.string());
  assert(ok_val.ok);
  assert(ok_val.actual_width == 1672);
  assert(ok_val.actual_height == 941);
  assert(ok_val.actual_sha256 == model.plate.sha256);

  // 2. Tampered expected SHA-256 -> hard refusal.
  PlateSpec bad_hash = model.plate;
  bad_hash.sha256[0] = (bad_hash.sha256[0] == '0') ? 'f' : '0';
  const PlateValidation hash_fail = validate_plate_file(bad_hash, plate_abs.string());
  assert(!hash_fail.ok);
  assert(hash_fail.reason.find("SHA-256 mismatch") != std::string::npos);

  // 3. Wrong expected dimensions -> hard refusal.
  PlateSpec bad_size = model.plate;
  bad_size.width = 1600;
  const PlateValidation size_fail = validate_plate_file(bad_size, plate_abs.string());
  assert(!size_fail.ok);
  assert(size_fail.reason.find("size mismatch") != std::string::npos);

  // 4. Missing expected hash -> hard refusal.
  PlateSpec empty_hash = model.plate;
  empty_hash.sha256.clear();
  const PlateValidation missing_fail = validate_plate_metadata(empty_hash, model.plate.sha256, 1672, 941);
  assert(!missing_fail.ok);

  // 5. Missing file -> hard refusal.
  const PlateValidation missing_file =
      validate_plate_file(model.plate, (repo_root / "game/art/does-not-exist.png").string());
  assert(!missing_file.ok);
}

void test_lore_index_v0_json_parsing() {
  // Exact shape of Kimi Cross's `/lore/index` v0 contract (docs/planning/lore-index-contract-v0.md).
  const std::string sample = R"JSON({
    "index_version": 0,
    "plate": {
      "asset_id": "world_map.plate.base_map_locked",
      "path": "game/art/concepts/world-map/base-map-locked.png",
      "size": [1672, 941],
      "sha256": "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be"
    },
    "regions": [
      {
        "id": "feline_homeland",
        "title": "Feline homeland",
        "description": "North America-like continent.",
        "world_uv": [0.195, 0.26],
        "source": "overseer (issue #96)",
        "placement_confidence": "overseer",
        "coord_confidence": "overseer_reviewed",
        "aliases": ["North America-like continent"],
        "characters": [
          {"id": "sabine", "role": "origin", "source": "overseer", "confidence": "overseer"}
        ]
      },
      {
        "id": "sovereign_sanctum",
        "title": "The Sovereign Sanctum",
        "description": "Stage 3. Position inferred.",
        "world_uv": [0.664, 0.347],
        "source": "inferred (Rogue Play draft)",
        "placement_confidence": "inferred",
        "coord_confidence": "drafted",
        "aliases": ["Sanctum"],
        "characters": [
          {"id": "vaelen", "role": "encounter", "source": "boss_3_brief.md", "confidence": "doc"},
          {"id": "mystery_contact", "role": null, "source": "TODO(overseer)", "confidence": "untyped"}
        ]
      }
    ]
  })JSON";

  AtlasMapModel m;
  std::string err;
  assert(parse_atlas_json(sample, m, &err));
  assert(m.index_version == 0);
  assert(m.plate.width == 1672 && m.plate.height == 941);
  assert(m.pins.size() == 2);

  const MapPin* fh = m.find_pin("feline_homeland");
  assert(fh != nullptr);
  assert(fh->placement_confidence == PlacementConfidence::Overseer);
  assert(fh->coord_confidence == CoordConfidence::OverseerReviewed);
  assert(!fh->is_undecided());
  assert(!fh->has_untyped_character_link());

  const MapPin* ss = m.find_pin("sovereign_sanctum");
  assert(ss != nullptr);
  assert(ss->placement_confidence == PlacementConfidence::Inferred);
  assert(ss->coord_confidence == CoordConfidence::Drafted);
  assert(ss->is_undecided());
  assert(ss->has_untyped_character_link());
  assert(ss->characters.size() == 2);
  assert(ss->characters[1].role.empty());  // null role -> empty -> UI renders "?"

  const auto sabine_pins = m.pin_ids_for_character("sabine");
  assert(sabine_pins.size() == 1 && sabine_pins[0] == "feline_homeland");
}

void test_coordinate_round_trips() {
  const int pw = 1672;
  const int ph = 941;
  const std::vector<MapView> views = {
      fit_view(1280.0, 720.0, pw, ph),
      MapView{1.0, 0.0, 0.0},
      MapView{2.0, -340.5, 88.25},
      MapView{4.0, -2100.0, -900.0},
      focus_uv(1280.0, 720.0, pw, ph, 0.598, 0.243, 3.25),
  };
  const std::vector<Point2D> uvs = {
      {0.0, 0.0}, {1.0, 1.0}, {0.195, 0.26}, {0.598, 0.243}, {0.664, 0.347}, {0.887, 0.368},
  };

  for (const auto& view : views) {
    for (const auto& uv : uvs) {
      const Point2D pl = uv_to_plate(uv.x, uv.y, pw, ph);
      const Point2D uv_back = plate_to_uv(pl.x, pl.y, pw, ph);
      assert(std::fabs(uv_back.x - uv.x) < 1e-9);
      assert(std::fabs(uv_back.y - uv.y) < 1e-9);

      const Point2D sc = uv_to_screen(view, uv.x, uv.y, pw, ph);
      const Point2D uv_rt = screen_to_uv(view, sc.x, sc.y, pw, ph);
      assert(std::fabs(uv_rt.x - uv.x) < 1e-9);
      assert(std::fabs(uv_rt.y - uv.y) < 1e-9);
    }

    // Cursor-anchored zoom must hold the UV directly under the anchor point fixed!
    const double anchor_x = 640.0;
    const double anchor_y = 360.0;
    const Point2D before_uv = screen_to_uv(view, anchor_x, anchor_y, pw, ph);
    const MapView zoomed = zoom_at(view, 1.75, anchor_x, anchor_y);
    const Point2D after_uv = screen_to_uv(zoomed, anchor_x, anchor_y, pw, ph);
    assert(std::fabs(before_uv.x - after_uv.x) < 1e-9);
    assert(std::fabs(before_uv.y - after_uv.y) < 1e-9);
  }

  // focus_uv must center the target UV right at (vw/2, vh/2).
  const MapView focused = focus_uv(1280.0, 720.0, pw, ph, 0.598, 0.243, 2.5);
  const Point2D center_sc = uv_to_screen(focused, 0.598, 0.243, pw, ph);
  assert(std::fabs(center_sc.x - 640.0) < 1e-9);
  assert(std::fabs(center_sc.y - 360.0) < 1e-9);
}

void test_declutter_1x_2x_4x_and_causeway_cluster(const std::filesystem::path& repo_root) {
  const auto wm_path = repo_root / "game/data/world_map/world_map.json";
  AtlasMapModel model;
  std::string err;
  assert(parse_world_map_json(read_text_file(wm_path.string()), model, &err));

  // Add synthetic regional & local pins to verify zoom-band gating as well.
  MapPin regional_pin;
  regional_pin.id = "test_regional_pin";
  regional_pin.region_id = "test_regional_pin";
  regional_pin.title = "Regional marker";
  regional_pin.u = 0.30;
  regional_pin.v = 0.55;
  regional_pin.zoom_band = ZoomBand::Regional;
  regional_pin.priority = 40;

  MapPin local_pin;
  local_pin.id = "test_local_pin";
  local_pin.region_id = "test_local_pin";
  local_pin.title = "Local marker";
  local_pin.u = 0.32;
  local_pin.v = 0.60;
  local_pin.zoom_band = ZoomBand::Local;
  local_pin.priority = 30;

  auto pins = model.pins;
  pins.push_back(regional_pin);
  pins.push_back(local_pin);

  const int pw = model.plate.width;
  const int ph = model.plate.height;

  // --- 1x zoom (1672x941 viewport): Causeway 3 pins MUST collapse into 1 cluster badge,
  //     regional/local bands hidden, zero overlapping labels! ---
  {
    const MapView v1{1.0, 0.0, 0.0};
    const auto items = layout_pins(pins, v1, 1672.0, 941.0, pw, ph);
    assert_no_label_overlaps(items, "1x");

    bool found_causeway_cluster = false;
    bool found_regional = false;
    bool found_local = false;
    int total_members = 0;
    for (const auto& it : items) {
      total_members += static_cast<int>(it.member_ids.size());
      if (it.id == "causeway_island") {
        found_causeway_cluster = true;
        assert(it.is_cluster);
        assert(it.member_ids.size() == 3);
        assert(it.placement_confidence == PlacementConfidence::Overseer);
        assert(it.coord_confidence == CoordConfidence::Drafted);
        assert(it.label == "Causeway Island (3)");
      }
      if (it.id == "test_regional_pin") found_regional = true;
      if (it.id == "test_local_pin") found_local = true;
    }
    assert(found_causeway_cluster);
    assert(!found_regional);
    assert(!found_local);
    assert(total_members == 10);  // all 10 world pins accounted for (7 singles + 1 cluster of 3)
    assert(items.size() == 8);

    // Hit-test directly on the Causeway cluster badge.
    for (const auto& it : items) {
      if (it.id == "causeway_island") {
        auto hit = hit_test_layout(items, it.sx, it.sy);
        assert(hit.has_value());
        assert(items[*hit].id == "causeway_island");
      }
    }
  }

  // --- 2x zoom centered on Causeway Island: all 3 Causeway pins MUST expand cleanly
  //     with zero overlapping labels, regional band now visible, local band still hidden. ---
  {
    const MapView v2 = focus_uv(1400.0, 900.0, pw, ph, 0.598, 0.255, 2.0);
    const auto items = layout_pins(pins, v2, 1400.0, 900.0, pw, ph);
    assert_no_label_overlaps(items, "2x");

    int causeway_expanded = 0;
    bool found_regional = false;
    bool found_local = false;
    for (const auto& it : items) {
      assert(!it.is_cluster);  // at 2x, all pins are > 100 px apart
      if (it.id == "iron_conservatory" || it.id == "quicksilver_gallery" || it.id == "annex") {
        ++causeway_expanded;
        assert(it.placement_confidence == PlacementConfidence::Overseer);
        assert(it.coord_confidence == CoordConfidence::Drafted);
        assert(it.label_visible);
      }
      if (it.id == "test_regional_pin") found_regional = true;
      if (it.id == "test_local_pin") found_local = true;
    }
    assert(causeway_expanded == 3);
    assert(found_regional);
    assert(!found_local);
  }

  // --- 4x zoom centered on Causeway Island: all 3 Causeway pins + labels wide open,
  //     local band now visible, zero overlapping labels. ---
  {
    const MapView v4 = focus_uv(1400.0, 900.0, pw, ph, 0.598, 0.255, 4.0);
    const auto items = layout_pins(pins, v4, 1400.0, 900.0, pw, ph);
    assert_no_label_overlaps(items, "4x");

    int causeway_expanded = 0;
    bool found_local = false;
    for (const auto& it : items) {
      assert(!it.is_cluster);
      if (it.id == "iron_conservatory" || it.id == "quicksilver_gallery" || it.id == "annex") {
        ++causeway_expanded;
        assert(it.label_visible);
      }
      if (it.id == "test_local_pin") found_local = true;
    }
    assert(causeway_expanded == 3);
    assert(found_local);
  }

  // --- Undecided-only filter: keeps Sovereign Sanctum (inferred+drafted) + Causeway trio (drafted coords). ---
  {
    LayoutOptions opts;
    opts.undecided_only = true;
    opts.enable_clustering = false;
    const MapView v2 = focus_uv(1400.0, 900.0, pw, ph, 0.62, 0.28, 2.0);
    const auto items = layout_pins(model.pins, v2, 1400.0, 900.0, pw, ph, opts);
    assert(items.size() == 4);  // sovereign_sanctum + 3 causeway pins with drafted coords
  }
}

}  // namespace

int main() {
  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  test_sha256_vectors();
  test_plate_hash_guard_real_and_tampered(repo_root);
  test_lore_index_v0_json_parsing();
  test_coordinate_round_trips();
  test_declutter_1x_2x_4x_and_causeway_cluster(repo_root);
  std::cout << "atlas_core_tests: ALL PASSED\n";
  return 0;
}
