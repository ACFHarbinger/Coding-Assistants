// Qt-free unit tests for Atlas "changed since" map highlight mapper (#303).
#include "screens/atlas/map/atlas_change_highlight.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

using namespace rp::dashboard::atlas;

namespace {

int g_failures = 0;

void check(bool cond, const char* msg, int line) {
  if (!cond) {
    std::cerr << "FAIL [line " << line << "]: " << msg << "\n";
    ++g_failures;
  }
}

#define CHECK(cond, msg) check((cond), (msg), __LINE__)

AtlasMapModel make_sample_model() {
  AtlasMapModel m;
  m.plate.width = 1672;
  m.plate.height = 941;

  MapPin p1;
  p1.id = "iron_conservatory";
  p1.region_id = "iron_conservatory";
  p1.title = "Iron Conservatory";
  p1.u = 0.28;
  p1.v = 0.45;
  p1.characters.push_back(CharacterLink{"thalassa", "residence", "", "doc"});
  MapBuilding b1;
  b1.id = "velvet_salon";
  b1.region_id = "iron_conservatory";
  b1.title = "Velvet Salon";
  b1.u = 0.27;
  b1.v = 0.44;
  p1.buildings.push_back(b1);
  MapBuilding b2;
  b2.id = "academy_courtyard";
  b2.region_id = "iron_conservatory";
  b2.title = "Academy Courtyard";
  b2.u = 0.29;
  b2.v = 0.46;
  p1.buildings.push_back(b2);
  m.pins.push_back(p1);

  MapPin p2;
  p2.id = "eastern_island_offshoot";
  p2.region_id = "eastern_island_offshoot";
  p2.title = "Eastern Island Offshoot";
  p2.u = 0.85;
  p2.v = 0.32;
  p2.characters.push_back(CharacterLink{"yuzuki", "origin", "", "doc"});
  MapBuilding b3;
  b3.id = "hydrangea_temple";
  b3.region_id = "eastern_island_offshoot";
  b3.title = "Hydrangea Temple";
  b3.u = 0.86;
  b3.v = 0.33;
  p2.buildings.push_back(b3);
  m.pins.push_back(p2);

  MapPin p3;
  p3.id = "feline_homeland";
  p3.region_id = "feline_homeland";
  p3.title = "Feline Homeland";
  p3.u = 0.14;
  p3.v = 0.28;
  m.pins.push_back(p3);

  return m;
}

const char* kSampleChangesJson = R"json({
  "since": "HEAD~20",
  "head": "fc45aa1200000000000000000000000000000000",
  "changes": [
    {
      "commit": "717cd3c8aaaa1111bbbb2222cccc3333dddd4444",
      "date": "2026-11-28T16:43:37+00:00",
      "author": "Afonso",
      "subject": "feat(data,atlas): add closed building kind vocabulary",
      "files": ["game/data/world_map/world_map.json"],
      "entities": [
        {"id": "iron_conservatory", "kind": "region"},
        {"id": "velvet_salon", "kind": "building"},
        {"id": "unknown_site", "kind": "building"},
        {"id": "unknown_region", "kind": "region"},
        {"id": "charlottes_squad", "kind": "faction"}
      ]
    },
    {
      "commit": "3c01fefa99998888777766665555444433332222",
      "date": "2026-11-27T11:20:00+00:00",
      "author": "Claude",
      "subject": "docs(squad-2): mark Squad 2 complete with Yuzuki",
      "files": ["docs/design/characters/yuzuki.md"],
      "entities": [
        {"id": "yuzuki", "kind": "character"}
      ]
    },
    {
      "commit": "1111222233334444555566667777888899990000",
      "date": "2026-11-25T09:00:00+00:00",
      "author": "Afonso",
      "subject": "docs(lore): refine Conservatory courtyard and island temple",
      "files": ["docs/design/bibles/lore_bible.md"],
      "entities": [
        {"id": "iron_conservatory", "kind": "region"},
        {"id": "iron_conservatory/academy_courtyard", "kind": "building"},
        {"id": "hydrangea_temple", "kind": "building"}
      ]
    }
  ]
})json";

void test_full_window_mapping() {
  const AtlasMapModel model = make_sample_model();
  MapChangeHighlights hl;
  std::string err;
  CHECK(parse_and_map_changes_json(kSampleChangesJson, model, hl, {}, {}, {}, &err),
        "parse full changes payload succeeds");
  CHECK(hl.since_label == "HEAD~20", "since label preserved from payload");
  CHECK(!hl.has_selected_commit(), "no selected commit in full window mode");
  CHECK(hl.pins.size() == 2, "two pins highlighted (iron_conservatory direct + eastern_island via yuzuki)");
  CHECK(hl.buildings.size() == 3, "three buildings highlighted (bare + qualified ids)");
  CHECK(hl.find_pin("feline_homeland") == nullptr, "untouched pin is not highlighted");

  const auto* ic = hl.find_pin("iron_conservatory");
  CHECK(ic != nullptr, "iron_conservatory highlighted");
  if (ic) {
    CHECK(ic->short_sha == "717cd3c8", "newest commit wins for iron_conservatory");
    CHECK(ic->date_short == "2026-11-28", "date formatted YYYY-MM-DD");
    CHECK(ic->commit_count == 2, "iron_conservatory touched by 2 commits");
    CHECK(!ic->via_character, "direct region hit clears via_character");
    CHECK(format_change_hover_header(*ic) == "Changed 2026-11-28 · 717cd3c8 (+1 earlier)",
          "hover header formats date, short sha, and earlier count");
  }

  const auto* ei = hl.find_pin("eastern_island_offshoot");
  CHECK(ei != nullptr, "eastern_island_offshoot highlighted via linked character yuzuki");
  if (ei) {
    CHECK(ei->short_sha == "3c01fefa", "yuzuki commit attributed");
    CHECK(ei->via_character, "via_character marked true");
    CHECK(ei->via_char_ids.size() == 1 && ei->via_char_ids[0] == "yuzuki", "via_char_ids tracks yuzuki");
    const std::string subj = format_change_hover_subject(*ei);
    CHECK(subj.find("Yuzuki") != std::string::npos && subj.find("[via yuzuki]") != std::string::npos,
          "hover subject includes commit subject and linked character tag");
  }

  CHECK(hl.find_building("iron_conservatory", "velvet_salon") != nullptr,
        "bare building id resolved to region/building key");
  CHECK(hl.find_building("iron_conservatory", "academy_courtyard") != nullptr,
        "qualified region/building id resolved");
  CHECK(hl.find_building("eastern_island_offshoot", "hydrangea_temple") != nullptr,
        "older bare building id resolved");
}

void test_single_commit_filter() {
  const AtlasMapModel model = make_sample_model();
  MapChangeHighlights hl;
  std::string err;
  CHECK(parse_and_map_changes_json(kSampleChangesJson, model, hl, "3c01fefa", {}, {}, &err),
        "single-commit prefix filter succeeds");
  CHECK(hl.has_selected_commit(), "selected commit flag set");
  CHECK(hl.selected_commit_short_sha == "3c01fefa", "selected short sha");
  CHECK(hl.selected_commit_date_short == "2026-11-27", "selected commit date");
  CHECK(hl.pins.size() == 1, "only 1 pin highlighted for Yuzuki commit");
  CHECK(hl.find_pin("eastern_island_offshoot") != nullptr, "eastern_island_offshoot highlighted");
  CHECK(hl.find_pin("iron_conservatory") == nullptr, "iron_conservatory excluded for Yuzuki commit");
  CHECK(hl.buildings.empty(), "no buildings highlighted for character-only commit");
  CHECK(format_change_layers_label(hl) == "Changed in 3c01fefa", "layers label reflects selected commit");
  CHECK(format_change_legend_label(hl) == "Changed in 3c01fefa (1 pin)", "legend label reflects count");
}

void test_date_cutoff_and_cluster_lookup() {
  const AtlasMapModel model = make_sample_model();
  MapChangeHighlights hl;
  CHECK(parse_and_map_changes_json(kSampleChangesJson, model, hl, {}, "2026-11-27", "2026-11-27"),
        "date cutoff parse succeeds");
  CHECK(hl.since_label == "2026-11-27", "override label used for date cutoff");
  CHECK(hl.buildings.size() == 1, "only velvet_salon changed on/after 2026-11-27");
  CHECK(hl.find_building("iron_conservatory", "academy_courtyard") == nullptr,
        "2026-11-25 building filtered out by cutoff");

  // Cluster lookup picks the newest member commit.
  LaidOutItem cluster;
  cluster.id = "causeway_island";
  cluster.is_cluster = true;
  cluster.member_ids = {"feline_homeland", "eastern_island_offshoot", "iron_conservatory"};
  const auto* cl_info = hl.find_item(cluster);
  CHECK(cl_info != nullptr && cl_info->short_sha == "717cd3c8",
        "cluster lookup resolves newest changed member commit");
}

void test_malformed_json_rejected() {
  const AtlasMapModel model = make_sample_model();
  MapChangeHighlights hl;
  std::string err;
  CHECK(!parse_and_map_changes_json("{not valid", model, hl, {}, {}, {}, &err),
        "malformed JSON fails cleanly");
  CHECK(!err.empty(), "error message populated on malformed JSON");
  CHECK(!parse_and_map_changes_json("{\"head\":\"abc\"}", model, hl, {}, {}, {}, &err),
        "missing changes array fails cleanly");
}

}  // namespace

int main() {
  test_full_window_mapping();
  test_single_commit_filter();
  test_date_cutoff_and_cluster_lookup();
  test_malformed_json_rejected();

  if (g_failures > 0) {
    std::cerr << g_failures << " check(s) FAILED\n";
    return EXIT_FAILURE;
  }
  std::cout << "atlas_change_highlight_core_tests: ALL PASSED\n";
  return EXIT_SUCCESS;
}
