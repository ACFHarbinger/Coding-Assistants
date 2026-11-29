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

}  // namespace

int main() {
  test_entity_feed_parsing_and_lookup();
  test_recent_feed_and_date_filtering();
  test_since_query_plan_and_error_formatting();
  std::cout << "atlas_changes_core_tests: PASS\n";
  return 0;
}
