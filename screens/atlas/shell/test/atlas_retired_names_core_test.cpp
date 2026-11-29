// Qt-free core unit tests for Lore Atlas retired-fiction panel & retired-name search hits (#320).
// Verified against the committed lore_index_v0.json fixture and the captured live retired-rows
// concordance fixture (16 live `kind: "retired"` rows).
#include "dashboard/screens/atlas/shell/atlas_retired_names_model.hpp"

#include <fstream>
#include <iostream>
#include <sstream>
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

std::string read_text_file(const char* path) {
  std::ifstream in(path);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

}  // namespace

int main() {
  // 1. Parse committed lore_index_v0.json and captured retired-rows concordance fixture.
  const std::string index_json = read_text_file(RP_ATLAS_LORE_INDEX_FIXTURE);
  const std::string conc_json = read_text_file(RP_ATLAS_CONCORDANCE_RETIRED_FIXTURE);
  CHECK(!index_json.empty(), "Committed lore_index_v0.json fixture loaded");
  CHECK(!conc_json.empty(), "Captured lore_concordance_retired_sample.json fixture loaded");

  AtlasIndex idx;
  std::string err;
  CHECK(parse_lore_index_json(index_json, idx, &err), "parse_lore_index_json succeeds on v0 fixture");
  CHECK(idx.retired_names.size() == 4, "lore_index_v0.json parses all 4 retired_names entries");

  LoreConcordance conc;
  CHECK(parse_lore_concordance_json(conc_json, conc, &err),
        "parse_lore_concordance_json succeeds on retired concordance fixture");
  CHECK(conc.findings.size() == 16, "Retired concordance fixture holds all 16 live retired rows");

  // 2. Hard rule (#305 / #320): retired names NEVER resolve as live aliases!
  {
    CHECK(find_character(idx, "Lady Séraphine") == nullptr,
          "Retired 'Lady Séraphine' never resolves via find_character");
    CHECK(find_character(idx, "Séraphine") == nullptr,
          "Retired accented 'Séraphine' never resolves via find_character");
    CHECK(find_character(idx, "Quicksilver Mirror") == nullptr,
          "Retired 'Quicksilver Mirror' never resolves via find_character");
    CHECK(find_character(idx, "Starlit Weaver-Duelist") == nullptr,
          "Retired 'Starlit Weaver-Duelist' never resolves via find_character");
    // Meanwhile Squad 1's live ASCII "Seraphine" still resolves to her own live character, NOT aster.
    const auto* live_sera = find_character(idx, "Seraphine");
    CHECK(live_sera != nullptr && live_sera->id == "seraphine",
          "Live character 'Seraphine' still resolves strictly to Squad 1 seraphine");
  }

  // 3. Retired names panel grouping & formatting across all 16 live retired rows.
  {
    const auto summary = build_retired_names_summary(idx, &conc);
    CHECK(summary.total_groups == 4, "Summary groups into all 4 canonical retired names");
    CHECK(summary.total_occurrences == 16, "Summary accounts for all 16 retired concordance rows");

    bool saw_lady_sera = false;
    bool saw_starlit = false;
    bool saw_quicksilver = false;
    bool saw_sera = false;
    for (const auto& g : summary.groups) {
      // Occurrences inside every group must be sorted ascending by (file, line).
      bool sorted_ok = true;
      for (size_t i = 1; i < g.occurrences.size(); ++i) {
        const auto& prev = g.occurrences[i - 1];
        const auto& cur = g.occurrences[i];
        if (cur.file < prev.file || (cur.file == prev.file && cur.line < prev.line)) {
          sorted_ok = false;
        }
      }
      CHECK(sorted_ok, "Group occurrences sorted ascending by (file, line)");

      if (g.retired_name == "Lady Séraphine") {
        saw_lady_sera = true;
        CHECK(g.former_of_id == "aster" && g.current_entity_kind == "character",
              "Lady Séraphine maps to character 'aster'");
        CHECK(g.group_title == "Lady Séraphine → now Aster Kensington",
              "Lady Séraphine group title uses '→ now Aster Kensington'");
        CHECK(g.search_subtitle == "retired: was Boss 2's name → Aster Kensington",
              "Lady Séraphine search subtitle derives 'was Boss 2's name' from rule quote");
      } else if (g.retired_name == "Starlit Weaver-Duelist") {
        saw_starlit = true;
        CHECK(g.former_of_id == "charlotte" &&
                  g.group_title == "Starlit Weaver-Duelist → now Charlotte",
              "Starlit Weaver-Duelist maps to Charlotte");
      } else if (g.retired_name == "Quicksilver Mirror") {
        saw_quicksilver = true;
        CHECK(g.former_of_id == "aster" && !g.occurrences.empty(),
              "Quicksilver Mirror maps to Aster with concordance occurrences");
      } else if (g.retired_name == "Séraphine") {
        saw_sera = true;
        CHECK(g.former_of_id == "aster" && !g.occurrences.empty(),
              "Accented Séraphine maps to Aster with concordance occurrences");
      }
    }
    CHECK(saw_lady_sera && saw_starlit && saw_quicksilver && saw_sera,
          "All 4 live retired groups present in summary");

    // Groups sorted by occurrence count descending.
    for (size_t i = 1; i < summary.groups.size(); ++i) {
      CHECK(summary.groups[i - 1].occurrences.size() >= summary.groups[i].occurrences.size(),
            "Groups ordered by occurrence count descending");
    }

    // Accent-folded summary filtering.
    const auto f_sera = filter_retired_names_summary(summary, "seraphine");
    CHECK(f_sera.total_groups >= 2 && f_sera.total_occurrences > 0 &&
              f_sera.total_occurrences < 16,
          "ASCII 'seraphine' filters to Séraphine groups/mentions and excludes unrelated rows");
    const auto f_starlit = filter_retired_names_summary(summary, "starlit");
    CHECK(f_starlit.total_groups == 1 && f_starlit.groups[0].retired_name == "Starlit Weaver-Duelist",
          "Filtering by 'starlit' isolates Starlit Weaver-Duelist group");
    const auto f_file = filter_retired_names_summary(summary, "enemy_bible.md");
    CHECK(f_file.total_occurrences > 0 && f_file.total_occurrences < 16,
          "Filtering by filename narrows to matching occurrences only");
  }

  // 4. Muted retired-name search hits & Ctrl+K commands (accent-folded + never empty-query noise).
  {
    CHECK(search_retired_names(idx, "").empty() && search_retired_names(idx, "   ").empty(),
          "Empty search query returns 0 retired hits (never pollutes default Directory)");

    const auto hits_ascii = search_retired_names(idx, "Lady Seraphine");
    CHECK(hits_ascii.size() == 1 && hits_ascii[0].former_of_id == "aster" &&
              hits_ascii[0].subtitle == "retired: was Boss 2's name → Aster Kensington",
          "ASCII 'Lady Seraphine' produces muted hit jumping to Aster");

    const auto hits_accent = search_retired_names(idx, "Séraphine");
    CHECK(hits_accent.size() == 2 && hits_accent[0].former_of_id == "aster" &&
              hits_accent[1].former_of_id == "aster",
          "Accented 'Séraphine' matches both Lady Séraphine and Séraphine → Aster");

    const auto hits_starlit = search_retired_names(idx, "starlit");
    CHECK(hits_starlit.size() == 1 && hits_starlit[0].former_of_id == "charlotte",
          "'starlit' matches Starlit Weaver-Duelist → Charlotte");

    const auto cmds = build_retired_name_commands(idx);
    CHECK(cmds.size() == 4, "build_retired_name_commands exposes all 4 retired Ctrl+K entries");
    CHECK(retired_name_slug("Lady Séraphine") == "lady_seraphine",
          "retired_name_slug folds accents cleanly for stable Ctrl+K IDs");
  }

  // 5. Synthetic edge case: unlisted `kind: "retired"` concordance row still appears safely.
  {
    LoreConcordance extra = conc;
    ConcordanceFinding f;
    f.kind = "retired";
    f.file = "docs/design/bibles/lore_bible.md";
    f.anchor = "#draft";
    f.line = 99;
    f.context = "Old Codename Ghostly stayed retired.";
    f.text = "Codename Ghostly";
    f.entity_ids = {"charlotte"};
    extra.findings.push_back(f);

    const auto summary = build_retired_names_summary(idx, &extra);
    CHECK(summary.total_groups == 5 && summary.total_occurrences == 17,
          "Unlisted concordance retired row is preserved without silent drop");
  }

  if (g_failures > 0) {
    std::cerr << "atlas_retired_names_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_retired_names_core_tests: PASS\n";
  return 0;
}
