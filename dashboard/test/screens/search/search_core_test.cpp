// Unit tests for the Qt-free Search core (#229).
#include <iostream>
#include <string>

#include "screens/search/search_model.hpp"
#include "ui/data/query_chips.hpp"

using namespace rp::dashboard::search;

namespace {
int failures = 0;
void check(bool cond, const std::string& name) {
  if (!cond) {
    std::cerr << "FAIL: " << name << "\n";
    ++failures;
  }
}
}  // namespace

int main() {
  TagQueryDraft draft = empty_query_draft();
  check(draft.include.empty() && draft.include_or.empty() && draft.exclude.empty() &&
            !draft.min_site_score.has_value() && draft.rating.empty() && draft.source.empty() &&
            draft.artist.empty(),
        "empty draft");

  check(normalize_tag_input("  blue_eyes  ") == "blue eyes", "normalize trims + underscores");
  check(normalize_tag_input("") == "", "normalize empty");
  // Web parity: trim first, then underscores become spaces ("___" -> "   ").
  // The widget drops all-whitespace tags before adding, like the web guard.
  check(normalize_tag_input("___") == "   ", "normalize web underscore order");

  draft.include = {"red hair"};
  draft.include_or = {{"green eyes", "blue eyes"}};
  draft.exclude = {"hat"};
  draft.min_site_score = 100;
  draft.rating = "s";
  draft.source = "pixiv";
  draft.artist = "someone";

  const std::string payload = build_search_payload("danbooru", draft, 24);
  PreviewResponse roundtrip_check;  // reuse the strict parser below instead
  (void)roundtrip_check;
  check(payload.find("\"source\": \"danbooru\"") != std::string::npos ||
            payload.find("\"source\":\"danbooru\"") != std::string::npos,
        "payload has source");
  check(payload.find("red hair") != std::string::npos && payload.find("hat") != std::string::npos,
        "payload has tags");
  check(payload.find("100") != std::string::npos, "payload has min score");
  check(payload.find("someone") != std::string::npos, "payload has artist");

  const std::string preview_payload = build_preview_payload("danbooru", draft, "partner");
  check(preview_payload.find("partner") != std::string::npos, "preview payload has role");
  check(preview_payload.find("limit") == std::string::npos, "preview payload has no limit");

  SearchResponse search;
  check(parse_search_response(
            R"({"hits": [{"image_id": "img1", "sha256_prefix": "abc123def456",
                          "tags": ["a", "b", "c"]}],
                 "cursor": "cur", "total_estimate": 7})",
            search),
        "parse search response");
  check(search.hits.size() == 1 && search.hits[0].image_id == "img1" &&
            search.hits[0].tags.size() == 3,
        "hit fields");
  check(search.cursor == "cur" && search.total_estimate == 7, "search meta");

  check(parse_search_response(R"({"hits": [], "cursor": null, "total_estimate": 0})", search) &&
            search.hits.empty() && search.total_estimate == 0,
        "empty search result");

  PreviewResponse preview;
  check(parse_preview_response(
            R"({"preview_scope": "catalog",
                 "effective": {
                   "effective_exclude_tags": ["x", "y"], "effective_include_tags": ["a"],
                   "locked_excludes": [{"tag": "x", "badge": "age", "locked": true,
                                        "reason": "banned-tags line 1", "removable": false}],
                   "locked_includes": []},
                 "compiled": {"source": "danbooru", "sent": "a -x", "sent_native_parts": ["a", "-x"],
                              "client_side": [{"text": "y", "badge": "age", "locked": true,
                                               "kind": "exclude"}],
                              "post_download_checks": ["check one"],
                              "count_upper_bound_only": true, "tag_slots": 2},
                 "preview_count": 5,
                 "drop_stats": [{"reason": "banned", "count": 3}]})",
            preview),
        "parse preview response");
  check(preview.preview_scope_catalog && preview.preview_count == 5, "preview meta");
  check(preview.effective.effective_exclude_tags.size() == 2, "effective excludes");
  check(preview.effective.locked_excludes.size() == 1 &&
            preview.effective.locked_excludes[0].locked &&
            !preview.effective.locked_excludes[0].removable,
        "locked chip fields");
  check(preview.compiled.sent == "a -x" && preview.compiled.tag_slots == 2 &&
            preview.compiled.count_upper_bound_only,
        "compiled fields");
  check(preview.compiled.client_side.size() == 1 && preview.compiled.client_side[0].kind == "exclude",
        "client-side clause");
  check(preview.compiled.post_download_checks.size() == 1, "post-download checks");
  check(preview.drop_stats.size() == 1 && preview.drop_stats[0].count == 3, "drop stats");

  check(parse_session_role(R"({"role": "partner"})") == "partner", "partner role");
  check(parse_session_role(R"({"role": "overseer"})") == "overseer", "overseer role");
  check(parse_session_role("not json") == "overseer", "overseer fallback on garbage");
  check(parse_session_role("{}") == "overseer", "overseer fallback on empty");

  // Same locked-chip rule the Crawl screen uses (#59). A removable=true flag
  // on a permanent badge does not make the chip removable.
  namespace chips = rp::dashboard::query_chips;
  chips::ChipView hostile;
  hostile.tag = "age-rule";
  hostile.badge = "age";
  hostile.locked = true;
  hostile.removable = true;
  hostile.reason = "permanent age rule";
  check(chips::chip_is_permanent(hostile) && !chips::chip_remove_allowed(hostile, false),
        "hostile age chip stays locked");
  chips::ChipView job;
  job.tag = "job-rule";
  job.badge = "job";
  job.removable = true;
  check(chips::chip_remove_allowed(job, false) && !chips::chip_remove_allowed(job, true),
        "job chip is overseer-only");
  std::vector<std::string> excludes = {"job-rule"};
  check(!chips::try_remove_transient(excludes, hostile, false) && excludes.size() == 1,
        "try_remove leaves a locked tag");
  check(chips::try_remove_transient(excludes, job, false) && excludes.empty(),
        "try_remove drops a job tag");

  if (failures == 0) std::cout << "search_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
