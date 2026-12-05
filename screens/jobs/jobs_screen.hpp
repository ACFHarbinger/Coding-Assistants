#pragma once

// Qt 6 Widgets Job Queue screen (#222): queue art jobs, filter/search jobs,
// inspect/attach PNG, crop/rotate/undo, rate 1-5, Keep/Reject, and probe ComfyUI.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTimer>
#include <QWidget>

#include <functional>
#include <string>
#include <vector>

#include "jobs_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_JOBS_HAS_SCREEN_IFACE 1
#else
#define RP_JOBS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::jobs {

class JobQueueWidget : public QWidget {
  Q_OBJECT

 public:
  explicit JobQueueWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url, const QString& auth_header = QString());
  void set_status_callback(std::function<void(const std::string&)> cb);

  void reload();
  void probe_comfy_now() { probe_comfy(); }
  void set_workflows(const std::vector<std::string>& workflows);
  void set_jobs(const std::vector<JobRecord>& jobs);
  void select_job(const std::string& job_id);

  const std::vector<JobRecord>& jobs() const { return jobs_; }
  const std::vector<WorkbenchJobRecord>& workbench_jobs() const { return wb_jobs_; }
  const std::string& selected_job_id() const { return selected_id_; }
  void reset_layout_state();
  QSplitter* splitter() const { return splitter_; }
  JobFilter current_status_filter() const { return filter_; }
  QString current_search_filter() const;
  QString current_sort_order() const;
  void set_filters_and_sort(JobFilter filter, const QString& search, const QString& sort_order);
  QSize minimumSizeHint() const override;

 signals:
  void jobs_loaded(int count);
  void workflows_loaded(int count);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void refresh_list();
  void refresh_selected_panel();
  void load_selected_image();
  void post_json(const QString& path,
                 const std::string& json_body,
                 std::function<void(const QByteArray&)> on_ok);
  void upload_png_file();
  void apply_edit();
  void undo_edit();
  void keep_selected();
  void reject_selected();
  void probe_comfy();
  void queue_job();
  void load_workbench_jobs();
  void refresh_workbench_list();
  void poll_selected_workbench_job(bool reset_cursors);
  void launch_workbench_job();
  void stop_selected_workbench_job();
  void set_feedback(const QString& msg, bool is_error);
  const JobRecord* find_selected() const;
  void move_job_selection(int delta);
  void sync_queue_status(int shown, int total);
  void complete_fetch_leg();
  bool eventFilter(QObject* watched, QEvent* event) override;

  QString base_url_ = "http://127.0.0.1:8877";
  QString auth_header_;
  QNetworkAccessManager nam_;
  std::function<void(const std::string&)> status_cb_;

  std::vector<std::string> workflows_;
  std::vector<JobRecord> jobs_;
  std::vector<WorkbenchJobRecord> wb_jobs_;
  std::string selected_id_;
  std::string selected_wb_id_;
  int wb_log_seq_ = 0;
  int wb_metric_seq_ = 0;
  int wb_ckpt_seq_ = 0;
  JobFilter filter_ = JobFilter::All;

  // Left: Queue form.
  QComboBox* workflow_combo_ = nullptr;
  QLineEdit* asset_edit_ = nullptr;
  QSpinBox* seed_spin_ = nullptr;
  QPlainTextEdit* prompt_edit_ = nullptr;
  QPushButton* queue_btn_ = nullptr;
  QLabel* feedback_label_ = nullptr;
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;

  // Middle: Jobs list.
  QSplitter* splitter_ = nullptr;
  QLabel* jobs_count_label_ = nullptr;
  QComboBox* filter_combo_ = nullptr;
  QComboBox* sort_combo_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QListWidget* jobs_list_ = nullptr;
  bool restoring_layout_ = false;

  // Right: Selected job inspector.
  QWidget* detail_panel_ = nullptr;
  QLabel* empty_detail_label_ = nullptr;
  QLabel* selected_header_ = nullptr;
  QLabel* selected_meta_ = nullptr;
  QLabel* preview_label_ = nullptr;
  QPushButton* upload_btn_ = nullptr;
  QLineEdit* crop_x_ = nullptr;
  QLineEdit* crop_y_ = nullptr;
  QLineEdit* crop_w_ = nullptr;
  QLineEdit* crop_h_ = nullptr;
  QComboBox* rotate_combo_ = nullptr;
  QSpinBox* rating_spin_ = nullptr;
  QPlainTextEdit* note_edit_ = nullptr;
  QPushButton* keep_btn_ = nullptr;
  QPushButton* reject_btn_ = nullptr;
  QPushButton* probe_btn_ = nullptr;
  QLabel* comfy_output_ = nullptr;

  // Bottom: Workbench L2 Runs (solver / comfyui / train / finetune).
  QComboBox* wb_kind_combo_ = nullptr;
  QLineEdit* wb_name_edit_ = nullptr;
  QCheckBox* wb_gpu_check_ = nullptr;
  QSpinBox* wb_slot_spin_ = nullptr;
  QCheckBox* wb_dry_run_check_ = nullptr;
  QListWidget* wb_runs_list_ = nullptr;
  QPlainTextEdit* wb_logs_view_ = nullptr;
  QListWidget* wb_metrics_list_ = nullptr;
  QListWidget* wb_ckpts_list_ = nullptr;
  QTimer* wb_poll_timer_ = nullptr;
};

#if RP_JOBS_HAS_SCREEN_IFACE
class JobQueueScreen : public rp::dashboard::Screen {
 public:
  explicit JobQueueScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  void on_layout_reset() override;

 private:
  JobQueueWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::jobs
