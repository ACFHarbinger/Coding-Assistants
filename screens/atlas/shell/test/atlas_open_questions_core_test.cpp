#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"

#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS OPEN QUESTIONS CORE TEST FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_fixture() {
  const auto fixture = std::filesystem::path(__FILE__).parent_path() / "fixtures" /
                       "lore_open_questions_sample.json";
  std::ifstream fin(fixture, std::ios::binary);
  return std::string((std::istreambuf_iterator<char>(fin)), std::istreambuf_iterator<char>());
}

}  // namespace

int main() {
  using namespace rp::dashboard::atlas_shell;

  // 1. Parse real captured /lore/open-questions fixture.
  const std::string raw = read_fixture();
  check(!raw.empty(), "captured lore_open_questions_sample.json fixture exists and is non-empty");

  OpenQuestionsReport report;
  std::string err;
  check(parse_lore_open_questions_json(raw, report, &err),
        "parses captured /lore/open-questions fixture cleanly: " + err);
  check(!report.head.empty(), "parses report head SHA");
  check(report.groups.size() == 6, "fixture has all 6 captured groups");
  check(report.total_questions >= 10, "fixture has >= 10 questions");

  // 2. Oldest-first ordering across groups (aged groups first in ascending ISO date, unaged last).
  check(report.groups.front().id == "charlotte",
        "oldest group ('charlotte', 2026-11-07) sorts first");
  check(report.groups.back().id == "char:Tsuki" && report.groups.back().oldest.empty(),
        "unaged lint-gap group ('char:Tsuki') sorts last");
  for (size_t i = 1; i < report.groups.size(); ++i) {
    const std::string prev = report.groups[i - 1].oldest.empty() ? "9999" : report.groups[i - 1].oldest;
    const std::string cur = report.groups[i].oldest.empty() ? "9999" : report.groups[i].oldest;
    check(prev <= cur, "groups stay strictly sorted oldest-first");
  }

  // 3. Civil calendar day math & age formatting ("17 days", "1 day", "0 days", "?").
  check(days_between_iso_dates("2026-11-12T02:21:57Z", "2026-11-29") == 17,
        "exact 17-day diff for 2026-11-12 -> 2026-11-29");
  check(days_between_iso_dates("2026-11-07T10:00:53Z", "2026-11-29") == 22,
        "exact 22-day diff for Charlotte oldest question");
  check(format_question_age("2026-11-12T02:21:57Z", "2026-11-29") == "17 days",
        "formats plural days cleanly");
  check(format_question_age("2026-11-28T05:11:39Z", "2026-11-29") == "1 day",
        "formats singular day cleanly");
  check(format_question_age("2026-11-29T00:00:00Z", "2026-11-29") == "0 days",
        "formats same-day age as 0 days");
  check(format_question_age("2026-12-05T00:00:00Z", "2026-11-29") == "0 days",
        "clamps future timestamps safely to 0 days");
  check(format_question_age("", "2026-11-29") == "?", "formats missing/unaged timestamp as '?'");

  // 4. Entity resolution: single character, shared brief (nyxara+vaelen), region, unbriefed char.
  const auto char_sum = summarize_entity_open_questions(report, "charlotte", "Charlotte");
  check(char_sum.count == 4 && char_sum.group_id == "charlotte",
        "resolves single-character group for Charlotte");
  check(format_inspector_open_questions_summary(char_sum, "2026-11-29") ==
            "Open questions: 4 (oldest 22 days)",
        "formats Charlotte Inspector summary verbatim");

  const auto nyx_sum = summarize_entity_open_questions(report, "nyxara", "Nyxara");
  const auto vae_sum = summarize_entity_open_questions(report, "vaelen", "Vaelen");
  check(nyx_sum.count == 3 && nyx_sum.group_id == "nyxara+vaelen" &&
            vae_sum.count == 3 && vae_sum.group_id == "nyxara+vaelen",
        "resolves shared-brief group 'nyxara+vaelen' for both Nyxara and Vaelen");
  check(format_inspector_open_questions_summary(nyx_sum, "2026-11-29") ==
            "Open questions: 3 (oldest 17 days)",
        "formats shared-brief Inspector summary with 17 days age");

  const auto reg_sum =
      summarize_entity_open_questions(report, "twins_homeland", "Twin Sovereigns' homeland");
  check(reg_sum.count == 1 && reg_sum.group_id == "twins_homeland",
        "resolves world_map region group for twins_homeland");

  const auto tsuki_sum = summarize_entity_open_questions(report, "tsuki", "Tsuki");
  check(tsuki_sum.count == 1 && tsuki_sum.group_id == "char:Tsuki" && tsuki_sum.oldest_date.empty(),
        "resolves unbriefed lint group 'char:Tsuki' via display name");
  check(format_inspector_open_questions_summary(tsuki_sum, "2026-11-29") ==
            "Open questions: 1 (oldest ?)",
        "formats unaged group with '?' instead of guessing");

  const auto none_sum = summarize_entity_open_questions(report, "nonexistent", "Nobody");
  check(none_sum.count == 0 &&
            format_inspector_open_questions_summary(none_sum, "2026-11-29") == "Open questions: 0",
        "entity with zero open questions formats cleanly");

  // 5. Group member splitting & marker formatting.
  const auto members = split_group_member_ids("nyxara+vaelen");
  check(members.size() == 2 && members[0] == "nyxara" && members[1] == "vaelen",
        "splits '+' shared-brief group ids");
  check(split_group_member_ids("char:Tsuki").empty() &&
            unbriefed_char_group_name("char:Tsuki") == "Tsuki",
        "extracts display name from 'char:<Name>' groups");
  check(format_marker_label("todo-overseer") == "TODO(overseer)" &&
            format_marker_label("hypothesis") == "[H]" &&
            format_marker_label("question-mark") == "?" &&
            format_marker_label("open") == "open" &&
            format_marker_label("lint-gap") == "lint-gap",
        "formats all 5 marker badges cleanly");

  // 6. Malformed payload & fetch error formatting.
  OpenQuestionsReport bad;
  check(!parse_lore_open_questions_json(R"({"head":"abc"})", bad, &err),
        "rejects payload missing 'groups' array");
  check(format_open_questions_fetch_error(0, "Connection refused", "").find("unreachable") !=
            std::string::npos,
        "formats transport error clearly");
  check(format_open_questions_fetch_error(500, "", R"({"error":"git log failed"})")
                .find("git log failed") != std::string::npos,
        "surfaces JSON error message on HTTP 500");

  if (g_failures > 0) {
    std::cerr << "atlas_open_questions_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_open_questions_core_tests: PASS\n";
  return 0;
}
