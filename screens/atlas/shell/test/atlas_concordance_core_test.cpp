#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"

#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS CONCORDANCE CORE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file_text(const std::filesystem::path& path) {
  std::ifstream fin(path, std::ios::binary);
  if (!fin) return {};
  return std::string((std::istreambuf_iterator<char>(fin)), std::istreambuf_iterator<char>());
}

std::filesystem::path locate_fixture() {
#ifdef RP_ATLAS_CONCORDANCE_FIXTURE
  {
    const std::filesystem::path p(RP_ATLAS_CONCORDANCE_FIXTURE);
    if (std::filesystem::exists(p)) return p;
  }
#endif
  for (const char* rel : {
           "dashboard/screens/atlas/shell/test/fixtures/lore_concordance_sample.json",
           "../dashboard/screens/atlas/shell/test/fixtures/lore_concordance_sample.json",
           "../../screens/atlas/shell/test/fixtures/lore_concordance_sample.json",
       }) {
    if (std::filesystem::exists(rel)) return rel;
  }
  return {};
}

}  // namespace

int main() {
  using namespace rp::dashboard::atlas_shell;

  // 1. Parse captured real concordance JSON fixture (in test tree, not lore).
  const auto fixture_path = locate_fixture();
  check(!fixture_path.empty(), "captured concordance JSON fixture exists in test tree");
  const std::string raw = read_file_text(fixture_path);
  check(!raw.empty(), "captured concordance JSON fixture is readable");

  LoreConcordance report;
  std::string err;
  check(parse_lore_concordance_json(raw, report, &err),
        "parse_lore_concordance_json parses captured fixture: " + err);
  check(report.entities.size() == 6, "captured fixture contains all 6 representative entities");
  check(report.findings.size() == 7, "captured fixture contains all 7 live near-miss findings");

  // 2. Character mentions ("charlotte"): grouped by file, sorted by file & ascending line.
  {
    const auto m = collect_entity_mentions(report, "charlotte", "character");
    check(m.entity_found && m.entity_id == "charlotte" && m.group == "characters",
          "collect_entity_mentions finds charlotte under characters");
    check(m.total_occurrences == 12 && m.file_groups.size() >= 3,
          "charlotte occurrences are grouped across multiple markdown files");
    check(m.near_miss_findings.empty() && m.other_findings.empty(),
          "charlotte has no spelling findings in captured fixture");

    for (size_t i = 0; i < m.file_groups.size(); ++i) {
      if (i > 0) {
        check(m.file_groups[i - 1].file < m.file_groups[i].file,
              "file groups are sorted lexicographically");
      }
      const auto& occs = m.file_groups[i].occurrences;
      check(!occs.empty(), "each file group has at least one occurrence");
      for (size_t j = 0; j < occs.size(); ++j) {
        check(!occs[j].file.empty() && occs[j].line > 0 && !occs[j].context.empty(),
              "each occurrence has file, positive line, and context");
        if (j > 0) {
          check(occs[j - 1].line <= occs[j].line,
                "occurrences within a file group are sorted by ascending line");
        }
      }
    }
  }

  // 3. Near-miss findings ("seraphine"): "Séraphine" shows as near_miss warnings.
  {
    const auto m = collect_entity_mentions(report, "seraphine", "character");
    check(m.entity_found && m.total_occurrences > 0, "seraphine entity mentions found");
    check(m.near_miss_findings.size() == 7,
          "seraphine collects all 7 live near-miss findings");
    for (const auto& f : m.near_miss_findings) {
      check(f.kind == "near_miss" && !f.file.empty() && f.line > 0 && !f.text.empty(),
            "near-miss finding keeps kind, file, line, and matched text");
    }
  }

  // 4. Building with mentions ("velvet_salon") & building with 0 mentions ("dead_capital").
  {
    const auto m = collect_entity_mentions(report, "velvet_salon", "building");
    check(m.entity_found && m.group == "buildings" && m.total_occurrences == 4 &&
              m.file_groups.size() == 2,
          "velvet_salon building has 4 occurrences grouped across 2 files");

    const auto empty_b = collect_entity_mentions(report, "dead_capital", "building");
    check(empty_b.entity_found && empty_b.total_occurrences == 0 && empty_b.file_groups.empty() &&
              empty_b.near_miss_findings.empty(),
          "dead_capital building reports 0 mentions cleanly");
  }

  // 5. Region ("iron_conservatory") and Faction ("charlottes_squad").
  {
    const auto reg = collect_entity_mentions(report, "iron_conservatory", "region");
    check(reg.entity_found && reg.group == "regions" && reg.total_occurrences > 0 &&
              !reg.file_groups.empty(),
          "iron_conservatory region mentions grouped cleanly");

    const auto fac = collect_entity_mentions(report, "charlottes_squad", "faction");
    check(fac.entity_found && fac.group == "factions" && fac.total_occurrences == 2,
          "charlottes_squad faction mentions collected cleanly");
  }

  // 6. Synthetic alias_mismatch + near_miss separation & malformed JSON guards.
  {
    const std::string synth = R"json({
      "entities": [
        {
          "id": "aster",
          "name": "Aster Kensington, PhD",
          "group": "characters",
          "aliases": ["Aster"],
          "occurrences": [
            {"file": "docs/a.md", "anchor": "#intro", "line": 20, "context": "Aster builds drones.", "text": "Aster"},
            {"file": "docs/a.md", "anchor": "#intro", "line": 5, "context": "Dr. Aster arrives.", "text": "Aster"}
          ]
        }
      ],
      "findings": [
        {"kind": "near_miss", "file": "docs/b.md", "anchor": "#notes", "line": 12, "context": "Astor worked here.", "text": "Astor", "entity_ids": ["aster"]},
        {"kind": "alias_mismatch", "file": "docs/c.md", "anchor": "#links", "line": 30, "context": "[Sabine](boss_2_brief.md)", "text": "Sabine", "entity_ids": ["aster"], "label_ids": ["sabine"]}
      ]
    })json";
    LoreConcordance syn;
    check(parse_lore_concordance_json(synth, syn, &err), "synthetic concordance parses cleanly");
    const auto m = collect_entity_mentions(syn, "aster", "character");
    check(m.file_groups.size() == 1 && m.file_groups[0].occurrences.size() == 2 &&
              m.file_groups[0].occurrences[0].line == 5 &&
              m.file_groups[0].occurrences[1].line == 20,
          "occurrences sort ascending by line inside each file group");
    check(m.near_miss_findings.size() == 1 && m.near_miss_findings[0].text == "Astor",
          "near_miss findings separated into near_miss_findings");
    check(m.other_findings.size() == 1 && m.other_findings[0].kind == "alias_mismatch",
          "alias_mismatch findings preserved in other_findings");

    LoreConcordance bad;
    std::string bad_err;
    check(!parse_lore_concordance_json("{\"entities\": []}", bad, &bad_err),
          "missing findings array fails loudly");
    check(!parse_lore_concordance_json("not json", bad, &bad_err),
          "invalid JSON fails loudly");
  }

  // 7. Context snippet cleaner, header formatter, and error formatter.
  {
    const std::string long_line =
        "Prefix text with **bold** and [`link`](../x.md) that goes on for a very long time "
        "before finally mentioning Velvet Salon in the middle of a detailed paragraph about "
        "nocturnal duelling academies and trailing details afterwards.";
    const std::string snip = format_mentions_context_snippet(long_line, "Velvet Salon", 90);
    check(snip.find('\n') == std::string::npos, "context snippet is strictly single-line");
    check(snip.find("**") == std::string::npos && snip.find("../x.md") == std::string::npos,
          "context snippet strips markdown bold/link clutter");
    check(snip.find("Velvet Salon") != std::string::npos,
          "context snippet windows around matched term");

    check(format_mentions_header(304, 0, false, false, false) == "▸ Mentions (304)",
          "collapsed header shows count");
    check(format_mentions_header(12, 7, true, false, false) == "▾ Mentions (12) · 7 warnings",
          "expanded header appends warning count");
    check(format_mentions_header(0, 0, false, true, false) == "▸ Mentions (…)",
          "loading header shows ellipsis");
    check(format_mentions_header(0, 0, true, false, true) == "▾ Mentions (!)",
          "error header shows alert marker");

    const std::string e0 = format_concordance_fetch_error(0, "Connection refused", "");
    check(e0.find("unreachable") != std::string::npos && e0.find("Connection refused") != std::string::npos,
          "HTTP 0 formats clear server-down message");
    const std::string e500 =
        format_concordance_fetch_error(500, "", "{\"error\":\"lore concordance is not servable\"}");
    check(e500.find("HTTP 500") != std::string::npos &&
              e500.find("lore concordance is not servable") != std::string::npos,
          "HTTP 500 extracts server JSON error detail");
    check(concordance_file_basename("docs/design/bibles/lore_bible.md") == "lore_bible.md",
          "concordance_file_basename extracts filename");
  }

  if (g_failures > 0) {
    std::cerr << "ATLAS CONCORDANCE CORE TESTS FAILED: " << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "atlas_concordance_core_tests: PASS\n";
  return 0;
}
