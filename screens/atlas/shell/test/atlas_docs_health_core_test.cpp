#include "dashboard/screens/atlas/shell/atlas_docs_health_model.hpp"

#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS DOCS HEALTH CORE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file_text(const std::filesystem::path& path) {
  std::ifstream fin(path, std::ios::binary);
  if (!fin) return {};
  return std::string((std::istreambuf_iterator<char>(fin)), std::istreambuf_iterator<char>());
}

std::filesystem::path locate_fixture(const char* macro_path, const char* rel_suffix) {
  if (macro_path && macro_path[0] != '\0') {
    const std::filesystem::path p(macro_path);
    if (std::filesystem::exists(p)) return p;
  }
  for (const char* prefix : {
           "dashboard/screens/atlas/shell/test/fixtures/",
           "../dashboard/screens/atlas/shell/test/fixtures/",
           "../../screens/atlas/shell/test/fixtures/",
       }) {
    const std::filesystem::path p = std::string(prefix) + rel_suffix;
    if (std::filesystem::exists(p)) return p;
  }
  return {};
}

}  // namespace

int main() {
  using namespace rp::dashboard::atlas_shell;

  // 1. Parse captured docs-links JSON fixture (in test tree, not lore).
#ifdef RP_ATLAS_DOCS_LINKS_FIXTURE
  const auto docs_fixture =
      locate_fixture(RP_ATLAS_DOCS_LINKS_FIXTURE, "lore_docs_links_sample.json");
#else
  const auto docs_fixture = locate_fixture("", "lore_docs_links_sample.json");
#endif
  check(!docs_fixture.empty(), "captured docs-links JSON fixture exists in test tree");
  const std::string raw = read_file_text(docs_fixture);
  check(!raw.empty(), "captured docs-links JSON fixture is readable");

  DocsHealthReport report;
  std::string err;
  check(parse_lore_docs_links_json(raw, report, &err),
        "parse_lore_docs_links_json parses captured fixture: " + err);
  check(report.findings.size() == 17, "captured fixture contains 17 representative findings");

  // 2. Default view: docs/design/ and docs/planning/ only, archive hidden by default.
  {
    DocsHealthFilter f;
    const DocsHealthView v = build_docs_health_view(report, f);
    check(v.total_findings == 13, "default view shows all 13 design/planning findings");
    check(v.file_groups.size() == 5, "default view groups findings across 5 files");
    check(v.hidden_archive_findings == 3, "default view reports 3 hidden archive findings");
    for (size_t i = 0; i < v.file_groups.size(); ++i) {
      const auto& grp = v.file_groups[i];
      check(!grp.is_archive, "archive files excluded when include_archive is false");
      check(grp.source.rfind("docs/design/", 0) == 0 || grp.source.rfind("docs/planning/", 0) == 0,
            "non-design/non-planning docs (e.g. TROUBLESHOOTING.md) excluded from default view");
      if (i > 0) {
        check(v.file_groups[i - 1].source < grp.source, "file groups sorted lexicographically");
      }
      for (size_t j = 1; j < grp.findings.size(); ++j) {
        check(grp.findings[j - 1].line <= grp.findings[j].line,
              "findings inside each file group sorted ascending by line");
      }
    }
  }

  // 3. Archive toggle ON reveals archive files after active design/planning files.
  {
    DocsHealthFilter f;
    f.include_archive = true;
    const DocsHealthView v = build_docs_health_view(report, f);
    check(v.total_findings == 16, "include_archive=true shows 13 design/planning + 3 archive");
    check(v.hidden_archive_findings == 0, "hidden_archive_findings is 0 when archive is ON");
    check(v.file_groups.size() >= 6 && !v.file_groups.front().is_archive &&
              v.file_groups.back().is_archive,
          "active design/planning files stay ordered ahead of archive files");
  }

  // 4. Search filtering across file paths, targets, and kind labels.
  {
    DocsHealthFilter f;
    f.search_query = "boss_voice_lines";
    const DocsHealthView v = build_docs_health_view(report, f);
    check(v.total_findings == 2 && v.file_groups.size() == 1 &&
              v.file_groups[0].source == "docs/design/boss_voice_lines.md",
          "search query filters by source filename");

    DocsHealthFilter f2;
    f2.search_query = "missing file";
    const DocsHealthView v2 = build_docs_health_view(report, f2);
    check(v2.total_findings == 2 && v2.file_groups.size() == 1 &&
              v2.file_groups[0].source ==
                  "docs/planning/research/task-board/round-1-crosscheck-mistral.md",
          "search query matches human kind label ('missing file')");
  }

  // 5. Entity filtering reusing the #301 concordance cache.
  {
#ifdef RP_ATLAS_CONCORDANCE_FIXTURE
    const auto conc_fixture =
        locate_fixture(RP_ATLAS_CONCORDANCE_FIXTURE, "lore_concordance_sample.json");
#else
    const auto conc_fixture = locate_fixture("", "lore_concordance_sample.json");
#endif
    LoreConcordance conc;
    check(parse_lore_concordance_json(read_file_text(conc_fixture), conc, &err),
          "captured concordance fixture parses cleanly for entity filter check");
    const auto charlotte_files = mentioned_files_for_entity(conc, "charlotte", "character");
    check(!charlotte_files.empty(), "charlotte has mentioned files in concordance cache");

    // Augment report with a finding in a Charlotte-mentioned doc + a non-baseline finding.
    DocsHealthReport aug = report;
    DocsLinkFinding char_break;
    char_break.source = charlotte_files.front();
    char_break.line = 42;
    char_break.kind = "missing-art";
    char_break.target = "game/art/concepts/character-1/missing.png";
    char_break.baseline = false;
    aug.findings.push_back(char_break);

    DocsHealthFilter ef;
    ef.filter_by_files = true;
    ef.allowed_files = charlotte_files;
    const DocsHealthView ev = build_docs_health_view(aug, ef);
    check(ev.total_findings == 1 && ev.new_findings == 1 && ev.file_groups.size() == 1 &&
              ev.file_groups[0].source == char_break.source &&
              ev.file_groups[0].findings[0].kind == "missing-art",
          "entity filter restricts Docs health strictly to docs mentioning that entity");

    // Entity with 0 mentions yields empty filtered Docs health view cleanly.
    DocsHealthFilter empty_ef;
    empty_ef.filter_by_files = true;
    empty_ef.allowed_files = mentioned_files_for_entity(conc, "dead_capital", "building");
    const DocsHealthView empty_v = build_docs_health_view(aug, empty_ef);
    check(empty_v.total_findings == 0 && empty_v.file_groups.empty(),
          "entity with no mentioning docs yields 0 filtered Docs health rows");
  }

  // 6. Malformed JSON + helper formatters.
  {
    DocsHealthReport bad;
    std::string bad_err;
    check(!parse_lore_docs_links_json("{\"counts\":{}}", bad, &bad_err),
          "missing findings array fails loudly");
    check(!parse_lore_docs_links_json("not json", bad, &bad_err), "invalid JSON fails loudly");

    check(format_docs_health_kind_label("missing-file") == "missing file" &&
              format_docs_health_kind_label("missing-anchor") == "missing anchor" &&
              format_docs_health_kind_label("missing-art") == "missing art" &&
              format_docs_health_kind_label("") == "?",
          "kind labels format cleanly");

    const std::string e0 = format_docs_health_fetch_error(0, "Connection refused", "");
    check(e0.find("unreachable") != std::string::npos, "HTTP 0 formats server-down message");
    const std::string e404 = format_docs_health_fetch_error(404, "", "");
    check(e404.find("404") != std::string::npos, "HTTP 404 formats clear unavailable route message");
    const std::string e500 =
        format_docs_health_fetch_error(500, "", "{\"error\":\"docs links crashed\"}");
    check(e500.find("HTTP 500") != std::string::npos &&
              e500.find("docs links crashed") != std::string::npos,
          "HTTP 500 extracts JSON error detail");
  }

  if (g_failures > 0) {
    std::cerr << "ATLAS DOCS HEALTH CORE TESTS FAILED: " << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "atlas_docs_health_core_tests: PASS\n";
  return 0;
}
