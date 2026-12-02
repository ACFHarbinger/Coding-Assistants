#pragma once

#include <QComboBox>
#include <QLabel>
#include <QListWidget>
#include <QPixmap>
#include <QTableWidget>
#include <QTabWidget>
#include <QWidget>

#include <string>
#include <vector>

#include "bench_review_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_BENCH_REVIEW_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_BENCH_REVIEW_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::bench_review {

class TrendChart;

class BenchReviewWidget : public QWidget {
  Q_OBJECT

 public:
  explicit BenchReviewWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  void set_runs(const RunList& list);
  const RunList& runs() const { return runs_; }
  void set_trends(const TrendSeries& series);
  const TrendSeries& trends() const { return trends_; }
  void set_deltas(const DeltaTable& table);
  const DeltaTable& deltas() const { return deltas_; }
  QString selected_run() const;
  QString selected_base() const;
  QString selected_metric() const;

 private:
  void build_ui();
  void fill_run_table();
  void fill_trend_table();
  void fill_delta_table();
  void fill_sheet_list();
  void request_trends();
  void request_deltas();
  void request_sheets();
  void request_sheet(const QString& file);
  void on_run_selected();

  ApiClient* api_ = nullptr;
  RunList runs_{};
  TrendSeries trends_{};
  DeltaTable deltas_{};
  SheetList sheets_{};
  int in_flight_ = 0;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QComboBox* metric_ = nullptr;
  QComboBox* base_ = nullptr;
  QTableWidget* run_table_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  TrendChart* chart_ = nullptr;
  QTableWidget* trend_table_ = nullptr;
  QTableWidget* delta_table_ = nullptr;
  QListWidget* sheet_list_ = nullptr;
  QLabel* sheet_view_ = nullptr;
};

#if RP_DASHBOARD_BENCH_REVIEW_HAS_SCREEN_IFACE
class BenchReviewScreen : public rp::dashboard::Screen {
 public:
  explicit BenchReviewScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  BenchReviewWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::bench_review
