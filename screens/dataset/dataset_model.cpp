// Qt-free C++17 core for the native dashboard Dataset screen (#224). See dataset_model.hpp.
#include "dataset_model.hpp"

#include "dashboard/core/json/json.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <sstream>

namespace rp::dashboard::dataset {

namespace {

using rp::dashboard::json::JsonValue;

std::map<std::string, long long> count_map(const JsonValue& raw) {
  std::map<std::string, long long> out;
  if (!raw.is_object()) return out;
  for (const auto& [key, value] : raw.object) out[key] = value.as_int();
  return out;
}

std::vector<TagCount> tag_count_list(const JsonValue& raw) {
  std::vector<TagCount> out;
  if (!raw.is_array()) return out;
  for (const JsonValue& item : raw.array) {
    TagCount row;
    row.tag = item.at("tag").as_string();
    row.count = item.at("count").as_int();
    out.push_back(std::move(row));
  }
  return out;
}

std::vector<std::string> string_list(const JsonValue& raw) {
  std::vector<std::string> out;
  if (!raw.is_array()) return out;
  for (const JsonValue& item : raw.array) {
    if (item.is_string() && !item.str.empty()) out.push_back(item.str);
  }
  return out;
}

std::optional<NumericSummary> numeric_summary(const JsonValue& raw) {
  if (!raw.is_object()) return std::nullopt;
  NumericSummary summary;
  summary.min = raw.at("min").as_number();
  summary.max = raw.at("max").as_number();
  summary.mean = raw.at("mean").as_number();
  return summary;
}

}  // namespace

bool catalog_stats_from_json(const std::string& body, CatalogStats& out) {
  JsonValue root;
  if (!rp::dashboard::json::json_parse(body, root) || !root.is_object()) return false;
  out = CatalogStats{};
  out.route = root.at("route").as_string();
  const JsonValue& dataset = root.at("dataset");
  if (dataset.is_string() && !dataset.str.empty()) out.dataset = dataset.str;
  out.images = root.at("images").as_int();
  out.by_review_state = count_map(root.at("by_review_state"));
  out.by_content_tier = count_map(root.at("by_content_tier"));
  out.by_source_site = count_map(root.at("by_source_site"));
  out.by_site_rating = count_map(root.at("by_site_rating"));
  out.by_media_type = count_map(root.at("by_media_type"));
  out.tag_histogram = tag_count_list(root.at("tag_histogram"));
  out.missing_captions = root.at("missing_captions").as_int();
  out.near_dup_clusters = root.at("near_dup_clusters").as_int();
  const JsonValue& widths = root.at("widths");
  if (widths.is_object()) out.widths = std::make_pair(widths.at("min").as_int(), widths.at("max").as_int());
  out.aesthetic_waifu_v3 = numeric_summary(root.at("aesthetic_waifu_v3"));
  out.aesthetic_v25 = numeric_summary(root.at("aesthetic_v25"));
  out.filter_pass_rate = root.at("filter_pass_rate").as_number();
  out.blocking_tags = tag_count_list(root.at("blocking_tags"));
  out.allowlist_as_blocker = string_list(root.at("allowlist_as_blocker"));
  out.skip_log_by_rule = count_map(root.at("skip_log_by_rule"));
  out.list_version = root.at("list_version").as_string();
  return true;
}

double pass_rate_alarm() { return 0.9; }

bool pass_rate_below_alarm(double filter_pass_rate) { return filter_pass_rate < pass_rate_alarm(); }

bool has_allowlist_defect(const CatalogStats& stats) { return !stats.allowlist_as_blocker.empty(); }

std::vector<std::pair<std::string, long long>> sorted_counts(const std::map<std::string, long long>& rows) {
  std::vector<std::pair<std::string, long long>> out(rows.begin(), rows.end());
  std::stable_sort(out.begin(), out.end(),
                   [](const auto& a, const auto& b) { return a.second > b.second; });
  return out;
}

std::string scope_label(const CatalogStats& stats) { return stats.dataset.has_value() ? "Version" : "Catalog"; }

std::string scope_meta(const CatalogStats& stats) { return stats.dataset.has_value() ? *stats.dataset : "all rows"; }

std::string fixed2(double value) {
  std::ostringstream ss;
  ss.setf(std::ios::fixed);
  ss.precision(2);
  ss << value;
  return ss.str();
}

std::string pass_rate_percent(double filter_pass_rate) { return fixed2(filter_pass_rate * 100.0) + "%"; }

std::string url_encode(const std::string& raw) {
  static const char kHex[] = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out += static_cast<char>(c);
    } else {
      out += '%';
      out += kHex[(c >> 4) & 0xF];
      out += kHex[c & 0xF];
    }
  }
  return out;
}

std::string catalog_stats_url(const std::optional<std::string>& dataset) {
  std::string url = "/catalog/stats";
  if (dataset.has_value() && !dataset->empty()) url += "?dataset=" + url_encode(*dataset);
  return url;
}

}  // namespace rp::dashboard::dataset
