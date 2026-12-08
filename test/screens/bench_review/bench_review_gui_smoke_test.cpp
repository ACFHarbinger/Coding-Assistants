#include <QApplication>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/bench_review/register.hpp"
#include "screens/bench_review/bench_review_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::bench_review::create_bench_review_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen != nullptr, "create");
  check(screen->descriptor().id == "bench-review", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");

  auto* widget = static_cast<rp::dashboard::bench_review::BenchReviewWidget*>(screen->widget());
  rp::dashboard::bench_review::RunList list;
  list.root = "/tmp/runs";
  list.metrics = {"composite_score", "dino_cos"};
  rp::dashboard::bench_review::RunRow row;
  row.name = "child_run";
  row.n_sheets = 1;
  row.dev.values.emplace_back("composite_score", 0.74);
  row.eval.values.emplace_back("composite_score", 0.65);
  list.runs.push_back(row);
  widget->set_runs(list);
  check(widget->runs().runs.size() == 1, "model round-trip");
  check(widget->selected_metric() == "composite_score" || widget->selected_metric() == "dino_cos",
        "metric combo");

  rp::dashboard::bench_review::TrendSeries trends;
  trends.metric = "composite_score";
  trends.dev.push_back({"a", 1, 0.70});
  trends.dev.push_back({"b", 2, 0.74});
  widget->set_trends(trends);
  check(widget->trends().dev.size() == 2, "trends applied");

  if (failures == 0) std::cout << "bench_review_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
