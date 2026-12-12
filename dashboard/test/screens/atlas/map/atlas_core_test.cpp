#include "screens/atlas/map/atlas_model.hpp"
#include "world_map_test_support.hpp"

#include <cassert>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include "support/host_repo.hpp"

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
    // Guarantee no visible label covers ANY marker medallion OR character portrait pip shoulder!
    for (std::size_t j = 0; j < items.size(); ++j) {
      if (items[i].label_rect.intersects(items[j].marker_rect)) {
        std::cerr << "FAIL (" << context << "): label '" << items[i].label
                  << "' overlaps marker '" << items[j].id << "'\n";
        assert(false);
      }
      if (!items[j].pip_footprint_rect.empty() &&
          items[i].label_rect.intersects(items[j].pip_footprint_rect)) {
        std::cerr << "FAIL (" << context << "): label '" << items[i].label
                  << "' overlaps portrait pips of '" << items[j].id << "'\n";
        assert(false);
      }
    }
  }
}

void test_sha256_vectors() {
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
  const auto source = read_text_file(wm_path.string());
  assert(parse_world_map_json(source, model, &err));
  test::assert_world_map_pins(source, model);
  assert(model.plate.width == 1672);
  assert(model.plate.height == 941);
  assert(model.plate.sha256 ==
         "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be");

  const auto plate_abs = repo_root / model.plate.path;
  const PlateValidation ok_val = validate_plate_file(model.plate, plate_abs.string());
  assert(ok_val.ok);
  assert(ok_val.actual_width == 1672);
  assert(ok_val.actual_height == 941);
  assert(ok_val.actual_sha256 == model.plate.sha256);

  PlateSpec bad_hash = model.plate;
  bad_hash.sha256[0] = (bad_hash.sha256[0] == '0') ? 'f' : '0';
  const PlateValidation hash_fail = validate_plate_file(bad_hash, plate_abs.string());
  assert(!hash_fail.ok);
  assert(hash_fail.reason.find("SHA-256 mismatch") != std::string::npos);

  PlateSpec bad_size = model.plate;
  bad_size.width = 1600;
  const PlateValidation size_fail = validate_plate_file(bad_size, plate_abs.string());
  assert(!size_fail.ok);
  assert(size_fail.reason.find("size mismatch") != std::string::npos);

  PlateSpec empty_hash = model.plate;
  empty_hash.sha256.clear();
  const PlateValidation missing_fail =
      validate_plate_metadata(empty_hash, model.plate.sha256, 1672, 941);
  assert(!missing_fail.ok);

  const PlateValidation missing_file =
      validate_plate_file(model.plate, (repo_root / "game/art/does-not-exist.png").string());
  assert(!missing_file.ok);
}

void test_lore_index_v0_with_u1_portraits() {
  // Exact shape of Kimi Cross's U1 `/lore/index` v0 contract (index_version stays 0).
  const std::string sample = R"JSON({
    "index_version": 0,
    "plate": {
      "asset_id": "world_map.plate.base_map_locked",
      "path": "game/art/concepts/world-map/base-map-locked.png",
      "size": [1672, 941],
      "sha256": "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be"
    },
    "characters": [
      {
        "id": "sabine",
        "name": "Sabine",
        "kind": "playable",
        "confidence": "doc",
        "portrait": {
          "available": true,
          "path": "game/art/concepts/character-3/character_3-concept.jpg",
          "tier": "T0",
          "url_thumb": "/lore/portrait/sabine?size=thumb&safe=0",
          "url_full": "/lore/portrait/sabine?size=full&safe=0",
          "source": {"file": "game/art/concepts/character-3/character_3-concept.jpg", "manifest": null}
        }
      },
      {
        "id": "vaelen",
        "name": "Vaelen",
        "kind": "boss",
        "confidence": "doc",
        "portrait": {
          "available": true,
          "path": "game/art/concepts/boss-3/vaelen-combat.jpg",
          "tier": null,
          "url_thumb": "/lore/portrait/vaelen?size=thumb&safe=0",
          "url_full": "/lore/portrait/vaelen?size=full&safe=0",
          "source": {"file": "game/art/concepts/boss-3/vaelen-combat.jpg", "manifest": null}
        }
      },
      {
        "id": "thalassa",
        "name": "Thalassa",
        "kind": "boss",
        "confidence": "doc",
        "portrait": {
          "available": false,
          "path": null,
          "tier": null,
          "url_thumb": null,
          "url_full": null,
          "source": null
        }
      }
    ],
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
  assert(m.characters.size() == 3);

  // Portrait state classification (Rule 7): T0 stays normal under safe=1; null/T1/T2 masks!
  const MapCharacterInfo* sabine = m.find_character("sabine");
  assert(sabine != nullptr && sabine->portrait.available);
  assert(classify_portrait_state(sabine->portrait, false) == PortraitDisplayState::NormalT0);
  assert(classify_portrait_state(sabine->portrait, true) == PortraitDisplayState::NormalT0);

  const MapCharacterInfo* vaelen = m.find_character("vaelen");
  assert(vaelen != nullptr && vaelen->portrait.available && vaelen->portrait.tier.empty());
  assert(classify_portrait_state(vaelen->portrait, false) == PortraitDisplayState::NormalHigherTier);
  assert(classify_portrait_state(vaelen->portrait, true) == PortraitDisplayState::SafeMasked);

  const MapCharacterInfo* thalassa = m.find_character("thalassa");
  assert(thalassa != nullptr && !thalassa->portrait.available);
  assert(classify_portrait_state(thalassa->portrait, false) == PortraitDisplayState::Missing);
  assert(classify_portrait_state(thalassa->portrait, true) == PortraitDisplayState::Missing);

  assert(build_portrait_url("vaelen", "thumb", false) == "/lore/portrait/vaelen?size=thumb&safe=0");
  assert(build_portrait_url("vaelen", "thumb", true) == "/lore/portrait/vaelen?size=thumb&safe=1");
  assert(build_portrait_url("../etc", "thumb", false).empty());

  assert(character_monogram("Charlotte") == "CH");
  assert(character_monogram("client") == "?");
  assert(character_monogram("Thalassa", true) == "?");

  // Overseer picked pin medallions exist for all 10 regions.
  assert(!picked_pin_medallion_rel_path("iron_conservatory").empty());
  assert(!picked_pin_medallion_rel_path("sovereign_sanctum").empty());
  assert(picked_pin_medallion_rel_path("unknown_region").empty());

  assert(region_art_rel_path_data("iron_conservatory") == "atlas/regions/iron_conservatory.png");
  assert(region_art_rel_path_data("../bad").empty());
}

void test_region_art_layer_and_animation_math() {
  // Region art rules (U0 §5.2):
  // 1. Open regions NEVER allow region art.
  const RegionArtStyle open_s = compute_region_art_style(
      PlacementConfidence::Open, CoordConfidence::Unknown, 2.0, 0.80, false);
  assert(!open_s.allowed && open_s.effective_opacity == 0.0);

  // 2. Overseer + reviewed at 2x regional zoom -> full color (0 desat), 85% opacity.
  const RegionArtStyle ov_2x = compute_region_art_style(
      PlacementConfidence::Overseer, CoordConfidence::OverseerReviewed, 2.0, 0.80, false);
  assert(ov_2x.allowed && ov_2x.desaturation == 0.0);
  assert(std::fabs(ov_2x.effective_opacity - 0.85) < 0.02);

  // 3. Inferred region (The Sovereign Sanctum) -> 55% desaturation + <= 55% opacity ceiling!
  const RegionArtStyle inf_2x = compute_region_art_style(
      PlacementConfidence::Inferred, CoordConfidence::Drafted, 2.0, 1.0, false);
  assert(inf_2x.allowed);
  assert(std::fabs(inf_2x.desaturation - 0.55) < 1e-6);
  assert(inf_2x.effective_opacity <= 0.55 + 1e-6);

  // 4. 4x local zoom & nudge mode softly fade region art to ~35% so coastlines stay sharp.
  const RegionArtStyle ov_4x = compute_region_art_style(
      PlacementConfidence::Overseer, CoordConfidence::Drafted, 4.0, 0.80, false);
  assert(ov_4x.effective_opacity <= 0.36);
  const RegionArtStyle ov_nudge = compute_region_art_style(
      PlacementConfidence::Overseer, CoordConfidence::Drafted, 2.0, 0.80, true);
  assert(ov_nudge.effective_opacity <= 0.36);

  // Portrait pip zoom caps (U0 §3.2): 1 at 1x, 3 at 2x-4x.
  assert(max_pin_portrait_pips(1.0) == 1);
  assert(max_pin_portrait_pips(2.0) == 3);
  assert(max_pin_portrait_pips(4.0) == 3);

  // Pure OutCubic & InOutSine easing invariants (monotonic, bounded [0,1], zero overshoot).
  assert(ease_out_cubic(0.0) == 0.0);
  assert(ease_out_cubic(1.0) == 1.0);
  assert(ease_out_cubic(0.5) > 0.8 && ease_out_cubic(0.5) < 1.0);
  double prev = -1.0;
  for (int i = 0; i <= 20; ++i) {
    const double v = ease_out_cubic(i / 20.0);
    assert(v >= prev && v <= 1.0);
    prev = v;
  }
  assert(std::fabs(ease_in_out_sine(0.0) - 0.0) < 1e-9);
  assert(std::fabs(ease_in_out_sine(0.5) - 0.5) < 1e-9);
  assert(std::fabs(ease_in_out_sine(1.0) - 1.0) < 1e-9);

  // MapView fly-to interpolation endpoints & midpoint smoothness.
  const MapView v0 = fit_view(1280.0, 720.0, 1672, 941);
  const MapView v1 = focus_uv(1280.0, 720.0, 1672, 941, 0.598, 0.243, 2.5);
  const MapView vm = interpolate_map_view(v0, v1, 1280.0, 720.0, 1672, 941, 0.5);
  assert(vm.zoom > v0.zoom && vm.zoom < v1.zoom);
  const MapView vend = interpolate_map_view(v0, v1, 1280.0, 720.0, 1672, 941, 1.0);
  assert(std::fabs(vend.zoom - v1.zoom) < 1e-9);
  assert(std::fabs(vend.pan_x - v1.pan_x) < 1e-9);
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

    const double anchor_x = 640.0;
    const double anchor_y = 360.0;
    const Point2D before_uv = screen_to_uv(view, anchor_x, anchor_y, pw, ph);
    const MapView zoomed = zoom_at(view, 1.75, anchor_x, anchor_y);
    const Point2D after_uv = screen_to_uv(zoomed, anchor_x, anchor_y, pw, ph);
    assert(std::fabs(before_uv.x - after_uv.x) < 1e-9);
    assert(std::fabs(before_uv.y - after_uv.y) < 1e-9);
  }
}

void test_declutter_1x_2x_4x_with_medallions_and_pips(const std::filesystem::path& repo_root) {
  const auto wm_path = repo_root / "game/data/world_map/world_map.json";
  AtlasMapModel model;
  std::string err;
  assert(parse_world_map_json(read_text_file(wm_path.string()), model, &err));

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

  // 1x zoom: Causeway clusters to 1 badge, max 1 portrait pip per pin, zero label/pip overlaps!
  {
    const MapView v1{1.0, 0.0, 0.0};
    const auto items = layout_pins(pins, v1, 1672.0, 941.0, pw, ph);
    assert_no_label_overlaps(items, "1x-u4");

    bool found_causeway = false;
    for (const auto& it : items) {
      if (it.id == "causeway_island") {
        found_causeway = true;
        assert(it.is_cluster && it.member_ids.size() == 3);
      }
      if (it.id == "eastern_empire") {
        // Eastern empire has 4 linked characters -> 1 pip + 3 overflow at 1x!
        assert(it.pip_character_ids.size() == 1);
        assert(it.pip_overflow_count == 3);
      }
      assert(it.pip_character_ids.size() <= 1);
    }
    assert(found_causeway);
    test::assert_fit_zoom_members(pins, items);
  }

  // 2x zoom centered on Causeway Island: all 3 Causeway pins expand, up to 3 pips, zero overlaps!
  {
    const MapView v2 = focus_uv(1400.0, 900.0, pw, ph, 0.598, 0.255, 2.0);
    const auto items = layout_pins(pins, v2, 1400.0, 900.0, pw, ph);
    assert_no_label_overlaps(items, "2x-u4");

    int causeway_expanded = 0;
    for (const auto& it : items) {
      assert(!it.is_cluster);
      if (it.id == "iron_conservatory" || it.id == "quicksilver_gallery" || it.id == "annex") {
        ++causeway_expanded;
        assert(it.label_visible);
        assert(!it.pip_character_ids.empty());
      }
      if (it.id == "eastern_empire") {
        // At 2x, 4 characters -> 3 pips + 1 overflow!
        assert(it.pip_character_ids.size() == 3);
        assert(it.pip_overflow_count == 1);
      }
    }
    assert(causeway_expanded == 3);
  }

  // 4x zoom centered on Causeway Island: all 3 Causeway pins + pips wide open, zero overlaps!
  {
    const MapView v4 = focus_uv(1400.0, 900.0, pw, ph, 0.598, 0.255, 4.0);
    const auto items = layout_pins(pins, v4, 1400.0, 900.0, pw, ph);
    assert_no_label_overlaps(items, "4x-u4");

    int causeway_expanded = 0;
    for (const auto& it : items) {
      assert(!it.is_cluster);
      if (it.id == "iron_conservatory" || it.id == "quicksilver_gallery" || it.id == "annex") {
        ++causeway_expanded;
        assert(it.label_visible);
      }
    }
    assert(causeway_expanded == 3);
  }
}

void test_building_layer_parse_zoom_fade_and_hittest() {
  // Exact U8a (#283) building key shape inside both `/lore/index` and `world_map.json`.
  const std::string index_with_buildings = R"JSON({
    "index_version": 0,
    "plate": {
      "asset_id": "world_map.plate.base_map_locked",
      "path": "game/art/concepts/world-map/base-map-locked.png",
      "size": [1672, 941],
      "sha256": "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be"
    },
    "regions": [
      {
        "id": "iron_conservatory",
        "title": "The Iron Conservatory",
        "world_uv": [0.591, 0.243],
        "placement_confidence": "overseer",
        "coord_confidence": "drafted",
        "buildings": [
          {
            "id": "academy_courtyard",
            "title": "Academy Courtyard",
            "kind": "courtyard",
            "world_uv": [0.581, 0.254],
            "placement_confidence": "overseer",
            "coord_confidence": "drafted",
            "source": "lore_bible.md §5.3-5.4"
          },
          {
            "id": "velvet_salon",
            "title": "Velvet Salon",
            "kind": "salon",
            "world_uv": [0.606, 0.268],
            "placement_confidence": "overseer",
            "coord_confidence": "overseer_reviewed",
            "source": "lore_bible.md §3.1"
          }
        ]
      },
      {
        "id": "sovereign_sanctum",
        "title": "The Sovereign Sanctum",
        "world_uv": [0.664, 0.347],
        "placement_confidence": "inferred",
        "coord_confidence": "drafted",
        "buildings": [
          {
            "id": "sanctum_citadel",
            "title": "Sanctum Citadel",
            "kind": "citadel",
            "world_uv": [0.678, 0.354],
            "placement_confidence": "inferred",
            "coord_confidence": "drafted",
            "source": "Inferred pin architecture per U5 t659u"
          },
          {
            "id": "open_site",
            "title": "Unplaced Ruin",
            "kind": null,
            "world_uv": [0.690, 0.360],
            "placement_confidence": "open",
            "coord_confidence": "unknown",
            "source": "open"
          }
        ]
      }
    ]
  })JSON";

  AtlasMapModel m;
  std::string err;
  assert(parse_atlas_json(index_with_buildings, m, &err));
  assert(m.pins.size() == 2);
  assert(m.all_buildings().size() == 4);

  const MapBuilding* courtyard = m.find_building("iron_conservatory", "academy_courtyard");
  assert(courtyard != nullptr);
  assert(courtyard->title == "Academy Courtyard");
  assert(courtyard->kind == BuildingKind::Courtyard);
  assert(courtyard->placement_confidence == PlacementConfidence::Overseer);
  assert(courtyard->coord_confidence == CoordConfidence::Drafted);
  assert(courtyard->is_undecided());
  assert(courtyard->matches_query("courtyard"));

  const MapBuilding* salon = m.find_building("iron_conservatory", "velvet_salon");
  assert(salon != nullptr && !salon->is_undecided() && salon->kind == BuildingKind::Salon);

  const MapBuilding* citadel = m.find_building("sovereign_sanctum", "sanctum_citadel");
  assert(citadel != nullptr && citadel->placement_confidence == PlacementConfidence::Inferred &&
         citadel->kind == BuildingKind::Citadel);

  const MapBuilding* open_site = m.find_building("sovereign_sanctum", "open_site");
  assert(open_site != nullptr && open_site->kind == BuildingKind::Unknown);

  // Closed 13-token BuildingKind vocabulary (#291/#292) + null/unknown -> Unknown ("?").
  const std::vector<std::pair<std::string, BuildingKind>> kVocab = {
      {"academy", BuildingKind::Academy},
      {"courtyard", BuildingKind::Courtyard},
      {"salon", BuildingKind::Salon},
      {"gallery", BuildingKind::Gallery},
      {"compound", BuildingKind::Compound},
      {"hall", BuildingKind::Hall},
      {"ruins", BuildingKind::Ruins},
      {"spires", BuildingKind::Spires},
      {"shrine_gate", BuildingKind::ShrineGate},
      {"harbour_town", BuildingKind::HarbourTown},
      {"temple", BuildingKind::Temple},
      {"citadel", BuildingKind::Citadel},
      {"villa", BuildingKind::Villa},
  };
  std::set<std::string> seen_ids;
  for (const auto& [tok, expected_kind] : kVocab) {
    assert(parse_building_kind(tok) == expected_kind);
    assert(parse_building_kind("  " + tok + " ") == expected_kind);
    assert(building_kind_id(expected_kind) == tok);
    assert(!building_kind_label(expected_kind).empty());
    assert(building_kind_label(expected_kind) != "Unknown (?)");
    assert(seen_ids.insert(tok).second);
  }
  assert(seen_ids.size() == 13);
  assert(parse_building_kind("") == BuildingKind::Unknown);
  assert(parse_building_kind("null") == BuildingKind::Unknown);
  assert(parse_building_kind("invented_palace") == BuildingKind::Unknown);
  assert(building_kind_id(BuildingKind::Unknown) == "unknown");
  assert(building_kind_label(BuildingKind::Unknown) == "Unknown (?)");

  // Sprite paths strictly under $ROGUE_PLAY_DATA (`atlas/models/<region>/<building>.png` + `@2x.png`).
  assert(building_sprite_rel_path_data("iron_conservatory", "academy_courtyard") ==
         "atlas/models/iron_conservatory/academy_courtyard.png");
  assert(building_sprite_rel_path_data_2x("iron_conservatory", "academy_courtyard") ==
         "atlas/models/iron_conservatory/academy_courtyard@2x.png");
  assert(building_sprite_rel_path_data("../escape", "academy_courtyard").empty());
  assert(building_sprite_rel_path_data("iron_conservatory", "../bad").empty());
  assert(building_sprite_rel_path_data_2x("iron_conservatory", "../bad").empty());

  // Zoom fade-in curve (U8b #284 / U8f #292):
  // 1. Invisible at 1x and 1.5x (below kBuildingZoomFadeStart = 1.6x).
  {
    const auto s1 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                 CoordConfidence::Drafted, 1.0, false);
    assert(!s1.visible && s1.effective_opacity == 0.0);
    const auto s15 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                  CoordConfidence::Drafted, 1.5, false);
    assert(!s15.visible && s15.effective_opacity == 0.0);
  }

  // 2. Clearly readable right at 1.8x (>= 55% opacity, >= 30 px icon) and ramping to 100% by 2.35x-4x.
  {
    const auto s18 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                  CoordConfidence::Drafted, 1.8, false);
    const auto s20 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                  CoordConfidence::Drafted, 2.0, false);
    const auto s25 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                  CoordConfidence::Drafted, 2.5, false);
    const auto s40 = compute_building_layer_style(PlacementConfidence::Overseer,
                                                  CoordConfidence::Drafted, 4.0, false);
    assert(s18.visible && s18.effective_opacity >= 0.55 && s18.effective_opacity < s20.effective_opacity);
    assert(s18.marker_size_px >= 30.0);
    assert(s20.effective_opacity < s25.effective_opacity);
    assert(std::fabs(s25.effective_opacity - 1.0) < 1e-6);
    assert(std::fabs(s40.effective_opacity - 1.0) < 1e-6);
    assert(s40.marker_size_px > s25.marker_size_px);

    // Inferred building: 55% desaturated & capped <= 0.78 opacity, still readable at 1.8x.
    const auto inf18 = compute_building_layer_style(PlacementConfidence::Inferred,
                                                    CoordConfidence::Drafted, 1.8, false);
    assert(inf18.visible && inf18.effective_opacity >= 0.42 && inf18.effective_opacity <= 0.78);
    const auto inf25 = compute_building_layer_style(PlacementConfidence::Inferred,
                                                    CoordConfidence::Drafted, 2.5, false);
    assert(inf25.visible && inf25.sprite_allowed);
    assert(std::fabs(inf25.desaturation - 0.55) < 1e-6);
    assert(inf25.effective_opacity <= 0.78 + 1e-6);

    // Open building: NEVER allows sprite art (outline '?' only).
    const auto open25 = compute_building_layer_style(PlacementConfidence::Open,
                                                     CoordConfidence::Unknown, 2.5, false);
    assert(open25.visible && !open25.sprite_allowed);
  }

  // 3. Layout & hit-testing at 1x (empty), 1.8x (readable!), 2.5x, and 4x.
  const int pw = 1672;
  const int ph = 941;
  {
    const MapView v1{1.0, 0.0, 0.0};
    const auto b1 = layout_buildings(m.pins, v1, 1400.0, 900.0, pw, ph);
    assert(b1.empty());
    assert(!hit_test_buildings(b1, 500.0, 300.0).has_value());
  }
  {
    const MapView v18 = focus_uv(1400.0, 900.0, pw, ph, 0.591, 0.255, 1.8);
    const auto b18 = layout_buildings(m.pins, v18, 1400.0, 900.0, pw, ph);
    assert(b18.size() == 4);
    for (const auto& b : b18) assert(b.opacity >= 0.42);
  }
  {
    const MapView v25 = focus_uv(1400.0, 900.0, pw, ph, 0.591, 0.255, 2.5);
    BuildingLayoutOptions opts;
    opts.hovered_region_id = "iron_conservatory";
    opts.hovered_building_id = "academy_courtyard";
    const auto b25 = layout_buildings(m.pins, v25, 1400.0, 900.0, pw, ph, opts);
    assert(b25.size() == 4);

    // Hovered building paints last (topmost), preserves kind, and hits directly at its center.
    assert(b25.back().building_id == "academy_courtyard");
    assert(b25.back().kind == BuildingKind::Courtyard);
    assert(b25.back().hovered);
    const auto hit = hit_test_buildings(b25, b25.back().sx, b25.back().sy);
    assert(hit.has_value() && b25[*hit].building_id == "academy_courtyard");
    assert(!hit_test_buildings(b25, 10.0, 10.0).has_value());

    // Undecided-only filter hides overseer+reviewed Velvet Salon, keeps drafted/inferred/open.
    BuildingLayoutOptions u_opts;
    u_opts.undecided_only = true;
    const auto bu = layout_buildings(m.pins, v25, 1400.0, 900.0, pw, ph, u_opts);
    assert(bu.size() == 3);
    for (const auto& b : bu) assert(b.building_id != "velvet_salon");

    // Disabled layer yields zero buildings.
    BuildingLayoutOptions off_opts;
    off_opts.enabled = false;
    assert(layout_buildings(m.pins, v25, 1400.0, 900.0, pw, ph, off_opts).empty());
  }
}

}  // namespace

int main() {
  if (!rp::dashboard::test::host_has_world_map(RP_ATLAS_REPO_ROOT)) {
    return rp::dashboard::test::skip_without_host_data(RP_ATLAS_REPO_ROOT);
  }

  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  test_sha256_vectors();
  test_plate_hash_guard_real_and_tampered(repo_root);
  test_lore_index_v0_with_u1_portraits();
  test_region_art_layer_and_animation_math();
  test_coordinate_round_trips();
  test_declutter_1x_2x_4x_with_medallions_and_pips(repo_root);
  test_building_layer_parse_zoom_fade_and_hittest();
  std::cout << "atlas_core_tests: ALL PASSED\n";
  return 0;
}
