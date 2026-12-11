// ca-ops Scorecard tab: the owner's team scorecard (GET /ca/scorecard, overseer).

#include <QScrollArea>
#include <QVBoxLayout>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

OpsScorecardTab::OpsScorecardTab(CaTransport* transport, QWidget* parent) : OpsTabBase(transport, parent) {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto* page = new QWidget(scroll);
  auto* layout = new QVBoxLayout(page);
  notice_->setParent(page);
  layout->addWidget(notice_);
  notice_->hide();

  summary_ = new QLabel(QStringLiteral("Not loaded yet."), page);
  summary_->setObjectName("caOpsScorecardSummary");
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  QVBoxLayout* agents_layout = nullptr;
  auto* agents_card = make_card(page, QStringLiteral("Agents"), &agents_layout);
  agents_layout->addWidget(muted_label(agents_card, QStringLiteral(
      "Each figure says whether it is measured, estimated or unknown. Disagreements are probes "
      "whose sources contradict each other.")));
  agents_table_ = make_table(agents_card,
                             {QStringLiteral("Agent"), QStringLiteral("Oversight"), QStringLiteral("Tokens"),
                              QStringLiteral("Cost"), QStringLiteral("Budget"),
                              QStringLiteral("Security events"), QStringLiteral("Disagreements"),
                              QStringLiteral("Oldest pending decision")},
                             "caOpsScorecardAgents");
  agents_table_->setMinimumHeight(240);
  agents_layout->addWidget(agents_table_);
  layout->addWidget(agents_card);

  QVBoxLayout* probes_layout = nullptr;
  auto* probes_card = make_card(page, QStringLiteral("Probes"), &probes_layout);
  probes_table_ = make_table(probes_card,
                             {QStringLiteral("Probe"), QStringLiteral("Subject"), QStringLiteral("State"),
                              QStringLiteral("Agents"), QStringLiteral("Reason")},
                             "caOpsScorecardProbes");
  probes_table_->setMinimumHeight(170);
  probes_layout->addWidget(probes_table_);
  layout->addWidget(probes_card);

  QVBoxLayout* harness_layout = nullptr;
  auto* harness_card = make_card(page, QStringLiteral("Harnesses"), &harness_layout);
  harness_table_ = make_table(harness_card,
                              {QStringLiteral("Harness"), QStringLiteral("Workspace"),
                               QStringLiteral("Coverage"), QStringLiteral("State"),
                               QStringLiteral("Linked agent"), QStringLiteral("Sessions")},
                              "caOpsScorecardHarnesses");
  harness_table_->setMinimumHeight(170);
  harness_layout->addWidget(harness_table_);
  layout->addWidget(harness_card, 1);

  scroll->setWidget(page);
  outer->addWidget(scroll);
}

void OpsScorecardTab::refresh() {
  const int generation = ++generation_;
  transport_->send("GET", "/ca/scorecard", {}, [this, generation](const CaReply& reply) {
    if (generation != generation_) return;
    if (!reply.ok()) {
      set_notice(describe_failure(reply, "The team scorecard (/ca/scorecard)"), Tone::kError);
      return;
    }
    Scorecard card;
    if (!parse_scorecard(reply.body, card)) {
      set_notice("The team scorecard sent a reply this screen cannot read.", Tone::kError);
      return;
    }
    set_notice({});
    show_scorecard(card);
  });
}

void OpsScorecardTab::show_scorecard(const Scorecard& card) {
  QString summary = QStringLiteral("Generated %1 (aggregation v%2). %3 agents, %4 providers, %5 reviewers.")
                        .arg(qs(card.generated_at))
                        .arg(card.aggregation_version)
                        .arg(card.agents.size())
                        .arg(card.provider_count)
                        .arg(card.reviewer_count);
  if (card.has_digest) {
    summary += QStringLiteral(" Human decisions pending: %1, unresolved findings: %2 (last %3 days)")
                   .arg(card.digest_pending)
                   .arg(card.digest_unresolved_findings)
                   .arg(card.digest_window_days);
    if (!card.digest_oldest_pending_at.empty()) {
      summary += QStringLiteral(", oldest %1").arg(qs(card.digest_oldest_pending_at));
    }
    summary += QStringLiteral(".");
  }
  summary_->setText(summary);
  set_label_tone(summary_, card.digest_pending > 0 ? Tone::kWarn : Tone::kNormal);

  agents_table_->setRowCount(static_cast<int>(card.agents.size()));
  for (int row = 0; row < static_cast<int>(card.agents.size()); ++row) {
    const auto& a = card.agents[static_cast<size_t>(row)];
    auto* name = cell(a.display_name);
    name->setToolTip(qs(a.agent_id + (a.provenance.empty() ? "" : " (" + a.provenance + ")")));
    agents_table_->setItem(row, 0, name);
    agents_table_->setItem(row, 1, cell(a.oversight_role.empty() ? "-" : a.oversight_role));
    auto* tokens = cell(figure_text(a.tokens));
    if (!a.tokens.value) set_item_tone(tokens, this, Tone::kMuted);
    agents_table_->setItem(row, 2, tokens);
    auto* cost = cell(figure_text(a.cost));
    if (!a.cost.value) set_item_tone(cost, this, Tone::kMuted);
    agents_table_->setItem(row, 3, cost);
    auto* budget = cell(scorecard_budget_text(a));
    if (a.budget_paused) set_item_tone(budget, this, Tone::kError);
    agents_table_->setItem(row, 4, budget);
    auto* events = num_cell(std::to_string(a.open_security_events));
    set_item_tone(events, this, a.open_security_events > 0 ? Tone::kWarn : Tone::kMuted);
    agents_table_->setItem(row, 5, events);
    auto* disagreements = num_cell(std::to_string(a.unresolved_disagreements));
    set_item_tone(disagreements, this, a.unresolved_disagreements > 0 ? Tone::kError : Tone::kMuted);
    agents_table_->setItem(row, 6, disagreements);
    agents_table_->setItem(row, 7, cell(a.oldest_pending_human_decision.empty() ? "-" : a.oldest_pending_human_decision));
  }
  fit_columns(agents_table_, 280);

  probes_table_->setRowCount(static_cast<int>(card.probes.size()));
  for (int row = 0; row < static_cast<int>(card.probes.size()); ++row) {
    const auto& p = card.probes[static_cast<size_t>(row)];
    probes_table_->setItem(row, 0, cell(p.probe));
    probes_table_->setItem(row, 1, cell(p.subject));
    auto* state = cell(p.state);
    set_item_tone(state, this, probe_tone(p.state));
    probes_table_->setItem(row, 2, state);
    std::string agents;
    for (const auto& id : p.linked_agents) agents += (agents.empty() ? "" : ", ") + id;
    probes_table_->setItem(row, 3, cell(agents.empty() ? "-" : agents));
    probes_table_->setItem(row, 4, cell(p.reason));
  }
  fit_columns(probes_table_, 260);

  harness_table_->setRowCount(static_cast<int>(card.harnesses.size()));
  for (int row = 0; row < static_cast<int>(card.harnesses.size()); ++row) {
    const auto& h = card.harnesses[static_cast<size_t>(row)];
    harness_table_->setItem(row, 0, cell(h.harness));
    harness_table_->setItem(row, 1, cell(h.workspace));
    harness_table_->setItem(row, 2, cell(h.coverage));
    harness_table_->setItem(row, 3, cell(h.state.empty() ? "-" : h.state));
    harness_table_->setItem(row, 4, cell(h.linked_agent_id.empty() ? "-" : h.linked_agent_id));
    auto* sessions = cell(figure_text(h.session_count));
    if (!h.session_count.value) set_item_tone(sessions, this, Tone::kMuted);
    harness_table_->setItem(row, 5, sessions);
  }
  fit_columns(harness_table_);
}

}  // namespace rp::dashboard::ca_overview_ops
