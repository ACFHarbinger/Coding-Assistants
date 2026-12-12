// ca-ops Usage tab: budgets (/ca/budget), provider quotas and provider health.

#include <QDateTime>
#include <QFont>
#include <QFrame>
#include <QHBoxLayout>
#include <QLocale>
#include <QScrollArea>
#include <QVBoxLayout>

#include <memory>

#include "screens/ca_overview/ca_overview_core.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

namespace {

std::string unix_time_text(int64_t seconds) {
  if (seconds <= 0) return "-";
  return QDateTime::fromSecsSinceEpoch(seconds).toString(QStringLiteral("yyyy-MM-dd HH:mm:ss")).toStdString();
}

}  // namespace

OpsUsageTab::OpsUsageTab(CaTransport* transport, QWidget* parent) : OpsTabBase(transport, parent) {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto* page = new QWidget(scroll);
  auto* layout = new QVBoxLayout(page);
  notice_->setParent(page);
  layout->addWidget(notice_);
  notice_->hide();

  // KPI cards (UsagePanel.tsx).
  auto* cards = new QHBoxLayout();
  for (const QString& caption : {QStringLiteral("Active budgets"), QStringLiteral("Paused agents"),
                                 QStringLiteral("Live quota providers")}) {
    auto* card = new QFrame(page);
    card->setObjectName("statCard");
    card->setFrameShape(QFrame::StyledPanel);
    auto* card_layout = new QVBoxLayout(card);
    auto* cap = new QLabel(caption, card);
    cap->setObjectName("statCaption");
    auto* value = new QLabel(QStringLiteral("-"), card);
    value->setObjectName("statValue");
    QFont f = value->font();
    f.setBold(true);
    f.setPointSizeF(f.pointSizeF() * 1.5);
    value->setFont(f);
    auto* sub = new QLabel(card);
    sub->setObjectName("statSub");
    card_layout->addWidget(cap);
    card_layout->addWidget(value);
    card_layout->addWidget(sub);
    kpi_values_.push_back(value);
    kpi_subs_.push_back(sub);
    cards->addWidget(card, 1);
  }
  layout->addLayout(cards);

  // Budgets.
  QVBoxLayout* budget_layout = nullptr;
  auto* budget_card = make_card(page, QStringLiteral("Agent budgets"), &budget_layout);
  budget_layout->addWidget(muted_label(budget_card, QStringLiteral(
      "Caller-defined units such as provider calls, tokens or spend. Reaching a limit pauses the "
      "agent and blocks new wakes. Setting a limit and resuming need the overseer.")));
  auto* form = new QHBoxLayout();
  form->addWidget(new QLabel(QStringLiteral("Agent:"), budget_card));
  agent_box_ = new QComboBox(budget_card);
  agent_box_->setObjectName("caOpsBudgetAgent");
  agent_box_->setMinimumContentsLength(14);
  form->addWidget(agent_box_);
  form->addWidget(new QLabel(QStringLiteral("Limit:"), budget_card));
  limit_spin_ = new QDoubleSpinBox(budget_card);
  limit_spin_->setObjectName("caOpsBudgetLimit");
  limit_spin_->setRange(0, 1e12);
  limit_spin_->setDecimals(2);
  limit_spin_->setLocale(QLocale::c());  // a decimal point, like the tables
  limit_spin_->setValue(100);
  form->addWidget(limit_spin_);
  auto* set_btn = new QPushButton(QStringLiteral("Set / reset budget"), budget_card);
  set_btn->setObjectName("caOpsBudgetSet");
  connect(set_btn, &QPushButton::clicked, this, [this] { set_budget(); });
  form->addWidget(set_btn);
  form->addSpacing(16);
  form->addWidget(new QLabel(QStringLiteral("Usage:"), budget_card));
  amount_spin_ = new QDoubleSpinBox(budget_card);
  amount_spin_->setObjectName("caOpsBudgetAmount");
  amount_spin_->setRange(0, 1e12);
  amount_spin_->setDecimals(2);
  amount_spin_->setLocale(QLocale::c());  // a decimal point, like the tables
  amount_spin_->setValue(1);
  form->addWidget(amount_spin_);
  auto* usage_btn = new QPushButton(QStringLiteral("Record usage"), budget_card);
  usage_btn->setObjectName("caOpsBudgetRecord");
  connect(usage_btn, &QPushButton::clicked, this, [this] { record_usage(); });
  form->addWidget(usage_btn);
  auto* resume_btn = new QPushButton(QStringLiteral("Resume"), budget_card);
  resume_btn->setObjectName("caOpsBudgetResume");
  connect(resume_btn, &QPushButton::clicked, this, [this] { resume_selected(); });
  form->addWidget(resume_btn);
  form->addStretch(1);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), budget_card);
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh_budgets(); });
  form->addWidget(refresh_btn);
  budget_layout->addLayout(form);
  budgets_table_ = make_table(budget_card,
                              {QStringLiteral("Agent"), QStringLiteral("Spent / limit"),
                               QStringLiteral("Use"), QStringLiteral("State"), QStringLiteral("Updated")},
                              "caOpsBudgets");
  budgets_table_->setMinimumHeight(150);
  connect(budgets_table_, &QTableWidget::currentCellChanged, this, [this](int row, int, int, int) {
    if (row < 0 || row >= static_cast<int>(budgets_.size())) return;
    const int index = agent_box_->findData(qs(budgets_[static_cast<size_t>(row)].agent_id));
    if (index >= 0) agent_box_->setCurrentIndex(index);
  });
  budget_layout->addWidget(budgets_table_);
  layout->addWidget(budget_card);

  // Quotas.
  QVBoxLayout* quota_layout = nullptr;
  auto* quota_card = make_card(page, QStringLiteral("Provider quotas"), &quota_layout);
  auto* quota_row = new QHBoxLayout();
  quota_notice_ = muted_label(quota_card, QStringLiteral(
      "Rate windows and balances per harness. Reading them runs provider probes, so they load "
      "on demand (overseer only)."));
  quota_notice_->setObjectName("caOpsQuotaNotice");
  quota_row->addWidget(quota_notice_, 1);
  auto* quotas_btn = new QPushButton(QStringLiteral("Refresh quotas"), quota_card);
  quotas_btn->setObjectName("caOpsQuotasRefresh");
  connect(quotas_btn, &QPushButton::clicked, this, [this] { refresh_quotas(); });
  quota_row->addWidget(quotas_btn);
  auto* one_btn = new QPushButton(QStringLiteral("Refresh selected"), quota_card);
  one_btn->setObjectName("caOpsQuotaRefreshOne");
  connect(one_btn, &QPushButton::clicked, this, [this] { refresh_selected_quota(); });
  quota_row->addWidget(one_btn);
  quota_layout->addLayout(quota_row);
  quotas_table_ = make_table(quota_card,
                             {QStringLiteral("Harness"), QStringLiteral("Provider"), QStringLiteral("Status"),
                              QStringLiteral("Windows"), QStringLiteral("Balance"),
                              QStringLiteral("Fetched"), QStringLiteral("Detail")},
                             "caOpsQuotas");
  quotas_table_->setMinimumHeight(200);
  quota_layout->addWidget(quotas_table_);
  layout->addWidget(quota_card);

  // Health.
  QVBoxLayout* health_layout = nullptr;
  auto* health_card = make_card(page, QStringLiteral("Provider health"), &health_layout);
  auto* health_row = new QHBoxLayout();
  health_notice_ = muted_label(health_card, QStringLiteral(
      "Whether each harness CLI is installed and signed in (PATH and credential files only)."));
  health_notice_->setObjectName("caOpsHealthNotice");
  health_row->addWidget(health_notice_, 1);
  auto* health_btn = new QPushButton(QStringLiteral("Refresh health"), health_card);
  connect(health_btn, &QPushButton::clicked, this, [this] { refresh_health(); });
  health_row->addWidget(health_btn);
  health_layout->addLayout(health_row);
  health_table_ = make_table(health_card,
                             {QStringLiteral("Harness"), QStringLiteral("Provider"), QStringLiteral("State"),
                              QStringLiteral("Checked"), QStringLiteral("Detail")},
                             "caOpsHealth");
  health_table_->setMinimumHeight(220);
  health_layout->addWidget(health_table_);
  layout->addWidget(health_card, 1);

  scroll->setWidget(page);
  outer->addWidget(scroll);
}

void OpsUsageTab::refresh() {
  refresh_budgets();
  refresh_health();
  if (quotas_.empty()) refresh_quotas();
}

void OpsUsageTab::refresh_budgets() {
  const int generation = ++budget_generation_;
  transport_->send("GET", "/ca/agents", {}, [this, generation](const CaReply& reply) {
    if (generation != budget_generation_) return;
    std::vector<AgentRow> agents;
    if (!reply.ok() || !parse_agents(reply.body, agents)) {
      set_notice(reply.ok() ? "Agents (/ca/agents) sent a reply this screen cannot read."
                            : describe_failure(reply, "Agents (/ca/agents)"),
                 Tone::kError);
      return;
    }
    const QString current = agent_box_->currentData().toString();
    agent_box_->clear();
    agent_ids_.clear();
    for (const auto& agent : agents) {
      if (agent.id == "human") continue;
      agent_ids_.push_back(agent.id);
      agent_box_->addItem(qs(agent.display_name + " (" + agent.id + ")"), qs(agent.id));
    }
    const int keep = agent_box_->findData(current);
    if (keep >= 0) agent_box_->setCurrentIndex(keep);

    // One GET /ca/budget per agent (hub_get_budget takes one agent), applied together.
    struct Pending {
      size_t remaining = 0;
      std::vector<std::optional<BudgetRow>> rows;
      std::string error;
    };
    auto pending = std::make_shared<Pending>();
    pending->remaining = agent_ids_.size();
    pending->rows.resize(agent_ids_.size());
    if (agent_ids_.empty()) {
      budgets_.clear();
      show_budgets();
      return;
    }
    for (size_t i = 0; i < agent_ids_.size(); ++i) {
      transport_->send("GET", budget_path(agent_ids_[i]), {},
                       [this, generation, pending, i](const CaReply& r) {
                         if (generation != budget_generation_) return;
                         BudgetRow row;
                         bool has = false;
                         if (!r.ok()) {
                           if (pending->error.empty()) pending->error = describe_failure(r, "Budgets (/ca/budget)");
                         } else if (parse_budget(r.body, row, has) && has) {
                           pending->rows[i] = row;
                         }
                         if (--pending->remaining > 0) return;
                         budgets_.clear();
                         for (const auto& b : pending->rows) {
                           if (b) budgets_.push_back(*b);
                         }
                         if (!pending->error.empty()) set_notice(pending->error, Tone::kError);
                         show_budgets();
                       });
    }
  });
}

void OpsUsageTab::show_budgets() {
  budgets_table_->setRowCount(static_cast<int>(budgets_.size()));
  for (int row = 0; row < static_cast<int>(budgets_.size()); ++row) {
    const auto& b = budgets_[static_cast<size_t>(row)];
    budgets_table_->setItem(row, 0, cell(b.agent_id));
    budgets_table_->setItem(row, 1, num_cell(format_number(b.spent_units) + " / " + format_number(b.limit_units)));
    auto* use = num_cell(format_percent(budget_ratio(b)));
    set_item_tone(use, this, budget_tone(b));
    budgets_table_->setItem(row, 2, use);
    auto* state = cell(b.paused ? "paused" : "active");
    set_item_tone(state, this, b.paused ? Tone::kError : Tone::kOk);
    budgets_table_->setItem(row, 3, state);
    budgets_table_->setItem(row, 4, cell(b.updated_at));
  }
  fit_columns(budgets_table_);
  show_kpis();
}

void OpsUsageTab::show_kpis() {
  const UsageKpis k = usage_kpis(budgets_, quotas_);
  if (kpi_values_.size() < 3) return;
  kpi_values_[0]->setText(QString::number(k.active_budgets));
  kpi_subs_[0]->setText(QStringLiteral("%1 configured").arg(k.total_budgets));
  kpi_values_[1]->setText(QString::number(k.paused_agents));
  set_label_tone(kpi_values_[1], k.paused_agents > 0 ? Tone::kWarn : Tone::kOk);
  kpi_subs_[1]->setText(k.paused_agents > 0 ? QStringLiteral("Needs a resume") : QStringLiteral("All running"));
  kpi_values_[2]->setText(QString::number(k.live_quotas));
  kpi_subs_[2]->setText(QStringLiteral("%1 providers read").arg(k.total_quotas));
}

void OpsUsageTab::refresh_quotas() {
  quota_notice_->setText(QStringLiteral("Reading provider quotas..."));
  set_label_tone(quota_notice_, Tone::kMuted);
  transport_->send("GET", "/ca/providers/quotas", {}, [this](const CaReply& reply) {
    if (!reply.ok()) {
      quota_notice_->setText(qs(describe_failure(reply, "Provider quotas (/ca/providers/quotas)")));
      set_label_tone(quota_notice_, Tone::kError);
      return;
    }
    std::vector<QuotaRow> rows;
    if (!parse_quotas(reply.body, rows)) {
      quota_notice_->setText(QStringLiteral("Provider quotas sent a reply this screen cannot read."));
      set_label_tone(quota_notice_, Tone::kError);
      return;
    }
    quotas_ = std::move(rows);
    quota_notice_->setText(QStringLiteral("%1 providers read at %2.")
                               .arg(quotas_.size())
                               .arg(QDateTime::currentDateTime().toString(QStringLiteral("HH:mm:ss"))));
    set_label_tone(quota_notice_, Tone::kMuted);
    show_quotas();
  });
}

void OpsUsageTab::refresh_selected_quota() {
  const int row = quotas_table_->currentRow();
  if (row < 0 || row >= static_cast<int>(quotas_.size())) {
    quota_notice_->setText(QStringLiteral("Select a quota row first."));
    set_label_tone(quota_notice_, Tone::kWarn);
    return;
  }
  const std::string agent_id = quotas_[static_cast<size_t>(row)].agent_id;
  transport_->send("POST", "/ca/providers/quotas/refresh", quota_refresh_body(agent_id),
                   [this, agent_id](const CaReply& reply) {
                     QuotaRow updated;
                     if (!reply.ok() || !parse_quota(reply.body, updated)) {
                       quota_notice_->setText(qs(reply.ok() ? std::string("The quota refresh sent an unreadable reply.")
                                                            : describe_failure(reply, "The quota refresh")));
                       set_label_tone(quota_notice_, Tone::kError);
                       return;
                     }
                     for (auto& q : quotas_) {
                       if (q.agent_id == agent_id) q = updated;
                     }
                     quota_notice_->setText(qs("Refreshed " + agent_id + "."));
                     set_label_tone(quota_notice_, Tone::kMuted);
                     show_quotas();
                   });
}

void OpsUsageTab::show_quotas() {
  quotas_table_->setRowCount(static_cast<int>(quotas_.size()));
  for (int row = 0; row < static_cast<int>(quotas_.size()); ++row) {
    const auto& q = quotas_[static_cast<size_t>(row)];
    quotas_table_->setItem(row, 0, cell(q.harness_title));
    quotas_table_->setItem(row, 1, cell(q.provider));
    auto* status = cell(q.status);
    set_item_tone(status, this, quota_tone(q));
    quotas_table_->setItem(row, 2, status);
    quotas_table_->setItem(row, 3, cell(quota_windows_text(q)));
    quotas_table_->setItem(row, 4, cell(!q.balance.empty() ? q.balance : (q.balance_info.empty() ? "-" : q.balance_info)));
    quotas_table_->setItem(row, 5, cell(unix_time_text(q.fetched_at)));
    quotas_table_->setItem(row, 6, cell(q.detail));
  }
  fit_columns(quotas_table_, 260);
  show_kpis();
}

void OpsUsageTab::refresh_health() {
  transport_->send("GET", "/ca/providers/health", {}, [this](const CaReply& reply) {
    std::vector<HealthRow> rows;
    if (!reply.ok() || !parse_health(reply.body, rows)) {
      health_notice_->setText(qs(reply.ok() ? std::string("Provider health sent a reply this screen cannot read.")
                                            : describe_failure(reply, "Provider health (/ca/providers/health)")));
      set_label_tone(health_notice_, Tone::kError);
      return;
    }
    int ready = 0;
    health_table_->setRowCount(static_cast<int>(rows.size()));
    for (int row = 0; row < static_cast<int>(rows.size()); ++row) {
      const auto& h = rows[static_cast<size_t>(row)];
      if (h.installed && h.authenticated.value_or(false)) ++ready;
      health_table_->setItem(row, 0, cell(h.harness_title));
      health_table_->setItem(row, 1, cell(h.provider));
      auto* state = cell(health_state(h));
      set_item_tone(state, this, health_tone(h));
      health_table_->setItem(row, 2, state);
      health_table_->setItem(row, 3, cell(h.checked_at));
      health_table_->setItem(row, 4, cell(h.detail));
    }
    fit_columns(health_table_, 260);
    health_notice_->setText(QStringLiteral("%1 of %2 harnesses ready.").arg(ready).arg(rows.size()));
    set_label_tone(health_notice_, Tone::kMuted);
  });
}

std::string OpsUsageTab::selected_budget_agent() const {
  return agent_box_->currentData().toString().toStdString();
}

void OpsUsageTab::post_budget(const std::string& path, const std::string& body, const std::string& done) {
  transport_->send("POST", path, body, [this, done](const CaReply& reply) {
    if (!reply.ok()) {
      set_notice(describe_failure(reply, "The budget change"), Tone::kError);
      return;
    }
    set_notice(done, Tone::kOk);
    refresh_budgets();
  });
}

void OpsUsageTab::set_budget() {
  const std::string agent = selected_budget_agent();
  if (agent.empty()) {
    set_notice("Pick an agent first.", Tone::kWarn);
    return;
  }
  post_budget("/ca/budget", set_budget_body(agent, limit_spin_->value()), "Budget saved for " + agent + ".");
}

void OpsUsageTab::record_usage() {
  const std::string agent = selected_budget_agent();
  if (agent.empty()) {
    set_notice("Pick an agent first.", Tone::kWarn);
    return;
  }
  post_budget("/ca/budget/usage", record_usage_body(agent, amount_spin_->value()),
              "Usage recorded for " + agent + ".");
}

void OpsUsageTab::resume_selected() {
  const std::string agent = selected_budget_agent();
  if (agent.empty()) {
    set_notice("Pick an agent first.", Tone::kWarn);
    return;
  }
  post_budget("/ca/budget/resume", resume_body(agent), agent + " resumed.");
}

}  // namespace rp::dashboard::ca_overview_ops
