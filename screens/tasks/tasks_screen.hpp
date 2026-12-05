#pragma once

// Qt 6 Widgets Tasks screen (#222): overseer tasks, status transitions, and inline
// ```ask markdown note answer board (all 6 question types + autosave + submit).

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QNetworkAccessManager>
#include <QPushButton>
#include <QScrollArea>
#include <QString>
#include <QVBoxLayout>
#include <QWidget>

#include <functional>
#include <map>
#include <optional>
#include <string>

#include "tasks_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_TASKS_HAS_SCREEN_IFACE 1
#else
#define RP_TASKS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::tasks {

// Interactive markdown note + inline ```ask question cards widget.
class NoteReaderWidget : public QWidget {
  Q_OBJECT

 public:
  NoteReaderWidget(const Task& task,
                   QString base_url,
                   QString auth_header,
                   QNetworkAccessManager* nam,
                   QWidget* parent = nullptr);

  const std::map<std::string, AnswerValue>& current_values() const { return values_; }
  bool is_submitted_locked() const;

  // Programmatic helpers for tests / keyboard workflows.
  void set_answer_value(const std::string& qid, std::optional<AnswerValue> value);
  void submit_now();

 signals:
  void answers_submitted(const QString& task_id);
  void status_changed(const QString& text);

 private:
  void rebuild();
  void schedule_autosave();
  void save_answers(bool submit);
  void update_footer();

  Task task_;
  QString base_url_;
  QString auth_header_;
  QNetworkAccessManager* nam_ = nullptr;
  std::map<std::string, AnswerValue> values_;
  bool editing_ = false;
  QString status_text_;
  QString error_text_;

  QVBoxLayout* content_layout_ = nullptr;
  QLabel* progress_badge_ = nullptr;
  QLabel* missing_label_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* error_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QPushButton* copy_btn_ = nullptr;
  QPushButton* submit_btn_ = nullptr;
  QPushButton* edit_btn_ = nullptr;
  QTimer* autosave_timer_ = nullptr;
};

class TasksWidget : public QWidget {
  Q_OBJECT

 public:
  explicit TasksWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url, const QString& auth_header = QString());
  void set_navigate_callback(std::function<void(const std::string&)> cb);
  void set_status_callback(std::function<void(const std::string&)> cb);

  // Loads GET /tasks from the control server.
  void reload();
  void mark_all_read_now() { mark_all_read(); }
  // Applies a pre-parsed TaskList directly (useful for offline tests).
  void set_task_list(const TaskList& list);
  void set_open_task_id(const std::string& task_id);

  const TaskList& task_list() const { return list_; }
  NoteReaderWidget* open_note_reader(const std::string& task_id) const;
  void reset_layout_state();
  void reset_filters();
  QString current_status_filter() const;
  bool current_unread_only() const;
  QString current_search_filter() const;
  QString current_sort_order() const;
  QString filtered_count_text() const;
  bool is_reset_filters_visible() const;
  void set_filters_and_sort(const QString& status, bool unread_only, const QString& search,
                            const QString& sort_order);

 signals:
  void tasks_loaded(int total, int pending, int unread);
  void navigate_requested(const QString& uri);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_cards();
  void patch_task(const Task& task,
                  std::optional<TaskStatus> status,
                  const std::string& note,
                  std::optional<bool> read);
  void mark_all_read();
  void handle_go(const Task& task);
  bool is_note_open(const Task& task) const;

  QString base_url_ = "http://127.0.0.1:8877";
  QString auth_header_;
  QNetworkAccessManager nam_;
  TaskList list_;
  std::string open_id_;
  std::map<std::string, bool> open_notes_;
  std::map<std::string, std::string> note_drafts_;
  std::map<std::string, NoteReaderWidget*> note_readers_;
  std::function<void(const std::string&)> navigate_cb_;
  std::function<void(const std::string&)> status_cb_;

  QLabel* summary_badge_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QPushButton* reload_btn_ = nullptr;
  QPushButton* mark_all_read_btn_ = nullptr;
  QComboBox* status_filter_combo_ = nullptr;
  QCheckBox* unread_only_check_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QComboBox* sort_combo_ = nullptr;
  QLabel* filter_count_label_ = nullptr;
  QPushButton* reset_filters_btn_ = nullptr;
  bool restoring_layout_ = false;
  QLabel* error_label_ = nullptr;
  QScrollArea* scroll_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

#if RP_TASKS_HAS_SCREEN_IFACE
class TasksScreen : public rp::dashboard::Screen {
 public:
  explicit TasksScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  void on_layout_reset() override;

 private:
  TasksWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_;
};
#endif

}  // namespace rp::dashboard::tasks
