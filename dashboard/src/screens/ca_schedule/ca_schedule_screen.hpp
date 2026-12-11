#pragma once

// Qt 6 "Schedule" screen (id "ca-schedule", lane S2): scheduled goals (list, detail,
// cancel, create), a manual tick, and the systemd trigger that ticks on a timer.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QWidget>

#include <optional>
#include <string>
#include <vector>

#include "ca_schedule_core.hpp"
#include "core/screen.h"
#include "screens/ca_tasks/ca_widgets.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_schedule {

class CaScheduleWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaScheduleWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // the task list and the trigger status

  // Replies, also fed directly by the offscreen smoke test.
  void show_tasks(const std::vector<ScheduledTask>& tasks);
  void show_trigger(const TriggerStatus& status);
  void show_problem(int status, const QString& server_error, const QString& transport_error);
  void select_task(const QString& id);

  // Introspection for the smoke test.
  QTableWidget* task_table() const { return task_table_; }
  QLabel* detail_label() const { return detail_label_; }
  QLabel* detail_title() const { return detail_title_; }
  std::optional<ScheduledTask> selected() const { return selected_; }
  QPushButton* cancel_button() const { return cancel_btn_; }
  QPushButton* tick_button() const { return tick_btn_; }
  QPushButton* trigger_pill() const { return trigger_pill_; }
  QLabel* trigger_detail() const { return trigger_detail_; }
  QPushButton* install_button() const { return install_btn_; }
  QPushButton* remove_button() const { return remove_btn_; }
  QLineEdit* interval_edit() const { return interval_edit_; }
  QLineEdit* trigger_workspace_edit() const { return trigger_ws_edit_; }
  QLineEdit* name_edit() const { return name_edit_; }
  QPlainTextEdit* instruction_edit() const { return instruction_edit_; }
  QComboBox* target_combo() const { return target_combo_; }
  QLineEdit* agent_edit() const { return agent_edit_; }
  QLineEdit* workspace_edit() const { return workspace_edit_; }
  QLineEdit* fire_at_edit() const { return fire_at_edit_; }
  QLineEdit* repeat_edit() const { return repeat_edit_; }
  QLineEdit* attempts_edit() const { return attempts_edit_; }
  QPushButton* create_button() const { return create_btn_; }
  QString problem_text() const { return banner_.text(); }
  QString trigger_problem_text() const { return trigger_banner_.text(); }
  QString result_text() const { return result_label_->text(); }
  QString stat_text(int index) const;

 private:
  void build_ui();
  void show_detail();
  void load_trigger();
  void show_trigger_unknown();  // the status GET failed: "Unknown", no Remove
  // React ScheduleTriggerSection: Install needs systemd available and a workspace.
  void update_install();
  void post(const QString& path, const std::string& body, const QString& label, bool trigger);

  rp::dashboard::ApiClient* api_ = nullptr;
  bool in_flight_ = false;
  bool refresh_again_ = false;  // a refresh asked for while the list GET was out
  bool trigger_available_ = false;  // the last trigger status said systemd is available
  int trigger_gen_ = 0;  // only the newest trigger status is shown
  std::vector<ScheduledTask> tasks_;
  std::optional<ScheduledTask> selected_;

  ca_work::ProblemBanner banner_;
  ca_work::ProblemBanner trigger_banner_;
  QPushButton* tick_btn_ = nullptr;
  QPushButton* trigger_pill_ = nullptr;
  QLabel* trigger_detail_ = nullptr;
  QLineEdit* interval_edit_ = nullptr;
  QLineEdit* trigger_ws_edit_ = nullptr;
  QLineEdit* ca_bin_edit_ = nullptr;
  QPushButton* install_btn_ = nullptr;
  QPushButton* remove_btn_ = nullptr;
  std::vector<ca_work::StatTile> stats_;
  QTableWidget* task_table_ = nullptr;
  QLabel* detail_title_ = nullptr;
  QPushButton* status_pill_ = nullptr;
  QLabel* detail_label_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
  QLineEdit* name_edit_ = nullptr;
  QPlainTextEdit* instruction_edit_ = nullptr;
  QComboBox* target_combo_ = nullptr;
  QLineEdit* agent_edit_ = nullptr;
  QLineEdit* workspace_edit_ = nullptr;
  QLineEdit* fire_at_edit_ = nullptr;
  QLineEdit* repeat_edit_ = nullptr;
  QLineEdit* attempts_edit_ = nullptr;
  QLineEdit* deadline_edit_ = nullptr;
  QPushButton* create_btn_ = nullptr;
  QLabel* result_label_ = nullptr;
};

class CaScheduleScreen : public rp::dashboard::Screen {
 public:
  explicit CaScheduleScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaScheduleWidget* schedule_widget() const { return widget_; }

 private:
  CaScheduleWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_schedule
