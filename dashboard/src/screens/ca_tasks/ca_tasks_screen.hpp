#pragma once

// Qt 6 "Tasks" screen (id "ca-tasks", lane S2): CA workflow tasks. A filterable task list
// with counts, the selected task's stages and timeline, and the advance / retry / cancel /
// complete-member actions the store allows for its status.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QTreeWidget>
#include <QWidget>

#include <optional>
#include <string>
#include <vector>

#include "ca_tasks_core.hpp"
#include "core/screen.h"
#include "screens/ca_tasks/ca_widgets.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_tasks {

class CaTasksWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaTasksWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // GET /ca/tasks (with the status filter), then the selected task's timeline
  void select_task(const QString& id);
  // Navigation: select task `id`; when the filtered list does not hold it, read it with
  // GET /ca/tasks/{id} and show it anyway.
  void open_task(const QString& id);

  // Replies, also fed directly by the offscreen smoke test.
  void show_tasks(const std::vector<TaskRecord>& tasks);
  void show_timeline(const Timeline& timeline);
  void show_problem(int status, const QString& server_error, const QString& transport_error);

  // Introspection for the smoke test.
  QTableWidget* task_table() const { return task_table_; }
  QTreeWidget* step_tree() const { return step_tree_; }
  QTreeWidget* timeline_tree() const { return timeline_tree_; }
  QComboBox* status_filter() const { return status_filter_; }
  QLabel* title_label() const { return title_label_; }
  QPushButton* status_pill() const { return status_pill_; }
  QPushButton* advance_button() const { return advance_btn_; }
  QPushButton* retry_button() const { return retry_btn_; }
  QPushButton* cancel_button() const { return cancel_btn_; }
  QPushButton* complete_button() const { return complete_btn_; }
  QComboBox* member_combo() const { return member_combo_; }
  QLineEdit* from_edit() const { return from_edit_; }
  QLineEdit* note_edit() const { return note_edit_; }
  QString problem_text() const { return banner_.text(); }
  QString result_text() const { return result_label_->text(); }
  QString timeline_text() const { return timeline_label_->text(); }
  QString stat_text(int index) const;
  std::optional<TaskRecord> selected() const { return selected_; }

 private:
  void build_ui();
  void show_detail();
  void load_timeline();
  void load_task(const QString& id);  // GET /ca/tasks/{id} for a task off the list
  // refresh(), keeping any banner shown since `mark` (a write's refusal) when the list loads.
  void refresh_from(int mark);
  // After a refused action: read the task again, since the server may have changed it while
  // refusing (a retry past max_retries marks the task failed). Call it before the refusal
  // is shown, so the read keeps the refusal on screen.
  void reload_after_refusal();
  // POST `path` with `body`; on success the reply is the updated task.
  void run_action(const QString& label, const QString& path, const std::string& body);

  rp::dashboard::ApiClient* api_ = nullptr;
  bool in_flight_ = false;
  bool refresh_again_ = false;  // a refresh asked for while the list GET was out
  int again_mark_ = 0;  // the oldest banner mark of the refreshes asked for meanwhile
  std::vector<TaskRecord> tasks_;
  std::optional<TaskRecord> selected_;
  QString wanted_id_;
  QString pinned_id_;  // a navigated-to task, kept even when the filter hides it
  int detail_gen_ = 0;  // drops a stale GET /ca/tasks/{id} reply

  ca_work::ProblemBanner banner_;
  QComboBox* status_filter_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  std::vector<ca_work::StatTile> stats_;
  QTableWidget* task_table_ = nullptr;
  QLabel* title_label_ = nullptr;
  QPushButton* status_pill_ = nullptr;
  QLabel* meta_label_ = nullptr;
  QTreeWidget* step_tree_ = nullptr;
  QLineEdit* from_edit_ = nullptr;
  QLineEdit* note_edit_ = nullptr;
  QPushButton* advance_btn_ = nullptr;
  QPushButton* retry_btn_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
  QComboBox* member_combo_ = nullptr;
  QPushButton* complete_btn_ = nullptr;
  QLabel* result_label_ = nullptr;
  QLabel* timeline_label_ = nullptr;
  QTreeWidget* timeline_tree_ = nullptr;
};

class CaTasksScreen : public rp::dashboard::Screen {
 public:
  explicit CaTasksScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaTasksWidget* tasks_widget() const { return widget_; }

 private:
  CaTasksWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_tasks
