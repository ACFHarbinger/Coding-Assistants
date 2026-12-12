#include <cstdlib>
#include <iostream>
#include <string>

#include "screens/bench_review/bench_review_model.hpp"
#include "core/json/json_lite.hpp"

using namespace rp::dashboard::bench_review;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string runs_json = R"({
    "root": "/tmp/runs",
    "metrics": ["composite_score", "dino_cos"],
    "runs": [{
      "name": "child_run", "mtime": 20, "base": "base_run", "agent": "grok",
      "n_images": 2, "n_sheets": 1, "sheets": ["sheet_1.png"],
      "dev": {"composite_score": 0.74, "dino_cos": 0.70},
      "eval": {"composite_score": 0.65}
    }]
  })";
  rp::dashboard::json_lite::Value root;
  expect(rp::dashboard::json_lite::parse(runs_json, root), "parse runs");
  RunList list;
  expect(parse_run_list(root, list), "run list");
  expect(list.runs.size() == 1 && list.runs[0].name == "child_run", "run name");
  expect(list.runs[0].n_sheets == 1 && list.runs[0].sheets[0] == "sheet_1.png", "sheets");
  expect(list.runs[0].dev.get("composite_score").value_or(0) > 0.73, "dev composite");

  const std::string trends_json = R"({
    "metric": "composite_score", "splits": ["dev", "eval"],
    "series": {
      "dev": [{"name": "a", "mtime": 1, "value": 0.70}, {"name": "b", "mtime": 2, "value": 0.74}],
      "eval": [{"name": "a", "mtime": 1, "value": 0.60}]
    }
  })";
  expect(rp::dashboard::json_lite::parse(trends_json, root), "parse trends");
  TrendSeries trends;
  expect(parse_trends(root, trends), "trends");
  expect(trends.dev.size() == 2 && trends.eval.size() == 1, "trend points");
  expect(trends.metric == "composite_score", "trend metric");

  const std::string deltas_json = R"({
    "run": "child_run", "base": "base_run",
    "splits": {
      "dev": [{"file": "dev1_cap_s101.png", "shot": "dev1_cap", "run": 0.70, "base": 0.60, "delta": 0.10}],
      "eval": []
    }
  })";
  expect(rp::dashboard::json_lite::parse(deltas_json, root), "parse deltas");
  DeltaTable deltas;
  expect(parse_deltas(root, deltas), "deltas");
  expect(deltas.dev.size() == 1 && deltas.dev[0].shot == "dev1_cap", "delta shot");
  expect(format_delta(deltas.dev[0].delta) == "+0.1000", "delta format");
  expect(format_delta(std::nullopt) == "—", "null delta");
  expect(format_score(std::nullopt) == "—", "null score");

  const std::string sheets_json = R"({"run": "child_run", "sheets": [{"file": "sheet_1.png", "bytes": 12, "content_type": "image/png"}]})";
  expect(rp::dashboard::json_lite::parse(sheets_json, root), "parse sheets");
  SheetList sheets;
  expect(parse_sheets(root, sheets) && sheets.sheets.size() == 1, "sheets");

  expect(!parse_run_list(rp::dashboard::json_lite::Value::array(), list), "reject non-object runs");
  std::cout << "bench_review_core_test OK\n";
  return 0;
}
