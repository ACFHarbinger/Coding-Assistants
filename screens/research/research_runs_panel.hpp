#pragma once

// Research screen, "Runs" tab: experiment run list (search + agent filter),
// per-run detail with OG / base / run images per shot (loaded asynchronously),
// per-shot dino_cos deltas, a metrics panel, per-image SFW checkboxes, SFW
// notes, side-by-side compare of two runs, and the "Launch experiment…"
// dialog with live job status, log tail and cancel.

#include <QDialog>
#include <QWidget>

#include <functional>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "research_model.hpp"

class QCheckBox;
class QComboBox;
class QGridLayout;
class QGroupBox;
class QLabel;
class QLineEdit;
class QPlainTextEdit;
class QPushButton;
class QScrollArea;
class QSplitter;
class QTableWidget;
class QTimer;

namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::research {

class ResearchClient;

class LaunchDialog : public QDialog {
 public:
  explicit LaunchDialog(QWidget* parent = nullptr);

  void set_runs(const std::vector<std::string>& run_names, const QString& preferred_base);
  void set_form(const LaunchForm& form);
  LaunchForm form() const;
  void show_error(const QString& text);
  QString error_text() const;
  void set_busy(bool busy);

  // Called with a locally valid form when the overseer presses Launch.
  std::function<void(const LaunchForm&)> on_submit;
  void submit();  // also bound to the Launch button

 private:
  void update_preview();

  std::vector<std::string> existing_;
  QLineEdit* name_ = nullptr;
  QLineEdit* agent_ = nullptr;
  QComboBox* base_ = nullptr;
  QCheckBox* all_shots_ = nullptr;
  std::vector<QCheckBox*> shot_boxes_;
  QPlainTextEdit* edit_ = nullptr;
  QLabel* preview_ = nullptr;
  QLabel* error_ = nullptr;
  QPushButton* launch_ = nullptr;
};

class RunsPanel : public QWidget {
  Q_OBJECT

 public:
  explicit RunsPanel(ResearchClient* client, QWidget* parent = nullptr);

  void reload();
  void set_runs(const std::vector<RunSummary>& runs);
  // Selects a run (loads its detail). When the list is not loaded yet the
  // name is kept and applied once it is.
  void select_run(const QString& name);
  void set_run_detail(const RunDetail& detail);
  void set_compare(const QString& other_run);  // empty = no compare
  void set_compare_detail(const RunDetail& detail);

  void set_filter(const RunFilter& filter);
  void open_launch_dialog();
  void cancel_job();
  void reset_layout_state();
  void open_selected_graph();

  // Inspection helpers for tests.
  const std::vector<RunSummary>& runs() const { return runs_; }
  const std::vector<RunSummary>& visible_runs() const { return visible_; }
  QString selected_run() const { return QString::fromStdString(selected_); }
  const RunDetail& detail() const { return detail_; }
  QString compare_run() const { return QString::fromStdString(compare_name_); }
  LaunchDialog* launch_dialog() const { return launch_dialog_; }
  QString job_status_text() const;
  QString job_id() const { return QString::fromStdString(job_.id); }
  QTableWidget* run_table() const { return run_table_; }
  QTableWidget* metrics_table() const { return metrics_; }
  int image_tile_count() const;
  int loaded_image_count() const { return loaded_images_; }
  int sfw_checkbox_count() const;
  bool toggle_sfw(const QString& file, bool checked);  // as if the box was clicked
  QString notes_text() const;
  common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void runs_loaded(int count);
  void run_loaded(const QString& name);
  void image_loaded(const QString& key);
  void sfw_saved(const QString& file, bool checked);
  void job_updated(const QString& status);
  void status_message(const QString& text);
  // A run's API-format workflow, fetched for the Graphs tab.
  void graph_requested(const QByteArray& json, const QString& display_name);

 private:
  void build_ui();
  void rebuild_run_table();
  void load_detail(const std::string& name, bool compare);
  void rebuild_detail();
  void rebuild_metrics();
  void rebuild_grid();
  void clear_grid();
  QWidget* make_tile(const QString& caption, const std::string& run_name, const ImageRef& ref,
                     const RunDetail* owner, bool with_delta, bool with_sfw);
  void open_zoom(const QString& title, const QString& path);
  void submit_launch(const LaunchForm& form);
  void show_job(const LaunchJob& job);
  void poll_job();
  void fetch_jobs();
  void put_sfw(const std::string& file, bool checked);

  ResearchClient* client_ = nullptr;
  std::vector<RunSummary> runs_;
  std::vector<RunSummary> visible_;
  RunFilter filter_;
  std::string selected_;
  std::string pending_select_;
  RunDetail detail_;
  bool has_detail_ = false;
  std::string compare_name_;
  RunDetail compare_;
  bool has_compare_ = false;
  LaunchJob job_;
  int loaded_images_ = 0;
  bool updating_ = false;

  common::ScreenStatusStrip* status_strip_ = nullptr;
  QSplitter* splitter_ = nullptr;
  QLineEdit* search_ = nullptr;
  QComboBox* agent_ = nullptr;
  QLabel* count_label_ = nullptr;
  QTableWidget* run_table_ = nullptr;
  QPushButton* launch_button_ = nullptr;

  QGroupBox* job_box_ = nullptr;
  QLabel* job_status_ = nullptr;
  QPlainTextEdit* job_log_ = nullptr;
  QPushButton* job_cancel_ = nullptr;
  QTimer* job_timer_ = nullptr;

  QLabel* title_ = nullptr;
  QLabel* meta_ = nullptr;
  QLabel* notes_ = nullptr;
  QComboBox* compare_combo_ = nullptr;
  QComboBox* graph_combo_ = nullptr;
  QPushButton* graph_btn_ = nullptr;
  QTableWidget* metrics_ = nullptr;
  QWidget* grid_host_ = nullptr;
  QGridLayout* grid_ = nullptr;
  QLabel* detail_empty_ = nullptr;
  QScrollArea* detail_scroll_ = nullptr;
  QPlainTextEdit* config_view_ = nullptr;
  std::map<std::string, QCheckBox*> sfw_boxes_;

  LaunchDialog* launch_dialog_ = nullptr;
};

}  // namespace rp::dashboard::research
