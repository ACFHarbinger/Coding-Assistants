// ca-settings Sync tab (SyncTab.tsx) over /ca/sync: the owner-started cloud Drive status, a
// dry-run preview, and the start / retry / cancel actions. The conflicts, devices and
// tombstones sub-sections of the React tab are not here.

#include <QGridLayout>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::set_label_tone;

SyncTab::SyncTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QWidget* pw = page_widget();
  QVBoxLayout* card = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Cloud sync (Google Drive)"), &card));
  card->addWidget(muted_label(pw, QStringLiteral(
      "Sync is owner-started: nothing leaves this machine until you press a button below. A preview is a dry "
      "run that reads the replica and changes nothing.")));
  auto* grid = new QGridLayout();
  grid->setColumnStretch(1, 1);
  account_ = add_grid_value(grid, pw, 0, QStringLiteral("Account:"));
  account_->setObjectName("caSettingsSyncAccount");
  schema_ = add_grid_value(grid, pw, 1, QStringLiteral("Schema (local / replica):"));
  base_ = add_grid_value(grid, pw, 2, QStringLiteral("Last verified base:"));
  counts_ = add_grid_value(grid, pw, 3, QStringLiteral("Categories:"));
  counts_->setObjectName("caSettingsSyncCounts");
  lock_ = add_grid_value(grid, pw, 4, QStringLiteral("Sync lock:"));
  lock_->setObjectName("caSettingsSyncLock");
  card->addLayout(grid);
  schema_warning_ = new QLabel(pw);
  schema_warning_->setWordWrap(true);
  schema_warning_->hide();
  card->addWidget(schema_warning_);
  warnings_ = new QLabel(pw);
  warnings_->setObjectName("caSettingsSyncWarnings");
  warnings_->setWordWrap(true);
  warnings_->hide();
  card->addWidget(warnings_);

  auto* actions = new QHBoxLayout();
  auto add = [&](const QString& text, const char* name, std::function<void()> fn) {
    auto* btn = new QPushButton(text, pw);
    btn->setObjectName(QString::fromLatin1(name));
    connect(btn, &QPushButton::clicked, this, [fn = std::move(fn)] { fn(); });
    actions->addWidget(btn);
  };
  add(QStringLiteral("Preview"), "caSettingsSyncPreview", [this] { preview(); });
  add(QStringLiteral("Push to Drive"), "caSettingsSyncUp", [this] { start("up"); });
  add(QStringLiteral("Pull from Drive"), "caSettingsSyncDown", [this] { start("down"); });
  add(QStringLiteral("Sync both ways"), "caSettingsSyncBoth", [this] { start("sync"); });
  actions->addSpacing(16);
  add(QStringLiteral("Retry"), "caSettingsSyncRetry", [this] { retry(); });
  add(QStringLiteral("Cancel"), "caSettingsSyncCancel", [this] { cancel(); });
  actions->addStretch(1);
  card->addLayout(actions);
  page()->addStretch(1);
}

void SyncTab::refresh() {
  ++generation_;
  set_notice({});
  warnings_->hide();
  load(kSyncStatusPath, "Sync status", [this](const std::string& body) {
    SyncPlan plan;
    if (parse_sync_plan(body, plan)) show_plan(plan);
  });
}

void SyncTab::show_plan(const SyncPlan& plan) {
  account_->setText(plan.account_connected
                        ? qs("connected" + (plan.provider.empty() ? std::string() : " (" + plan.provider + ")"))
                        : QStringLiteral("not connected: connect a Google account under Credentials first"));
  set_label_tone(account_, plan.account_connected ? Tone::kOk : Tone::kWarn);
  schema_->setText(qs((plan.local_schema.empty() ? "-" : plan.local_schema) + " / " +
                      (plan.replica_schema.empty() ? "-" : plan.replica_schema)));
  base_->setText(plan.last_verified_base.empty() ? QStringLiteral("never") : qs(plan.last_verified_base));
  counts_->setText(qs(sync_counts_text(plan)));
  lock_->setText(plan.lock_held ? QStringLiteral("held: a sync is running") : QStringLiteral("free"));
  set_label_tone(lock_, plan.lock_held ? Tone::kWarn : Tone::kNormal);
  schema_warning_->setText(qs(plan.schema_warning));
  schema_warning_->setVisible(!plan.schema_warning.empty());
  set_label_tone(schema_warning_, Tone::kWarn);
  if (!plan.errors.empty()) {
    std::string text;
    for (const auto& e : plan.errors) text += (text.empty() ? "" : "\n") + e;
    set_notice(text, Tone::kError);
  }
}

void SyncTab::show_session(const std::string& body) {
  SyncPlan plan;
  if (parse_sync_plan(body, plan)) show_plan(plan);
  const auto warnings = sync_warnings(body);
  std::string text;
  for (const auto& w : warnings) text += (text.empty() ? "" : "\n") + w;
  warnings_->setText(qs(text));
  warnings_->setVisible(!text.empty());
  set_label_tone(warnings_, Tone::kWarn);
}

void SyncTab::preview() {
  load(kSyncPreviewPath, "The sync preview", [this](const std::string& body) {
    SyncPlan plan;
    if (parse_sync_plan(body, plan)) show_plan(plan);
    set_notice("Preview loaded: nothing was changed.", Tone::kOk);
  });
}

void SyncTab::start(const std::string& action) {
  write(sync_start(action), "Starting the sync", [this](const std::string& body) {
    show_session(body);
    set_notice("Sync started.", Tone::kOk);
  });
}

void SyncTab::retry() {
  write(sync_retry(), "Retrying the sync", [this](const std::string& body) {
    show_session(body);
    set_notice("Sync retried.", Tone::kOk);
  });
}

void SyncTab::cancel() {
  write(sync_cancel(), "Cancelling the sync", [this](const std::string& body) {
    show_session(body);
    set_notice("Sync cancelled.", Tone::kOk);
  });
}

}  // namespace rp::dashboard::ca_settings
