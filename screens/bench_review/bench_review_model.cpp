#include "bench_review_model.hpp"

#include <cmath>
#include <cstdio>
#include <string_view>

namespace rp::dashboard::bench_review {

namespace {

std::optional<double> opt_number(const json_lite::Value& obj, std::string_view key) {
  const auto* v = obj.find(key);
  if (!v || !v->is_number()) return std::nullopt;
  return v->double_val;
}

ScoreMap parse_scores(const json_lite::Value* obj) {
  ScoreMap out;
  if (!obj || !obj->is_object()) return out;
  for (const auto& kv : obj->obj_val) {
    if (kv.second.is_number()) out.values.emplace_back(kv.first, kv.second.double_val);
  }
  return out;
}

std::vector<TrendPoint> parse_points(const json_lite::Value* arr) {
  std::vector<TrendPoint> out;
  if (!arr || !arr->is_array()) return out;
  for (const auto& item : arr->arr_val) {
    if (!item.is_object()) continue;
    TrendPoint p;
    p.name = item.string_or("name");
    p.mtime = item.opt_int("mtime");
    const auto value = opt_number(item, "value");
    if (!value || p.name.empty()) continue;
    p.value = *value;
    out.push_back(std::move(p));
  }
  return out;
}

std::vector<DeltaRow> parse_delta_rows(const json_lite::Value* arr) {
  std::vector<DeltaRow> out;
  if (!arr || !arr->is_array()) return out;
  for (const auto& item : arr->arr_val) {
    if (!item.is_object()) continue;
    DeltaRow row;
    row.file = item.string_or("file");
    row.shot = item.string_or("shot");
    row.run = opt_number(item, "run");
    row.base = opt_number(item, "base");
    row.delta = opt_number(item, "delta");
    if (!row.file.empty()) out.push_back(std::move(row));
  }
  return out;
}

std::string fmt6(double v) {
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%.4f", v);
  return buf;
}

}  // namespace

std::optional<double> ScoreMap::get(std::string_view key) const {
  for (const auto& kv : values) {
    if (kv.first == key) return kv.second;
  }
  return std::nullopt;
}

bool parse_run_list(const json_lite::Value& root, RunList& out) {
  if (!root.is_object()) return false;
  out = {};
  out.root = root.string_or("root");
  if (const auto* metrics = root.find("metrics"); metrics && metrics->is_array()) {
    for (const auto& m : metrics->arr_val) {
      if (m.is_string()) out.metrics.push_back(m.str_val);
    }
  }
  const auto* runs = root.find("runs");
  if (!runs || !runs->is_array()) return false;
  for (const auto& item : runs->arr_val) {
    if (!item.is_object()) continue;
    RunRow row;
    row.name = item.string_or("name");
    if (row.name.empty()) continue;
    row.mtime = item.opt_int("mtime");
    row.base = item.string_or("base");
    row.agent = item.string_or("agent");
    row.n_images = static_cast<int>(item.int_or("n_images"));
    row.n_sheets = static_cast<int>(item.int_or("n_sheets"));
    if (const auto* sheets = item.find("sheets"); sheets && sheets->is_array()) {
      for (const auto& s : sheets->arr_val) {
        if (s.is_string()) row.sheets.push_back(s.str_val);
      }
    }
    row.dev = parse_scores(item.find("dev"));
    row.eval = parse_scores(item.find("eval"));
    out.runs.push_back(std::move(row));
  }
  return true;
}

bool parse_trends(const json_lite::Value& root, TrendSeries& out) {
  if (!root.is_object()) return false;
  out = {};
  out.metric = root.string_or("metric");
  if (const auto* splits = root.find("splits"); splits && splits->is_array()) {
    for (const auto& s : splits->arr_val) {
      if (s.is_string()) out.splits.push_back(s.str_val);
    }
  }
  const auto* series = root.find("series");
  if (!series || !series->is_object()) return false;
  out.dev = parse_points(series->find("dev"));
  out.eval = parse_points(series->find("eval"));
  return !out.metric.empty();
}

bool parse_deltas(const json_lite::Value& root, DeltaTable& out) {
  if (!root.is_object()) return false;
  out = {};
  out.run = root.string_or("run");
  out.base = root.string_or("base");
  const auto* splits = root.find("splits");
  if (!splits || !splits->is_object()) return false;
  out.dev = parse_delta_rows(splits->find("dev"));
  out.eval = parse_delta_rows(splits->find("eval"));
  return !out.run.empty() && !out.base.empty();
}

bool parse_sheets(const json_lite::Value& root, SheetList& out) {
  if (!root.is_object()) return false;
  out = {};
  out.run = root.string_or("run");
  const auto* sheets = root.find("sheets");
  if (!sheets || !sheets->is_array()) return false;
  for (const auto& item : sheets->arr_val) {
    if (!item.is_object()) continue;
    SheetItem row;
    row.file = item.string_or("file");
    row.bytes = item.int_or("bytes");
    row.content_type = item.string_or("content_type");
    if (!row.file.empty()) out.sheets.push_back(std::move(row));
  }
  return !out.run.empty();
}

std::string format_score(std::optional<double> value) {
  if (!value) return "—";
  return fmt6(*value);
}

std::string format_delta(std::optional<double> value) {
  if (!value) return "—";
  const double v = *value;
  if (std::fabs(v) < 5e-7) return "0.0000";
  return (v > 0 ? "+" : "−") + fmt6(std::fabs(v));
}

}  // namespace rp::dashboard::bench_review
