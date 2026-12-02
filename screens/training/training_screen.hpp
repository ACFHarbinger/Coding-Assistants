#pragma once

// Qt 6 Widgets Training screen (#229): pinned LoRA plan (GET /training),
// network plans (GET /training/networks), dataset browser (GET /browse).
// The dashboard does not launch training. Ports dashboard/src/screens/Training.tsx.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QTabWidget>
#include <QTimer>
#include <QWidget>

#include <string>
#include <vector>

#include "training_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_TRAINING_HAS_SCREEN_IFACE 1
#else
#define RP_TRAINING_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::training {

class TrainingWidget : public QWidget {
  Q_OBJECT

 public:
  explicit TrainingWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url);
  void reload();

  const TrainingPlan& plan() const { return plan_; }
  const std::vector<NetworkVariant>& networks() const { return networks_; }
  const BrowseResult& browse() const { return browse_; }
  const std::vector<WorkbenchRunSummary>& workbench_runs() const { return wb_runs_; }
  QString dataset_dir() const;

 signals:
  void plan_loaded();
  void networks_loaded(int count);
  void browse_loaded(int directories);
  void workbench_runs_loaded(int count);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_network_cards();
  void rebuild_plan_card();
  void rebuild_browse_list();
  void rebuild_wb_runs_list();
  void load_browse(const QString& path);
  void load_workbench_runs();
  void poll_selected_workbench_run(bool reset_cursors);
  void launch_workbench_run();
  void stop_selected_workbench_run();
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok,
                bool optional = false);
  void post_json(const QString& path, const std::string& json_body,
                 std::function<void(const QByteArray&)> on_ok);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager nam_;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  TrainingPlan plan_;
  std::vector<NetworkVariant> networks_;
  BrowseResult browse_;
  std::vector<WorkbenchRunSummary> wb_runs_;
  std::string selected_wb_run_id_;
  int wb_log_seq_ = 0;
  int wb_metric_seq_ = 0;
  int wb_ckpt_seq_ = 0;

  QWidget* networks_host_ = nullptr;
  QWidget* plan_host_ = nullptr;
  QLineEdit* dataset_edit_ = nullptr;
  QLabel* browse_path_label_ = nullptr;
  QListWidget* directories_list_ = nullptr;
  QLabel* status_label_ = nullptr;

  // L2 Workbench Launch & Monitor panel.
  QComboBox* wb_kind_combo_ = nullptr;
  QLineEdit* wb_name_edit_ = nullptr;
  QCheckBox* wb_gpu_check_ = nullptr;
  QSpinBox* wb_slot_spin_ = nullptr;
  QCheckBox* wb_dry_run_check_ = nullptr;
  QLineEdit* wb_overrides_edit_ = nullptr;
  QPushButton* wb_launch_btn_ = nullptr;
  QPushButton* wb_stop_btn_ = nullptr;
  QListWidget* wb_runs_list_ = nullptr;
  QPlainTextEdit* wb_logs_view_ = nullptr;
  QListWidget* wb_metrics_list_ = nullptr;
  QListWidget* wb_ckpts_list_ = nullptr;
  QTimer* wb_poll_timer_ = nullptr;
};

#if RP_TRAINING_HAS_SCREEN_IFACE
class TrainingScreen : public rp::dashboard::Screen {
 public:
  explicit TrainingScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  TrainingWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::training
