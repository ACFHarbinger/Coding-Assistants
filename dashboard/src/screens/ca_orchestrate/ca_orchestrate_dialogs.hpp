#pragma once

// The three dialogs of ca-orchestrate. They show what the screen hands them and report the
// user's choice through callbacks; the screen sends the requests. None is application-modal
// and none uses exec(): the dashboard keeps running behind them.
//   TaskDialog      TaskTab: the run's detail, its event log and the ASK_USER input.
//   ApprovalDialog  ApprovalPanel: the ASK_USER question and the ASK_AGENT authorization of
//                   a live run (/ca/run/input), workflow gates (/ca/wakes/{id}/resolve),
//                   gated sends (/ca/roles/gate-approvals/resolve) and the agents' oversight
//                   roles.
//   OsToolDialog    OsToolApprovalModal: pending OS tool proposals with their exact argv.

#include <QComboBox>
#include <QDialog>
#include <QLabel>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QVBoxLayout>

#include <functional>
#include <string>
#include <vector>

#include "screens/ca_orchestrate/ca_orchestrate_approvals.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_core.hpp"

namespace rp::dashboard::ca_orchestrate {

class TaskDialog : public QDialog {
  Q_OBJECT

 public:
  explicit TaskDialog(QWidget* parent);

  void show_run(const RunSession& run);
  void set_busy(bool busy);

  std::function<void(const std::string& task_id, const std::string& text)> on_send_input;
  std::function<void()> on_cancel;

  QLabel* title_label() const { return title_; }
  QPushButton* phase_pill() const { return pill_; }
  QTableWidget* log_table() const { return log_; }
  QPlainTextEdit* result_view() const { return result_; }
  QLabel* question_label() const { return question_; }
  QPlainTextEdit* input_edit() const { return input_; }
  QPushButton* send_button() const { return send_; }
  QPushButton* cancel_button() const { return cancel_; }

 private:
  std::string task_id_;
  bool live_ = false;
  bool busy_ = false;
  QLabel* title_ = nullptr;
  QPushButton* pill_ = nullptr;
  QLabel* meta_ = nullptr;
  QTableWidget* log_ = nullptr;
  QPlainTextEdit* result_ = nullptr;
  QLabel* question_ = nullptr;
  QPlainTextEdit* input_ = nullptr;
  QPushButton* send_ = nullptr;
  QPushButton* cancel_ = nullptr;
};

class ApprovalDialog : public QDialog {
  Q_OBJECT

 public:
  explicit ApprovalDialog(QWidget* parent);

  // The prompt of the screen's run (`task_id`), or none; `others` are other live tasks the
  // input may go to instead. The pick in the task box is kept across calls, except that a
  // new run of this screen (a `task_id` not shown before) selects that run.
  void show_prompt(const Prompt& prompt, const std::string& task_id, const std::vector<std::string>& others);
  void show_gates(const Gates& gates);
  void show_gated_sends(const std::vector<GateApproval>& rows);
  void show_oversight(const std::vector<OversightRow>& rows);
  void set_note(const QString& text, bool error);
  // An answer is out (POST /ca/run/input): approve, deny and submit stay disabled until it
  // lands, so a second click cannot queue a stray answer for the task's next question.
  void set_busy(bool busy);
  // A gate or gated-send decision is out: its buttons stay disabled until it lands.
  void set_resolving(bool resolving);

  std::function<void(const std::string& task_id, const std::string& text)> on_answer;
  std::function<void(const std::string& wake_id, bool approve)> on_resolve;
  std::function<void(const std::string& approval_id, bool approve)> on_resolve_send;
  std::function<void()> on_refresh;

  QLabel* heading() const { return heading_; }
  QLabel* question_label() const { return question_; }
  QComboBox* target_box() const { return target_; }
  QPlainTextEdit* answer_edit() const { return answer_; }
  QPushButton* submit_button() const { return submit_; }
  QPushButton* approve_button() const { return approve_; }
  QPushButton* deny_button() const { return deny_; }
  QTableWidget* gates_table() const { return gates_; }
  QPushButton* gate_approve_button() const { return gate_approve_; }
  QPushButton* gate_reject_button() const { return gate_reject_; }
  QTableWidget* gated_sends_table() const { return sends_; }
  QPushButton* send_approve_button() const { return send_approve_; }
  QPushButton* send_reject_button() const { return send_reject_; }
  QTableWidget* oversight_table() const { return oversight_; }
  QLabel* note_label() const { return note_; }

 protected:
  // Escape denies a pending ASK_AGENT authorization, as React's ApprovalPanel did, and keeps
  // the dialog open; with no authorization pending it closes the dialog as usual.
  void keyPressEvent(QKeyEvent* event) override;

 private:
  // Approve or deny the pending authorization: the one request both buttons and Escape send.
  void answer_authorization(bool approve);
  std::string selected_target() const;
  std::string selected_wake() const;
  std::string selected_send() const;
  void update_prompt_buttons();
  void update_gate_buttons();

  Prompt::Kind kind_ = Prompt::Kind::kNone;
  std::string own_task_;  // the screen's run as last shown ("" when none was live)
  bool busy_ = false;
  bool resolving_ = false;
  QLabel* heading_ = nullptr;
  QLabel* lead_ = nullptr;
  QLabel* question_ = nullptr;
  QComboBox* target_ = nullptr;
  QPlainTextEdit* answer_ = nullptr;
  QPushButton* submit_ = nullptr;
  QPushButton* approve_ = nullptr;
  QPushButton* deny_ = nullptr;
  QTableWidget* gates_ = nullptr;
  QPushButton* gate_approve_ = nullptr;
  QPushButton* gate_reject_ = nullptr;
  QTableWidget* sends_ = nullptr;
  QPushButton* send_approve_ = nullptr;
  QPushButton* send_reject_ = nullptr;
  QTableWidget* oversight_ = nullptr;
  QLabel* note_ = nullptr;
};

class OsToolDialog : public QDialog {
  Q_OBJECT

 public:
  explicit OsToolDialog(QWidget* parent);

  void show_proposals(const std::vector<OsToolProposal>& proposals, const std::string& busy_id);
  void set_error(const QString& text);

  std::function<void(const std::string& audit_id, bool approve)> on_decide;

  QLabel* error_label() const { return error_; }
  // One section per proposal, named "caOsToolProposal-<id>"; its buttons are
  // "caOsToolReject" and "caOsToolApprove".
  QWidget* list() const { return list_; }

 private:
  QLabel* error_ = nullptr;
  QWidget* list_ = nullptr;
  QVBoxLayout* list_layout_ = nullptr;
};

}  // namespace rp::dashboard::ca_orchestrate
