// Qt-free C++17 core for the native dashboard Dataset screen (#224). Ports the
// decision logic of dashboard/src/screens/Dataset.tsx so it is unit-testable
// without Qt6. The stats payload comes from the broker-backed
// /catalog/stats route; the core parses, validates and derives the alarm
// states the web screen renders.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::dataset {

struct TagCount {
  std::string tag;
  long long count = 0;
};

struct NumericSummary {
  double min = 0.0;
  double max = 0.0;
  double mean = 0.0;
};

// dashboard/src/catalogTypes.ts CatalogStats.
struct CatalogStats {
  std::string route;
  std::optional<std::string> dataset;
  long long images = 0;
  std::map<std::string, long long> by_review_state;
  std::map<std::string, long long> by_content_tier;
  std::map<std::string, long long> by_source_site;
  std::map<std::string, long long> by_site_rating;
  std::map<std::string, long long> by_media_type;
  std::vector<TagCount> tag_histogram;
  long long missing_captions = 0;
  long long near_dup_clusters = 0;
  std::optional<std::pair<long long, long long>> widths;  // min/max
  std::optional<NumericSummary> aesthetic_waifu_v3;
  std::optional<NumericSummary> aesthetic_v25;
  double filter_pass_rate = 0.0;  // 0..1
  std::vector<TagCount> blocking_tags;
  std::vector<std::string> allowlist_as_blocker;
  std::map<std::string, long long> skip_log_by_rule;
  std::string list_version;
};
bool catalog_stats_from_json(const std::string& body, CatalogStats& out);

// Alarm derivations (Dataset.tsx).
double pass_rate_alarm();               // 0.9
bool pass_rate_below_alarm(double filter_pass_rate);
bool has_allowlist_defect(const CatalogStats& stats);

// Table rows sorted by count desc (web sorts Object.entries desc by value).
std::vector<std::pair<std::string, long long>> sorted_counts(const std::map<std::string, long long>& rows);

// Web display formatting.
std::string scope_label(const CatalogStats& stats);            // "Version" | "Catalog"
std::string scope_meta(const CatalogStats& stats);             // dataset id | "all rows"
std::string pass_rate_percent(double filter_pass_rate);        // "93.5%"
std::string fixed2(double value);                              // "0.71"

// ---------------------------------------------------------------------------
// URLs

std::string url_encode(const std::string& raw);
// /catalog/stats, optionally scoped to a dataset version id.
std::string catalog_stats_url(const std::optional<std::string>& dataset);

}  // namespace rp::dashboard::dataset
