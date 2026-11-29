// Qt-free unit tests for Lore Atlas character sheet export model (#309).
#include "dashboard/screens/atlas/shell/atlas_char_sheet_model.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

using namespace rp::dashboard::atlas_shell;

namespace {

int g_failures = 0;

void check(bool cond, const char* msg, int line) {
  if (!cond) {
    std::cerr << "FAIL [line " << line << "]: " << msg << "\n";
    ++g_failures;
  }
}

#define CHECK(cond, msg) check((cond), (msg), __LINE__)

AtlasIndex make_sample_index() {
  AtlasIndex idx;

  AtlasRegion r1;
  r1.id = "iron_conservatory";
  r1.title = "The Iron Conservatory";
  r1.placement_confidence = "overseer";
  r1.coord_confidence = "drafted";
  idx.regions.push_back(r1);

  AtlasRegion r2;
  r2.id = "eastern_empire";
  r2.title = "Michiko's Former Eastern Empire";
  r2.placement_confidence = "overseer";
  r2.coord_confidence = "overseer_reviewed";
  idx.regions.push_back(r2);

  AtlasCharacter ch;
  ch.id = "charlotte";
  ch.name = "Charlotte";
  ch.kind = "playable";
  ch.squad = 1;
  ch.confidence = "doc";
  ch.aliases = {"Char"};
  ch.lore.file = "docs/design/bibles/lore_bible.md";
  ch.lore.anchor = "#5-character-roster";
  ch.lore.quote = "**Charlotte** — former student of the Conservatory.";
  ch.brief.file = "docs/design/characters/character_1_brief.md";
  ch.portrait.available = true;
  ch.portrait.tier = "T1";
  ch.portrait.path = "game/art/concepts/character-1/neutral-locked.jpg";
  ch.portrait.source.file = "game/art/concepts/character-1/neutral-locked.jpg";
  ch.links.push_back(CharacterRegionLink{"eastern_empire", "encounter", "doc", {}});
  ch.links.push_back(CharacterRegionLink{"iron_conservatory", "origin", "overseer", {}});
  idx.characters.push_back(ch);

  AtlasCharacter anon;
  anon.id = "childhood_friend";
  anon.name = "Charlotte's childhood friend";
  anon.kind = "anonymous";
  anon.confidence = "open";
  anon.portrait.available = false;
  idx.characters.push_back(anon);

  AtlasCharacter th;
  th.id = "thalassa";
  th.name = "Thalassa";
  th.kind = "boss";
  th.confidence = "doc";
  idx.characters.push_back(th);

  AtlasGraphEdge e1;
  e1.id = "e1";
  e1.from = "charlotte";
  e1.to = "thalassa";
  e1.style = "solid";
  e1.label = "mentor, then stage-1 boss";
  idx.graph_edges.push_back(e1);

  AtlasGraphEdge e2;
  e2.id = "e2";
  e2.from = "charlotte";
  e2.to = "childhood_friend";
  e2.style = "dashed";
  e2.label = "lost bond; romance optional";
  idx.graph_edges.push_back(e2);

  AtlasGraphEdge e3;
  e3.id = "e3";
  e3.from = "thalassa";
  e3.to = "charlotte";
  e3.style = "bidirectional";
  e3.label = "rivals";
  idx.graph_edges.push_back(e3);

  return idx;
}

OpenQuestionsReport make_sample_open_questions() {
  OpenQuestionsReport r;
  OpenQuestionGroup g;
  g.id = "charlotte";
  g.label = "Charlotte";
  g.oldest = "2026-11-07T10:00:00Z";
  for (int i = 0; i < 5; ++i) {
    OpenQuestionEntry e;
    e.file = "docs/design/characters/character_1_brief.md";
    e.line = 10 + i;
    e.quote = "Open question " + std::to_string(i);
    g.questions.push_back(e);
  }
  r.groups.push_back(g);
  return r;
}

void test_charlotte_normal_and_safe_share() {
  const AtlasIndex idx = make_sample_index();
  const OpenQuestionsReport oq = make_sample_open_questions();

  CharacterSheetData normal;
  std::string err;
  CHECK(build_character_sheet_data(idx, "charlotte", &oq, "2026-11-29", false, false, normal, &err),
        "build charlotte normal sheet succeeds");
  CHECK(normal.name == "Charlotte", "name preserved");
  CHECK(normal.kind_label == "Playable", "kind formatted");
  CHECK(normal.confidence == "Doc", "confidence formatted");
  CHECK(normal.bio_quote.find("**") == std::string::npos, "markdown emphasis stripped for display");
  CHECK(normal.portrait_state == PortraitVisualState::NormalHigherTier,
        "T1 portrait allowed when Safe Share is OFF");
  CHECK(normal.home_pins.size() == 2 && normal.home_pins[0].region_id == "iron_conservatory",
        "origin pin prioritized first ahead of encounter pin");
  CHECK(normal.relationships.size() == 3, "all 3 §7 relationships preserved with styles");
  CHECK(normal.relationships[0].style == "solid" && normal.relationships[0].style_label == "decided",
        "solid edge style preserved");
  CHECK(normal.relationships[1].style == "dashed" &&
            normal.relationships[1].style_label == "inferred",
        "dashed edge style preserved");
  CHECK(normal.relationships[1].label.find("romance optional") == std::string::npos,
        "mechanics clause stripped when show_mechanics == false (Rule 4)");
  CHECK(normal.open_questions_loaded && normal.open_questions_count == 5,
        "open questions count populated from #302 report");
  CHECK(normal.open_questions_summary == "Open questions: 5 (oldest 22 days)",
        "open questions summary formatted with exact age");
  CHECK(normal.source_citations.size() == 3, "Lore, Brief, and Portrait citations collected");

  CharacterSheetData safe;
  CHECK(build_character_sheet_data(idx, "charlotte", &oq, "2026-11-29", true, true, safe, &err),
        "build charlotte Safe Share sheet succeeds");
  CHECK(safe.portrait_state == PortraitVisualState::SafeMasked,
        "T1 portrait strictly SafeMasked when Safe Share is ON (Rule 7)");
  CHECK(safe.portrait_tier_badge == "T0 MASK", "Safe Share badge reports T0 MASK");
  CHECK(safe.relationships[1].label.find("romance optional") != std::string::npos,
        "mechanics clause preserved when show_mechanics == true");

  const auto [w1, h1] = compute_character_sheet_dimensions(safe, 1);
  const auto [w2, h2] = compute_character_sheet_dimensions(safe, 2);
  CHECK(w1 == 1200 && h1 >= 820 && h1 <= 2200, "1x dimensions within expected bounds");
  CHECK(w2 == 2400 && h2 == h1 * 2, "2x dimensions scale cleanly by 2");

  CHECK(default_character_sheet_filename("charlotte", "2026-11-29", 1, false) ==
            "atlas_character_2026-11-29_charlotte.png",
        "standard filename format");
  CHECK(default_character_sheet_filename("charlotte", "2026-11-29", 2, true) ==
            "atlas_character_2026-11-29_charlotte_safe_2x.png",
        "safe 2x filename format");
}

void test_anonymous_character_and_missing_id() {
  const AtlasIndex idx = make_sample_index();
  CharacterSheetData anon;
  CHECK(build_character_sheet_data(idx, "childhood_friend", nullptr, "2026-11-29", false, false,
                                   anon),
        "build anonymous character sheet succeeds");
  CHECK(anon.kind_label == "Anonymous", "anonymous kind label");
  CHECK(anon.portrait_state == PortraitVisualState::Missing, "anonymous portrait state is Missing");
  CHECK(anon.portrait_initials == "?", "anonymous character uses '?' monogram");
  CHECK(anon.home_pins.empty(), "anonymous character invents no home pin");
  CHECK(anon.source_citations.size() == 1 && anon.source_citations[0] == "?",
        "missing citations fall back cleanly to '?'");
  CHECK(anon.open_questions_summary == "Open questions: ?",
        "unloaded open-questions report renders '?'");

  CharacterSheetSpec spec;
  spec.scale = 1;
  spec.safe_share = true;
  spec.date_iso = "2026-11-29";
  const auto [w, h] = compute_character_sheet_dimensions(anon, 1);
  const auto cap = format_character_sheet_caption(anon, spec, w, h);
  CHECK(cap.badge_text == "INTERNAL ONLY", "caption badge is INTERNAL ONLY");
  CHECK(cap.right_text.find("Safe Share: T0 MASK") != std::string::npos,
        "caption right text marks Safe Share");

  std::string err;
  CHECK(!build_character_sheet_data(idx, "no_such_character", nullptr, "2026-11-29", false, false,
                                    anon, &err),
        "unknown character id returns false cleanly");
  CHECK(!err.empty(), "error message populated on unknown character id");
}

}  // namespace

int main() {
  test_charlotte_normal_and_safe_share();
  test_anonymous_character_and_missing_id();

  if (g_failures > 0) {
    std::cerr << g_failures << " check(s) FAILED\n";
    return EXIT_FAILURE;
  }
  std::cout << "atlas_char_sheet_core_tests: ALL PASSED\n";
  return EXIT_SUCCESS;
}
