// ca-ops Scorecard tab: the owner's team scorecard (GET /ca/scorecard, overseer).

#include <QHeaderView>
#include <QScrollArea>
#include <QScrollBar>
#include <QVBoxLayout>

#include <algorithm>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

namespace {

// As tall as its header and rows (at most `max_rows`), so a short list leaves no empty pane.
void fit_rows(QTableWidget* table, int max_rows) {
  const int rows = std::min(std::max(table->rowCount(), 1), max_rows);
  int height = table->horizontalHeader()->sizeHint().height() + 2 * table->frameWidth() + 4;
  for (int r = 0; r < rows; ++r) height += r < table->rowCount() ? table->rowHeight(r) : table->verticalHeader()->defaultSectionSize();
  if (table->horizontalScrollBar()->isVisible()) height += table->horizontalScrollBar()->sizeHint().height();
  table->setMinimumHeight(height);
  table->setMaximumHeight(height);
}

}  // namespace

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
  probes_layout->addWidget(probes_table_);
  layout->addWidget(probes_card);

  QVBoxLayout* reviewers_layout = nullptr;
  auto* reviewers_card = make_card(page, QStringLiteral("Reviewer signature"), &reviewers_layout);
  reviewers_empty_ = muted_label(reviewers_card, QStringLiteral(
      "The reviewer signature is private to the owner, or no reviewers are enrolled yet."));
  reviewers_empty_->setObjectName("caOpsScorecardReviewersEmpty");
  reviewers_layout->addWidget(reviewers_empty_);
  reviewers_table_ = make_table(reviewers_card,
                                {QStringLiteral("Reviewer"), QStringLiteral("Findings"),
                                 QStringLiteral("Owner corrections"), QStringLiteral("Findings / documented task"),
                                 QStringLiteral("Reversal rate"), QStringLiteral("Zero-evidence approvals"),
                                 QStringLiteral("Review dwell")},
                                "caOpsScorecardReviewers");
  reviewers_table_->hide();
  reviewers_layout->addWidget(reviewers_table_);
  layout->addWidget(reviewers_card);

  QVBoxLayout* harness_layout = nullptr;
  auto* harness_card = make_card(page, QStringLiteral("Harnesses"), &harness_layout);
  harness_table_ = make_table(harness_card,
                              {QStringLiteral("Harness"), QStringLiteral("Workspace"),
                               QStringLiteral("Coverage"), QStringLiteral("State"),
                               QStringLiteral("Linked agent"), QStringLiteral("Sessions")},
                              "caOpsScorecardHarnesses");
  harness_table_->setMinimumHeight(170);
  harness_layout->addWidget(harness_table_);
  layout->addWidget(harness_card);

  QVBoxLayout* providers_layout = nullptr;
  auto* providers_card = make_card(page, QStringLiteral("Provider routing and measured usage"), &providers_layout);
  providers_empty_ = muted_label(providers_card, QStringLiteral(
      "No measured provider usage recorded yet. Calls routed via a gateway or a direct provider "
      "show here once audited."));
  providers_empty_->setObjectName("caOpsScorecardProvidersEmpty");
  providers_layout->addWidget(providers_empty_);
  providers_table_ = make_table(providers_card,
                                {QStringLiteral("Provider"), QStringLiteral("Via gateway"),
                                 QStringLiteral("Measured tokens"), QStringLiteral("Measured cost"),
                                 QStringLiteral("Requests"), QStringLiteral("Coverage")},
                                "caOpsScorecardProviders");
  providers_table_->hide();
  providers_layout->addWidget(providers_table_);
  layout->addWidget(providers_card);
  layout->addStretch(1);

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
                        .arg(card.providers.size())
                        .arg(card.reviewers.size());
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
  fit_rows(probes_table_, 6);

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

  // Reviewers (ScorecardOversight.tsx): descriptive figures, never one quality score.
  reviewers_table_->setVisible(!card.reviewers.empty());
  reviewers_empty_->setVisible(card.reviewers.empty());
  reviewers_table_->setRowCount(static_cast<int>(card.reviewers.size()));
  for (int row = 0; row < static_cast<int>(card.reviewers.size()); ++row) {
    const auto& r = card.reviewers[static_cast<size_t>(row)];
    auto* name = cell(r.display_name);
    name->setToolTip(qs(r.reviewer_id));
    reviewers_table_->setItem(row, 0, name);
    const Figure* figures[] = {&r.findings_recorded, &r.findings_corrected_by_owner, &r.findings_per_task,
                               &r.owner_override_reversal_rate, &r.zero_evidence_approvals, &r.review_dwell};
    for (int col = 0; col < 6; ++col) {
      auto* item = cell(figure_text(*figures[col]));
      if (!figures[col]->value) set_item_tone(item, this, Tone::kMuted);
      reviewers_table_->setItem(row, col + 1, item);
    }
  }
  fit_columns(reviewers_table_, 220);
  fit_rows(reviewers_table_, 6);

  // Providers (ScorecardTab.tsx section 3): one row per provider and gateway.
  providers_table_->setVisible(!card.providers.empty());
  providers_empty_->setVisible(card.providers.empty());
  providers_table_->setRowCount(static_cast<int>(card.providers.size()));
  for (int row = 0; row < static_cast<int>(card.providers.size()); ++row) {
    const auto& p = card.providers[static_cast<size_t>(row)];
    auto* name = cell(p.provider);
    name->setToolTip(qs(provider_title(p)));
    providers_table_->setItem(row, 0, name);
    auto* via = cell(p.via_gateway.empty() ? "direct" : p.via_gateway);
    if (p.via_gateway.empty()) set_item_tone(via, this, Tone::kMuted);
    providers_table_->setItem(row, 1, via);
    auto* tokens = cell(figure_text(p.tokens));
    if (!p.tokens.value) set_item_tone(tokens, this, Tone::kMuted);
    providers_table_->setItem(row, 2, tokens);
    auto* cost = cell(figure_text(p.cost));
    if (!p.cost.value) set_item_tone(cost, this, Tone::kMuted);
    providers_table_->setItem(row, 3, cost);
    providers_table_->setItem(row, 4, num_cell(grouped_number(p.request_count.value.value_or(0), 0)));
    std::string partial = coverage_text(p.tokens);
    if (partial.empty()) partial = coverage_text(p.cost);
    auto* coverage = cell(partial.empty() ? "complete" : partial);
    set_item_tone(coverage, this, partial.empty() ? Tone::kMuted : Tone::kWarn);
    providers_table_->setItem(row, 5, coverage);
  }
  fit_columns(providers_table_, 340);
  fit_rows(providers_table_, 8);
}

}  // namespace rp::dashboard::ca_overview_ops
