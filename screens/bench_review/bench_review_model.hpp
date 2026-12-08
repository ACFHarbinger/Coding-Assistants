#pragma once

// Qt-free core for the Bench Review screen: parse GET /bench-review JSON.

#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::bench_review {

struct ScoreMap {
  std::vector<std::pair<std::string, double>> values;
  std::optional<double> get(std::string_view key) const;
};

struct RunRow {
  std::string name;
  std::optional<int64_t> mtime;
  std::string base;
  std::string agent;
  int n_images = 0;
  int n_sheets = 0;
  std::vector<std::string> sheets;
  ScoreMap dev;
  ScoreMap eval;
};

struct RunList {
  std::string root;
  std::vector<std::string> metrics;
  std::vector<RunRow> runs;
};

struct TrendPoint {
  std::string name;
  std::optional<int64_t> mtime;
  double value = 0.0;
};

struct TrendSeries {
  std::string metric;
  std::vector<std::string> splits;
  std::vector<TrendPoint> dev;
  std::vector<TrendPoint> eval;
};

struct DeltaRow {
  std::string file;
  std::string shot;
  std::optional<double> run;
  std::optional<double> base;
  std::optional<double> delta;
};

struct DeltaTable {
  std::string run;
  std::string base;
  std::vector<DeltaRow> dev;
  std::vector<DeltaRow> eval;
};

struct SheetItem {
  std::string file;
  int64_t bytes = 0;
  std::string content_type;
};

struct SheetList {
  std::string run;
  std::vector<SheetItem> sheets;
};

bool parse_run_list(const json_lite::Value& root, RunList& out);
bool parse_trends(const json_lite::Value& root, TrendSeries& out);
bool parse_deltas(const json_lite::Value& root, DeltaTable& out);
bool parse_sheets(const json_lite::Value& root, SheetList& out);

std::string format_score(std::optional<double> value);
std::string format_delta(std::optional<double> value);

}  // namespace rp::dashboard::bench_review
