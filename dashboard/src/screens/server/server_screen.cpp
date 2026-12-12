// Server screen: start/stop/restart the control server, attach to a running
// one, and watch health, PID, uptime and the live log tail. The host defaults
// to loopback; any other host shows a warning under the field.

#include "server_screen.hpp"

#include <QFontDatabase>
#include <QFormLayout>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QScrollBar>
#include <QVBoxLayout>

#include "core/ca_control.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "net/api_client.hpp"
#endif

namespace rp::dashboard::server {

namespace {

constexpr int kPollMs = 1000;
constexpr std::size_t kLogTailLines = 200;

QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QLabel* muted(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  label->setWordWrap(true);
  return label;
}

QLabel* value_label(QWidget* parent, const char* name) {
  auto* label = new QLabel(QString::fromUtf8("\xE2\x80\x94"), parent);  // em dash
  label->setObjectName(name);
  label->setTextInteractionFlags(Qt::TextSelectableByMouse);
  return label;
}

}  // namespace

ServerWidget::ServerWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void ServerWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);

  // --- Status card ---------------------------------------------------------
  auto* status_card = new QFrame(this);
  status_card->setObjectName("statCard");
  auto* status_grid = new QGridLayout(status_card);
  status_grid->addWidget(card_title(status_card, QStringLiteral("Control server")), 0, 0, 1, 4);
  status_grid->addWidget(muted(status_card, QStringLiteral("State")), 1, 0);
  state_value_ = value_label(status_card, "serverStateValue");
  status_grid->addWidget(state_value_, 1, 1);
  status_grid->addWidget(muted(status_card, QStringLiteral("Endpoint")), 1, 2);
  endpoint_value_ = value_label(status_card, "serverEndpointValue");
  status_grid->addWidget(endpoint_value_, 1, 3);
  status_grid->addWidget(muted(status_card, QStringLiteral("PID")), 2, 0);
  pid_value_ = value_label(status_card, "serverPidValue");
  status_grid->addWidget(pid_value_, 2, 1);
  status_grid->addWidget(muted(status_card, QStringLiteral("Uptime")), 2, 2);
  uptime_value_ = value_label(status_card, "serverUptimeValue");
  status_grid->addWidget(uptime_value_, 2, 3);
  status_grid->addWidget(muted(status_card, QStringLiteral("Ownership")), 3, 0);
  ownership_value_ = value_label(status_card, "serverOwnershipValue");
  status_grid->addWidget(ownership_value_, 3, 1, 1, 3);
  detail_label_ = muted(status_card, QString());
  detail_label_->setObjectName("serverDetailLabel");
  status_grid->addWidget(detail_label_, 4, 0, 1, 4);
  layout->addWidget(status_card);

  // --- Actions -------------------------------------------------------------
  auto* actions = new QHBoxLayout();
  start_btn_ = new QPushButton(QStringLiteral("Start server"), this);
  start_btn_->setObjectName("serverStartButton");
  connect(start_btn_, &QPushButton::clicked, this, [this] { on_start(); });
  actions->addWidget(start_btn_);
  stop_btn_ = new QPushButton(QStringLiteral("Stop"), this);
  stop_btn_->setObjectName("serverStopButton");
  connect(stop_btn_, &QPushButton::clicked, this, [this] { on_stop(); });
  actions->addWidget(stop_btn_);
  restart_btn_ = new QPushButton(QStringLiteral("Restart"), this);
  restart_btn_->setObjectName("serverRestartButton");
  connect(restart_btn_, &QPushButton::clicked, this, [this] { on_restart(); });
  actions->addWidget(restart_btn_);
  actions->addStretch(1);
  layout->addLayout(actions);

  env_note_ = muted(this, QStringLiteral(
      "CA_CONTROL_URL (or ROGUE_PLAY_CONTROL_URL) is set: the dashboard polls that URL. The form below "
      "still controls which server this dashboard launches."));
  env_note_->setObjectName("serverEnvNote");
  env_note_->setVisible(rp::dashboard::ca::control_url_pinned_by_env());
  layout->addWidget(env_note_);

  // --- Launch options form ---------------------------------------------------
  auto* form_card = new QFrame(this);
  form_card->setObjectName("statCard");
  auto* form = new QFormLayout(form_card);
  form->addRow(card_title(form_card, QStringLiteral("Launch options")));
  host_edit_ = new QLineEdit(QStringLiteral("127.0.0.1"), form_card);
  host_edit_->setObjectName("serverHostEdit");
  host_edit_->setPlaceholderText(QStringLiteral("127.0.0.1"));
  host_edit_->setToolTip(QStringLiteral(
      "Address the control server binds. 127.0.0.1 (loopback) is the default; "
      "0.0.0.0, a LAN address or a hostname exposes it to other machines."));
  form->addRow(QStringLiteral("Host"), host_edit_);
  host_warning_ = new QLabel(form_card);
  host_warning_->setObjectName("serverHostWarning");
  host_warning_->setWordWrap(true);
  host_warning_->setVisible(false);
  form->addRow(host_warning_);
  port_spin_ = new QSpinBox(form_card);
  port_spin_->setObjectName("serverPortSpin");
  port_spin_->setRange(1, 65535);
  port_spin_->setValue(rp::dashboard::ca::kDefaultControlPort);
  form->addRow(QStringLiteral("Port"), port_spin_);
  cap_spin_ = new QSpinBox(form_card);
  cap_spin_->setObjectName("serverCpuCapSpin");
  cap_spin_->setRange(1, 64);
  cap_spin_->setValue(2);
  form->addRow(QStringLiteral("CPU job cap (--cpu-job-cap)"), cap_spin_);
  session_combo_ = new QComboBox(form_card);
  session_combo_->setObjectName("serverSessionKindCombo");
  session_combo_->addItem(QStringLiteral("loopback"));
  session_combo_->addItem(QStringLiteral("ssh-forwarded"));
  form->addRow(QStringLiteral("Session kind (--session-kind)"), session_combo_);
  autostart_check_ = new QCheckBox(
      QStringLiteral("Start the control server when the dashboard opens"), form_card);
  autostart_check_->setObjectName("serverAutoStartCheck");
  autostart_check_->setChecked(false);
  form->addRow(QString(), autostart_check_);
  form->addRow(muted(form_card, QStringLiteral(
      "Runs python3 -m src.main serve in <repo>/control. Loopback (127.0.0.1) is the default "
      "host; the port (default 8878) is shared by every screen. The dashboard attaches to a "
      "healthy control server already on the port (its /health says \"service\": "
      "\"ca-control\") instead of launching a second one, and never stops a server it did "
      "not start.")));
  layout->addWidget(form_card);

  // --- Live log --------------------------------------------------------------
  auto* log_card = new QFrame(this);
  log_card->setObjectName("statCard");
  auto* log_layout = new QVBoxLayout(log_card);
  log_layout->addWidget(card_title(log_card, QStringLiteral("Server log (live tail)")));
  log_view_ = new QPlainTextEdit(log_card);
  log_view_->setObjectName("serverLogView");
  log_view_->setReadOnly(true);
  log_view_->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
  log_view_->setMaximumBlockCount(400);
  log_view_->setPlaceholderText(QStringLiteral(
      "Server output appears here once this dashboard starts the control server."));
  log_layout->addWidget(log_view_);
  layout->addWidget(log_card, 1);

  poll_timer_ = new QTimer(this);
  poll_timer_->setInterval(kPollMs);
  connect(poll_timer_, &QTimer::timeout, this, [this] { poll(); });
  poll_timer_->start();

  // Persist the form as the user edits it (guarded while loading).
  connect(host_edit_, &QLineEdit::editingFinished, this, [this] { persist_form(); });
  connect(host_edit_, &QLineEdit::textChanged, this, [this](const QString&) { update_host_warning(); });
  connect(port_spin_, QOverload<int>::of(&QSpinBox::valueChanged), this,
          [this](int) { persist_form(); });
  connect(cap_spin_, QOverload<int>::of(&QSpinBox::valueChanged), this,
          [this](int) { persist_form(); });
  connect(session_combo_, &QComboBox::currentTextChanged, this,
          [this](const QString&) { persist_form(); });
  connect(autostart_check_, &QCheckBox::toggled, this, [this](bool) { persist_form(); });
}

void ServerWidget::set_control(std::shared_ptr<ServerControl> control) {
  control_ = std::move(control);
  refresh_now();
}

void ServerWidget::set_context(rp::dashboard::ApiClient* api,
                               rp::dashboard::SettingsStore* settings) {
  api_ = api;
  settings_ = settings;
  reload_form();
  refresh_now();
}

ServerFormState ServerWidget::form_state() const {
  ServerFormState form;
  form.options.host = host_edit_->text().trimmed().toStdString();
  form.options.port = port_spin_->value();
  form.options.cpu_job_cap = cap_spin_->value();
  form.options.session_kind = session_combo_->currentText().toStdString();
  form.auto_start = autostart_check_->isChecked();
  return form;
}

void ServerWidget::set_form_state(const ServerFormState& form) {
  loading_form_ = true;
  host_edit_->setText(QString::fromStdString(form.options.host));
  port_spin_->setValue(form.options.port);
  cap_spin_->setValue(form.options.cpu_job_cap);
  const int idx = session_combo_->findText(QString::fromStdString(form.options.session_kind));
  session_combo_->setCurrentIndex(idx >= 0 ? idx : 0);
  autostart_check_->setChecked(form.auto_start);
  loading_form_ = false;
  update_host_warning();
}

void ServerWidget::update_host_warning() {
  const std::string host = host_edit_->text().trimmed().toStdString();
  std::string pinned;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (api_ && rp::dashboard::ca::control_url_pinned_by_env()) pinned = api_->base_url().host;
#endif
  const std::string warning = host_warning_text(host, pinned);
  host_warning_->setText(QString::fromStdString(warning));
  host_warning_->setVisible(!warning.empty());
}

void ServerWidget::reload_form() {
  if (!settings_) return;
  set_form_state(load_server_form(settings_));
}

void ServerWidget::persist_form() {
  if (loading_form_ || !settings_) return;
  save_server_form(settings_, form_state());
}

void ServerWidget::apply_endpoint_to_api(const ServerLaunchOptions& options) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  // Follow the server we just launched/attached so the shell health pill polls
  // the same endpoint. An explicit env override always wins.
  if (!api_ || rp::dashboard::ca::control_url_pinned_by_env()) return;
  // A wildcard bind (0.0.0.0, ::) is dialled on loopback.
  api_->set_base_url("http://" + url_host(connect_host_for_bind(options.host)) + ":" +
                     std::to_string(options.port));
#else
  (void)options;
#endif
}

void ServerWidget::on_start() {
  if (!control_) return;
  const ServerFormState form = form_state();
  const std::string invalid = validate_server_form(form);
  if (!invalid.empty()) {
    status_strip_->set_error(QString::fromStdString(invalid));
    return;
  }
  persist_form();
  std::string error;
  if (control_->start(form.options, &error)) {
    status_strip_->clear();
    apply_endpoint_to_api(form.options);
  } else {
    status_strip_->set_error(QString::fromStdString(error));
  }
  refresh_now();
}

void ServerWidget::on_stop() {
  if (!control_) return;
  std::string error;
  if (!control_->stop(&error)) {
    status_strip_->set_error(QString::fromStdString(error));
  } else {
    status_strip_->clear();
  }
  refresh_now();
}

void ServerWidget::on_restart() {
  if (!control_) return;
  const ServerFormState form = form_state();
  const std::string invalid = validate_server_form(form);
  if (!invalid.empty()) {
    status_strip_->set_error(QString::fromStdString(invalid));
    return;
  }
  persist_form();
  std::string error;
  if (control_->restart(&error)) {
    status_strip_->clear();
    apply_endpoint_to_api(form.options);
  } else {
    status_strip_->set_error(QString::fromStdString(error));
  }
  refresh_now();
}

void ServerWidget::refresh_now() { poll(); }

void ServerWidget::poll() {
  if (!control_) return;
  render_snapshot(control_->snapshot());
  render_log();
}

void ServerWidget::render_snapshot(const StatusSnapshot& snap) {
  state_value_->setText(QString::fromUtf8(run_state_label(snap.state)));
  endpoint_value_->setText(QString::fromStdString(snap.endpoint));
  pid_value_->setText(snap.pid > 0 ? QString::number(snap.pid) : QString::fromUtf8("\xE2\x80\x94"));
  uptime_value_->setText(QString::fromStdString(format_uptime(snap.uptime_seconds)));
  ownership_value_->setText(snap.owned ? QStringLiteral("This dashboard")
                                       : (snap.state == RunState::kRunningAttached
                                              ? QStringLiteral("External process")
                                              : QString::fromUtf8("\xE2\x80\x94")));
  detail_label_->setText(QString::fromStdString(snap.detail));

  const bool owned_running =
      snap.owned && (snap.state == RunState::kRunningOwned || snap.state == RunState::kStarting);
  start_btn_->setEnabled(snap.state == RunState::kStopped || snap.state == RunState::kCrashed ||
                         snap.state == RunState::kPortBusy);
  stop_btn_->setEnabled(owned_running);
  restart_btn_->setEnabled(snap.state == RunState::kRunningOwned || snap.state == RunState::kCrashed ||
                           snap.state == RunState::kStopped || snap.state == RunState::kPortBusy);
}

void ServerWidget::render_log() {
  const std::vector<std::string> tail = control_->log_tail(kLogTailLines);
  const std::string last = tail.empty() ? std::string() : tail.back();
  if (static_cast<int>(tail.size()) == rendered_log_count_ && last == rendered_log_last_) {
    return;
  }
  rendered_log_count_ = static_cast<int>(tail.size());
  rendered_log_last_ = last;
  QString text;
  for (const auto& line : tail) {
    text += QString::fromStdString(line) + "\n";
  }
  log_view_->setPlainText(text);
  log_view_->verticalScrollBar()->setValue(log_view_->verticalScrollBar()->maximum());
}

ServerScreen::ServerScreen(QWidget* parent, std::shared_ptr<ServerControl> control) {
  widget_ = new ServerWidget(parent);
  widget_->set_control(std::move(control));
}

rp::dashboard::ScreenDescriptor ServerScreen::descriptor() const {
  return {"server", "Server", "Command & Telemetry",
          "Start, stop and attach the control server: health, PID, uptime, live log"};
}

void ServerScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_context(ctx.api, ctx.settings);
}

void ServerScreen::on_activated(const rp::dashboard::NavigationRequest&) {
  widget_->reload_form();
  widget_->refresh_now();
}

std::vector<rp::dashboard::ScreenCommand> ServerScreen::commands() {
  std::vector<rp::dashboard::ScreenCommand> out;
  out.push_back({"server.start", "Start control server", "Server", "",
                 "server launch spawn control",
                 [w = widget_]() { w->start_button()->click(); }});
  out.push_back({"server.stop", "Stop control server", "Server", "",
                 "server halt shutdown control",
                 [w = widget_]() { w->stop_button()->click(); }});
  out.push_back({"server.restart", "Restart control server", "Server", "",
                 "server relaunch control",
                 [w = widget_]() { w->restart_button()->click(); }});
  return out;
}

}  // namespace rp::dashboard::server
