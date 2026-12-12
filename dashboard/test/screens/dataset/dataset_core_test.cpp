// Unit tests for the Dataset core (dataset_model.cpp). Uses a fixture payload
// shaped like catalog.db.Catalog.stats output (see dashboard/src/catalogTypes.ts).
#include "screens/dataset/dataset_model.hpp"

#include <iostream>
#include <string>

namespace {

int failures = 0;

void expect(bool condition, const std::string& name) {
  if (!condition) {
    std::cerr << "FAIL: " << name << "\n";
    failures++;
  }
}

const char* kFixture =
    "{\"route\":\"/catalog/stats\",\"dataset\":null,\"images\":1280,"
    "\"by_review_state\":{\"kept\":900,\"quarantine\":30,\"rejected\":350},"
    "\"by_content_tier\":{\"T0\":700,\"T1\":400,\"T2\":180},"
    "\"by_source_site\":{\"danbooru\":1000,\"gelbooru\":280},"
    "\"by_site_rating\":{\"s\":900,\"q\":380},"
    "\"by_media_type\":{\"png\":1280},"
    "\"tag_histogram\":[{\"tag\":\"1girl\",\"count\":900},{\"tag\":\"solo\",\"count\":450}],"
    "\"missing_captions\":12,\"near_dup_clusters\":7,"
    "\"widths\":{\"min\":512,\"max\":1536},"
    "\"aesthetic_waifu_v3\":{\"min\":0.1,\"max\":0.9,\"mean\":0.55},"
    "\"aesthetic_v25\":null,"
    "\"filter_pass_rate\":0.935,"
    "\"blocking_tags\":[{\"tag\":\"bad\",\"count\":40}],"
    "\"allowlist_as_blocker\":[],"
    "\"skip_log_by_rule\":{\"banned\":40,\"small\":10},"
    "\"list_version\":\"3\"}";

}  // namespace

int main() {
  using namespace rp::dashboard::dataset;

  // Full parse.
  CatalogStats stats;
  expect(catalog_stats_from_json(kFixture, stats), "fixture parses");
  expect(stats.route == "/catalog/stats", "route");
  expect(!stats.dataset.has_value(), "dataset null");
  expect(stats.images == 1280, "images");
  expect(stats.by_review_state.at("kept") == 900 && stats.by_review_state.at("rejected") == 350,
         "review states");
  expect(stats.by_content_tier.at("T2") == 180, "tiers");
  expect(stats.by_source_site.at("danbooru") == 1000, "sources");
  expect(stats.by_site_rating.at("q") == 380, "site ratings");
  expect(stats.by_media_type.at("png") == 1280, "media types");
  expect(stats.tag_histogram.size() == 2 && stats.tag_histogram[0].tag == "1girl" &&
             stats.tag_histogram[0].count == 900,
         "tag histogram");
  expect(stats.missing_captions == 12 && stats.near_dup_clusters == 7, "quality numbers");
  expect(stats.widths.has_value() && stats.widths->first == 512 && stats.widths->second == 1536,
         "widths");
  expect(stats.aesthetic_waifu_v3.has_value() && stats.aesthetic_waifu_v3->mean == 0.55, "waifu summary");
  expect(!stats.aesthetic_v25.has_value(), "null aes summary");
  expect(stats.filter_pass_rate == 0.935, "pass rate");
  expect(stats.blocking_tags.size() == 1 && stats.blocking_tags[0].tag == "bad", "blocking tags");
  expect(stats.allowlist_as_blocker.empty(), "allowlist defect empty");
  expect(stats.skip_log_by_rule.at("banned") == 40, "skip log");
  expect(stats.list_version == "3", "list version");

  // Garbage rejected.
  CatalogStats junk;
  expect(!catalog_stats_from_json("not json", junk), "garbage rejected");
  expect(!catalog_stats_from_json("[1,2]", junk), "non-object rejected");

  // Alarm derivations.
  expect(pass_rate_alarm() == 0.9, "alarm threshold");
  expect(!pass_rate_below_alarm(0.935), "healthy pass rate");
  expect(pass_rate_below_alarm(0.899), "alarming pass rate");
  expect(!has_allowlist_defect(stats), "no defect");
  stats.allowlist_as_blocker.push_back("trusted_tag");
  expect(has_allowlist_defect(stats), "defect flagged");

  // Sorted counts: by value desc, stable on ties.
  {
    std::map<std::string, long long> rows = {{"b", 2}, {"a", 5}, {"c", 2}, {"d", 9}};
    auto sorted = sorted_counts(rows);
    expect(sorted.size() == 4 && sorted[0].first == "d" && sorted[0].second == 9, "sort head");
    expect(sorted[1].first == "a", "sort second");
    expect(sorted[2].first == "b" && sorted[3].first == "c", "tie keeps key order");
  }

  // Display formatting.
  expect(scope_label(stats) == "Catalog" && scope_meta(stats) == "all rows", "scope catalog");
  stats.dataset = "uuid-1";
  expect(scope_label(stats) == "Version" && scope_meta(stats) == "uuid-1", "scope version");
  expect(pass_rate_percent(0.935) == "93.50%", "pass rate percent");
  expect(fixed2(0.1) == "0.10" && fixed2(0.555) == "0.56", "fixed2 rounding");

  // URLs.
  expect(catalog_stats_url(std::nullopt) == "/catalog/stats", "stats url");
  expect(catalog_stats_url("") == "/catalog/stats", "stats url empty dataset");
  expect(catalog_stats_url("a b") == "/catalog/stats?dataset=a%20b", "stats url encodes");

  if (failures > 0) {
    std::cerr << failures << " dataset core test(s) failed\n";
    return 1;
  }
  std::cout << "dataset core tests passed\n";
  return 0;
}
