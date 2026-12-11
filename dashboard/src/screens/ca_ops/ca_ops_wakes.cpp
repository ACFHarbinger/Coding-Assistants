// ca-ops Wakes tab: wake requests, their human gate and the wake policy (/ca/wakes).

#include <QHBoxLayout>
#include <QVBoxLayout>

#include "screens/ca_overview/ca_overview_core.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

OpsWakesTab::OpsWakesTab(CaTransport* transport, QWidget* parent) : OpsTabBase(transport, parent) {
  auto* layout = new QVBoxLayout(this);
  layout->addWidget(notice_);
  notice_->hide();

  QVBoxLayout* req_layout = nullptr;
  auto* req_card = make_card(this, QStringLiteral("Request a wake"), &req_layout);
  req_layout->addWidget(muted_label(req_card, QStringLiteral(
      "A wake asks an agent's harness to start a turn. Requests from here always wait for the "
      "human gate; resolving a gated wake needs the overseer.")));
  auto* form = new QHBoxLayout();
  form->addWidget(new QLabel(QStringLiteral("Target:"), req_card));
  target_box_ = new QComboBox(req_card);
  target_box_->setObjectName("caOpsWakeTarget");
  target_box_->setMinimumContentsLength(14);
  form->addWidget(target_box_);
  form->addWidget(new QLabel(QStringLiteral("Reason:"), req_card));
  reason_edit_ = new QLineEdit(req_card);
  reason_edit_->setObjectName("caOpsWakeReason");
  reason_edit_->setPlaceholderText(QStringLiteral("Optional"));
  connect(reason_edit_, &QLineEdit::returnPressed, this, [this] { request_wake(); });
  form->addWidget(reason_edit_, 1);
  auto* request_btn = new QPushButton(QStringLiteral("Request wake"), req_card);
  request_btn->setObjectName("caOpsWakeRequest");
  connect(request_btn, &QPushButton::clicked, this, [this] { request_wake(); });
  form->addWidget(request_btn);
  req_layout->addLayout(form);

  auto* policy_row = new QHBoxLayout();
  policy_row->addWidget(new QLabel(QStringLiteral("Policy:"), req_card));
  gate_box_ = new QCheckBox(QStringLiteral("Wakes need the human gate by default"), req_card);
  gate_box_->setObjectName("caOpsWakeGate");
  policy_row->addWidget(gate_box_);
  auto_box_ = new QCheckBox(QStringLiteral("Allow automatic wakes"), req_card);
  auto_box_->setObjectName("caOpsWakeAuto");
  policy_row->addWidget(auto_box_);
  policy_row->addStretch(1);
  auto* save_btn = new QPushButton(QStringLiteral("Save policy"), req_card);
  save_btn->setObjectName("caOpsWakePolicySave");
  connect(save_btn, &QPushButton::clicked, this, [this] { save_policy(); });
  policy_row->addWidget(save_btn);
  req_layout->addLayout(policy_row);
  layout->addWidget(req_card);

  QVBoxLayout* list_layout = nullptr;
  auto* list_card = make_card(this, QStringLiteral("Wakes"), &list_layout);
  auto* actions = new QHBoxLayout();
  pending_only_ = new QCheckBox(QStringLiteral("Pending only"), list_card);
  pending_only_->setObjectName("caOpsWakePendingOnly");
  connect(pending_only_, &QCheckBox::toggled, this, [this](bool) { load_wakes(); });
  actions->addWidget(pending_only_);
  actions->addStretch(1);
  auto* deliver_btn = new QPushButton(QStringLiteral("Mark delivered"), list_card);
  deliver_btn->setObjectName("caOpsWakeDeliver");
  connect(deliver_btn, &QPushButton::clicked, this, [this] { resolve_selected("delivered"); });
  actions->addWidget(deliver_btn);
  auto* cancel_btn = new QPushButton(QStringLiteral("Cancel wake"), list_card);
  cancel_btn->setObjectName("caOpsWakeCancel");
  connect(cancel_btn, &QPushButton::clicked, this, [this] { resolve_selected("cancelled"); });
  actions->addWidget(cancel_btn);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), list_card);
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  actions->addWidget(refresh_btn);
  list_layout->addLayout(actions);
  wakes_table_ = make_table(list_card,
                            {QStringLiteral("Created"), QStringLiteral("Target"), QStringLiteral("Status"),
                             QStringLiteral("Gate"), QStringLiteral("Reason")},
                            "caOpsWakes");
  list_layout->addWidget(wakes_table_, 1);
  layout->addWidget(list_card, 1);
}

void OpsWakesTab::refresh() {
  transport_->send("GET", "/ca/agents", {}, [this](const CaReply& reply) {
    std::vector<AgentRow> agents;
    if (!reply.ok() || !parse_agents(reply.body, agents)) return;  // the wake list reports failures
    const QString current = target_box_->currentData().toString();
    target_box_->clear();
    for (const auto& a : agents) {
      if (a.id != "human") target_box_->addItem(qs(a.display_name + " (" + a.id + ")"), qs(a.id));
    }
    const int keep = target_box_->findData(current);
    if (keep >= 0) target_box_->setCurrentIndex(keep);
  });
  transport_->send("GET", "/ca/wakes/policy", {}, [this](const CaReply& reply) {
    WakePolicy policy;
    if (!reply.ok() || !parse_wake_policy(reply.body, policy)) return;
    gate_box_->setChecked(policy.default_requires_human_gate);
    auto_box_->setChecked(policy.allow_auto_wake);
  });
  load_wakes();
}

void OpsWakesTab::load_wakes() {
  const int generation = ++wakes_generation_;
  const std::string path = pending_only_->isChecked() ? "/ca/wakes?pending_only=true" : "/ca/wakes";
  transport_->send("GET", path, {}, [this, generation](const CaReply& reply) {
    if (generation != wakes_generation_) return;
    std::vector<WakeRow> wakes;
    if (!reply.ok() || !parse_wakes(reply.body, wakes)) {
      set_notice(reply.ok() ? "Wakes (/ca/wakes) sent a reply this screen cannot read."
                            : describe_failure(reply, "Wakes (/ca/wakes)"),
                 Tone::kError);
      return;
    }
    // A reload that worked ends an earlier failure (and a stale "no wakes" or "select a wake
    // first"); the result of an action just taken (ok) stays.
    if (notice_tone() != Tone::kOk) set_notice({});
    wakes_ = std::move(wakes);
    show_wakes();
  });
}

void OpsWakesTab::show_wakes() {
  wakes_table_->setRowCount(static_cast<int>(wakes_.size()));
  for (int row = 0; row < static_cast<int>(wakes_.size()); ++row) {
    const auto& w = wakes_[static_cast<size_t>(row)];
    auto* created = cell(w.created_at);
    created->setData(Qt::UserRole, qs(w.id));
    created->setToolTip(qs(w.id));
    wakes_table_->setItem(row, 0, created);
    wakes_table_->setItem(row, 1, cell(w.target_agent));
    auto* status = cell(w.status);
    set_item_tone(status, this, wake_tone(w.status));
    wakes_table_->setItem(row, 2, status);
    wakes_table_->setItem(row, 3, cell(w.requires_human_gate ? "human gate" : "auto"));
    wakes_table_->setItem(row, 4, cell(w.reason));
  }
  fit_columns(wakes_table_);
  if (wakes_.empty()) {
    set_notice(pending_only_->isChecked() ? "No pending wakes." : "No wakes yet.", Tone::kMuted);
  }
}

void OpsWakesTab::request_wake() {
  const std::string target = target_box_->currentData().toString().toStdString();
  if (target.empty()) {
    set_notice("Pick a target agent first.", Tone::kWarn);
    return;
  }
  transport_->send("POST", "/ca/wakes", request_wake_body(target, reason_edit_->text().toStdString()),
                   [this, target](const CaReply& reply) {
                     if (!reply.ok()) {
                       set_notice(describe_failure(reply, "The wake request"), Tone::kError);
                       return;
                     }
                     reason_edit_->clear();
                     set_notice("Wake requested for " + target + ".", Tone::kOk);
                     load_wakes();
                   });
}

void OpsWakesTab::resolve_selected(const std::string& status) {
  const int row = wakes_table_->currentRow();
  if (row < 0 || row >= static_cast<int>(wakes_.size())) {
    set_notice("Select a wake first.", Tone::kWarn);
    return;
  }
  const WakeRow wake = wakes_[static_cast<size_t>(row)];
  if (wake.status != "pending") {
    set_notice("Only a pending wake can be resolved.", Tone::kWarn);
    return;
  }
  transport_->send("POST", resolve_wake_path(wake.id), resolve_wake_body(status),
                   [this, status, wake](const CaReply& reply) {
                     if (!reply.ok()) {
                       set_notice(describe_failure(reply, "Resolving the wake"), Tone::kError);
                       return;
                     }
                     set_notice("Wake for " + wake.target_agent + " marked " + status + ".", Tone::kOk);
                     load_wakes();
                   });
}

void OpsWakesTab::save_policy() {
  WakePolicy policy;
  policy.default_requires_human_gate = gate_box_->isChecked();
  policy.allow_auto_wake = auto_box_->isChecked();
  transport_->send("PUT", "/ca/wakes/policy", wake_policy_body(policy), [this](const CaReply& reply) {
    if (!reply.ok()) {
      set_notice(describe_failure(reply, "Saving the wake policy"), Tone::kError);
      return;
    }
    set_notice("Wake policy saved.", Tone::kOk);
  });
}

}  // namespace rp::dashboard::ca_overview_ops
