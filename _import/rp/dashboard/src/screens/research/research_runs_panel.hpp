#pragma once

// Research screen, "Runs" tab: experiment run list (search + agent filter),
// per-run detail with OG / base / run images per shot (loaded asynchronously),
// per-shot dino_cos deltas, a metrics panel, per-image T1 checkboxes, T1
// notes, side-by-side compare of two runs, and the "Launch experiment…"
// dialog (one edit, or a sweep of one template over up to 12 values; Rebase
// and Extra diagnostics boxes) with
// live job status, log tail and cancel. Next to the run list: the lineage
// tree, the leaderboard and the queue watcher (research_insights_panels).
// "Add to journal…" asks the screen to prefill the journal's Add result form.

#include <QDialog>
#include <QWidget>

#include <functional>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "research_evidence.hpp"
#include "research_insights.hpp"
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
class QTabWidget;
class QTableWidget;
class QTimer;

namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::research {

class ResearchClient;
class LeaderboardView;
class LineageView;
class QueueWatcher;

class LaunchDialog : public QDialog {
 public:
  explicit LaunchDialog(QWidget* parent = nullptr);

  void set_runs(const std::vector<std::string>& run_names, const QString& preferred_base);
  void set_form(const LaunchForm& form);
  LaunchForm form() const;
  void show_error(const QString& text);
  QString error_text() const;
  void set_busy(bool busy);

  // Sweep mode: the edit box holds a template with {v}; `values` lists the
  // values ("3.0, 3.5, 4.0"); one job per value, named <name>_<i>.
  void set_sweep(bool on);
  bool is_sweep() const;
  void set_sweep_values(const QString& values);
  std::vector<std::string> sweep_values() const;
  QString preview_text() const;
  // exp.py --rebase / --extra; both apply to a single launch and to every job of a sweep.
  QCheckBox* rebase_box() const { return rebase_; }
  QCheckBox* extra_box() const { return extra_; }

  // Called with a locally valid form when the overseer presses Launch.
  std::function<void(const LaunchForm&)> on_submit;
  // Sweep mode: the template form (edit = template) and the values.
  std::function<void(const LaunchForm&, const std::vector<std::string>&)> on_submit_sweep;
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
  QCheckBox* sweep_ = nullptr;
  QCheckBox* rebase_ = nullptr;
  QCheckBox* extra_ = nullptr;
  QLineEdit* values_ = nullptr;
  QWidget* values_row_ = nullptr;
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
  void request_add_to_journal();  // emits add_to_journal_requested for the shown run
  void reload_lineage();

  // Side views next to the run list.
  enum SideView { ListView = 0, LineageSide = 1, LeaderboardSide = 2, QueueSide = 3 };
  void show_side_view(SideView view);
  SideView side_view() const;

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
  // Columns of the run table that were added after the first eight.
  enum RunColumn { NoiseColumn = 8, SlotColumn = 9 };
  QComboBox* sig_filter() const { return sig_filter_; }
  QTableWidget* significance_table() const { return sig_table_; }
  QTableWidget* diagnostics_table() const { return extra_table_; }
  QString significance_text() const;  // headline + split lines, as shown; empty when hidden
  QString alerts_text() const;        // slot warning, missing images, score coverage; empty when hidden
  QString meta_text() const;
  QStringList tile_placeholders() const;  // text of every tile that has no picture to load
  int image_tile_count() const;
  int loaded_image_count() const { return loaded_images_; }
  int t1_checkbox_count() const;
  bool toggle_t1(const QString& file, bool checked);  // as if the box was clicked
  int t1_batch_button_count() const;
  // Clicks the per-tile "Mark this shot + seed T1-checked across runs" button.
  bool trigger_t1_batch(const QString& file);
  QDialog* t1_batch_dialog() const { return t1_batch_dialog_; }
  QPushButton* t1_batch_undo_button() const { return undo_t1_btn_; }
  QString last_t1_batch_id() const { return last_t1_batch_id_; }
  QString notes_text() const;
  common::ScreenStatusStrip* status_strip() const { return status_strip_; }
  QTabWidget* side_tabs() const { return side_tabs_; }
  QScrollArea* detail_scroll() const { return detail_scroll_; }
  LineageView* lineage_view() const { return lineage_; }
  LeaderboardView* leaderboard_view() const { return leaderboard_; }
  QueueWatcher* queue_watcher() const { return queue_; }
  const std::vector<LineageNode>& lineage_nodes() const { return lineage_nodes_; }

 signals:
  void runs_loaded(int count);
  void run_loaded(const QString& name);
  void image_loaded(const QString& key);
  void t1_saved(const QString& file, bool checked);
  void job_updated(const QString& status);
  void status_message(const QString& text);
  // A run's API-format workflow, fetched for the Graphs tab.
  void graph_requested(const QByteArray& json, const QString& display_name);
  void lineage_loaded(int count);
  // "Add to journal…" on the shown run (the screen opens the Add result form).
  void add_to_journal_requested(const QString& run);

 private:
  void build_ui();
  void rebuild_run_table();
  void load_detail(const std::string& name, bool compare);
  void rebuild_detail();
  void rebuild_metrics();
  void rebuild_evidence();
  void rebuild_grid();
  void clear_grid();
  QWidget* make_tile(const QString& caption, const std::string& run_name, const ImageRef& ref,
                     const RunDetail* owner, bool with_delta, bool with_t1,
                     const QString& placeholder = QString());
  void open_zoom(const QString& title, const QString& path);
  void submit_launch(const LaunchForm& form);
  void submit_sweep(const LaunchForm& form, const std::vector<std::string>& values);
  void show_job(const LaunchJob& job);
  void poll_job();
  void fetch_jobs();
  void put_t1(const std::string& file, bool checked);
  void open_t1_batch(const std::string& shot, int seed);
  void undo_last_t1_batch();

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
  QLabel* alerts_ = nullptr;
  QGroupBox* sig_box_ = nullptr;
  QLabel* sig_lines_ = nullptr;
  QTableWidget* sig_table_ = nullptr;
  QLabel* sig_footer_ = nullptr;
  QGroupBox* extra_box_ = nullptr;
  QTableWidget* extra_table_ = nullptr;
  QLabel* extra_note_ = nullptr;
  QComboBox* sig_filter_ = nullptr;
  QComboBox* compare_combo_ = nullptr;
  QComboBox* graph_combo_ = nullptr;
  QPushButton* graph_btn_ = nullptr;
  QPushButton* journal_btn_ = nullptr;
  QPushButton* undo_t1_btn_ = nullptr;
  QDialog* t1_batch_dialog_ = nullptr;
  QString last_t1_batch_id_;
  QTableWidget* metrics_ = nullptr;
  QWidget* grid_host_ = nullptr;
  QGridLayout* grid_ = nullptr;
  QLabel* detail_empty_ = nullptr;
  QScrollArea* detail_scroll_ = nullptr;
  QPlainTextEdit* config_view_ = nullptr;
  std::map<std::string, QCheckBox*> t1_boxes_;

  LaunchDialog* launch_dialog_ = nullptr;

  QTabWidget* side_tabs_ = nullptr;
  LineageView* lineage_ = nullptr;
  LeaderboardView* leaderboard_ = nullptr;
  QueueWatcher* queue_ = nullptr;
  std::vector<LineageNode> lineage_nodes_;
};

}  // namespace rp::dashboard::research
