// ca-settings Orchestration tab (OrchestrationTab.tsx): the standing wake policy
// (/ca/settings/standing-policy, global only), the orchestration policy toggles and numbers
// (/ca/settings/orchestration, /ca/settings/retention-days, reset-field) and the per-agent
// budgets (/ca/settings/agent-budgets). The systemd schedule trigger is on the Schedule screen.

#include <QSignalBlocker>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::cell;
using ca_overview_ops::fit_columns;
using ca_overview_ops::make_table;
using ca_overview_ops::num_cell;
using ca_overview_ops::set_item_tone;
using json_util::JsonValue;

OrchestrationTab::OrchestrationTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QWidget* pw = page_widget();

  // ---- Standing wake policy (global) ---------------------------------------------------------
  QVBoxLayout* wakes = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Standing wake policy (global)"), &wakes));
  confirm_wakes_ = new QCheckBox(QStringLiteral("Confirm before wakes"), pw);
  confirm_wakes_->setObjectName("caSettingsConfirmWakes");
  connect(confirm_wakes_, &QCheckBox::clicked, this, [this](bool on) { set_wake_flag(true, on); });
  wakes->addWidget(confirm_wakes_);
  wakes->addWidget(muted_label(pw, QStringLiteral(
      "The standing wake human gate. Global only: the hub's wake policy has no per-workspace scope.")));
  auto_wake_ = new QCheckBox(QStringLiteral("Allow auto-wake requests"), pw);
  auto_wake_->setObjectName("caSettingsAllowAutoWake");
  connect(auto_wake_, &QCheckBox::clicked, this, [this](bool on) { set_wake_flag(false, on); });
  wakes->addWidget(auto_wake_);
  wakes->addWidget(muted_label(pw, QStringLiteral(
      "If off, a wake that tries to bypass the human gate is refused outright instead of falling back to "
      "asking for approval. Global only.")));

  // ---- Policy (scoped) -----------------------------------------------------------------------
  QVBoxLayout* policy = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Orchestration policy"), &policy));
  policy->addWidget(muted_label(pw, QStringLiteral(
      "Rows with a pill follow the scope at the top: the global default, or this workspace's override.")));
  auto add_reset = [this, pw](QHBoxLayout* row, const std::string& field) {
    auto* reset_btn = new QPushButton(QStringLiteral("Reset to Global"), pw);
    reset_btn->setObjectName(qs("caSettingsReset-" + field));
    reset_btn->hide();
    connect(reset_btn, &QPushButton::clicked, this, [this, field] { reset(field); });
    row->addWidget(reset_btn);
    resets_[field] = reset_btn;
  };
  const auto toggles = orchestration_toggles();
  for (size_t i = 0; i < toggles.size(); ++i) {
    const auto& spec = toggles[i];
    auto* row = new QHBoxLayout();
    auto* box = new QCheckBox(qs(spec.label), pw);
    box->setObjectName(qs("caSettingsToggle-" + spec.field));
    const std::string field = spec.field;
    connect(box, &QCheckBox::clicked, this, [this, field](bool) { toggle(field); });
    row->addWidget(box);
    toggles_[field] = box;
    if (spec.scoped) {
      auto* pill = make_pill(pw);
      row->addWidget(pill);
      pills_[field] = pill;
      add_reset(row, field);
    }
    row->addStretch(1);
    policy->addLayout(row);
    policy->addWidget(muted_label(pw, qs(spec.hint)));
    policy->addSpacing(4);

    if (field == "memory_recall_enabled") {
      QPushButton* pill = nullptr;
      auto* limit_row = add_field(policy, pw, QStringLiteral("Memory auto-recall limit (K memories)"),
                                  QStringLiteral("How many top scored memories to inject per task (1-20, default 5)."),
                                  &pill);
      pills_["memory_recall_limit"] = pill;
      recall_spin_ = new QSpinBox(pw);
      recall_spin_->setMinimumWidth(96);
      recall_spin_->setObjectName("caSettingsRecallLimit");
      recall_spin_->setRange(1, 20);
      limit_row->addWidget(recall_spin_);
      auto* save_btn = new QPushButton(QStringLiteral("Save"), pw);
      connect(save_btn, &QPushButton::clicked, this, [this] { save_memory_recall_limit(); });
      limit_row->addWidget(save_btn);
      add_reset(limit_row, "memory_recall_limit");
      limit_row->addStretch(1);
    }
    if (field == "quota_auto_refresh_enabled") {
      auto* interval_row = add_field(policy, pw, QStringLiteral("Usage auto-refresh interval (seconds)"),
                                     QStringLiteral("Cadence when background refresh is on (30-3600, default 300). "
                                                    "Global only."));
      interval_spin_ = new QSpinBox(pw);
      interval_spin_->setMinimumWidth(110);
      interval_spin_->setObjectName("caSettingsQuotaInterval");
      interval_spin_->setRange(30, 3600);
      interval_spin_->setSingleStep(10);
      interval_row->addWidget(interval_spin_);
      interval_save_ = new QPushButton(QStringLiteral("Save"), pw);
      connect(interval_save_, &QPushButton::clicked, this, [this] { save_quota_interval(); });
      interval_row->addWidget(interval_save_);
      interval_row->addStretch(1);
    }
  }

  QPushButton* sandbox_pill = nullptr;
  auto* sandbox_row = add_field(policy, pw, QStringLiteral("Sandbox strictness"),
                                QStringLiteral("Strict refuses to start or inject a harness that cannot run without "
                                               "bypassing approval (currently: vibe, qwen)."),
                                &sandbox_pill);
  pills_["sandbox_strictness"] = sandbox_pill;
  for (const auto& level : sandbox_levels()) {
    auto* btn = make_segment(pw, qs(level).left(1).toUpper() + qs(level).mid(1));
    btn->setProperty("caSettingsSandbox", qs(level));
    connect(btn, &QPushButton::clicked, this, [this, level] { set_sandbox(level); });
    sandbox_row->addWidget(btn);
    sandbox_[level] = btn;
  }
  add_reset(sandbox_row, "sandbox_strictness");
  sandbox_row->addStretch(1);

  QPushButton* retention_pill = nullptr;
  auto* retention_row = add_field(policy, pw, QStringLiteral("Transcript and memory retention (days)"),
                                  QStringLiteral("Empty means indefinite. A workspace override always names a "
                                                 "concrete day count: use Reset to Global to clear it."),
                                  &retention_pill);
  pills_["retention_days"] = retention_pill;
  retention_edit_ = new QLineEdit(pw);
  retention_edit_->setObjectName("caSettingsRetentionDays");
  retention_edit_->setPlaceholderText(QStringLiteral("indefinite"));
  retention_edit_->setMaximumWidth(160);
  retention_row->addWidget(retention_edit_);
  auto* retention_save = new QPushButton(QStringLiteral("Save"), pw);
  connect(retention_save, &QPushButton::clicked, this, [this] { save_retention_days(); });
  retention_row->addWidget(retention_save);
  add_reset(retention_row, "retention_days");
  retention_row->addStretch(1);

  // ---- Budgets -------------------------------------------------------------------------------
  QVBoxLayout* budgets = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Per-agent budgets (global)"), &budgets));
  budgets->addWidget(muted_label(pw, QStringLiteral(
      "Stored in the same hub budget table the Usage tab of Operations reads.")));
  budgets_table_ = make_table(pw, {QStringLiteral("Agent"), QStringLiteral("Spent / limit"), QStringLiteral("State"),
                                   QStringLiteral("Updated")},
                              "caSettingsBudgets");
  budgets->addWidget(budgets_table_);
  auto* budget_row = new QHBoxLayout();
  budget_agent_ = new QComboBox(pw);
  budget_agent_->setObjectName("caSettingsBudgetAgent");
  budget_agent_->setEditable(true);
  budget_agent_->setMinimumContentsLength(14);
  budget_agent_->lineEdit()->setPlaceholderText(QStringLiteral("agent id"));
  budget_row->addWidget(budget_agent_);
  budget_limit_ = new QLineEdit(pw);
  budget_limit_->setObjectName("caSettingsBudgetLimit");
  budget_limit_->setPlaceholderText(QStringLiteral("limit units"));
  budget_limit_->setMaximumWidth(160);
  budget_row->addWidget(budget_limit_);
  auto* budget_btn = new QPushButton(QStringLiteral("Set budget"), pw);
  connect(budget_btn, &QPushButton::clicked, this, [this] { save_budget(); });
  budget_row->addWidget(budget_btn);
  budget_row->addStretch(1);
  budgets->addLayout(budget_row);

  page()->addWidget(muted_label(pw, QStringLiteral(
      "The systemd schedule trigger (install and remove) is on the Schedule screen.")));
  page()->addStretch(1);
}

void OrchestrationTab::refresh() {
  ++generation_;
  set_notice({});
  load(kStandingPolicyPath, "The standing wake policy", [this](const std::string& body) {
    StandingPolicy policy;
    if (!parse_standing_policy(body, policy)) return;
    confirm_wakes_->setChecked(policy.confirm_wakes);
    auto_wake_->setChecked(policy.allow_auto_wake);
  });
  load(effective_path(scope_.target()), "Orchestration policy", [this](const std::string& body) {
    EffectiveSettings effective;
    if (parse_effective(body, effective)) show(effective);
  });
  load(kAgentBudgetsPath, "Agent budgets", [this](const std::string& body) {
    std::vector<BudgetStatus> budgets;
    parse_budgets(body, budgets);
    show_budgets(budgets);
  });
  load(kAgentsPath, "Agents", [this](const std::string& body) {
    std::vector<AgentRow> agents;
    parse_agents(body, agents);
    const QString typed = budget_agent_->currentText();
    budget_agent_->clear();
    for (const auto& a : agents) budget_agent_->addItem(qs(a.id));
    budget_agent_->setEditText(typed);
  });
}

void OrchestrationTab::show(const EffectiveSettings& effective) {
  effective_ = effective;
  const auto& o = effective.orchestration;
  const bool workspace = scope_.workspace;
  for (const auto& spec : orchestration_toggles()) toggles_[spec.field]->setChecked(o.flag(spec.field));
  for (auto& [field, pill] : pills_) {
    const auto it = o.status.find(field);
    set_status_pill(pill, it == o.status.end() ? "inherited" : it->second, workspace);
  }
  for (auto& [field, btn] : resets_) btn->setVisible(workspace && o.is_override(field));
  recall_spin_->setValue(static_cast<int>(o.memory_recall_limit));
  interval_spin_->setValue(static_cast<int>(o.quota_auto_refresh_interval_secs));
  interval_spin_->setEnabled(o.quota_auto_refresh_enabled);
  interval_save_->setEnabled(o.quota_auto_refresh_enabled);
  for (auto& [level, btn] : sandbox_) set_segment(btn, level == o.sandbox_strictness);
  retention_edit_->setText(o.retention_days ? QString::number(*o.retention_days) : QString());
}

void OrchestrationTab::show_budgets(const std::vector<BudgetStatus>& budgets) {
  budgets_table_->setRowCount(static_cast<int>(budgets.size()));
  for (size_t i = 0; i < budgets.size(); ++i) {
    const auto& b = budgets[i];
    const int r = static_cast<int>(i);
    budgets_table_->setItem(r, 0, cell(b.agent_id));
    budgets_table_->setItem(r, 1, num_cell(budget_text(b)));
    auto* state = cell(b.paused ? "Paused" : "active");
    set_item_tone(state, this, b.paused ? Tone::kError : Tone::kOk);
    budgets_table_->setItem(r, 2, state);
    budgets_table_->setItem(r, 3, cell(b.updated_at));
  }
  if (budgets.empty()) {
    budgets_table_->setRowCount(1);
    auto* none = cell("No agent budgets configured yet.");
    set_item_tone(none, this, Tone::kMuted);
    budgets_table_->setItem(0, 0, none);
    budgets_table_->setSpan(0, 0, 1, 4);
  } else {
    budgets_table_->clearSpans();
  }
  fit_columns(budgets_table_);
  fit_rows(budgets_table_, 8);
}

void OrchestrationTab::apply_snapshot_write(const Request& request, const std::string& what) {
  write(request, what, [this](const std::string& body) {
    EffectiveSettings effective;
    if (parse_effective(body, effective)) show(effective);
    set_notice("Saved.", Tone::kOk);
  });
}

// A click shows control's value again until the reply comes back with the new one, so a
// refusal never leaves a box that disagrees with control.
void OrchestrationTab::toggle(const std::string& field) {
  const bool current = effective_.orchestration.flag(field);
  {
    const QSignalBlocker block(toggles_[field]);
    toggles_[field]->setChecked(current);
  }
  // A global-only toggle always writes the global scope.
  bool scoped = true;
  for (const auto& spec : orchestration_toggles()) {
    if (spec.field == field) scoped = spec.scoped;
  }
  apply_snapshot_write(update_orchestration(scoped ? scope_.target() : std::string(), field, JsonValue(!current)),
                       "Saving " + field);
}

void OrchestrationTab::set_wake_flag(bool confirm_wakes, bool value) {
  QCheckBox* box = confirm_wakes ? confirm_wakes_ : auto_wake_;
  {
    const QSignalBlocker block(box);
    box->setChecked(!value);
  }
  write(confirm_wakes ? set_confirm_wakes(value) : set_allow_auto_wake(value),
        confirm_wakes ? "Saving the wake human gate" : "Saving auto-wake", [this](const std::string& body) {
          StandingPolicy policy;
          if (parse_standing_policy(body, policy)) {
            confirm_wakes_->setChecked(policy.confirm_wakes);
            auto_wake_->setChecked(policy.allow_auto_wake);
          }
          set_notice("Saved.", Tone::kOk);
        });
}

void OrchestrationTab::save_memory_recall_limit() {
  apply_snapshot_write(update_orchestration(scope_.target(), "memory_recall_limit",
                                            JsonValue(clamp_memory_recall_limit(recall_spin_->value()))),
                       "Saving the memory recall limit");
}

void OrchestrationTab::save_quota_interval() {
  apply_snapshot_write(update_orchestration({}, "quota_auto_refresh_interval_secs",  // global only
                                            JsonValue(clamp_quota_interval(interval_spin_->value()))),
                       "Saving the usage refresh interval");
}

void OrchestrationTab::set_sandbox(const std::string& level) {
  for (auto& [l, btn] : sandbox_) set_segment(btn, l == effective_.orchestration.sandbox_strictness);
  apply_snapshot_write(update_orchestration(scope_.target(), "sandbox_strictness", JsonValue(level)),
                       "Saving sandbox strictness");
}

void OrchestrationTab::save_retention_days() {
  Request request;
  std::string error;
  if (!set_retention_days(scope_.target(), retention_edit_->text().toStdString(), request, error)) {
    set_notice(error, Tone::kError);
    return;
  }
  apply_snapshot_write(request, "Saving retention days");
}

void OrchestrationTab::reset(const std::string& field) {
  if (!scope_.workspace || scope_.root.empty()) return;
  apply_snapshot_write(reset_field(scope_.root, field), "Resetting " + field);
}

void OrchestrationTab::save_budget() {
  Request request;
  std::string error;
  if (!set_agent_budget(budget_agent_->currentText().toStdString(), budget_limit_->text().toStdString(), request,
                        error)) {
    set_notice(error, Tone::kError);
    return;
  }
  write(request, "Setting the budget", [this](const std::string&) {
    budget_limit_->clear();
    budget_agent_->setEditText(QString());
    load(kAgentBudgetsPath, "Agent budgets", [this](const std::string& body) {
      std::vector<BudgetStatus> budgets;
      parse_budgets(body, budgets);
      show_budgets(budgets);
    });
    set_notice("Budget saved.", Tone::kOk);
  });
}

QCheckBox* OrchestrationTab::toggle_box(const std::string& field) const {
  const auto it = toggles_.find(field);
  return it == toggles_.end() ? nullptr : it->second;
}

QPushButton* OrchestrationTab::toggle_pill(const std::string& field) const {
  const auto it = pills_.find(field);
  return it == pills_.end() ? nullptr : it->second;
}

QPushButton* OrchestrationTab::reset_button(const std::string& field) const {
  const auto it = resets_.find(field);
  return it == resets_.end() ? nullptr : it->second;
}

QPushButton* OrchestrationTab::sandbox_button(const std::string& level) const {
  const auto it = sandbox_.find(level);
  return it == sandbox_.end() ? nullptr : it->second;
}

}  // namespace rp::dashboard::ca_settings
