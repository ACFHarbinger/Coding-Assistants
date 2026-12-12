// ca-settings Credentials tab (CredentialsTab.tsx, ConnectedAccountsSection.tsx) over
// /ca/settings/credentials. Values are write-only: each secret field is a password box whose
// text goes into one request body and is then cleared; nothing reads a stored value back
// (control never returns one), and no notice, tooltip or log line carries it.

#include <QFrame>
#include <QGridLayout>

#include <algorithm>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::cell;
using ca_overview_ops::describe_failure;
using ca_overview_ops::fit_columns;
using ca_overview_ops::make_table;
using ca_overview_ops::set_item_tone;
using ca_overview_ops::set_label_tone;

namespace {

std::string connection_text(const std::string& kind) {
  if (kind == "vendor_cli_login") return "vendor CLI login";
  if (kind == "oauth_device") return "OAuth device";
  return kind;
}

}  // namespace

CredentialsTab::CredentialsTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QWidget* pw = page_widget();
  page()->addWidget(muted_label(pw, QStringLiteral(
      "Credentials are stored in the system keychain (or the encrypted vault) and are never written to disk as "
      "plain text, logged, or sent back to this screen. A value entered here replaces or supplements the "
      "environment variable; control prefers the stored entry when both are present.")));

  QVBoxLayout* accounts = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Connected accounts"), &accounts));
  accounts->addWidget(muted_label(pw, QStringLiteral(
      "Link external vendor accounts. This records the association only: sign-in stays with the vendor's own "
      "CLI or device flow, and tokens are never shown here.")));
  accounts_table_ = make_table(pw, {QStringLiteral("Account"), QStringLiteral("Connection"), QStringLiteral("Status"),
                                    QStringLiteral("Label"), QStringLiteral("Linked")},
                               "caSettingsAccounts");
  accounts->addWidget(accounts_table_);
  auto* account_row = new QHBoxLayout();
  account_row->addWidget(new QLabel(QStringLiteral("Label (optional):"), pw));
  account_label_ = new QLineEdit(pw);
  account_label_->setObjectName("caSettingsAccountLabel");
  account_label_->setPlaceholderText(QStringLiteral("e.g. user@example.com"));
  account_row->addWidget(account_label_, 1);
  auto* link_btn = new QPushButton(QStringLiteral("Connect selected"), pw);
  connect(link_btn, &QPushButton::clicked, this, [this] { link_selected_account(); });
  account_row->addWidget(link_btn);
  auto* unlink_btn = new QPushButton(QStringLiteral("Disconnect selected"), pw);
  connect(unlink_btn, &QPushButton::clicked, this, [this] { unlink_selected_account(); });
  account_row->addWidget(unlink_btn);
  accounts->addLayout(account_row);

  fields_box_ = new QWidget(pw);
  fields_layout_ = new QVBoxLayout(fields_box_);
  fields_layout_->setContentsMargins(0, 0, 0, 0);
  page()->addWidget(fields_box_);
  page()->addStretch(1);
}

void CredentialsTab::refresh() {
  ++generation_;
  set_notice({});
  load(kAccountsPath, "Connected accounts", [this](const std::string& body) {
    parse_linked_accounts(body, accounts_);
    show_accounts();
  });
  load(kCredentialFieldsPath, "Credential fields", [this](const std::string& body) {
    parse_credential_fields(body, fields_);
    build_fields(fields_);
    for (const auto& f : fields_) {
      if (f.secret) load_status(f.id);
    }
  });
}

void CredentialsTab::build_fields(const std::vector<CredentialField>& fields) {
  for (auto* old : fields_box_->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly)) {
    old->hide();
    old->deleteLater();
  }
  rows_.clear();
  for (const auto& group : group_credential_fields(fields)) {
    auto* title = card_title(fields_box_, qs(group.label).toUpper());
    title->setObjectName("statCaption");
    fields_layout_->addWidget(title);
    for (const auto& f : group.fields) {
      auto* frame = new QFrame(fields_box_);
      frame->setObjectName("statCard");
      frame->setFrameShape(QFrame::StyledPanel);
      auto* layout = new QVBoxLayout(frame);
      auto* head = new QHBoxLayout();
      head->addWidget(card_title(frame, qs(f.display_name)));
      Row row;
      if (f.secret) {
        row.source = make_pill(frame);
        row.source->setText(QStringLiteral("..."));
        set_pill_tone(row.source, "muted");
        row.source->show();
        head->addWidget(row.source);
      }
      head->addStretch(1);
      row.updated = muted_label(frame, QString());
      row.updated->setWordWrap(false);
      head->addWidget(row.updated);
      layout->addLayout(head);
      if (!f.notes.empty()) layout->addWidget(muted_label(frame, qs(f.notes)));
      if (!f.docs_url.empty()) {
        auto* docs = muted_label(frame, qs("Docs: " + f.docs_url));
        docs->setTextInteractionFlags(Qt::TextSelectableByMouse);
        layout->addWidget(docs);
      }
      if (!f.env_var.empty()) {
        row.env = muted_label(frame, QStringLiteral("Environment fallback: %1").arg(qs(f.env_var)));
        layout->addWidget(row.env);
      }
      if (f.secret) {
        auto* input = new QHBoxLayout();
        row.value = new QLineEdit(frame);
        row.value->setObjectName(qs("caSettingsCredential-" + f.id));
        row.value->setEchoMode(QLineEdit::Password);
        row.value->setPlaceholderText(QStringLiteral("Paste credential..."));
        row.value->setClearButtonEnabled(false);
        row.value->setContextMenuPolicy(Qt::NoContextMenu);  // no copy out of the box
        input->addWidget(row.value, 1);
        row.save = new QPushButton(QStringLiteral("Save"), frame);
        row.save->setEnabled(false);
        const std::string id = f.id;
        connect(row.value, &QLineEdit::textChanged, row.save,
                [save = row.save](const QString& text) { save->setEnabled(!text.trimmed().isEmpty()); });
        connect(row.value, &QLineEdit::returnPressed, this, [this, id] { set_credential(id); });
        connect(row.save, &QPushButton::clicked, this, [this, id] { set_credential(id); });
        input->addWidget(row.save);
        row.clear = new QPushButton(QStringLiteral("Clear"), frame);
        row.clear->hide();
        connect(row.clear, &QPushButton::clicked, this, [this, id] { clear_credential(id); });
        input->addWidget(row.clear);
        layout->addLayout(input);
      } else {
        layout->addWidget(muted_label(frame, QStringLiteral("Configuration field, not a credential: set it in "
                                                            "settings.toml or its environment variable.")));
      }
      row.error = new QLabel(frame);
      row.error->setWordWrap(true);
      row.error->hide();
      layout->addWidget(row.error);
      fields_layout_->addWidget(frame);
      rows_[f.id] = row;
    }
  }
}

void CredentialsTab::load_status(const std::string& field_id) {
  load(credential_status_path(field_id), "Credential status", [this, field_id](const std::string& body) {
    SecretStatus status;
    if (parse_secret_status(body, status)) show_status(field_id, status);
  });
}

void CredentialsTab::show_status(const std::string& field_id, const SecretStatus& status) {
  const auto it = rows_.find(field_id);
  if (it == rows_.end()) return;
  Row& row = it->second;
  const std::string label = secret_source_label(status);
  if (row.source) {
    row.source->setText(qs(label));
    const Tone tone = secret_source_tone(status);
    set_pill_tone(row.source, tone == Tone::kOk ? "ok" : tone == Tone::kWarn ? "warn" : "muted");
    row.source->setToolTip(status.is_set ? qs("Stored in: " + label) : QStringLiteral("No credential stored"));
  }
  row.updated->setText(qs(format_updated_at(status.updated_at)));
  if (row.env) {
    const auto spec = std::find_if(fields_.begin(), fields_.end(), [&](const auto& f) { return f.id == field_id; });
    if (spec != fields_.end()) {
      row.env->setText(qs("Environment fallback: " + spec->env_var +
                          (status.is_set && status.source == "env_var"
                               ? " (active: no stored entry; save one above to keep it in the keychain)"
                               : "")));
    }
  }
  if (row.value) {
    row.value->setPlaceholderText(status.is_set ? QStringLiteral("Replace stored credential...")
                                                : QStringLiteral("Paste credential..."));
  }
  if (row.save) row.save->setText(status.is_set ? QStringLiteral("Update") : QStringLiteral("Save"));
  if (row.clear) row.clear->setVisible(status.is_set && status.source != "env_var");
}

void CredentialsTab::set_credential(const std::string& field_id) {
  const auto it = rows_.find(field_id);
  if (it == rows_.end() || !it->second.value) return;
  Row& row = it->second;
  if (row.value->text().trimmed().isEmpty()) return;
  row.error->hide();
  row.save->setEnabled(false);
  row.value->setEnabled(false);
  const Request request = credential_set(field_id, row.value->text().toStdString());
  transport_->send(request.verb, request.path, request.body, [this, field_id](const CaReply& reply) {
    const auto found = rows_.find(field_id);
    if (found == rows_.end()) return;
    Row& r = found->second;
    r.value->setEnabled(true);
    if (!reply.ok()) {
      r.save->setEnabled(!r.value->text().trimmed().isEmpty());
      r.error->setText(qs(describe_failure(reply, "Saving the credential")));
      set_label_tone(r.error, Tone::kError);
      r.error->show();
      if (is_forbidden(reply)) emit forbidden(qs(forbidden_banner(reply)));
      return;
    }
    r.value->clear();  // never keep the value once control has it
    SecretStatus status;
    if (parse_secret_status(reply.body, status)) show_status(field_id, status);
    set_notice("Credential saved.", Tone::kOk);
    emit changed();
  });
}

void CredentialsTab::clear_credential(const std::string& field_id) {
  const auto it = rows_.find(field_id);
  if (it == rows_.end()) return;
  it->second.error->hide();
  const Request request = credential_clear(field_id);
  transport_->send(request.verb, request.path, request.body, [this, field_id](const CaReply& reply) {
    const auto found = rows_.find(field_id);
    if (found == rows_.end()) return;
    if (!reply.ok()) {
      found->second.error->setText(qs(describe_failure(reply, "Clearing the credential")));
      set_label_tone(found->second.error, Tone::kError);
      found->second.error->show();
      if (is_forbidden(reply)) emit forbidden(qs(forbidden_banner(reply)));
      return;
    }
    SecretStatus status;
    if (parse_secret_status(reply.body, status)) show_status(field_id, status);
    set_notice("Credential cleared.", Tone::kOk);
    emit changed();
  });
}

void CredentialsTab::show_accounts() {
  accounts_table_->setRowCount(static_cast<int>(accounts_.size()));
  for (size_t i = 0; i < accounts_.size(); ++i) {
    const auto& a = accounts_[i];
    const int r = static_cast<int>(i);
    auto* name = cell(account_display_name(a.provider));
    name->setData(Qt::UserRole, qs(a.provider));
    accounts_table_->setItem(r, 0, name);
    accounts_table_->setItem(r, 1, cell(connection_text(a.connection_kind)));
    auto* status = cell(a.is_linked ? "linked (" + a.source + ")" : "not linked");
    set_item_tone(status, this, a.is_linked ? Tone::kOk : Tone::kMuted);
    accounts_table_->setItem(r, 2, status);
    accounts_table_->setItem(r, 3, cell(a.external_label.empty() ? "-" : a.external_label));
    const std::string linked = format_updated_at(a.linked_at);
    accounts_table_->setItem(r, 4, cell(linked.empty() ? "-" : linked.substr(std::string("Last saved ").size())));
  }
  fit_columns(accounts_table_);
  fit_rows(accounts_table_, 10);
}

void CredentialsTab::link_selected_account() {
  const int row = accounts_table_->currentRow();
  if (row < 0 || !accounts_table_->item(row, 0)) {
    set_notice("Select an account to connect.", Tone::kWarn);
    return;
  }
  const std::string provider = accounts_table_->item(row, 0)->data(Qt::UserRole).toString().toStdString();
  write(link_account(provider, account_label_->text().toStdString()), "Connecting " + provider,
        [this, provider](const std::string&) {
          account_label_->clear();
          refresh();
          set_notice("Connected " + account_display_name(provider) + ".", Tone::kOk);
        });
}

void CredentialsTab::unlink_selected_account() {
  const int row = accounts_table_->currentRow();
  if (row < 0 || !accounts_table_->item(row, 0)) {
    set_notice("Select an account to disconnect.", Tone::kWarn);
    return;
  }
  const std::string provider = accounts_table_->item(row, 0)->data(Qt::UserRole).toString().toStdString();
  write(unlink_account(provider), "Disconnecting " + provider, [this, provider](const std::string&) {
    refresh();
    set_notice("Disconnected " + account_display_name(provider) + ".", Tone::kOk);
  });
}

QLineEdit* CredentialsTab::value_edit(const std::string& field_id) const {
  const auto it = rows_.find(field_id);
  return it == rows_.end() ? nullptr : it->second.value;
}

QPushButton* CredentialsTab::source_pill(const std::string& field_id) const {
  const auto it = rows_.find(field_id);
  return it == rows_.end() ? nullptr : it->second.source;
}

QPushButton* CredentialsTab::save_button(const std::string& field_id) const {
  const auto it = rows_.find(field_id);
  return it == rows_.end() ? nullptr : it->second.save;
}

QPushButton* CredentialsTab::clear_button(const std::string& field_id) const {
  const auto it = rows_.find(field_id);
  return it == rows_.end() ? nullptr : it->second.clear;
}

}  // namespace rp::dashboard::ca_settings
