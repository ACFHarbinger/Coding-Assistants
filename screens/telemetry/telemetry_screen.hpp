#pragma once

// Qt 6 "Command Telemetry" screen (TASKS lane 24): one dense dark view over our
// own read-only control data — GPU slots, job queue, HPO studies, benchmark
// trends, training runs and the agent bus — refreshed on a timer. Read-only:
// it never writes to the control server.

#include <QLabel>
#include <QPushButton>
#include <QTimer>
#include <QVBoxLayout>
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

  SparklineWidget* jobs_sparkline() const { return jobs_sparkline_; }
  SparklineWidget* bench_dev_sparkline() const { return bench_dev_sparkline_; }
  SparklineWidget* bench_eval_sparkline() const { return bench_eval_sparkline_; }
  HeatStripWidget* gpu_heat() const { return gpu_heat_; }
  FanChartWidget* hpo_fan() const { return hpo_fan_; }
  CloudWidget* cloud() const { return cloud_; }
  LiveLogWidget* log() const { return log_; }
  QLabel* summary_label() const { return summary_; }
  QPushButton* refresh_button() const { return refresh_btn_; }
  QTimer* refresh_timer() const { return timer_; }

 private:
  void build_ui();
  void render();

  ApiClient* api_ = nullptr;
  Snapshot snapshot_{};
  bool loaded_ = false;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTimer* timer_ = nullptr;
  HeatStripWidget* gpu_heat_ = nullptr;
  SparklineWidget* jobs_sparkline_ = nullptr;
  FanChartWidget* hpo_fan_ = nullptr;
  SparklineWidget* bench_dev_sparkline_ = nullptr;
  SparklineWidget* bench_eval_sparkline_ = nullptr;
  CloudWidget* cloud_ = nullptr;
  LiveLogWidget* log_ = nullptr;
};

#if RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE
class TelemetryScreen : public rp::dashboard::Screen {
 public:
  explicit TelemetryScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  TelemetryWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::telemetry
