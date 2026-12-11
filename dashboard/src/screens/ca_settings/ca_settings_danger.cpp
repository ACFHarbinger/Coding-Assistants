// ca-settings Danger zone (DangerTab.tsx, DangerConfirmBox.tsx): reset the workspace's
// overrides, purge its transcript, memories or both (/ca/settings/danger/*), or delete a
// provider profile. Every action waits behind a typed confirmation: the confirm button stays
// off until the typed text (trimmed) is the workspace's last path segment or the profile name,
// Cancel has the focus, and cancelling sends nothing.

#include <QFrame>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::describe_failure;
using ca_overview_ops::set_label_tone;

DangerTab::DangerTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QWidget* pw = page_widget();
  auto* caution = new QLabel(QStringLiteral(
      "<b>Caution: destructive operations.</b> Red sections are irreversible: purged transcripts and memories "
      "are hard-deleted and cannot be recovered. Amber sections are recoverable. Every action needs its target's "
      "name typed before it runs and writes an audit event when it is done; cancelling never changes data. "
      "Wakes and harness registrations are never touched by workspace purges."),
      pw);
  caution->setObjectName("caSettingsDangerCaution");
  caution->setWordWrap(true);
  set_label_tone(caution, Tone::kError);
  page()->addWidget(caution);
  result_ = new QLabel(pw);
  result_->setObjectName("caSettingsDangerResult");
  result_->setWordWrap(true);
  result_->hide();
  page()->addWidget(result_);

  for (const auto& action : danger_actions()) {
    QVBoxLayout* layout = nullptr;
    auto* card = make_card(pw, QString(), &layout);
    Section section;
    auto* head = new QHBoxLayout();
    auto* title = card_title(card, qs(action.title));
    set_label_tone(title, action.red ? Tone::kError : Tone::kWarn);
    head->addWidget(title);
    head->addStretch(1);
    section.action = make_tone_button(card, qs(action.action_label), action.red);
    section.action->setObjectName("statusPill");
    section.action->setProperty("caSettingsDanger", qs(action.id));
    const std::string id = action.id;
    connect(section.action, &QPushButton::clicked, this, [this, id] { start_confirm(id); });
    head->addWidget(section.action);
    layout->addLayout(head);
    section.description = muted_label(card, QString());
    layout->addWidget(section.description);

    if (action.id == "delete_profile") {
      auto* pick = new QHBoxLayout();
      pick->addWidget(new QLabel(QStringLiteral("Profile:"), card));
      profile_box_ = new QComboBox(card);
      profile_box_->setObjectName("caSettingsDangerProfile");
      profile_box_->setMinimumContentsLength(16);
      connect(profile_box_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) {
        if (confirming_ == "delete_profile") cancel_confirm();
        update_sections();
      });
      pick->addWidget(profile_box_);
      pick->addStretch(1);
      layout->addLayout(pick);
    }

    section.box = new QFrame(card);
    section.box->setObjectName("statCard");
    auto* box_layout = new QVBoxLayout(section.box);
    section.prompt = new QLabel(section.box);
    section.prompt->setWordWrap(true);
    QFont f = section.prompt->font();
    f.setBold(true);
    section.prompt->setFont(f);
    set_label_tone(section.prompt, action.red ? Tone::kError : Tone::kWarn);
    box_layout->addWidget(section.prompt);
    section.edit = new QLineEdit(section.box);
    section.edit->setObjectName(qs("caSettingsConfirm-" + action.id));
    box_layout->addWidget(section.edit);
    auto* buttons = new QHBoxLayout();
    buttons->addStretch(1);
    section.cancel = new QPushButton(qs(action.cancel_label), section.box);
    connect(section.cancel, &QPushButton::clicked, this, [this] { cancel_confirm(); });
    buttons->addWidget(section.cancel);
    section.confirm = make_tone_button(section.box, qs(action.confirm_label), action.red);
    section.confirm->setEnabled(false);
    connect(section.confirm, &QPushButton::clicked, this, [this] { confirm(); });
    buttons->addWidget(section.confirm);
    box_layout->addLayout(buttons);
    connect(section.edit, &QLineEdit::textChanged, this, [this, id](const QString& text) {
      const auto& s = sections_[id];
      s.confirm->setEnabled(!executing_ && confirm_matches(text.toStdString(), target_for(id)));
      set_pill_tone(s.confirm, s.confirm->isEnabled() ? tone_of(id) : "muted");
    });
    connect(section.edit, &QLineEdit::returnPressed, this, [this] { confirm(); });
    section.box->hide();
    layout->addWidget(section.box);
    page()->addWidget(card);
    sections_[action.id] = section;
  }
  page()->addStretch(1);
}

const char* DangerTab::tone_of(const std::string& action_id) const {
  for (const auto& action : danger_actions()) {
    if (action.id == action_id) return action.red ? "error" : "warn";
  }
  return "error";
}

std::string DangerTab::target_for(const std::string& action_id) const {
  if (action_id == "delete_profile") return profile_box_->currentData().toString().toStdString();
  return scope_.root.empty() ? std::string() : workspace_basename(scope_.root);
}

void DangerTab::refresh() {
  ++generation_;
  set_notice({});
  if (!confirming_.empty()) cancel_confirm();
  update_sections();
  load(kProfilesPath, "Provider profiles", [this](const std::string& body) {
    std::vector<ProfileSnapshot> profiles;
    parse_profiles(body, profiles);
    const QString keep = profile_box_->currentData().toString();
    profile_box_->blockSignals(true);
    profile_box_->clear();
    profile_box_->addItem(profiles.empty() ? QStringLiteral("No profiles") : QStringLiteral("Select a profile"),
                          QString());
    for (const auto& p : profiles) profile_box_->addItem(qs(p.name), qs(p.name));
    profile_box_->setCurrentIndex(std::max(0, profile_box_->findData(keep)));
    profile_box_->setEnabled(!profiles.empty());
    profile_box_->blockSignals(false);
    update_sections();
  });
}

void DangerTab::update_sections() {
  const std::string label = scope_.root.empty() ? "no workspace active" : shorten_path(scope_.root, 32);
  for (auto& [id, section] : sections_) {
    section.description->setText(qs(danger_description(id, label)));
    const bool can_act = !target_for(id).empty();
    section.action->setEnabled(can_act && !executing_);
    section.action->setVisible(confirming_ != id);
    section.box->setVisible(confirming_ == id);
    section.confirm->setEnabled(!executing_ && confirming_ == id &&
                                confirm_matches(section.edit->text().toStdString(), target_for(id)));
    // The theme pill has no disabled look of its own: a button that cannot run is muted.
    set_pill_tone(section.action, section.action->isEnabled() ? tone_of(id) : "muted");
    set_pill_tone(section.confirm, section.confirm->isEnabled() ? tone_of(id) : "muted");
  }
}

void DangerTab::start_confirm(const std::string& action_id) {
  const std::string target = target_for(action_id);
  if (target.empty() || executing_) return;
  if (!confirming_.empty()) cancel_confirm();
  confirming_ = action_id;
  result_->hide();
  auto& section = sections_[action_id];
  section.edit->clear();
  section.edit->setPlaceholderText(qs(target));
  section.prompt->setText(qs(danger_prompt(action_id, target)));
  update_sections();
  section.cancel->setFocus();  // Cancel first, as DangerConfirmBox autofocuses it
}

void DangerTab::cancel_confirm() {
  if (confirming_.empty()) return;
  sections_[confirming_].edit->clear();
  confirming_.clear();
  update_sections();
}

void DangerTab::finish(const std::string& message) {
  executing_ = false;
  cancel_confirm();
  result_->setText(qs(message));
  set_label_tone(result_, Tone::kOk);
  result_->show();
  update_sections();
  emit changed();
}

void DangerTab::confirm() {
  if (confirming_.empty() || executing_) return;
  const std::string id = confirming_;
  const std::string target = target_for(id);
  if (!confirm_matches(sections_[id].edit->text().toStdString(), target)) {
    result_->setText(qs(danger_mismatch(id, target)));
    set_label_tone(result_, Tone::kError);
    result_->show();
    return;
  }
  executing_ = true;
  update_sections();
  if (id == "reset_workspace") {
    run_reset_overrides();
    return;
  }
  const Request request = id == "delete_profile" ? remove_profile(target) : purge_request(id, scope_.root);
  const std::string basename = workspace_basename(scope_.root);
  transport_->send(request.verb, request.path, request.body, [this, id, target, basename](const CaReply& reply) {
    if (!reply.ok()) {
      executing_ = false;
      update_sections();
      fail(reply, id == "delete_profile" ? "Deleting the profile" : "The purge");
      return;
    }
    if (id == "delete_profile") {
      finish("Profile " + target + " deleted.");
      refresh();
      return;
    }
    finish(purge_success(id, reply.body, basename));
  });
}

void DangerTab::run_reset_overrides() {
  const std::string root = scope_.root;
  // Profile selections are not settings fields, so the overridden ones are read first.
  transport_->send("GET", effective_path(root), {}, [this, root](const CaReply& reply) {
    if (!reply.ok()) {
      executing_ = false;
      update_sections();
      fail(reply, "Reading the workspace's settings");
      return;
    }
    EffectiveSettings effective;
    parse_effective(reply.body, effective);
    std::vector<Request> queue;
    for (const auto& field : workspace_reset_fields()) queue.push_back(reset_field(root, field));
    for (const auto& h : effective.harnesses) {
      if (h.default_profile_status == "override") queue.push_back(select_workspace_profile(root, h.harness, {}));
    }
    run_queue(std::move(queue), [this] { finish("All workspace overrides reset to global defaults."); });
  });
}

void DangerTab::run_queue(std::vector<Request> queue, std::function<void()> done) {
  if (queue.empty()) {
    done();
    return;
  }
  const Request next = queue.front();
  queue.erase(queue.begin());
  transport_->send(next.verb, next.path, next.body,
                   [this, queue = std::move(queue), done = std::move(done)](const CaReply& reply) mutable {
                     if (!reply.ok()) {
                       executing_ = false;
                       update_sections();
                       fail(reply, "Resetting the workspace overrides");
                       return;
                     }
                     run_queue(std::move(queue), std::move(done));
                   });
}

QPushButton* DangerTab::action_button(const std::string& action_id) const {
  const auto it = sections_.find(action_id);
  return it == sections_.end() ? nullptr : it->second.action;
}

QWidget* DangerTab::confirm_box(const std::string& action_id) const {
  const auto it = sections_.find(action_id);
  return it == sections_.end() ? nullptr : it->second.box;
}

QLineEdit* DangerTab::confirm_edit(const std::string& action_id) const {
  const auto it = sections_.find(action_id);
  return it == sections_.end() ? nullptr : it->second.edit;
}

QPushButton* DangerTab::confirm_button(const std::string& action_id) const {
  const auto it = sections_.find(action_id);
  return it == sections_.end() ? nullptr : it->second.confirm;
}

QPushButton* DangerTab::cancel_button(const std::string& action_id) const {
  const auto it = sections_.find(action_id);
  return it == sections_.end() ? nullptr : it->second.cancel;
}

}  // namespace rp::dashboard::ca_settings
