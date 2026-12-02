#pragma once

// Qt 6 "Command Telemetry" screen (TASKS lane 24, data-visualisation + analysis suite lane 27):
// a dense dark multi-tab view over our own read-only control data — GPU slots and utilisation,
// HPO study analysis, training-run curves and comparison, benchmark trends, playtest telemetry,
// dataset stats and the agent bus — with filters, drill-down, CSV and PNG export. Read-only:
// it never writes to the control server.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QTabWidget>
#include <QTimer>
#include <QWidget>

#include "telemetry_model.hpp"
#include "telemetry_widgets.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::telemetry {

class TelemetryWidget : public QWidget {
  Q_OBJECT

 public:
  explicit TelemetryWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  void set_snapshot(const Snapshot& snapshot);
  const Snapshot& snapshot() const { return snapshot_; }

  // Export: CSV text for one panel ("hpo", "runs", "playtests", "datasets", "bus") and a PNG of
  // the whole screen. The buttons use a file dialog; tests call these directly with a temp path.
  std::string csv_for(const std::string& panel) const;
  bool export_png(const QString& path);
  void select_study(const std::string& name);  // sets the combo (loads detail through the API)
  void select_run(const std::string& id);
  void select_metric(const std::string& key);

  // Test/inspection accessors.
  QTabWidget* tabs() const { return tabs_; }
  QLabel* summary_label() const { return summary_; }
  QPushButton* refresh_button() const { return refresh_btn_; }
  QTimer* refresh_timer() const { return timer_; }
  QTimer* animation_timer() const { return animation_timer_; }
  PulseDot* live_dot() const { return live_dot_; }
  SlotCardsWidget* gpu_cards() const { return gpu_cards_; }
  LiveLogWidget* bus_log() const { return bus_log_; }
  QLineEdit* bus_search() const { return bus_search_; }
  QLineEdit* study_search() const { return study_search_; }
  QComboBox* study_combo() const { return study_combo_; }
  LineChartWidget* hpo_history() const { return hpo_history_; }
  BarChartWidget* hpo_importance() const { return hpo_importance_; }
  ScatterWidget* hpo_pareto() const { return hpo_pareto_; }
  QTableWidget* hpo_trials_table() const { return hpo_trials_; }
  QLineEdit* run_search() const { return run_search_; }
  QComboBox* run_combo() const { return run_combo_; }
  QComboBox* metric_combo() const { return metric_combo_; }
  QComboBox* compare_combo() const { return compare_combo_; }
  QTableWidget* runs_table() const { return runs_table_; }
  LineChartWidget* training_chart() const { return training_chart_; }
  QLabel* delta_label() const { return delta_label_; }
  QLineEdit* playtest_search() const { return playtest_search_; }
  QTableWidget* playtest_table() const { return playtest_table_; }
  QLineEdit* dataset_search() const { return dataset_search_; }
  QTableWidget* dataset_table() const { return dataset_table_; }
  SparklineWidget* bench_dev_sparkline() const { return bench_dev_sparkline_; }
  SparklineWidget* bench_eval_sparkline() const { return bench_eval_sparkline_; }
  QLabel* trial_detail_label() const { return trial_detail_; }
  QString selected_trial_text() const;

 private:
  void build_ui();
  QWidget* build_overview();
  QWidget* build_hpo();
  QWidget* build_training();
  QWidget* build_benchmarks();
  QWidget* build_playtests();
  QWidget* build_datasets();
  void refresh_study_combo();
  void refresh_run_combo();
  void refresh_metric_combo();
  void render();
  void render_overview();
  void render_hpo();
  void render_training();
  void render_benchmarks();
  void render_playtests();
  void render_datasets();
  void load_study_detail();
  void load_run_metrics();
  void export_csv(const std::string& panel);
  void export_png_dialog();

  ApiClient* api_ = nullptr;
  Snapshot snapshot_{};
  bool loaded_ = false;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  PulseDot* live_dot_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QPushButton* export_png_btn_ = nullptr;
  QTimer* timer_ = nullptr;
  QTimer* animation_timer_ = nullptr;
  double pulse_phase_ = 0.0;
  QTabWidget* tabs_ = nullptr;

  SlotCardsWidget* gpu_cards_ = nullptr;
  SparklineWidget* overview_bench_dev_ = nullptr;
  SparklineWidget* overview_bench_eval_ = nullptr;
  LiveLogWidget* bus_log_ = nullptr;
  QLineEdit* bus_search_ = nullptr;

  QLineEdit* study_search_ = nullptr;
  QComboBox* study_combo_ = nullptr;
  LineChartWidget* hpo_history_ = nullptr;
  BarChartWidget* hpo_importance_ = nullptr;
  ScatterWidget* hpo_pareto_ = nullptr;
  QTableWidget* hpo_trials_ = nullptr;
  QLabel* trial_detail_ = nullptr;

  QLineEdit* run_search_ = nullptr;
  QComboBox* run_combo_ = nullptr;
  QComboBox* compare_combo_ = nullptr;
  QComboBox* metric_combo_ = nullptr;
  QTableWidget* runs_table_ = nullptr;
  LineChartWidget* training_chart_ = nullptr;
  QLabel* delta_label_ = nullptr;

  SparklineWidget* bench_dev_sparkline_ = nullptr;
  SparklineWidget* bench_eval_sparkline_ = nullptr;
  FanChartWidget* bench_fan_ = nullptr;
  CloudWidget* bench_cloud_ = nullptr;

  QLineEdit* playtest_search_ = nullptr;
  QTableWidget* playtest_table_ = nullptr;
  QLabel* playtest_summary_ = nullptr;

  QLineEdit* dataset_search_ = nullptr;
  QTableWidget* dataset_table_ = nullptr;
  QLabel* dataset_summary_ = nullptr;

  std::string selected_trial_params_;  // last clicked trial, for the detail label/CSV export
};

#if RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE
class TelemetryScreen : public rp::dashboard::Screen {
 public:
  explicit TelemetryScreen(QWidget* parent = nullptr);
  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& req) override;

 private:
  TelemetryWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::telemetry
