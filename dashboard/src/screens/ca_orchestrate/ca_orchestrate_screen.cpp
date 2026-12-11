// Orchestrate: the agent team and task form, harness interfaces, llama.cpp jobs, the Remote
// tab and the approval dialogs (React Orchestrate -> Setup & Config, RemotePanel, TaskTab,
// ApprovalPanel, OsToolApprovalModal).

#include "screens/ca_orchestrate/ca_orchestrate_screen.hpp"

#include <QDateTime>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QScrollArea>
#include <QVBoxLayout>

#include <algorithm>
#include <utility>

#include "screens/ca_orchestrate/ca_orchestrate_dialogs.hpp"
#include "screens/ca_overview/ca_api_transport.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_tasks/ca_widgets.hpp"
#include "screens/ca_terminals/terminal_grid_model.hpp"
#include "ui/frame/layout_store.hpp"

namespace rp::dashboard::ca_orchestrate {

namespace ov = ca_overview_ops;
using ov::qs;

namespace {

constexpr const char* kRolesKey = "ca_orchestrate/roles";
constexpr const char* kWorkDirKey = "ca_orchestrate/work_dir";
constexpr const char* kMcpKey = "ca_orchestrate/mcp_config";
constexpr int kOsToolPollMs = 4000;  // OsToolApprovalModal DEFAULT_POLL_MS
constexpr int kEventRetryMs = 5000;
constexpr int kEventIdleMs = 1000;

QString pill_tone(Tone tone) {
  switch (tone) {
    case Tone::kOk:
      return QStringLiteral("ok");
    case Tone::kWarn:
      return QStringLiteral("warn");
    case Tone::kError:
      return QStringLiteral("error");
    default:
      return QStringLiteral("muted");
  }
}

QPushButton* button(QWidget* parent, const QString& text, const char* name) {
  auto* b = new QPushButton(text, parent);
  b->setObjectName(name);
  return b;
}

QLabel* note_label(QWidget* parent, const char* name) {
  auto* label = new QLabel(parent);
  label->setObjectName(name);
  label->setWordWrap(true);
  label->setTextInteractionFlags(Qt::TextSelectableByMouse);
  label->hide();
  return label;
}

// The same failure text everywhere, with control's own message for a plain 4xx/5xx.
std::string failure(const CaReply& reply, const std::string& what) {
  if (reply.status <= 0 || reply.status == 403 || ov::is_not_available(reply)) {
    return ov::describe_failure(reply, what);
  }
  const std::string server = ov::error_text(reply.body);
  return server.empty() ? ov::describe_failure(reply, what) : what + ": " + server;
}

Tone failure_tone(const CaReply& reply) { return ov::is_not_available(reply) ? Tone::kMuted : Tone::kError; }

QTableWidget* edit_table(QWidget* parent, const QStringList& headers, const char* name) {
  auto* table = new QTableWidget(0, headers.size(), parent);
  table->setObjectName(name);
  table->setHorizontalHeaderLabels(headers);
  table->horizontalHeader()->setStretchLastSection(true);
  table->verticalHeader()->setVisible(false);
  table->setSelectionBehavior(QAbstractItemView::SelectRows);
  table->setSelectionMode(QAbstractItemView::SingleSelection);
  return table;
}

std::string role_json(const RoleDraft& role) { return roles_to_json({role}); }

RoleDraft role_from_item(const QTableWidgetItem* item) {
  if (!item) return {};
  const auto roles = roles_from_json(item->data(Qt::UserRole).toString().toStdString());
  return roles.empty() ? RoleDraft{} : roles.front();
}

}  // namespace

// ---------------------------------------------------------------------------- lifetime

CaOrchestrateWidget::CaOrchestrateWidget(QWidget* parent, CaTransport* transport, CaTransport* long_transport)
    : QWidget(parent) {
  if (transport) {
    transport_ = transport;
    long_transport_ = long_transport ? long_transport : transport;
  } else {
    own_transport_ = std::make_unique<ov::ApiTransport>(this);
    own_long_transport_ = std::make_unique<ov::ApiTransport>(this);
    // POST /ca/run is held until the task ends; an approved OS tool call is answered only after
    // its command ran (up to os_tool's 30 s timeout).
    own_long_transport_->set_timeout_ms(0);
    transport_ = own_transport_.get();
    long_transport_ = own_long_transport_.get();
  }
  now_ms_ = [] { return static_cast<int64_t>(QDateTime::currentMSecsSinceEpoch()); };
  poll_timer_ = new QTimer(this);
  poll_timer_->setSingleShot(true);
  connect(poll_timer_, &QTimer::timeout, this, [this] { poll_events_now(); });
  os_tool_timer_ = new QTimer(this);
  os_tool_timer_->setInterval(kOsToolPollMs);
  connect(os_tool_timer_, &QTimer::timeout, this, [this] { poll_os_tools(); });
  build_ui();
}

CaOrchestrateWidget::~CaOrchestrateWidget() = default;

void CaOrchestrateWidget::set_api(rp::dashboard::ApiClient* api) {
  if (own_transport_) own_transport_->use(api);
  if (own_long_transport_) own_long_transport_->use(api);
}

void CaOrchestrateWidget::send(const std::string& verb, const std::string& path, const std::string& body,
                               ov::CaReplyFn done) {
  transport_->send(verb, path, body, std::move(done));
}

void CaOrchestrateWidget::send_long(const std::string& verb, const std::string& path, const std::string& body,
                                    ov::CaReplyFn done) {
  long_transport_->send(verb, path, body, std::move(done));
}

void CaOrchestrateWidget::activate() {
  active_ = true;
  if (!models_loaded_) load_models();
  refresh();
  schedule_poll(0);
  os_tool_timer_->start();
  poll_os_tools();
}

void CaOrchestrateWidget::deactivate() {
  active_ = false;
  os_tool_timer_->stop();
  if (!run_.live()) {
    poll_timer_->stop();
    ++event_generation_;  // a read still out does not re-arm
    polling_ = false;
  }
}

void CaOrchestrateWidget::refresh() {
  shown_revision_ = -1;  // repaint the run note in the current theme
  update_run_view();
  if (tabs_->currentIndex() == 1) {
    refresh_remote();
  } else {
    refresh_setup();
  }
}

void CaOrchestrateWidget::refresh_setup() {
  load_sessions();
  load_llama_jobs();
}

void CaOrchestrateWidget::refresh_remote() {
  load_listeners();
  probe_endpoint_link();
  load_key_status();
  load_remote(kTelegram);
  load_remote(kDiscord);
}

void CaOrchestrateWidget::select_tab(const std::string& id) {
  tabs_->setCurrentIndex(id == "remote" ? 1 : 0);
}

void CaOrchestrateWidget::show_problem(const std::string& text) {
  problem_->setText(qs(text));
  ov::set_label_tone(problem_, Tone::kError);
  problem_->setVisible(!text.empty());
}

void CaOrchestrateWidget::set_note(QLabel* label, const std::string& text, Tone tone) {
  label->setText(qs(text));
  ov::set_label_tone(label, tone);
  label->setVisible(!text.empty());
}

// ---------------------------------------------------------------------------- layout

void CaOrchestrateWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);

  auto* header = new QHBoxLayout();
  auto* title_col = new QVBoxLayout();
  title_col->addWidget(ov::card_title(this, QStringLiteral("Orchestrate")));
  title_col->addWidget(ov::muted_label(
      this, QStringLiteral("Configure the agent team, run tasks, start harnesses and manage remote access.")));
  header->addLayout(title_col, 1);
  task_btn_ = button(this, QStringLiteral("Task"), "caOrchestrateTaskButton");
  approvals_btn_ = button(this, QStringLiteral("Approvals"), "caOrchestrateApprovalsButton");
  os_tools_btn_ = button(this, QStringLiteral("Tool approvals"), "caOrchestrateOsToolsButton");
  auto* refresh_btn = button(this, QStringLiteral("Refresh"), "caOrchestrateRefresh");
  header->addWidget(task_btn_);
  header->addWidget(approvals_btn_);
  header->addWidget(os_tools_btn_);
  header->addWidget(refresh_btn);
  layout->addLayout(header);

  problem_ = note_label(this, "caOrchestrateProblem");
  layout->addWidget(problem_);

  tabs_ = new QTabWidget(this);
  tabs_->setObjectName(QStringLiteral("caOrchestrateTabs"));
  tabs_->addTab(build_setup_tab(), QStringLiteral("Setup && Config"));
  tabs_->addTab(build_remote_tab(), QStringLiteral("Remote"));
  layout->addWidget(tabs_, 1);

  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  connect(task_btn_, &QPushButton::clicked, this, [this] { open_task_dialog(); });
  connect(approvals_btn_, &QPushButton::clicked, this, [this] { open_approval_dialog(); });
  connect(os_tools_btn_, &QPushButton::clicked, this, [this] { open_os_tool_dialog(); });
  connect(tabs_, &QTabWidget::currentChanged, this, [this](int) {
    if (active_) refresh();
  });

  task_dialog_ = new TaskDialog(this);
  task_dialog_->on_send_input = [this](const std::string& id, const std::string& text) { send_input(id, text); };
  task_dialog_->on_cancel = [this] { cancel_run(); };
  approval_dialog_ = new ApprovalDialog(this);
  approval_dialog_->on_answer = [this](const std::string& id, const std::string& text) { send_input(id, text); };
  approval_dialog_->on_resolve = [this](const std::string& id, bool approve) { resolve_wake(id, approve); };
  approval_dialog_->on_resolve_send = [this](const std::string& id, bool approve) {
    resolve_gated_send(id, approve);
  };
  approval_dialog_->on_refresh = [this] { load_gates(); };
  os_tool_dialog_ = new OsToolDialog(this);
  os_tool_dialog_->on_decide = [this](const std::string& id, bool approve) { decide_os_tool(id, approve); };
  update_run_view();
}

namespace {

QScrollArea* scroll_page(QWidget* parent, QWidget** content, QVBoxLayout** layout) {
  auto* scroll = new QScrollArea(parent);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  *content = new QWidget(scroll);
  *layout = new QVBoxLayout(*content);
  scroll->setWidget(*content);
  return scroll;
}

}  // namespace

QWidget* CaOrchestrateWidget::build_setup_tab() {
  QWidget* page = nullptr;
  QVBoxLayout* layout = nullptr;
  auto* scroll = scroll_page(this, &page, &layout);
  layout->addWidget(build_run_card(page));
  layout->addWidget(build_harness_card(page));
  layout->addWidget(build_llama_card(page));
  layout->addStretch(1);
  return scroll;
}

QWidget* CaOrchestrateWidget::build_remote_tab() {
  QWidget* page = nullptr;
  QVBoxLayout* layout = nullptr;
  auto* scroll = scroll_page(this, &page, &layout);
  layout->addWidget(build_listeners_card(page));
  layout->addWidget(build_endpoint_card(page));
  auto* remotes = new QHBoxLayout();
  remotes->addWidget(build_remote_card(page, kTelegram, QStringLiteral("Telegram remote")), 1);
  remotes->addWidget(build_remote_card(page, kDiscord, QStringLiteral("Discord remote")), 1);
  layout->addLayout(remotes);
  layout->addStretch(1);
  return scroll;
}

QWidget* CaOrchestrateWidget::build_run_card(QWidget* parent) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, QStringLiteral("Agent team configuration"), &col);

  auto* ws_row = new QHBoxLayout();
  ws_row->addWidget(ov::muted_label(card, QStringLiteral("Workspace root")));
  work_dir_ = new QLineEdit(card);
  work_dir_->setObjectName(QStringLiteral("caOrchestrateWorkDir"));
  work_dir_->setPlaceholderText(QStringLiteral("/absolute/path/to/workspace"));
  ws_row->addWidget(work_dir_, 1);
  auto* mcp_default = button(card, QStringLiteral("Default MCP config"), "caOrchestrateMcpDefault");
  ws_row->addWidget(mcp_default);
  col->addLayout(ws_row);

  col->addWidget(ov::muted_label(card, QStringLiteral("Roles run in order. Each needs a provider and a model; "
                                                      "an endpoint links an OpenAI-compatible service.")));
  roles_table_ = edit_table(card,
                            {QStringLiteral("Role"), QStringLiteral("Provider"), QStringLiteral("Model"),
                             QStringLiteral("Endpoint"), QStringLiteral("Link"), QStringLiteral("Prompt file")},
                            "caOrchestrateRoles");
  roles_table_->setMinimumHeight(150);
  col->addWidget(roles_table_);
  auto* role_buttons = new QHBoxLayout();
  auto* add_role = button(card, QStringLiteral("Add role"), "caOrchestrateAddRole");
  auto* remove_role = button(card, QStringLiteral("Remove role"), "caOrchestrateRemoveRole");
  role_buttons->addWidget(add_role);
  role_buttons->addWidget(remove_role);
  role_buttons->addStretch(1);
  col->addLayout(role_buttons);

  auto* grid = new QGridLayout();
  grid->addWidget(ov::muted_label(card, QStringLiteral("MCP config")), 0, 0);
  grid->addWidget(ov::muted_label(card, QStringLiteral("Task")), 0, 1);
  mcp_edit_ = new QPlainTextEdit(card);
  mcp_edit_->setObjectName(QStringLiteral("caOrchestrateMcp"));
  mcp_edit_->setMinimumHeight(110);
  mcp_edit_->setMaximumHeight(160);
  task_edit_ = new QPlainTextEdit(card);
  task_edit_->setObjectName(QStringLiteral("caOrchestrateTask"));
  task_edit_->setPlaceholderText(QStringLiteral("What should the team do?"));
  task_edit_->setMinimumHeight(110);
  task_edit_->setMaximumHeight(160);
  grid->addWidget(mcp_edit_, 1, 0);
  grid->addWidget(task_edit_, 1, 1);
  grid->setColumnStretch(0, 1);
  grid->setColumnStretch(1, 1);
  col->addLayout(grid);

  auto* run_row = new QHBoxLayout();
  run_pill_ = ca_work::make_pill(card);
  run_row->addWidget(run_pill_);
  run_note_ = new QLabel(card);
  run_note_->setObjectName(QStringLiteral("caOrchestrateRunNote"));
  run_note_->setWordWrap(true);
  run_note_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  run_row->addWidget(run_note_, 1);
  cancel_btn_ = button(card, QStringLiteral("Cancel"), "caOrchestrateCancel");
  run_btn_ = button(card, QStringLiteral("Run task"), "caOrchestrateRun");
  run_row->addWidget(cancel_btn_);
  run_row->addWidget(run_btn_);
  col->addLayout(run_row);

  // LayoutStore's file, not a bare QSettings: tests and demos point it at a temp INI.
  const auto settings = rp::dashboard::common::LayoutStore::make_settings();
  work_dir_->setText(settings->value(kWorkDirKey).toString());
  fill_roles(roles_from_json(settings->value(kRolesKey).toString().toStdString()));
  const QString mcp = settings->value(kMcpKey).toString();
  mcp_edit_->setPlainText(mcp.isEmpty() ? qs(default_mcp_config(work_dir_->text().toStdString())) : mcp);

  connect(mcp_default, &QPushButton::clicked, this, [this] {
    mcp_edit_->setPlainText(qs(default_mcp_config(work_dir_->text().trimmed().toStdString())));
  });
  connect(add_role, &QPushButton::clicked, this, [this] {
    RoleDraft role;
    role.name = "New Role " + std::to_string(roles_table_->rowCount() + 1);
    role.provider = "openai";
    role.model = "gpt-4o-mini";
    add_role_row(role);
  });
  connect(remove_role, &QPushButton::clicked, this, [this] {
    const auto rows = roles_table_->selectionModel()->selectedRows();
    if (!rows.isEmpty()) roles_table_->removeRow(rows.front().row());
  });
  connect(work_dir_, &QLineEdit::editingFinished, this, [this] {
    save_form();
    load_sessions();
  });
  connect(run_btn_, &QPushButton::clicked, this, [this] { run_task(); });
  connect(cancel_btn_, &QPushButton::clicked, this, [this] { cancel_run(); });
  return card;
}

QWidget* CaOrchestrateWidget::build_harness_card(QWidget* parent) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, QStringLiteral("Harness interfaces"), &col);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("Managed sessions control starts in the workspace root above. Claude, Cursor, Gemini, "
                           "Qwen and Kimi start a new session; the others need their real session id.")));
  auto* row = new QHBoxLayout();
  harness_box_ = new QComboBox(card);
  harness_box_->setObjectName(QStringLiteral("caOrchestrateHarness"));
  for (const std::string& h : managed_harnesses()) harness_box_->addItem(qs(h));
  harness_box_->setCurrentText(QStringLiteral("claude"));
  row->addWidget(harness_box_);
  disk_id_ = new QLineEdit(card);
  disk_id_->setObjectName(QStringLiteral("caOrchestrateDiskId"));
  disk_id_->setPlaceholderText(QStringLiteral("Disk session id (blank: new session)"));
  row->addWidget(disk_id_, 1);
  harness_start_ = button(card, QStringLiteral("Start managed"), "caOrchestrateHarnessStart");
  harness_stop_ = button(card, QStringLiteral("Stop managed"), "caOrchestrateHarnessStop");
  row->addWidget(harness_start_);
  row->addWidget(harness_stop_);
  col->addLayout(row);
  harness_note_ = note_label(card, "caOrchestrateHarnessNote");
  col->addWidget(harness_note_);
  sessions_table_ = ov::make_table(card,
                                   {QStringLiteral("Harness"), QStringLiteral("Mode"), QStringLiteral("State"),
                                    QStringLiteral("PID"), QStringLiteral("Registered"),
                                    QStringLiteral("Disk session")},
                                   "caOrchestrateSessions");
  sessions_table_->setMinimumHeight(120);
  col->addWidget(sessions_table_);
  connect(harness_start_, &QPushButton::clicked, this, [this] { start_harness(); });
  connect(harness_stop_, &QPushButton::clicked, this, [this] { stop_harness(); });
  return card;
}

QWidget* CaOrchestrateWidget::build_llama_card(QWidget* parent) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, QStringLiteral("llama.cpp server"), &col);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("Runs llama-server as a job of CA control on 127.0.0.1; it keeps running after "
                           "the dashboard closes.")));
  auto* row = new QHBoxLayout();
  row->addWidget(ov::muted_label(card, QStringLiteral("Model file")));
  llama_model_ = new QLineEdit(card);
  llama_model_->setObjectName(QStringLiteral("caOrchestrateLlamaModel"));
  llama_model_->setPlaceholderText(QStringLiteral("Absolute path to the model file"));
  row->addWidget(llama_model_, 1);
  row->addWidget(ov::muted_label(card, QStringLiteral("Port")));
  llama_port_ = new QLineEdit(QStringLiteral("8080"), card);
  llama_port_->setObjectName(QStringLiteral("caOrchestrateLlamaPort"));
  llama_port_->setMaximumWidth(90);
  row->addWidget(llama_port_);
  llama_launch_ = button(card, QStringLiteral("Launch"), "caOrchestrateLlamaLaunch");
  llama_stop_ = button(card, QStringLiteral("Stop selected"), "caOrchestrateLlamaStop");
  row->addWidget(llama_launch_);
  row->addWidget(llama_stop_);
  col->addLayout(row);
  llama_note_ = note_label(card, "caOrchestrateLlamaNote");
  col->addWidget(llama_note_);
  llama_table_ = ov::make_table(card,
                                {QStringLiteral("Session"), QStringLiteral("Base URL"), QStringLiteral("PID"),
                                 QStringLiteral("State"), QStringLiteral("Exit")},
                                "caOrchestrateLlamaJobs");
  llama_table_->setMinimumHeight(90);
  col->addWidget(llama_table_);
  llama_log_ = new QPlainTextEdit(card);
  llama_log_->setObjectName(QStringLiteral("caOrchestrateLlamaLog"));
  llama_log_->setReadOnly(true);
  llama_log_->setMaximumHeight(90);
  llama_log_->setPlaceholderText(QStringLiteral("Select a job to see the end of its log."));
  col->addWidget(llama_log_);
  connect(llama_launch_, &QPushButton::clicked, this, [this] { launch_llama(); });
  connect(llama_stop_, &QPushButton::clicked, this, [this] { stop_llama(); });
  connect(llama_table_, &QTableWidget::itemSelectionChanged, this, [this] {
    const auto rows = llama_table_->selectionModel()->selectedRows();
    const int row = rows.isEmpty() ? -1 : rows.front().row();
    llama_log_->setPlainText(row >= 0 && row < static_cast<int>(jobs_.size())
                                 ? qs(log_tail(jobs_[static_cast<size_t>(row)].log, 12))
                                 : QString());
  });
  return card;
}

QWidget* CaOrchestrateWidget::build_listeners_card(QWidget* parent) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, QStringLiteral("Remote control bridge"), &col);
  auto* tcp_row = new QHBoxLayout();
  tcp_row->addWidget(ov::muted_label(card, QStringLiteral("TCP server (port 5555)")));
  tcp_pill_ = ca_work::make_pill(card);
  tcp_row->addWidget(tcp_pill_);
  tcp_status_ = new QLabel(QString::fromLatin1(kListenerUnknown), card);
  tcp_status_->setObjectName(QStringLiteral("caOrchestrateTcpStatus"));
  tcp_row->addWidget(tcp_status_, 1);
  server_ip_ = new QLabel(card);
  server_ip_->setObjectName(QStringLiteral("caOrchestrateServerIp"));
  server_ip_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  tcp_row->addWidget(server_ip_);
  tcp_btn_ = button(card, QStringLiteral("Start server"), "caOrchestrateTcpToggle");
  tcp_row->addWidget(tcp_btn_);
  col->addLayout(tcp_row);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("Control from the Android app over Wi-Fi. Pairing needs the LAN TCP auth token from "
                           "Settings (tool.tcp.auth_token or CA_TCP_AUTH_TOKEN). Unauthenticated clients are "
                           "rejected.")));

  auto* a2a_row = new QHBoxLayout();
  a2a_row->addWidget(ov::muted_label(card, QStringLiteral("A2A listener")));
  a2a_pill_ = ca_work::make_pill(card);
  a2a_row->addWidget(a2a_pill_);
  a2a_status_ = new QLabel(QString::fromLatin1(kListenerUnknown), card);
  a2a_status_->setObjectName(QStringLiteral("caOrchestrateA2aStatus"));
  a2a_row->addWidget(a2a_status_, 1);
  a2a_bind_ = new QLineEdit(card);
  a2a_bind_->setObjectName(QStringLiteral("caOrchestrateA2aBind"));
  a2a_bind_->setPlaceholderText(QStringLiteral("Bind address"));
  a2a_bind_->setMaximumWidth(180);
  a2a_row->addWidget(a2a_bind_);
  a2a_port_ = new QLineEdit(card);
  a2a_port_->setObjectName(QStringLiteral("caOrchestrateA2aPort"));
  a2a_port_->setPlaceholderText(QStringLiteral("Port"));
  a2a_port_->setMaximumWidth(80);
  a2a_row->addWidget(a2a_port_);
  a2a_btn_ = button(card, QStringLiteral("Start A2A"), "caOrchestrateA2aToggle");
  a2a_row->addWidget(a2a_btn_);
  col->addLayout(a2a_row);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("A2A starts only when orchestration.a2a_enabled is on in Settings.")));
  listeners_note_ = note_label(card, "caOrchestrateListenersNote");
  col->addWidget(listeners_note_);
  connect(tcp_btn_, &QPushButton::clicked, this, [this] { toggle_tcp(); });
  connect(a2a_btn_, &QPushButton::clicked, this, [this] { toggle_a2a(); });
  ca_work::set_pill(tcp_pill_, QStringLiteral("Unknown"), QStringLiteral("muted"));
  ca_work::set_pill(a2a_pill_, QStringLiteral("Unknown"), QStringLiteral("muted"));
  return card;
}

QWidget* CaOrchestrateWidget::build_endpoint_card(QWidget* parent) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, QStringLiteral("OpenAI-compatible endpoint"), &col);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("Connect means roles send chat completions to this address; Check asks the "
                           "address followed by /models. Neither starts or stops a server.")));
  auto* row = new QHBoxLayout();
  endpoint_edit_ = new QLineEdit(card);
  endpoint_edit_->setObjectName(QStringLiteral("caOrchestrateEndpoint"));
  endpoint_edit_->setPlaceholderText(QStringLiteral("http://127.0.0.1:8080/v1"));
  row->addWidget(endpoint_edit_, 1);
  endpoint_pill_ = ca_work::make_pill(card);
  row->addWidget(endpoint_pill_);
  endpoint_connect_ = button(card, QStringLiteral("Connect"), "caOrchestrateEndpointConnect");
  endpoint_disconnect_ = button(card, QStringLiteral("Disconnect"), "caOrchestrateEndpointDisconnect");
  endpoint_check_ = button(card, QStringLiteral("Check"), "caOrchestrateEndpointCheck");
  row->addWidget(endpoint_connect_);
  row->addWidget(endpoint_disconnect_);
  row->addWidget(endpoint_check_);
  col->addLayout(row);
  auto* key_row = new QHBoxLayout();
  key_row->addWidget(ov::muted_label(card, QStringLiteral("API key")));
  api_key_ = new QLineEdit(card);
  api_key_->setObjectName(QStringLiteral("caOrchestrateApiKey"));
  api_key_->setEchoMode(QLineEdit::Password);
  api_key_->setPlaceholderText(QStringLiteral("Stored in the keyring; never shown again"));
  key_row->addWidget(api_key_, 1);
  key_save_ = button(card, QStringLiteral("Save key"), "caOrchestrateKeySave");
  key_clear_ = button(card, QStringLiteral("Clear key"), "caOrchestrateKeyClear");
  key_row->addWidget(key_save_);
  key_row->addWidget(key_clear_);
  key_status_ = new QLabel(card);
  key_status_->setObjectName(QStringLiteral("caOrchestrateKeyStatus"));
  key_row->addWidget(key_status_);
  col->addLayout(key_row);
  endpoint_note_ = note_label(card, "caOrchestrateEndpointNote");
  col->addWidget(endpoint_note_);
  ca_work::set_pill(endpoint_pill_, QStringLiteral("Not linked"), QStringLiteral("muted"));
  set_endpoint_link_available(false);
  connect(endpoint_connect_, &QPushButton::clicked, this, [this] { endpoint_link(true); });
  connect(endpoint_disconnect_, &QPushButton::clicked, this, [this] { endpoint_link(false); });
  connect(endpoint_check_, &QPushButton::clicked, this, [this] { check_endpoint(); });
  connect(endpoint_edit_, &QLineEdit::editingFinished, this, [this] { load_key_status(); });
  connect(key_save_, &QPushButton::clicked, this, [this] { save_key(false); });
  connect(key_clear_, &QPushButton::clicked, this, [this] { save_key(true); });
  return card;
}

QWidget* CaOrchestrateWidget::build_remote_card(QWidget* parent, const std::string& platform,
                                                const QString& title) {
  QVBoxLayout* col = nullptr;
  auto* card = ov::make_card(parent, title, &col);
  RemoteBox box;
  auto* head = new QHBoxLayout();
  box.token = new QLabel(card);
  box.token->setObjectName(QStringLiteral("caOrchestrateRemoteToken"));
  head->addWidget(box.token);
  box.runner = new QLabel(card);
  box.runner->setObjectName(QStringLiteral("caOrchestrateRemoteRunner"));
  box.runner->setWordWrap(true);
  head->addWidget(box.runner, 1);
  box.toggle = button(card, QStringLiteral("Start bot"), "caOrchestrateRemoteToggle");
  box.toggle->setEnabled(false);
  head->addWidget(box.toggle);
  col->addLayout(head);
  box.table = ov::make_table(card,
                             {QStringLiteral("User"),
                              platform == kDiscord ? QStringLiteral("Channel") : QStringLiteral("Chat"),
                              QStringLiteral("Username"), QStringLiteral("Bound")},
                             platform == kDiscord ? "caOrchestrateDiscordBound" : "caOrchestrateTelegramBound");
  box.table->setMinimumHeight(90);
  col->addWidget(box.table);
  auto* row = new QHBoxLayout();
  if (platform == kDiscord) {
    box.channel = new QLineEdit(card);
    box.channel->setObjectName(QStringLiteral("caOrchestrateDiscordChannel"));
    box.channel->setPlaceholderText(QStringLiteral("Channel id"));
    row->addWidget(box.channel, 1);
  } else {
    row->addStretch(1);
  }
  box.pair = button(card, QStringLiteral("Pair"), "caOrchestrateRemotePair");
  box.unbind = button(card, QStringLiteral("Unbind selected"), "caOrchestrateRemoteUnbind");
  box.pair->setEnabled(false);
  box.unbind->setEnabled(false);
  row->addWidget(box.pair);
  row->addWidget(box.unbind);
  col->addLayout(row);
  box.note = note_label(card, "caOrchestrateRemoteNote");
  col->addWidget(box.note);
  col->addWidget(ov::muted_label(
      card, QStringLiteral("The bot runs inside CA control (`ca %1 run`); tokens are in Settings -> Credentials.")
                .arg(qs(platform))));
  connect(box.toggle, &QPushButton::clicked, this, [this, platform] { toggle_remote(platform); });
  connect(box.pair, &QPushButton::clicked, this, [this, platform] { pair_remote(platform); });
  connect(box.unbind, &QPushButton::clicked, this, [this, platform] { unbind_remote(platform); });
  remote_boxes_[platform] = box;
  return card;
}

QLabel* CaOrchestrateWidget::remote_note(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.note;
}

QTableWidget* CaOrchestrateWidget::remote_table(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.table;
}

QPushButton* CaOrchestrateWidget::remote_toggle(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.toggle;
}

QPushButton* CaOrchestrateWidget::remote_pair(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.pair;
}

QPushButton* CaOrchestrateWidget::remote_unbind(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.unbind;
}

QLineEdit* CaOrchestrateWidget::discord_channel_edit() const {
  const auto it = remote_boxes_.find(kDiscord);
  return it == remote_boxes_.end() ? nullptr : it->second.channel;
}

QLabel* CaOrchestrateWidget::remote_runner(const std::string& platform) const {
  const auto it = remote_boxes_.find(platform);
  return it == remote_boxes_.end() ? nullptr : it->second.runner;
}

// ---------------------------------------------------------------------------- roles

void CaOrchestrateWidget::fill_roles(const std::vector<RoleDraft>& roles) {
  roles_table_->setRowCount(0);
  for (const RoleDraft& role : roles) add_role_row(role);
}

void CaOrchestrateWidget::fill_model_box(QComboBox* box, const std::string& provider, const std::string& model) {
  box->clear();
  const auto it = models_.find(provider);
  if (it != models_.end()) {
    for (const std::string& m : it->second) box->addItem(qs(m));
  }
  if (!model.empty() && box->findText(qs(model)) < 0) box->insertItem(0, qs(model));
  box->setCurrentText(qs(model));
}

void CaOrchestrateWidget::add_role_row(const RoleDraft& role) {
  const int row = roles_table_->rowCount();
  roles_table_->insertRow(row);
  auto* name = new QTableWidgetItem(qs(role.name));
  name->setData(Qt::UserRole, qs(role_json(role)));
  roles_table_->setItem(row, 0, name);

  auto* provider = new QComboBox(roles_table_);
  provider->setObjectName(QStringLiteral("caOrchestrateRoleProvider"));
  for (const auto& [id, label] : providers()) provider->addItem(qs(label), qs(id));
  if (provider->findData(qs(role.provider)) < 0) provider->addItem(qs(role.provider), qs(role.provider));
  provider->setCurrentIndex(provider->findData(qs(role.provider)));
  roles_table_->setCellWidget(row, 1, provider);

  auto* model = new QComboBox(roles_table_);
  model->setObjectName(QStringLiteral("caOrchestrateRoleModel"));
  model->setEditable(true);
  fill_model_box(model, role.provider, role.model);
  roles_table_->setCellWidget(row, 2, model);
  connect(provider, &QComboBox::currentIndexChanged, model, [this, provider, model](int) {
    const std::string id = provider->currentData().toString().toStdString();
    const auto it = models_.find(id);
    // ConfigPanel handleProviderChange: the first model of the new provider.
    fill_model_box(model, id, it != models_.end() && !it->second.empty() ? it->second.front() : "");
  });

  roles_table_->setItem(row, 3, new QTableWidgetItem(qs(role.endpoint)));
  auto* link = new QComboBox(roles_table_);
  link->setObjectName(QStringLiteral("caOrchestrateRoleLink"));
  link->addItem(QStringLiteral("Connected"), QStringLiteral("connected"));
  link->addItem(QStringLiteral("Disconnected"), QStringLiteral("disconnected"));
  link->setCurrentIndex(role.endpoint_state == "disconnected" ? 1 : 0);
  roles_table_->setCellWidget(row, 4, link);
  roles_table_->setItem(row, 5, new QTableWidgetItem(qs(role.prompt_file)));
  roles_table_->resizeColumnsToContents();
  if (roles_table_->columnWidth(0) < 140) roles_table_->setColumnWidth(0, 140);
  if (roles_table_->columnWidth(2) < 180) roles_table_->setColumnWidth(2, 180);
  if (roles_table_->columnWidth(3) < 200) roles_table_->setColumnWidth(3, 200);
}

std::vector<RoleDraft> CaOrchestrateWidget::read_roles() const {
  std::vector<RoleDraft> out;
  for (int row = 0; row < roles_table_->rowCount(); ++row) {
    RoleDraft role = role_from_item(roles_table_->item(row, 0));
    if (const auto* name = roles_table_->item(row, 0)) role.name = name->text().trimmed().toStdString();
    if (auto* p = qobject_cast<QComboBox*>(roles_table_->cellWidget(row, 1))) {
      role.provider = p->currentData().toString().toStdString();
    }
    if (auto* m = qobject_cast<QComboBox*>(roles_table_->cellWidget(row, 2))) {
      role.model = m->currentText().trimmed().toStdString();
    }
    if (const auto* e = roles_table_->item(row, 3)) role.endpoint = e->text().trimmed().toStdString();
    if (auto* l = qobject_cast<QComboBox*>(roles_table_->cellWidget(row, 4))) {
      role.endpoint_state = l->currentData().toString().toStdString();
    }
    if (const auto* f = roles_table_->item(row, 5)) role.prompt_file = f->text().trimmed().toStdString();
    out.push_back(std::move(role));
  }
  return out;
}

void CaOrchestrateWidget::save_form() {
  const auto settings = rp::dashboard::common::LayoutStore::make_settings();
  const std::vector<RoleDraft> roles = read_roles();
  settings->setValue(kWorkDirKey, work_dir_->text().trimmed());
  settings->setValue(kRolesKey, qs(roles_to_json(roles)));
  settings->setValue(kMcpKey, mcp_edit_->toPlainText());
  settings->sync();
  sync_roles(roles);
}

void CaOrchestrateWidget::sync_roles(const std::vector<RoleDraft>& roles) {
  // savePersistedRoles: each role is upserted in the hub and its provider made the role's
  // default. React ignored failures; this sends only what changed since the last sync.
  const std::string key = roles_to_json(roles);
  if (key == synced_roles_) return;
  synced_roles_ = key;
  for (const RoleDraft& role : roles) {
    send("POST", kRolesPath, role_upsert_body(role), [this](const CaReply& reply) {
      if (!reply.ok()) run_note_->setToolTip(qs(failure(reply, "Saving the role")));
    });
    if (!role.provider.empty()) {
      send("POST", kRoleProviderDefaultsPath, role_provider_default_body(role), [this](const CaReply& reply) {
        if (!reply.ok()) run_note_->setToolTip(qs(failure(reply, "Saving the role's provider")));
      });
    }
  }
}

void CaOrchestrateWidget::load_models() {
  send("GET", "/ca/models", "", [this](const CaReply& reply) {
    if (!reply.ok()) {
      run_note_->setToolTip(qs(failure(reply, "The model list")));
      return;
    }
    models_loaded_ = true;
    models_ = parse_models(reply.body);
    for (int row = 0; row < roles_table_->rowCount(); ++row) {
      auto* p = qobject_cast<QComboBox*>(roles_table_->cellWidget(row, 1));
      auto* m = qobject_cast<QComboBox*>(roles_table_->cellWidget(row, 2));
      if (p && m) fill_model_box(m, p->currentData().toString().toStdString(), m->currentText().toStdString());
    }
  });
}

// ---------------------------------------------------------------------------- runs and events

void CaOrchestrateWidget::run_task() {
  if (run_.live()) {
    set_note(run_note_, "A task from this screen is still running; cancel it or wait for it to end.", Tone::kWarn);
    return;
  }
  RunForm form{read_roles(), work_dir_->text().trimmed().toStdString(), mcp_edit_->toPlainText().toStdString(),
               task_edit_->toPlainText().toStdString()};
  const std::string refusal = check_run_form(form);
  if (!refusal.empty()) {
    set_note(run_note_, refusal, Tone::kError);
    return;
  }
  save_form();
  const std::string task_id = make_task_id(now_ms_(), ++task_serial_);
  const std::string body = run_body(form, task_id);
  auto post = [this, task_id, body] {
    run_.begin(task_id, task_edit_->toPlainText().toStdString());
    update_run_view();
    schedule_poll(0);
    send_long("POST", "/ca/run", body, [this, task_id](const CaReply& reply) {
      if (run_.task_id() != task_id) return;
      run_.on_run_reply(reply);
      update_run_view();
    });
  };
  if (cursor_.next >= 0) {
    post();
    return;
  }
  // Learn where "now" is first, so the run's own events are not missed.
  send("GET", events_path(cursor_, 0), "", [this, post](const CaReply& reply) {
    if (cursor_.next < 0) apply_events_reply(cursor_, reply);
    post();
  });
}

void CaOrchestrateWidget::cancel_run() {
  if (!run_.live()) return;
  if (cancel_busy_) return;
  const std::string task_id = run_.task_id();
  cancel_busy_ = true;
  sync_task_busy();
  send("POST", "/ca/run/cancel", cancel_body(task_id), [this, task_id](const CaReply& reply) {
    cancel_busy_ = false;
    sync_task_busy();
    if (run_.task_id() != task_id) return;
    if (reply.ok()) {
      run_.on_cancel_sent();
    } else {
      set_note(run_note_, failure(reply, "Cancel"), failure_tone(reply));
    }
    update_run_view();
  });
}

void CaOrchestrateWidget::sync_task_busy() {
  task_dialog_->set_busy(input_busy_ || cancel_busy_);
  approval_dialog_->set_busy(input_busy_);
}

void CaOrchestrateWidget::send_input(const std::string& task_id, const std::string& text) {
  // control's input channel holds one answer (task_state.py InputChannel); a second one sent
  // now would be read as the answer to the task's next question.
  if (input_busy_) return;
  input_busy_ = true;
  sync_task_busy();
  send("POST", "/ca/run/input", input_body(task_id, text), [this, task_id](const CaReply& reply) {
    input_busy_ = false;
    sync_task_busy();
    if (reply.ok()) {
      if (task_id == run_.task_id()) run_.on_input_sent();
      approval_dialog_->set_note(QString(), false);
      approval_dialog_->answer_edit()->clear();
      task_dialog_->input_edit()->clear();
      shown_revision_ = -1;
    } else {
      const std::string text = failure(reply, "Sending input");
      approval_dialog_->set_note(qs(text), true);
      set_note(run_note_, text, failure_tone(reply));
    }
    update_run_view();
  });
}

void CaOrchestrateWidget::schedule_poll(int ms) {
  if (polling_) return;
  if (!poll_timer_->isActive() || ms < poll_timer_->remainingTime()) poll_timer_->start(ms);
}

void CaOrchestrateWidget::poll_events_now() {
  if (polling_) return;
  polling_ = true;
  const int generation = event_generation_;
  const EventCursor asked = cursor_;
  const int wait = cursor_.next < 0 ? 0 : event_wait_;
  send_long("GET", events_path(cursor_, wait), "", [this, generation, asked](const CaReply& reply) {
    if (generation != event_generation_) return;
    polling_ = false;
    if (asked.next != cursor_.next || asked.boot != cursor_.boot) {
      // run_task's own "now" read moved the cursor while this one was out. This reply was
      // asked from the old cursor; applying it could skip the run's first events.
      if (active_ || run_.live()) schedule_poll(0);
      return;
    }
    const PollResult result = apply_events_reply(cursor_, reply);
    on_events(result);
    if (!active_ && !run_.live()) return;
    int delay = 0;
    if (result.outcome == PollOutcome::kError) delay = kEventRetryMs;
    if (result.outcome == PollOutcome::kEvents && result.events.empty()) delay = kEventIdleMs;
    schedule_poll(delay);
  });
}

void CaOrchestrateWidget::on_events(const PollResult& result) {
  if (result.outcome == PollOutcome::kError) {
    show_problem(result.error);
    return;
  }
  show_problem({});
  if (result.outcome == PollOutcome::kReset && run_.live()) {
    set_note(run_note_, "CA control's event stream restarted; some progress of this run may be missing.",
             Tone::kWarn);
  }
  for (const BusEvent& event : result.events) {
    run_.on_event(event);
    live_tasks_.on_event(event);
  }
  update_run_view();
}

void CaOrchestrateWidget::update_run_view() {
  const bool live = run_.live();
  run_btn_->setEnabled(!live);
  cancel_btn_->setEnabled(live && run_.phase() != RunPhase::kCancelling);
  ca_work::set_pill(run_pill_, qs(phase_label(run_.phase())), pill_tone(phase_tone(run_.phase())));
  if (run_.revision() != shown_revision_) {
    shown_revision_ = run_.revision();
    std::string note;
    Tone tone = Tone::kMuted;
    switch (run_.phase()) {
      case RunPhase::kIdle:
        note = "No task has been run from this screen yet.";
        break;
      case RunPhase::kRunning:
      case RunPhase::kCancelling:
        note = "Task " + run_.task_id() + ": " + std::to_string(run_.log().size()) + " events.";
        if (run_.prompt().kind != Prompt::Kind::kNone) {
          note += " Waiting for your answer in Approvals.";
          tone = Tone::kWarn;
        }
        break;
      case RunPhase::kFinished:
        note = "Task " + run_.task_id() + " finished.";
        tone = Tone::kOk;
        break;
      case RunPhase::kFailed:
        note = "Task " + run_.task_id() + " failed: " + run_.error();
        tone = Tone::kError;
        break;
      case RunPhase::kCancelled:
        note = "Task " + run_.task_id() + " was cancelled.";
        tone = Tone::kWarn;
        break;
    }
    set_note(run_note_, note, tone);
    if (task_dialog_->isVisible()) task_dialog_->show_run(run_);
  }
  const Prompt& prompt = run_.prompt();
  approval_dialog_->show_prompt(prompt, live ? run_.task_id() : std::string(), live_tasks_.ids());
  approvals_btn_->setText(prompt.kind != Prompt::Kind::kNone ? QStringLiteral("Approvals (1 waiting)")
                                                            : QStringLiteral("Approvals"));
  // ApprovalPanel was a modal that opened by itself; this dialog does too, once per prompt.
  if (prompt.kind != Prompt::Kind::kNone && prompt.kind != shown_prompt_) open_approval_dialog();
  shown_prompt_ = prompt.kind;
}

void CaOrchestrateWidget::open_task_dialog() {
  task_dialog_->show_run(run_);
  task_dialog_->show();
  task_dialog_->raise();
}

void CaOrchestrateWidget::open_approval_dialog() {
  load_gates();
  approval_dialog_->show();
  approval_dialog_->raise();
}

void CaOrchestrateWidget::open_os_tool_dialog() {
  os_tool_auto_opened_ = false;
  os_tool_dialog_->show_proposals(proposals_, os_tool_busy_);
  os_tool_dialog_->show();
  os_tool_dialog_->raise();
  poll_os_tools();
}

// ---------------------------------------------------------------------------- harness and llama.cpp

void CaOrchestrateWidget::load_sessions() {
  send("GET", "/ca/harness/sessions", "", [this](const CaReply& reply) {
    // A start or stop result stays until the next action; only the list's own notes change.
    const bool own_note = harness_note_->isHidden() || harness_note_->property("from_list").toBool();
    auto list_note = [this, own_note](const std::string& text, Tone tone) {
      if (!own_note) return;
      set_note(harness_note_, text, tone);
      harness_note_->setProperty("from_list", true);
    };
    if (!reply.ok()) {
      list_note(failure(reply, "Harness sessions"), failure_tone(reply));
      return;
    }
    std::string error;
    if (!parse_harness_sessions(reply.body, sessions_, &error)) {
      list_note(error, Tone::kError);
      return;
    }
    const auto rows = sessions_for(sessions_, work_dir_->text().trimmed().toStdString());
    sessions_table_->setRowCount(static_cast<int>(rows.size()));
    for (int i = 0; i < static_cast<int>(rows.size()); ++i) {
      const auto& s = rows[static_cast<size_t>(i)];
      sessions_table_->setItem(i, 0, ov::cell(s.harness));
      sessions_table_->setItem(i, 1, ov::cell(s.mode));
      auto* state = ov::cell(s.state);
      ov::set_item_tone(state, this, s.state == "live" ? Tone::kOk : Tone::kMuted);
      sessions_table_->setItem(i, 2, state);
      std::string pid = s.managed_pid ? std::to_string(*s.managed_pid) : "-";
      if (s.managed_pid && s.pid_alive == false) pid += " (gone)";
      sessions_table_->setItem(i, 3, ov::num_cell(pid));
      sessions_table_->setItem(i, 4, ov::cell(ca_work::short_time(s.registered_at)));
      sessions_table_->setItem(i, 5, ov::cell(s.disk_session_id));
    }
    ov::fit_columns(sessions_table_, 220);
    list_note(rows.empty() ? "No harness session is registered for this workspace." : "", Tone::kMuted);
  });
}

void CaOrchestrateWidget::start_harness() {
  harness_note_->setProperty("from_list", false);
  const std::string harness = harness_box_->currentText().toStdString();
  const std::string workspace = work_dir_->text().trimmed().toStdString();
  const std::string disk = disk_id_->text().toStdString();
  const std::string refusal = check_managed_start(harness, workspace, disk);
  if (!refusal.empty()) {
    set_note(harness_note_, refusal, Tone::kError);
    return;
  }
  harness_start_->setEnabled(false);
  send("POST", "/ca/harness/managed/start", managed_start_body(harness, workspace, disk),
       [this](const CaReply& reply) {
         harness_start_->setEnabled(true);
         if (!reply.ok()) {
           set_note(harness_note_, failure(reply, "Start managed"), failure_tone(reply));
           return;
         }
         const HarnessOutcome outcome = parse_start_outcome(reply.body);
         set_note(harness_note_, outcome.detail.empty() ? "Started." : outcome.detail,
                  outcome.started ? Tone::kOk : Tone::kError);
         if (outcome.started) disk_id_->clear();
         load_sessions();
       });
}

void CaOrchestrateWidget::stop_harness() {
  harness_note_->setProperty("from_list", false);
  const std::string harness = harness_box_->currentText().toStdString();
  const std::string workspace = work_dir_->text().trimmed().toStdString();
  if (!ca_terminals::is_absolute_path(workspace)) {
    set_note(harness_note_, "Set an absolute Workspace Root before stopping a harness.", Tone::kError);
    return;
  }
  send("POST", "/ca/harness/managed/stop", managed_stop_body(harness, workspace), [this](const CaReply& reply) {
    if (!reply.ok()) {
      set_note(harness_note_, failure(reply, "Stop managed"), failure_tone(reply));
      return;
    }
    const HarnessOutcome outcome = parse_stop_outcome(reply.body);
    set_note(harness_note_, outcome.detail.empty() ? "Stopped." : outcome.detail, Tone::kOk);
    load_sessions();
  });
}

void CaOrchestrateWidget::load_llama_jobs() {
  send("GET", "/ca/llamacpp/jobs", "", [this](const CaReply& reply) {
    if (!reply.ok()) {
      set_note(llama_note_, failure(reply, "llama.cpp jobs"), failure_tone(reply));
      llama_note_->setProperty("from_list", true);
      return;
    }
    std::string error;
    if (!parse_llama_jobs(reply.body, jobs_, &error)) {
      set_note(llama_note_, error, Tone::kError);
      return;
    }
    llama_table_->setRowCount(static_cast<int>(jobs_.size()));
    for (int i = 0; i < static_cast<int>(jobs_.size()); ++i) {
      const auto& j = jobs_[static_cast<size_t>(i)];
      llama_table_->setItem(i, 0, ov::cell(j.session_id));
      llama_table_->setItem(i, 1, ov::cell(j.base_url));
      llama_table_->setItem(i, 2, ov::num_cell(j.pid ? std::to_string(*j.pid) : "-"));
      auto* state = ov::cell(j.running ? "running" : "exited");
      ov::set_item_tone(state, this, j.running ? Tone::kOk : Tone::kMuted);
      llama_table_->setItem(i, 3, state);
      llama_table_->setItem(i, 4, ov::num_cell(j.exit_code ? std::to_string(*j.exit_code) : "-"));
    }
    ov::fit_columns(llama_table_, 320);
    llama_stop_->setEnabled(!jobs_.empty());
    // A launch or stop result stays; the list's own note says when there is nothing to show.
    if (llama_note_->isHidden() || llama_note_->property("from_list").toBool()) {
      set_note(llama_note_, jobs_.empty() ? "No llama.cpp jobs. Launch one above." : "", Tone::kMuted);
      llama_note_->setProperty("from_list", true);
    }
  });
}

void CaOrchestrateWidget::launch_llama() {
  llama_note_->setProperty("from_list", false);
  const std::string model = llama_model_->text().trimmed().toStdString();
  const std::string workspace = work_dir_->text().trimmed().toStdString();
  if (!ca_terminals::is_absolute_path(model)) {
    set_note(llama_note_, "Give the absolute path of the model file.", Tone::kError);
    return;
  }
  const auto port = parse_port(llama_port_->text().toStdString());
  if (!port) {
    set_note(llama_note_, "The port must be a number from 1 to 65535.", Tone::kError);
    return;
  }
  const std::string session_id = ca_terminals::terminal_session_id(
      ca_terminals::kLlamaCppHarness, workspace, "orchestrate-" + std::to_string(*port));
  llama_launch_->setEnabled(false);
  send("POST", "/ca/llamacpp/launch", ca_terminals::llamacpp_launch_body(session_id, model, *port, workspace),
       [this, port](const CaReply& reply) {
         llama_launch_->setEnabled(true);
         if (!reply.ok()) {
           set_note(llama_note_, failure(reply, "llama.cpp launch"), failure_tone(reply));
           return;
         }
         const auto outcome = ca_terminals::parse_llamacpp_launch(reply.body);
         const std::string base = outcome && !outcome->second.empty() ? outcome->second
                                                                      : ca_terminals::llamacpp_base_url(*port);
         set_note(llama_note_, "llama.cpp listening at " + base, Tone::kOk);
         load_llama_jobs();
       });
}

void CaOrchestrateWidget::stop_llama() {
  llama_note_->setProperty("from_list", false);
  const auto rows = llama_table_->selectionModel()->selectedRows();
  if (rows.isEmpty() || rows.front().row() >= static_cast<int>(jobs_.size())) {
    set_note(llama_note_, "Select the job to stop.", Tone::kMuted);
    return;
  }
  const std::string id = jobs_[static_cast<size_t>(rows.front().row())].session_id;
  send("POST", "/ca/llamacpp/stop", llama_stop_body(id), [this](const CaReply& reply) {
    if (!reply.ok()) {
      set_note(llama_note_, failure(reply, "llama.cpp stop"), failure_tone(reply));
      return;
    }
    set_note(llama_note_, "Stopped.", Tone::kOk);
    load_llama_jobs();
  });
}

// ---------------------------------------------------------------------------- Remote tab

void CaOrchestrateWidget::show_listeners_unknown() {
  for (auto* pill : {tcp_pill_, a2a_pill_}) ca_work::set_pill(pill, QStringLiteral("Unknown"), QStringLiteral("muted"));
  tcp_status_->setText(QString::fromLatin1(kListenerUnknown));
  a2a_status_->setText(QString::fromLatin1(kListenerUnknown));
}

void CaOrchestrateWidget::load_listeners() {
  send("GET", kListenersPath, "", [this](const CaReply& reply) {
    listeners_known_ = reply.ok();
    // Without the state the toggles cannot tell start from stop.
    if (!reply.ok()) {
      tcp_btn_->setEnabled(false);
      a2a_btn_->setEnabled(false);
      show_listeners_unknown();
      set_note(listeners_note_, failure(reply, "Listener status"), failure_tone(reply));
      return;
    }
    if (!parse_listeners(reply.body, listeners_)) {
      listeners_known_ = false;
      tcp_btn_->setEnabled(false);
      a2a_btn_->setEnabled(false);
      show_listeners_unknown();
      set_note(listeners_note_, "Listener status: the reply is not a JSON object", Tone::kError);
      return;
    }
    tcp_btn_->setEnabled(true);
    a2a_btn_->setEnabled(true);
    set_note(listeners_note_, {}, Tone::kMuted);
    auto show = [](QPushButton* pill, QLabel* status, QPushButton* toggle, const ListenerState& s,
                   const QString& start, const QString& stop) {
      ca_work::set_pill(pill, s.running ? QStringLiteral("Listening") : QStringLiteral("Stopped"),
                        s.running ? QStringLiteral("ok") : QStringLiteral("muted"));
      status->setText(qs(listener_status(s)));
      toggle->setText(s.running ? stop : start);
    };
    show(tcp_pill_, tcp_status_, tcp_btn_, listeners_.tcp, QStringLiteral("Start server"),
         QStringLiteral("Stop server"));
    if (listeners_.tcp.running && listeners_.tcp.connections > 0) {
      tcp_status_->setText(tcp_status_->text() +
                           QStringLiteral(" (%1 connected)").arg(static_cast<qlonglong>(listeners_.tcp.connections)));
    }
    show(a2a_pill_, a2a_status_, a2a_btn_, listeners_.a2a, QStringLiteral("Start A2A"), QStringLiteral("Stop A2A"));
  });
  send("GET", kListenersIpPath, "", [this](const CaReply& reply) {
    const std::string ip = reply.ok() ? parse_address(reply.body) : std::string();
    server_ip_->setText(ip.empty() ? QString() : QStringLiteral("LAN %1").arg(qs(ip)));
    server_ip_->setToolTip(reply.ok() ? QString() : qs(failure(reply, "The server address")));
  });
}

void CaOrchestrateWidget::toggle_tcp() {
  if (!listeners_known_) return;
  const bool stop = listeners_.tcp.running;
  tcp_btn_->setEnabled(false);
  send("POST", stop ? kTcpStopPath : kTcpStartPath, "{}", [this, stop](const CaReply& reply) {
    tcp_btn_->setEnabled(true);
    if (!reply.ok()) {
      tcp_status_->setText(qs((stop ? "Error stopping server: " : "Error: ") + failure(reply, "The TCP server")));
      set_note(listeners_note_, failure(reply, "The TCP server"), failure_tone(reply));
      return;
    }
    load_listeners();
  });
}

void CaOrchestrateWidget::toggle_a2a() {
  if (!listeners_known_) return;
  const bool stop = listeners_.a2a.running;
  std::optional<int> port;
  if (!stop && !a2a_port_->text().trimmed().isEmpty()) {
    port = parse_port(a2a_port_->text().toStdString());
    if (!port) {
      set_note(listeners_note_, "The A2A port must be a number from 1 to 65535.", Tone::kError);
      return;
    }
  }
  const std::string body = stop ? "{}" : a2a_start_body(a2a_bind_->text().trimmed().toStdString(), port);
  a2a_btn_->setEnabled(false);
  send("POST", stop ? kA2aStopPath : kA2aStartPath, body, [this](const CaReply& reply) {
    a2a_btn_->setEnabled(true);
    if (!reply.ok()) {
      // A disabled A2A is a 409 with control's text (orchestration.a2a_enabled is off).
      set_note(listeners_note_, failure(reply, "The A2A listener"), failure_tone(reply));
      return;
    }
    load_listeners();
  });
}

void CaOrchestrateWidget::set_endpoint_link_available(bool available) {
  endpoint_link_available_ = available;
  endpoint_connect_->setEnabled(available);
  endpoint_disconnect_->setEnabled(available);
  endpoint_check_->setEnabled(available);
}

void CaOrchestrateWidget::probe_endpoint_link() {
  send("GET", kEndpointProbePath, "", [this](const CaReply& reply) {
    if (ov::is_not_available(reply)) {
      set_endpoint_link_available(false);
      set_note(endpoint_note_, failure(reply, "The endpoint link"), failure_tone(reply));
      return;
    }
    if (reply.status <= 0) {
      set_endpoint_link_available(false);
      set_note(endpoint_note_, failure(reply, "The endpoint link"), failure_tone(reply));
      return;
    }
    // Any answer from the route itself (400 for the missing query, 403 for a non-overseer).
    set_endpoint_link_available(true);
    if (reply.status == 403) {
      set_note(endpoint_note_, failure(reply, "The endpoint link"), failure_tone(reply));
    } else if (endpoint_note_->text().contains(QStringLiteral("not available"))) {
      set_note(endpoint_note_, {}, Tone::kMuted);
    }
  });
}

void CaOrchestrateWidget::endpoint_link(bool connect_it) {
  const std::string endpoint = endpoint_edit_->text().trimmed().toStdString();
  if (endpoint.empty()) {
    set_note(endpoint_note_, "Enter the endpoint address first.", Tone::kError);
    return;
  }
  send("POST", connect_it ? kEndpointConnectPath : kEndpointDisconnectPath, endpoint_body(endpoint),
       [this](const CaReply& reply) {
         if (!reply.ok()) {
           if (ov::is_not_available(reply)) set_endpoint_link_available(false);
           set_note(endpoint_note_, failure(reply, "The endpoint link"), failure_tone(reply));
           return;
         }
         EndpointLink link;
         if (!parse_endpoint_link(reply.body, link)) {
           set_note(endpoint_note_, "The endpoint link: the reply is not an EndpointLink", Tone::kError);
           return;
         }
         if (link.owns_process) {
           set_note(endpoint_note_,
                    "This endpoint is an external service. Connect does not take ownership of a process.",
                    Tone::kError);
           return;
         }
         endpoint_edit_->setText(qs(link.endpoint));
         const bool connected = link.state != "disconnected";
         ca_work::set_pill(endpoint_pill_, connected ? QStringLiteral("Connected") : QStringLiteral("Disconnected"),
                           connected ? QStringLiteral("ok") : QStringLiteral("muted"));
         set_note(endpoint_note_, {}, Tone::kMuted);
       });
}

void CaOrchestrateWidget::check_endpoint() {
  const std::string endpoint = endpoint_edit_->text().trimmed().toStdString();
  if (endpoint.empty()) {
    set_note(endpoint_note_, "Enter the endpoint address first.", Tone::kError);
    return;
  }
  endpoint_check_->setEnabled(false);
  // EndpointLinkField's Check always asks as "connected": it probes the address whatever the
  // link state (a "disconnected" ask is answered not_probed without a request).
  send("GET", health_path(endpoint, "connected"), "", [this](const CaReply& reply) {
    endpoint_check_->setEnabled(endpoint_link_available_);
    if (!reply.ok()) {
      if (ov::is_not_available(reply)) set_endpoint_link_available(false);
      set_note(endpoint_note_, failure(reply, "The endpoint check"), failure_tone(reply));
      return;
    }
    EndpointHealth health;
    if (!parse_endpoint_health(reply.body, health)) {
      set_note(endpoint_note_, "The endpoint check: the reply is not an EndpointHealth", Tone::kError);
      return;
    }
    std::string text = health_label(health);
    if (health.status) text += " (HTTP " + std::to_string(*health.status) + ")";
    ca_work::set_pill(endpoint_pill_, qs(text), pill_tone(health_tone(health)));
    set_note(endpoint_note_, health.message, health_tone(health));
  });
}

void CaOrchestrateWidget::load_key_status() {
  const std::string endpoint = endpoint_edit_->text().trimmed().toStdString();
  if (endpoint.empty()) {
    key_status_->setText(QStringLiteral("No endpoint"));
    ov::set_label_tone(key_status_, Tone::kMuted);
    return;
  }
  send("GET", credential_status_path(endpoint), "", [this](const CaReply& reply) {
    const auto is_set = reply.ok() ? parse_credential_status(reply.body) : std::nullopt;
    key_status_->setText(!is_set ? QStringLiteral("Key status unknown")
                                 : *is_set ? QStringLiteral("API key saved") : QStringLiteral("No API key saved"));
    ov::set_label_tone(key_status_, is_set && *is_set ? Tone::kOk : Tone::kMuted);
    if (!reply.ok()) key_status_->setToolTip(qs(failure(reply, "The API key status")));
  });
}

void CaOrchestrateWidget::save_key(bool clear) {
  const std::string endpoint = endpoint_edit_->text().trimmed().toStdString();
  if (endpoint.empty()) {
    set_note(endpoint_note_, "Enter the endpoint address first.", Tone::kError);
    return;
  }
  const std::string body = clear ? endpoint_body(endpoint)
                                 : credential_set_body(endpoint, api_key_->text().toStdString());
  send("POST", clear ? kEndpointCredentialClearPath : kEndpointCredentialSetPath, body,
       [this](const CaReply& reply) {
         if (!reply.ok()) {
           set_note(endpoint_note_, failure(reply, "The API key"), failure_tone(reply));
           return;
         }
         api_key_->clear();
         const auto is_set = parse_credential_status(reply.body);
         key_status_->setText(is_set && *is_set ? QStringLiteral("API key saved") : QStringLiteral("No API key saved"));
         ov::set_label_tone(key_status_, is_set && *is_set ? Tone::kOk : Tone::kMuted);
         set_note(endpoint_note_, {}, Tone::kMuted);
       });
}

void CaOrchestrateWidget::load_remote(const std::string& platform) {
  const std::string name = platform == kDiscord ? "Discord" : "Telegram";
  send("GET", remote_status_path(platform), "", [this, platform, name](const CaReply& reply) {
    RemoteBox& box = remote_boxes_[platform];
    // Until a status read succeeds the state is unknown: Pair, Unbind and the bot toggle stay
    // off (the toggle cannot tell start from stop, unbind has no list to pick from).
    auto unknown = [this, &box, platform](const std::string& why, Tone tone) {
      box.pair->setEnabled(false);
      box.unbind->setEnabled(false);
      box.toggle->setEnabled(false);
      remotes_.erase(platform);
      box.table->setRowCount(0);
      box.token->setText(QStringLiteral("Bot token: unknown"));
      ov::set_label_tone(box.token, Tone::kMuted);
      box.runner->clear();
      set_note(box.note, why, tone);
    };
    if (!reply.ok()) {
      unknown(failure(reply, "The " + name + " remote"), failure_tone(reply));
      return;
    }
    RemoteStatus status;
    if (!parse_remote_status(platform, reply.body, status)) {
      unknown("The " + name + " remote: the reply is not a JSON object", Tone::kError);
      return;
    }
    remotes_[platform] = status;
    box.pair->setEnabled(true);
    box.unbind->setEnabled(!status.bound.empty());
    box.token->setText(!status.token_set ? QStringLiteral("Bot token: unknown")
                       : *status.token_set ? QStringLiteral("Bot token: set")
                                           : QStringLiteral("Bot token: missing"));
    ov::set_label_tone(box.token, status.token_set == true ? Tone::kOk : Tone::kWarn);
    std::string runner = runner_label(status);
    if (status.running == true && !status.started_at.empty()) {
      runner = "Bot running since " + ca_work::short_time(status.started_at);
    }
    box.runner->setText(qs(runner));
    ov::set_label_tone(box.runner, status.running == true ? Tone::kOk
                                   : status.error.empty() ? Tone::kMuted
                                                          : Tone::kError);
    box.toggle->setText(status.running == true ? QStringLiteral("Stop bot") : QStringLiteral("Start bot"));
    box.toggle->setEnabled(status.running.has_value());
    box.table->setRowCount(static_cast<int>(status.bound.size()));
    for (int i = 0; i < static_cast<int>(status.bound.size()); ++i) {
      const auto& u = status.bound[static_cast<size_t>(i)];
      box.table->setItem(i, 0, ov::num_cell(u.user_id));
      box.table->setItem(i, 1, ov::num_cell(u.target_id));
      box.table->setItem(i, 2, ov::cell(u.username.empty() ? "-" : u.username));
      box.table->setItem(i, 3, ov::cell(ca_work::short_time(u.bound_at)));
    }
    ov::fit_columns(box.table, 200);
    if (!status.pairing_code.empty()) {
      set_note(box.note, "Pairing code " + status.pairing_code + " open until " +
                             ca_work::short_time(status.pairing_expires_at) + ".",
               Tone::kMuted);
    } else {
      set_note(box.note, status.bound.empty() ? "No bound users." : "", Tone::kMuted);
    }
  });
}

void CaOrchestrateWidget::toggle_remote(const std::string& platform) {
  const auto it = remotes_.find(platform);
  if (it == remotes_.end() || !it->second.running) return;
  const bool stop = *it->second.running;
  RemoteBox& box = remote_boxes_[platform];
  box.toggle->setEnabled(false);
  // Discord's {interval_secs} is left to control's default (runner.MIN_POLL_SECS).
  send("POST", stop ? remote_stop_path(platform) : remote_start_path(platform), "{}",
       [this, platform](const CaReply& reply) {
         RemoteBox& b = remote_boxes_[platform];
         if (!reply.ok()) {
           b.toggle->setEnabled(true);
           set_note(b.note, failure(reply, "The bot"), failure_tone(reply));
           return;
         }
         load_remote(platform);
       });
}

void CaOrchestrateWidget::pair_remote(const std::string& platform) {
  RemoteBox& box = remote_boxes_[platform];
  const std::string channel = box.channel ? box.channel->text().trimmed().toStdString() : std::string();
  const auto body = remote_pair_body(platform, channel);
  if (!body) {
    set_note(box.note, "Give the Discord channel id to pair in (digits only).", Tone::kError);
    return;
  }
  send("POST", remote_pair_path(platform), *body, [this, platform, channel](const CaReply& reply) {
    RemoteBox& b = remote_boxes_[platform];
    if (!reply.ok()) {
      set_note(b.note, failure(reply, "Pairing"), failure_tone(reply));
      return;
    }
    const std::string code = parse_pairing_code(reply.body);
    set_note(b.note, code.empty() ? "Pairing started." : pairing_hint(platform, code, channel), Tone::kOk);
  });
}

void CaOrchestrateWidget::unbind_remote(const std::string& platform) {
  RemoteBox& box = remote_boxes_[platform];
  const auto rows = box.table->selectionModel()->selectedRows();
  const auto it = remotes_.find(platform);
  if (rows.isEmpty() || it == remotes_.end() || rows.front().row() >= static_cast<int>(it->second.bound.size())) {
    set_note(box.note, "Select the user to unbind.", Tone::kMuted);
    return;
  }
  const std::string user = it->second.bound[static_cast<size_t>(rows.front().row())].user_id;
  const auto body = remote_unbind_body(platform, user);
  if (!body) {
    set_note(box.note, "The selected user has no usable id (" + user + ").", Tone::kError);
    return;
  }
  send("POST", remote_unbind_path(platform), *body, [this, platform](const CaReply& reply) {
    if (!reply.ok()) {
      set_note(remote_boxes_[platform].note, failure(reply, "Unbind"), failure_tone(reply));
      return;
    }
    load_remote(platform);
  });
}

// ---------------------------------------------------------------------------- approvals

void CaOrchestrateWidget::load_gates() {
  struct Batch {
    int left = 4;
    std::vector<ca_tasks::TaskRecord> tasks;
    std::vector<Wake> wakes;
    std::vector<GateApproval> sends;
    std::vector<OversightRow> oversight;
    bool oversight_ok = false;
    std::vector<std::string> problems;
  };
  auto batch = std::make_shared<Batch>();
  const int generation = ++gates_generation_;
  auto finish = [this, batch, generation] {
    if (--batch->left > 0) return;
    if (generation != gates_generation_) return;  // a newer batch is out; this list is stale
    gates_ = build_gates(batch->tasks, batch->wakes);
    // A decision's buttons come back only once a list asked for after it no longer shows the
    // decided row. A batch that was already out when the decision landed does not count.
    if (resolve_clears_at_ > 0 && generation >= resolve_clears_at_) {
      resolve_clears_at_ = 0;
      set_resolving(false);
    }
    approval_dialog_->show_gates(gates_);
    gated_sends_ = batch->sends;
    approval_dialog_->show_gated_sends(gated_sends_);
    if (batch->oversight_ok) oversight_ = std::move(batch->oversight);
    approval_dialog_->show_oversight(oversight_);
    std::string text;
    for (const auto& p : batch->problems) text += (text.empty() ? "" : "\n") + p;
    approval_dialog_->set_note(qs(text), !text.empty());
  };
  send("GET", kGatedTasksPath, "", [batch, finish](const CaReply& reply) {
    std::string error;
    if (!reply.ok()) {
      batch->problems.push_back(failure(reply, "Workflow tasks"));
    } else if (!ca_tasks::parse_task_list(reply.body, batch->tasks, &error)) {
      batch->problems.push_back(error);
    }
    finish();
  });
  send("GET", kPendingWakesPath, "", [batch, finish](const CaReply& reply) {
    std::string error;
    if (!reply.ok()) {
      batch->problems.push_back(failure(reply, "Pending wakes"));
    } else if (!parse_wakes(reply.body, batch->wakes, &error)) {
      batch->problems.push_back(error);
    }
    finish();
  });
  send("GET", kPendingGateApprovalsPath, "", [batch, finish](const CaReply& reply) {
    std::string error;
    if (!reply.ok()) {
      batch->problems.push_back(failure(reply, "Gated sends"));
    } else if (!parse_gate_approvals(reply.body, batch->sends, &error)) {
      batch->problems.push_back(error);
    }
    finish();
  });
  send("GET", "/ca/agents", "", [batch, finish](const CaReply& reply) {
    std::string error;
    if (!reply.ok()) {
      batch->problems.push_back(failure(reply, "Oversight roles"));
    } else if (!parse_oversight(reply.body, batch->oversight, &error)) {
      batch->problems.push_back(error);
    } else {
      batch->oversight_ok = true;
    }
    finish();
  });
}

void CaOrchestrateWidget::set_resolving(bool resolving) {
  resolving_ = resolving;
  if (!resolving) resolve_clears_at_ = 0;
  approval_dialog_->set_resolving(resolving);
}

void CaOrchestrateWidget::resolve_wake(const std::string& wake_id, bool approve) {
  if (resolving_) return;
  set_resolving(true);
  send("POST", wake_resolve_path(wake_id), wake_resolve_body(approve), [this](const CaReply& reply) {
    if (!reply.ok()) {
      set_resolving(false);
      approval_dialog_->set_note(qs(failure(reply, "Resolving the gate")), true);
      return;
    }
    resolve_clears_at_ = gates_generation_ + 1;
    load_gates();
  });
}

void CaOrchestrateWidget::resolve_gated_send(const std::string& approval_id, bool approve) {
  if (resolving_) return;
  set_resolving(true);
  send("POST", kGateApprovalResolvePath, gate_approval_resolve_body(approval_id, approve),
       [this](const CaReply& reply) {
         if (!reply.ok()) {
           set_resolving(false);
           approval_dialog_->set_note(qs(failure(reply, "Resolving the gated send")), true);
           return;
         }
         resolve_clears_at_ = gates_generation_ + 1;
         load_gates();
       });
}

void CaOrchestrateWidget::poll_os_tools() {
  if (os_tool_loading_ || !os_tool_busy_.empty()) return;
  os_tool_loading_ = true;
  send("GET", kPendingAuditPath, "", [this](const CaReply& reply) {
    os_tool_loading_ = false;
    if (!os_tool_busy_.empty()) return;  // an approve/reject landed meanwhile; keep its list
    if (!reply.ok()) {
      // A transient failure leaves the last list in place, as the React modal did.
      os_tools_btn_->setToolTip(qs(failure(reply, "Tool approvals")));
      return;
    }
    std::vector<AuditEvent> events;
    if (!parse_audit_events(reply.body, events)) return;
    os_tools_btn_->setToolTip(QString());
    proposals_ = pending_os_tool_proposals(events);
    os_tools_btn_->setText(proposals_.empty() ? QStringLiteral("Tool approvals")
                                              : QStringLiteral("Tool approvals (%1)").arg(proposals_.size()));
    bool fresh = false;
    for (const auto& p : proposals_) fresh = seen_proposals_.insert(p.id).second || fresh;
    if (os_tool_dialog_->isVisible() || fresh) {
      os_tool_dialog_->show_proposals(proposals_, os_tool_busy_);
    }
    // OsToolApprovalModal opened by itself while a proposal was pending; this opens once per new one.
    if (fresh && !os_tool_dialog_->isVisible()) {
      os_tool_auto_opened_ = true;
      os_tool_dialog_->show();
      os_tool_dialog_->raise();
    }
    if (proposals_.empty() && os_tool_auto_opened_ && os_tool_dialog_->isVisible()) os_tool_dialog_->hide();
  });
}

void CaOrchestrateWidget::decide_os_tool(const std::string& audit_id, bool approve) {
  if (!os_tool_busy_.empty()) return;
  if (approve) {
    // An unreadable or unknown proposal is never approved, whatever button sent it.
    const auto it = std::find_if(proposals_.begin(), proposals_.end(),
                                 [&](const OsToolProposal& p) { return p.id == audit_id; });
    if (it == proposals_.end() || !it->unreadable.empty()) {
      os_tool_dialog_->set_error(QStringLiteral("This tool call cannot be approved: its stored command is not "
                                                "readable. Reject it instead."));
      return;
    }
  }
  os_tool_busy_ = audit_id;
  os_tool_dialog_->set_error(QString());
  os_tool_dialog_->show_proposals(proposals_, os_tool_busy_);
  auto done = [this, audit_id](const CaReply& reply) {
    os_tool_busy_.clear();
    if (reply.ok()) {
      proposals_.erase(std::remove_if(proposals_.begin(), proposals_.end(),
                                      [&](const OsToolProposal& p) { return p.id == audit_id; }),
                       proposals_.end());
    } else {
      os_tool_dialog_->set_error(qs(failure(reply, "The tool decision")));
    }
    os_tools_btn_->setText(proposals_.empty() ? QStringLiteral("Tool approvals")
                                              : QStringLiteral("Tool approvals (%1)").arg(proposals_.size()));
    os_tool_dialog_->show_proposals(proposals_, os_tool_busy_);
  };
  if (approve) {
    // Control answers after the command ran, which can outlast the short transport's timeout;
    // a client timeout would leave a pending row that a second click runs again.
    send_long("POST", kOsToolApprovePath, os_tool_approve_body(audit_id), done);
  } else {
    send("POST", quarantine_path(audit_id), "{}", done);
  }
}

// ---------------------------------------------------------------------------- Screen

CaOrchestrateScreen::CaOrchestrateScreen(QWidget* parent, CaTransport* transport, CaTransport* long_transport) {
  widget_ = new CaOrchestrateWidget(parent, transport, long_transport);
}

rp::dashboard::ScreenDescriptor CaOrchestrateScreen::descriptor() const {
  return {kScreenId, "Orchestrate", "Agents",
          "Agent team and task runs, harnesses, llama.cpp, remote listeners and approvals"};
}

void CaOrchestrateScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaOrchestrateScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  const auto tab = request.params.find("tab");
  if (tab != request.params.end()) widget_->select_tab(tab->second);
  widget_->activate();
  const auto dialog = request.params.find("dialog");
  if (dialog == request.params.end()) return;
  if (dialog->second == "task") widget_->open_task_dialog();
  if (dialog->second == "approvals") widget_->open_approval_dialog();
  if (dialog->second == "os-tools") widget_->open_os_tool_dialog();
}

void CaOrchestrateScreen::on_deactivated() { widget_->deactivate(); }

std::vector<rp::dashboard::ScreenCommand> CaOrchestrateScreen::commands() {
  return {
      {"ca-orchestrate.refresh", "Refresh Orchestrate", "Agents", "", "orchestrate refresh ca",
       [w = widget_]() { w->refresh(); }},
      {"ca-orchestrate.run", "Run the task", "Agents", "", "orchestrate run task agents ca",
       [w = widget_]() { w->run_task(); }},
      {"ca-orchestrate.approvals", "Open approvals", "Agents", "", "approvals gates ask agent ca",
       [w = widget_]() { w->open_approval_dialog(); }},
      {"ca-orchestrate.os-tools", "Open tool approvals", "Agents", "", "os tool approval ca",
       [w = widget_]() { w->open_os_tool_dialog(); }},
      {"ca-orchestrate.remote", "Show remote listeners", "Agents", "", "remote tcp a2a telegram discord ca",
       [w = widget_]() { w->select_tab("remote"); }},
  };
}

}  // namespace rp::dashboard::ca_orchestrate
