#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/atlas/common/atlas_json.hpp"

#include <clocale>
#include <cmath>

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS SHELL CORE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

constexpr const char* kSampleLoreIndexV0 = R"json({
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
      "aliases": ["Iron Conservatory"],
      "description": "Stage 1. Nocturnal duelling academy on the causeway island.",
      "world_uv": [0.598, 0.243],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {
          "id": "thalassa",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_1_brief.md (stage-1 boss)"
        },
        {
          "id": "mystery_visitor",
          "role": "",
          "confidence": "open",
          "source": "open lore question"
        }
      ]
    },
    {
      "id": "quicksilver_gallery",
      "title": "The Quicksilver Gallery",
      "aliases": ["Quicksilver Gallery"],
      "description": "Stage 2. Mirrored gallery on the causeway island.",
      "world_uv": [0.606, 0.258],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": []
    },
    {
      "id": "annex",
      "title": "The Annex",
      "aliases": ["Annex"],
      "description": "Squad home base on the causeway island.",
      "world_uv": [0.627, 0.260],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {
          "id": "aster",
          "role": "residence",
          "confidence": "overseer",
          "source": "docs/design/bibles/lore_bible.md §2"
        }
      ]
    },
    {
      "id": "sovereign_sanctum",
      "title": "The Sovereign Sanctum",
      "aliases": ["Sanctum", "Sovereign Sanctum"],
      "description": "Stage 3. Position inferred west of the eastern empire.",
      "world_uv": [0.664, 0.347],
      "placement_confidence": "inferred",
      "coord_confidence": "drafted",
      "source": "inferred (Rogue Play draft)",
      "characters": [
        {
          "id": "vaelen",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_3_brief.md (Boss 3)"
        }
      ]
    }
  ],
  "characters": [
    {
      "id": "thalassa",
      "name": "Thalassa",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Grand Arbiter Thalassa"],
      "brief": {
        "file": "docs/design/characters/boss_1_brief.md",
        "anchor": "#boss-1-design-brief",
        "quote": "Grand Arbiter Thalassa",
        "line": null
      },
      "lore": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#61-grand-arbiter-thalassa",
        "quote": "**Name:** **Thalassa**",
        "line": null
      },
      "links": [
        {
          "region_id": "iron_conservatory",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_1_brief.md"
        }
      ]
    },
    {
      "id": "charlotte",
      "name": "Charlotte",
      "kind": "playable",
      "squad": 1,
      "confidence": "overseer",
      "aliases": [],
      "brief": null,
      "lore": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#charlotte",
        "quote": "Charlotte leads Squad 1",
        "line": 42
      },
      "portrait": {
        "available": true,
        "tier": "T0",
        "path": "game/art/concepts/character-1/neutral-locked.jpg",
        "url_thumb": "/lore/portrait/charlotte?size=thumb&safe=0",
        "url_full": "/lore/portrait/charlotte?size=full&safe=0",
        "source": {"file": "game/art/concepts/character-1/neutral-locked.jpg", "manifest": null}
      },
      "links": []
    }
  ],
  "factions": [
    {
      "id": "charlottes_squad",
      "name": "Charlotte's squad",
      "confidence": "inferred",
      "members": ["charlotte", "thalassa"],
      "source": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#41-charlottes-squad",
        "quote": "A military team",
        "line": null
      }
    }
  ],
  "graph": {
    "source_anchor": "#7-relationship-map",
    "nodes": [
      {"id": "charlotte", "display": "Charlotte", "mermaid_id": "Charlotte", "kind": "playable", "subgraph": "playable", "line": null},
      {"id": "thalassa", "display": "Thalassa", "mermaid_id": "Thalassa", "kind": "boss", "subgraph": "bosses", "line": null}
    ],
    "edges": [
      {
        "id": "e02",
        "key": "6582059f1b438800",
        "from": "thalassa",
        "to": "charlotte",
        "label": "mentor, then stage-1 boss",
        "style": "solid",
        "source": {
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#7-relationship-map",
          "quote": "Thalassa -->|mentor, then stage-1 boss| Charlotte",
          "line": null
        }
      },
      {
        "id": "e99",
        "key": "0000000000000099",
        "from": "charlotte",
        "to": "thalassa",
        "label": "guilt over the leaving",
        "style": "dashed",
        "source": {
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#7-relationship-map",
          "quote": "Charlotte -.->|guilt over the leaving| Thalassa",
          "line": null
        }
      }
    ],
    "subgraphs": [
      {"id": "playable", "label": "Playable", "members": ["Charlotte"]}
    ]
  }
})json";

void test_parse_and_lookups() {
  using namespace rp::dashboard::atlas_shell;
  AtlasIndex idx;
  std::string err;
  check(parse_lore_index_json(kSampleLoreIndexV0, idx, &err), "parses /lore/index v0 JSON: " + err);
  check(idx.index_version == 0, "index_version == 0");
  check(idx.plate.width == 1672 && idx.plate.height == 941, "plate dimensions parsed");
  check(idx.regions.size() == 4, "4 regions parsed");
  check(idx.characters.size() == 2, "2 characters parsed");
  check(idx.factions.size() == 1, "1 faction parsed");
  check(idx.graph_edges.size() == 2, "2 graph edges parsed");

  // Alias and case-insensitive lookups.
  const auto* sanctum = find_region(idx, "Sanctum");
  check(sanctum != nullptr && sanctum->id == "sovereign_sanctum", "find_region matches alias");
  check(sanctum && sanctum->placement_confidence == "inferred" &&
            sanctum->coord_confidence == "drafted",
        "split placement_confidence and coord_confidence preserved");
  check(sanctum && is_region_undecided(*sanctum), "inferred+drafted region marked undecided");

  const auto* thal = find_character(idx, "Grand Arbiter Thalassa");
  check(thal != nullptr && thal->id == "thalassa", "find_character matches alias");

  // Untyped link renders as "?" (Roadmap Rule 5: never invent canon).
  const auto* cons = find_region(idx, "iron_conservatory");
  check(cons != nullptr && cons->characters.size() == 2, "conservatory has 2 character links");
  if (cons && cons->characters.size() == 2) {
    check(display_role(cons->characters[0].role) == "encounter", "typed role preserved");
    check(display_role(cons->characters[1].role) == "?", "missing role renders as '?'");
    check(cons->characters[0].source.file == "docs/design/characters/boss_1_brief.md",
          "string source extracts repo-relative file path");
  }

  // Causeway Island (3) canonical order.
  const auto cw = causeway_cluster_members(idx);
  check(cw.size() == 3, "causeway_cluster_members returns 3 Causeway sites");
  if (cw.size() == 3) {
    check(cw[0]->id == "iron_conservatory" && cw[1]->id == "quicksilver_gallery" &&
              cw[2]->id == "annex",
          "causeway members ordered canonically");
  }

  // Cross-references.
  const auto thal_regions = regions_for_character(idx, "thalassa");
  check(thal_regions.size() == 1 && thal_regions[0].region_id == "iron_conservatory",
        "regions_for_character resolves deduplicated linked regions");
  const auto thal_edges = edges_for_entity(idx, "thalassa");
  check(thal_edges.size() == 2, "edges_for_entity finds incoming and outgoing §7 edges");
  const auto thal_factions = factions_for_character(idx, "thalassa");
  check(thal_factions.size() == 1 && thal_factions[0]->id == "charlottes_squad",
        "factions_for_character finds member factions");

  // Mechanics text detector (Roadmap Rule 4).
  check(is_mechanics_text("[H] pair-gate trigger"), "detects [H] mechanics label");
  check(is_mechanics_text("mentor, then stage-1 boss"), "detects stage-1 mechanics tag");
  check(!is_mechanics_text("guilt over the leaving"), "pure lore relationship stays visible");
  check(is_mechanics_text("Sterile field gate; romance optional"), "pair-gate title is mechanics");
  check(lore_label("Sterile field gate; romance optional").empty(), "gate-only label empties");
  check(lore_label("mentor, then stage-1 boss") == "mentor", "stage clause stripped");
  check(lore_label("Colourfast gate; strength and size partners") == "strength and size partners",
        "gate stripped, lore kept");
  check(lore_label("recruited after the failed hit; later Comrades or Dating parity") ==
            "recruited after the failed hit",
        "route parity note stripped");
  check(lore_label("brand, care, willing devotion") == "brand, care, willing devotion",
        "pure lore label unchanged");
  check(!is_mechanics_text("investigation scholar"), "a word ending in 'gate' inside lore is fine");

  // Numbers parse in the C locale even under a decimal-comma LC_NUMERIC (the overseer's pt_PT).
  if (std::setlocale(LC_NUMERIC, "pt_PT.UTF-8") != nullptr) {
    rp::dashboard::atlas_json::JsonValue v;
    check(rp::dashboard::atlas_json::parse_json("[0.195, 1e-2]", v), "parse under pt_PT");
    check(v.as_array() && std::abs((*v.as_array())[0].as_double() - 0.195) < 1e-12,
          "0.195 reads as 0.195 under pt_PT");
    std::setlocale(LC_NUMERIC, "C");
  }
}

void test_deep_links_and_errors() {
  using namespace rp::dashboard::atlas_shell;
  const auto pin_uri = format_atlas_pin_uri("sovereign_sanctum");
  check(pin_uri == "#/atlas?pin=sovereign_sanctum", "format_atlas_pin_uri exact format");
  const auto pin_req = rp::dashboard::parse_navigation_uri(pin_uri);
  const auto pin_route = parse_atlas_route(pin_req);
  check(pin_route.pin_id == "sovereign_sanctum" && pin_route.view == AtlasViewMode::Map,
        "parse_atlas_route decodes pin deep link");

  const auto who_uri = format_atlas_character_uri("thalassa", AtlasViewMode::Graph);
  const auto who_req = rp::dashboard::parse_navigation_uri(who_uri);
  const auto who_route = parse_atlas_route(who_req);
  check(who_route.who_id == "thalassa" && who_route.view == AtlasViewMode::Graph,
        "parse_atlas_route decodes who + graph view");

  const auto err500 =
      format_lore_fetch_error(500, "Internal Server Error", R"({"error":"lore index is not servable"})");
  check(err500.find("500") != std::string::npos &&
            err500.find("lore index is not servable") != std::string::npos,
        "format_lore_fetch_error surfaces HTTP 500 JSON error");

  const auto err0 = format_lore_fetch_error(0, "Connection refused", "");
  check(err0.find("unreachable") != std::string::npos &&
            err0.find("Connection refused") != std::string::npos,
        "format_lore_fetch_error handles offline control server");
}

void test_source_resolution_and_sha256() {
  using namespace rp::dashboard::atlas_shell;
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_shell_core_test";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp / "docs" / "design", ec);
  const auto doc = tmp / "docs" / "design" / "sample.md";
  {
    std::ofstream out(doc);
    out << "# Title\n\n## 6.1 Grand Arbiter Thalassa\nLine four\n**Name:** **Thalassa**\n";
  }

  const auto ok_res = resolve_source_path(tmp, "docs/design/sample.md");
  check(ok_res.ok && ok_res.exists, "resolve_source_path accepts valid repo-relative doc");

  const auto trav_res = resolve_source_path(tmp, "../../etc/passwd");
  check(!trav_res.ok, "resolve_source_path rejects '..' traversal");

  const auto abs_res = resolve_source_path(tmp, "/workspace/box_only.md");
  check(!abs_res.ok, "resolve_source_path rejects absolute/box-only path");

  SourceRef ref;
  ref.file = "docs/design/sample.md";
  ref.quote = "**Name:** **Thalassa**";
  check(locate_source_line(ok_res.absolute_path, ref) == 5,
        "locate_source_line finds exact quote line");

  SourceRef anchor_ref;
  anchor_ref.file = "docs/design/sample.md";
  anchor_ref.anchor = "#61-grand-arbiter-thalassa";
  check(locate_source_line(ok_res.absolute_path, anchor_ref) == 3,
        "locate_source_line falls back to heading anchor");

  std::filesystem::remove_all(tmp, ec);
}

void test_u3_portraits_prose_gaps_and_motion() {
  using namespace rp::dashboard::atlas_shell;
  AtlasIndex idx;
  std::string err;
  check(parse_lore_index_json(kSampleLoreIndexV0, idx, &err), "U3 parses index with portrait block");

  const auto* ch = find_character(idx, "charlotte");
  const auto* th = find_character(idx, "thalassa");
  check(ch != nullptr && ch->portrait.available && ch->portrait.tier == "T0",
        "Charlotte portrait parsed verbatim from U1 block");
  check(th != nullptr && !th->portrait.available,
        "Missing portrait defaults to available=false");

  if (ch) {
    check(portrait_visual_state(ch->portrait, false) == PortraitVisualState::NormalT0,
          "T0 portrait state NormalT0 when Safe Share OFF");
    check(portrait_visual_state(ch->portrait, true) == PortraitVisualState::NormalT0,
          "Provably T0 portrait passes Safe Share ON");
    check(portrait_request_path(*ch, "full", true) == "/lore/portrait/charlotte?size=full&safe=1",
          "portrait_request_path builds safe=1 URL");
    check(portrait_request_path(*ch, "thumb", false) == "/lore/portrait/charlotte?size=thumb&safe=0",
          "portrait_request_path builds thumb safe=0 URL");
  }

  AtlasPortrait null_tier;
  null_tier.available = true;
  null_tier.tier = "";
  check(portrait_visual_state(null_tier, false) == PortraitVisualState::NormalHigherTier,
        "Unknown/null tier allowed when Safe Share OFF");
  check(portrait_visual_state(null_tier, true) == PortraitVisualState::SafeMasked,
        "Unknown/null tier masks under Safe Share ON (Rule 7 safety default)");
  check(portrait_tier_badge(null_tier, true) == "T0 MASK",
        "Masked portrait badge displays T0 MASK");
  check(portrait_tier_badge(null_tier, false) == "?",
        "Unknown tier never guessed in badge");

  AtlasPortrait missing;
  missing.available = false;
  check(portrait_visual_state(missing, false) == PortraitVisualState::Missing &&
            portrait_tier_badge(missing, false) == "?",
        "Unavailable portrait reports Missing and '?' badge");

  // Display-only markdown stripping (Rule 1).
  check(clean_lore_prose_for_display("**Name:** **Thalassa** (Greek, the sea)") ==
            "Name: Thalassa (Greek, the sea)",
        "clean_lore_prose_for_display strips raw ** emphasis markers");
  check(character_initials("Grand Arbiter Thalassa") == "Th",
        "character_initials skips honorific titles");
  check(character_initials("Charlotte") == "Ch", "character_initials builds clean 2-char monogram");

  // Picked pin medallion mapping + Open Gaps + Motion Off duration.
  check(picked_pin_medallion_rel_path("iron_conservatory") ==
            "game/art/concepts/world-map/pins/iron-conservatory-1.jpg",
        "picked_pin_medallion_rel_path returns Overseer pick for Conservatory");
  const auto gaps = collect_open_gaps(idx);
  check(!gaps.empty(), "collect_open_gaps finds undecided regions and missing portraits");
  check(effective_anim_duration_ms(kAnimDrawerSlideMs, true) == 180 &&
            effective_anim_duration_ms(kAnimDrawerSlideMs, false) == 0,
        "effective_anim_duration_ms snaps to 0 ms when animations are OFF");
}

}  // namespace

int main() {
  test_parse_and_lookups();
  test_deep_links_and_errors();
  test_source_resolution_and_sha256();
  test_u3_portraits_prose_gaps_and_motion();
  if (g_failures > 0) {
    std::cerr << "atlas_shell_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_shell_core_tests: PASS\n";
  return 0;
}
