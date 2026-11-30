#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/screens/atlas/shell/atlas_decisions_model.hpp"

namespace {

using namespace rp::dashboard::atlas_shell;

void test_fixture_parsing_sorting_and_supersedes() {
  std::ifstream fin(RP_ATLAS_DECISIONS_FIXTURE, std::ios::binary);
  assert(fin.is_open());
  const std::string json_text((std::istreambuf_iterator<char>(fin)),
                              std::istreambuf_iterator<char>());
  assert(!json_text.empty());

  LoreDecisionsLedger ledger;
  std::string err;
  assert(parse_lore_decisions_json(json_text, ledger, &err));
  assert(ledger.decisions.size() == 33);
  assert(ledger.canon_rule_count() == 6);
  assert(ledger.dated_count() == 27);
  assert(ledger.superseded_count() >= 1);

  // Verify newest-first ordering: all dated entries come first in non-increasing ISO date order,
  // followed by undated §1 canon rules.
  bool seen_undated = false;
  std::string prev_date = "9999-99-99";
  for (const auto& d : ledger.decisions) {
    if (d.date.has_value()) {
      assert(!seen_undated);
      assert(*d.date <= prev_date);
      prev_date = *d.date;
    } else {
      seen_undated = true;
    }
  }
  assert(ledger.decisions.front().date.has_value());
  assert(*ledger.decisions.front().date == "2026-11-28");
  assert(!ledger.decisions.back().date.has_value());

  // Verify forward `supersedes` and reverse `superseded_by` on art_bible.md:92 & lore_bible.md:193.
  const LoreDecision* art92 = nullptr;
  const LoreDecision* lore193 = nullptr;
  const LoreDecision* lore27 = nullptr;
  for (const auto& d : ledger.decisions) {
    if (d.source_key() == "docs/design/bibles/art_bible.md:92") art92 = &d;
    if (d.source_key() == "docs/design/bibles/lore_bible.md:193") lore193 = &d;
    if (d.source_key() == "docs/design/bibles/lore_bible.md:27") lore27 = &d;
  }
  assert(art92 != nullptr && art92->is_superseded());
  assert(!art92->superseded_by.empty());
  assert(lore193 != nullptr && lore193->has_supersedes());
  assert(lore27 != nullptr && lore27->is_canon_rule() && lore27->mentions_retired);
}

void test_filters_and_helpers() {
  std::ifstream fin(RP_ATLAS_DECISIONS_FIXTURE, std::ios::binary);
  assert(fin.is_open());
  const std::string json_text((std::istreambuf_iterator<char>(fin)),
                              std::istreambuf_iterator<char>());
  LoreDecisionsLedger ledger;
  std::string err;
  assert(parse_lore_decisions_json(json_text, ledger, &err));

  // Entity filter (case-insensitive).
  DecisionsFilterOptions by_rose;
  by_rose.entity_id = "Rose";
  assert(has_active_decision_filters(by_rose));
  const auto rose_rows = filter_lore_decisions(ledger, by_rose);
  assert(rose_rows.size() >= 3);
  for (const auto& d : rose_rows) {
    bool has_rose = false;
    for (const auto& e : d.entity_ids) {
      if (e == "rose") has_rose = true;
    }
    assert(has_rose);
  }

  // Date range filter excludes undated §1 rules and bounds both ends inclusively.
  DecisionsFilterOptions by_range;
  by_range.date_from = "2026-11-24";
  by_range.date_to = "2026-11-25";
  const auto range_rows = filter_lore_decisions(ledger, by_range);
  assert(!range_rows.empty());
  for (const auto& d : range_rows) {
    assert(d.date.has_value());
    assert(*d.date >= "2026-11-24" && *d.date <= "2026-11-25");
  }

  // Canon rules only filter returns strictly the 6 §1 rules.
  DecisionsFilterOptions rules_only;
  rules_only.canon_rules_only = true;
  const auto rule_rows = filter_lore_decisions(ledger, rules_only);
  assert(rule_rows.size() == 6);
  for (const auto& d : rule_rows) {
    assert(d.is_canon_rule());
  }

  // Search query filter.
  DecisionsFilterOptions by_query;
  by_query.search_query = "Bailiff";
  const auto q_rows = filter_lore_decisions(ledger, by_query);
  assert(!q_rows.empty());

  // Source ref parser & display helpers.
  std::string f;
  int ln = 0;
  assert(parse_decision_source_ref("docs/design/bibles/art_bible.md:92", f, ln));
  assert(f == "docs/design/bibles/art_bible.md" && ln == 92);
  assert(!parse_decision_source_ref("docs/design/bibles/art_bible.md", f, ln));
  assert(!parse_decision_source_ref("docs/design/bibles/art_bible.md:abc", f, ln));
  assert(format_decision_source_short("docs/design/bibles/lore_bible.md", 193) ==
         "lore_bible.md:193");

  assert(is_valid_decision_iso_date("2026-11-28"));
  assert(!is_valid_decision_iso_date("2026-13-01"));
  assert(!is_valid_decision_iso_date("not-a-date"));

  const std::string long_text = std::string(150, 'a') + " — " + std::string(150, 'b');
  const std::string ex = format_decision_excerpt(long_text, 160);
  assert(ex.size() <= 170 && ex.find("…") != std::string::npos);

  assert(format_decisions_fetch_error(0, "Connection refused", "").find("unreachable") !=
         std::string::npos);
  assert(format_decisions_fetch_error(404, "", "").find("#321") != std::string::npos);

  LoreDecisionsLedger bad;
  assert(!parse_lore_decisions_json(R"({"count":0})", bad, &err));
}

}  // namespace

int main() {
  test_fixture_parsing_sorting_and_supersedes();
  test_filters_and_helpers();
  std::cout << "atlas_decisions_core_tests: PASS\n";
  return 0;
}
