#pragma once

// Qt 6 "Journal" screen (id "ca-journal", lane S1): the audit events awaiting the overseer's
// review (approve or quarantine) and a form that appends to an agent's private journal.
// Replaces the Journal tab of the Tauri Chat & Memory view. Routes: GET /ca/audit,
// POST /ca/audit/{id}/approve, POST /ca/audit/{id}/quarantine (overseer), POST /ca/journal.

#include <QCheckBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTreeWidget>
#include <QWidget>

#include <vector>

#include "ca_journal_core.hpp"
#include "core/screen.h"
#include "net/api_link.hpp"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard::agents {

class CaJournalWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaJournalWidget(QWidget* parent = nullptr);

  // With no shared client (tests), the widget makes no requests until one is set.
  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // GET /ca/audit
  void approve_selected();
  void quarantine_selected();
  void append_entry();  // POST /ca/journal

  // Replies fed straight in (tests and the request callbacks).
  void show_events(const std::vector<journal::AuditEvent>& events);
  void show_appended(const QString& path);
  void show_error(const QString& text);

  // Introspection for the offscreen GUI smoke test.
  QCheckBox* show_all_check() const { return show_all_check_; }
  QTreeWidget* event_tree() const { return event_tree_; }
  QLabel* pending_label() const { return pending_label_; }
  QLabel* review_hint() const { return review_hint_; }
  QPushButton* approve_button() const { return approve_btn_; }
  QPushButton* quarantine_button() const { return quarantine_btn_; }
  QLineEdit* agent_edit() const { return agent_edit_; }
  QPlainTextEdit* entry_edit() const { return entry_edit_; }
  QPushButton* append_button() const { return append_btn_; }
  QLabel* appended_label() const { return appended_label_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 protected:
  void changeEvent(QEvent* event) override;

 private:
  void build_ui();
  void rebuild_tree();
  void update_buttons();
  void review(bool approve);
  const journal::AuditEvent* selected() const;
  bool online();

  rp::dashboard::ApiLink link_;
  bool api_set_ = false;
  bool busy_ = false;
  std::vector<journal::AuditEvent> events_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QCheckBox* show_all_check_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QLabel* pending_label_ = nullptr;
  QTreeWidget* event_tree_ = nullptr;
  QLabel* review_hint_ = nullptr;
  QPushButton* approve_btn_ = nullptr;
  QPushButton* quarantine_btn_ = nullptr;
  QLineEdit* agent_edit_ = nullptr;
  QPlainTextEdit* entry_edit_ = nullptr;
  QPushButton* append_btn_ = nullptr;
  QLabel* appended_label_ = nullptr;
};

class CaJournalScreen : public rp::dashboard::Screen {
 public:
  explicit CaJournalScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: all=1 shows every event, not only pending ones.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaJournalWidget* journal_widget() const { return widget_; }

 private:
  CaJournalWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::agents
