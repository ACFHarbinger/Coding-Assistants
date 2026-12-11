#pragma once

// Qt 6 "Orchestrate" screen (id "ca-orchestrate", lane S3): React Orchestrate -> Setup &
// Config and the Remote panel, with the TaskTab, ApprovalPanel and OsToolApprovalModal
// dialogs. Two tabs:
//   Setup & Config  the agent team and task form (POST /ca/run, cancel, input), harness
//                   interfaces (/ca/harness/*) and llama.cpp jobs (/ca/llamacpp/*).
//   Remote          the TCP 5555 and A2A listeners (/ca/listeners), the OpenAI-compatible
//                   endpoint link (/ca/endpoint) and the Telegram/Discord remotes (/ca/remote).
// Run progress comes from the /ca/events long-poll. Everything goes through a CaTransport.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QTabWidget>
#include <QTableWidget>
#include <QTimer>
#include <QWidget>

#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "core/screen.h"
#include "screens/ca_orchestrate/ca_orchestrate_approvals.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_core.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_remote.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard {
class ApiClient;
}
namespace rp::dashboard::ca_overview_ops {
class ApiTransport;
}

namespace rp::dashboard::ca_orchestrate {

using ca_overview_ops::CaTransport;

class TaskDialog;
class ApprovalDialog;
class OsToolDialog;

class CaOrchestrateWidget : public QWidget {
  Q_OBJECT

 public:
  // With `transport` (tests) every request goes to it, and the held ones (POST /ca/run, the
  // event long-poll, OS tool approve) to `long_transport` when given. Otherwise through the
  // ApiClient given to set_api(), with no timeout on the held ones.
  explicit CaOrchestrateWidget(QWidget* parent = nullptr, CaTransport* transport = nullptr,
                               CaTransport* long_transport = nullptr);
  ~CaOrchestrateWidget() override;

  void set_api(rp::dashboard::ApiClient* api);
  // Milliseconds since the epoch, for task ids (tests pin it).
  void set_clock(std::function<int64_t()> now_ms) { now_ms_ = std::move(now_ms); }
  // Seconds a /ca/events read may be held (control caps it at 25).
  void set_event_wait(int seconds) { event_wait_ = seconds; }

  // The screen is shown: start polling events and OS tool proposals, load what is missing.
  void activate();
  void deactivate();
  void refresh();          // the active tab
  void refresh_setup();    // models, harness sessions, llama.cpp jobs
  void refresh_remote();   // listeners, endpoint key, remotes
  void select_tab(const std::string& id);  // "setup" or "remote"

  // Run form.
  void run_task();
  void cancel_run();
  // Sends `text` to the task (the run's, or another live task's id).
  void send_input(const std::string& task_id, const std::string& text);
  void poll_events_now();
  void poll_os_tools();

  void open_task_dialog();
  void open_approval_dialog();
  void open_os_tool_dialog();

  // Introspection for the offscreen GUI smoke test and the screenshots.
  QTabWidget* tabs() const { return tabs_; }
  QLabel* problem_label() const { return problem_; }
  QLineEdit* work_dir_edit() const { return work_dir_; }
  QTableWidget* roles_table() const { return roles_table_; }
  QPlainTextEdit* mcp_edit() const { return mcp_edit_; }
  QPlainTextEdit* task_edit() const { return task_edit_; }
  QPushButton* run_button() const { return run_btn_; }
  QPushButton* cancel_button() const { return cancel_btn_; }
  QPushButton* approvals_button() const { return approvals_btn_; }
  QPushButton* os_tools_button() const { return os_tools_btn_; }
  QLabel* run_note() const { return run_note_; }
  QComboBox* harness_box() const { return harness_box_; }
  QLineEdit* disk_id_edit() const { return disk_id_; }
  QPushButton* harness_start_button() const { return harness_start_; }
  QPushButton* harness_stop_button() const { return harness_stop_; }
  QTableWidget* sessions_table() const { return sessions_table_; }
  QLabel* harness_note() const { return harness_note_; }
  QLineEdit* llama_model_edit() const { return llama_model_; }
  QLineEdit* llama_port_edit() const { return llama_port_; }
  QPushButton* llama_launch_button() const { return llama_launch_; }
  QTableWidget* llama_table() const { return llama_table_; }
  QLabel* llama_note() const { return llama_note_; }
  QLabel* tcp_status() const { return tcp_status_; }
  QPushButton* tcp_button() const { return tcp_btn_; }
  QLabel* a2a_status() const { return a2a_status_; }
  QPushButton* a2a_button() const { return a2a_btn_; }
  QLabel* listeners_note() const { return listeners_note_; }
  QLineEdit* endpoint_edit() const { return endpoint_edit_; }
  QPushButton* endpoint_connect_button() const { return endpoint_connect_; }
  QPushButton* endpoint_check_button() const { return endpoint_check_; }
  QPushButton* endpoint_disconnect_button() const { return endpoint_disconnect_; }
  QLabel* server_ip_label() const { return server_ip_; }
  QLabel* endpoint_note() const { return endpoint_note_; }
  QLabel* key_status() const { return key_status_; }
  QLineEdit* api_key_edit() const { return api_key_; }
  QLabel* remote_note(const std::string& platform) const;
  QTableWidget* remote_table(const std::string& platform) const;
  QPushButton* remote_toggle(const std::string& platform) const;
  QPushButton* remote_pair(const std::string& platform) const;
  QPushButton* remote_unbind(const std::string& platform) const;
  QLineEdit* discord_channel_edit() const;
  QLabel* remote_runner(const std::string& platform) const;
  QLabel* a2a_status_label() const { return a2a_status_; }
  QLineEdit* a2a_port_edit() const { return a2a_port_; }
  TaskDialog* task_dialog() const { return task_dialog_; }
  ApprovalDialog* approval_dialog() const { return approval_dialog_; }
  OsToolDialog* os_tool_dialog() const { return os_tool_dialog_; }
  const RunSession& run() const { return run_; }
  const LiveTasks& live_tasks() const { return live_tasks_; }
  const EventCursor& cursor() const { return cursor_; }
  const std::vector<OsToolProposal>& proposals() const { return proposals_; }
  const std::vector<GateApproval>& gated_sends() const { return gated_sends_; }

 private:
  struct RemoteBox {
    QLabel* token = nullptr;
    QLabel* runner = nullptr;
    QPushButton* toggle = nullptr;  // start/stop the control-owned bot runner
    QTableWidget* table = nullptr;
    QLineEdit* channel = nullptr;  // Discord only
    QPushButton* pair = nullptr;
    QPushButton* unbind = nullptr;
    QLabel* note = nullptr;
  };

  void build_ui();
  QWidget* build_setup_tab();
  QWidget* build_remote_tab();
  QWidget* build_run_card(QWidget* parent);
  QWidget* build_harness_card(QWidget* parent);
  QWidget* build_llama_card(QWidget* parent);
  QWidget* build_listeners_card(QWidget* parent);
  QWidget* build_endpoint_card(QWidget* parent);
  QWidget* build_remote_card(QWidget* parent, const std::string& platform, const QString& title);

  void send(const std::string& verb, const std::string& path, const std::string& body,
            ca_overview_ops::CaReplyFn done);
  void send_long(const std::string& verb, const std::string& path, const std::string& body,
                 ca_overview_ops::CaReplyFn done);
  void show_problem(const std::string& text);
  void set_note(QLabel* label, const std::string& text, ca_overview_ops::Tone tone);

  // Roles table <-> RoleDraft.
  void fill_roles(const std::vector<RoleDraft>& roles);
  std::vector<RoleDraft> read_roles() const;
  void add_role_row(const RoleDraft& role);
  void fill_model_box(QComboBox* box, const std::string& provider, const std::string& model);
  void save_form();
  void sync_roles(const std::vector<RoleDraft>& roles);
  void load_models();

  void schedule_poll(int ms);
  void on_events(const PollResult& result);
  void update_run_view();

  void load_sessions();
  void start_harness();
  void stop_harness();
  void load_llama_jobs();
  void launch_llama();
  void stop_llama();

  void load_listeners();
  void show_listeners_unknown();
  void toggle_tcp();
  void toggle_a2a();
  void probe_endpoint_link();
  void set_endpoint_link_available(bool available);
  void endpoint_link(bool connect);
  void check_endpoint();
  void load_key_status();
  void save_key(bool clear);
  void load_remote(const std::string& platform);
  void toggle_remote(const std::string& platform);
  void pair_remote(const std::string& platform);
  void unbind_remote(const std::string& platform);

  void load_gates();
  void resolve_wake(const std::string& wake_id, bool approve);
  void resolve_gated_send(const std::string& approval_id, bool approve);
  void set_resolving(bool resolving);
  void sync_task_busy();
  void decide_os_tool(const std::string& audit_id, bool approve);

  std::unique_ptr<ca_overview_ops::ApiTransport> own_transport_;
  std::unique_ptr<ca_overview_ops::ApiTransport> own_long_transport_;
  CaTransport* transport_ = nullptr;
  CaTransport* long_transport_ = nullptr;
  std::function<int64_t()> now_ms_;
  int event_wait_ = 20;
  int task_serial_ = 0;

  bool active_ = false;
  bool polling_ = false;       // a /ca/events read is out
  int event_generation_ = 0;   // bumps on deactivate, so a late reply does not re-arm
  QTimer* poll_timer_ = nullptr;
  QTimer* os_tool_timer_ = nullptr;
  bool os_tool_loading_ = false;
  bool os_tool_auto_opened_ = false;  // only a dialog that opened by itself closes by itself
  std::string os_tool_busy_;  // the proposal an approve/reject is out for
  bool input_busy_ = false;    // a POST /ca/run/input is out; one answer at a time
  bool cancel_busy_ = false;   // a POST /ca/run/cancel is out
  bool resolving_ = false;     // a gate or gated-send decision is out
  int gates_generation_ = 0;   // bumps with each load_gates batch; only the newest is shown
  // The first batch that may clear resolving_: one requested after the decision landed
  // (0: none is waiting). An older batch still in flight lists the decided row again.
  int resolve_clears_at_ = 0;

  EventCursor cursor_;
  RunSession run_;
  LiveTasks live_tasks_;
  int shown_revision_ = -1;
  Prompt::Kind shown_prompt_ = Prompt::Kind::kNone;
  std::map<std::string, std::vector<std::string>> models_;
  bool models_loaded_ = false;
  std::string synced_roles_;  // roles_to_json of the roles last sent to the hub
  std::vector<HarnessSession> sessions_;
  std::vector<LlamaJob> jobs_;
  ListenersView listeners_;
  bool listeners_known_ = false;
  bool endpoint_link_available_ = false;
  std::vector<OsToolProposal> proposals_;
  std::set<std::string> seen_proposals_;
  Gates gates_;
  std::vector<GateApproval> gated_sends_;
  std::vector<OversightRow> oversight_;
  std::map<std::string, RemoteStatus> remotes_;

  QLabel* problem_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  QPushButton* approvals_btn_ = nullptr;
  QPushButton* os_tools_btn_ = nullptr;
  QPushButton* task_btn_ = nullptr;

  QLineEdit* work_dir_ = nullptr;
  QTableWidget* roles_table_ = nullptr;
  QPlainTextEdit* mcp_edit_ = nullptr;
  QPlainTextEdit* task_edit_ = nullptr;
  QPushButton* run_btn_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
  QPushButton* run_pill_ = nullptr;
  QLabel* run_note_ = nullptr;

  QComboBox* harness_box_ = nullptr;
  QLineEdit* disk_id_ = nullptr;
  QPushButton* harness_start_ = nullptr;
  QPushButton* harness_stop_ = nullptr;
  QTableWidget* sessions_table_ = nullptr;
  QLabel* harness_note_ = nullptr;

  QLineEdit* llama_model_ = nullptr;
  QLineEdit* llama_port_ = nullptr;
  QPushButton* llama_launch_ = nullptr;
  QPushButton* llama_stop_ = nullptr;
  QTableWidget* llama_table_ = nullptr;
  QPlainTextEdit* llama_log_ = nullptr;
  QLabel* llama_note_ = nullptr;

  QPushButton* tcp_pill_ = nullptr;
  QLabel* tcp_status_ = nullptr;
  QPushButton* tcp_btn_ = nullptr;
  QLabel* server_ip_ = nullptr;
  QPushButton* a2a_pill_ = nullptr;
  QLabel* a2a_status_ = nullptr;
  QLineEdit* a2a_bind_ = nullptr;
  QLineEdit* a2a_port_ = nullptr;
  QPushButton* a2a_btn_ = nullptr;
  QLabel* listeners_note_ = nullptr;

  QLineEdit* endpoint_edit_ = nullptr;
  QPushButton* endpoint_connect_ = nullptr;
  QPushButton* endpoint_disconnect_ = nullptr;
  QPushButton* endpoint_check_ = nullptr;
  QPushButton* endpoint_pill_ = nullptr;
  QLabel* endpoint_note_ = nullptr;
  QLineEdit* api_key_ = nullptr;
  QPushButton* key_save_ = nullptr;
  QPushButton* key_clear_ = nullptr;
  QLabel* key_status_ = nullptr;

  std::map<std::string, RemoteBox> remote_boxes_;

  TaskDialog* task_dialog_ = nullptr;
  ApprovalDialog* approval_dialog_ = nullptr;
  OsToolDialog* os_tool_dialog_ = nullptr;
};

class CaOrchestrateScreen : public rp::dashboard::Screen {
 public:
  explicit CaOrchestrateScreen(QWidget* parent, CaTransport* transport = nullptr,
                               CaTransport* long_transport = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: tab=setup|remote; dialog=task|approvals|os-tools opens that dialog.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_deactivated() override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaOrchestrateWidget* orchestrate_widget() const { return widget_; }

 private:
  CaOrchestrateWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_orchestrate
