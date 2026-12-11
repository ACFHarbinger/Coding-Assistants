// ca-settings: the tab base and the small tabs (General, Workspace & sessions, Memory &
// storage, Diagnostics).

#include <QClipboard>
#include <QDateTime>
#include <QGridLayout>
#include <QGuiApplication>
#include <QScrollArea>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::describe_failure;
using ca_overview_ops::is_not_available;
using ca_overview_ops::set_label_tone;

// ---- Base ------------------------------------------------------------------------------------

SettingsTabBase::SettingsTabBase(CaTransport* transport, QWidget* parent)
    : QWidget(parent), transport_(transport) {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  page_widget_ = new QWidget(scroll);
  page_ = new QVBoxLayout(page_widget_);
  notice_ = new QLabel(page_widget_);
  notice_->setObjectName("caSettingsNotice");
  notice_->setWordWrap(true);
  notice_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  notice_->hide();
  page_->addWidget(notice_);
  scroll->setWidget(page_widget_);
  outer->addWidget(scroll);
}

std::string SettingsTabBase::notice_text() const {
  return notice_->isHidden() ? std::string() : notice_->text().toStdString();
}

void SettingsTabBase::set_notice(const std::string& text, Tone tone) {
  notice_->setText(qs(text));
  notice_->setVisible(!text.empty());
  notice_tone_ = text.empty() ? Tone::kNormal : tone;
  set_label_tone(notice_, notice_tone_);
}

bool SettingsTabBase::fail(const CaReply& reply, const std::string& what) {
  set_notice(describe_failure(reply, what), is_not_available(reply) ? Tone::kMuted : Tone::kError);
  if (is_forbidden(reply)) {
    emit forbidden(qs(forbidden_banner(reply)));
    return true;
  }
  return false;
}

void SettingsTabBase::load(const std::string& path, const std::string& what, OkFn ok) {
  const int generation = generation_;
  transport_->send("GET", path, {}, [this, generation, what, ok = std::move(ok)](const CaReply& reply) {
    if (generation != generation_) return;  // a newer refresh() owns the screen
    if (!reply.ok()) {
      fail(reply, what);
      return;
    }
    ok(reply.body);
  });
}

void SettingsTabBase::write(const Request& request, const std::string& what, OkFn ok) {
  transport_->send(request.verb, request.path, request.body,
                   [this, what, ok = std::move(ok)](const CaReply& reply) {
                     if (!reply.ok()) {
                       fail(reply, what);
                       return;
                     }
                     if (ok) ok(reply.body);
                     emit changed();
                   });
}

// ---- General ---------------------------------------------------------------------------------

GeneralTab::GeneralTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QVBoxLayout* card_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QString(), &card_layout));
  auto* row = add_field(card_layout, page_widget(), QStringLiteral("Default workspace"),
                        QStringLiteral("Which workspace opens on launch when Orchestrate is not restoring the "
                                       "last session. Global only: there is no per-workspace override of this."));
  edit_ = new QLineEdit(page_widget());
  edit_->setObjectName("caSettingsDefaultWorkspace");
  edit_->setPlaceholderText(QStringLiteral("/path/to/workspace"));
  row->addWidget(edit_, 1);
  use_current_ = new QPushButton(QStringLiteral("Use current workspace"), page_widget());
  connect(use_current_, &QPushButton::clicked, this, [this] { edit_->setText(qs(scope_.root)); });
  row->addWidget(use_current_);
  auto* save_btn = new QPushButton(QStringLiteral("Save"), page_widget());
  connect(save_btn, &QPushButton::clicked, this, [this] { save(); });
  row->addWidget(save_btn);
  clear_ = new QPushButton(QStringLiteral("Clear"), page_widget());
  connect(clear_, &QPushButton::clicked, this, [this] { clear(); });
  row->addWidget(clear_);
  page()->addStretch(1);
}

void GeneralTab::refresh() {
  ++generation_;
  set_notice({});
  use_current_->setEnabled(!scope_.root.empty());
  load(effective_path({}), "Settings", [this](const std::string& body) {
    EffectiveSettings effective;
    parse_effective(body, effective);
    edit_->setText(qs(effective.default_workspace));
    clear_->setEnabled(!effective.default_workspace.empty());
  });
}

void GeneralTab::save() {
  write(set_default_workspace(edit_->text().trimmed().toStdString()), "Saving the default workspace",
        [this](const std::string&) {
          refresh();
          set_notice("Default workspace saved.", Tone::kOk);
        });
}

void GeneralTab::clear() {
  write(set_default_workspace({}), "Clearing the default workspace", [this](const std::string&) {
    refresh();
    set_notice("Default workspace cleared.", Tone::kOk);
  });
}

// ---- Workspace & sessions ------------------------------------------------------------------------

WorkspaceTab::WorkspaceTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  scope_label_ = muted_label(page_widget(), QString());
  page()->addWidget(scope_label_);
  QVBoxLayout* card_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QString(), &card_layout));
  auto* row = add_field(card_layout, page_widget(), QStringLiteral("Default chat / session"),
                        QStringLiteral("Which Chat & Memory session this scope opens by default."), &pill_);
  edit_ = new QLineEdit(page_widget());
  edit_->setObjectName("caSettingsDefaultSession");
  edit_->setPlaceholderText(QStringLiteral("session id"));
  row->addWidget(edit_, 1);
  auto* save_btn = new QPushButton(QStringLiteral("Save"), page_widget());
  connect(save_btn, &QPushButton::clicked, this, [this] { save(); });
  row->addWidget(save_btn);
  clear_ = new QPushButton(QStringLiteral("Clear"), page_widget());
  connect(clear_, &QPushButton::clicked, this, [this] {
    write(set_default_session(scope_.target(), {}), "Clearing the default session", [this](const std::string&) {
      refresh();
      set_notice("Default session cleared.", Tone::kOk);
    });
  });
  row->addWidget(clear_);
  reset_ = new QPushButton(QStringLiteral("Reset to Global"), page_widget());
  connect(reset_, &QPushButton::clicked, this, [this] {
    write(reset_field(scope_.target(), "default_session"), "Resetting the default session",
          [this](const std::string&) { refresh(); });
  });
  row->addWidget(reset_);
  page()->addStretch(1);
}

void WorkspaceTab::refresh() {
  ++generation_;
  set_notice({});
  scope_label_->setText(scope_.workspace
                            ? QStringLiteral("Scope: this workspace (%1). Values here override the global default.")
                                  .arg(qs(shorten_path(scope_.root)))
                            : QStringLiteral("Scope: global defaults. Choose a workspace above to set its override."));
  load(effective_path(scope_.target()), "Settings", [this](const std::string& body) {
    EffectiveSettings effective;
    parse_effective(body, effective);
    show(effective);
  });
}

void WorkspaceTab::show(const EffectiveSettings& effective) {
  edit_->setText(qs(effective.default_session));
  set_status_pill(pill_, effective.default_session_status, scope_.workspace);
  clear_->setEnabled(!effective.default_session.empty());
  reset_->setVisible(scope_.workspace && effective.default_session_status == "override");
}

void WorkspaceTab::save() {
  write(set_default_session(scope_.target(), edit_->text().trimmed().toStdString()), "Saving the default session",
        [this](const std::string&) {
          refresh();
          set_notice("Default session saved.", Tone::kOk);
        });
}

// ---- Memory & storage ----------------------------------------------------------------------------

MemoryTab::MemoryTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QVBoxLayout* card_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QString(), &card_layout));
  auto* row = add_field(card_layout, page_widget(), QStringLiteral("Retained settings backups (1-20)"),
                        QStringLiteral("How many timestamped last-known-good copies of settings.toml to keep."),
                        &pill_);
  spin_ = new QSpinBox(page_widget());
  spin_->setObjectName("caSettingsBackupRetention");
  spin_->setRange(1, 20);
  spin_->setMinimumWidth(96);
  row->addWidget(spin_);
  auto* save_btn = new QPushButton(QStringLiteral("Save"), page_widget());
  connect(save_btn, &QPushButton::clicked, this, [this] { save(); });
  row->addWidget(save_btn);
  reset_ = new QPushButton(QStringLiteral("Reset to Global"), page_widget());
  connect(reset_, &QPushButton::clicked, this, [this] {
    write(reset_field(scope_.target(), "backup_retention"), "Resetting backup retention",
          [this](const std::string&) { refresh(); });
  });
  row->addWidget(reset_);
  row->addStretch(1);
  page()->addWidget(muted_label(page_widget(), QStringLiteral(
      "Transcript and memory retention (days) is on the Orchestration tab; the purges are in the Danger zone.")));
  page()->addStretch(1);
}

void MemoryTab::refresh() {
  ++generation_;
  set_notice({});
  load(effective_path(scope_.target()), "Settings", [this](const std::string& body) {
    EffectiveSettings effective;
    parse_effective(body, effective);
    spin_->setValue(static_cast<int>(effective.backup_retention));
    set_status_pill(pill_, effective.backup_retention_status, scope_.workspace);
    reset_->setVisible(scope_.workspace && effective.backup_retention_status == "override");
  });
}

void MemoryTab::save() {
  write(update_backup_retention(scope_.target(), spin_->value()), "Saving backup retention",
        [this](const std::string&) {
          refresh();
          set_notice("Backup retention saved.", Tone::kOk);
        });
}

// ---- Diagnostics ---------------------------------------------------------------------------------

DiagnosticsTab::DiagnosticsTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  clock_ = [] { return QDateTime::currentDateTimeUtc().toString(Qt::ISODateWithMs).toStdString(); };
  QVBoxLayout* health_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QStringLiteral("Configuration health"), &health_layout));
  auto* grid = new QGridLayout();
  grid->setColumnStretch(1, 1);
  status_ = add_grid_value(grid, page_widget(), 0, QStringLiteral("Settings store status:"));
  status_->setObjectName("caSettingsStoreStatus");
  schema_ = add_grid_value(grid, page_widget(), 1, QStringLiteral("Schema version:"));
  workspace_ = add_grid_value(grid, page_widget(), 2, QStringLiteral("Active workspace:"));
  profiles_ = add_grid_value(grid, page_widget(), 3, QStringLiteral("Registered provider profiles:"));
  health_layout->addLayout(grid);

  QVBoxLayout* level_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QString(), &level_layout));
  auto* row = add_field(level_layout, page_widget(), QStringLiteral("Diagnostics log level"),
                        QStringLiteral("Included in the exported snapshot as the requested diagnostic verbosity. "
                                       "Runtime logging configuration is not persisted yet."));
  log_level_ = new QComboBox(page_widget());
  log_level_->setObjectName("caSettingsLogLevel");
  log_level_->addItem(QStringLiteral("Error only"), QStringLiteral("error"));
  log_level_->addItem(QStringLiteral("Warn + Error"), QStringLiteral("warn"));
  log_level_->addItem(QStringLiteral("Info (Default)"), QStringLiteral("info"));
  log_level_->addItem(QStringLiteral("Debug (Verbose)"), QStringLiteral("debug"));
  log_level_->setCurrentIndex(2);
  connect(log_level_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) { render(); });
  row->addWidget(log_level_);
  row->addStretch(1);

  QVBoxLayout* export_layout = nullptr;
  page()->addWidget(make_card(page_widget(), QStringLiteral("Redacted diagnostics export"), &export_layout));
  export_layout->addWidget(muted_label(page_widget(), QStringLiteral(
      "A sanitized snapshot of current settings and health. Secrets, credentials and absolute paths are "
      "left out; the workspace is named by its last path segment only.")));
  auto* copy_row = new QHBoxLayout();
  auto* copy_btn = new QPushButton(QStringLiteral("Copy redacted diagnostics"), page_widget());
  copy_btn->setObjectName("caSettingsCopyDiagnostics");
  connect(copy_btn, &QPushButton::clicked, this, [this] { copy_payload(); });
  copy_row->addWidget(copy_btn);
  copy_row->addStretch(1);
  export_layout->addLayout(copy_row);
  payload_ = new QPlainTextEdit(page_widget());
  payload_->setObjectName("caSettingsDiagnosticsPayload");
  payload_->setReadOnly(true);
  payload_->setMinimumHeight(260);
  QFont mono = payload_->font();
  mono.setFamily(QStringLiteral("monospace"));
  mono.setStyleHint(QFont::Monospace);
  payload_->setFont(mono);
  export_layout->addWidget(payload_);
  page()->addStretch(1);
}

void DiagnosticsTab::refresh() {
  ++generation_;
  set_notice({});
  have_effective_ = false;
  load(kLoadStatusPath, "Settings load status", [this](const std::string& body) {
    parse_load_status(body, load_);
    render();
  });
  load(effective_path(scope_.target()), "Settings", [this](const std::string& body) {
    have_effective_ = parse_effective(body, effective_);
    render();
  });
}

void DiagnosticsTab::render() {
  const bool degraded = load_status_degraded(load_);
  status_->setText(load_.status.empty() ? QStringLiteral("-") : qs(load_.status).toUpper());
  set_label_tone(status_, load_.status.empty() ? Tone::kNormal : degraded ? Tone::kError : Tone::kOk);
  if (!have_effective_) {
    payload_->setPlainText(QString());
    return;
  }
  schema_->setText(QStringLiteral("v%1").arg(effective_.schema_version));
  workspace_->setText(scope_.root.empty() ? QStringLiteral("(Global scope)") : qs(shorten_path(scope_.root, 32)));
  profiles_->setText(QStringLiteral("%1 profiles").arg(effective_.profiles.size()));
  payload_->setPlainText(qs(diagnostics_payload(effective_, load_, scope_.root,
                                                log_level_->currentData().toString().toStdString(), clock_())));
}

void DiagnosticsTab::copy_payload() {
  render();
  if (auto* clipboard = QGuiApplication::clipboard()) {
    clipboard->setText(payload_->toPlainText());
    set_notice("Copied the redacted diagnostics to the clipboard.", Tone::kOk);
  } else {
    set_notice("Clipboard access is unavailable. Select the redacted snapshot below to copy it manually.",
               Tone::kError);
  }
}

}  // namespace rp::dashboard::ca_settings
