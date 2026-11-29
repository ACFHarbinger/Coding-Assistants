#include <cassert>
#include <iostream>
#include <string>

#include "dashboard/screens/atlas/shell/atlas_changes_model.hpp"

namespace {

using namespace rp::dashboard::atlas_shell;

constexpr const char* kEntityFeedJson = R"json({
  "head": "ef02c0640123456789abcdef0123456789abcdef",
  "entities": [
    {
      "id": "charlotte",
      "kind": "character",
      "source_file": "docs/design/characters/character_1_brief.md",
      "last_commit": {
        "sha": "1234567890abcdef1234567890abcdef12345678",
        "date": "2026-11-28T14:22:09+00:00",
        "author": "Afonso Cruz Fernandes",
        "subject": "docs(charlotte): tighten uniform note"
      }
    },
    {
      "id": "iron_conservatory",
      "kind": "region",
      "source_file": "game/data/world_map/world_map.json",
      "last_commit": {
        "sha": "717cd3c8aaaa1111222233334444555566667777",
        "date": "2026-11-28T17:07:29+00:00",
        "author": "Gemini Cross B",
        "subject": "feat(data,atlas): add closed building kind vocabulary"
      }
    },
    {
      "id": "academy_courtyard",
      "kind": "building",
      "source_file": "game/data/world_map/world_map.json",
      "last_commit": {
        "sha": "717cd3c8aaaa1111222233334444555566667777",
        "date": "2026-11-28T17:07:29+00:00",
        "author": "Gemini Cross B",
        "subject": "feat(data,atlas): add closed building kind vocabulary"
      }
    },
    {
      "id": "client",
      "kind": "character",
      "source_file": "docs/design/bibles/lore_bible.md",
      "last_commit": null
    }
  ]
})json";

constexpr const char* kRecentFeedJson = R"json({
  "since": "HEAD~10",
  "head": "ef02c0640123456789abcdef0123456789abcdef",
  "changes": [
    {
      "commit": "717cd3c8aaaa1111222233334444555566667777",
      "date": "2026-11-28T17:07:29+00:00",
      "author": "Gemini Cross B",
      "subject": "feat(data,atlas): add closed building kind vocabulary (#291)",
      "files": ["game/data/world_map/world_map.json"],
      "entities": [
        {"id": "iron_conservatory", "kind": "region"},
        {"id": "academy_courtyard", "kind": "building"}
      ]
    },
    {
      "commit": "abcdef0123456789abcdef0123456789abcdef01",
      "date": "2026-11-25T10:05:00+00:00",
      "author": "Overseer Cross",
      "subject": "docs(lore): refine squad 1 backstory",
      "files": ["docs/design/characters/character_1_brief.md"],
      "entities": [
        {"id": "charlotte", "kind": "character"}
      ]
    }
  ]
})json";

void test_entity_feed_parsing_and_lookup() {
  LoreEntityChangesFeed feed;
  std::string err;
  assert(parse_lore_entity_changes_json(kEntityFeedJson, feed, &err));
  assert(feed.head == "ef02c0640123456789abcdef0123456789abcdef");
  assert(feed.entities.size() == 4);

  const auto* ch = feed.find_entity("Charlotte", "character");
  assert(ch != nullptr);
  assert(ch->last_commit.has_value());
  assert(format_short_sha(ch->last_commit->sha) == "12345678");
  assert(format_commit_date_short(ch->last_commit->date) == "2026-11-28 14:22");
  const std::string line = format_last_changed_summary(*ch->last_commit);
  assert(line.find("2026-11-28 14:22") != std::string::npos);
  assert(line.find("Afonso Cruz Fernandes") != std::string::npos);
  assert(line.find("tighten uniform note") != std::string::npos);

  const auto* bld = feed.find_entity("academy_courtyard", "building");
  assert(bld != nullptr);
  assert(bld->kind == "building");
  assert(bld->last_commit.has_value());

  const auto* missing_commit = feed.find_entity("client");
  assert(missing_commit != nullptr);
  assert(!missing_commit->last_commit.has_value());

  assert(feed.find_entity("nonexistent") == nullptr);

  LoreEntityChangesFeed bad;
  assert(!parse_lore_entity_changes_json("{\"head\":\"abc\"}", bad, &err));
}

void test_recent_feed_and_date_filtering() {
  LoreRecentChangesFeed feed;
  std::string err;
  assert(parse_lore_recent_changes_json(kRecentFeedJson, feed, &err));
  assert(feed.since == "HEAD~10");
  assert(feed.changes.size() == 2);
  assert(feed.changes[0].entities.size() == 2);
  assert(feed.changes[0].entities[1].id == "academy_courtyard");
  assert(feed.changes[0].entities[1].kind == "building");

  const auto filtered_28 = filter_changes_since_date(feed.changes, "2026-11-28");
  assert(filtered_28.size() == 1);
  assert(filtered_28[0].commit.rfind("717cd3c8", 0) == 0);

  const auto filtered_25 = filter_changes_since_date(feed.changes, "2026-11-25");
  assert(filtered_25.size() == 2);

  const auto filtered_future = filter_changes_since_date(feed.changes, "2026-12-01");
  assert(filtered_future.empty());
}

void test_since_query_plan_and_error_formatting() {
  assert(is_iso_date_string("2026-11-28"));
  assert(!is_iso_date_string("2026-13-01"));
  assert(!is_iso_date_string("HEAD~20"));

  const auto rev_plan = build_since_query_plan("  HEAD~20 ");
  assert(rev_plan.kind == SinceQueryKind::Revision);
  assert(rev_plan.route == "/lore/changes?since=HEAD~20");
  assert(rev_plan.date_cutoff.empty());

  const auto date_plan = build_since_query_plan("2026-11-27", "HEAD~150");
  assert(date_plan.kind == SinceQueryKind::IsoDate);
  assert(date_plan.date_cutoff == "2026-11-27");
  assert(date_plan.route == "/lore/changes?since=HEAD~150");

  const auto default_plan = build_since_query_plan("");
  assert(default_plan.kind == SinceQueryKind::Revision);
  assert(default_plan.raw_input == "HEAD~20");

  const std::string err_down = format_changes_fetch_error(0, "Connection refused", "");
  assert(err_down.find("unreachable") != std::string::npos);

  const std::string err_400 =
      format_changes_fetch_error(400, "", "{\"error\":\"unknown revision\"}", "badref");
  assert(err_400.find("badref") != std::string::npos);
  assert(err_400.find("unknown revision") != std::string::npos);

  LoreCommitInfo long_commit;
  long_commit.sha = "aabbccdd11223344";
  long_commit.date = "2026-11-28T09:00:00+00:00";
  long_commit.author = "Tester";
  long_commit.subject = std::string(120, 'x');
  const std::string trunc = format_last_changed_summary(long_commit, 32);
  assert(trunc.find("…") != std::string::npos);
}

void test_changes_filters_and_merge_noise() {
  constexpr const char* kMixedFeedJson = R"json({
    "since": "HEAD~50",
    "head": "33c878201234567890abcdef1234567890abcdef",
    "changes": [
      {
        "commit": "a0922c2700000000000000000000000000000001",
        "date": "2026-11-29T12:00:00+00:00",
        "author": "ACFHarbinger",
        "subject": "Merge branch 'agent/cursor' into main",
        "files": [],
        "entities": []
      },
      {
        "commit": "717cd3c800000000000000000000000000000002",
        "date": "2026-11-28T17:07:29+00:00",
        "author": "Gemini Cross B",
        "subject": "feat(data,atlas): add \"kind\" field to world_map",
        "files": ["game/data/world_map/world_map.json"],
        "entities": [
          {"id": "iron_conservatory", "kind": "region"},
          {"id": "academy_courtyard", "kind": "building"}
        ]
      },
      {
        "commit": "354f09be00000000000000000000000000000003",
        "date": "2026-11-28T11:30:00+00:00",
        "author": "Rogue Play Cross",
        "subject": "docs(brief): update Charlotte stance notes",
        "files": ["docs/design/characters/character_1_brief.md"],
        "entities": [
          {"id": "charlotte", "kind": "character"}
        ]
      },
      {
        "commit": "d7e570ed00000000000000000000000000000004",
        "date": "2026-11-26T09:15:00+00:00",
        "author": "ACFHarbinger",
        "subject": "feat(lore): Circlet Guard and Bailiff entries",
        "files": [
          "docs/design/bibles/lore_bible.md",
          "game/data/world_map/world_map.json"
        ],
        "entities": [
          {"id": "charlotte", "kind": "character"},
          {"id": "quicksilver_gallery", "kind": "region"}
        ]
      },
      {
        "commit": "05073f2600000000000000000000000000000005",
        "date": "2026-11-24T08:00:00+00:00",
        "author": "acfharbinger",
        "subject": "Merge branch 'agent/mistral'",
        "files": [],
        "entities": []
      }
    ]
  })json";

  LoreRecentChangesFeed feed;
  std::string err;
  assert(parse_lore_recent_changes_json(kMixedFeedJson, feed, &err));
  assert(feed.changes.size() == 5);
  assert(is_entityless_change(feed.changes[0]));
  assert(!is_entityless_change(feed.changes[1]));

  // File classification & token round-tripping.
  assert(classify_lore_change_file("docs/design/bibles/lore_bible.md") ==
         ChangeFileCategory::LoreBible);
  assert(classify_lore_change_file("docs/design/bibles/enemy_bible.md") ==
         ChangeFileCategory::LoreBible);
  assert(classify_lore_change_file("docs/design/characters/character_1_brief.md") ==
         ChangeFileCategory::Briefs);
  assert(classify_lore_change_file("docs/design/characters/boss_2_brief.md") ==
         ChangeFileCategory::Briefs);
  assert(classify_lore_change_file("game/data/world_map/world_map.json") ==
         ChangeFileCategory::WorldMap);
  assert(classify_lore_change_file("docs/planning/other.md") == ChangeFileCategory::All);
  for (ChangeFileCategory cat : {ChangeFileCategory::All, ChangeFileCategory::LoreBible,
                                 ChangeFileCategory::Briefs, ChangeFileCategory::WorldMap}) {
    assert(parse_change_file_category(change_file_category_id(cat)) == cat);
  }
  assert(parse_change_file_category("nonsense") == ChangeFileCategory::All);

  // Distinct authors deduplicated case-insensitively and sorted.
  const auto authors = collect_distinct_authors(feed.changes);
  assert(authors.size() == 3);
  assert(authors[0] == "ACFHarbinger");
  assert(authors[1] == "Gemini Cross B");
  assert(authors[2] == "Rogue Play Cross");

  // Default filter hides both entity-less merge commits.
  ChangesFilterOptions defaults;
  assert(!has_active_changes_filters(defaults));
  const auto r_default = filter_lore_changes(feed.changes, defaults);
  assert(r_default.total_in_window == 5);
  assert(r_default.entityless_in_window == 2);
  assert(r_default.hidden_entityless == 2);
  assert(r_default.entries.size() == 3);
  for (const auto& e : r_default.entries) {
    assert(!e.entities.empty());
  }

  // Toggle show_entityless reveals both merge commits.
  ChangesFilterOptions show_merges;
  show_merges.show_entityless = true;
  const auto r_merges = filter_lore_changes(feed.changes, show_merges);
  assert(r_merges.entries.size() == 5);
  assert(r_merges.entityless_in_window == 2);
  assert(r_merges.hidden_entityless == 0);

  // Filter by entity (case-insensitive) matches Charlotte across brief + bible commits.
  ChangesFilterOptions by_charlotte;
  by_charlotte.entity_id = "Charlotte";
  by_charlotte.entity_kind = "character";
  assert(has_active_changes_filters(by_charlotte));
  const auto r_charlotte = filter_lore_changes(feed.changes, by_charlotte);
  assert(r_charlotte.entries.size() == 2);
  assert(r_charlotte.entries[0].commit.rfind("354f09be", 0) == 0);
  assert(r_charlotte.entries[1].commit.rfind("d7e570ed", 0) == 0);

  // Filter by file category: LoreBible, Briefs, WorldMap.
  ChangesFilterOptions by_bible;
  by_bible.file_category = ChangeFileCategory::LoreBible;
  const auto r_bible = filter_lore_changes(feed.changes, by_bible);
  assert(r_bible.entries.size() == 1);
  assert(r_bible.entries[0].commit.rfind("d7e570ed", 0) == 0);

  ChangesFilterOptions by_briefs;
  by_briefs.file_category = ChangeFileCategory::Briefs;
  const auto r_briefs = filter_lore_changes(feed.changes, by_briefs);
  assert(r_briefs.entries.size() == 1);
  assert(r_briefs.entries[0].commit.rfind("354f09be", 0) == 0);

  ChangesFilterOptions by_wmap;
  by_wmap.file_category = ChangeFileCategory::WorldMap;
  const auto r_wmap = filter_lore_changes(feed.changes, by_wmap);
  assert(r_wmap.entries.size() == 2);

  // Filter by author + date cutoff combined.
  ChangesFilterOptions by_author;
  by_author.author = "  acfharbinger ";
  const auto r_author = filter_lore_changes(feed.changes, by_author);
  assert(r_author.entries.size() == 1);  // Entity-less merges hidden by default
  assert(r_author.entries[0].commit.rfind("d7e570ed", 0) == 0);

  const auto r_author_recent = filter_lore_changes(feed.changes, by_author, "2026-11-28");
  assert(r_author_recent.total_in_window == 3);
  assert(r_author_recent.entityless_in_window == 1);
  assert(r_author_recent.entries.empty());

  // Map highlight serialization: entity filter narrows emitted entities to Charlotte only,
  // while keeping valid escaped JSON round-trippable through parse_lore_recent_changes_json.
  const std::string charlotte_json =
      serialize_changes_for_map_highlight_json(feed, r_charlotte.entries, by_charlotte);
  LoreRecentChangesFeed reparsed_charlotte;
  assert(parse_lore_recent_changes_json(charlotte_json, reparsed_charlotte, &err));
  assert(reparsed_charlotte.changes.size() == 2);
  // Second commit originally had charlotte + quicksilver_gallery; narrowed to charlotte only.
  assert(reparsed_charlotte.changes[1].entities.size() == 1);
  assert(reparsed_charlotte.changes[1].entities[0].id == "charlotte");

  // Without entity filter, escaped quotes in subject round-trip and all entities stay intact.
  const std::string wmap_json =
      serialize_changes_for_map_highlight_json(feed, r_wmap.entries, by_wmap);
  LoreRecentChangesFeed reparsed_wmap;
  assert(parse_lore_recent_changes_json(wmap_json, reparsed_wmap, &err));
  assert(reparsed_wmap.changes.size() == 2);
  assert(reparsed_wmap.changes[0].subject.find("\"kind\"") != std::string::npos);
  assert(reparsed_wmap.changes[0].entities.size() == 2);
  assert(reparsed_wmap.changes[1].entities.size() == 2);

  // Highlight label formatting.
  assert(format_changes_highlight_label("HEAD~50", defaults) == "HEAD~50");
  assert(format_changes_highlight_label("HEAD~50", by_charlotte, "Charlotte") ==
         "HEAD~50 · Charlotte");
  ChangesFilterOptions combined;
  combined.entity_id = "charlotte";
  combined.file_category = ChangeFileCategory::Briefs;
  combined.author = "Rogue Play Cross";
  assert(format_changes_highlight_label("HEAD~50", combined, "Charlotte") ==
         "HEAD~50 · Charlotte · Briefs · Rogue Play Cross");
}

}  // namespace

int main() {
  test_entity_feed_parsing_and_lookup();
  test_recent_feed_and_date_filtering();
  test_since_query_plan_and_error_formatting();
  test_changes_filters_and_merge_noise();
  std::cout << "atlas_changes_core_tests: PASS\n";
  return 0;
}
