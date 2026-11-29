#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/screens/atlas/shell/atlas_commit_diff_model.hpp"

namespace {

using namespace rp::dashboard::atlas_shell;

void test_sha_validation_and_route() {
  assert(is_valid_commit_sha("d7e570ed"));
  assert(is_valid_commit_sha("  D7E570ED1234567890abcdef1234567890abcdef "));
  assert(!is_valid_commit_sha(""));
  assert(!is_valid_commit_sha("abc"));            // Too short (< 4)
  assert(!is_valid_commit_sha("HEAD~5"));         // Non-hex
  assert(!is_valid_commit_sha("d7e570ed/../x"));  // Path traversal
  assert(!is_valid_commit_sha("zzzz1234"));       // Non-hex

  assert(build_commit_diff_route("D7E570ED") == "/lore/changes/d7e570ed/diff");
  assert(build_commit_diff_route("not-a-sha").empty());
}

void test_captured_fixture_parsing() {
  std::ifstream fin(RP_ATLAS_COMMIT_DIFF_FIXTURE, std::ios::binary);
  assert(fin.is_open());
  const std::string json_text((std::istreambuf_iterator<char>(fin)),
                              std::istreambuf_iterator<char>());
  assert(!json_text.empty());

  CommitDiffPayload payload;
  std::string err;
  assert(parse_commit_diff_json(json_text, payload, &err));
  assert(payload.commit.rfind("d7e570ed", 0) == 0);
  assert(!payload.truncated);
  assert(payload.files.size() == 3);
  assert(payload.total_added() == 9);
  assert(payload.total_removed() == 4);

  // Verify enemy_bible.md, lore_bible.md (2 hunks), and world_map.json.
  assert(payload.files[0].path == "docs/design/bibles/enemy_bible.md");
  assert(payload.files[0].added == 1 && payload.files[0].removed == 1);
  assert(payload.files[0].hunks.size() == 1);
  assert(payload.files[0].first_open_source_line() > 0);

  assert(payload.files[1].path == "docs/design/bibles/lore_bible.md");
  assert(payload.files[1].added == 7 && payload.files[1].removed == 2);
  assert(payload.files[1].hunks.size() == 2);
  // First hunk prefers the first added line's new_line for Open Source.
  const auto& h0 = payload.files[1].hunks[0];
  int expected_first_add = 0;
  for (const auto& l : h0.lines) {
    if (l.op == DiffLineOp::Add && l.new_line.has_value()) {
      expected_first_add = *l.new_line;
      break;
    }
  }
  assert(expected_first_add > 0);
  assert(h0.open_source_line() == expected_first_add);

  assert(payload.files[2].path == "game/data/world_map/world_map.json");
  assert(payload.files[2].added == 1 && payload.files[2].removed == 1);
  assert(payload.files[2].first_open_source_line() == 252);

  // Small 3-file commit (< 40 lines per file, < 80 total lines) starts expanded.
  for (size_t i = 0; i < payload.files.size(); ++i) {
    assert(!should_diff_file_start_collapsed(payload, i));
  }
}

void test_aliases_raw_lines_and_large_diff_collapse() {
  // Aliased fields + raw unified-diff strings + auto-counted stats + synthesized header.
  constexpr const char* kAliasedJson = R"json({
    "sha": "1234abcd",
    "truncated": true,
    "max_bytes": 65536,
    "files": [
      {
        "file": "docs/design/characters/character_1_brief.md",
        "hunks": [
          {
            "old_start": 10,
            "old_count": 2,
            "new_start": 10,
            "new_count": 3,
            "lines": [
              " context line",
              "-old line",
              "+new line A",
              "+new line B"
            ]
          }
        ]
      }
    ]
  })json";

  CommitDiffPayload p;
  std::string err;
  assert(parse_commit_diff_json(kAliasedJson, p, &err));
  assert(p.commit == "1234abcd");
  assert(p.truncated && p.cap_bytes == 65536);
  assert(p.files.size() == 1);
  assert(p.files[0].added == 2 && p.files[0].removed == 1);
  assert(p.files[0].hunks[0].header == "@@ -10,2 +10,3 @@");
  assert(p.files[0].hunks[0].lines[0].old_line == 10 && p.files[0].hunks[0].lines[0].new_line == 10);
  assert(p.files[0].hunks[0].lines[1].op == DiffLineOp::Remove &&
         p.files[0].hunks[0].lines[1].old_line == 11 && !p.files[0].hunks[0].lines[1].new_line.has_value());
  assert(p.files[0].hunks[0].lines[2].op == DiffLineOp::Add &&
         p.files[0].hunks[0].lines[2].new_line == 11 && p.files[0].hunks[0].lines[2].text == "new line A");
  assert(p.files[0].hunks[0].open_source_line() == 11);

  // Merge / non-lore commit returns empty files array cleanly.
  CommitDiffPayload empty_p;
  assert(parse_commit_diff_json(R"({"commit":"a0922c27","files":[]})", empty_p, &err));
  assert(empty_p.empty() && empty_p.total_added() == 0 && empty_p.total_removed() == 0);

  // Malformed payload rejected cleanly.
  CommitDiffPayload bad;
  assert(!parse_commit_diff_json(R"({"commit":"a0922c27"})", bad, &err));

  // Large diff collapse policy:
  // (a) Single large file (>= 40 lines) starts collapsed.
  CommitDiffPayload big_single;
  CommitDiffFile f_big;
  f_big.path = "docs/design/bibles/lore_bible.md";
  CommitDiffHunk h_big;
  h_big.old_start = 1;
  h_big.new_start = 1;
  for (int i = 0; i < 45; ++i) {
    CommitDiffLine l;
    l.op = DiffLineOp::Add;
    l.new_line = i + 1;
    l.text = "line";
    h_big.lines.push_back(l);
  }
  f_big.hunks.push_back(std::move(h_big));
  big_single.files.push_back(std::move(f_big));
  assert(should_diff_file_start_collapsed(big_single, 0));

  // (b) Multi-file large commit (>= 4 files) keeps file 0 expanded (if small) and collapses rest.
  CommitDiffPayload many_files;
  for (int i = 0; i < 5; ++i) {
    CommitDiffFile f;
    f.path = "docs/design/characters/character_" + std::to_string(i + 1) + "_brief.md";
    CommitDiffHunk h;
    h.lines.push_back({DiffLineOp::Add, std::nullopt, 1, "note"});
    f.hunks.push_back(std::move(h));
    many_files.files.push_back(std::move(f));
  }
  assert(!should_diff_file_start_collapsed(many_files, 0));
  assert(should_diff_file_start_collapsed(many_files, 1));
  assert(should_diff_file_start_collapsed(many_files, 4));
}

void test_formatters_and_errors() {
  assert(format_diff_line_prefix(DiffLineOp::Add) == "+");
  assert(format_diff_line_prefix(DiffLineOp::Remove) == "-");
  assert(format_diff_line_prefix(DiffLineOp::Context) == " ");
  assert(format_diff_file_stats(7, 2) == "+7 / -2");
  assert(format_diff_file_stats(0, 0) == "0 changes");

  const std::string e0 = format_commit_diff_error(0, "Connection refused", "", "d7e570ed");
  assert(e0.find("unreachable") != std::string::npos);

  const std::string e400 =
      format_commit_diff_error(400, "", R"({"error":"bad hex sha"})", "nothex");
  assert(e400.find("nothex") != std::string::npos && e400.find("bad hex sha") != std::string::npos);

  const std::string e404 = format_commit_diff_error(404, "", "", "d7e570ed");
  assert(e404.find("404") != std::string::npos && e404.find("#316") != std::string::npos);
}

}  // namespace

int main() {
  test_sha_validation_and_route();
  test_captured_fixture_parsing();
  test_aliases_raw_lines_and_large_diff_collapse();
  test_formatters_and_errors();
  std::cout << "atlas_commit_diff_core_tests: PASS\n";
  return 0;
}
